import { useEffect, useRef, useState } from 'react';
import { Calculator, ChevronLeft, ChevronRight, Lightbulb, LoaderCircle } from 'lucide-react';
import { api } from './api';
import WorkLink from './WorkLink';
import { reference } from './worksheetRows';
import { MathBlock } from './components';
import { SubstitutionCheck } from './SubstitutionCheck';
import { isPair, type DetailProps, type Props, type Result } from './checkResult';
export type { CheckBody } from './checkResult';

const samples = [
  '解方程组 x+y=3，2x+3y=8', '解 (x+y)/2=3，(x-y)/2=1',
  'x+y=3，2x+3y=8，我算 x=2，y=1 对吗？',
  'x+y+z=3，y+z=2，我先算 x=1，这步对吗？',
  'u=(3,2)，v=(1,−1)，求u在v上的投影',
  'A=[1 0;1 1;1 2]，b=(1,2,4)，求最小二乘解',
  'A=[1 0;1 1;1 2]，求 QR 分解',
  'B=[1 2 0;1 2 1;0 0 1]，求施密特正交化',
  '求 [2 3;1 4] 的逆矩阵', '计算 [1 2;3 4] × [2;1]',
  'A=[1 2 3;2 4 6]，求 Ax=0 的基础解系',
  '求 [2 1;0 2] 的特征值与特征向量',
  'B=[7 0;5 4]，λ=7，v=(3,5) 对吗？',
  '求 [1 1 0;0 2 1;0 0 3] 的特征多项式',
  '求 [2 1;1 2] 的相似对角化',
  'A=[1 2;0 1]，B=[2 0;1 3]，求 2A−B',
];

type View = typeof import('./CheckDetails').default;

function useCheckView(enabled: boolean) {
  const [view, setView] = useState<View>();
  const [offline, setOffline] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    if (!enabled || view) return;
    let active = true;
    // Fetch the optional view alongside the calculation. It never owns
    // the request, so a view retry cannot repeat a POST.
    import('./CheckDetails').then(
      module => { if (active) setView(() => module.default); },
      () => { if (active) setOffline(true); },
    );
    return () => { active = false; };
  }, [enabled, reload, view]);
  return { View: view, offline, retry: () => { setOffline(false); setReload(n => n + 1); } };
}

function SimpleResult({result, calculate, reading}: Pick<DetailProps, 'result' | 'calculate'> & {
  reading: (open: boolean) => void;
}) {
  if (result.kind === 'math') return (
    <div className={result.issue ? 'site-answer issue' : 'site-answer'}>
      <h3>{result.title}</h3>
      {result.equationTrial && <MathBlock value={result.equationTrial.values} />}
      {result.partialTrial && <MathBlock value={result.partialTrial.values} />}
      <MathBlock value={result.answer} />
      <p>{result.reason}</p>
      {result.equationTrial?.inline && <SubstitutionCheck work={result.equationTrial.inline}/>}
      {!!(result.frames.length || result.details.length) && (
        <details className="site-original" onToggle={e => reading(e.currentTarget.open)}>
          <summary>查看文字步骤</summary>
          {[...result.frames, ...result.details].map((item, i) => (
            <div key={i}>
              <p>{item.caption}</p>
              {item.action && <MathBlock value={item.action} />}
              {result.frames[i] && <blockquote>{result.frames[i].rows.map(row => row.join('  ')).join('\n')}</blockquote>}
            </div>
          ))}
        </details>
      )}
    </div>
  );
  return (
    <div className="matrix-choice">
      {result.actions.length ? (
        <div role="group" aria-label="选择运算">
          {result.actions.map(name => (
            <button type="button" key={name} onClick={() => result.kind === 'vectors' || result.kind === 'fit'
              ? calculate(name, result.input, true) : calculate(name)}>{name}</button>
          ))}
        </div>
      ) : <p>请核对原文中的维度，或精简原文后重试。</p>}
    </div>
  );
}

