import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildQR } from '../src/qrTrial.ts';
const a = {label:'B', entries:[['1','1'],['1','-1']]};

test('按原行列输入，保留符号、根式和原矩阵名',()=>{
  const expect='B=[1 1;1 -1]，Q=1/√2 [-1 1;-1 -1]，R=[-√2 0;0 √2]，我的 QR 分解对吗？';
  assert.equal(buildQR(a,'Q＝1/sqrt(2) ［−1，1；-1，-1］','-√2 0\n0 √2').question,expect);
  assert.equal(buildQR(a,'1/√2 [[-1,1],[-1,-1]]','R=[-√2 0;0 √2]').question,expect);
  assert.equal(buildQR(a,'[1/(2√3)]','[1/2]').question,'B=[1 1;1 -1]，Q=[1/(2√3)]，R=[1/2]，我的 QR 分解对吗？');
  assert.match(buildQR(a,'0.7071 1;1 2','1 0;0 1').question,/0\.7071/);
});

test('缺项、错标签、模糊除法和整体系数错误均保留原稿，定位字段',()=>{
  assert.equal(buildQR(a,'R=[1]','1').field,'Q');
  assert.equal(buildQR(a,'1','Q=[1]').field,'R');
  for (const bad of ['','1 2;1','1,,2;3 4','x','[1','[1] + [2]','[ ]','1/0','1/0.0','1/√0','1/0√2','1/2√3','1/(2√0)','[1];','1 2 3 4 5','1;2;3;4;5','1\t\t1','[1] A=[1]','1/0 [1]','2**[1]']) {
    assert.equal(buildQR(a,bad,'1').field,'Q',bad);
    assert.equal(buildQR(a,'1',bad).field,'R',bad);
    assert.ok(buildQR(a,bad,'1').error,bad);
  }
  assert.match(buildQR(a,'1 2;3','1 2;3 4').error,/第 2 行/);
  assert.match(buildQR(a,'1','0 1;0 1/0').error,/第 2 行第 2 列/);
  const long=Array(4).fill(Array(4).fill('123456789/123456789').join(' ')).join(';');
  assert.match(buildQR({...a,entries:Array(4).fill(Array(4).fill('1000/9999'))},long,long).error,/800/);
});
