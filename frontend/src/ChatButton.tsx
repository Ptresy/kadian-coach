import { useRef, useState, type PointerEvent } from 'react';
import { LoaderCircle, Sparkles } from 'lucide-react';
import type { Topic } from './aiChat';
import './chat-button.css';

export type Position = { left: boolean; top: number };
export type DockProps = {
  topic?: Topic; archiveKey: string; hidden?: boolean; paper?: boolean;
  worksheet?: import('./worksheetRows').Worksheet;
};

export function Bubble({
  initial,
  open,
  pending,
  unread,
  hidden,
  paper,
}: {
  initial?: Position;
  open: (position?: Position) => void;
  pending: boolean;
  unread: boolean;
  hidden: boolean;
  paper: boolean;
}) {
  const drag = useRef<{ x: number; y: number; left: number; top: number; active: boolean } | null>(null);
  const [pos, move] = useState<Position | undefined>(initial);
  const ignore = useRef(false);
  function down(e: PointerEvent<HTMLButtonElement>) {
    if (e.button !== 0 || !e.isPrimary) return;
    ignore.current = false;
    if (getComputedStyle(e.currentTarget).getPropertyValue('--chat-anchored').trim() === '1') return;
    const rect = e.currentTarget.getBoundingClientRect();
    drag.current = { x: e.clientX, y: e.clientY, left: rect.left, top: rect.top, active: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  }
  function slide(e: PointerEvent<HTMLButtonElement>) {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    const dx = e.clientX - d.x,
      dy = e.clientY - d.y;
    if (!d.active && Math.hypot(dx, dy) < 7) return;
    d.active = true;
    const left = Math.max(8, Math.min(innerWidth - 64, d.left + dx));
    const top = Math.max(62, Math.min(innerHeight - 146, d.top + dy));
    Object.assign(e.currentTarget.style, {
      left: left + 'px',
      right: 'auto',
      top: top + 'px',
      bottom: 'auto',
    });
  }
  function finish(e: PointerEvent<HTMLButtonElement>) {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    if (d.active) {
      const { left, top } = e.currentTarget.getBoundingClientRect();
      ignore.current = true;
      move({ left: left + 28 < innerWidth / 2, top: Math.round(top) });
      e.currentTarget.style.left = '';
      e.currentTarget.style.right = '';
      e.currentTarget.style.top =
        'clamp(62px, ' + Math.round(top) + 'px, calc(100dvh - 150px - env(safe-area-inset-bottom)))';
    }
    drag.current = null;
  }
  return (
    <button
      type="button"
      aria-label="打开 AI 答疑"
      aria-haspopup="dialog"
      title="AI 答疑"
      hidden={hidden}
      data-moved={!!pos || undefined}
      className={'chat-fab' + (paper ? ' on-paper' : '') + (pos?.left ? ' dock-left' : '')}
      style={
        pos
          ? {
              top: 'clamp(62px, ' + pos.top + 'px, calc(100dvh - 150px - env(safe-area-inset-bottom)))',
              bottom: 'auto',
            }
          : undefined
      }
      onPointerDown={down}
      onPointerMove={slide}
      onPointerUp={finish}
      onPointerCancel={finish}
      onClick={(e) => {
        if (e.detail === 0 || !ignore.current) open(pos);
        ignore.current = false;
      }}
    >
      <span aria-hidden="true">
        AI
        <Sparkles size={13} strokeWidth={2.3} />
      </span>
      {pending ? (
        <LoaderCircle className="spin chat-dot" size={20} aria-label="正在回复" />
      ) : unread ? (
        <i className="chat-dot" aria-label="有新回复" />
      ) : null}
    </button>
  );
}
