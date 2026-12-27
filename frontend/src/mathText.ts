// Only used while the typesetter loads or if it cannot be fetched. For an
// unfamiliar TeX command retain the full original, including its grouping.
const symbols: Record<string, string> = {
  quad: ' ', qquad: ' ', cdot: '·', times: '×', pm: '±',
  le: '≤', leq: '≤', ge: '≥', geq: '≥', ne: '≠', neq: '≠', approx: '≈',
  lambda: 'λ', alpha: 'α', beta: 'β', gamma: 'γ', Delta: 'Δ', mu: 'μ',
  theta: 'θ', infty: '∞', in: '∈', perp: '⊥', top: 'ᵀ',
  to: '→', leftarrow: '←', rightarrow: '→', Rightarrow: '⇒', gets: '←',
  leftrightarrow: '↔', cos: 'cos ', arccos: 'arccos', varnothing: '∅',
  longrightarrow: '→', det: 'det', ker: 'ker ', dim: 'dim ', lVert: '‖', rVert: '‖',
  langle: '⟨', rangle: '⟩',
};

const atom = String.raw`[+−-]?(?:\d+(?:\.\d+)?|(?:\d+ *)?√\(\d{1,18}\))`;
const fraction = new RegExp(String.raw`\\[dt]?frac\{(${atom})\}\{(${atom})\}`, 'g');
const numberCell = new RegExp(String.raw`^(?:${atom}|[−+-]?\(${atom}/(?:${atom}|\(${atom}\))\))$`);
const binomial = new RegExp(String.raw`^${atom}\s*[+−-]\s*(?:\d+|\d*√\(\d{1,18}\))$`);
const breakRow = /\\\\(?:\[\d{1,2}(?:pt|px)\])?/;

function matrix(original: string, content: string, determinant = false) {
  const cells = content.split(breakRow).map(row =>
    row.split('&').map(cell => cell.trim().replace(/^([+−-])\s+/, '$1')));
  if (cells.length > 6 || (determinant && cells.length !== cells[0].length)) return original;
  for (const row of cells) {
    if (row.length !== cells[0].length || row.length > 6) return original;
    for (const cell of row) {
      if (numberCell.test(cell) || binomial.test(cell) || /^[+−-]?i$/.test(cell)) continue;
      if (determinant && (cell === 'λ' ||
        /^λ\s*[-+−]/.test(cell) && numberCell.test(cell.replace(/^λ\s*[-+−]\s*/, '')))) continue;
      return original;
    }
  }
  const grid = '[' + cells.map(row => '[' + row.join(', ') + ']').join(', ') + ']';
  return determinant ? 'det(' + grid + ')' : grid;
}

function multiline(original: string, _kind: string, body: string) {
  const lines = body.split(breakRow);
  if (lines.length > 24 || lines.some(line => !line.trim())) return original;
  return lines.map(line => line.trim().replace(/&(?=\s*=)/g, '')).join('； ');
}

export function readableMath(value: string) {
  if (!/[\\_^]/.test(value) || value.length > 2400 || /\d\s*\\(?:d|t)?frac/.test(value)) return value;
  // Commands are decoded before matrices. Otherwise e.g. a multiplication
  // immediately followed by det(...) would appear to be an unknown command.
  let round = 0;
  const text = value
    .replace(/\\left\(|\\right\)/g, token => {
      if (token === '\\left(') { round++; return '('; }
      if (!round) return token;
      round--;
      return ')';
    })
    .replace(/\\\{0\\\}/g, '｛0｝')
    .replace(/\\hat\{([a-zA-Z])\}/g, '$1̂')
    .replace(/\\mathcal\{B\}/g, 'ℬ')
    .replace(/\\operatorname\{(diag|rank)\}/g, '$1')
    .replace(/\^\\circ(?![a-zA-Z])/g, '°')
    .replace(/\\sqrt\s*([0-9])(?![0-9.])/g, '√($1)')
    .replace(/\\sqrt\{(\d{1,9}(?:\^2)?(?:\+\d{1,9}(?:\^2)?){1,5})\}/g, '√($1)')
    .replace(/\\sqrt\{(\d{1,18})\}/g, '√($1)')
    // A whole radical factor in the denominator needs its own parentheses.
    .replace(fraction, (_, top: string, bottom: string) =>
      '(' + top + '/' + (/^[+−-]?\d+ *√/.test(bottom) ? '(' + bottom + ')' : bottom) + ')')
    .replace(/\^(?:\{(?:\\top|T|\\mathsf\s*T|\\mathsf\{T\})\}|\\top(?![a-zA-Z])|T)/g, 'ᵀ')
    .replace(/\^\{-1\}/g, '⁻¹')
    .replace(/\^(?:\{(\d)\}|(\d)(?!\d))/g, (_, group, digit) => '⁰¹²³⁴⁵⁶⁷⁸⁹'[Number(group || digit)])
    .replace(/\\\|/g, '‖')
    .replace(/\\lambda(?![a-zA-Z])/g, 'λ')
    .replace(/\\([a-zA-Z]+)\s*/g, (token, name) => Object.prototype.hasOwnProperty.call(symbols, name) ? symbols[name] : token)
    .replace(/\\[dt]?frac\{([a-zA-Z]·[a-zA-Z])\}\{(‖[a-zA-Z]‖‖[a-zA-Z]‖)\}/g, '(($1)/($2))')
    .replace(/([a-zA-Z])_\{ij\}/g, '$1[i,j]')
    .replace(/([a-zA-Zλ)])_\{(\d{1,3}),\s*(\d{1,3})\}/g, '$1[$2,$3]')
    .replace(/([a-zA-Zλ‖)])_(?:\{(\d{1,4})\}|(\d)(?!\d))/g, (_, label, group, digit) =>
      label + [...(group || digit)].map(c => '₀₁₂₃₄₅₆₇₈₉'[Number(c)]).join(''))
    .replace(/\\[dt]?frac\{([a-zA-Z][₀-₉]ᵀ\s*[a-zA-Z][₀-₉])\}\{([a-zA-Z][₀-₉]ᵀ\s*[a-zA-Z][₀-₉])\}/g, '(($1)/($2))')
    .replace(/\\left\[\\begin\{matrix\}([^{}]{1,900})\\end\{matrix\}\\right\]/g, (s, body) => matrix(s, body))
    .replace(/\\begin\{([bpv]matrix)\}([^{}]{1,900})\\end\{\1\}/g, (s, kind, body) => matrix(s, body, kind === 'vmatrix'))
    .replace(/\\begin\{(aligned|gathered)\}([^{}]{1,2300})\\end\{\1\}/g, multiline)
    .replace(/\\[,;! ]/g, ' ');
  return round || /[\\{}&]/.test(text) ? value : text;
}

// Use a grid only for a single numeric matrix in one display block.
// Leave inline text, determinants and products in their original order.
export function plainGrid(source: string, text: string) {
  if (!source.includes('\\begin{') || source === text) return;
  const match = /^(?:([a-zA-Z][ᵀ̂⁰-⁹₀-₉⁻¹²³]*)\s*=\s*)?\[\[(.+)\]\]$/.exec(text);
  if (!match) return;
  const rows = match[2].split('], [').map(row => row.split(', '));
  if (rows.length > 6 || rows.some(row => row.length !== rows[0].length || row.length > 6 ||
    row.some(cell => !cell || /[[\],]/.test(cell)))) return;
  return { name: match[1] ?? '', rows };
}
