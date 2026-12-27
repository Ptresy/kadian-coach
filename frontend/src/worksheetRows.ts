// Local editor rows can include blanks. Checks and cloud history deliberately
// contain only nonempty lines, with no editor callbacks or original row ids.
export type Worksheet = {
  numbers: number[];
  resume: number;
  focus?: (index: number) => void;
};

export function worksheetRows(steps: string[], focus?: Worksheet['focus']): Worksheet {
  const numbers = steps.flatMap((s, i) => s.trim() ? [i + 1] : []);
  return { numbers, focus, resume: Math.min(steps.length, (numbers.at(-1) ?? 0) + 1) };
}

export function matchWorksheet(sheet: Worksheet | undefined, checked: string[], active: string[]) {
  if (!sheet || !checked.length || sheet.numbers.length !== checked.length ||
      checked.length !== active.length || !checked.every((step, i) => active[i] === step)) return;
  return sheet;
}

export function editorLine(sheet: Worksheet | undefined, line: number) {
  return sheet?.numbers[line - 1] ?? line;
}

export function reference(sheet: Worksheet | undefined, line: number) {
  const row = editorLine(sheet, line);
  return !line ? '' : row === line ? '第 ' + line + ' 步' : '原稿第 ' + row + ' 步（答疑第 ' + line + ' 步）';
}
