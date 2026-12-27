import { useRef, useState } from 'react';
import { Check, CircleAlert, Minus } from 'lucide-react';
import { buildQR, type QRInput, type QRResult } from './qrTrial';

type Field = 'Q'|'R';
const names: Field[] = ['Q','R'];

export function QRForm({ source, formId, verify }: {
  source:QRInput; formId:string; verify:(question:string)=>void;
}) {
  const [fields,set] = useState({Q:source.q ?? '', R:source.r ?? ''});
  const [active,select] = useState<Field>('Q');
  const [issue,warn] = useState<{field:Field; text:string}>();
  const inputs = useRef<Partial<Record<Field,HTMLTextAreaElement|null>>>({});
  const focus = (name:Field) => {
    const input=inputs.current[name];
    input?.focus({preventScroll:true});
    input?.scrollIntoView({block:'nearest'});
  };
  function update(name:Field,text:string) {
    set(current=>({...current,[name]:text}));
    warn(undefined);
  }
  function insert(symbol:string) {
    const input=inputs.current[active];
    if (!input) return;
    const {selectionStart:start, selectionEnd:end}=input;
    update(active,input.value.slice(0,start)+symbol+input.value.slice(end));
    focus(active);
    requestAnimationFrame(()=>input.setSelectionRange(start+symbol.length,start+symbol.length));
  }
  return (
    <form id={formId} className="qr-form" onSubmit={e=>{
      e.preventDefault();
      const result=buildQR(source,fields.Q,fields.R);
      if (!result.question) {
        const name=result.field ?? 'Q';
        warn({field:name,text:result.error ?? '检查矩阵写法。'});
        focus(name);
        return;
      }
      verify(result.question);
    }}>
      <div className="qr-original"><b>{source.label}</b><code>{source.entries.map(row=>row.join('  ')).join('\n')}</code></div>
      <p id={formId+'-hint'}>空格分列，回车或分号换行。可写 1/√2。</p>
      {names.map(name=><div key={name} className="qr-field">
        <label htmlFor={formId+name}>填写矩阵 {name}</label>
        <small>{name==='Q' ? source.entries.length+' 行，每列长度为 1' : source.entries[0].length+' 列，主对角线下为 0'}</small>
        <textarea id={formId+name} spellCheck={false} autoCapitalize="off" autoComplete="off" rows={2}
          aria-invalid={issue?.field===name} aria-describedby={issue?.field===name ? formId+'-error' : formId+'-hint'}
          ref={node=>{inputs.current[name]=node;}} value={fields[name]} onFocus={()=>select(name)}
          onChange={e=>update(name,e.target.value)} placeholder={name==='Q' ? '输入 Q，可写 1/√2 [ … ]' : '输入 R，零也要填'}/>
        {issue?.field===name && <p role="alert" id={formId+'-error'}>{issue.text}</p>}
      </div>)}
      <div className="vector-edit-keys" role="group" aria-label={'为 '+active+' 插入符号'}>
        {['√','/','−',';'].map((symbol,i)=><button key={symbol} type="button"
          aria-label={'插入'+['根号','分数线','负号','分号'][i]}
          onPointerDown={e=>e.preventDefault()} onClick={()=>insert(symbol)}>{symbol}</button>)}
      </div>
      <p>整体系数写在方括号前。建议填写分数或根式，避免四舍五入带来误差。</p>
    </form>
  );
}

export function QRSteps({trial,choose}:{trial:QRResult;choose:(index:number)=>void}) {
  return (
    <ol className="qr-status" aria-label="四项核验">
      {['维数匹配','列正交归一','上三角结构','乘积还原'].map((text,i)=>{
        const state=trial.steps[i];
        const Icon=state==='pass' ? Check : state==='issue' ? CircleAlert : Minus;
        const label=state==='pass' ? '通过' : state==='issue' ? '需检查' : '待查';
        return <li key={text} data-state={state}>
          <button type="button" disabled={state==='pending'} aria-label={text+'，'+label}
            onClick={()=>choose(i)}>
            <Icon size={15} aria-hidden/>{text}
          </button>
        </li>;
      })}
    </ol>
  );
}
