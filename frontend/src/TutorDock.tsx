import { useLayoutEffect, useRef, useState } from 'react';
import { LoaderCircle, MessageCircleQuestion } from 'lucide-react';
import { Bubble, type DockProps, type Position } from './ChatButton';

type Panel = typeof import('./TutorPanel').default;
type Opening = { position?: Position; topic?: string; archive: string; failed?: boolean };

// Share one successful stylesheet between the exercise and exam panels.
// A failed link must be discarded: the JS import can succeed on a retry
// even though the browser still has a failed stylesheet in its head.
let styles: Promise<void> | undefined;
function panelStyles() {
  if (styles) return styles;
  styles = new Promise<void>((resolve, reject) => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = new URL('./ai-chat.css', import.meta.url).href;
    const fail = () => {
      clearTimeout(timer);
      link.onload = link.onerror = null;
      link.remove();
      styles = undefined;
      reject(new Error('无法加载答疑样式'));
    };
    const timer = window.setTimeout(fail, 20000);
    link.onerror = fail;
    link.onload = () => {
      clearTimeout(timer);
      if (!link.sheet) return fail();
      link.onload = link.onerror = null;
      resolve();
    };
    document.head.appendChild(link);
  });
  return styles;
}

function OpeningNotice({ failed, retry, cancel }: {
  failed?: boolean;
  retry: () => void;
  cancel: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog className="chat-loading" ref={ref} aria-label="打开答疑"
      onClick={event => {
        event.stopPropagation();
        if (event.target === event.currentTarget) cancel();
      }}
      onCancel={event => {
        event.preventDefault();
        event.stopPropagation();
        cancel();
      }}>
      <div>
        {failed ? <MessageCircleQuestion aria-hidden size={24} /> : <LoaderCircle aria-hidden className="spin" size={24} />}
        <strong role={failed ? 'alert' : 'status'}>{failed ? '暂时无法打开答疑' : '正在打开答疑…'}</strong>
        {failed && <p>请检查网络后重试。可以先关闭窗口继续做题。</p>}
        <footer>
          <button type="button" onClick={cancel}>{failed ? '关闭' : '取消打开'}</button>
          {failed && <button type="button" onClick={retry}>重新加载答疑</button>}
        </footer>
      </div>
    </dialog>
  );
}

// Keep the movable launcher in the first screen. Once activated, the
// panel stays mounted to preserve the draft, history and pending replies.
export function TutorDock(props: DockProps) {
  const [Panel, loaded] = useState<Panel>();
  const [opening, setOpening] = useState<Opening>();
  const topic = props.topic?.key;
  const archive = props.archiveKey;
  const hidden = !!props.hidden;
  useLayoutEffect(() => {
    if (!opening || Panel) return;
    if (hidden || opening.topic !== topic || opening.archive !== archive) {
      setOpening(undefined);
      return;
    }
    if (opening.failed) return;
    // A late response after a cancellation or topic switch must never
    // open the chat, focus an input or load a different user's history.
    let current = true;
    const timer = window.setTimeout(() => {
      if (current) setOpening({ ...opening, failed:true });
    }, 20000);
    Promise.all([import('./TutorPanel'), panelStyles()]).then(
      ([module]) => { if (current) loaded(() => module.default); },
      () => { if (current) setOpening({ ...opening, failed:true }); },
    );
    return () => { current = false; clearTimeout(timer); };
  }, [Panel, opening, hidden, topic, archive]);
  if (Panel) return <Panel {...props} initialPosition={opening?.position} />;
  return (
    <>
      <Bubble open={position => setOpening({ position, topic, archive })}
        hidden={hidden || !!opening} pending={false} unread={false} paper={!!props.paper} />
      {opening && <OpeningNotice failed={opening.failed} cancel={() => setOpening(undefined)}
        retry={() => setOpening({ ...opening, failed:false })} />}
    </>
  );
}
