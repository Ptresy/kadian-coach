export function patchSelection(value:string, start:number, end:number, change:string):string|null {
  if(!Number.isInteger(start) || !Number.isInteger(end) || start<0 || end<=start || end>value.length ||
     !change.trim() || /[\r\n]/.test(change)) return null;
  const result=value.slice(0,start)+change+value.slice(end);
  return result.length<=800 ? result : null;
}

export function symbolSpans(text:string) {
  return Array.from(text.matchAll(/\\[a-zA-Z]+|[\s\S]/gu), match => ({
    text:match[0], start:match.index!, end:match.index!+match[0].length
  }));
}

export function fraction(good:number, total:number) {
  return total ? good+' / '+total : '暂无记录';
}

// Only typeset the short equations produced by orthogonal_walk. Keep the
// original in each segment for accessibility and an unavailable typesetter.
export function walkMath(value: string) {
  if (!value.includes('=') || value.length > 500 || /[^0-9Aabpruv₁₂₃₄ᵀ²‖−+=(),/ \-]/u.test(value)) return [];
  const pieces = value.split('=').map(s => s.trim());
  if (pieces.some(s => !s)) return [];
  return pieces.map((piece, index) => {
    const text = (index ? '= ' : '') + piece;
    const tex = text.replace(/−/g, '-')
      .replace(/\(([-\d/,]+)\)ᵀ/g, (_, column: string) =>
        '\\begin{bmatrix}' + column.split(',').join(column.includes('/') ? '\\\\[0.35em]' : '\\\\') + '\\end{bmatrix}')
      .replace(/(\d+)\/(\d+)/g, piece.includes('ᵀ') ? '\\frac{$1}{$2}' : '\\dfrac{$1}{$2}')
      .replace(/[₁₂₃₄]/gu, x => '_{' + '₀₁₂₃₄'.indexOf(x) + '}')
      .replace(/ᵀ/g, '^{\\top}').replace(/²/g, '^{2}').replace(/‖/g, '\\Vert ');
    return { text, tex };
  });
}

export function preferenceKey(owner:string, service:string) {
  return 'kadian.today.hidden:'+JSON.stringify([service,owner]);
}
