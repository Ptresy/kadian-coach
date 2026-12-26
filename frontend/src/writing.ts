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
