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

type WritingExercise = { kind: string; goal: string; concept_id: string; matrices?: { A?: number[][] } };

// Only typeset a complete numeric matrix, exactly as grouped by the grader.
// Leave general expressions and incomplete rows in their original notation.
export function readbackMatrix(reading: string) {
  if (reading.length > 800) return null;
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
  return {
    shape: rows.length + ' 行 × ' + width + ' 列',
    latex: match[1].replace('*', '') + '=\\begin{bmatrix}' + body.join('\\\\') + '\\end{bmatrix}',
  };
}

export function notationKeys(exercise: WritingExercise | undefined, draft: string): [string, string][] {
  if (!exercise || exercise.kind !== 'course') return [];
  const { goal, concept_id } = exercise;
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
