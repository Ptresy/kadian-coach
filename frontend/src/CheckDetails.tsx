import { useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react';
import { MathBlock } from './components';
import { VectorForm, VectorRows } from './VectorForm';
import { VectorMenu, ProjectionResult } from './VectorGeometry';
import { drawing, readableColumns } from './projection';
import { isPair, type DetailProps, type MatrixChoices, type MathWork, type Props } from './checkResult';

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

export default function CheckDetails({result, calculate, editor}: DetailProps) {
  if (result.kind === 'matrix' || result.kind === 'pair')
    return <MatrixMenu matrix={result} choose={calculate} />;
  if (result.kind === 'vectors')
    return <VectorMenu menu={result} choose={name => calculate(name, result.input, true)} />;
  if (editor.open && result.vector) return (
    <VectorForm matrix={result.source.split(',\\quad ')[0]} formId={editor.formId}
      vector={result.vector} verify={editor.verify} />
  );
  return <Walk result={result} calculate={calculate} start={editor.start} />;
}
