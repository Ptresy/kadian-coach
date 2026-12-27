import { useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react';
import { MathBlock } from './components';
import { SubstitutionCheck } from './SubstitutionCheck';
import { VectorForm, VectorRows } from './VectorForm';
import { QRForm, QRSteps } from './QRForm';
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

function FitLink({ fit, calculate }: { fit: NonNullable<MathWork['fit']>; calculate: Props['calculate'] }) {
  const next: Record<string, [string, string]> = {
    system: ['最小二乘解', '看最小二乘解'],
    normal: ['最小二乘解', '继续求最小二乘解'],
    least_squares: ['列空间投影', '看投影 p = Ax'],
    column_projection: ['残差向量', '看残差 r = b − p'],
    fit_residual: ['到列空间的距离', '看最短距离'],
    fit_distance: ['正规方程', '看正规方程怎么列'],
    fit_error: ['到列空间的距离', '看最短距离'],
    check_fit: ['最小二乘解', '看完整解法'],
    check_x: ['最小二乘解', '看最小二乘解'],
    check_exact: ['Ax=b', '看原方程的解'],
    check_projection: ['列空间投影', '看投影怎么算'],
    check_residual: ['残差向量', '看残差怎么算'],
  };
  const link = next[fit.operation];
  return link && (
    <button type="button" className="trial-entry" onClick={() => calculate(link[0], fit.input, true)}>
      {link[1]} <ChevronRight size={16}/>
    </button>
  );
}

function useRevealChoices(result: MathWork | MatrixChoices) {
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
      const bounds = scroll.getBoundingClientRect();
      const gap = choices.getBoundingClientRect().bottom - bounds.bottom;
      const top = choices.closest('.site-answer')?.getBoundingClientRect().top;
      if (gap > 0) scroll.scrollTop += top == null ? gap + 16 : Math.min(gap + 16, top - bounds.top - 6);
    };
    const frame = requestAnimationFrame(reveal);
    const sizes = typeof ResizeObserver !== 'function' ? undefined : new ResizeObserver(reveal);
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
  return picker;
}

type OrthogonalWork = NonNullable<MathWork['qr']>;

function Factors({ qr }: { qr: OrthogonalWork }) {
  const [selected, select] = useState(0);
  const current = qr.factors[selected] ?? qr.factors[0];
  return <>
    {qr.factors.length > 1 && <div role="group" aria-label="查看分解结果" className="qr-tabs">
      {['Q · 单位列', 'R · 系数'].map((label,i)=>
        <button key={label} type="button" aria-pressed={i===selected} onClick={()=>select(i)}>{label}</button>)}
    </div>}
    <div aria-live="polite" aria-atomic="true" className="qr-factor">
      <MathBlock key={current} value={readableColumns(current)} />
    </div>
  </>;
}

function ColumnSteps({ qr, index, count, choose }: {
  qr:OrthogonalWork; index:number; count:number; choose:(i:number)=>void;
}) {
  const verify = qr.rank ? count - 2 : count;
  return <div className="qr-columns" role="group" aria-label="按原矩阵的列查看正交化">
    {qr.columns.map(({start,direction},i)=>
      <button type="button" key={i} aria-label={'查看第 '+(i+1)+' 列'+(!direction?'，没有新方向':'')}
        aria-pressed={index>=start && index<(qr.columns[i+1]?.start ?? verify)}
        onClick={()=>choose(start)}>列 {i+1}</button>)}
    {qr.rank>0 && <button type="button" aria-pressed={index>=verify}
      onClick={()=>choose(verify)} aria-label="核对正交性和乘积">核对</button>}
  </div>;
}

