import { MathBlock } from './components';
import type { Substitution } from './checkResult';

export function SubstitutionCheck({ work }: { work: Substitution }) {
  const { rows, state } = work;
  const status = state === 'deduction' ? '推论缺条件' : state === 'equality' ? '等号有误' : '等号成立';
  return (
    <details className="substitution-check" open={state !== 'consistent'}>
      <summary>你的回代 · {status}</summary>
      <ol aria-label="逐个核对写出的式子">
        {rows.map((row,i) => {
          const missing = state === 'deduction' && work.index === i + 1;
          return (
            <li key={i} data-flag={!row.equal || missing}>
              <div><span>第 {i+1} 个式子</span>
                <strong>{missing ? '缺少条件' : row.equal ? '等号成立' : '等号不成立'}</strong>
              </div>
              <MathBlock value={row.formula}/>
              <MathBlock value={row.calculation}/>
            </li>
          );
        })}
      </ol>
    </details>
  );
}
