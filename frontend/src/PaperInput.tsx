import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react';
import { Camera, ClipboardPaste, Keyboard, PenLine, ScanLine, Undo2, Upload } from 'lucide-react';
import { ProofLines } from './ProofLines';
import { api, type Health, type OCRReview, type OCRResult } from './api';
import { fields, size, type Answer, type Question } from './assessment';
import { CropImage, Handwriting, type Stroke } from './components';
import { MathKeys } from './MathKeys';
import { editedPreview, preparePhoto } from './photo';
import { OCRControls, FormulaPreview, ReviewPrompt } from './OCRControls';
import { recognizeSteps } from './recognition';
import { choosePhoto } from './writing';
import { useResource } from './useResource';
import { applyOffers, offersFromWork, stageGrid, type Offer } from './paperResults';

type InputProps = {
  question: Question;
  value: Answer;
  onChange: (answer: Answer) => void;
  pending: Ref<() => boolean>;
};

function ProcessInput({ question, value, onChange, pending }: InputProps) {
  const proof = question.kind === 'proof';
  const [method, setMethod] = useState<'text' | 'photo' | 'handwriting'>('text');
  const [picture, setPicture] = useState<{ id: string; url: string }>();
  const [crop, setCrop] = useState<number[] | null>(null);
  const [format, setFormat] = useState<'text' | 'formula'>('text');
  const [review, setReview] = useState<OCRReview>();
  const editor = useRef<HTMLTextAreaElement>(null);
  const [info, setInfo] = useState<OCRResult['lines']>();
  const [preview, setPreview] = useState('');
  const [original, setOriginal] = useState('');
  const [caseAlternative, setCaseAlternative] = useState<string>();
  const [isFormula, setIsFormula] = useState(false);
  const [decision, setDecision] = useState<'read' | 'draw' | 'clear'>();
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const strokes = useRef<Stroke[]>([]);
  const alive = useRef(false);
  const health = useResource<Health>('/health', method !== 'text');
  const hasFormula = health.data?.providers.formula_ocr_installed;
  const combined = [value.work, preview.trim()].filter(Boolean).join('\n');
  const pendingInk = () => busy || !!picture || strokes.current.length > 0;
  useImperativeHandle(pending, () => pendingInk);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (pendingInk()) event.preventDefault();
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [picture, busy]);
  useEffect(
    () => () => {
      if (picture) URL.revokeObjectURL(picture.url);
    },
    [picture],
  );

  async function read(file?: File) {
    if (busy) return;
    setBusy(true);
    setReview(undefined);
    setNote('');
    try {
      let id = picture?.id;
      if (file) {
        if (method === 'photo') file = await preparePhoto(file);
        if (!alive.current) return;
        const data = new FormData();
        data.append('file', file);
        const uploaded = await api<{ id: string }>('/uploads', 'POST', data);
        if (!alive.current) return;
        id = uploaded.id;
        setPicture({ id, url: URL.createObjectURL(file) });
        setCrop(null);
      }
      if (!id) return;
      const result = await recognizeSteps(id, format, file ? null : crop, () => alive.current);
      if (!alive.current || !result) return;
      const text = result.steps.join('\n') || result.text;
      if (!text.trim()) {
        setCaseAlternative(undefined);
        setIsFormula(format === 'formula');
        if (editedPreview(preview, original)) {
          setNote('新选区未得到可直接填入的内容，已保留你修改过的文字。');
          return;
        }
        setPreview('');
        setOriginal('');
        setInfo(undefined);
        if (result.review) {
          setReview(result.review);
          return;
        }
      } else {
        setInfo(result.lines);
        setCaseAlternative(result.case_alternative);
        setOriginal(text);
        setPreview(text);
        setIsFormula(format === 'formula');
      }
      setNote(
        text
          ? '请对照原稿，特别检查负号、下标、分数和矩阵行列。'
          : '没有读到清晰内容，可在预览框手动填写，或框选后重新识别。',
      );
    } catch (e) {
      if (alive.current) setNote(e instanceof Error ? e.message : '识别失败，可手动填写。');
    } finally {
      if (alive.current) setBusy(false);
    }
  }
  function chooseMethod(next: typeof method) {
    if (next === 'photo' && strokes.current.length) {
      setNote('还有未追加的笔迹。请先在手写区识别或清空，再选择图片。');
      setMethod('handwriting');
      return;
    }
    setNote('');
    setMethod(next);
  }
  function request(action: NonNullable<typeof decision>) {
    if (editedPreview(preview, original)) setDecision(action);
    else proceed(action);
  }
  function proceed(action: NonNullable<typeof decision>) {
    setDecision(undefined);
    if (action === 'read') void read();
    else clear(action === 'draw');
  }
  function clear(resumeInk = false) {
    setDecision(undefined);
    setCaseAlternative(undefined);
    setOriginal('');
    setIsFormula(false);
    setReview(undefined);
    setPicture(undefined);
    setPreview('');
    setNote('');
    setCrop(null);
    setMethod(resumeInk ? 'handwriting' : 'text');
    if (!resumeInk) strokes.current = [];
  }
  return (
    <section className="answer-process" aria-label={proof ? '证明过程' : '计算过程'}>
      <div className="process-title">
        <strong>{proof ? '写出证明' : '补充推导过程'}</strong>
        <span>{proof ? '按评分点自评' : '选填，不自动计分'}</span>
      </div>
      <div className="segmented" role="group" aria-label="过程输入方式">
        {(
          [
            ['text', '文字', Keyboard],
            ['photo', '拍照', Camera],
            ['handwriting', '手写', PenLine],
          ] as const
        ).map(([key, label, Icon]) => (
          <button
            type="button"
            key={key}
            aria-pressed={method === key}
            className={method === key ? 'active' : ''}
            disabled={busy || !!picture}
            onClick={() => chooseMethod(key)}
          >
            <Icon size={17} />
            {label}
          </button>
        ))}
      </div>
      {method !== 'text' && (
        <>
          <p className="paper-note">
            图片在本站识别，30 天内清理。核对后再加入过程，
            {proof ? '请写清推理依据。' : '用小问名称标明结果，确认后可填入得分格。'}
          </p>
          <OCRControls
            mode={format}
            onChange={next => { setFormat(next); setReview(undefined); }}
            enabled={hasFormula}
            busy={busy || !!decision}
            picture={!!picture}
          />
          {!picture && method === 'photo' && (
            <div className="picture-actions">
              <button
                type="button"
                className="button primary"
                disabled={busy}
                onClick={() => choosePhoto(input.current, true)}
              >
                <Camera size={17} />
                打开相机
              </button>
              <button
                type="button"
                className="button secondary"
                disabled={busy}
                onClick={() => choosePhoto(input.current, false)}
              >
                <Upload size={17} />
                从相册选
              </button>
              <input
                className="sr-only"
                tabIndex={-1}
                ref={input}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                aria-label="选择解答图片"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (file) void read(file);
                }}
              />
            </div>
          )}
          {!picture && method === 'handwriting' && (
            <Handwriting strokes={strokes} busy={busy} onSave={(file) => void read(file)} />
          )}
        </>
      )}
      {picture && (
        <div className="paper-preview">
          <CropImage
            key={picture.url}
            src={picture.url}
            crop={crop}
            busy={busy || !!decision}
            onChange={area => { setCrop(area); setReview(undefined); }}
          />
          <button
            type="button"
            className="text-button"
            disabled={busy || !!decision}
            onClick={() => request('read')}
          >
            <ScanLine size={16} />
            重新识别选区
          </button>
          {method === 'handwriting' && (
            <button
              type="button"
              className="text-button"
              disabled={busy || !!decision}
              onClick={() => request('draw')}
            >
              <PenLine size={16} />
              继续手写
            </button>
          )}
          {review && !preview.trim() && (
            <ReviewPrompt review={review} disabled={busy || !!decision}
              onManual={() => { setReview(undefined); editor.current?.focus(); }}
              onChoose={text => {
                setPreview(text);
                setReview(undefined);
                setNote(review.fragment ? '只读到部分内容，请补齐后再追加到过程。' : '请对照原图修改后，再确认追加到过程。');
                editor.current?.focus();
              }} />
          )}
          {isFormula && (
            <FormulaPreview text={preview} original={original} alternate={caseAlternative}
              disabled={busy || !!decision} onChoose={setPreview} />
          )}
          {decision && (
            <div className="ocr-decision" role="alert">
              <strong>
                {decision === 'read'
                  ? '识别成功后会替换你改过的文字。'
                  : '改过的文字还没有加入过程，确定要丢弃吗？'}
              </strong>
              <div className="picture-actions">
                <button type="button" className="button secondary" onClick={() => setDecision(undefined)}>
                  保留修改
                </button>
                <button type="button" className="button primary" onClick={() => proceed(decision)}>
                  {decision === 'read' ? '重新识别' : decision === 'draw' ? '回手写板' : '丢弃修改'}
                </button>
              </div>
            </div>
          )}
          <label>
            核对识别文字
            <textarea
              ref={editor}
              value={preview}
              disabled={busy || !!decision}
              rows={4}
              maxLength={3000}
              placeholder="请对照图片修正后再加入"
              onChange={(e) => { setReview(undefined); setPreview(e.target.value); }}
            />
          </label>
          <ProofLines source={picture?.url} value={preview} original={original} info={info} editor={editor}
            disabled={busy || !!decision} onEdit={(text) => { setReview(undefined); setPreview(text); }} />
          {combined.length > 3000 && <p role="alert">合并后超过 3000 字，请缩短文字。</p>}
          <div className="picture-actions">
            <button
              type="button"
              className="button secondary"
              disabled={busy || !!decision}
              onClick={() => request('clear')}
            >
              放弃图片
            </button>
            <button
              type="button"
              className="button primary"
              disabled={busy || !!decision || !preview.trim() || combined.length > 3000}
              onClick={() => {
                onChange({ ...value, work: combined });
                clear();
              }}
            >
              确认并追加
            </button>
          </div>
        </div>
      )}
      {(note || busy) && (
        <p className="paper-note" role="status">
          {busy ? (format === 'formula' ? '公式识别中，请保留页面…' : '正在识别，请稍候…') : note}
        </p>
      )}
      <label className="process-copy">
        {proof ? '证明正文' : '已写过程'}
        <textarea
          value={value.work}
          rows={proof ? 7 : 4}
          maxLength={3000}
          placeholder={
            proof
              ? '从已知条件写起。每一行写一个推论和理由，最后写明结论。'
              : '分行写过程。用“小问名称 = 结果”单独写一行，可预览并填入得分格。'
          }
          onChange={(e) => onChange({ ...value, work: e.target.value })}
        />
      </label>
    </section>
  );
}

