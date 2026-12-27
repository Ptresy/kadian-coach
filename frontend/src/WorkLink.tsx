import { PencilLine } from 'lucide-react';
import type { Worksheet } from './worksheetRows';

export default function WorkLink({ sheet, line }: { sheet?: Worksheet; line: number }) {
  if (!sheet?.focus) return null;
  const row = line ? sheet.numbers[line - 1] : sheet.resume;
  if (!row) return null;
  return (
    <button type="button" className="chat-work-link" onClick={() => sheet.focus?.(row - 1)}>
      <PencilLine size={17} aria-hidden />
      {line ? '回到原稿第 ' + row + ' 步' : '回到原稿继续写'}
    </button>
  );
}
