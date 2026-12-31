import {
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  Calculator,
  Camera,
  Image as ImageIcon,
  History,
  PenLine,
  ChevronLeft,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Lightbulb,
  LoaderCircle,
  Maximize2,
  MessageCirclePlus,
  Minimize2,
  Minus,
  PencilLine,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { api, APIError, type Document } from './api';
import { MathBlock } from './components';
import SiteCheck, { type CheckBody } from './SiteCheck';
import { CONTINUE_QUESTION, makeRequest, matrixHistory, questionLines, nextQuestions, replyReview, type ReplyReviewBody, type DraftCheck, type Mode, type Source, type Topic } from './aiChat';
import ReplyReview from './ReplyReview';
import AnswerMath from './AnswerMath';
import ChatComposer from './ChatComposer';
import WorkLink from './WorkLink';
import { matchWorksheet, reference, type Worksheet } from './worksheetRows';
import {
  ChatArchive,
  fallbackCheck,
  empty,
  fresh,
  labels as label,
  snapshot,
  type SavedChat,
  type Thread,
} from './chatHistory';
import { useChatSync } from './ChatSyncProvider';
import { ChatHistoryPanel } from './ChatHistoryPanel';
import { ChatCapture } from './ChatCapture';
import { choosePhoto } from './writing';
import { Bubble, type Position, type DockProps } from './ChatButton';

type Options = {
  available: boolean;
  provider: string;
  model: string;
  remaining: number;
  daily_limit: number;
};
type Reply = Options & { answer: string; truncated: boolean; check?: DraftCheck; origin?: 'site'; sources?: Source[] };
const tips = {
  free: ['矩阵的秩，能用直观的例子讲吗？', '求 [2 3;1 4] 的逆矩阵', '解方程组 x+y=3，2x+3y=8'],
  problem: ['这道题第一步怎么想？', '应该用哪个知识点？', '给一点提示，先别说答案'],
  steps: ['帮我检查哪一步最先出错', '沿着我的思路，下一步怎么写？', '为什么这一步可以这样变换？'],
};

function QuestionText({ text, original = false }: { text: string; original?: boolean }) {
  const lines = questionLines(text);
  if (!lines.some((row) => row.formula)) return <>{text}</>;
  return (
    <>
      {lines.map(({ text: line, formula }, i) => (
        <span className="chat-question-line" key={i}>
          {formula ? <MathBlock value={formula} /> : line || <br />}
        </span>
      ))}
      {original && (
        <details className="chat-verbatim">
          <summary>核对发送原文</summary>
          <p>{text}</p>
        </details>
      )}
    </>
  );
}

function CheckSummary({ check, free, sheet }: { check: DraftCheck; free: boolean; sheet?: Worksheet }) {
  return (
    <section className={'chat-check ' + check.state} aria-label={free ? '数值验算' : '提问时的草稿核对'}>
      <span>{free ? '数值验算' : '草稿核对'}{check.line ? ' · ' + reference(sheet, check.line) : ''}</span>
      <strong>{check.title}</strong>
      {free ? <div className="chat-checked-math"><AnswerMath text={check.detail} /></div> : <p>{check.detail}</p>}
      {!free && check.line > 0 && <WorkLink sheet={sheet} line={check.line} />}
    </section>
  );
}

function ResponseText({ text, check, free, site, review, sheet }: {
  sheet?: Worksheet;
  text: string; check?: DraftCheck; free: boolean; site: boolean; review?: ReplyReviewBody;
}) {
  const [copy, setCopy] = useState('');
  return (
    <div className="chat-reply">
      {check && <>
        <CheckSummary check={check} free={free} sheet={sheet}/>
        <span className="chat-source">{site ? <><Calculator size={14}/>本站重新验算</> : <><Sparkles size={14}/>AI 讲解</>}</span>
      </>}
      <AnswerMath text={text} />
      <button
        type="button"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(text);
            setCopy('已复制');
          } catch {
            setCopy('请长按正文复制');
          }
        }}
      >
        {copy === '已复制' ? <Check size={14} /> : <Copy size={14} />}
        {copy || '复制回答'}
      </button>
      {review && <ReplyReview key={JSON.stringify(review)} data={review} />}
    </div>
  );
}

function SourceList({ sources }: { sources?: Source[] }) {
  if (!sources?.length) return null;
  return (
    <div className="chat-refs" aria-label="参考课程资料">
      <div className="chat-refs-title"><BookOpen size={14} aria-hidden /> 参考课程资料</div>
      {sources.map((source, index) => (
        <div className="chat-ref" key={index}>
          <strong>《{source.name}》第 {source.page} 页</strong>
          <p>{source.excerpt}</p>
        </div>
      ))}
    </div>
  );
}

