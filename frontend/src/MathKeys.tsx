import { insertSymbol } from './writing';

type Props = {
  field: () => HTMLTextAreaElement | HTMLInputElement | null;
  onEdit: (next: string) => void;
  disabled: boolean;
  prefix?: string;
  compact?: boolean;
  notation?: [string, string][];
};

export function MathKeys({ field, onEdit, disabled, prefix, compact, notation }: Props) {
  const keys = [
    ...(prefix ? [[prefix + ' =', prefix + ' = ']] : []),
    ['+', '+'],
    ['−', '-'],
    ['×', '*'],
    ['/', '/'],
    ['(', '('],
    [')', ')'],
    ...(compact ? [] : [['=', '=']]),
  ];
  function insert(symbol: string) {
    const box = field();
    if (!box || box.disabled || box.readOnly) return;
    const start = box.selectionStart ?? 0;
    const end = box.selectionEnd ?? 0;
    const label = /^(?:r\(A\)|r\(\[A\|b\]\)|Δ[₁₂]|[正负零])=$/.test(symbol);
    const separate = label && start === end && /[0-9０-９)]\s*$/.test(box.value.slice(0,start));
    const next = insertSymbol(
      box.value,
      start,
      end,
      separate ? ',' + symbol : symbol,
      box.maxLength > 0 ? box.maxLength : 800,
    );
    box.focus({ preventScroll: true });
    if (next) {
      onEdit(next.value);
      requestAnimationFrame(() => {
        if (document.activeElement === box && box.value === next.value) {
          box.setSelectionRange(next.caret, next.caret);
        }
      });
    }
  }
  return (
    <div className="math-keys" data-compact={compact || undefined} aria-label="常用数学符号" role="group">
      {!!notation?.length && (
        <div className="notation-keys">
          {notation.map(([label, symbol]) => (
            <button
              key={symbol}
              type="button"
              disabled={disabled}
              aria-label={'插入 ' + (symbol === ',' ? '逗号' : label)}
              onPointerDown={event => event.preventDefault()}
              onClick={() => insert(symbol)}
            >{label}</button>
          ))}
        </div>
      )}
      {keys.map(([label, symbol]) => (
        <button
          type="button"
          key={label}
          disabled={disabled}
          aria-label={'插入 ' + label}
          className={label.length > 1 ? 'formula-key' : ''}
          onPointerDown={(event) => event.preventDefault()}
          onClick={() => insert(symbol)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
