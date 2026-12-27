import assert from 'node:assert/strict';
import test from 'node:test';
import { drawing, readableColumns } from '../src/projection.ts';
import { matrixHistory, replyReview, nextQuestions } from '../src/aiChat.ts';

const first = 'u=(1,2)，v=(2,−3)，求u在v上的投影';
const turn = question => ({ question, answer:'不要附带上一轮回答' });
test('extra fraction spacing only affects stacked coordinates', () => {
  const plain = '\\begin{pmatrix}1\\\\2\\end{pmatrix}';
  const frac = '\\begin{pmatrix}\\frac{1}{2}\\\\-\\frac{2}{3}\\end{pmatrix}';
  const eq = '\\frac{2}{3}=' + plain + '\\\\' + frac;
  assert.equal(readableColumns(eq), eq.replace(frac,
    '\\begin{pmatrix}\\dfrac{1}{2}\\\\[5pt]-\\dfrac{2}{3}\\end{pmatrix}'));
});
test('vector operands come only from a continuous student question chain', () => {
  for (const prior of [first, 'u=(0,1)，v=(2,3)', 'α=[1;2]，β=[-1;2]，求内积', '求 (1，2) 在 (3，−1) 上的投影']) {
    for (const question of ['反过来呢？','求u在v上的投影','它们的夹角呢','求内积','是否正交','展开步骤','求u的模','那距离呢？'])
      assert.equal(matrixHistory(question,[turn(prior)]), prior, question);
  }
  const trail = [turn('换道题'),turn(first),turn('反过来呢？'),turn('求夹角')];
  assert.deepEqual(matrixHistory('复核上面的计算', trail), trail.slice(1).map(t=>t.question));
  assert.deepEqual(replyReview('free',trail,3), {...{question:'求夹角',reply:trail[3].answer},previous:[first,'反过来呢？']});
  assert.equal(matrixHistory('反过来呢', [turn(first),turn('我想换个话题')]),undefined);
  assert.equal(matrixHistory('那距离呢', [turn(first),turn('特征值是什么')]),undefined);
  assert.equal(matrixHistory('那它的秩呢', [turn(first)]),undefined);
  assert.equal(matrixHistory('求夹角', [turn('A=[1,2;3,4]')]),undefined);
  assert.equal(matrixHistory('求(1,2)的长度', [turn(first)]),undefined);
  assert.equal(matrixHistory('求内积', [turn(first),...Array(4).fill(turn('求夹角'))]),undefined);
  assert.ok(nextQuestions({title:'u 在 v 上的正交投影',state:'ok'},true).some(([,q])=>q==='反过来呢？'));
});

test('right angle and direction survive a single scale across all quadrants', () => {
  for (const [x,y] of [[1,0],[0,1],[1,2],[2,3],[-1,2],[-3,-2],[1,-1]]) {
    for(const sign of [1,-1,0]) {
      const data = {start:[x*sign-y,y*sign+x],direction:[x,y],foot:[x*sign,y*sign],sign};
      const {origin, foot, source, base, end, tip, square} = drawing(data);
      const dot = (end[0]-base[0])*(source[0]-foot[0])+(end[1]-base[1])*(source[1]-foot[1]);
      assert.ok(Math.abs(dot)<1e-8);
      const forward = (end[0]-base[0])*(foot[0]-origin[0])+(end[1]-base[1])*(foot[1]-origin[1]);
      assert.equal(Math.sign(forward) || 0, sign);
      assert.equal(tip.split(' ').length,3);
      assert.equal(square.split(' ').length,3);
      for(const [a,b] of [origin,foot,source,base,end])assert.ok(a>=13&&a<=243&&b>=13&&b<=155);
    }
  }
});

test('ill-conditioned or undefined sketches are omitted without changing the exact result', () => {
  const data = {start:[2,1],direction:[1,0],foot:[2,0],sign:1};
  for(const patch of [{direction:[0,0]}, {start:[0,0]}, {start:[2,0]}, {start:[2,1e-6]}, {foot:[1e-10,0]},
    {start:[2,NaN]}, {direction:[-Infinity,0]}, {foot:[]}, {sign:5}])
    assert.equal(drawing({...data,...patch}),undefined);
});
