import { useLayoutEffect, useRef, useState } from 'react';
import { Eye, LoaderCircle, PencilLine } from 'lucide-react';
import { api, APIError } from './api';
import { MathBlock } from './components';
import { readbackArithmetic, readbackMatrix } from './writing';

type Preview = { reading: string; layout: string };

// Keyed to the current question and text by the caller. Typing or navigating
// immediately discards a stale readback, including a delayed response.
export default function VariantPreview({ variantId, answer, busy, edit }: {
  variantId: string;
  answer: string;
  busy: boolean;
  edit: () => void;
}) {
  const [result, setResult] = useState<Preview>();
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const card = useRef<HTMLDivElement>(null);
  const format = result && (readbackMatrix(result.reading) ?? readbackArithmetic(result.reading));
  const preview = async () => {
    if (!answer.trim() || pending || busy) return;
    setPending(true);
    setError('');
    try {
      const data = await api<Preview>('/variants/' + variantId + '/preview', 'POST', { answer });
      setResult(data);
    } catch (err) {
      setError(err instanceof APIError && err.status === 422 ? err.message :
        '暂时无法预览。输入已保留，可以稍后再试。');
    } finally {
      setPending(false);
    }
  };
  useLayoutEffect(() => {
    if (!result && !error) return;
    const view = card.current;
    if (!view) return;
    const frame = requestAnimationFrame(() => view.scrollIntoView({block: 'nearest'}));
    return () => cancelAnimationFrame(frame);
  }, [result, error]);
  return (
    <div className="variant-preview" ref={card}>
      {!result && (
        <button type="button" className="variant-look" disabled={!answer.trim() || busy || pending}
          onClick={preview}>
          {pending ? <LoaderCircle className="spin" size={17}/> : <Eye size={17}/>}
          {pending ? '正在读取…' : error ? '重新预览' : '先看读法'}
          <span>不计作答</span>
        </button>
      )}
      {(result || error) && (
        <div className={error ? 'variant-reading warn' : 'variant-reading'} role={error ? 'alert' : 'status'}>
          {error ? <p>{error}</p> : result && (
            <>
              <strong>读作 · {result.layout}</strong>
              {format ? <MathBlock value={format.latex}/> : <code>{result.reading}</code>}
              <p>请核对符号和顺序。尚未判对错。</p>
            </>
          )}
          <button type="button" disabled={busy} onClick={edit}><PencilLine size={15}/>返回填写</button>
        </div>
      )}
    </div>
  );
}