function TransferPreview({ question, value, items, apply }: {
  question: Question; value: Answer; items: Offer[]; apply: (offers: Offer[]) => void;
}) {
  const count = items.reduce((total, item) => total + item.count, 0);
  return (
    <>
      {items.map(item => {
        const part = question.parts[item.part];
        return (
          <div className="transfer-row" key={item.part}>
            <span>{item.line > 0 && <small>第 {item.line} 行 · </small>}{part.label}</span>
            <div className="transfer-values" style={{ gridTemplateColumns: 'repeat(' + (part.shape?.[1] || 1) + ',minmax(0,1fr))' }}>
              {item.cells.map((cell, j) => {
                const saved = value.cells[item.part]?.[j];
                return <span key={j} className={saved?.trim() ? 'kept' : ''}>{saved?.trim() || cell}</span>;
              })}
            </div>
          </div>
        );
      })}
      <p>只补空格，保留已填内容。交卷后再判对错。</p>
      <button type="button" className="button primary" onClick={() => apply(items)}>填入 {count} 个空格</button>
    </>
  );
}

export default function PaperInput(props: InputProps) {
  const { question: q, value, onChange } = props;
  const focus = useRef<Record<number, number>>({});
  const refs = useRef<Record<string, HTMLInputElement | null>>({});
  const process = useRef<(() => boolean) | null>(null);
  const [bulk, setBulk] = useState<{ i: number; text: string }>();
  const [undo, setUndo] = useState<{ before: string[][]; after: string[][]; count: number; target: number }>();
  const [alert, setAlert] = useState('');
  const staged = bulk && stageGrid(q, value, bulk.i, bulk.text);
  const work = offersFromWork(q, value);
  const hasBulk = !!bulk?.text.trim();
  useImperativeHandle(props.pending, () => () => hasBulk || !!process.current?.());
  useEffect(() => {
    if (!hasBulk) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [hasBulk]);
  function openGrid(i: number, text = '') {
    if (hasBulk) {
      setAlert('请先填入或取消上一组整块输入。');
    } else if (text.length > 3000) {
      setAlert('内容超过 3000 字，请只复制这一组数值。');
      return;
    } else {
      setAlert('');
      setBulk({ i, text });
    }
    requestAnimationFrame(() => {
      const box = document.querySelector<HTMLTextAreaElement>('.paper-bulk textarea');
      box?.focus({ preventScroll: true });
      box?.scrollIntoView({ block: 'center' });
    });
  }
  function accept(items: Offer[]) {
    const next = applyOffers(q, value, items);
    if (!next) return;
    const target = items[0].line ? -1 : items[0].part;
    setUndo({ before: value.cells, after: next.cells, count: items.reduce((n, o) => n + o.count, 0), target });
    setBulk(undefined);
    setAlert('');
    onChange(next);
    requestAnimationFrame(() => document.querySelector('.paper-transfer-done')?.scrollIntoView({ block: 'nearest' }));
  }
  function receipt(target: number) {
    if (!undo || undo.target !== target || undo.after !== value.cells) return null;
    return (
      <div className="paper-transfer-done" role="status">
        已补入 {undo.count} 个得分格
        <button type="button" className="text-button" onClick={() => {
          onChange({ ...value, cells: undo.before });
          setUndo(undefined);
        }}><Undo2 size={16} />撤销填入</button>
      </div>
    );
  }
  function write(i: number, j: number, next: string) {
    const cells = q.parts.map((part, k) => fields(part, value.cells[k]));
    cells[i][j] = next;
    onChange({ ...value, cells });
  }
  return (
    <div className="paper-input">
      {q.parts.some((p) => p.kind !== 'choice') && (
        <p className="paper-note">每格填一个数、分数或简短算式，如 3/4。单个数值也可写成“小问名称 = 结果”。</p>
      )}
      {q.parts.map((part, i) => {
        const group = fields(part, value.cells[i]);
        const cols = part.shape?.[1] || 1;
        const scalar = !part.options && !part.shape;
        const nextField = (j: number) =>
          j + 1 < size(part)
            ? i + '-' + (j + 1)
            : i + 1 < q.parts.length && !q.parts[i + 1].options
              ? i + 1 + '-0'
              : null;
        const activeCell = () => focus.current[i] ?? 0;
        const label = (j: number) =>
          part.shape
            ? part.label + ' 第 ' + (Math.floor(j / cols) + 1) + ' 行第 ' + ((j % cols) + 1) + ' 列'
            : part.label;
        return (
          <fieldset key={i} className={'paper-part ' + part.kind}>
            <legend>
              {q.parts.length > 1 && <span>({i + 1}) </span>}
              {part.label} <small>{part.points} 分</small>
            </legend>
            {part.options ? (
              <div className="paper-choices">
                {part.options.map((text, j) => {
                  const letter = 'ABCD'[j];
                  return (
                    <label key={letter} className={group[0] === letter ? 'picked' : ''}>
                      <input
                        type="radio"
                        name={'part-' + i}
                        value={letter}
                        checked={group[0] === letter}
                        onChange={() => write(i, 0, letter)}
                      />
                      <span>{letter}</span>
                      {text}
                    </label>
                  );
                })}
              </div>
            ) : (
              <>
                {part.kind === 'basis' && <p className="paper-note">每列一个向量，接受任意一组等价基。</p>}
                <div
                  className={scalar ? 'paper-scalar' : 'paper-cells'}
                  style={{ gridTemplateColumns: 'repeat(' + cols + ', minmax(0,1fr))' }}
                >
                  {group.map((text, j) => (
                    <input
                      type="text"
                      key={j}
                      aria-label={label(j)}
                      data-paper-cell={i + '-' + j}
                      value={text}
                      inputMode="decimal"
                      ref={(el) => {
                        refs.current[i + '-' + j] = el;
                      }}
                      autoComplete="off"
                      spellCheck={false}
                      enterKeyHint={nextField(j) ? 'next' : 'done'}
                      onKeyDown={(e) => {
                        if (e.key !== 'Enter' || e.nativeEvent.isComposing) return;
                        e.preventDefault();
                        const field = nextField(j);
                        if (field) refs.current[field]?.focus();
                        else e.currentTarget.blur();
                      }}
                      onFocus={() => {
                        focus.current[i] = j;
                      }}
                      maxLength={80}
                      placeholder={scalar ? '填写结果' : '·'}
                      onPaste={e => {
                        if (!part.shape || q.kind !== 'work') return;
                        const text = e.clipboardData.getData('text/plain');
                        if (!/[,，;；\t\n&[\]、]|\\begin|[0-9０-９]\s+[-+−0-9０-９]/.test(text.trim())) return;
                        e.preventDefault();
                        openGrid(i, text);
                      }}
                      onChange={(e) => write(i, j, e.target.value)}
                    />
                  ))}
                </div>
                <MathKeys
                  compact
                  disabled={false}
                  field={() => refs.current[i + '-' + activeCell()]}
                  onEdit={(next) => write(i, activeCell(), next)}
                />
                {part.shape && q.kind === 'work' && (bulk?.i === i ? (
                  <section className="paper-transfer paper-bulk">
                    <label>整块输入 · {part.shape.join(' × ')}
                      <textarea rows={3} value={bulk.text} maxLength={3000} spellCheck={false}
                        onChange={e => { setBulk({ i, text: e.target.value }); setAlert(''); }}
                        placeholder={cols === 1 ? '每行一个数，或用逗号隔开' : '空格分列，换行或分号分行。也可以粘贴表格。'} />
                    </label>
                    <p>确认填入后才会保存。</p>
                    {(alert || staged?.issue) && <p className="transfer-issue" role="status">{alert || staged?.issue}</p>}
                    {staged?.offer && <TransferPreview question={q} value={value} items={[staged.offer]} apply={accept} />}
                    <button type="button" className="text-button" onClick={() => { setBulk(undefined); setAlert(''); }}>取消整块输入</button>
                  </section>
                ) : (
                  <button type="button" className="text-button open-grid" onClick={() => openGrid(i)}>
                    <ClipboardPaste size={16} />整块输入 {part.shape.join(' × ')}
                  </button>
                ))}
                {receipt(i)}
              </>
            )}
          </fieldset>
        );
      })}
      {!bulk && alert && <p role="alert" className="transfer-issue">{alert}</p>}
      {(q.kind === 'work' || q.kind === 'proof') && <ProcessInput {...props} pending={process} />}
      {q.kind === 'work' && (
        <div className="work-transfers" tabIndex={-1}>
          {receipt(-1)}
          {(work.offers.length > 0 || work.issues.length > 0) && (
            <section className="paper-transfer">
              <strong>{work.offers.length ? '从过程填入得分格' : '请核对过程与得分格'}</strong>
              {work.issues.map(issue => <p key={issue} className="transfer-issue">{issue}</p>)}
              {work.offers.length > 0 && (bulk
                ? <p>先完成或取消整块输入，再从过程填入。</p>
                : <TransferPreview question={q} value={value} items={work.offers} apply={accept} />)}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
