import { useId, useLayoutEffect, useRef, useState } from 'react';
import { Calculator, LoaderCircle, X } from 'lucide-react';
import { api } from './api';
import type { ReplyReviewBody } from './aiChat';
import { MathBlock } from './components';
import AnswerMath from './AnswerMath';

type Review = {
  kind: 'review';
  scope: 'eigen' | 'polynomial' | 'fit' | 'normal' | 'qr' | 'calculation';
  source: string;
  title: string;
  reason: string;
  answer: string;
  correction: string | null;
} | { kind: 'unsupported' };

function Compared({ result }: { result: Review }) {
  if (result.kind === 'unsupported') return (
    <p>本站暂时读不清这道题。可把矩阵和问题写在同一条消息里，再点「本站验算」。</p>
  );
  return (
    <>
      <details className="audit-source">
        <summary>查看复核所用的题目数据</summary>
        {result.source.split(',\\quad ').map((item,i) => <MathBlock key={i} value={item} />)}
      </details>
      {result.correction ? (
        <>
          <strong className="audit-conflict">发现矛盾 · 本站重新验算</strong>
          <AnswerMath text={result.correction} />
          <p>原回答已保留，复核不改变成绩。</p>
        </>
      ) : (
        <>
          <strong>{result.title}</strong>
          <MathBlock value={result.answer}/>
          <p>{result.reason}</p>
          <p className="audit-limit">{result.scope === 'calculation'
            ? '这里只重算了原题，请对照上方讲解检查过程。'
            : result.scope === 'qr'
              ? '已用原矩阵重算。复核只覆盖明确的列关系和能成对读出的精确 Q、R。等价分解可以不同，其余推导请自行对照。'
            : result.scope === 'normal'
              ? '已按列重算 AᵀA 和 Aᵀb，只核对能读清的明确数值。'
            : result.scope === 'fit'
              ? '复核了能读清的系数、投影、残差等数值。不同系数可以得到同一投影，未写明方向的残差会核对两种符号。其余推导请自行对照。'
              : '只核对能读清的部分等式或结论，不能保证整段讲解正确。'}</p>
        </>
      )}
    </>
  );
}

export default function ReplyReview({ data }: { data: ReplyReviewBody }) {
  const [open, show] = useState(false);
  const [result, accept] = useState<Review>();
  const [busy, loading] = useState(false);
  const [error, fail] = useState('');
  const id = useId();
  const region = useRef<HTMLElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const previous = typeof data.previous === 'string' ? [data.previous] : data.previous ?? [];
  const request = async () => {
    if (busy || result) return;
    loading(true);
    fail('');
    try {
      const value = await api<Review>('/ai-chat/check', 'POST', data);
      if (value.kind !== 'review' && value.kind !== 'unsupported') throw new Error('本站还不支持这项复核。');
      accept(value);
    } catch (e) {
      fail(e instanceof Error ? e.message : '暂时未能复核，请重试。');
    } finally {
      loading(false);
    }
  };
  useLayoutEffect(() => {
    if (!open || !region.current) return;
    const card = region.current;
    const box = card.closest<HTMLElement>('.chat-body');
    if (!box) return;
    const area = box.getBoundingClientRect();
    const rect = card.getBoundingClientRect();
    if (rect.bottom > area.bottom || rect.top < area.top) box.scrollTop += rect.top - area.top - 8;
  }, [open, result, error]);
  return (
    <>
      <button className="audit-trigger" type="button" ref={trigger} onClick={() => show(!open)}
        aria-expanded={open} aria-controls={open ? id : undefined}>
        <Calculator size={15} />{open ? '收起复核' : '复核讲解'}
      </button>
      {open && (
        <section id={id} ref={region} className="reply-audit" aria-label="本站复核讲解">
          <div className="audit-title">
            <strong>本站复核</strong>
            <button type="button" aria-label="关闭复核" onClick={() => {
              show(false);
              trigger.current?.focus();
            }}><X size={17}/></button>
          </div>
          {result ? <Compared result={result}/> : (
            <>
              <p>仅把这次提问、回答{previous.length > 0 ? '和相关的前 ' + previous.length + ' 条提问' : ''}发到本站。
                不调用云端 AI，不扣次数，不改分。</p>
              <details>
                <summary>查看将复核的文字</summary>
                {previous.map((text,i) => <p key={i}>前文 {i+1} · {text}</p>)}
                <p>提问 · {data.question}</p>
                <p>回答 · {data.reply}</p>
              </details>
              {error && <p role="alert">{error}</p>}
              <button className="audit-submit" type="button" onClick={request} disabled={busy}>
                {busy && <LoaderCircle className="spin" size={16} />}
                {busy ? '正在重新计算…' : error ? '重新复核' : '发送到本站复核'}
              </button>
            </>
          )}
        </section>
      )}
    </>
  );
}
