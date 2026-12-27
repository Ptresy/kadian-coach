import test from 'node:test';
import assert from 'node:assert/strict';
import { insertSymbol, writingCue, editFormula, hasBlankSlot, notationKeys, readbackMatrix, readbackArithmetic } from '../src/writing.ts';

test('浏览器没有可用的尺寸观察器时，仍能打开练习和退出', async()=>{
  const {watchHeader}=await import('../src/writing.ts');
  const header={};
  const doc=globalThis.document, observer=globalThis.ResizeObserver;
  try {
    globalThis.document={querySelector:()=>header};
    for(const missing of [undefined,null,{}]){
      globalThis.ResizeObserver=missing;
      const stop=watchHeader(()=>{});
      stop();
    }
    let active;
    globalThis.ResizeObserver=class {
      observe(target){active=target;}
      disconnect(){active=null;}
    };
    const stop=watchHeader(()=>{});
    assert.equal(active,header);
    stop();
    assert.equal(active,null);
  } finally {
    if(doc===undefined) delete globalThis.document;
    else globalThis.document=doc;
    if(observer===undefined) delete globalThis.ResizeObserver;
    else globalThis.ResizeObserver=observer;
  }
});

test('按核验后的乘除顺序显示算式，保留简单结果和无法确定的原文', () => {
  assert.deepEqual(readbackArithmetic('det(A)=2*(4)-3*(1)=5'), {
    shape: '算式', latex: '\\det(A)=2\\times (4)-3\\times (1)=5',
  });
  assert.equal(readbackArithmetic('d=((10)/(2))').latex, 'd=\\frac{10}{2}');
  assert.equal(readbackArithmetic('d=-1/2').latex, 'd=\\frac{-1}{2}');
  assert.equal(readbackArithmetic('d=2/(1+3)').latex, 'd=2/(1+3)');
  for (const s of ['det(A)=5', 'x=[[2/3]]', 'x=t*(2)', 'd=2*3#comment', 'd=2**3', 'd=1 2*3',
    'd=2*(4', 'd=3)*2', 'd=3*\\unknown', 'd=1.2..3*4', 'd=2//4']) {
    assert.equal(readbackArithmetic(s), null, s);
  }
});

test('用判题端给出的行列顺序显示矩阵，不替学生转置或合并相邻数字', () => {
  assert.deepEqual(readbackMatrix('B=[[1,-1/2],[0,3],[1,2.5]]'), {
    shape: '3 行 × 2 列',
    latex: 'B=\\begin{bmatrix}1&-\\frac{1}{2}\\\\[0.45em]0&3\\\\[0.45em]1&2.5\\end{bmatrix}',
  });
  assert.equal(readbackMatrix('A*B=[[1,2]]').shape, '1 行 × 2 列');
  for (const text of ['det(A)=5', 'B=[[1 2,3]]','A=[[1,2],[3]]','v=[[1/0]]','v=[[1+1]]','x=[[\\sqrt{3}]]'])
    assert.equal(readbackMatrix(text), null);
});

test('向量快捷键从实际写过的编号里找空位，不改变二次型矩阵键盘', () => {
  const task = { kind: 'course', goal: 'B', concept_id: 'basis-dimension' };
  assert.deepEqual(notationKeys(task, '')[0], ['v₁=(', 'v1=(']);
  assert.deepEqual(notationKeys(task, 'v₁=(1,2)\nv_{3}=(2,3)')[0], ['v₂=(', 'v2=(']);
  assert.equal(notationKeys({...task, goal:'P',concept_id:'diagonalization'}, 'v1=(1,0)')[0][1], 'v2=(');
  assert.deepEqual(notationKeys({...task, concept_id:'quadratic-form'}, ''), []);
  assert.deepEqual(notationKeys(undefined, ''), []);
});

