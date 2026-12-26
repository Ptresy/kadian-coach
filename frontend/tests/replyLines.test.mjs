import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chatSnippet, replyLines } from '../src/aiChat.ts';

test('a bold result and a step title can each contain real formulas', () => {
  const input = '**结果为 \\(x=-2\\) 和 $y=1$**\r\n\r\n## 代回 \\(A^*\\)\n**检验 $A^*$**';
  const [result, title, check] = replyLines(input);
  assert.deepEqual(result.parts[0].children.map((x) => x.type), ['text', 'inline', 'text', 'inline']);
  assert.equal(result.parts[0].children[1].value, 'x=-2');
  assert.equal(title.kind, 'heading');
  assert.equal(title.gap, true);
  assert.equal(title.parts[1].value, 'A^*');
  assert.equal(check.parts[0].children[1].value, 'A^*');
  assert.equal(chatSnippet('**解得 $x=1$**\n## 回代检验'), '解得 x=1 回代检验');
});

test('a system with TeX row spacing stays in a single display block', () => {
  const body = '\\begin{cases}\nx+y=8\\\\[2mm]\nx-y=2\n\\end{cases}';
  for (const expr of ['\\[' + body + '\\]', '$$' + body + '$$']) {
    const rows = replyLines('列式得\n' + expr + '\n因此 $x=5$');
    assert.equal(rows.length, 3);
    assert.deepEqual(rows[1].parts, [{ type: 'block', value: body }]);
    assert.equal(rows[2].parts[1].type, 'inline');
  }
});

test('rendering preserves minus signs, malformed delimiters and inert markup', () => {
  const input = '- 3x = 6\n- $x$ 取负\n1. 行变换\n###\n**未闭合\n\\(待续\n<img src=x>\n[链接](#)\n#1';
  const rows = replyLines(input);
  assert.equal(rows.length, 9);
  assert.equal(rows[0].parts[0].value, '- 3x = 6');
  assert.equal(rows[1].parts[0].value, '- ');
  assert.equal(rows[1].parts[1].type, 'inline');
  assert.deepEqual(rows.slice(2).map((r) => r.parts[0].value), input.split('\n').slice(2));
  assert.equal(rows.some((r) => r.kind === 'heading'), false);
});

test('the math budget includes both nested and ordinary formulas, with a readable tail', () => {
  const input = ('**' + '$x$ '.repeat(80) + '**\n').repeat(4) + '最后一行';
  const rows = replyLines(input);
  const math = rows.flatMap((r) => r.parts.flatMap((p) => p.children || [p])).filter((p) => p.type === 'inline');
  assert.ok(math.length > 0 && math.length <= 60);
  assert.equal(rows.at(-1).parts[0].value, '最后一行');
  const long = '\\(' + 'x'.repeat(601) + '\\)';
  assert.deepEqual(replyLines(long)[0].parts, [{ type: 'text', value: long }]);
});
