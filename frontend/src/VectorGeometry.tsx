import { ArrowLeftRight, ChevronRight } from 'lucide-react';
import { drawing, type Projection } from './projection';
import './vector-geometry.css';

export type Geometry = {
  input: string; names: string[]; operation: string; reverse: boolean; picture?: Projection;
};
export type VectorChoices = {
  kind: 'vectors';
  input: string;
  operands: { label: string; values: string[] }[];
  actions: string[];
};

export function VectorMenu({ menu, choose }: {menu: VectorChoices; choose: (name: string) => void}) {
  return (
    <div className="matrix-choice vector-choice">
      {menu.operands.map(({label, values}) => (
        <div className="coordinate-line" key={label}>
          <strong>{label} =</strong>
          <span>({values.join(', ').replaceAll('-', '−')})</span>
        </div>
      ))}
      <h4>想算什么？</h4>
      {!menu.actions.length ? <p>原文接近字数上限，请先返回精简一下。</p> : (
        <>
          <p>{menu.operands.length === 2
            ? '按实向量的标准内积计算。投影时，后一个向量指定方向。'
            : '用各分量的平方和求长度，也可以把向量化成单位长度。'}</p>
          <div role="group" aria-label="选择向量运算">
            {menu.actions.map(action => (
              <button key={action} type="button" className={action.includes('投影') ? 'project-line' : ''}
                onClick={() => choose(action)}>
                {action}{action.includes('投影') && <ChevronRight size={16} aria-hidden/>}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function Foot({ data, from, to }: {data: Projection; from: string; to: string}) {
  const points = drawing(data);
  if (!points) return null;
  const {origin, base, end, source, foot, tip, square, direction} = points;
  const note = data.sign === 0 ? '垂足在原点，投影为零向量。'
    : data.sign < 0 ? '垂足在反向延长线上，有向投影值为负。' : '垂足在正方向，有向投影值为正。';
  return (
    <figure className="vector-plot" tabIndex={-1}>
      <svg viewBox="0 0 256 168" role="img" aria-label={from + ' 向 ' + to + ' 作正交投影。' + note}>
        <line x1={base[0]} y1={base[1]} x2={end[0]} y2={end[1]} stroke="#586877" strokeWidth={1.8}/>
        <polygon points={direction} fill="#465b6c"/>
        <polyline points={square} fill="none" stroke="#82542b" strokeWidth={1.5}/>
        <line x1={source[0]} y1={source[1]} x2={foot[0]} y2={foot[1]}
          stroke="#985522" strokeWidth={1.8} strokeDasharray="4 3"/>
        <line x1={origin[0]} y1={origin[1]} x2={foot[0]} y2={foot[1]}
          stroke="#007265" strokeWidth={5} strokeLinecap="round"/>
        <line x1={origin[0]} y1={origin[1]} x2={source[0]} y2={source[1]} stroke="#2756b2" strokeWidth={2.5}/>
        <polygon points={tip} fill="#2756b2"/>
        <circle cx={origin[0]} cy={origin[1]} r={3.6} fill="#263b51"/>
        <circle cx={foot[0]} cy={foot[1]} r={4} fill="white" stroke="#007265" strokeWidth={2.5}/>
      </svg>
      <figcaption>
        <span>原向量 {from}</span><span>{to} 方向</span><span>垂足</span>
        <p>{note}</p>
      </figcaption>
    </figure>
  );
}

export function ProjectionResult({ data, swap }: {data: Geometry; swap: (operation: string) => void}) {
  const [x, y] = data.reverse ? [...data.names].reverse() : data.names;
  return (
    <>
      {data.picture && <Foot data={data.picture} from={x} to={y}/>}
      <button className="projection-swap" type="button" onClick={() => swap(y + '在' + x + '上的投影')}>
        <ArrowLeftRight size={16} aria-hidden/>反过来，求 {y} 在 {x} 上的投影
      </button>
    </>
  );
}
