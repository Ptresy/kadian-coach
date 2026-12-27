import { useEffect, useRef, useState } from 'react';
import { Calculator, ChevronDown, ChevronLeft, ChevronRight, LoaderCircle } from 'lucide-react';
import { api } from './api';
import type { DraftCheck } from './aiChat';
import { MathBlock } from './components';
import { VectorForm, VectorRows } from './VectorForm';
import type { TrialVector } from './vectorTrial';
import { VectorMenu, ProjectionResult, type Geometry, type VectorChoices } from './VectorGeometry';
import { drawing, readableColumns } from './projection';

type Detail = { caption: string; action: string };
type Frame = Detail & { rows: string[][]; changed: number[] };
type MathWork = {
  kind: 'math'; title: string; source: string; answer: string; reason: string; carried: boolean;
  frames: Frame[]; split: number; details: Detail[];
  issue?: boolean;
  vector?: TrialVector;
  geometry?: Geometry;
  eigen?: { matrix: string; values: string[] };
};
type MatrixInput = { label: string; entries: string[][]; rows: number; columns: number };
type MatrixChoices = (MatrixInput & { kind: 'matrix'; actions: string[] }) |
  { kind: 'pair'; operands: MatrixInput[]; compatible: boolean; actions: string[] };
type Result = MathWork | MatrixChoices | VectorChoices | { kind: 'draft'; check: DraftCheck } | { kind: 'unsupported' };
export type CheckBody = { question: string; previous?: string | string[] } |
  { context: { exercise_id: string; steps: string[] } };

