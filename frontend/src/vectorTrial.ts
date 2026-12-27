/** Turn a small list of user-entered numbers into one explicit check request. */
export type TrialVector = {
  matrix: string;
  label: string;
  symbol: string;
  order: number;
  value: string | null;
  entries: string[];
  comparison: [string, string][];
  fit?: 'check_x' | 'check_fit' | 'check_exact' | 'check_projection' | 'check_residual';
  direction?: -1 | 0 | 1;
};

export type SystemFields = { input: string; names: string[]; entries: string[]; claim: string };
type VectorQuestion = { question: string } | { index: number; reason: string };

function gcd(a: number, b: number): number {
  return b ? gcd(b, a % b) : a;
}

export function vectorQuestion(trial: TrialVector | SystemFields, entries: string[]): VectorQuestion {
  const order = 'names' in trial ? trial.names.length : trial.order;
  if (entries.length !== order || order < 1 || order > 4)
    return { index: 0, reason: '请核对向量的分量个数。' };
  const values: string[] = [];
  for (const [index, text] of entries.entries()) {
    const value = text.trim().replace(/[０-９]/g, c => String(c.charCodeAt(0) - 0xff10))
      .replace(/[−－]/g, '-').replaceAll('＋','+').replaceAll('．','.').replaceAll('／','/').replace(/\s*\/\s*/g,'/');
    if (!value && 'names' in trial) { values.push(''); continue; }
    if (!value) return { index, reason: '还没有填。分量可以是 0。' };
    const match = /^([+-]?)(\d{1,5}(?:\.\d{1,4})?|\.\d{1,4})(?:\/(\d{1,5}))?$/.exec(value);
    if (!match) return { index, reason: '请填整数、有限小数或分数，例如 -1/2。' };
    if (match[3] && Number(match[3]) === 0) return { index, reason: '分母不能为 0。' };
    // The parser accepts rationals with |numerator| and denominator <= 10000
    // after reduction. All of these intermediate integers are safely exact.
    const decimals = (match[2].split('.')[1] || '').length;
    const numerator = Number(match[2].replace('.', ''));
    const denominator = 10 ** decimals * Number(match[3] || 1);
    const divisor = gcd(numerator, denominator);
    if (Math.max(numerator, denominator) > divisor * 10000)
      return { index, reason: '请化简到分子绝对值与分母都不超过 10000 的分数。' };
    values.push(value);
  }
  if ('names' in trial) {
    const written = values.flatMap((v,i)=>v ? [trial.names[i]+'='+v] : []);
    if (!written.length) return {index:0, reason:'请至少填一个值，其他可以留空。'};
    const scope = trial.claim !== '解';
    if (scope && written.length < order)
      return {index:values.indexOf(''), reason:'要核对“'+trial.claim+'”，请先填全各个值。'};
    const question = trial.input+'，我算 '+written.join('，')+(scope?' 是'+trial.claim+'吗？':' 对吗？');
    if (question.length > 800) return {index:0, reason:'原题较长，请返回修改，先精简一下方程。'};
    return {question};
  }
  const vector = trial.symbol + '=(' + values.join(',') + ')';
  if (trial.fit) {
    const direction = trial.direction === -1 ? 'Ax-b=' : trial.direction === 1 ? 'b-Ax=' : '';
    const clause = {
      check_x: vector + ' 对吗？',
      check_exact: vector + ' 是原方程的精确解吗？',
      check_fit: vector + ' 是最小二乘解吗？',
      check_projection: vector + ' 是列空间投影吗？',
      check_residual: 'r=' + direction + '(' + values.join(',') + ') 是残差吗？',
    }[trial.fit];
    return { question: trial.matrix + '，' + clause };
  }
  const clause = trial.value === null ? vector + ' 是' + trial.label + '的特征向量吗？'
    : 'λ=' + trial.value + '，' + vector + ' 对吗？';
  return { question: trial.matrix + '，' + clause };
}

export function pasteVector(raw: string, order: number): string[] | undefined {
  if (!raw || raw.length > 144 || order < 2 || order > 4) return;
  const text = raw.trim().replace(/[（]/g,'(').replace(/[）]/g,')');
  const grouped = /^(?:\(([^()\[\]]+)\)|\[([^()\[\]]+)\])(?:ᵀ|\^T)?$/.exec(text);
  const inner = grouped ? grouped[1] || grouped[2] : text;
  if (/[\[\](){}=]/.test(inner)) return;
  if (grouped && /[;；\n]/.test(inner) && /(?:ᵀ|\^T)$/.test(text)) return;
  if (/[;；\n]/.test(inner) && /[,，、]/.test(inner)) return;
  const cells = inner.split(/[,，、;；\n]/).map(value => value.trim());
  if (cells.length !== order || cells.some(value=>!value || value.length > 20 || /\s/.test(value.replace(/\s*[/／]\s*/g,'')))) return;
  return cells;
}
