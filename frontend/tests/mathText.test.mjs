import test from 'node:test';
import assert from 'node:assert/strict';
import { readableMath } from '../src/mathText.ts';

test('plain math preserves numeric grouping and the direction of row operations', () => {
  for (const [input, plain] of [
    [String.raw`x=1,\quad y=2`, 'x=1, y=2'],
    [String.raw`x_{12}=\frac{3}{2},\quad x_{2}=-\dfrac{1}{4}`, 'x₁₂=(3/2), x₂=-(1/4)'],
    [String.raw`R_{2}\leftarrow R_{2}-2R_{1}`, 'R₂←R₂-2R₁'],
    [String.raw`A^{\top}A \ne A^{-1}`, 'AᵀA ≠A⁻¹'],
    [String.raw`\lambda=1\pm\sqrt{2}`, 'λ=1±√(2)'],
  ]) assert.equal(readableMath(input), plain);
});

test('numeric matrices and columns remain distinct without the typesetter', () => {
  assert.equal(readableMath('A=\\left[\\begin{matrix}2 & -1\\\\0 & 1\\end{matrix}\\right]'), 'A=[[2, -1], [0, 1]]');
  assert.equal(readableMath('x=\\begin{bmatrix}1\\\\\\frac{1}{2}\\end{bmatrix}'), 'x=[[1], [(1/2)]]');
  assert.equal(readableMath('x=\\begin{bmatrix}1&2\\end{bmatrix}'), 'x=[[1, 2]]');
});

test('unknown commands, mixed numbers and ragged matrices retain all original text', () => {
  for (const value of ['x=3', 'A_{x}=\\sqrt{a+b}', '5\\frac{1}{2}', '\\quad\\text{abc}',
    '\\begin{bmatrix}1&2\\\\3\\end{bmatrix}', '\\frac{1}{2}+\\frac{a}{b}',
    '\\constructor\\times 3', '\\x\\qquad x=2', '\\left[\\begin{matrix}1 & x\\end{matrix}\\right]',
    '\\lambda' + 'z'.repeat(2600)]) {
    assert.equal(readableMath(value), value);
  }
});
