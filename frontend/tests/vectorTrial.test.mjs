import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pasteVector, vectorQuestion } from '../src/vectorTrial.ts';

const fixed = { matrix:'B=[7 0;5 4]', label:'B', order:2, symbol:'v', value:'7' };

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
