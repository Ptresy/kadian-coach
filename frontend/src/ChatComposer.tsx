import { useId, useLayoutEffect, useState, type RefObject } from 'react';
import { ArrowUp, Calculator, LoaderCircle } from 'lucide-react';

const maxLength = 800;

function fit(box: HTMLTextAreaElement) {
  // Let CSS cap the field to the space left above the keyboard. Measuring the
  // content from its minimum also shrinks the field when a line is deleted.
  const scroll = box.scrollTop;
  box.style.height = 'auto';
  box.style.height = box.scrollHeight + box.offsetHeight - box.clientHeight + 'px';
  box.scrollTop = scroll;
  if (document.activeElement !== box || box.selectionStart !== box.selectionEnd) return;
  if (!box.selectionStart) box.scrollTop = 0;
  else if (box.selectionEnd === box.value.length) box.scrollTop = box.scrollHeight;
}

type Props = {
  input: RefObject<HTMLTextAreaElement | null>;
  value: string;
  revisiting: boolean;
  busy: boolean;
  disabled: boolean;
  retry: boolean;
  inspection?: '本站验算' | '核对草稿';
  nextHint?: () => void;
  change: (text: string) => void;
  verify: () => void;
  submit: () => void;
};

export default function ChatComposer({
  input, value, revisiting, busy, disabled, retry, inspection, nextHint, change, verify, submit,
}: Props) {
  const [pasteBlocked, blockPaste] = useState(false);
  const hint = useId();

  useLayoutEffect(() => {
    const box = input.current;
    if (!box) return;
    const viewport = window.visualViewport;
    let width = box.clientWidth;
    const resize = () => {
      width = box.clientWidth;
      fit(box);
    };
    const observer = typeof ResizeObserver !== 'function' ? undefined : new ResizeObserver(() => {
      if (box.clientWidth !== width) resize();
    });
    observer?.observe(box);
    // During mount, the parent dialog has not run showModal yet. Its initial
    // width can be zero, including on WebViews without ResizeObserver.
    const frame = requestAnimationFrame(resize);
    window.addEventListener('resize', resize);
    viewport?.addEventListener('resize', resize);
    return () => {
      cancelAnimationFrame(frame);
      observer?.disconnect();
      window.removeEventListener('resize', resize);
      viewport?.removeEventListener('resize', resize);
    };
  }, [input]);
  useLayoutEffect(() => {
    if (input.current) fit(input.current);
  }, [input, value, inspection, !!nextHint]);

  return (
    <>
      {pasteBlocked && (
        <div className="chat-paste-hint" id={hint} role="alert">
          粘贴后会超过 {maxLength} 字，已保留原稿。请分段粘贴。
        </div>
      )}
      <form
        className={inspection || nextHint ? 'chat-with-check'+(inspection && nextHint ? ' chat-with-hint' : '') : undefined}
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <textarea
          ref={input}
          rows={1}
          aria-label="输入你的问题"
          aria-describedby={pasteBlocked ? hint : undefined}
          maxLength={maxLength}
          value={value}
          placeholder={revisiting ? '还有哪里不明白？' : '输入你的问题…'}
          disabled={busy}
          onPaste={(e) => {
            const box = e.currentTarget;
            const text = e.clipboardData.getData('text/plain').replace(/\r\n?/g, '\n');
            const overflow = box.value.length - (box.selectionEnd - box.selectionStart) + text.length > maxLength;
            if (overflow) e.preventDefault();
            blockPaste(overflow);
          }}
          onChange={(e) => {
            blockPaste(false);
            change(e.target.value);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.nativeEvent.isComposing && (e.ctrlKey || e.metaKey)) {
              e.preventDefault();
              submit();
            }
          }}
        />
        {nextHint && (
          <button type="button" className="chat-hint-button" disabled={busy} onClick={nextHint}>
            只给下一步
          </button>
        )}
        {inspection && (
          <button type="button" className="chat-inspect" disabled={busy} onClick={verify}>
            <Calculator size={17} aria-hidden="true" />
            {inspection}
          </button>
        )}
        <button
          className="chat-send"
          type="submit"
          aria-label={retry ? '重新发送问题' : '发送问题'}
          disabled={disabled}
        >
          {busy ? <LoaderCircle size={19} className="spin" /> : <ArrowUp size={20} />}
          <span>{busy ? '发送中' : retry ? '重新发送' : '发送问题'}</span>
        </button>
      </form>
    </>
  );
}
