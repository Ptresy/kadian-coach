import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ArrowDownToLine, ArrowRight, Undo2 } from 'lucide-react';
import { numberText } from './guideSteps';
import { watchHeader } from './writing';
import { cellProblem, formatGrid, readBlock, resizeGrid, type GridDraft, type GridShape } from './variantGrid';
import './variant-grid.css';

function cellName(i: number, width: number) {
  return '第 ' + (Math.floor(i/width)+1) + ' 行第 ' + (i%width+1) + ' 列';
}

export default function VariantGrid({shape, grid, update, apply, busy, saved}: {
  shape: GridShape;
  grid: GridDraft;
  update: (grid: GridDraft) => void;
  apply: (result: string) => void;
  busy: boolean;
  saved: string;
}) {
  const {rows,width,cells} = grid;
  const [active, setActive] = useState(0);
  const [error, setError] = useState<{message:string; index?:number}>();
  const [undo, setUndo] = useState<GridDraft>();
  const inputs = useRef<(HTMLInputElement|null)[]>([]);
  const done = useRef<HTMLButtonElement>(null);
  const ready = cells.filter(value=>!cellProblem(value)).length;
  const flexible = shape[1] === null;
  const focus = (i:number) => {
    const field = inputs.current[i];
    field?.focus({preventScroll:true});
    field?.scrollIntoView({block:'nearest'});
  };
  useLayoutEffect(() => {
    const blank = inputs.current.findIndex(el=>el && cellProblem(el.value));
    focus(blank<0 ? 0 : blank);
  }, []);
  useEffect(() => {
    const view = window.visualViewport;
    let frame = 0;
    const reveal = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(()=>{
        const field = inputs.current.find(input => input && input===document.activeElement);
        if (!field) return;
        const box = field.getBoundingClientRect();
        const rail = document.querySelector('.mobile-rail')?.getBoundingClientRect();
        const top = Math.max(view?.offsetTop || 0,document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0)+10;
        const bottom = Math.min(rail?.height ? rail.top : innerHeight,(view?.offsetTop || 0)+(view?.height || innerHeight))-10;
        // Keep the keypad in view too. The bottom rail can cover a button
        // that the browser thinks is fully visible after the keyboard opens.
        const form = field.form?.getBoundingClientRect();
        const controls = field.form?.querySelector('.grid-controls')?.getBoundingClientRect();
        const fits = form && form.height <= bottom-top;
        const first = fits ? form.top : box.top;
        const last = fits ? form.bottom : controls && controls.bottom-box.top <= bottom-top ? controls.bottom : box.bottom;
        const offset = last>bottom ? last-bottom : first<top ? first-top : 0;
        if (offset) window.scrollBy({top:offset,behavior:'instant'});
      });
    };
    reveal();
    const stop = watchHeader(reveal);
    view?.addEventListener('resize',reveal);
    window.addEventListener('resize',reveal);
    return ()=>{
      stop();
      cancelAnimationFrame(frame);
      view?.removeEventListener('resize',reveal);
      window.removeEventListener('resize',reveal);
    };
  }, [active,width,error,undo]);
  const change = (index:number, value:string) => {
    setError(undefined);
    setUndo(undefined);
    update({...grid,cells:cells.map((old,i)=>i===index ? value : old)});
  };
  const replace = (next:GridDraft, paste=false) => {
    setError(undefined);
    setUndo(paste ? grid : undefined);
    setActive(0);
    update(next);
    requestAnimationFrame(()=>focus(0));
  };
  const advance = (index:number) => {
    const issue=cellProblem(cells[index]);
    if (issue) {
      setError({index,message:cellName(index,width)+issue});
      focus(index);
    } else if (index+1<cells.length) focus(index+1);
    else {
      const invalid=cells.findIndex(value=>cellProblem(value));
      if(invalid>=0) focus(invalid);
      else done.current?.focus();
    }
  };
  const signOrFraction = (sign:boolean) => {
    const value = cells[active].trim();
    const edited = sign
      ? (/^[-−－]/.test(value) ? value.slice(1) : '-' + value.replace(/^[+＋]/,''))
      : (/[/／]/.test(value) ? value : value + '/');
    if (edited.length<=32) change(active,edited);
    focus(active);
    requestAnimationFrame(()=>{
      const input=inputs.current[active];
      input?.setSelectionRange(input.value.length,input.value.length);
    });
  };
  const complete = () => {
    const result = formatGrid(grid,shape);
    if (result) { apply(result); return; }
    const index = cells.findIndex(value=>cellProblem(value));
    if(index>=0) {
      setError({index,message:cellName(index,width)+cellProblem(cells[index])});
      focus(index);
    }
  };
  return <section className="answer-cells-editor" aria-label="分格填写">
    <div className="grid-progress">
      <strong>{rows} 行 × {width} 列</strong>
      <span>已填 {ready} / {cells.length} 格</span>
    </div>
    {flexible && <div className="grid-width" role="group" aria-label="基向量个数">
      <p>每列写一个基向量，自己选择列数。</p>
      {Array.from({length:rows},(_,i)=>
        <button type="button" key={i} disabled={busy} aria-pressed={width===i+1} onClick={()=>{
          if (width===i+1) return;
          const resized=resizeGrid(grid,i+1);
          if (!resized) setError({message:'要减少的列里还有内容，请先清空相应格子。'});
          else replace(resized);
        }}>{i+1} 列</button>)}
    </div>}
    <p id="grid-tip">一格一个数，可填负数或分数。也可把整组数粘贴到任一格。</p>
    {grid.original && <details className="grid-original">
      <summary>查看原稿 · 填入前保留</summary>
      <code>{grid.original}</code>
    </details>}
    <div className="grid-brackets"
      style={{gridTemplateColumns:'repeat('+width+', minmax(0, 1fr))',maxWidth:(width*88+24)+'px'}}>
      {cells.map((cell,i) => <input
        type="text" autoComplete="off" spellCheck={false} inputMode="decimal"
        enterKeyHint={i===cells.length-1 ? 'done' : 'next'} maxLength={32}
        value={cell} key={i} disabled={busy}
        className={i===active ? 'current' : undefined}
        aria-label={cellName(i,width)}
        aria-invalid={error?.index===i || undefined}
        aria-describedby={error?.index===i ? 'grid-issue' : 'grid-tip'}
        ref={el=>{inputs.current[i]=el;}}
        onChange={event=>change(i,event.target.value)}
        onFocus={()=>setActive(i)}
        onKeyDown={event=>{
          if (event.key==='Enter' && !event.nativeEvent.isComposing) {
            event.preventDefault();
            advance(i);
          }
        }}
        onPaste={event=>{
          const raw=event.clipboardData.getData('text');
          const field=event.currentTarget;
          if (raw.length<=32 && !/[\r\n\t]/.test(raw) && numberText(raw)!==null &&
              field.value.length - ((field.selectionEnd ?? 0)-(field.selectionStart ?? 0)) + raw.length<=32) return;
          event.preventDefault();
          const block=readBlock(raw,shape);
          if (!block) {
            setError({message:'没能按题目要求分格，原内容已保留。请用空格分列、换行分行，检查是否有空格子。'});
            return;
          }
          replace({...grid,...block},true);
        }}
      />)}
    </div>
    {error && <p id="grid-issue" className="grid-alert" role="alert">{error.message}</p>}
    {undo && <button className="grid-undo" type="button" disabled={busy} onClick={()=>replace(undo)}>
      <Undo2 size={15} aria-hidden/>撤销整组粘贴</button>}
    <div className="grid-controls">
      <button type="button" disabled={busy} onPointerDown={event=>event.preventDefault()}
        onClick={()=>signOrFraction(true)}>± 正负</button>
      <button type="button" disabled={busy} onPointerDown={event=>event.preventDefault()}
        onClick={()=>signOrFraction(false)}>/ 分数线</button>
      <button type="button" disabled={busy} onPointerDown={event=>event.preventDefault()}
        onClick={()=>advance(active)}>下一格<ArrowRight size={14} aria-hidden/></button>
    </div>
    <div className="grid-foot">
      <span>{cellName(active,width)}</span>
      {saved && <span role="status">{saved}</span>}
    </div>
    <button type="button" className="grid-accept" ref={done} disabled={busy} onClick={complete}>
      <ArrowDownToLine size={16} aria-hidden/>填入答案<span>暂不提交</span>
    </button>
  </section>;
}