function Walk({ result, calculate, start }: { result: MathWork; calculate: Props['calculate']; start: () => void }) {
  const trial = result.equationTrial;
  const partial = result.partialTrial;
  const proposal = trial ?? partial;
  const [index, setIndex] = useState(Math.max(0, trial?.matches.indexOf(false) ?? 0));
  const panel = useRef<HTMLElement>(null);
  const picker = useRevealChoices(result);
  const frames = result.frames;
  const present = (s: string) => result.geometry || result.fit || result.qr ? readableColumns(s) : s;
  const plot = result.geometry?.picture;
  const inputs = result.source.split(',\\quad ');
  const unknowns = inputs.length === 3 && inputs[2].startsWith('(') ? inputs.pop() : undefined;
  const steps = [...frames, ...result.details];
  const item = steps[index];
  const title = frames.length
    ? index === 0 ? '起点' : '第 ' + index + ' 步'
    : '第 ' + (index + 1) + (trial ? ' 式' : ' 项');
  return (
    <>
      <div className="site-source">
        <span>{unknowns
          ? <>{proposal ? (result.carried ? '沿用原方程，按顺序代入' : '按顺序代入') : '未知数顺序'} <MathBlock inline value={unknowns} /></>
          : result.carried && result.fit ? '沿用上一问的 A 和 b'
          : result.carried && result.geometry ? '沿用上一问的向量'
          : result.carried ? isPair(result) ? '沿用上一问的矩阵 A 和 B' : '沿用上一问的原矩阵' : '按下面的数据验算'}</span>
        <div className="site-givens">
          {inputs.map((expr, i) => <MathBlock key={i} value={present(expr)} />)}
        </div>
        {proposal && <div className="trial-coordinates">
          <span>{trial?.inline ? '按你的算式回代' : '你写的值'}</span>
          {proposal.values.split(',\\quad ').map(value=><MathBlock inline key={value} value={value}/>)}
          {partial && <span>还没填 <MathBlock inline value={partial.missing.join(',')} /></span>}
        </div>}
      </div>
      <section className={result.issue ? 'site-answer issue' : partial ? 'site-answer partial' : 'site-answer'}>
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
        {result.qr?.factors.length ? <div ref={picker}><Factors qr={result.qr}/></div>
          : !partial?.feasible && <MathBlock value={present(result.answer)} />}
        <p>{result.reason}</p>
        {trial?.inline && <>
          <SubstitutionCheck work={trial.inline}/>
          <h4 className="original-equations">再核对原方程</h4>
        </>}
        {trial && <div className="equation-status" role="group" aria-label="逐式代回">
          {trial.matches.map((ok,i) => <button type="button" key={i} data-match={ok} aria-pressed={i===index}
            aria-label={'第 '+(i+1)+' 式，'+(ok?'成立':'不成立')}
            onClick={()=>{
              setIndex(i);
              panel.current?.focus({preventScroll:true});
              panel.current?.scrollIntoView({block:'center'});
            }}>
            <span>第 {i+1} 式</span><strong>{ok?'成立':'不成立'}</strong>
          </button>)}
        </div>}
        {result.system && <button type="button" className="trial-entry" onClick={start}>
          {partial?.feasible ? '接着填其余变量' : trial?.inline ? '只改数值再验' : proposal ? '修改数值再验' : '代入我算的值'}<ChevronRight size={16}/>
        </button>}
        {result.qrTrial && <>
          <QRSteps trial={result.qrTrial} choose={step=>{
            setIndex(step);
            panel.current?.focus({ preventScroll:true });
            panel.current?.scrollIntoView({ block:'center' });
          }}/>
          <button type="button" className="trial-entry" onClick={start}>修改 Q、R 再核对<ChevronRight size={16}/></button>
        </>}
        {result.fit && <div ref={picker} className="fit-controls">
          {result.vector?.fit && <button type="button" className="fit-entry" onClick={start}>
            {result.vector.entries.length ? '修改 ' + result.vector.symbol + ' 再验' :
              '代入我的' + (result.vector.symbol === 'r' ? '残差 r' : result.vector.symbol === 'p' ? '投影 p' : '系数 x')}
            <ChevronRight size={16}/>
          </button>}
          <FitLink fit={result.fit} calculate={calculate} />
        </div>}
        {result.geometry?.operation === 'projection' && <ProjectionResult data={result.geometry}
          swap={name => calculate(name, result.geometry?.input, true)} />}
        {result.vector && !result.vector.fit && (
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
          {result.qr && <ColumnSteps qr={result.qr} index={index} count={steps.length} choose={setIndex}/>}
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
            {item.action && (result.qr || partial ? item.action.split(',\\quad ').map((part,i)=>
              <MathBlock key={index+'-'+i} value={present(part)} />) : <MathBlock value={present(item.action)} />)}
            {frames[index] && <RowBoard rows={frames[index].rows} changed={frames[index].changed} split={result.split} />}
          </div>
        </section>
      )}
    </>
  );
}

