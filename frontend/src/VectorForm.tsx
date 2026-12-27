import { useLayoutEffect, useRef, useState } from 'react';
import { Check, X } from 'lucide-react';
import { MathBlock } from './components';
import { pasteVector, vectorQuestion, type TrialVector, type SystemFields } from './vectorTrial';

export function VectorRows({ vector }: { vector: TrialVector }) {
  const { comparison, label, symbol } = vector;
  if (!comparison.length) return null;
  return (
    <table className="vector-rows" aria-label="逐行对照">
      <thead>
        <tr><th scope="col">行</th><th scope="col">{label}{symbol}</th><th scope="col">λ{symbol}</th><th scope="col">核对</th></tr>
      </thead>
      <tbody>
        {comparison.map(([left, right], i) => (
          <tr key={i} className={left === right ? '' : 'different'}>
            <th scope="row">{i + 1}</th>
            <td>{left}</td>
            <td>{right}</td>
            <td>{left === right
              ? <><Check aria-hidden size={15}/>相等</>
              : <><X aria-hidden size={15}/>不等</>}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function VectorForm({ vector, formId, verify, matrix }: {
  vector: TrialVector | SystemFields;
  formId: string;
  verify: (question: string) => void;
  matrix: string[];
}) {
  const system = 'names' in vector;
  const order = system ? vector.names.length : vector.order;
  const label = (i:number) => system ? vector.names[i].replace(/[1-4]/g,d=>'₀₁₂₃₄'[Number(d)]) : '';
  const [direction, setDirection] = useState<-1 | 0 | 1>(system ? 0 : vector.direction ?? 0);
  const [values, setValues] = useState(() =>
    Array.from({length: order}, (_, i) => vector.entries[i] ?? ''));
  const [active, setActive] = useState(0);
  const [error, setError] = useState<{index: number; reason: string}>();
  const [pasted, setPasted] = useState(false);
  const inputs = useRef<(HTMLInputElement | null)[]>([]);
  const form = useRef<HTMLFormElement>(null);
  useLayoutEffect(() => {
    if (!system || !error) return;
    const message = form.current?.querySelector('[role=alert]');
    const box = message?.closest('.chat-body');
    if (!message || !box) return;
    const bottom = message.getBoundingClientRect().bottom;
    if (bottom > box.getBoundingClientRect().bottom - 8)
      box.scrollTop += bottom - box.getBoundingClientRect().bottom + 8;
  }, [system, error]);
  useLayoutEffect(() => {
    const scroller = form.current?.closest<HTMLElement>('.chat-body');
    if (!scroller) return;
    scroller.scrollTop = 0;
    let frame = 0;
    const adjust = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const field = inputs.current.find(el => el && el === document.activeElement);
        if (!field) return;
        const rect = field.getBoundingClientRect();
        const area = scroller.getBoundingClientRect();
        const bottom = area.bottom - (area.height > 154 ? 75 : 8);
        if (rect.bottom > bottom) scroller.scrollTop += rect.bottom - bottom;
        else if (rect.top < area.top + 12) scroller.scrollTop += rect.top - area.top - 12;
      });
    };
    const resize = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(adjust);
    resize?.observe(scroller);
    scroller.addEventListener('focusin', adjust);
    return () => {
      cancelAnimationFrame(frame);
      scroller.removeEventListener('focusin', adjust);
      resize?.disconnect();
    };
  }, []);
  const change = (index: number, value: string) => {
    setError(undefined);
    setPasted(false);
    setValues(items => items.map((old, j) => index === j ? value : old));
  };
  const toggle = (key: '-' | '/') => {
    const input = inputs.current[active];
    if (!input) return;
    const value = input.value;
    const edited = key === '-'
      ? (/^[-−－]/.test(value) ? value.slice(1) : '-' + value.replace(/^[+＋]/,''))
      : (/[/／]/.test(value) ? value : value + '/');
    if (edited.length <= 20) change(active, edited);
    input.focus();
    requestAnimationFrame(() => input.setSelectionRange(input.value.length, input.value.length));
  };
  return (
    <form id={formId} ref={form} className="vector-form" onSubmit={event => {
      event.preventDefault();
      if (error) {
        inputs.current[error.index]?.focus();
        return;
      }
      const result = vectorQuestion(system ? vector : {...vector, direction}, values);
      if ('index' in result) {
        setError(result);
        inputs.current[result.index]?.focus();
        return;
      }
      inputs.current[active]?.blur();
      verify(result.question);
    }}>
      <div className="vector-context">
        {matrix.map(source => <MathBlock key={source} value={source} />)}
        {!system && vector.value !== null && <strong>λ = {vector.value}</strong>}
      </div>
      {!system && vector.fit === 'check_residual' && (
        <div className="fit-direction" role="group" aria-label="残差方向">
          {([0,1,-1] as const).map(d =>
            <button type="button" key={d} aria-pressed={direction === d} onClick={() => setDirection(d)}>
              {d === 1 ? 'b − Ax' : d === -1 ? 'Ax − b' : '两种都查'}
            </button>)}
        </div>
      )}
      <fieldset>
        <legend>{system ? '按变量名填写你的值' : <>填写列向量 {vector.symbol} 的 {order} 个分量</>}</legend>
        <p>{system ? (vector.claim==='解' && order>1 ? '可只填一项。留空不算 0。' :
          '填全各个值，核对你写的'+vector.claim+'。') : '按从上到下的顺序填写，可粘贴整组数值。'}</p>
        <div className={system ? 'vector-inputs system-inputs' : 'vector-inputs'}>
          {values.map((value, i) => (
            <label key={i} className={active === i ? 'selected' : ''}>
              <span aria-hidden>{system ? label(i) : <>{vector.symbol}<sub>{i+1}</sub></>}</span>
              <input ref={element => { inputs.current[i] = element; }} type="text" inputMode="decimal"
                enterKeyHint={i < values.length-1 ? 'next' : 'done'} autoComplete="off"
                aria-label={system ? '填写 '+label(i)+' 的值' : '向量第 ' + (i+1) + ' 个分量'}
                placeholder={system ? '数值' : undefined} aria-invalid={error?.index===i}
                aria-describedby={error?.index===i ? formId + '-error' : undefined}
                value={value} maxLength={20} onFocus={() => setActive(i)}
                onChange={e=>change(i,e.target.value)}
                onKeyDown={e=>{
                  if (e.key === 'Enter' && !e.nativeEvent.isComposing && i+1 < values.length) {
                    e.preventDefault(); inputs.current[i+1]?.focus();
                  }
                }}
                onPaste={e=>{
                  const raw = e.clipboardData.getData('text');
                  const pasted = pasteVector(raw,order);
                  if (pasted) {
                    e.preventDefault();
                    setValues(pasted); setError(undefined); setPasted(true);
                  } else if (raw.length + value.length - ((e.currentTarget.selectionEnd ?? 0) - (e.currentTarget.selectionStart ?? 0)) > 20 ||
                     /[,，;；、()[\]{}=\n]/.test(raw)) {
                    e.preventDefault();
                    setPasted(false);
                    setError({index:i,reason:'请粘贴单个数，或恰好 ' + order + ' 个用逗号隔开的分量。'});
                  }
                }}/>
              {system && error?.index===i && <span className="vector-error" id={formId+'-error'} role="alert">
                {label(i)} · {error.reason}
              </span>}
            </label>
          ))}
        </div>
        {!system && error && <p className="vector-error" id={formId+'-error'} role="alert">第 {error.index+1} 个分量 · {error.reason}</p>}
        {pasted && <p role="status">已读出 {values.length} 个分量，请核对顺序和符号。</p>}
        <div className="vector-edit-keys">
          <button type="button" onPointerDown={e=>e.preventDefault()} onClick={()=>toggle('-')}>± 正负号</button>
          <button type="button" onPointerDown={e=>e.preventDefault()} onClick={()=>toggle('/')}>/ 分数线</button>
        </div>
      </fieldset>
      <small>{system ? '支持分数，也可按左到右、上到下的顺序粘贴整组数值。' : vector.fit
        ? {check_x:'分别检查精确解和最小二乘解。', check_fit:'检查残差与每一列是否正交。',
           check_exact:'将你的系数代回原方程，逐行比较左右两边。',
           check_projection:'检查列空间归属和正交条件。', check_residual:'先还原投影点，再检查正交条件。'}[vector.fit]
        : vector.value === null ? '未指定 λ，将按非零分量试算。' : '按给定的特征值逐行比较。'}核验后可恢复原提问。</small>
    </form>
  );
}