test('重根标注和按下标逐项列举分开提示，避免同时增加两个重数', () => {
  const task = {kind:'course', goal:'L', concept_id:'eigenvalues'};
  assert.deepEqual(notationKeys(task, '1').at(-1), ['二重', '（二重）']);
  assert.deepEqual(notationKeys(task, 'λ₁=\\lambda_2=1,'), [['λ₃=', 'λ3='], [',', ',']]);
  assert.deepEqual(notationKeys(task, '1（二重），'), [[',', ','], ['二重', '（二重）']]);
  const square = { ...task, matrices: {A: [[1,0],[0,2]]} };
  assert.deepEqual(notationKeys(square, 'λ₁=1, λ2=2'), [['λ', 'λ'], [',', ',']]);
  assert.equal(notationKeys(square, 'λ₂=2')[0][1], 'λ1=');
});

test('only offer the second eigenvalue separator after a single number under λ=', () => {
  const task = {kind:'course',goal:'L',concept_id:'eigenvalues',matrices:{A:[[9,0],[0,8]]}};
  assert.ok(notationKeys(task,'').some(([label])=>label==='λ='));
  assert.deepEqual(notationKeys(task,'λ='), [['±','±']]);
  for (const v of ['λ=3','λ= −1/3', '\\lambda＝.25']) assert.deepEqual(notationKeys(task,v)[0],['或','或']);
  for (const v of ['λ₁=3','3','λ=1,2','λ=±2','λ=1或2','λ=3/'])
    assert.ok(!notationKeys(task,v).some(([label])=>label==='或'));
  assert.ok(!notationKeys({...task,matrices:{A:[[1],[2],[3]]}},'λ=1').some(([label])=>label==='或'));
});
import { independentHint, inputCue } from '../src/guideSteps.ts';

test('题目对照根据剩余高度给输入框和定位键留出空间',async()=>{
  const { questionSpace } = await import('../src/writing.ts');
  for(let h=198;h<=980;h+=7){
    const pinned=questionSpace(h);
    assert.ok(pinned>=48 && pinned<=220 && h-pinned>=150);
  }
  assert.equal(questionSpace(310),136);
  assert.equal(questionSpace(180),48);
});

test('特解提示只举写法，不带入原题取值',()=>{
  for(const [id,variable] of [['linear-systems-02','x'],['linear-combination-03','c']]){
    const hint=independentHint({id,kind:'course',input_help:'原题 x=(1,2,0)'});
    assert.ok(hint.includes('取 '+variable+'₃=…，'+variable+'=('));
    assert.doesNotMatch(hint,/原题|[0-9]/);
  }
});

test('练习页和独立变式共用写法提示，不把原题数据带给变式', () => {
  const vector = {kind: 'course', id: 'linear-systems-01', input_help:'按分量顺序填数'};
  assert.equal(independentHint(vector), inputCue(vector.kind, 'x', vector.input_help));
  assert.match(independentHint({kind:'product', id:'product-06',input_help:'只填一个数'}), /一个数/);
  assert.match(independentHint({kind:'product', id:'product-01',input_help:'原题算式'}), /分号/);
  assert.match(independentHint({kind:'assumption', id:'inverse-01',input_help:'原题算式'}), /不能/);
  assert.doesNotMatch(independentHint({kind:'det',id:'det-01',input_help:'原题算式'}), /原题/);
});

test('作答提示说明可以省略左侧名称，矩阵和判断题保留专用入口', () => {
  assert.match(writingCue('det', 'det(A)', 0), /直接填结果/);
  assert.match(writingCue('course', 'x', 0), /x =/);
  assert.match(writingCue('product', 'A*B', 0), /乘积矩阵/);
  assert.match(writingCue('rank', 'rank(A)', 0), /一个数/);
  assert.match(writingCue('det', 'det(A)', 1), /选填/);
  assert.match(inputCue('product', 'A*B'), /填格作答/);
  assert.match(inputCue('det', 'det(A)'), /等号/);
  assert.match(inputCue('assumption', ''), /能否推出/);
});

test('保留补写草稿，区分空白占位与明确表示未知的问号', () => {
  for (const text of ['x_{}', 'x^{ }', '\\hat{}', '\\frac{x}{}', '\\frac{\\sqrt{a}}{}', '\\frac{x}{\\sqrt{}}']) {
    assert.equal(hasBlankSlot(text), true, text);
  }
  for (const text of ['\\frac{?}{y}', 'x_{1}^{2}', '\\sqrt{x}', '\\hat{\\theta}', 'A={}']) {
    assert.equal(hasBlankSlot(text), false, text);
  }
});

