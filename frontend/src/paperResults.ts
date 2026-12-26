// Copy only results that the learner explicitly recorded. This module sees the
// public question and the current draft, never the key or the scoring API.
import { fields, type Answer, type Part, type Question, type Sheet } from './assessment.ts';
import { numberText } from './guideSteps.ts';

export type Offer = { part: number; cells: string[]; count: number; line: number; source: string };
type Preview = { offer?: Offer; issue?: string };
type Results = { offers: Offer[]; issues: string[] };

function widths(raw: string) {
  return raw.replace(/[！-～]/g, c => String.fromCharCode(c.charCodeAt(0) - 0xfee0))
    .replaceAll('−', '-').replaceAll('⁄', '/').replaceAll('、', ',').replace(/\r\n?/g, '\n').trim();
}

function scalar(raw: string) {
  const text = widths(raw);
  const frac = /^([+-]?)\\[dt]?frac\s*\{\s*([+-]?\d+)\s*}\s*\{\s*([+-]?\d+)\s*}$/.exec(text);
  if (!frac) return numberText(text);
  if (frac[1] && /^[+-]/.test(frac[2])) return null;
  return numberText(frac[1] + frac[2] + '/' + frac[3]);
}

function ratio(raw: string) {
  const [n, d] = raw.split('/');
  const places = n.split('.')[1]?.length || 0;
  return [BigInt(n.replace('.', '')), BigInt(d || 1) * 10n ** BigInt(places)];
}

function equal(a: string, b: string) {
  const x = scalar(a), y = scalar(b);
  if (!x || !y) return false;
  const [p, q] = ratio(x), [r, s] = ratio(y);
  return p * s === q * r;
}

function ungroup(text: string) {
  if ((text.startsWith('[') && text.endsWith(']')) ||
      (text.startsWith('(') && text.endsWith(')'))) return text.slice(1, -1).trim();
  return null;
}

