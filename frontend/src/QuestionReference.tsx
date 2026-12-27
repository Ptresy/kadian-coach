import { useId, useLayoutEffect, useRef, useState, type PointerEvent } from 'react';
import { BookOpen, ChevronUp } from 'lucide-react';
import { MathBlock } from './components';
import { questionSpace } from './writing';

function keepInput(event: PointerEvent) {
  if (document.activeElement?.matches('.workspace textarea,.practice-paper :is(input,textarea)')) {
    event.preventDefault();
  }
}

/** Only the current question. Keyed by question id so data cannot cross a navigation. */
export default function QuestionReference({prompt, latex}: {prompt:string; latex:string}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const panel = useRef<HTMLElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useLayoutEffect(() => {
    const region = panel.current;
    if (!open || !region) return;
    const view = window.visualViewport;
    const narrow = matchMedia('(max-width:760px)');
    const measure = () => {
      if (!narrow.matches) { setOpen(false); return; }
      const nav = document.querySelector('.mobile-rail')?.getBoundingClientRect();
      const top = Math.max(region.getBoundingClientRect().top, view?.offsetTop ?? 0);
      const bottom = Math.min(nav?.height ? nav.top : innerHeight,
        (view?.offsetTop ?? 0) + (view?.height ?? innerHeight));
      region.style.maxHeight = questionSpace(bottom - top)+'px';
    };
    const close = (event: KeyboardEvent) => {
      if (event.isComposing || event.defaultPrevented || event.key !== 'Escape') return;
      if (document.querySelector('dialog[open], [aria-modal="true"]')) return;
      if (region.contains(document.activeElement)) trigger.current?.focus({preventScroll:true});
      setOpen(false);
    };
    measure();
    view?.addEventListener('resize', measure);
    window.addEventListener('resize', measure);
    window.addEventListener('keydown', close);
    return () => {
      view?.removeEventListener('resize', measure);
      window.removeEventListener('resize', measure);
      window.removeEventListener('keydown', close);
    };
  }, [open]);

  return <>
    <button type="button" className="question-reference-toggle" ref={trigger}
      onPointerDown={keepInput} onClick={() => setOpen(value => !value)}
      aria-controls={open ? id : undefined} aria-expanded={open}>
      {open ? <ChevronUp size={16}/> : <BookOpen size={16}/>}
      {open ? '收起题目' : '对照题目'}
    </button>
    {open && <section className="question-reference" id={id} ref={panel} tabIndex={0}
      onPointerDown={keepInput} aria-label="正在对照的题目">
      <div>
        {latex.split(',\\quad ').map((value,i) => <MathBlock key={i} value={value}/>)}
      </div>
      <p>{prompt}</p>
    </section>}
  </>;
}
