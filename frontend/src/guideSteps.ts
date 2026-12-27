// Only format a learner's own work. The server remains the sole judge.
export type Shape = 'number' | 'statement' | [rows: number, columns: number | null];

export function numberText(input: string): string | null {
  // Translate only keyboard-width variants. NFKC would silently turn 2² into 22.
  const text = input.trim().replace(/[０-９＋－／．]/g, ch =>
    String.fromCharCode(ch.charCodeAt(0) - 0xfee0)).replaceAll('−', '-');
  if (text.length > 32) return null;
  const decimal = /^([+-]?)(\d*)\.(\d+)$/.exec(text);
  if (decimal) {
    const whole = (decimal[2] || '0').replace(/^0+(?=\d)/, '');
    const tail = decimal[3].replace(/0+$/, '');
    if (+whole > 1e8 || (+whole === 1e8 && tail)) return null;
    const sign = decimal[1] === '-' && (whole !== '0' || tail) ? '-' : '';
    return sign + whole + (tail ? '.' + tail : '');
  }
  const match = /^([+-]?\d+)(?:\s*\/\s*([+-]?\d+))?$/.exec(text);
  if (!match) return null;
  const n = Number(match[1]), d = Number(match[2] ?? 1);
  if (Math.abs(n) > 1e8 || !d || Math.abs(d) > 1e8) return null;
  return String(d < 0 ? -n : n) + (match[2] ? '/' + Math.abs(d) : '');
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
  const result = shape === 'number' ? cells.length === 1 && numberText(cells[0]) : matrixText(shape,cells,width);
  return result ? goal + ' = ' + result : null;
}

export function matrixText(shape: [number, number|null], cells: string[], width?: number): string | null {
  const values = cells.map(numberText);
  if (values.includes(null)) return null;
  const [rows, fixed] = shape;
  const cols = fixed ?? width;
  if (!cols || !Number.isInteger(cols) || cols < 1 || (fixed === null && cols > rows)
      || values.length !== rows * cols) return null;
  const lines = Array.from({length: rows}, (_, i) =>
    '[' + values.slice(i * cols, (i + 1) * cols).join(',') + ']');
  return '[' + lines.join(',') + ']';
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

export function inputCue(kind: string, goal: string, help?: string) {
  if (kind === 'course' && help) return help;
  if (kind === 'assumption') return '可以直接回答能否推出，也可以先写已知条件。';
  if (kind === 'row') return '可直接填变换后的矩阵，空格分列，分号或回车分行。也可以先写 R2 ← R2 − 倍数×R1。';
  if (kind === 'product' && help?.includes('一个元素')) return help;
  if (kind === 'product') return '矩阵用方括号，空格分列，分号或回车分行。也可以点「填格作答」。';
  if (kind === 'rank') return '直接填数，或写「秩为…」。想检查过程时，把中间等式另写一行。';
  if (kind === 'det') return '直接填数，或写「行列式为…」。写连等式时用 |A| 开头，换行后可接着写等号。';
  if (!goal) return '逐行写数值等式，每行一步';
  return '接着上一行算时，可以用等号开头。省略的过程不会自动算对。';
}

export function independentHint(ex?: {kind:string; id:string; input_help:string}) {
  if (ex?.kind === 'assumption') return '填“能”或“不能”，判断给出的矩阵能否求逆。';
  if (ex?.kind === 'course' && ['linear-systems-02','linear-combination-03'].includes(ex.id)) {
    const symbol = ex.id === 'linear-systems-02' ? 'x' : 'c';
    return '可以直接填三个分量，也可写「取 '+symbol+'₃=…，'+symbol+'=(…, …, …)」。带参数时会核对常数项和方向。';
  }
  if (ex?.kind === 'course' || ex?.id === 'product-06') {
    return ex.input_help.replace('分行写时用', '也可用').replace('分行写 λ', '写 λ');
  }
  if (ex?.kind === 'row' || ex?.kind === 'product') return '矩阵用方括号，空格分列，分号或回车分行。';
  if (ex?.kind === 'rank') return '填一个数，也可写「秩为…」或 rank(A) = 数值。';
  if (ex?.kind === 'det') return '填一个数，或写 |A| = 算式 = 数值。连等式中每一步都要相等。';
  return '填写这道题的最终结果。';
}