export default function SiteCheck({ body, sample, calculate, canReselect, editor, worksheet }: Props) {
  const [result, setResult] = useState<Result>();
  const [failure, setFailure] = useState('');
  const [trial, setTrial] = useState(0);
  const request = useRef<{ trial: number; promise: Promise<Result> } | null>(null);
  const free = 'question' in body;
  const blank = free && !body.question;
  const { View, offline, retry } = useCheckView(free && !blank && !body.hint);
  // Do not pull the text out from under someone reading it on a slow link.
  const [reading, keepText] = useState(false);
  useEffect(() => {
    if (blank) return;
    let active = true;
    if (request.current?.trial !== trial)
      request.current = { trial, promise: api<Result>('/ai-chat/check', 'POST', body) };
    request.current.promise
      .then(reply => {
        if (!active) return;
        // Never show a full answer if an older server ignores hint mode.
        setResult(body.hint && reply.kind!=='hint' ? {kind:'unsupported'} : reply);
      })
      .catch(e => { if (active) setFailure(e instanceof Error ? e.message : '验算未完成。'); });
    return () => { active = false; };
  }, [body, trial, blank]);
  return (
    <section className="site-check" aria-label={body.hint?'本站提示':'本站验算'}>
      <h3>{body.hint ? <Lightbulb size={19}/> : <Calculator size={18} />}{body.hint ? '只给下一步' : editor.open
        ? (result?.kind === 'matrix' || (result?.kind === 'math' && result.qrTrial) ? '核验我的 QR'
          : result?.kind === 'math' && result.system ? '代回方程组' : '核验我的向量')
        : free ? '本站验算' : '本站核对草稿'}</h3>
      <p className="site-note">{body.hint
        ? ('context' in body
          ? body.context.steps.length ? '根据题目和 ' + body.context.steps.length + ' 步原稿' : '仅根据题目'
          : '本站提示') + '，不发给云端 AI，不提交作答。'
        : !free ? '本站核对，不发给云端 AI，不改分。'
        : editor.open || (result?.kind==='math' && result.system)
        ? '仅本站验算，不占 AI 次数，不改分。' : '由学习服务器计算，不调用云端 AI，不占答疑次数，不改分。'}</p>
      {!editor.open && result?.kind === 'math' && result.fit ? (
        <button type="button" className="matrix-return" onClick={() => calculate(undefined, result.fit?.input, true)}>
          <ChevronLeft size={15} />用同一组 A 和 b，换个问题
        </button>
      ) : result?.kind === 'math' && result.geometry ? (
        <button type="button" className="matrix-return" onClick={() => calculate(undefined, result.geometry?.input, true)}>
          <ChevronLeft size={15} />用原向量，换个运算
        </button>
      ) : canReselect && !editor.open && <button type="button" className="matrix-return" onClick={() => calculate()}>
        <ChevronLeft size={15} />{result?.kind === 'math' && isPair(result) ? '用这两个矩阵，换个运算' : '同一矩阵，换个运算'}
      </button>}
      {blank ? (
        <div className="site-examples">
          <strong>先填一道数值题</strong>
          <p>选例题后可以先改数字。矩阵用空格分列，分号或回车分行。分式可写成 x/2 或 (x+y)/2。</p>
          {samples.map(text => (
            <button key={text} type="button" onClick={() => sample(text)}>{text}<ChevronRight size={16}/></button>
          ))}
        </div>
      ) : failure ? (
        <div role="alert" className="chat-warning">
          {failure}
          <button type="button" onClick={() => { setFailure(''); setTrial(t => t + 1); }}>{body.hint ? '重新获取提示' : '重新验算'}</button>
        </div>
      ) : !result ? (
        <p className="chat-wait" role="status"><LoaderCircle className="spin" size={17}/>{body.hint?'正在准备提示…':'正在验算…'}</p>
      ) : result.kind === 'hint' ? (
        <div className="next-hint" role="status">
          <h4>{result.line ? result.title.replace('第 ' + result.line + ' 步', reference(worksheet, result.line)) : result.title}</h4>
          {'context' in body && result.line>0 && body.context.steps[result.line-1] &&
            <blockquote>{body.context.steps[result.line-1]}</blockquote>}
          {result.line > 0 && <WorkLink sheet={worksheet} line={result.line} />}
          <p>{result.action}</p>
          <details>
            <summary>做完这一步，怎么自检？</summary>
            <p>{result.prompt}</p>
          </details>
          {!result.line && <WorkLink sheet={worksheet} line={0} />}
        </div>
      ) : body.hint ? (
        <div className="site-examples" role="status">
          <strong>还没读准这道题，原文已保留</strong>
          <p>请写清要做的运算和已知条件。比如“求 [2 3;1 4] 的逆矩阵”，或“x+y=3，2x+3y=8，我算 x=1 对吗？”</p>
        </div>
      ) : result.kind !== 'draft' && result.kind !== 'unsupported' ? (
        View && !reading ? <View result={result} editor={editor} calculate={calculate} /> : (
          <>
            {View ? (
              <button className="matrix-return" type="button" onClick={() => keepText(false)}>
                切换到互动演算 <ChevronRight size={15} />
              </button>
            ) : offline ? (
              <div className="chat-warning" role="alert">
                互动演算加载失败，已保留验算结果和原文。
                <button type="button" onClick={() => { keepText(false); retry(); }}>重新加载演算</button>
              </div>
            ) : <p role="status" className="chat-wait">正在加载互动演算…</p>}
            <SimpleResult result={result} calculate={calculate} reading={keepText} />
          </>
        )
      ) : result.kind === 'draft' ? (
        <section className={'chat-check ' + result.check.state}>
          <span>草稿核对{result.check.line ? ' · ' + reference(worksheet, result.check.line) : ''}</span>
          <strong>{result.check.title}</strong>
          {'context' in body && result.check.line > 0 && (
            <blockquote>{body.context.steps[result.check.line - 1]}</blockquote>
          )}
          <WorkLink sheet={worksheet} line={result.check.line} />
          <p>{result.check.detail}</p>
        </section>
      ) : (
        <div className="site-examples">
          <strong>暂时无法验算，已保留原文</strong>
          <p>{free
            ? '一次写一个问题。可验算 2 到 4 维实向量、四阶以内的数值矩阵或 2 到 4 行线性方程。核对一组解时，在原方程后加上“我算 x=1，y=2 对吗？”。求投影请写明方向，例如 u=(3,2)，v=(1,0)，求 u 在 v 上的投影。'
            : '这份草稿还不能按规则核对。请检查式子的符号和行列，或带上步骤向 AI 提问。'}</p>
        </div>
      )}
      {!blank && !editor.open && (
        <details className="site-original">
          <summary>核对本次原文</summary>
          {free ? <><p>{body.question}</p>{body.previous && (Array.isArray(body.previous)
            ? body.previous.map((q,i) => <p key={i}>前文 {i+1} · {q}</p>)
            : <p>上一问 · {body.previous}</p>)}</>
            : body.context.steps.map((s, i) => <p key={i}>{reference(worksheet, i + 1)} · {s}</p>)}
        </details>
      )}
    </section>
  );
}
