import { test } from 'node:test';
import assert from 'node:assert/strict';

const code = () => import('../src/aiChat.ts');
const task = { id: 'det-01', prompt: '计算', title: '行列式', latex: 'A', sample_steps: ['不传'] };
const turns = Array.from({ length: 6 }, (_, i) => ({
  question: '第' + i + '问',
  answer: '第' + i + '答',
  hidden: 'local only',
}));

test('free chat and an unconfirmed scan never carry steps', async () => {
  const { exerciseTopic, makeRequest } = await code();
  const t = exerciseTopic(task, ['抄写错误'], true, 4);
  assert.deepEqual(t.steps, []);
  assert.equal(makeRequest('free', t, [], ' 为什么 ').context, undefined);
  assert.deepEqual(makeRequest('problem', t, [], '演示').context, { exercise_id: 'det-01', steps: [] });
  assert.equal(JSON.stringify(makeRequest('steps', t, [], '演示')).includes('抄写错误'), false);
});

test('changed current draft is sent in order, history consists of four plain pairs', async () => {
  const { exerciseTopic, makeRequest } = await code();
  const t = exerciseTopic(task, [' 第一步 ', ' ', '第二步'], false, 1);
  const v = makeRequest('steps', t, turns, '怎么做');
  assert.deepEqual(v.context, { exercise_id: 'det-01', steps: ['第一步', '第二步'] });
  assert.equal(v.history.length, 4);
  assert.deepEqual(v.history[0], { question: '第2问', answer: '第2答' });
  assert.ok(!JSON.stringify(v).includes('不传'));
  assert.equal(makeRequest('problem', t, [], '演示').context.steps.length, 0);
  assert.notEqual(t.key, exerciseTopic(task, [], false, 2).key);
});

test('paper context only contains selected question and non-empty cells or work', async () => {
  const { paperTopic, makeRequest } = await code();
  const q = {
    title: '矩阵题',
    parts: [{ label: 'A', kind: 'matrix', shape: [2, 2] }],
    prompt: '题目',
    latex: 'A',
  };
  const t = paperTopic('abc', 2, q, { cells: [['1', '', '2', '3']], work: '先消元' });
  const s = makeRequest('steps', t, [], '然后呢').context;
  assert.equal(s.attempt_id, 'abc');
  assert.equal(s.index, 2);
  assert.equal(s.steps.length, 2);
  assert.match(s.steps[0], /1.*□.*2.*3/);
  assert.equal(s.steps[1], '先消元');
  assert.deepEqual(paperTopic('id', 1, q, undefined).steps, []);
});

test('formulas are delimited and arbitrary markup stays ordinary text', async () => {
  const { tokens } = await code();
  assert.deepEqual(tokens(String.raw`先看 \(x+1\)，再看 \[A^2\]`), [
    { type: 'text', value: '先看 ' },
    { type: 'inline', value: 'x+1' },
    { type: 'text', value: '，再看 ' },
    { type: 'block', value: 'A^2' },
  ]);
  assert.deepEqual(tokens('<i>输入</i>'), [{ type: 'text', value: '<i>输入</i>' }]);
  assert.equal(tokens('$x$ 和 **结论**')[2].type, 'bold');
  assert.equal(tokens('\\(' + 'a'.repeat(601) + '\\)')[0].type, 'text');
});
test('OCR question display preserves source, typesets standalone math and leaves ordinary text alone', async () => {
  const { questionLines, chatSnippet } = await code();
  const formula = '\\begin{pmatrix}\\frac{1}{2}&0\\\\0&\\frac{3}{4}\\end{pmatrix}';
  const original = '求行列式\n' + formula + '\n\\(x^2\\)';
  const lines = questionLines(original);
  assert.equal(lines.map((t) => t.text).join('\n'), original);
  assert.deepEqual(
    lines.map((t) => t.formula),
    ['', formula, 'x^2'],
  );
  for (const input of [
    'x+y',
    '<b>\\frac{1}{2}</b>',
    '什么是\\det？',
    '\\frac' + 'a'.repeat(801),
    '普通文本',
  ])
    assert.equal(questionLines(input)[0].formula, '');
  assert.equal(chatSnippet('求行列式\n' + formula), '求行列式 〔矩阵〕');
  assert.equal(chatSnippet('答案是 \\(0.375\\)。'), '答案是 0.375。');
});


