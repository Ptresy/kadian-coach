/** Leave space below the pinned givens for the answer and the navigation keys. */
export function questionSpace(available: number) {
  return Math.max(48, Math.floor(Math.min(220, available * 0.44, available - 150)));
}

export function watchHeader(resize: () => void) {
  const header = document.querySelector('.topbar');
  // The property can exist with a non-callable value in an embedded view.
  // Callers already listen to viewport resize independently.
  if (!header || typeof ResizeObserver !== 'function') return () => {};
  const watcher = new ResizeObserver(resize);
  watcher.observe(header);
  return () => watcher.disconnect();
}

/** Bounds in layout viewport coordinates. Keep room for long-answer navigation. */
export function answerSpace(offset: number, height: number, header: number, rail: number) {
  const top = Math.max(offset, header) + 8;
  const bottom = Math.min(offset + height, rail) - 8;
  return { top, bottom, height: Math.max(76, Math.min(226, Math.floor(bottom - top) - 48)) };
}

export function answerScroll(space: ReturnType<typeof answerSpace>, rect: { top: number; bottom: number }) {
  if (space.bottom <= space.top || (rect.top >= space.top && rect.bottom <= space.bottom)) return 0;
  const spare = space.bottom - space.top - (rect.bottom - rect.top);
  return rect.top - space.top - Math.max(0, spare / 2);
}

/** Use the ordinal in the server verdict but locate it in the original UTF-16 text.
 * Do not treat an inequality or an implication as a broken equality. */
export function locateEquality(text: string, position?: number) {
  if (!Number.isInteger(position) || !position || position < 1 || position > 12) return null;
  const marks = [...text.matchAll(/[=＝]/gu)].filter(m =>
    !/[!！<>＜＞=＝]/.test(text[m.index - 1] ?? '') && !/[=＝>＞]/.test(text[m.index + 1] ?? ''));
  const mark = marks[position - 1];
  if (!mark) return null;
  const left = Array.from(text.slice(0, mark.index).trimEnd());
  const right = Array.from(text.slice(mark.index + 1).trimStart());
  if (!left.length || !right.length) return null;
  return {
    after: mark.index + 1, sign: mark[0],
    left: (left.length > 18 ? '…' : '') + left.slice(-18).join(''),
    right: right.slice(0, 18).join('') + (right.length > 18 ? '…' : ''),
  };
}

