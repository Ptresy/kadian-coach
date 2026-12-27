import { useLayoutEffect, useRef, useState, type RefObject } from 'react';
import { answerSpace, answerScroll, watchHeader } from './writing';

type Props = {
  field: RefObject<HTMLTextAreaElement | null>;
  value: string;
  disabled: boolean;
  invalid?: boolean;
  onEdit: (text: string) => void;
};

function availableSpace() {
  const view = window.visualViewport;
  const rail = document.querySelector('.mobile-rail')?.getBoundingClientRect();
  return answerSpace(
    view?.offsetTop ?? 0, view?.height ?? innerHeight,
    document.querySelector('.topbar')?.getBoundingClientRect().bottom ?? 0,
    rail?.height ? rail.top : innerHeight,
  );
}

export default function VariantEntry({field, value, disabled, invalid, onEdit}: Props) {
  const [clipped, setClipped] = useState(false);
  const refresh = useRef<() => void>(() => {});
  useLayoutEffect(() => {
    const box = field.current;
    if (!box) return;
    const mobile = window.matchMedia('(max-width: 760px)');
    const view = window.visualViewport;
    const nativeFit = window.CSS?.supports?.('field-sizing', 'content');
    let frame = 0;
    function reveal() {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        if (!box || !mobile.matches || document.activeElement !== box) return;
        const rect = box.getBoundingClientRect();
        const jumps = box.nextElementSibling;
        const bottom = jumps?.classList.contains('variant-jump') ? jumps.getBoundingClientRect().bottom : rect.bottom;
        const offset = answerScroll(availableSpace(), {top: rect.top, bottom});
        if (offset) window.scrollBy({top:offset, behavior:'instant'});
      });
    }
    const resize = () => {
      if (!mobile.matches) {
        box.style.removeProperty('--answer-limit');
        if (!nativeFit) box.style.removeProperty('height');
        setClipped(false);
        return;
      }
      const limit = availableSpace().height;
      box.style.setProperty('--answer-limit', limit + 'px');
      // Old Android WebViews do not implement field-sizing. Measure after
      // restoring the minimum height so deleting text can shrink the field.
      if (!nativeFit) {
        const scroll = box.scrollTop;
        box.style.height = 'auto';
        box.style.height = Math.min(limit, box.scrollHeight + box.offsetHeight - box.clientHeight) + 'px';
        box.scrollTop = scroll;
      }
      const overflowing = box.scrollHeight > box.clientHeight + 1;
      setClipped(overflowing);
      if (!overflowing) box.scrollTop = 0;
      // Resizing an already focused field can leave the caret below its
      // internal scrollport, even when the field itself is fully visible.
      else if (document.activeElement === box && box.selectionStart === box.selectionEnd) {
        if (box.selectionEnd === box.value.length) box.scrollTop = box.scrollHeight;
        else if (!box.selectionStart) box.scrollTop = 0;
      }
      if (document.activeElement === box) reveal();
    };
    refresh.current = resize;
    const stop = watchHeader(resize);
    box.addEventListener('focus', reveal);
    window.addEventListener('resize', resize);
    view?.addEventListener('resize', resize);
    return () => {
      stop();
      cancelAnimationFrame(frame);
      box.removeEventListener('focus', reveal);
      window.removeEventListener('resize', resize);
      view?.removeEventListener('resize', resize);
    };
  }, [field]);
  useLayoutEffect(() => { refresh.current(); }, [value]);

  const jump = (end: boolean) => {
    const box = field.current;
    if (!box || disabled) return;
    const at = end ? box.value.length : 0;
    box.focus({preventScroll:true});
    box.setSelectionRange(at, at);
    box.scrollTop = end ? box.scrollHeight : 0;
    refresh.current();
  };

  return <>
    <textarea id="variant-answer" ref={field} rows={2}
      autoComplete="off" autoCapitalize="off" spellCheck={false}
      aria-describedby={'variant-format' + (invalid ? ' variant-response' : '')}
      aria-invalid={invalid || undefined}
      value={value} maxLength={800}
      onChange={e => onEdit(e.target.value)}
      onKeyDown={e => {
        if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && !e.nativeEvent.isComposing) {
          e.preventDefault();
          if (value.trim()) e.currentTarget.form?.requestSubmit();
        }
      }}
      placeholder="填最终结果，回车可换行" disabled={disabled}
    />
    {clipped && !disabled && (
      <div className="variant-jump" role="group" aria-label="长答案定位">
        <span>{value.length} / 800</span>
        <button type="button" onPointerDown={e => e.preventDefault()} onClick={() => jump(false)}>到开头</button>
        <button type="button" onPointerDown={e => e.preventDefault()} onClick={() => jump(true)}>到末尾</button>
      </div>
    )}
  </>;
}