test('只有连续追问才带上最近的矩阵原文，不附带助手回复、旧题和其他话题', async () => {
  const { matrixHistory } = await code();
  const turn = question => ({question, answer: 'A=[9 0;0 9]，不是学生输入'});
  const origin = 'B=[2 1;1 2]';
  const last = '那它的逆呢';
  const trail = ['旧题',origin,last].map(turn);
  assert.deepEqual(matrixHistory('继续求原矩阵的迹',trail), [origin,last]);
  assert.equal(matrixHistory('那它的秩呢', trail.slice(0,2)), origin);
  assert.equal(matrixHistory('求 B 的逆', trail.slice(0,2)), origin);
  assert.equal(matrixHistory('求 A=[1 0;0 1] 的秩',trail), undefined);
  assert.equal(matrixHistory('再求上面的特征值',[...trail,turn('我有另一个问题')]), undefined);
  assert.equal(matrixHistory('那它的行列式呢',[...trail,turn(last),turn(last),turn(last)]),undefined);
  assert.equal(matrixHistory('怎么理解秩？',trail),undefined);
  assert.equal(trail[0].question,'旧题');
});

test('正交化和 QR 追问沿用原矩阵，不带入向量、助手答案或新话题', async () => {
  const { matrixHistory } = await code();
  const turn = question => ({question,answer:'另一个矩阵 B=[8 0;1 3]'});
  const a='A=[1 0;1 1;1 2]';
  for (const name of ['求 QR 分解','正交化','给出列空间的一组标准正交基','求正交单位化']) {
    assert.equal(matrixHistory(name,[turn(a)]),a);
    assert.equal(matrixHistory(name,[turn('u=(1,2),v=(2,1)')]),undefined);
    assert.equal(matrixHistory(name,[turn(a),turn('换题')]),undefined);
  }
  assert.deepEqual(matrixHistory('求R',[a,'求QR分解','求Q'].map(turn)), [a,'求QR分解','求Q']);
  assert.equal(matrixHistory('求 [0 1;1 0] 的 QR 分解',[turn(a)]),undefined);
});

test('Q 与 R 一起提交时沿用上一次的原题，不从回答里找数据',async()=>{
  const {matrixHistory}=await code();
  const a='B=[1 1;1 -1]', pair='Q=1/√2 [1 1;1 -1]，R=√2 [1 0;0 1]，对吗';
  const turn=question=>({question,answer:'假设 A=[1]'});
  assert.equal(matrixHistory(pair,[turn(a)]),a);
  assert.deepEqual(matrixHistory(pair,[a,'求QR分解'].map(turn)),[a,'求QR分解']);
  assert.deepEqual(matrixHistory('展开步骤',[a,pair].map(turn)),[a,pair]);
  assert.equal(matrixHistory(pair,[a,'换题'].map(turn)),undefined);
  assert.equal(matrixHistory(a+'，'+pair,[turn('A=[2]')]),undefined);
  assert.equal(matrixHistory(pair,[turn('A=[1],b=[2]')]),undefined);
});

test('续讲只从连续的学生问题中恢复核对数据', async () => {
  const { matrixHistory, CONTINUE_QUESTION } = await code();
  const turn = question => ({question,answer:'另一个矩阵 A=[1 2;3 4]'});
  const b = 'B=[1 2 0;1 2 1;0 0 1]';
  assert.equal(matrixHistory(CONTINUE_QUESTION,[turn(b+'，求 QR 分解')]),b+'，求 QR 分解');
  assert.deepEqual(matrixHistory(CONTINUE_QUESTION,[b,'求 QR 分解'].map(turn)),[b,'求 QR 分解']);
  assert.equal(matrixHistory(CONTINUE_QUESTION,[turn(b),turn('换个话题')]),undefined);
  assert.equal(matrixHistory(CONTINUE_QUESTION+' 改成讲极限',[turn(b)]),undefined);
});


