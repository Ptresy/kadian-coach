export type Point = [number, number];
export type Projection = { start: Point; direction: Point; foot: Point; sign: number };

// Give stacked fractions a separate row gap without touching outer derivations.
export function readableColumns(value: string) {
  return value.replace(/\\begin\{pmatrix\}[\s\S]*?\\end\{pmatrix\}/g, matrix =>
    matrix.includes('\\frac') ? matrix.replaceAll('\\frac', '\\dfrac').replaceAll('\\\\', '\\\\[5pt]') : matrix);
}

function move(p: Point, v: Point, t: number): Point {
  return [p[0] + v[0] * t, p[1] + v[1] * t];
}

function unit(p: Point): Point {
  const length = Math.hypot(...p);
  return [p[0] / length, p[1] / length];
}

export function arrow(p: Point, v: Point) {
  const end = move(p, v, -10);
  const cross: Point = [-v[1], v[0]];
  return [p, move(end, cross, 4), move(end, cross, -4)].join(' ');
}

// Only draw the site's result. Never derive an answer from screen coordinates.
// Keep the same scale on both axes so the right angle stays a right angle.
export function drawing(data: Projection) {
  const {start: u, direction: v, foot: p, sign} = data;
  if (![u, v, p].every(a => Array.isArray(a) && a.length === 2 && a.every(Number.isFinite))) return;
  if (![-1, 0, 1].includes(sign) || !Math.hypot(...v)) return;
  const length = Math.hypot(...u);
  const height = Math.hypot(u[0] - p[0], u[1] - p[1]);
  if (!length || height < 0.13 * length || (sign && Math.hypot(...p) < 0.14 * length)) return;
  const axis = unit(v);
  const before = move([0, 0], axis, (sign < 0 ? -Math.hypot(...p) : 0) - length * 0.19);
  const after = move([0, 0], axis, (sign > 0 ? Math.hypot(...p) : 0) + length * 0.26);
  const xs = [u[0], before[0], after[0]], ys = [u[1], before[1], after[1]];
  const x = (Math.max(...xs) + Math.min(...xs)) / 2;
  const y = (Math.max(...ys) + Math.min(...ys)) / 2;
  const scale = Math.min(228 / (Math.max(...xs) - Math.min(...xs)), 140 / (Math.max(...ys) - Math.min(...ys)));
  if (!Number.isFinite(scale)) return;
  const place = (p: Point): Point => [128 + (p[0] - x) * scale, 84 - (p[1] - y) * scale];
  const origin = place([0, 0]), foot = place(p), source = place(u);
  const along: Point = [axis[0], -axis[1]];
  const away = unit([source[0] - foot[0], source[1] - foot[1]]);
  const base = move(foot, along, sign > 0 ? -9 : 9);
  const square = [base, move(base, away, 9), move(foot, away, 9)].join(' ');
  const tip = arrow(source, unit([u[0], -u[1]]));
  const end = place(after);
  return {origin, foot, source, base: place(before), end, tip, square, direction: arrow(end, along)};
}