test('选区加帽和根号，空选区光标落在花括号内', () => {
  assert.deepEqual(editFormula('\\theta=0', 0, 6, '\\hat'), { value: '\\hat{\\theta}=0', caret: 12 });
  assert.deepEqual(editFormula('x=', 2, 2, '\\sqrt'), { value: 'x=\\sqrt{}', caret: 8 });
  assert.deepEqual(editFormula('q+1', 0, 1, '\\frac'), { value: '\\frac{q}{}+1', caret: 9 });
  assert.deepEqual(editFormula('', 0, 0, '\\frac'), { value: '\\frac{}{}', caret: 6 });
  assert.deepEqual(editFormula('x_{}', 3, 3, '^'), { value: 'x_{^{}}', caret: 5 });
});

test('快捷符号作用于光标或选区，达到长度上限不截断已有内容', () => {
  assert.deepEqual(insertSymbol('23', 1, 1, '*'), { value: '2*3', caret: 2 });
  assert.deepEqual(insertSymbol('2+4', 1, 2, '/'), { value: '2/4', caret: 2 });
  assert.deepEqual(insertSymbol('', 0, 0, 'det(A) = '), { value: 'det(A) = ', caret: 9 });
  assert.equal(insertSymbol('1'.repeat(800), 0, 0, 'A'), null);
});
test('首行示例区分题型，不代填本题数值', () => {
  assert.match(writingCue('det', 'det(A)', 0), /det\(A\)/);
  assert.match(writingCue('row', 'A', 0), /R2/);
  assert.match(writingCue('assumption', '', 1), /判断/);
  assert.doesNotMatch(writingCue('course', 'B', 0), /det\(A\)/);
});


test('带参数时显示方向和常数项，避免只展示 t=0 的特解', () => {
  assert.deepEqual(readbackMatrix('x=[[1],[2],[0]]+t*[[0],[-1],[1]]'),{
    shape:'1 个参数',latex:'x=\\begin{bmatrix}1\\\\2\\\\0\\end{bmatrix}+t\\begin{bmatrix}0\\\\-1\\\\1\\end{bmatrix}',
  });
  assert.equal(readbackMatrix('v=k1*[[1/2],[1/2]],k1≠0').latex,
    'v=k_{1}\\begin{bmatrix}\\frac{1}{2}\\\\[0.45em]\\frac{1}{2}\\end{bmatrix},\\quad k_{1}\\ne 0');
  assert.equal(readbackMatrix('x=[[1],[1]]+s*[[0],[1]]+α*[[1],[0]]').shape,'2 个参数');
  for (const text of ['v=t*[[1],[1]],k≠0','v=t*[[1],[1]]','x=[[1],[1]]+t*[[1]]',
    'x=[[1],[2]]+t*[[1,2]]','x=[[0],[0]]+t*[[1],[0]]+t*[[0],[1]]',
    'v=\\foo*[[1],[1]],t≠0','v=t*[[1],[1]],t≠0+2','v=k*[[1/0],[1]],k≠0'])
    assert.equal(readbackMatrix(text),null,text);
});

test('只在非零方向题上按学生使用的参数名提供限制条件键',()=>{
  const vector={kind:'course',goal:'v',concept_id:'eigenvectors',id:'eigenvectors-01'};
  assert.equal(notationKeys(vector,'')[0][0],'t');
  assert.deepEqual(notationKeys(vector,'v=t(1,1)ᵀ').at(-1),['t≠0',',t≠0']);
  assert.deepEqual(notationKeys(vector,'v=(-2k,k)ᵀ，').at(-1),['k≠0','k≠0']);
  assert.equal(notationKeys(vector,'v=k(1,1),k≠0').length,3);
  assert.equal(notationKeys({...vector,id:'linear-systems-02',goal:'x',concept_id:'linear-systems'},'t').length,3);
  const basis={kind:'course',goal:'B',concept_id:'homogeneous-systems',id:'homogeneous-systems-03'};
  assert.ok(notationKeys(basis,'').some(([name])=>name==='t'));
  assert.ok(notationKeys(basis,'').some(([name])=>name.startsWith('v')));
  assert.equal(notationKeys(basis,'x=s(').some(([name])=>name.startsWith('v')),false);
  assert.equal(notationKeys(basis,'v1=(1,2)').some(([name])=>name==='t'),false);
})