function RowBoard({ rows, changed, split, label }: {
  rows: string[][]; changed?: number[]; split?: number; label?: string;
}) {
  return (
    <div className="site-board" tabIndex={0} role="region" aria-label="当前矩阵，可横向滚动">
      <table aria-label={label ? '原矩阵 ' + label : '消元后的各行'}>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className={changed?.includes(i) ? 'changed' : ''}>
              {row.map((value, j) => (
                <td key={j} className={split && j === split ? 'divider' : ''}>
                  {value.replace('-', '−')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Walk({ result, calculate, start }: { result: MathWork; calculate: Props['calculate']; start: () => void }) {
  const [index, setIndex] = useState(0);
  const panel = useRef<HTMLElement>(null);
  const picker = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const choices = picker.current;
    if (!choices) return;
    // KaTeX and its fonts can arrive well after the first paint. Keep the
    // choices above the fixed footer until the student takes over scrolling.
    const scroll = choices.closest<HTMLElement>('.chat-body');
    const card = choices.closest<HTMLElement>('.site-check');
    if (!scroll || !card) return;
    let active = true;
    const reveal = () => {
      if (!active) return;
      const gap = choices.getBoundingClientRect().bottom - scroll.getBoundingClientRect().bottom;
      if (gap > 0) scroll.scrollTop += gap + 16;
    };
    const frame = requestAnimationFrame(reveal);
    const sizes = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(reveal);
    sizes?.observe(card);
    sizes?.observe(scroll);
    const gestures = ['wheel', 'pointerdown', 'touchstart', 'keydown'];
    const release = () => {
      active = false;
      cancelAnimationFrame(frame);
      sizes?.disconnect();
      gestures.forEach(name => scroll.removeEventListener(name, release));
    };
    gestures.forEach(name => scroll.addEventListener(name, release, { passive: true }));
    return release;
  }, [result]);
  const frames = result.frames;
  const present = (s: string) => result.geometry ? readableColumns(s) : s;
  const plot = result.geometry?.picture;
  const inputs = result.source.split(',\\quad ');
  const unknowns = inputs.length === 3 && inputs[2].startsWith('(') ? inputs.pop() : undefined;
  const steps = [...frames, ...result.details];
  const item = steps[index];
  const title = frames.length
    ? index === 0 ? '起点' : '第 ' + index + ' 步'
    : '第 ' + (index + 1) + ' 项';
  return (
    <>
      <div className="site-source">
        <span>{unknowns
          ? <>未知数顺序 <MathBlock inline value={unknowns} /></>
          : result.carried && result.geometry ? '沿用上一问的向量'
          : result.carried ? isPair(result) ? '沿用上一问的矩阵 A 和 B' : '沿用上一问的原矩阵' : '按下面的数据验算'}</span>
        <div className="site-givens">
          {inputs.map((expr, i) => <MathBlock key={i} value={present(expr)} />)}
        </div>
      </div>
      <section className={result.issue ? 'site-answer issue' : 'site-answer'}>
        <div className="site-answer-label">
          <h3>{result.title}</h3>
          {plot && drawing(plot) && (
            <button type="button" className="jump-plot" aria-label="查看投影图" onClick={e => {
              const figure = e.currentTarget.closest('section')?.querySelector('figure');
              figure?.focus({ preventScroll: true });
              figure?.scrollIntoView({ block: 'center' });
            }}>看图</button>
          )}
          {item && <button type="button" onClick={() => {
            panel.current?.focus({ preventScroll: true });
            panel.current?.scrollIntoView({ block: 'center' });
          }}>看演算<ChevronDown size={16} /></button>}
        </div>
        <MathBlock value={present(result.answer)} />
        <p>{result.reason}</p>
        {result.geometry?.operation === 'projection' && <ProjectionResult data={result.geometry}
          swap={name => calculate(name, result.geometry?.input, true)} />}
        {result.vector && (
          <>
            <VectorRows vector={result.vector} />
            <button type="button" className="trial-entry" onClick={start}>
              {result.vector.entries.length ? '修改向量再验' : '代入我的向量'}<ChevronRight size={16}/>
            </button>
          </>
        )}
        {result.eigen && <div ref={picker} className="eigen-pick" role="group" aria-label="按特征值求特征向量">
          <span>选一个特征值，求对应的特征向量</span>
          {result.eigen.values.map(value => (
            <button type="button" key={value} aria-label={'求 λ=' + value + ' 的特征向量'}
              onClick={() => calculate('λ=' + value + ' 对应的特征向量', result.eigen?.matrix)}>
              λ = {value.replace('-', '−')} <ChevronRight size={15} />
            </button>
          ))}
        </div>}
      </section>
      {item && (
        <section ref={panel} tabIndex={-1} className="site-walk" aria-label="验算过程">
          <div className="site-walk-nav">
            <button type="button" aria-label="上一步验算" disabled={!index} onClick={() => setIndex(index - 1)}>
              <ChevronLeft size={18} />上一步
            </button>
            <span>{title}{steps.length > 1 && ' / ' + (steps.length - (frames.length ? 1 : 0))}</span>
            <button type="button" aria-label="下一步验算" disabled={index + 1 >= steps.length}
              onClick={() => setIndex(index + 1)}>下一步<ChevronRight size={18} /></button>
          </div>
          <div aria-live="polite" aria-atomic="true">
            <p>{item.caption}</p>
            {item.action && <MathBlock value={present(item.action)} />}
            {frames[index] && <RowBoard rows={frames[index].rows} changed={frames[index].changed} split={result.split} />}
          </div>
        </section>
      )}
    </>
  );
}

function isPair(result: MathWork) {
  return /,\\quad [AB]=/.test(result.source);
}

const samples = [
  '解方程组 x+y=3，2x+3y=8', '解 (x+y)/2=3，(x-y)/2=1',
  'u=(3,2)，v=(1,−1)，求u在v上的投影',
  '求 [2 3;1 4] 的逆矩阵', '计算 [1 2;3 4] × [2;1]',
  'A=[1 2 3;2 4 6]，求 Ax=0 的基础解系',
  '求 [2 1;0 2] 的特征值与特征向量',
  'B=[7 0;5 4]，λ=7，v=(3,5) 对吗？',
  '求 [1 1 0;0 2 1;0 0 3] 的特征多项式',
  '求 [2 1;1 2] 的相似对角化',
  'A=[1 2;0 1]，B=[2 0;1 3]，求 2A−B',
];

type Props = {
  body: CheckBody;
  sample: (s: string) => void;
  calculate: (operation?: string, source?: string, preserve?: boolean) => void;
  canReselect: boolean;
  editor: {
    open: boolean;
    formId: string;
    start: () => void;
    verify: (question: string) => void;
    restore?: () => void;
  };
};

function MatrixMenu({ matrix, choose }: { matrix: MatrixChoices; choose: (action: string) => void }) {
  const inputs = matrix.kind === 'pair' ? matrix.operands : [matrix];
  const compare = matrix.kind === 'pair' && matrix.actions.includes('AB') && matrix.actions.includes('BA');
  return (
    <div className="matrix-choice">
      <div className="choice-inputs">
        {inputs.map(item => (
          <div key={item.label}>
            <span>矩阵 {item.label} · {item.rows} 行 × {item.columns} 列</span>
            <RowBoard rows={item.entries} label={item.label} />
          </div>
        ))}
      </div>
      {matrix.actions.length ? (
        <>
          <h4>想算什么？</h4>
          <p>{compare ? '换个顺序，AB 和 BA 可能不同。' : '选一项加入问题并验算。可以随时换一项。'}</p>
          <div role="group" aria-label="选择矩阵运算"
            className={matrix.kind === 'pair' && matrix.actions.length >= 3 ? 'pair-operations' : undefined}>
            {matrix.actions.map(name => (
              <button type="button" key={name} onClick={() => choose(name)}>{name}</button>
            ))}
          </div>
        </>
      ) : matrix.kind === 'pair' && !matrix.compatible ? (
        <p>两个矩阵行列数不同，无法直接相加减。两个顺序相乘时，左侧列数都和右侧行数不同。请核对行列或单独输入一个矩阵。</p>
      ) : <p>原文接近字数上限，请先返回精简一下。</p>}
    </div>
  );
}

export default function SiteCheck({ body, sample, calculate, canReselect, editor }: Props) {
  const [result, setResult] = useState<Result>();
  const [failure, setFailure] = useState('');
  const [trial, setTrial] = useState(0);
  const request = useRef<{ trial: number; promise: Promise<Result> } | null>(null);
  const free = 'question' in body;
  const blank = free && !body.question;
  useEffect(() => {
    if (blank) return;
    let active = true;
    if (request.current?.trial !== trial)
      request.current = { trial, promise: api<Result>('/ai-chat/check', 'POST', body) };
    request.current.promise
      .then(reply => { if (active) setResult(reply); })
      .catch(e => { if (active) setFailure(e instanceof Error ? e.message : '验算未完成。'); });
    return () => { active = false; };
  }, [body, trial, blank]);
  return (
    <section className="site-check" aria-label="本站验算">
      <h3><Calculator size={18} />{editor.open ? '核验我的向量' : free ? '本站验算' : '本站核对草稿'}</h3>
      <p className="site-note">{editor.open ? '仅在本站验算，不占 AI 次数，不改分。' : '由学习服务器计算，不调用云端 AI，不占答疑次数，不改分。'}</p>
      {!editor.open && editor.restore && (
        <button className="matrix-return" type="button" onClick={editor.restore}>
          <ChevronLeft size={15} />恢复原提问
        </button>
      )}
      {result?.kind === 'math' && result.geometry ? (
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
          <button type="button" onClick={() => { setFailure(''); setTrial(t => t + 1); }}>重新验算</button>
        </div>
      ) : !result ? (
        <p className="chat-wait" role="status"><LoaderCircle className="spin" size={17}/>正在验算…</p>
      ) : result.kind === 'matrix' || result.kind === 'pair' ? (
        <MatrixMenu matrix={result} choose={calculate} />
      ) : result.kind === 'vectors' ? (
        <VectorMenu menu={result} choose={name => calculate(name, result.input, true)}/>
      ) : result.kind === 'math' ? (
        editor.open && result.vector ? (
          <VectorForm matrix={result.source.split(',\\quad ')[0]} formId={editor.formId}
            vector={result.vector} verify={editor.verify} />
        ) : <Walk result={result} calculate={calculate} start={editor.start} />
      ) : result.kind === 'draft' ? (
        <section className={'chat-check ' + result.check.state}>
          <span>草稿核对{result.check.line ? ' · 第 ' + result.check.line + ' 步' : ''}</span>
          <strong>{result.check.title}</strong>
          {'context' in body && result.check.line > 0 && (
            <blockquote>{body.context.steps[result.check.line - 1]}</blockquote>
          )}
          <p>{result.check.detail}</p>
        </section>
      ) : (
        <div className="site-examples">
          <strong>暂时无法验算，已保留原文</strong>
          <p>{free
            ? '一次写一个问题。可验算 2 到 4 维实向量、四阶以内的数值矩阵或 2 到 4 行线性方程。求投影请写明方向，例如 u=(3,2)，v=(1,0)，求 u 在 v 上的投影。'
            : '这份草稿还不能按规则核对。请检查式子的符号和行列，或带上步骤向 AI 提问。'}</p>
        </div>
      )}
      {!blank && !editor.open && (
        <details className="site-original">
          <summary>核对本次原文</summary>
          {free ? <><p>{body.question}</p>{body.previous && (Array.isArray(body.previous)
            ? body.previous.map((q,i) => <p key={i}>前文 {i+1} · {q}</p>)
            : <p>上一问 · {body.previous}</p>)}</>
            : body.context.steps.map((s, i) => <p key={i}>{i + 1}. {s}</p>)}
        </details>
      )}
    </section>
  );
}
