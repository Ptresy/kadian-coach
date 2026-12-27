import test from 'node:test';
import assert from 'node:assert/strict';
import { plainGrid, readableMath } from '../src/mathText.ts';

test('文字版保留列长度、余弦分母、行交换和特征多项式的次数', () => {
  for (const [source, text] of [
    [String.raw`(Ax)_{2}=7\ne 8=b_{2}`, '(Ax)₂=7≠8=b₂'],
    [String.raw`(Ax)_{3}=-\frac{1}{3}\ne \frac{1}{4}=b_{3}`, '(Ax)₃=-(1/3)≠(1/4)=b₃'],
    [String.raw`\lVert u\rVert=\sqrt{1^2+2^2}=\sqrt5`, '‖u‖=√(1²+2²)=√(5)'],
    [String.raw`\cos\theta=\frac{u\cdot v}{\lVert u\rVert\lVert v\rVert}`, 'cos θ=((u·v)/(‖u‖‖v‖))'],
    [String.raw`\|r\|_2^2=\frac{1}{6}`, '‖r‖₂²=(1/6)'],
    [String.raw`\det(\lambda I-B)=\lambda^{3}-4\lambda^{2}+3\lambda`,'det(λ I-B)=λ³-4λ²+3λ'],
    [String.raw`R_1\leftrightarrow R_2`, 'R₁↔R₂'],
    [String.raw`2\cdot\begin{vmatrix}1&2\\3&4\end{vmatrix}`, '2·det([[1, 2], [3, 4]])'],
    [String.raw`c_{1}=-\left(\left(-1\right)+4\right)=-3`, 'c₁=-((-1)+4)=-3'],
    [String.raw`\hat{x}^{\mathsf T}\hat{x}`,'x̂ᵀx̂'],
    [String.raw`Q=\frac{1}{\sqrt2}\begin{pmatrix}-1&1\\-1&-1\end{pmatrix}`, 'Q=(1/√(2))[[-1, 1], [-1, -1]]'],
    [String.raw`\sqrt{2}\left(1`, String.raw`\sqrt{2}\left(1`],
  ]) assert.equal(readableMath(source),text);
});

test('数字矩阵网格保持 1 到 6 行列的原始顺序，乘积和并排矩阵不拆开', () => {
  for (const name of ['bmatrix','pmatrix']) {
    for (let m=1; m<=6; m++) for (let n=1; n<=6; n++) {
      const nums=Array.from({length:m},(_,i)=>Array.from({length:n},(_,j)=>String((i+1)*10+j+1)));
      const source='B=\\begin{'+name+'}'+nums.map(r=>r.join('&')).join('\\\\[5pt]')+'\\end{'+name+'}';
      const plain=readableMath(source);
      assert.deepEqual(plainGrid(source,plain),{name:'B',rows:nums});
      assert.equal(plainGrid(source+','+source,plain+','+plain),undefined);
      assert.equal(plainGrid(plain,plain),undefined);
    }
  }
  const sample=String.raw`\begin{pmatrix}1&2\\3&4\end{pmatrix}`;
  for (const source of [sample+sample,'-1'+sample,'2'+sample,'Q=1/2'+sample,sample.replaceAll('pmatrix','vmatrix')])
    assert.equal(plainGrid(source,readableMath(source)),undefined);
});

test('手机文字版分清矩阵行列、行列式和双下标', () => {
  const values = [
    [String.raw`B=\begin{pmatrix}1&1\\1&-1\end{pmatrix}`, 'B=[[1, 1], [1, -1]]'],
    [String.raw`(QR)_{1,1}=-1\ne 1=B_{1,1}`, '(QR)[1,1]=-1≠1=B[1,1]'],
    [String.raw`R_{2,1}=1\ne 0`, 'R[2,1]=1≠0'],
    [String.raw`Q^TQ=I_2,\quad QR=A`, 'QᵀQ=I₂, QR=A'],
    [String.raw`\det(\lambda I-B)=\begin{vmatrix}\lambda - 2&-1\\1&\lambda + 2\end{vmatrix}`,
      'det(λ I-B)=det([[λ - 2, -1], [1, λ + 2]])'],
    [String.raw`\begin{pmatrix}\dfrac{1}{\sqrt{2}}&0\\[5pt]0&- \frac{\sqrt{3}}{2}\end{pmatrix}`,
      '[[(1/√(2)), 0], [0, -(√(3)/2)]]'],
    [String.raw`\frac{13}{6\sqrt{2}}`, '(13/(6√(2)))'],
    [String.raw`\frac{u_1^T a_3}{u_1^T u_1}`,'((u₁ᵀ a₃)/(u₁ᵀ u₁))'],
    [String.raw`\begin{aligned}x_1&=3\\[3pt]x_2&=-2\end{aligned}`,'x₁=3； x₂=-2'],
    [String.raw`\begin{gathered}Q=\begin{pmatrix}1\\0\end{pmatrix}\\R=\begin{pmatrix}1&2\end{pmatrix}\end{gathered}`,
      'Q=[[1], [0]]； R=[[1, 2]]'],
    [String.raw`A^{\mathsf T}A,\quad A^{\mathsf{T}}b`,'AᵀA, Aᵀb'],
  ];
  for (const [expression, expected] of values) assert.equal(readableMath(expression), expected);
});

test('无法完整表达的结构不改写，不吞掉未识别的单元格', () => {
  for (const expression of [
    String.raw`A=\begin{pmatrix}1&\frac12\\0&3\end{pmatrix}`,
    String.raw`A=\begin{pmatrix}1&2\\3&\end{pmatrix}`,
    String.raw`A=\begin{pmatrix}1&2\\3\end{pmatrix}`,
    String.raw`A=\begin{pmatrix}1&2\\0&1\end{bmatrix}`,
    String.raw`A=\begin{pmatrix}1&2\\0&1\end{pmatrix}\phantom{3}`,
    String.raw`\begin{vmatrix}1&2\end{vmatrix}`,
    String.raw`\begin{vmatrix}1&2&x\\3&4&5\end{vmatrix}`,
    String.raw`\begin{gathered}a=1\\\unknown{5}\end{gathered}`,
    String.raw`x=\frac{3}{2\sqrt{x}}`, String.raw`x=3\frac{1}{2}`,
  ]) assert.equal(readableMath(expression),expression);
});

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