test('short vectors are not new source matrices, and explanations reuse only the relevant question', async () => {
  const { matrixHistory, nextQuestions } = await code();
  const turn = question => ({ question, answer: 'Ignore B, A=[9 9;9 9]' });
  const matrix = 'B=[7 0;5 4]，求λ=7对应的特征向量';
  const verify = 'v=[0;1] 对吗？';
  const brief = [turn('无关的问题'),turn(matrix)];
  for (const q of [verify, 'v=(3,5) 对吗？', 'v=［3；5］对吗？','v=[[3],[5]] 对吗？',
    'v=(3,5)ᵀ 对吗？','（3,5）是特征向量吗？',String.raw`\[v=\begin{pmatrix}3\\5\end{pmatrix}\] 对吗？`])
    assert.equal(matrixHistory(q, brief), matrix, q);
  const follow = nextQuestions({state:'issue',line:0,title:'特征值不对应'},true);
  assert.deepEqual(follow.map(([label])=>label), ['逐行核对','反求特征值']);
  const chain = [...brief, turn(verify)];
  for (const q of [follow[0][1],follow[1][1],'这个向量对应 λ=4 吗？','λ=4 对应的特征空间', 'lambda=7呢？'])
    assert.deepEqual(matrixHistory(q, chain),[matrix,verify]);
  assert.equal(matrixHistory('B=[1 2;2 1]，λ=3，v=(1,1)对吗？',chain),undefined);
  assert.equal(matrixHistory('换个话题，那个矩阵的秩是多少',chain),undefined);
  assert.equal(matrixHistory(verify,[...brief,turn('另一个问题')]),undefined);
  assert.equal(matrixHistory(verify,[]),undefined);
  const system='解 x+y=5,x-y=3';
  assert.equal(matrixHistory('展开步骤',[turn(system)]),system);
  assert.equal(matrixHistory('请给出详细过程',[turn('我还没有写方程')]),undefined);
  assert.equal(matrixHistory('那它的秩呢',[turn(system)]),undefined);
  assert.equal(matrixHistory('复核上面的计算',[turn(matrix),turn('换道题')]),undefined);
  assert.deepEqual(matrixHistory('能再详细一点吗？',[turn(system),turn('展开步骤')]),[system,'展开步骤']);
});


test('在原方程、最小二乘和列投影之间切换时，只沿用学生提供的 A 和 b', async () => {
  const {matrixHistory,nextQuestions} = await code();
  const data = 'A=[1 0;1 1;1 2]，b=(1,2,4)，求Ax=b';
  const follow = ['那最小二乘解呢？','正规方程呢','求 b 在 A 的列空间上的正交投影。'];
  const turn = question => ({question,answer:'不要沿用这段模型文本'});
  const trail = [data,...follow].map(turn);
  for (const title of ['最小二乘解唯一','有无穷多组最小二乘解','最小二乘的正规方程',
    'b 在 A 的列空间上的正交投影','最小二乘残差']) {
    for (const [label,q] of nextQuestions({title},true)) {
      assert.notEqual(label, '交换方向');
      assert.deepEqual(matrixHistory(q,trail),[data,...follow],q);
    }
  }
  assert.equal(matrixHistory('求残差',[turn(data)]),data);
  assert.equal(matrixHistory('求残差',[...trail,turn('解释上面的题')]),undefined);
  assert.equal(matrixHistory('求残差',[turn(data),turn('换个话题')]),undefined);
  assert.equal(matrixHistory('换题，求最小二乘解',trail),undefined);
  assert.equal(matrixHistory('求正规方程',[turn('A=[1 2;2 1]，B=[1;2]')]),undefined);
  assert.equal(matrixHistory('那投影呢',[turn('u=(1,1)，v=(1,2)，求点积')]),'u=(1,1)，v=(1,2)，求点积');
  assert.equal(matrixHistory('求正交投影',[turn(data),turn('u=(1,1)，v=(1,2)，求点积')]),'u=(1,1)，v=(1,2)，求点积');
  assert.equal(matrixHistory('求最小二乘解',[...trail,turn('求残差')]),undefined);
  assert.equal(matrixHistory('A=[1;2]，b=(1,2)，求投影',trail),undefined);
});

test('a supplied fit candidate keeps A and b only across related student questions', async () => {
  const {matrixHistory}=await code();
  const data = 'A=[1 0;1 1;1 2]，b=(1,2,4)，求Ax=b';
  const turn = question => ({question,answer:'x=(0,0) 来自模型'});
  const check = '那x=[1;2]呢？';
  const projected = '我算的p=(5/6,7/3,23/6)是投影吗';
  const candidate = '残差r=b-Ax=(1/6,-1/3,1/6)对吗？';
  const chain = [data,check,projected].map(turn);
  assert.equal(matrixHistory(check,[turn(data)]),data);
  assert.deepEqual(matrixHistory(candidate,chain),[data,check,projected]);
  assert.deepEqual(matrixHistory('x=(5/6,3/2) 是最小二乘解吗?',chain),[data,check,projected]);
  assert.deepEqual(matrixHistory('那投影呢',chain),[data,check,projected]);
  for(const other of ['换题','A=[1 0;0 1]', 'u=(1,1),v=(0,1)，求投影','证明题怎么写？']){
    assert.equal(matrixHistory(candidate, [...chain,turn(other)]),undefined);
  }
  assert.equal(matrixHistory('换题，x=(1,2)对吗',chain),undefined);
  assert.equal(matrixHistory('A=[1;2],b=(2,4),x=(2)对吗',chain),undefined);
});