// Only a flat vector can omit its direction. Preserve all explicit matrix
// dimensions, including a one-row matrix written with nested brackets.
export function parseGrid(raw: string, [rows, cols]: [number, number]): string[] | null {
  if (!raw || raw.length > 3000 || rows < 1 || cols < 1) return null;
  // A terminal tab is an empty spreadsheet cell, not optional whitespace.
  if (/(?:^|[\r\n;；(（[［\t]) *\t|\t *(?:$|[\r\n;；)）\]］])/.test(raw)) return null;
  let text = widths(raw);
  const latex = /^\\begin\{(p?matrix|bmatrix)}([\s\S]+)\\end\{\1}$/.exec(text);
  const transpose = /(?:ᵀ|\^(?:T|\{T\}))$/.test(text);
  if (transpose) {
    if (cols !== 1 || rows <= 1) return null;
    text = text.replace(/(?:ᵀ|\^(?:T|\{T\}))$/, '').trim();
    if (ungroup(text) === null) return null;
  }
  let pieces: string[];
  let fixed = !!latex;
  if (latex) {
    pieces = latex[2].trim().split(/\\\\/);
  } else {
    text = ungroup(text) ?? text;
    if (/^[[(]/.test(text)) {
      fixed = true;
      const groups = text.split(/(?<=[\])])\s*[,;]\s*(?=[[(])/);
      pieces = groups.map(row => ungroup(row) || '');
    } else {
      pieces = text.replace(/;[ \t]*\n/g, ';').split(/[;\n]/);
    }
  }
  if (transpose && (fixed || pieces.length !== 1)) return null;
  const grid = pieces.map(line => {
    const row = line.trim().replace(/[ ]*\/[ ]*/g, '/');
    const delimiter = latex ? '&' : row.includes('\t') ? '\t' : row.includes(',') ? ',' : / +/;
    return row.split(delimiter).map(scalar);
  });
  if (!fixed && cols === 1 && grid.length === 1 && grid[0].length === rows)
    return grid[0].every(Boolean) ? grid[0] as string[] : null;
  if (grid.length !== rows || grid.some(row => row.length !== cols || !row.every(Boolean))) return null;
  return grid.flat() as string[];
}

function candidate(q: Question, value: Answer, i: number, source: string, line: number): Preview {
  const part = q.parts[i];
  if (!part || part.kind === 'choice') return {};
  const text = source.replace(/^ *\\boxed\{([\s\S]+)} *$/, '$1');
  const cells = part.shape ? parseGrid(text, part.shape) : [scalar(text)];
  if (!cells || !cells.every(Boolean)) {
    const shape = part.shape;
    return { issue: shape
      ? part.label + ' 需要 ' + shape[0] + ' 行 ' + shape[1] + ' 列，请检查分隔符和每个数值。'
      : part.label + ' 没读到单个数值或分数，请手动填写。' };
  }
  const saved = fields(part, value.cells[i]);
  if (saved.some((v, j) => v.trim() && !equal(v, cells[j]!)))
    return { issue: part.label + ' 与已填内容不同，请手动核对。已填内容会保留。' };
  const count = saved.filter(v => !v.trim()).length;
  return count ? { offer: { part: i, line, source, count, cells: cells as string[] } } : {};
}

export function stageGrid(q: Question, value: Answer, i: number, text: string): Preview {
  if (q.kind !== 'work' || !q.parts[i]?.shape || !text.trim()) return {};
  const preview = candidate(q, value, i, text, 0);
  return preview.offer || preview.issue ? preview : { issue: '这一组已填完整，无需重复填入。' };
}

function key(text: string) {
  return widths(text).replace(/\s/g, '').replace(/[₀-₉]/g, c => String(c.charCodeAt(0) - 0x2080))
    .replace(/_(?:\{(\d+)}|(\d+))/g, '$1$2').replaceAll('⁻¹', '^-1')
    .replace(/\^\{(-?\d+)}/g, '^$1').replace(/\\(det|Delta)\b/g, (_, cmd) => cmd === 'det' ? 'det' : 'Δ');
}

function names(part: Part) {
  const label = key(part.label);
  const shorter = label.replace(/\((?:列向量|按列填(?:写)?)\)$/, '');
  const aliases: Record<string, string[]> = {
    'A^-1': ['inv(A)'], 'det(A)': ['|A|', 'detA'], 'det(B)': ['|B|','detB'],
    '系数秩': ['rank(A)', 'r(A)'], '系数矩阵的秩': ['rank(A)', 'r(A)'],
    '指定特解': ['特解'], '投影矩阵P': ['P'], '右上块X': ['X'], '对称矩阵A': ['A'], 'Y=AX': ['Y'],
  };
  return new Set([label, shorter, ...(aliases[shorter] || [])]);
}

// A separator inside a vector is not the start of a new assignment. Keep
// stray alternatives like D=2,3 in the value so they cannot become D=2.
function assignments(work: string) {
  const items: { name: string; source: string; line: number }[] = [];
  let start = 0, line = 1, first = 1, depth = 0;
  const text = work.replace(/\r\n?/g, '\n').replace(/[＝，；]/g, c => String.fromCharCode(c.charCodeAt(0) - 0xfee0));
  for (let i = 0; i <= text.length; i++) {
    const c = text[i];
    if (c === '\\' && text.startsWith('\\begin{', i)) depth++;
    if (c === '\\' && text.startsWith('\\end{', i)) depth = Math.max(0, depth - 1);
    if ('[（(［{'.includes(c)) depth++;
    if (']）)］}'.includes(c)) depth = Math.max(0, depth - 1);
    if (c === '\n') line++;
    if (i < text.length && (depth || (c !== '\n' &&
      (!',;、'.includes(c) || !/^[^,;、\n=]{1,80}=/.test(text.slice(i + 1)))))) continue;
    const entry = text.slice(start, i).trimStart().replace(/。 *$/, '').replace(/^(?:所以|因此|故|结果[：:]|∴)\s*/, '');
    const eq = entry.indexOf('=');
    if (eq > 0) items.push({ name: key(entry.slice(0, eq)), source: entry.slice(eq + 1), line: first });
    first = line;
    start = i + 1;
  }
  return items;
}

export function offersFromWork(q: Question, value: Answer): Results {
  const offers: Offer[] = [], issues = new Set<string>();
  if (q.kind !== 'work' || !value.work.trim() || value.work.length > 3000) return { offers, issues: [] };
  const labels = q.parts.map(names);
  const entries = assignments(value.work);
  q.parts.forEach((part, i) => {
    if (part.kind === 'choice') return;
    const lines = entries.filter(item => labels[i].has(item.name));
    if (!lines.length) return;
    if (lines.some(item => labels.some((set, j) => i !== j && set.has(item.name)))) {
      issues.add(part.label + ' 对应多个小问，请逐项填写。');
      return;
    }
    const first = candidate(q, value, i, lines[0].source, lines[0].line);
    if (first.issue) {
      issues.add(first.issue);
      return;
    }
    for (const other of lines.slice(1)) {
      const next = candidate(q, value, i, other.source, other.line);
      if (next.issue || first.offer?.cells.some((x, k) => !equal(x, next.offer?.cells[k] || ''))) {
        issues.add(part.label + ' 有多处写法，无法确认一致，请手动核对。');
        return;
      }
    }
    if (first.offer) offers.push(first.offer);
  });
  return { offers, issues: [...issues] };
}

export function applyOffers(q: Question, value: Answer, offers: Offer[]): Answer | null {
  if (!offers.length || new Set(offers.map(o => o.part)).size !== offers.length) return null;
  const cells = q.parts.map((part, i) => fields(part, value.cells[i]));
  const current = offers.some(o => o.line) ? offersFromWork(q, value).offers : [];
  for (const offer of offers) {
    const { part, source, line } = offer;
    const fresh = line ? current.find(o => o.part === part) : stageGrid(q, value, part, source).offer;
    if (!fresh || fresh.line !== line || fresh.source !== source || fresh.count !== offer.count ||
      fresh.cells.some((x, i) => x !== offer.cells[i])) return null;
    cells[part] = cells[part].map((v, j) => v.trim() ? v : fresh.cells[j]);
  }
  return { cells, work: value.work };
}

export const pendingTransfers = (questions: Question[], answers: Sheet['answers']) =>
  questions.flatMap((q, i) => answers[i] && offersFromWork(q, answers[i]).offers.length ? [i] : []);
