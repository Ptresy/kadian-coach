import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseGrid, offersFromWork, stageGrid, applyOffers, pendingTransfers } from '../src/paperResults.ts';

const number=label=>({label,kind:'number',points:2});
const matrix=(label,shape=[2,2])=>({label,kind:'matrix',shape,points:4});
const inv=matrix('A⁻¹');
const vector=matrix('指定特解',[3,1]);
const basis={...matrix('齐次基（按列填写）',[3,1]),kind:'basis'};
const work=(...parts)=>({kind:'work',parts});
const sheet=(work,cells=[])=>({work,cells});
const question=work(number('C₁₃'),number('C₃₃'),number('D'));
const offer=(q,text)=>offersFromWork(q,sheet(text)).offers;

test('only labelled final entries with a unique destination are proposed',()=>{
  const value=sheet('按第三列展开\nC_{13}=8，C₃₃＝−５；D = 19。');
  const plan=offersFromWork(question,value);
  assert.deepEqual(plan.offers.map(o=>o.cells),[['8'],['-5'],['19']]);
  assert.deepEqual(plan.offers.map(o=>o.line),[2,2,2]);
  const applied=applyOffers(question,value,plan.offers);
  assert.deepEqual(applied.cells,[['8'],['-5'],['19']]);
  assert.equal(value.cells.length,0);
  assert.equal(applied.work,value.work);
  assert.equal(offersFromWork(question,applied).offers.length,0);
  assert.deepEqual(pendingTransfers([question,question],{0:applied,1:value}),[1]);
});

test('different notation, same learner result, no guessing from the numerical key',()=>{
  for (const label of ['A^-1','A^{-1}','A⁻¹','inv(A)']) {
    const raw=label+'=[−5 2；3 −1]';
    assert.deepEqual(offer(work(inv),raw)[0].cells,['-5','2','3','-1']);
  }
  assert.deepEqual(offer(work(number('系数秩'),vector,basis),
    'rank(A)=2\n特解=(2,2,0)ᵀ\n齐次基=[2;1;-3]').map(o=>o.cells),[['2'],['2','2','0'],['2','1','-3']]);
  assert.deepEqual(offer(work(number('det(A)')),String.raw`所以 |A|=\frac{1}{2}。`)[0].cells,['1/2']);
  assert.deepEqual(offer(question,'C13=999\nC33=-99\nD=100000').map(o=>o.cells),[['999'],['-99'],['100000']]);
  assert.deepEqual(offer(work(number('Δ₂')),'Δ_2=−０．５０')[0].cells,['-0.5']);
});

test('never turn scratch, vague prose, alternatives or a proof into an assessed result',()=>{
  for (const text of ['8','8=8','1+7=8','算出 C13=8 吗','D=1/0','D=4²','D=2₁','D=3或4','D=3=4','C_{31}=8','不是D=19','D=','D=2,3','C13=8.','D=1 9']) {
    assert.deepEqual(offer(question,text),[],text);
  }
  const repeated=work(matrix('对应特征空间的一组基',[2,1]),matrix('对应特征空间的一组基',[2,1]));
  const ambiguous=offersFromWork(repeated,sheet('对应特征空间的一组基=(1,2)'));
  assert.equal(ambiguous.offers.length,0);
  assert.ok(ambiguous.issues.length);
  for (const kind of ['proof','choice','fill']) {
    assert.equal(offer({...question,kind},'C13=8').length,0);
  }
  assert.equal(offer(work({kind:'choice',label:'A',options:['是','否']}),'A=1').length,0);
});

test('conflicting lines and existing cells are preserved, even after an edit before accepting',()=>{
  const result=offersFromWork(question,sheet('C13=8\nC13=9\nD=19\nC33=-5',[[],['4']]));
  assert.deepEqual(result.offers.map(o=>o.part),[2]);
  assert.equal(result.issues.length,2);
  assert.equal(offer(question,'D=19\nD=19').length,1);
  assert.equal(offer(question,'D=19\nD=不确定').length,0);
  const newer=sheet('C13=8\nC13=9\nD=19\nC33=-5',[[],['4'],['20']]);
  assert.equal(applyOffers(question,newer,result.offers),null);
  assert.equal(applyOffers(question,sheet('D=15'),result.offers),null);
  assert.equal(applyOffers(question,sheet('D=19'),[]),null);
});

