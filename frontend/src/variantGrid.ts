import { numberText, matrixText } from './guideSteps.ts';

export type GridShape = [rows: number, columns: number | null];
export type GridDraft = {
  mode: 'cells';
  original: string;
  rows: number;
  width: number;
  cells: string[];
};
export type IndependentDraft = string | GridDraft;

function dimension(n: unknown): n is number {
  return typeof n === 'number' && Number.isInteger(n) && n > 0 && n <= 4;
}

export function isGridShape(shape: unknown): shape is GridShape {
  return Array.isArray(shape) && shape.length === 2 && dimension(shape[0]) &&
    (shape[1] === null || dimension(shape[1]));
}

export function isGridDraft(raw: unknown, expected?: GridShape): raw is GridDraft {
  if (raw == null || typeof raw !== 'object') return false;
  const value = raw as Partial<GridDraft>;
  return value.mode === 'cells' && typeof value.original === 'string' && value.original.length <= 800 &&
    dimension(value.rows) && dimension(value.width) &&
    (!expected || (expected[0] === value.rows &&
      (expected[1] === null ? value.width <= value.rows : value.width === expected[1]))) &&
    Array.isArray(value.cells) && value.cells.length === value.rows * value.width &&
    value.cells.every(cell => typeof cell === 'string' && cell.length <= 32);
}

function numbers(row: string) {
  // Never merge empty cells or split a spaced sign into two values.
  const plain = row.trim().replace(/ *[/／] */g, '/');
  const fields = /[,，、\t]/.test(plain) ? plain.split(/[,，、\t]/) : plain.split(/ +/);
  return fields.map(numberText);
}

export type Block = {width: number; cells: string[]};

export function readBlock(source: string, [rows, fixed]: GridShape): Block | undefined {
  if (!source.trim() || source.length > 800 || !isGridShape([rows, fixed])) return;
  let text = source.replace(/\r\n?/g,'\n').replace(/^[ \n]+|[ \n]+$/g,'')
    .replaceAll('（','(').replaceAll('）',')').replaceAll('［','[').replaceAll('］',']');
  if (/^\t|\t$|(?:[;\n；\[]) *\t|\t *(?:[;\n；\]])/.test(text)) return;
  const explicit = /^\[\[([^\[\]]+(?:\]\s*,\s*\[[^\[\]]+)*)\]\]$/.exec(text);
  let grid: (string|null)[][];
  if (explicit) {
    const lines = explicit[1].split(/\]\s*,\s*\[/);
    if (lines.some(row => /[;\n；\t]/.test(row))) return;
    grid = lines.map(row => row.split(/[,，]/).map(numberText));
  } else {
    const wrapped = /^(?:\(([^()\[\]]+)\)|\[([^()\[\]]+)\])(?:\^T|ᵀ)?$/.exec(text);
    const transposed = /(?:\^T|ᵀ)$/.test(text);
    if (wrapped) text = wrapped[1] || wrapped[2];
    if (/[\[\]()=]/.test(text)) return;
    const lines = text.split(/[;\n；]/);
    grid = lines.map(numbers);
    if (transposed) {
      if (!wrapped || grid.length !== 1 || fixed !== 1) return;
      grid = grid[0].map(x => [x]);
    } else if (lines.length === 1 && (fixed === 1 || fixed === null) && grid[0].length === rows) {
      grid = grid[0].map(x => [x]);
    }
  }
  const width = grid[0]?.length;
  if (grid.length !== rows || !dimension(width) || (fixed === null ? width > rows : fixed !== width)) return;
  if (grid.some(row => row.length !== width || row.includes(null))) return;
  return {width, cells:grid.flat() as string[]};
}

export function openGrid(shape: GridShape, original: string): GridDraft {
  const [rows, fixed] = shape;
  const block = readBlock(original,shape);
  const width = block?.width ?? fixed ?? 1;
  return {mode:'cells', original, rows, width, cells:block?.cells ?? Array(rows*width).fill('')};
}

export function resizeGrid(grid: GridDraft, width: number): GridDraft | undefined {
  if (!dimension(width) || width > grid.rows) return;
  if (grid.cells.some((cell,i) => i % grid.width >= width && cell.trim())) return;
  const cells = Array.from({length:grid.rows * width}, (_,i) => {
    const col = i % width;
    return col < grid.width ? grid.cells[Math.floor(i/width)*grid.width+col] : '';
  });
  return {...grid,width,cells};
}

export function cellProblem(value: string) {
  if (!value.trim()) return '还没填。数值为零时请写 0。';
  if (/[/／]\s*[-−－+＋]?[0０]+\s*$/.test(value)) return '分母不能为 0。';
  if (numberText(value) === null) return '请填整数、小数或分数，例如 −1/2。';
  return '';
}

export function formatGrid(grid: GridDraft, shape: GridShape): string | undefined {
  if (!isGridDraft(grid,shape)) return;
  return matrixText(shape, grid.cells, grid.width) ?? undefined;
}
