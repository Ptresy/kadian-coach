import { useEffect, useState, type ReactNode } from 'react';
import { ChevronRight, FileSearch, TriangleAlert } from 'lucide-react';
import { api, APIError } from './api';
import type { Attempt, Sheet } from './assessment';

export type CellIssue = { question: number; part: number; cell: number; message: string };
type Report = { checked: number; issues: CellIssue[] };
type Props = {
  attempt: Attempt;
  answers: Sheet['answers'];
  go: (issue: CellIssue) => void;
  close: () => void;
  submit: () => void;
  disabled: boolean;
  children: ReactNode;
};

export default function PaperPreflight({ attempt: a, answers, go, close, submit, disabled, children }: Props) {
  const [result, setResult] = useState<Report>();
  const [failure, setFailure] = useState<'conflict' | 'timeout'>();
  const [trial, setTrial] = useState(0);
  const drill = a.mode === 'drill';
  const pending = !failure && !result;
  useEffect(() => {
    let active = true;
    // Only numeric boxes are relevant. Never transmit proofs, process text or images.
    const cells = Object.fromEntries(
      Object.entries(answers).flatMap(([id, answer]) => {
        const groups = answer.cells.map((group, i) =>
          a.questions[Number(id)].parts[i]?.kind === 'choice' ? [] : group,
        );
        return groups.some(group => group.some(v => v.trim())) ? [[id, groups]] : [];
      }),
    );
    if (!Object.keys(cells).length) {
      setResult({ checked: 0, issues: [] });
      return;
    }
    const timer = window.setTimeout(() => {
      active = false;
      setFailure('timeout');
    }, 4000);
    api<Report>('/assessments/' + a.id + '/format', 'POST', { cells })
      .then(report => {
        if (active) setResult(report);
      })
      .catch(error => {
        if (active) setFailure(error instanceof APIError && error.status === 409 ? 'conflict' : 'timeout');
      })
      .finally(() => window.clearTimeout(timer));
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [a.id, a.questions, answers, trial]);

  return (
    <>
      <div className="paper-confirm paper-check-content">
        {children}
        <div role="status" className="preflight">
          {pending && <p>正在检查得分格的写法…</p>}
          {failure === 'timeout' && (
            <>
              <p>这次没能检查写法。可以重试，或确认后直接提交。</p>
              <button type="button" className="text-button" onClick={() => {
                setFailure(undefined);
                setTrial(n => n + 1);
              }}>重新检查写法</button>
            </>
          )}
          {failure === 'conflict' && <p>这份答卷已在其他页面提交，请关闭弹窗后重新打开。</p>}
          {result && result.checked > 0 && (result.issues.length === 0 ? (
            <p className="preflight-readable"><FileSearch size={17} />{result.checked} 个数值格写法可读，尚未判分。</p>
          ) : (
            <section className="preflight-issues">
              <strong><TriangleAlert size={17} />有 {result.issues.length} 格写法未识别</strong>
              <p>按现在的写法，对应小问无法计分。点一下回到原格。</p>
              {result.issues.slice(0, 3).map(issue => {
                const { question, part: i, cell } = issue;
                const part = a.questions[question].parts[i];
                const pos = part.shape ? ' · 第 ' + (Math.floor(cell / part.shape[1]) + 1)
                  + ' 行第 ' + (cell % part.shape[1] + 1) + ' 列' : '';
                const label = (drill ? '' : '第 ' + a.numbers[question] + ' 题 · ') + part.label + pos;
                return (
                  <button type="button" key={[question, i, cell].join('-')} onClick={() => go(issue)}
                    aria-label={'修改' + label}>
                    <span>{drill ? '' : '第 ' + a.numbers[question] + ' 题 · '}{part.label}
                      {pos && <span className="preflight-pos">{pos}</span>}
                      <small>{issue.message}</small>
                    </span>
                    <ChevronRight size={19} />
                  </button>
                );
              })}
              {result.issues.length > 3 && <p>先改这三格，再次交卷时会重新检查。</p>}
            </section>
          ))}
        </div>
        <p>证明题交卷后自评，AI 讲解需另行确认。</p>
      </div>
      <div className="picture-actions">
        <button type="button" className="button secondary" onClick={close}>继续检查</button>
        <button type="button" className="button primary"
          disabled={pending || disabled || failure === 'conflict'} onClick={submit}>
          {drill ? '确认提交' : '确认交卷'}
        </button>
      </div>
    </>
  );
}
