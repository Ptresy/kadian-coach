import assert from 'node:assert/strict';
import test from 'node:test';
import { locateEquality } from '../src/writing.ts';

test('原稿等号按手机实际输入计数，兼容中文、全文符号和带数字的标签', () => {
  for (const [text, n, left, right] of [
    ['s=uᵀv=2=−2', 3, 's=uᵀv=2','−2'],
    ['答案是 8−3 ＝ 4', 1,'答案是 8−3','4'],
    ['🙋 第1步 x=(1,0)=(1,1)',2,'🙋 第1步 x=(1,0)','(1,1)'],
    ['x != 0 => p=2u=(1,2)',2,'x != 0 => p=2u','(1,2)'],
    ['a>=b, b<=c, 2=3',1,'a>=b, b<=c, 2','3'],
    ['u·v=1=0!=0',2,'u·v=1','0!=0'],
  ]) {
    const m=locateEquality(text,n);
    assert.equal(m.left,left);
    assert.equal(m.right,right);
    assert.equal(text[m.after-1],m.sign);
    assert.equal(text.slice(m.after).trimStart(),right);
  }
});

test('长原式取等号附近的上下文，光标偏移仍按未截取的原文计算', () => {
  const value='甲😀'.repeat(60)+'='+'一二三'.repeat(60);
  const hit=locateEquality(value,1);
  assert.equal(hit.after,value.indexOf('=')+1);
  assert.equal(hit.left,'…'+'甲😀'.repeat(9));
  assert.equal(hit.right,'一二三'.repeat(6)+'…');
  for (const n of [undefined,0,-1,1.2,2,NaN,12]) assert.equal(locateEquality('2=3',n),null);
  for (const t of ['a!=b','a=>b','a==b','a≤b','a>=b','2＝','＝4']) assert.equal(locateEquality(t,1),null);
});
