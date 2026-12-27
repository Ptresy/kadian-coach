// Only used while the typesetter loads or if it cannot be fetched. For an
// unfamiliar TeX command retain the full original, including its grouping.
const symbols: Record<string, string> = {
  quad: ' ', qquad: ' ', cdot: '·', times: '×', pm: '±',
  le: '≤', leq: '≤', ge: '≥', geq: '≥', ne: '≠', neq: '≠', approx: '≈',
  lambda: 'λ', alpha: 'α', beta: 'β', gamma: 'γ', Delta: 'Δ', mu: 'μ',
  theta: 'θ', infty: '∞', in: '∈', perp: '⊥', top: 'ᵀ',
  to: '→', leftarrow: '←', rightarrow: '→', Rightarrow: '⇒', gets: '←',
};

function rows(original: string, content: string) {
  const cells = content.split('\\\\').map(row => row.split('&').map(s => s.trim()));
  if (cells.length > 6 || cells.some(row =>
    row.length !== cells[0].length || row.length > 6 ||
    row.some(s => !/^[+−-]?(?:\d+(?:\.\d+)?|\([+-]?\d+\/[+-]?\d+\))$/.test(s)))) return original;
  return '[' + cells.map(row => '[' + row.join(', ') + ']').join(', ') + ']';
}

export function readableMath(value: string) {
  if (!value.includes('\\') || value.length > 2400 || /\d\s*\\(?:d|t)?frac/.test(value)) return value;
  const text = value
    .replace(/\\[dt]?frac\{([+-]?\d+)\}\{([+-]?\d+)\}/g, '($1/$2)')
    .replace(/\\sqrt\{(\d{1,18})\}/g, '√($1)')
    .replace(/\\left\[\\begin\{matrix\}([^{}]{1,900})\\end\{matrix\}\\right\]/g, rows)
    .replace(/\\begin\{bmatrix\}([^{}]{1,900})\\end\{bmatrix\}/g, rows)
    .replace(/\^(?:\{(?:\\top|T)\}|\\top(?![a-zA-Z]))/g, 'ᵀ')
    .replace(/\^\{-1\}/g, '⁻¹')
    .replace(/([a-zA-Z])_\{(\d{1,4})\}/g, (_, label, digits: string) =>
      label + [...digits].map(c => '₀₁₂₃₄₅₆₇₈₉'[Number(c)]).join(''))
    .replace(/\\([a-zA-Z]+)\s*/g, (token, name) => Object.prototype.hasOwnProperty.call(symbols, name) ? symbols[name] : token)
    .replace(/\\[,;!]/g, ' ');
  return /[\\{}]/.test(text) ? value : text;
}