test('strict shapes for keyboard, pasted spreadsheet rows and recognized LaTeX matrices',()=>{
  for (const raw of ['[−5 2;3 -1]', '[[-5,2],[3,-1]]','−5\t2\n3\t-1','-5,2\r\n3,-1',
    String.raw`\begin{pmatrix}-5&2\\3&-1\end{pmatrix}`, '（−5，2；3，-1）']) {
    assert.deepEqual(parseGrid(raw,[2,2]),['-5','2','3','-1'],raw);
  }
  for(const raw of ['[−5 2;3]', '[−5,2,3,-1]', '[−5 2;3 -1;]', '[-5 2;3 -1)', '[-5 2;;3 -1]',
    '[−5 2;3 -1]^T','[-5 2;3 -1]?', '[−5,2,;3,-1]', '[-5 2;3 1/0]',
    String.raw`\begin{vmatrix}-5&2\\3&-1\end{vmatrix}`,String.raw`\begin{pmatrix}-5&2\\3&-1\end{bmatrix}`]) {
    assert.equal(parseGrid(raw,[2,2]),null,raw);
  }
  for(const raw of ['(2,2,0)ᵀ','(2,2,0)^T','[2;2;0]','2，2，0','[[2],[2],[0]]']){
    assert.deepEqual(parseGrid(raw,[3,1]),['2','2','0']);
  }
  assert.equal(parseGrid('[[2,2,0]]',[3,1]),null);
  assert.equal(parseGrid('[[2],[2],[0]]',[1,3]),null);
});

test('bulk preview applies only to empty cells and keeps typed equivalents verbatim',()=>{
  const q=work(inv);
  const previous=sheet('保留我的过程',[['-5.0','','3','']]);
  const prepared=stageGrid(q,previous,0,'[-5 2;3 -1]');
  assert.equal(prepared.offer.count,2);
  assert.deepEqual(applyOffers(q,previous,[prepared.offer]),sheet('保留我的过程',[['-5.0','2','3','-1']]));
  const wrong=stageGrid(q,previous,0,'[5 2;3 -1]');
  assert.ok(wrong.issue && !wrong.offer);
  assert.ok(!stageGrid(q,previous,0,'[5 2;3]').offer);
  assert.ok(!stageGrid(q,previous,0,'').offer);
});


test('multiline matrix environments keep their rows and line numbers',()=>{
  const q=work(inv,number('D'));
  const draft='消元\nA^{-1}=\\begin{pmatrix}\n-5 & 2 \\\\\n3 & -1\n\\end{pmatrix}\nD=19';
  assert.deepEqual(offer(q,draft).map(x=>[x.line,x.cells]),[[2,['-5','2','3','-1']],[6,['19']]]);
  assert.equal(offer(q,draft.replace('end{pmatrix}','end{bmatrix}')).some(x=>x.part===0),false);
  assert.deepEqual(offer(question,'D=0.50\nD=1/2').map(o=>o.cells),[['0.5']]);
  const same=stageGrid(work(inv),sheet('',[['1/2','','','']]),0,'[0.5 2; 3 -1]');
  assert.equal(same.offer.count,3);
  assert.equal(offer(question,'D=0.999999999999999999999\nD=1').length,0);
});

test('a partial spreadsheet row cannot slide its cells to fill a missing column',()=>{
  for(const raw of ['1\t2\n\t3\t4','1\t2\t\n3\t4','\t1\t2\n3\t4','1\t2\n3\t4\t','1\t2\n3\t\t4']){
    assert.equal(parseGrid(raw,[2,2]),null,raw);
  }
  assert.deepEqual(parseGrid('1\t2\r\n3\t4\r\n',[2,2]),['1','2','3','4']);
  assert.equal(offer(work(inv),'A^-1=[-5 2; 3 -1] 或其他').length,0);
});
