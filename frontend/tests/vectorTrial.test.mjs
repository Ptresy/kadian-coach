import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pasteVector, vectorQuestion } from '../src/vectorTrial.ts';

const fixed = { matrix:'B=[7 0;5 4]', label:'B', order:2, symbol:'v', value:'7' };

test('部分代回只带上有值的变量，明确的零和留空分开处理',()=>{
  const system={input:'x1+x2+x3=3, x2+x3=2',names:['x1','x2','x3'],claim:'解'};
  assert.deepEqual(vectorQuestion(system,[' ','','０']),{question:system.input+'，我算 x3=0 对吗？'});
  assert.deepEqual(vectorQuestion(system,['−１／２','', ' 2 ']),{question:system.input+'，我算 x1=-1/2，x3=2 对吗？'});
  assert.equal(vectorQuestion(system,['','','']).index,0);
  assert.equal(vectorQuestion(system,['','1/0','']).index,1);
  assert.equal(vectorQuestion(system,['1','3 4', '1']).index,1);
  for(const claim of ['唯一解','通解','全部解','一组解']){
    assert.equal(vectorQuestion({...system,claim},['1','','0']).index,1);
    assert.deepEqual(vectorQuestion({...system,claim},['1','2','0']),
      {question:system.input+'，我算 x1=1，x2=2，x3=0 是'+claim+'吗？'});
  }
});

test('explicitly quote the same matrix, symbol, signed fractions and λ', () => {
  assert.deepEqual(vectorQuestion(fixed,['−３ ／ ５','－１']), {
    question:'B=[7 0;5 4]，λ=7，v=(-3/5,-1) 对吗？'
  });
  assert.deepEqual(vectorQuestion({...fixed, value:null, symbol:'ξ'},['.6','＋1']), {
    question:'B=[7 0;5 4]，ξ=(.6,+1) 是B的特征向量吗？'
  });
  assert.ok('question' in vectorQuestion(fixed,['50000/5', '0/90000']));
  assert.ok('question' in vectorQuestion(fixed,['0.0001','0']));
});

test('do not evaluate input or guess missing and out-of-bounds coordinates', () => {
  for (const val of ['', '1/0','1/000', '1 2','x=3','--1','(2+3)','1e4','1.23456','1/10001','10001','0.0001/2','3/4/2','1，3']) {
    const result = vectorQuestion(fixed,['0',val]);
    assert.equal(result.index,1,val);
    assert.ok(result.reason);
  }
  assert.equal(vectorQuestion(fixed,['0']).index,0);
});

test('accept a single column or a coordinate tuple, never flatten a matrix', () => {
  assert.deepEqual(pasteVector('（３，−5）ᵀ',2), ['３','−5']);
  assert.deepEqual(pasteVector('[-2/3; 1;0]',3), ['-2/3','1','0']);
  assert.deepEqual(pasteVector('1 / 3\r\n0\r\n4\r\n.1',4), ['1 / 3','0','4','.1']);
  for(const s of ['(1,2,3)','[1;2]ᵀ','[1 2;3]','1,2;3','1;','x=(1,2)','[[1,2]]','1, 2,','1/2 + 3, 4']) {
    assert.equal(pasteVector(s,2),undefined,s);
  }
  assert.equal(pasteVector('1,2;3',3),undefined);
});

test('fit trials preserve the original right side and explicit residual sign', () => {
  const matrix='A=[1 0;1 1;1 2]，b=(1,2,4)';
  const input={matrix,order:2,symbol:'x',value:null,fit:'check_fit'};
  assert.equal(vectorQuestion(input,['５／６','3/2']).question,matrix+'，x=(5/6,3/2) 是最小二乘解吗？');
  assert.equal(vectorQuestion({...input,fit:'check_x'},['-1','2']).question,matrix+'，x=(-1,2) 对吗？');
  assert.equal(vectorQuestion({...input,order:3,symbol:'p',fit:'check_projection'},['1','2','3']).question,
               matrix+'，p=(1,2,3) 是列空间投影吗？');
  for(const [direction,sign] of [[-1,'Ax-b='],[0,''],[1,'b-Ax=']]){
    const r={...input,order:3,symbol:'r',fit:'check_residual',direction};
    assert.equal(vectorQuestion(r,['1/6','−1/3','1/6']).question,matrix+'，r='+sign+'(1/6,-1/3,1/6) 是残差吗？');
    assert.equal(vectorQuestion(r,['1/0','1','0']).index,0);
  }
});