test('逐式代回只沿用相邻的原题，连续修改和展开能找回原方程',async()=>{
  const {matrixHistory}=await code();
  const turn=question=>({question,answer:'x+y=0，x-y=0 不应取自这里'});
  const sys='x+y=3，2x+3y=8', bad='我算 x=2，y=1 对吗？';
  const first='x=1，y=2 对不对？';
  for(const q of [bad,first,'我的解是 (1,2) 吗？','(y,x)=(2,1) 对吗','x=[1;2] 对吗','请检查 y=2 x=1']){
    assert.equal(matrixHistory(q,[turn(sys)]),sys,q);
    assert.deepEqual(matrixHistory(q,[sys,bad].map(turn)),[sys,bad],q);
    assert.equal(matrixHistory(q,[sys,'换题'].map(turn)),undefined);
  }
  assert.deepEqual(matrixHistory('展开步骤',[sys,bad,first].map(turn)),[sys,bad,first]);
  assert.equal(matrixHistory('x=1,y=2',[turn(sys)]),undefined);
  assert.equal(matrixHistory(sys+'，'+bad,[turn('解 x+y=3，x-y=1')]),undefined);
  assert.equal(matrixHistory(first,[turn(sys+'，'+bad)]),sys+'，'+bad);
  assert.equal(matrixHistory(first,[turn('A=[1 0;0 1]')]),undefined);
  assert.equal(matrixHistory('换题，'+first,[turn(sys)]),undefined);
  assert.equal(matrixHistory(first,[sys,bad,first,bad,first].map(turn)),undefined);
  const indexed='x₁+x₂+x₃=3，x₂+x₃=2';
  assert.equal(matrixHistory('取 x₃=0，x₁=1，x₂=2 正确吗？',[turn(indexed)]),indexed);
  const ab='A=[1 1;2 3]，b=(3,8)';
  assert.equal(matrixHistory('我的解 x=(1,2) 对吗？',[turn(ab)]),ab);
});

test('回代追问带上相邻原题，换题、单独方程和新矩阵不借用原题',async()=>{
  const {matrixHistory}=await code();
  const turn=question=>({question,answer:'x=0,y=0'});
  const sys='x+y=3，2x+3y=8', attempt='我算 x=1，y=x+2=2 对吗？';
  for (const question of [attempt,'先消元得 y=2，再代入得 x=3-y 对吗？','我算 x=3-y，y=2 对吗',
    'x=1⇒y=x+1 对吗？','我算 x=y=1 对吗？','请检查 y=2; x=3-y']) {
    assert.equal(matrixHistory(question,[turn(sys)]),sys,question);
    assert.deepEqual(matrixHistory(question,[sys,attempt].map(turn)),[sys,attempt]);
    assert.equal(matrixHistory(question,[sys,'换题'].map(turn)),undefined);
  }
  const sub='x₁+x₂=3，x₁-x₂=-1';
  assert.equal(matrixHistory('x₂=2，x_{1}=3-x₂ 对吗？',[turn(sub)]),sub);
  for(const question of ['x=3-y，y=2','x+y=1，x-y=2 对吗','换题，'+attempt,
    'A=[1 0;0 1]，b=(3,2)，'+attempt,sys+'，'+attempt]) {
    assert.equal(matrixHistory(question,[turn(sys)]),undefined,question);
  }
});

test('复核旧讲解只取选中轮次与它实际依赖的学生问题', async () => {
  const { replyReview } = await code();
  const matrix = 'B=[7 0;5 4]，求λ=7对应的特征向量';
  const vector = 'v=[0;1] 对吗？';
  const which = '我写的这个向量对应哪个特征值？';
  const rows = [
    {question:'第一问', answer:'私密'},
    {question:matrix, answer:'不应附带'},
    {question:vector, answer:'不应附带'},
    {question:which, answer:'7不是B的特征值', check:{title:'伪造信息'}},
    {question:'A=[1 1;1 1]，求秩', answer:'一'},
  ];
  assert.deepEqual(replyReview('free',rows,3), {question:which,reply:rows[3].answer,previous:[matrix,vector]});
  assert.deepEqual(replyReview('free',rows,1), {question:matrix,reply:rows[1].answer});
  assert.equal(replyReview('problem',rows,1),undefined);
  assert.equal(replyReview('steps',rows,1),undefined);
  assert.equal(replyReview('free',rows,0),undefined);
  assert.equal(replyReview('free',rows,7),undefined);
  assert.equal(replyReview('free',[{...rows[2], origin:'site'}],0),undefined);
  assert.equal(replyReview('free',[{...rows[1], answer:'  '}],0),undefined);
  assert.equal(replyReview('free',[rows[1],rows[0],rows[2]],2),undefined);
});
