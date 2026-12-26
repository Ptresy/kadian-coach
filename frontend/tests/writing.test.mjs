import test from 'node:test';
import assert from 'node:assert/strict';
import { insertSymbol, writingCue, editFormula, hasBlankSlot } from '../src/writing.ts';
import { independentHint, inputCue } from '../src/guideSteps.ts';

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