test('多个输出的名称按题目给出，不预填数值', () => {
  const task=(id,draft='')=>notationKeys({kind:'course',goal:'m',concept_id:'positive-definite',id},draft).map(x=>x[1]);
  assert.deepEqual(task('linear-systems-03'),['r(A)=','r([A|b])=']);
  assert.deepEqual(task('positive-definite-01'),['Δ₁=','Δ₂=']);
  assert.deepEqual(task('positive-definite-02'),['正=','负=','零=']);
  assert.deepEqual(task('positive-definite-03'),['正=','负=','零=']);
  assert.deepEqual(task('positive-definite-04'),['正定','非正定']);
  assert.deepEqual(task('positive-definite-04','p = '),['1','0']);
  assert.deepEqual(task('positive-definite-04','非正定'),[]);
})


test('特征多项式的幂次键跟随输入的字母，保留系数分隔键', () => {
  const task={kind:'course',goal:'c',concept_id:'eigenvalues',id:'eigenvalues-04'};
  const keys=text=>notationKeys(task,text).map(([,value])=>value);
  assert.deepEqual(keys(''),['t³','t²','t',',']);
  assert.deepEqual(keys('f(x)='),['x³','x²','x',',']);
  assert.deepEqual(keys('det(λI-A)='),['λ³','λ²','λ',',']);
  assert.deepEqual(keys('\\lambda'),['λ³','λ²','λ',',']);
  assert.deepEqual(notationKeys({...task,id:'linear-combination-01',concept_id:'linear-combination'},''),[]);
})


test('单元素乘积和带名称的连等式给出对应写法，不带原题答案', () => {
  const help='结果只有一个元素，可直接填一个数，也可写 AB = [数值]。';
  assert.equal(inputCue('product','A*B',help),help);
  assert.match(independentHint({kind:'det',id:'det-01',input_help:'原题数据'}),/算式 = 数值/);
  assert.match(inputCue('rank','rank(A)'),/秩为/);
});

test('正规方程的连等式分行排版，保留系数、目标和原来写出的分数', () => {
  for (const formula of ['(A.TA)⁻¹A.Tb','(A.T A)**(-1)*(A.T b)','(A.T*A)**-1*A.T*b']) {
    const x = readbackMatrix('x=' + formula + '=[[5/6],[3/2]]');
    assert.equal(x.shape,'2 行 × 1 列');
    assert.match(x.latex,/begin\{aligned\}x&=/);
    assert.ok(x.latex.includes('\\frac{5}{6}'));
    const p = readbackMatrix('p=A' + formula + '=[[0],[1],[1]]');
    assert.ok(p.latex.includes('p&=A('));
  }
  for(const text of ['p=(A.TA)⁻¹A.Tb=[[1],[2]]','x=(A.TA)⁻¹A.Tb+1=[[1],[2]]',
                     'x=(A.TA)⁻¹A.Tb=[[1,2]]','x=(A.TA)⁻¹A.Tb=[[1],[2]]=[[1],[3]]'])
    assert.equal(readbackMatrix(text),null);
});

test('投影题只提供本题可用的符号，按原稿光标位置插入', () => {
  const item={kind:'course', goal:'p', concept_id:'orthogonality'};
  const keys=id=>notationKeys({...item,id},'').map(pair=>pair[1]);
  assert.deepEqual(keys('orthogonality-02'),['u', ',', 'ᵀ']);
  assert.deepEqual(keys('orthogonality-03'),['A', 'a₁', 'a₂', ',']);
  assert.deepEqual(keys('orthogonality-01'),[]);
  assert.deepEqual(keys('orthogonality-04'),['x₁','x₂','Aᵀ',',']);
  const {value,caret}=insertSymbol('p=−a₁',2,2,keys('orthogonality-03')[2]);
  assert.equal(value,'p=a₂−a₁');
  assert.equal(caret,4);
});
