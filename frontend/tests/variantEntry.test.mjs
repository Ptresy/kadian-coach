import assert from 'node:assert/strict';
import test from 'node:test';
import { answerScroll, answerSpace } from '../src/writing.ts';

test('short answers stay compact, long answers are bounded by the keyboard and fixed rails', () => {
  assert.deepEqual(answerSpace(0, 720, 62, 655), { top:70, bottom:647, height:226 });
  assert.deepEqual(answerSpace(0, 380, 62, 315), { top:70, bottom:307, height:189 });
  assert.deepEqual(answerSpace(105, 280, 62, 655), { top:113, bottom:377, height:216 });
  assert.equal(answerSpace(0, 200, 62, 135).height, 76);
});

test('scroll only on overlap, using visual viewport coordinates', () => {
  const visible = answerSpace(0, 380, 62, 315);
  assert.equal(answerScroll(visible, {top:70, bottom:307}), 0);
  assert.equal(answerScroll(visible, {top:70, bottom:146}), 0);
  for (const start of [-123, 55, 598.5]) {
    const delta = answerScroll(visible, {top:start, bottom:start+189});
    assert.ok(start-delta >= visible.top && start+189-delta <= visible.bottom);
  }
  assert.equal(answerScroll(answerSpace(0, 50, 70, 90), {top:100, bottom:176}), 0);
});