export function hasBlankSlot(text: string) {
  if (/(?:[_^]|\\(?:hat|sqrt|frac))\s*\{\s*\}/.test(text)) return true;
  // Find the denominator even when the selected numerator contains groups.
  for (const m of text.matchAll(/\\frac\s*\{/g)) {
    let depth = 1;
    for (let i = m.index + m[0].length; i < text.length; i++) {
      if (text[i] === '\\') { i++; continue; }
      if (text[i] === '{') depth++;
      if (text[i] === '}' && --depth === 0) {
        if (/^\s*\{\s*\}/.test(text.slice(i + 1))) return true;
        break;
      }
    }
  }
  return false;
}

/** Apply an explicit edit to the selection. Never infer an absent operator. */
export function editFormula(value: string, start: number, end: number, mark: string) {
  const selected = value.slice(start, end);
  const group = ['_', '^', '\\hat', '\\sqrt', '\\frac'].includes(mark);
  const piece = group ? mark + '{' + selected + '}' + (mark === '\\frac' ? '{}' : '') : mark;
  const caret = !group ? piece.length : !selected ? mark.length + 1 : piece.length - Number(mark === '\\frac');
  return { value: value.slice(0, start) + piece + value.slice(end), caret: start + caret };
}

export function insertSymbol(value: string, start: number, end: number, symbol: string, limit = 800) {
  const next = value.slice(0, start) + symbol + value.slice(end);
  return next.length > limit ? null : { value: next, caret: start + symbol.length };
}

type WritingExercise = { id?: string; kind: string; goal: string; concept_id: string; matrices?: { A?: number[][] } };

// Only the canonical output of the server can become a typeset family.
// Each numeric column goes through the same strict readback as an ordinary matrix.
function readbackFamily(reading: string): {shape: string; latex: string} | null {
  if (!/^[xvc]=/.test(reading) || !reading.includes('*[[')) return null;
  const [expr, condition, extra] = reading.slice(2).split(/,(?=[kstcαβ][1-4]?≠0)/);
  if (extra) return null;
  const terms = expr.split('+');
  if (terms.length > 5 || (condition && terms.length !== 1)) return null;
  const params = new Set<string>();
  const parts: string[] = [];
  let height = '';
  for (const [i, term] of terms.entries()) {
    const match = /^(?:([kstcαβ][1-4]?)\*)?(\[\[[\d.,/\[\]-]+\]\])$/.exec(term);
    if (!match || (!i && !!match[1] !== !!condition) || (i && !match[1])) return null;
    const raw = match[2];
    const column = readbackMatrix('A=' + raw);
    if (!column || !column.shape.endsWith('× 1 列') || (height && height !== column.shape)) return null;
    height = column.shape;
    const key = match[1];
    if (key && (params.has(key) || (condition && condition !== key + '≠0'))) return null;
    if (key) params.add(key);
    const symbol = (key || '').replace('α','\\alpha ').replace('β','\\beta ').replace(/[1-4]/,'_{$&}');
    parts.push(symbol + column.latex.slice(2));
    if (condition) parts.push(',\\quad ' + symbol + '\\ne 0');
  }
  if (!params.size) return null;
  return {shape: condition ? '参数非零' : params.size + ' 个参数', latex: reading[0] + '=' + parts.join(condition ? '' : '+')};
}

function readbackNormalEquation(reading: string): {shape: string; latex: string} | null {
  const parts = reading.split('=').map(s => s.trim());
  if (parts.length !== 3 || !/^[xp]$/.test(parts[0]) || !parts[2].startsWith('[[')) return null;
  const formula = /^(A\*?)?\(A\.T\*?A\)(?:\*\*-1|\*\*\(-1\)|⁻¹)\*?(?:A\.T\*?b|\(A\.T\*?b\))$/.exec(parts[1].replace(/\s/g, ''));
  if (!formula || !!formula[1] !== (parts[0] === 'p')) return null;
  const column = readbackMatrix(parts[0] + '=' + parts[2]);
  if (!column || !column.shape.endsWith('× 1 列')) return null;
  const expression = (formula[1] ? 'A' : '') + '(A^{\\mathsf T} A)^{-1} A^{\\mathsf T} b';
  return {
    shape: column.shape,
    latex: '\\begin{aligned}' + parts[0] + '&=' + expression + '\\\\[0.45em]&=' + column.latex.slice(2) + '\\end{aligned}',
  };
}

// Only typeset a complete numeric matrix, exactly as grouped by the grader.
// Leave general expressions and incomplete rows in their original notation.
export function readbackMatrix(reading: string) {
  if (reading.length > 800) return null;
  if (/^[xp]\s*=/.test(reading) && reading.includes('A.T')) return readbackNormalEquation(reading);
  if (reading.includes('*[[')) return readbackFamily(reading);
  const match = /^([A-Za-z]|A\*B)=\[\[(.+)\]\]$/.exec(reading);
  if (!match) return null;
  const rows = match[2].split(/\]\s*,\s*\[/).map(row => row.split(',').map(x => x.trim()));
  const width = rows[0].length;
  if (rows.length > 6 || width > 6 || rows.some(row => row.length !== width)) return null;
  const body: string[] = [];
  for (const row of rows) {
    const cells: string[] = [];
    for (const cell of row) {
      const number = /^([-+]?)((?:\d+(?:\.\d*)?|\.\d+))(?:\/([1-9]\d*))?$/.exec(cell);
      if (!number) return null;
      cells.push(number[3] ? number[1] + '\\frac{' + number[2] + '}{' + number[3] + '}' : cell);
    }
    body.push(cells.join('&'));
  }
  // Leave room between denominators and the next row's numerators on a phone.
  const separator = body.some(row => row.includes('\\frac')) ? '\\\\[0.45em]' : '\\\\';
  return {
    shape: rows.length + ' 行 × ' + width + ' 列',
    latex: match[1].replace('*', '') + '=\\begin{bmatrix}' + body.join(separator) + '\\end{bmatrix}',
  };
}

// Only called for parsed equalities. Do not infer new grouping, simplify a
// calculation, or accept arbitrary markup from the original line.
export function readbackArithmetic(reading: string) {
  if (reading.length > 240 || !/[*/]/.test(reading) || /(\*\*|\/\/)/.test(reading)) return null;
  const parts = reading.split('=');
  if (parts.length < 2 || parts.length > 6) return null;
  const expressions: string[] = [];
  for (const source of parts) {
    const value = source.trim();
    if (value === 'det(A)') { expressions.push('\\det(A)'); continue; }
    if (value === 'rank(A)') { expressions.push('\\operatorname{rank}(A)'); continue; }
    if (value === 'd' || value === 'r') { expressions.push(value); continue; }
    if (!/^[0-9+*/(). -]+$/.test(value) || !/\d/.test(value) || /[\d.]\s+[\d.]|\.\./.test(value)) return null;
    let depth = 0;
    for (const ch of value) {
      if (ch === '(') depth++;
      if (ch === ')' && --depth < 0) return null;
    }
    if (depth) return null;
    const shown = value
      .replace(/^([+-]?\d+)\/([1-9]\d*)$/, '\\frac{$1}{$2}')
      .replace(/\(\(([+-]?\d+)\)\/\(([+-]?\d+)\)\)/g, '\\frac{$1}{$2}')
      .replaceAll('*', '\\times ');
    expressions.push(shown);
  }
  return { shape: '算式', latex: expressions.join('=') };
}

export function notationKeys(exercise: WritingExercise | undefined, draft: string): [string, string][] {
  if (!exercise || exercise.kind !== 'course') return [];
  const { goal, concept_id } = exercise;
  switch (exercise.id) {
    case 'orthogonality-02': return [['u','u'], [',',','], ['转置 ᵀ','ᵀ']];
    case 'orthogonality-03': return [['A','A'], ['a₁','a₁'], ['a₂','a₂'], [',',',']];
    case 'orthogonality-04': return [['x₁','x₁'], ['x₂','x₂'], ['Aᵀ','Aᵀ'], [',',',']];
    case 'eigenvalues-04': {
      const variable = /λ|\\lambda/.test(draft) ? 'λ' : draft.includes('x') ? 'x' : 't';
      return [variable + '³', variable + '²', variable, ','].map(value => [value, value]);
    }
    case 'linear-systems-03': return [['r(A)=','r(A)='], ['r([A|b])=','r([A|b])=']];
    case 'positive-definite-01': return [['Δ₁=','Δ₁='], ['Δ₂=','Δ₂=']];
    case 'positive-definite-02':
    case 'positive-definite-03': return [['正=','正='], ['负=','负='], ['零=','零=']];
    case 'positive-definite-04': {
      if (!draft.trim()) return [['正定','正定'], ['非正定','非正定']];
      if (/^\s*p\s*[=＝]\s*$/.test(draft)) return [['正定 (1)','1'], ['非正定 (0)','0']];
      return [];
    }
  }
  if ((goal === 'v' && ['eigenvectors','homogeneous-systems'].includes(concept_id)) ||
      exercise.id === 'linear-independence-02') {
    const parameter = draft.match(/(?:^|[^A-Za-zαβ])([kstαβ](?:[1-4]|[₁-₄])?)(?![a-zA-Z\d_])/)?.[1] || 't';
    const keys: [string, string][] = [[parameter,parameter], [',',','], ['转置 ᵀ','ᵀ']];
    if (draft.includes(parameter) && !/(≠|!=|\\ne)/.test(draft))
      keys.push([parameter + '≠0', (/[,，;；]\s*$/.test(draft) ? '' : ',') + parameter + '≠0']);
    return keys;
  }
  if (['linear-systems-02','linear-combination-03'].includes(exercise.id || ''))
    return [['t','t'], [',',','], ['转置 ᵀ','ᵀ']];
  const roots = goal === 'L' && concept_id === 'eigenvalues';
  const columns = ['P', 'N', 'B'].includes(goal) &&
    ['diagonalization', 'basis-dimension', 'homogeneous-systems', 'eigenvectors', 'linear-independence'].includes(concept_id);
  if (!roots && !columns) return [];
  const prefix = roots ? 'λ' : 'v';
  const normalized = draft.replaceAll('\\lambda', 'λ').replace(/[₁-₆]/g, c => String(c.charCodeAt(0) - 0x2080));
  const used = new Set(Array.from(normalized.matchAll(/([vλ])_?\{?([1-6])\}?\s*[=＝]/g))
    .filter(m => m[1] === prefix).map(m => m[2]));
  const a = exercise.matrices?.A;
  const limit = a?.length ? Math.max(a.length, a[0]?.length || 0) : 6;
  if (roots && limit === 2 && !used.size) {
    if (!draft.trim()) return [['λ₁=', 'λ1='], ['λ=', 'λ='], [',', ','], ['二重', '（二重）']];
    if (/^\s*λ\s*[=＝]\s*$/.test(normalized)) return [['±','±']];
    if (/^\s*λ\s*[=＝]\s*[-−+]?(?:\d+(?:\.\d+)?|\.\d+)(?:\/\d+)?\s*$/.test(normalized))
      return [['或', '或'], [',', ','], ['二重', '（二重）']];
    if (/^\s*λ\s*[=＝].*(?:或|±)/.test(normalized)) return [];
  }
  const next = ['1', '2', '3', '4', '5', '6'].slice(0,limit).find(i => !used.has(i));
  const keys: [string, string][] = [[',', ',']];
  if (!roots) keys.push(['转置 ᵀ', 'ᵀ']);
  else if (!used.size) keys.push(['二重', '（二重）']);
  if (next && !(roots && /重/.test(normalized))) {
    const suffix = roots ? '=' : '=(';
    keys.unshift([prefix + '₀₁₂₃₄₅₆'[Number(next)] + suffix, prefix + next + suffix]);
  } else if (roots && used.size) {
    keys.unshift(['λ', 'λ']);
  }
  if (['homogeneous-systems-03','linear-independence-04','basis-dimension-02','eigenvectors-03'].includes(exercise.id || '') && !used.size) {
    if (/[st]/.test(draft)) keys.splice(0,1);
    keys.push(['s','s'],['t','t']);
  }
  return keys;
}

export function writingCue(kind: string, goal: string, index: number) {
  if (kind === 'assumption') return index ? '写下你的判断' : '写下判断，或先写已知条件';
  if (kind === 'row' && index === 0) return '填结果矩阵，或写 R2 ← …';
  if (index > 0) return '下一步或最终结果（选填）';
  if (kind === 'product') return '填乘积矩阵，或写 AB = …';
  if (kind === 'rank') return '填一个数，或写 rank(A) = …';
  return goal ? '直接填结果，或写 ' + goal + ' = …' : '写下算式或结果';
}

export function choosePhoto(input: HTMLInputElement | null, camera: boolean) {
  if (!input) return;
  if (camera) input.setAttribute('capture', 'environment');
  else input.removeAttribute('capture');
  input.click();
}