type FitSymbol = 'x' | 'p' | 'r';

function FitMenu({matrix, calculate, editor}: Pick<DetailProps, 'calculate' | 'editor'> & {
  matrix: Extract<MatrixChoices, {kind:'fit'}>;
}) {
  const [symbol, select] = useState<FitSymbol>('x');
  const a = matrix.operands[0];
  if (editor.open && matrix.source) return (
    <VectorForm formId={editor.formId} matrix={matrix.source} verify={editor.verify}
      vector={{
        matrix: matrix.input, label: 'A', symbol, value: null, comparison: [], entries: [],
        order: symbol === 'x' ? a.columns : a.rows,
        fit: symbol === 'x' ? 'check_x' : symbol === 'p' ? 'check_projection' : 'check_residual',
      }} />
  );
  return <MatrixMenu matrix={matrix} choose={name => calculate(name, matrix.input, true)}
    propose={matrix.source ? next => { select(next); editor.start(); } : undefined} />;
}

function MatrixMenu({ matrix, choose, propose, tryQR }: {
  matrix: MatrixChoices;
  choose: (action: string) => void;
  propose?: (symbol: FitSymbol) => void;
  tryQR?: () => void;
}) {
  const picker = useRevealChoices(matrix);
  const inputs = matrix.kind === 'matrix' ? [matrix] : matrix.operands;
  const compare = matrix.kind === 'pair' && matrix.actions.includes('AB') && matrix.actions.includes('BA');
  return (
    <div className="matrix-choice">
      <div className="choice-inputs">
        {inputs.map(item => (
          <div key={item.label}>
            <span>{item.label === 'b' ? '向量' : '矩阵'} {item.label} · {item.rows} 行 × {item.columns} 列</span>
            <RowBoard rows={item.entries} label={item.label} />
          </div>
        ))}
      </div>
      {tryQR && <button type="button" className="trial-entry" onClick={tryQR}>
        核验我的 QR <ChevronRight size={16}/>
      </button>}
      {propose && (
        <fieldset className="fit-try">
          <legend>先验我的答案</legend>
          <button type="button" onClick={() => propose('x')}>系数 x</button>
          <button type="button" onClick={() => propose('p')}>投影 p</button>
          <button type="button" onClick={() => propose('r')}>残差 r</button>
        </fieldset>
      )}
      {matrix.actions.length ? (
        <>
          <h4>想算什么？</h4>
          <p>{matrix.kind === 'fit' ? '先看 Ax=b 有没有解。即使无解，也能找到离 b 最近的 Ax。'
            : compare ? '换个顺序，AB 和 BA 可能不同。' : '选一项加入问题并验算。可以随时换一项。'}</p>
          <div ref={matrix.kind === 'fit' ? picker : undefined} role="group" aria-label="选择矩阵运算"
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
  if (result.kind === 'fit')
    return <FitMenu matrix={result} calculate={calculate} editor={editor} />;
  if (result.kind === 'matrix') return editor.open
    ? <QRForm formId={editor.formId} source={result} verify={editor.verify} />
    : <MatrixMenu matrix={result} choose={calculate} tryQR={editor.start} />;
  if (result.kind === 'pair') return <MatrixMenu matrix={result} choose={calculate} />;
  if (result.kind === 'vectors')
    return <VectorMenu menu={result} choose={name => calculate(name, result.input, true)} />;
  if (editor.open && result.qrTrial)
    return <QRForm formId={editor.formId} source={result.qrTrial} verify={editor.verify}/>;
  if (editor.open && result.system)
    return <VectorForm vector={result.system} matrix={result.source.split(',\\quad ').slice(0,2)}
      formId={editor.formId} verify={editor.verify}/>;
  if (editor.open && result.vector) return (
    <VectorForm matrix={result.source.split(',\\quad ').slice(0, result.fit ? 2 : 1)} formId={editor.formId}
      vector={result.vector} verify={editor.verify} />
  );
  return <Walk result={result} calculate={calculate} start={editor.start} />;
}
