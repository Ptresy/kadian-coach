// Only format a learner's own work. The server remains the sole judge.
export type Shape = 'number' | 'statement' | [rows: number, columns: number | null];

export function numberText(input: string): string | null {
  const text = input.normalize('NFKC').trim().replaceAll('−', '-');
  const match = /^([+-]?\d+)(?:\s*\/\s*(\d+))?$/.exec(text);
  if (!match) return null;
  const n = Number(match[1]), d = Number(match[2] ?? 1);
  if (Math.abs(n) > 1e8 || d < 1 || d > 1e8) return null;
  return String(n) + (match[2] ? '/' + d : '');
}

export function starter(expr: string, value: string): string | null {
  if (expr === 'given') return 'A.T = A';
  const x = numberText(value);
  if (!x) return null;
  if (expr === 'row') return /^[1-9]\d*$/.test(x) ? 'R2 <- R2 - ' + x + '*R1' : null;
  return expr + ' = ' + x;
}

export function resultLine(goal: string, shape: Shape, cells: string[], width?: number): string | null {
  if (shape === 'statement') return cells[0]?.trim() || null;
  const values = cells.map(numberText);
  if (values.includes(null)) return null;
  if (shape === 'number') return values.length === 1 ? goal + ' = ' + values[0] : null;
  const [rows, fixed] = shape;
  const cols = fixed ?? width;
  if (!cols || !Number.isInteger(cols) || cols < 1 || (fixed === null && cols > rows)
      || values.length !== rows * cols) return null;
  const lines = Array.from({length: rows}, (_, i) =>
    '[' + values.slice(i * cols, (i + 1) * cols).join(',') + ']');
  return goal + ' = [' + lines.join(',') + ']';
}

type Insertion = { index: number; error: 'duplicate' | 'full' } | { index: number; steps: string[] };

export function planInsertion(steps: string[], line: string): Insertion {
  const compact = (s: string) => s.replace(/\s/g, '');
  const duplicate = steps.findIndex(s => compact(s) === compact(line));
  if (duplicate >= 0) return {index: duplicate, error: 'duplicate'};
  let index = steps.length;
  while (index > 0 && !steps[index - 1].trim()) index--;
  if (index >= 30) return {index: index - 1, error: 'full'};
  const next = steps.slice();
  next[index] = line;
  return {index, steps: next};
}

export function issueIndex(diagnosis: {first_issue: number | null} | null, dirty: boolean) {
  return dirty ? null : diagnosis?.first_issue ?? null;
}

export function inputCue(kind: string, goal: string) {
  if (kind === 'assumption') return '可以直接回答能否推出，也可以先写已知条件。';
  if (kind === 'row') return '可直接填变换后的矩阵，也可以先写 R2 ← R2 − 倍数×R1。';
  if (kind === 'product') return '每行放在一对方括号里。点「填格作答」可以逐格填写。';
  if (kind === 'rank') return '可直接填秩。想检查过程时，把中间等式另写一行。';
  if (!goal) return '逐行写数值等式，每行一步';
  return '接着上一行算时，可以用等号开头。省略的过程不会自动算对。';
}