function TopicPreview({ topic, mode, sheet }: { topic: Topic; mode: Mode; sheet?: Worksheet }) {
  return (
    <div className="chat-preview">
      <p>{topic.prompt}</p>
      {topic.latex && <MathBlock value={topic.latex} />}
      {topic.parts.map((p, i) => (p ? <p key={i}>{p}</p> : null))}
      {mode === 'steps' && (
        <ol>
          {topic.steps.map((s, i) => (
            <li key={i}>
              {sheet && sheet.numbers[i] !== i + 1 && <small>原稿第 {sheet.numbers[i]} 步 · </small>}{s}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function ChatWindow({
  children,
  close,
  wide,
  shown,
}: {
  shown: boolean;
  children: ReactNode;
  close: () => void;
  wide: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    if (!shown) return;
    const node = dialog.current!;
    const viewport = window.visualViewport;
    function resize() {
      const height = viewport?.height ?? window.innerHeight;
      node.dataset.compact = String(height <= 570);
      node.style.setProperty('--chat-space', height + 'px');
      node.style.setProperty('--chat-offset', (viewport?.offsetTop || 0) + 'px');
    }
    resize();
    node.showModal();
    viewport?.addEventListener('resize', resize);
    viewport?.addEventListener('scroll', resize);
    window.addEventListener('resize', resize);
    return () => {
      viewport?.removeEventListener('resize', resize);
      viewport?.removeEventListener('scroll', resize);
      window.removeEventListener('resize', resize);
      node.close();
    };
  }, [shown]);
  return (
    <dialog
      ref={dialog}
      className={'tutor-window' + (wide ? ' expanded' : '')}
      aria-label="AI 答疑"
      onCancel={(e) => {
        e.preventDefault();
        e.stopPropagation();
        close();
      }}
      onClick={(e) => {
        e.stopPropagation();
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="chat-sheet">{children}</div>
    </dialog>
  );
}

export default function TutorPanel({
  initialPosition,
  topic: currentTopic,
  worksheet,
  archiveKey,
  hidden = false,
  paper = false,
}: DockProps & { initialPosition?: Position }) {
  // Mount only on deliberate activation. Open after mount so development
  // Strict Mode cannot fire the quota query twice on the first render.
  const [open, setOpen] = useState(false);
  useLayoutEffect(() => { setOpen(true); }, []);
  const [wide, setWide] = useState(false);
  const [options, setOptions] = useState<Options>();
  const [statusError, setStatusError] = useState('');
  const [reload, setReload] = useState(0);
  const [reading, setReading] = useState(false);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [docId, setDocId] = useState('');
  const [docPreview, setDocPreview] = useState<{ document: { id: string; name: string }; sources: Source[] }>();
  const [previewing, setPreviewing] = useState(false);
  const [selected, select] = useState<Mode>();
  const archive = useMemo(() => new ChatArchive(archiveKey), [archiveKey]);
  const [initial] = useState(() => (currentTopic ? undefined : archive.resume()));
  const [threads, setThreads] = useState(() => {
    const rows = fresh();
    if (initial?.mode === 'free') rows.free = initial;
    return rows;
  });
  const [recalled, recall] = useState<Thread | undefined>(initial?.topic ? initial : undefined);
  const [capture, setCapture] = useState<File | 'ink'>();
  const picker = useRef<HTMLInputElement>(null);
  const topic = recalled ? recalled.topic : currentTopic;
  const [linkProblem, setLinkProblem] = useState(true);
  const [panel, show] = useState<'consent' | 'preview' | 'clear' | 'history' | 'check'>();
  const [inspection, inspect] = useState<CheckBody>();
  const vectorFormId = useId();
  const [editingVector, editVector] = useState(false);
  const [priorCheck, saveCheck] = useState<{ body: CheckBody; draft: string; matrix?: string; id: string }>();
  const [matrixInput, setMatrixInput] = useState<string>();
  const [sending, setSending] = useState<Mode>();
  const [unread, setUnread] = useState<Mode>();
  const sync = useChatSync();
  useEffect(() => {
    if (!open || sending) return;
    sync.run();
    const poll = window.setInterval(() => {
      if (!document.hidden) sync.run();
    }, 15000);
    return () => window.clearInterval(poll);
  }, [open, sending, sync.run, panel === 'history']);
  const request = useRef(0);
  const readingId = useRef(0);
  const visible = useRef(true);
  const input = useRef<HTMLTextAreaElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const lastTopic = useRef(currentTopic?.key);
  const hasSteps = !!topic?.steps.length;
  const liveMode = !currentTopic
    ? 'free'
    : selected === 'steps' && !currentTopic.steps.length
      ? 'problem'
      : (selected ?? (currentTopic.steps.length ? 'steps' : 'problem'));
  const mode: Mode = recalled?.mode ?? liveMode;
  // Widening to include the student's first step can continue a question-only
  // discussion. Narrowing the scope must never carry earlier step-based replies.
  const thread =
    recalled ??
    (linkProblem && mode === 'steps' && !threads.steps.turns.length
      ? { ...threads.steps, turns: threads.problem.turns }
      : threads[mode]);
  const payload = makeRequest(mode, topic, thread.turns, thread.draft, docId || undefined);
  const signature = docId
    ? JSON.stringify([payload.context ?? null, docId, payload.question])
    : JSON.stringify(payload.context ?? null);
  const tooLong =
    !!payload.context &&
    (payload.context.steps.length > 30 || payload.context.steps.reduce((n, s) => n + s.length, 0) > 3000);
  const needsConsent = thread.approved !== signature;
  const checkable = mode === 'steps' && topic && 'exercise_id' in topic.ref;
  const canInspect = mode === 'free' ||
    (checkable && !tooLong && topic.steps.length > 0 && topic.steps.every(s => s.length <= 800));
  const canHint = canInspect || (mode === 'problem' && !!topic && 'exercise_id' in topic.ref);
  const sameInput = mode === 'free' || (checkable && JSON.stringify(thread.topic?.steps) === JSON.stringify(topic.steps));
  const latestCheck = sameInput ? thread.turns.at(-1)?.check : undefined;
  const fallback = thread.error && sameInput ? thread.fallback : undefined;
  const unavailable = reading || !options?.available || !options.remaining;
  const disabled = !!sending || previewing || unavailable || tooLong || !payload.question;
  const revisiting = thread.turns.length > 0;
  function put(row: Thread) {
    if (recalled) recall(row);
    setThreads((prev) => (prev[row.mode].id === row.id ? { ...prev, [row.mode]: row } : prev));
  }
  function edit(fields: Partial<Thread>) {
    const original = recalled ?? threads[mode];
    const row = archive.save({ ...original, topic: original.topic ?? snapshot(mode, topic), fallback: undefined, ...fields });
    if (row.id !== original.id && !recalled) setThreads((prev) => ({ ...prev, [mode]: row }));
    else put(row);
  }
  function resume(row: SavedChat) {
    archive.focus(row.id);
    if (row.mode === 'free') {
      select('free');
      setThreads((prev) => ({ ...prev, free: row }));
      recall(undefined);
    } else recall(row);
    show(undefined);
    setUnread(undefined);
  }
  function forget(id: string) {
    setThreads((prev) => {
      if (id === 'all') return fresh();
      const copy = { ...prev };
      for (const m of Object.keys(copy) as Mode[]) if (copy[m].id === id) copy[m] = empty(m);
      return copy;
    });
    if (id === 'all' || id === recalled?.id) recall(undefined);
    if (id === 'all' || id === thread.id) {
      archive.focus('');
      setUnread(undefined);
      setLinkProblem(false);
    }
  }
  // A paper and the main page have separate docks. Respect deletions from
  // both docks and other tabs, also when an answer is still in flight.
  useEffect(() => {
    function removed(id: string) {
      if (id === 'all' || thread.id === id) {
        request.current++;
        setSending(undefined);
        setCapture(undefined);
        show((old) => (old === 'history' ? old : undefined));
      }
      forget(id);
    }
    function local(e: Event) {
      const { key, id } = (e as CustomEvent<{ key: string; id: string }>).detail;
      if (key === archiveKey) removed(id);
    }
    function updated(id: string) {
      const row = archive.list().chats.find((c) => c.id === id);
      if (!row) return;
      if (thread.id === id) {
        request.current++;
        setSending(undefined);
        show((old) => (old === 'history' ? old : undefined));
      }
      setThreads((prev) => (prev[row.mode].id === id ? { ...prev, [row.mode]: row } : prev));
      recall((prev) => (prev?.id === id ? row : prev));
    }
    function imported(e: Event) {
      const { key, id } = (e as CustomEvent).detail;
      if (key === archiveKey) updated(id);
    }
    function elsewhere(e: StorageEvent) {
      if (e.storageArea !== localStorage) return;
      if (e.newValue !== null) {
        if (e.key?.startsWith(archiveKey) && /^[0-9a-f]{32}$/.test(e.key.slice(archiveKey.length)))
          updated(e.key.slice(archiveKey.length));
        return;
      }
      if (e.key === null) removed('all');
      else if (e.key.startsWith(archiveKey)) removed(e.key.slice(archiveKey.length));
    }
    window.addEventListener('coach-chat-updated', imported);
    window.addEventListener('coach-chat-removed', local);
    window.addEventListener('storage', elsewhere);
    return () => {
      window.removeEventListener('coach-chat-updated', imported);
      window.removeEventListener('coach-chat-removed', local);
      window.removeEventListener('storage', elsewhere);
    };
  }, [archiveKey, thread.id, recalled?.id]);
  function startFresh() {
    if (recalled) {
      recall(undefined);
      select('free');
    }
    if (mode === 'steps') setLinkProblem(false);
    const next = recalled ? 'free' : mode;
    setThreads((prev) => ({ ...prev, [next]: empty(next) }));
    archive.focus('');
    setUnread(undefined);
    show(undefined);
  }
  const close = () => {
    visible.current = false;
    editVector(false);
    saveCheck(undefined);
    setOpen(false);
    show(undefined);
  };
  // Never bind a historical draft, exam, pending OCR, or previous response
  // to live text fields. The editor mapping stays out of API requests.
  const sheet = !hidden && !paper && !recalled && worksheet && currentTopic &&
    'exercise_id' in currentTopic.ref && !currentTopic.unconfirmed && mode !== 'free'
    ? { ...worksheet, focus: worksheet.focus && ((index: number) => {
        close();
        worksheet.focus?.(index);
      }) }
    : undefined;
  const inspected = sheet && currentTopic && inspection && 'context' in inspection &&
    'exercise_id' in currentTopic.ref && inspection.context.exercise_id === currentTopic.ref.exercise_id
    ? mode === 'problem' ? { ...sheet, numbers: [] }
      : matchWorksheet(sheet, inspection.context.steps, currentTopic.steps)
    : undefined;
  const latestSheet = sameInput && checkable && !sending && !thread.error && thread.approved === signature
    ? sheet : undefined;
  useEffect(
    () => () => {
      request.current++;
      readingId.current++;
    },
    [],
  );
  useLayoutEffect(() => {
    if (currentTopic?.key === lastTopic.current) return;
    lastTopic.current = currentTopic?.key;
    recall(undefined);
    setCapture(undefined);
    setThreads((old) => ({ ...old, problem: empty('problem'), steps: empty('steps') }));
    setLinkProblem(true);
    select(undefined);
    if (sending && sending !== 'free') {
      request.current++;
      setSending(undefined);
    }
    if (unread !== 'free') setUnread(undefined);
    show(undefined);
  }, [currentTopic?.key]);
  useEffect(() => {
    if (!open || sending) return;
    const current = ++readingId.current;
    setReading(true);
    setStatusError('');
    api<Options>('/ai-chat')
      .then((o) => {
        if (current === readingId.current) setOptions(o);
      })
      .catch((e) => {
        if (current === readingId.current) {
          setOptions(undefined);
          setStatusError(e.message);
        }
      })
      .finally(() => {
        if (current === readingId.current) setReading(false);
      });
    return () => {
      readingId.current++;
    };
  }, [open, reload]);
  useEffect(() => {
    if (!open) return;
    let current = true;
    api<Document[]>('/documents')
      .then((rows) => { if (current) setDocuments(rows); })
      .catch(() => { if (current) setDocuments([]); });
    return () => { current = false; };
  }, [open, reload]);
  useEffect(() => {
    if (docId && documents.length && !documents.some((item) => item.id === docId)) setDocId('');
  }, [documents, docId]);
  useLayoutEffect(() => {
    const box = list.current;
    if (!box) return;
    if (panel) box.scrollTop = 0;
    else if (sending || thread.error) box.scrollTop = box.scrollHeight;
    else if (thread.turns.length) {
      const last = box.querySelector('.chat-stream > div:last-child .chat-reply');
      if (last) box.scrollTop += last.getBoundingClientRect().top - box.getBoundingClientRect().top - 12;
    }
  }, [open, mode, panel, capture, thread.id, thread.turns.length, sending, thread.error, inspection]);

  function pick(next: Mode) {
    if (sending) return;
    select(next);
    archive.focus(threads[next].id);
    show(undefined);
    if (unread === next) setUnread(undefined);
  }
  async function submit() {
    if (disabled) return;
    if (needsConsent) {
      input.current?.blur();
      if (docId) {
        setPreviewing(true);
        setDocPreview(undefined);
        try {
          const preview = await api<{ document: { id: string; name: string }; sources: Source[] }>(
            '/ai-chat/document-preview', 'POST', { question: payload.question, document_id: docId });
          setDocPreview(preview);
        } catch (e) {
          edit({ error: e instanceof Error ? e.message : '资料检索没有完成，请重试。' });
          setPreviewing(false);
          return;
        }
        setPreviewing(false);
      } else setDocPreview(undefined);
      show('consent');
      return;
    }
    void send();
  }
  function verify() {
    runCheck(false);
  }
  function runCheck(hint: boolean) {
    if (sending || !(hint ? canHint : canInspect)) return;
    input.current?.blur();
    editVector(false);
    saveCheck(undefined);
    setMatrixInput(undefined);
    const options = hint ? { hint:true as const } : {};
    if (mode === 'free') {
      const previous = matrixHistory(payload.question, payload.history);
      inspect({ ...options, question: payload.question, ...(previous ? { previous } : {}) });
    } else if (topic && 'exercise_id' in topic.ref) {
      inspect({ ...options, context: {
        exercise_id: topic.ref.exercise_id, steps: mode==='steps' && !topic.unconfirmed ? [...topic.steps] : [],
      } });
    } else return;
    show('check');
  }
  async function send() {
    if (disabled) return;
    const id = ++request.current;
    const target = mode;
    setSending(target);
    show(undefined);
    const pending = archive.save({ ...thread, error: '', fallback: undefined, topic: snapshot(mode, topic, true) });
    put(pending);
    input.current?.blur();
    try {
      const result = await api<Reply>('/ai-chat', 'POST', payload);
      const turn = { question: payload.question, answer: result.answer, truncated: result.truncated,
        ...(result.sources?.length ? { sources: result.sources } : {}),
        ...(mode==='free' && result.origin==='site' && result.check ? {origin:result.origin} : {}),
        ...((mode === 'free' || checkable) && result.check ? {check: result.check} : {}) };
      const done = {
        ...pending,
        draft: '',
        turns: [...thread.turns, turn].slice(-20),
        approved: signature,
      };
      // A completed answer can outlive the exercise view. Only update a
      // previously stored, still-current record, never recreate deleted data.
      if (id !== request.current) {
        if (pending.modified) archive.save(done, false);
        return;
      }
      put(archive.save(done));
      setOptions(result);
      if (!visible.current) setUnread(target);
    } catch (e) {
      if (id !== request.current) return;
      put({ ...pending,
        fallback: e instanceof APIError ? fallbackCheck(e.check, target, topic) : undefined,
        error: e instanceof Error ? e.message : '未收到回答，请检查网络。' });
      setReload((n) => n + 1);
    } finally {
      if (id === request.current) setSending(undefined);
    }
  }

  const allowed = topic
    ? hasSteps
      ? (['free', 'problem', 'steps'] as const)
      : (['free', 'problem'] as const)
    : (['free'] as const);
  const waiting = !!sending && sending === mode;
  const scope =
    mode === 'free'
      ? '只发送你的提问'
      : mode === 'problem'
        ? '附上本题题干'
        : '附上题干和 ' + topic?.steps.length + ' 步文字';
  const prior = payload.history.length;
  return (
    <>
      <Bubble initial={initialPosition}
        open={() => {
          const target = sending ?? unread;
          if (target && allowed.some((m) => m === target)) {
            select(target);
            setUnread(undefined);
          }
          if (!currentTopic && !recalled && !target && !thread.modified && !thread.draft) {
            const latest = archive.resume();
            if (latest) resume(latest);
          }
          visible.current = true;
          setOpen(true);
        }}
        hidden={open || hidden}
        paper={paper}
        pending={!!sending}
        unread={!!unread}
      />
      {(open || capture) && (
        <ChatWindow shown={open} close={close} wide={wide || !!capture}>
          <header className="chat-top">
            <span className="chat-emblem">
              <Sparkles size={19} />
            </span>
            <div>
              <h2>AI 答疑</h2>
              <small>
                {options?.available
                  ? 'DeepSeek · 今日还可问 ' + options.remaining + ' 次'
                  : reading
                    ? '正在连接…'
                    : '卡点教练'}
              </small>
            </div>
            {!capture && (
              <>
                <button
                  aria-label="历史对话"
                  title="历史对话"
                  disabled={!!sending}
                  onClick={() => show(panel === 'history' ? undefined : 'history')}
                >
                  <History size={21} />
                </button>
                <button
                  aria-label="新对话"
                  title="新对话"
                  disabled={!!sending}
                  onClick={() => {
                    if (revisiting || thread.draft) show('clear');
                    else startFresh();
                  }}
                >
                  <MessageCirclePlus size={20} />
                </button>
                <button aria-label={wide ? '还原窗口' : '展开窗口'} onClick={() => setWide((v) => !v)}>
                  {wide ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
                </button>
              </>
            )}
            <button aria-label="收起 AI 答疑" onClick={close}>
              <Minus size={22} />
            </button>
          </header>
          {capture ? (
            <ChatCapture
              source={capture}
              remaining={800 - thread.draft.trimEnd().length - (thread.draft.trim() ? 1 : 0)}
              dismiss={() => setCapture(undefined)}
              append={(text) => {
                const draft = [thread.draft.trimEnd(), text].filter(Boolean).join('\n');
                edit({ draft, approved: undefined, error: '' });
                setCapture(undefined);
                requestAnimationFrame(() => input.current?.focus());
              }}
            />
          ) : panel === 'history' ? (
            <ChatHistoryPanel
              archive={archive}
              active={thread.id}
              resume={resume}
              onDelete={(id) =>
                window.dispatchEvent(
                  new CustomEvent('coach-chat-removed', { detail: { key: archiveKey, id } }),
                )
              }
              back={() => show(undefined)}
            />
          ) : (
            <>
              {!panel && topic && (
                <div className="chat-options">
                  {recalled ? (
                    <button
                      className="chat-return"
                      onClick={() => {
                        recall(undefined);
                        archive.focus(threads[liveMode].id);
                      }}
                      disabled={!!sending}
                    >
                      <ChevronLeft size={16} />
                      返回当前对话
                    </button>
                  ) : (
                    <div className="chat-modes" role="group" aria-label="提问范围">
                      {allowed.map((m) => (
                        <button
                          type="button"
                          key={m}
                          aria-pressed={m === mode}
                          disabled={!!sending}
                          onClick={() => pick(m)}
                        >
                          {label[m]}
                        </button>
                      ))}
                    </div>
                  )}
                  {mode !== 'free' && (
                    <button className="chat-scope" onClick={() => show('preview')}>
                      <BookOpen size={16} />
                      <span>
                        {recalled ? '历史题 · ' : ''}
                        {topic.title}
                      </span>
                      <b>
                        {mode === 'steps' && topic.steps.length ? topic.steps.length + ' 步' : '仅题干'} ·
                        预览
                      </b>
                      <ChevronRight size={15} />
                    </button>
                  )}
                  {topic.unconfirmed && mode !== 'free' && <small>识别稿尚未确认，暂时只带题目。</small>}
                </div>
              )}
              <div className="chat-body" ref={list} tabIndex={0}>
                {panel === 'check' && inspection ? (
                  <SiteCheck
                    key={'question' in inspection ? inspection.question : 'steps'}
                    body={inspection}
                    worksheet={inspected}
                    canReselect={matrixInput !== undefined}
                    editor={{
                      open: editingVector,
                      formId: vectorFormId,
                      start: () => editVector(true),
                      verify: question => {
                        if (sending || mode !== 'free' || !('question' in inspection) || question.length > 800) return;
                        if (!priorCheck) saveCheck({
                          body: inspection, draft: thread.draft, matrix: matrixInput, id: thread.id,
                        });
                        editVector(false);
                        setMatrixInput(undefined);
                        edit({ draft: question, error: '', approved: undefined });
                        inspect({ question });
                      },
                    }}
                    calculate={(operation, source, preserve) => {
                      if (mode !== 'free' || !('question' in inspection) || sending) return;
                      const original = matrixInput && matrixInput.length + (operation?.length ?? 0) + 2 <= 800
                        ? matrixInput : source ?? matrixInput ?? inspection.question;
                      const draft = operation ? original + '，求' + operation : original;
                      if (!draft || draft.length > 800) return;
                      if (preserve && !matrixInput && !priorCheck) saveCheck({
                        body: inspection, draft: thread.draft, matrix: matrixInput, id: thread.id,
                      });
                      setMatrixInput(operation ? original : undefined);
                      edit({ draft, error: '', approved: undefined });
                      inspect({ question: draft });
                    }}
                    sample={draft => {
                      if (thread.draft.trim()) return;
                      edit({ draft, error: '', approved: undefined });
                      show(undefined);
                      requestAnimationFrame(() => input.current?.focus());
                    }}
                  />
                ) : panel === 'clear' ? (
                  <div className="chat-info">
                    <h3>开始新对话？</h3>
                    <p>
                      {thread.warning
                        ? '当前记录保存失败，继续会丢失未保存内容，请先复制。'
                        : '旧对话仍可在历史中查看，新对话从空白开始。'}
                      不影响作答原稿。
                    </p>
                  </div>
                ) : panel ? (
                  <div className="chat-info">
                    <h3>{panel === 'preview' ? '本次附带的内容' : '发送给 UniPortAI · DeepSeek'}</h3>
                    {panel === 'consent' && (
                      <>
                        <h4>你的问题</h4>
                        <div className="chat-quote">
                          <QuestionText text={payload.question} original />
                        </div>
                      </>
                    )}
                    {mode !== 'free' && topic && (
                      <>
                        <h4>{scope}</h4>
                        <TopicPreview topic={topic} mode={mode} sheet={sheet} />
                      </>
                    )}
                    {prior > 0 && (
                      <details>
                        <summary>还会附上最近 {prior} 轮问答</summary>
                        {payload.history.map((t, i) => (
                          <div className="chat-quote" key={i}>
                            <strong>
                              <QuestionText text={t.question} />
                            </strong>
                            <p>{t.answer}</p>
                          </div>
                        ))}
                      </details>
                    )}
                    {docId && (
                      <>
                        <h4>引用课程资料</h4>
                        {docPreview ? (
                          <>
                            <p>{docPreview.document.name}：将附带以下 {docPreview.sources.length} 段匹配摘录。</p>
                            {docPreview.sources.length ? docPreview.sources.map((source, index) => (
                              <div className="chat-quote chat-ref-preview" key={index}>
                                <strong>第 {source.page} 页</strong>
                                <p>{source.excerpt}</p>
                              </div>
                            )) : <p>没有在该资料中找到与问题匹配的段落，本次不会附带资料内容。</p>}
                          </>
                        ) : <p>正在检索所选资料中的相关片段…</p>}
                      </>
                    )}
                    {checkable && <p>本次会先核对所选步骤。可核对时，附上计算摘要让 AI 解释。答疑不会提交作答或改变得分。</p>}
                    {mode === 'free' && <p>读到明确的数值矩阵或方程组时，会附上验算结果供 AI 讲解。只要提示时可以直接说明。</p>}
                    <p>{docId ? '本次会附带上面的资料摘录。' : ''}不附带原图、账号或其他题目。请先去掉姓名、学号等隐私信息。</p>
                    <p>
                      {sync.enabled
                        ? '问答、输入草稿和已确认的步骤会同步到学习服务器。'
                        : '对话保存在本机。'}
                      可在历史中删除。服务商按其条款处理文字。AI
                      回答仅供参考，不参与判分。发送失败也可能计次。
                    </p>
                  </div>
                ) : (
                  <>
                    {!revisiting && !waiting && !thread.error && (
                      <div className="chat-start">
                        <div className="chat-motif" aria-hidden="true">
                          ∑<span>λ</span>
                        </div>
                        <h3>
                          {mode === 'free'
                            ? '想弄懂什么？'
                            : mode === 'problem'
                              ? '这道题，从哪儿入手？'
                              : '卡在哪一步了？'}
                        </h3>
                        <p>
                          {mode === 'free'
                            ? '输入概念或算式。数值矩阵和方程组可先点「本站验算」，不占 AI 次数。'
                            : mode === 'problem'
                              ? '我可以根据题干提示思路，暂时不看你的作答。'
                              : checkable ? '先核对你写的算式，再沿着你的思路讲。未写的部分不会判错。'
                                : '我会结合你写下的文字，沿着你的思路讲。'}
                        </p>
                        <div className="chat-ideas">
                          {tips[mode].map((s, i) => (
                            <button
                              key={s}
                              disabled={!!sending || thread.draft.length + s.length + 1 > 800}
                              onClick={() => {
                                edit({
                                  draft: [thread.draft.trimEnd(), s].filter(Boolean).join('\n'),
                                  error: '',
                                });
                                input.current?.focus();
                              }}
                            >
                              {i === 0 ? (
                                <Lightbulb size={16} />
                              ) : i === 1 ? (
                                <PencilLine size={16} />
                              ) : (
                                <BookOpen size={16} />
                              )}
                              <span>{s}</span>
                              <ChevronRight size={15} />
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                    <div className="chat-stream" role="log" aria-label="问答记录" aria-live="polite">
                      {thread.turns.map((t, i) => (
                        <div key={i + '-' + t.question}>
                          <div className="chat-question">
                            <QuestionText text={t.question} />
                          </div>
                          <ResponseText text={t.answer} check={t.check} free={mode === 'free'} site={t.origin==='site'}
                            sheet={i === thread.turns.length - 1 ? latestSheet : undefined}
                            review={replyReview(mode, thread.turns, i)} />
                          <SourceList sources={t.sources} />
                          {t.truncated && <div className="chat-partial">
                            <span>这段回答还没讲完。已保留前面的内容。</span>
                            {i===thread.turns.length-1 && !sending && !thread.error && !thread.draft.trim() &&
                              <button type="button" disabled={unavailable || tooLong} onClick={()=>{
                                edit({draft:CONTINUE_QUESTION,approved:undefined,error:''});
                                requestAnimationFrame(()=>input.current?.focus());
                              }}>填入续讲问题</button>}
                          </div>}
                        </div>
                      ))}
                      {waiting && (
                        <>
                          <div className="chat-question">
                            <QuestionText text={payload.question} />
                          </div>
                          <p className="chat-wait">
                            <LoaderCircle className="spin" size={17} />
                            正在思考，可以先收起继续做题
                          </p>
                        </>
                      )}
                    </div>
                    {thread.error && (
                      <div className="chat-warning" role="alert">
                        {thread.error} 已保留问题。
                      </div>
                    )}
                    {fallback && (
                      <section className="chat-fallback" aria-label="本站已完成核对">
                        <CheckSummary check={fallback} free={mode === 'free'} sheet={sheet}/>
                        {canInspect && (mode === 'free' || fallback.line > 0) && <button type="button" onClick={verify}>
                          {mode === 'free' ? '看本站演算' : '查看对应原稿'}<ChevronRight size={16}/>
                        </button>}
                        <p>本站核对不扣 AI 次数，不改分。</p>
                      </section>
                    )}
                    {revisiting && !sending && !thread.error && (
                      <div className="chat-next">
                        {latestCheck && !thread.turns.at(-1)?.truncated && !thread.draft.trim() && nextQuestions(latestCheck, mode === 'free').map(([label, draft]) =>
                          <button key={label} type="button" className="ask-next" onClick={() => {
                            edit({draft, error:''});
                            input.current?.focus();
                          }}>{label}</button>)}
                        <button className="chat-continue" onClick={() => input.current?.focus()}>
                          继续追问 <ChevronDown size={14} />
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>
              {panel === 'check' && editingVector ? (
                <div className="chat-bottom chat-confirm">
                  <button type="button" onClick={() => editVector(false)}>取消填写</button>
                  <button type="submit" className="chat-primary" form={vectorFormId}>代回核验</button>
                </div>
              ) : panel ? (
                <div className="chat-bottom chat-confirm">
                  <button onClick={() => show(undefined)}>
                    {panel === 'consent' || panel === 'check' ? '返回修改' : panel === 'clear' ? '取消' : '返回对话'}
                  </button>
                  {panel === 'check' && priorCheck && priorCheck.id === thread.id && (
                    <button type="button" onClick={() => {
                      setMatrixInput(priorCheck.matrix);
                      edit({ draft: priorCheck.draft, error: '', approved: undefined });
                      inspect(priorCheck.body);
                      saveCheck(undefined);
                    }}>恢复原提问</button>
                  )}
                  {panel === 'check' && !unavailable && (payload.question || checkable) && (
                    <button type="button" className="chat-primary" disabled={!!sending || tooLong} onClick={() => {
                      if (!payload.question) edit({ draft: '请沿着我的步骤讲解，先指出需要核对的地方。', error: '' });
                      show('consent');
                    }}>
                      请 AI 讲解
                    </button>
                  )}
                  {panel === 'consent' && (
                    <button className="chat-primary" disabled={disabled} onClick={() => void send()}>
                      确认发送
                    </button>
                  )}
                  {panel === 'clear' && (
                    <button className="chat-primary" onClick={startFresh}>
                      {thread.warning ? '仍然新建' : '保留并新建'}
                    </button>
                  )}
                </div>
              ) : (
                <div className="chat-bottom chat-entry">
                  {statusError ||
                  (!reading && options && !options.available) ||
                  (!reading && options?.available && !options.remaining) ? (
                    <div className="chat-warning" role="status">
                      <span>
                        {statusError ||
                          (options?.available
                            ? '今日答疑额度已用完，明天再来。'
                            : '当前学习服务未开启 AI 答疑。')}
                      </span>
                      <button onClick={() => setReload((n) => n + 1)} disabled={reading}>
                        <RotateCcw size={15} />
                        刷新
                      </button>
                    </div>
                  ) : null}
                  {tooLong && (
                    <div className="chat-warning">步骤超过 3000 字或 30 行。请切到「只带题目」。</div>
                  )}
                  {thread.warning && (
                    <div className="chat-warning" role="alert">
                      {thread.warning}
                    </div>
                  )}
                  <div className="chat-tools">
                    <input
                      aria-label="答疑图片"
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      hidden
                      ref={picker}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        e.target.value = '';
                        if (file) setCapture(file);
                      }}
                    />
                    <button
                      disabled={!!sending}
                      onClick={() => choosePhoto(picker.current, true)}
                      aria-label="拍照提问"
                    >
                      <Camera size={18} />
                      拍照
                    </button>
                    <button
                      disabled={!!sending}
                      onClick={() => choosePhoto(picker.current, false)}
                      aria-label="从相册提问"
                    >
                      <ImageIcon size={17} />
                      相册
                    </button>
                    <button
                      disabled={!!sending}
                      onClick={() => setCapture('ink')}
                      aria-label="手写公式提问"
                    >
                      <PenLine size={17} />
                      手写
                    </button>
                    <button
                      className="chat-saved"
                      disabled={!!sending}
                      onClick={() => show('history')}
                      aria-label="查看答疑历史"
                    >
                      {thread.warning
                        ? '未保存'
                        : sync.enabled
                          ? sync.status === 'synced'
                            ? '已同步'
                            : '待同步'
                          : thread.modified
                            ? '已存本机'
                            : '本机历史'}
                      <ChevronRight size={14} />
                    </button>
                  </div>
                  {documents.length > 0 && (
                    <div className="chat-doc-row">
                      <BookOpen size={15} aria-hidden />
                      <label>
                        <span>引用课程资料</span>
                        <select
                          aria-label="引用课程资料"
                          value={docId}
                          disabled={!!sending || previewing}
                          onChange={(e) => {
                            setDocId(e.target.value);
                            setDocPreview(undefined);
                          }}
                        >
                          <option value="">不引用</option>
                          {documents.map((doc) => (
                            <option key={doc.id} value={doc.id}>{doc.name}（{doc.pages} 页）</option>
                          ))}
                        </select>
                      </label>
                    </div>
                  )}
                  <ChatComposer
                    key={thread.id}
                    input={input}
                    value={thread.draft}
                    revisiting={revisiting}
                    busy={!!sending || previewing}
                    disabled={disabled}
                    retry={!!thread.error}
                    inspection={canInspect ? (mode === 'free' ? '本站验算' : '核对草稿') : undefined}
                    nextHint={canHint ? () => runCheck(true) : undefined}
                    change={(draft) => edit({ draft, error: '' })}
                    verify={verify}
                    submit={submit}
                  />
                  <div className="chat-footnote">
                    {thread.draft.length > 650 && <b>{thread.draft.length}/800 · </b>}
                    {previewing
                      ? '正在检索课程资料…'
                      : needsConsent
                        ? '发送前可确认内容'
                        : '发送即同意交给 UniPortAI' + (prior ? '，含最近 ' + prior + ' 轮' : '')}{' '}
                    · AI 不计分
                  </div>
                </div>
              )}
            </>
          )}
        </ChatWindow>
      )}
    </>
  );
}
