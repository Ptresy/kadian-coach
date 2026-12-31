import type { Exercise } from './api';
import type { Answer, Question } from './assessment';

export type Mode = 'free' | 'problem' | 'steps';
export type DraftCheck = { state: 'issue' | 'pending' | 'ok'; line: number; title: string; detail: string };
export type Source = { name: string; page: number; excerpt: string };
export type Turn = { question: string; answer: string; truncated?: boolean; check?: DraftCheck; origin?: 'site'; sources?: Source[] };

export function nextQuestions(check: DraftCheck, free = false) {
  if (free && check.title.includes('列空间上的正交投影')) return [
    ['看残差', '那残差向量呢？'],
    ['看最短距离', '求 b 到 A 的列空间的距离。'],
  ];
  if (free && check.title.includes('最小二乘解')) return [
    ['列正规方程', '求正规方程。'],
    ['看投影', '求 b 在 A 的列空间上的正交投影。'],
  ];
  if (free && check.title === '最小二乘的正规方程') return [
    ['求最小二乘解', '继续求最小二乘解。'],
    ['看原方程', '原方程组有解吗？'],
  ];
  if (free && check.title === '最小二乘残差') return [
    ['看距离', '求最小残差范数。'],
    ['看平方和', '求残差平方和。'],
  ];
  if (free && check.title.endsWith('上的正交投影')) return [
    ['交换方向', '反过来呢？'],
    ['看夹角', '求这两个向量的夹角'],
  ];
  if (free && (check.title === '特征值不对应' || check.title === '代入后不成立')) return [
    ['逐行核对', '把刚才的计算逐步展开，解释每一步的依据。'],
    ['反求特征值', '我写的这个向量对应哪个特征值？'],
  ];
  if (free) return [
    ['展开步骤', '把刚才的计算逐步展开，解释每一步的依据。'],
    ['教我自检', '这道题算完后，怎样用另一种方法快速自检？'],
  ];
  if (check.state === 'issue') return [
    ['带我验算', '沿着我的方法，带我验算第 ' + check.line + ' 步。先让我自己改，不要直接给最终结果。'],
    ['给个反例', '用另一组简单的数举个例子，说明为什么这里容易出错。'],
  ];
  if (check.state === 'pending') return [
    ['该补哪一步', '你还需要我补充哪一个条件或中间式？请给一个具体的写法。'],
    ['换种方法检查', '换一种独立的方法核对我的结论，说明哪些条件已经用到。'],
  ];
  return [
    ['解释为什么', '请把省略的关键推导补全，并说明每一步为什么成立。'],
    ['换一道练习', '给我一道结构相同、数据不同的练习，先不要给答案。'],
  ];
}
export type Topic = {
  key: string;
  title: string;
  prompt: string;
  latex: string;
  parts: string[];
  ref: { exercise_id: string } | { attempt_id: string; index: number };
  steps: string[];
  unconfirmed?: boolean;
};
export function exerciseTopic(
  e: Exercise,
  draft: string[],
  unconfirmed: boolean,
  visit: number,
  upload?: string | null,
): Topic {
  return {
    key: e.id + '/' + visit + '/' + (upload || ''),
    ref: { exercise_id: e.id },
    title: e.title,
    prompt: e.prompt,
    latex: e.latex,
    parts: [],
    steps: unconfirmed ? [] : draft.map((s) => s.trim()).filter(Boolean),
    unconfirmed,
  };
}

export function paperTopic(id: string, index: number, q: Question, answer?: Answer): Topic {
  const steps: string[] = [];
  const parts = q.parts.map((part, i) => {
    const values = answer?.cells[i];
    if (values?.some((v) => v.trim())) {
      const cells = values.map((v) => v.trim() || '□');
      const width = Math.max(1, part.shape?.[1] || cells.length);
      const lines = [];
      for (let j = 0; j < cells.length; j += width) lines.push(cells.slice(j, j + width).join(', '));
      steps.push((part.label || '第 ' + (i + 1) + ' 空') + ' = ' + lines.join(' / '));
    }
    return [part.label, part.shape?.join(' × '), part.options?.join('　')].filter(Boolean).join('　');
  });
  if (answer?.work?.trim()) steps.push(answer.work.trim());
  return {
    key: id + '/' + index,
    title: q.title,
    prompt: q.prompt,
    latex: q.latex,
    parts,
    ref: { attempt_id: id, index },
    steps,
  };
}

export function makeRequest(mode: Mode, topic: Topic | undefined, turns: Turn[], draft: string, documentId?: string) {
  return {
    question: draft.trim(),
    history: turns.slice(-4).map(({ question, answer }) => ({ question, answer })),
    context:
      mode !== 'free' && topic ? { ...topic.ref, steps: mode === 'steps' ? topic.steps : [] } : undefined,
    ...(documentId ? { document_id: documentId } : {}),
    consent: true,
  };
}

// Carry only a short chain of student questions about the same numerical data.
// Matrix, vector and system contexts are separate. Never include assistant text.
export const CONTINUE_QUESTION = '请从上次讲完的最后一步继续，补完后面的推导和结论。';

function matrixTurn(text: string) {
  // A named column, including a pasted LaTeX column, is the student's
  // candidate. Remove it only for finding a matrix, never from the payload.
  const candidate = /(?:[vxξ]\s*[=＝]|向量)\s*(?:\[\s*\[[^\[\]]*\](?:\s*,\s*\[[^\[\]]*\])*\s*\]|\[[^\[\]]*\]|\([^()]*\)|\\begin\{[pb]?matrix\}[\s\S]*?\\end\{[pb]?matrix\})/g;
  let vector = false;
  const plain = text.replace(/\\\[(.*?)\\\]/gs, (_, m) => m)
    .replaceAll('［', '[').replaceAll('］', ']').replaceAll('（', '(').replaceAll('）', ')');
  const rest = plain.replace(candidate, (token, index) => {
    if (index && /[a-zA-Z0-9_]/.test(plain[index - 1])) return token;
    if (token.startsWith('向量') && plain.slice(0, index).endsWith('特征')) return token;
    vector = true;
    return '~';
  });
  const proposal = /Q\}?\s*[=＝]/.test(plain) && /R\}?\s*[=＝]/.test(plain) && !/[AB]\}?\s*[=＝]/.test(plain);
  const explicit = !proposal && /[\[［]|\\begin\{[pbvB]?matrix\}|\([^()]*[;；][^()]*\)|\|[^|]+[;；][^|]+\|/.test(rest);
  const compact = text.replace(/[\s。?？!！]/g, '').replaceAll('，', ',');
  const repeat = compact === CONTINUE_QUESTION.slice(0,-1).replace('，', ',') ||
    /^(?:把刚才的计算逐步展开,解释每一步的依据|这道题算完后,怎样用另一种方法快速自检|(?:请)?(?:展开步骤|写出详细步骤|给出详细过程|复核上面的计算|再算一遍|能再详细一点吗))$/.test(compact);
  const system = !proposal && /[xyzw]/.test(rest) && (rest.match(/[=＝]/g) || []).length >= 2 && !vector;
  const orthogonalColumns = proposal || /QR|正交化|正交基|正交单位化/i.test(compact) ||
    /^(?:请)?(?:求出|求|给出|写出|查看|看)?(?:矩阵)?[QR](?:矩阵)?(?:是多少|是什么|怎么算|怎么求)?呢?$/.test(compact);
  const follow = repeat || orthogonalColumns || /(?:这个|该)向量|那|它|再求|这个矩阵|刚才|上面|原矩阵|该矩阵|继续求|[AB]/.test(rest)
    || /\([-+−/.,，\d\s]+\)\s*(?:ᵀ|\^T)?\s*(?:是|能).*特征向量/.test(rest)
    || /(?:λ|\\?lambda)(?:_?\{?[1-4]\}?|[₁-₄])?\s*(?:[=＝]|为|取)|特征[值根]\s*(?:为|是|取|[=＝])?\s*[−+\-.\d]/i.test(rest)
    || vector && /吗|呢|是否|是不是|对不对|判断|检查|核验|验算|验证/.test(rest);
  const changed = /换(?:个话题|一?道题|题)|新题|另(?:一|外一)个问题/.test(text);
  const concepts = /正交|垂直|夹角|角度|余弦|投影|距离|内积|点积|点乘|数量积|长度|范数|单位化|单位向量|模长|的模|·|‖|cdot|Vert|⊥|langle|⟨/;
  const coordinate = /(?:[uvwxyza-cαβγξη]|\\(?:alpha|beta|gamma|xi|eta))\s*[=＝]\s*(?:[(\[]|\\begin)/;
  const numeric = /[(\[]\s*[+\-−.\d\\]/.test(plain);
  const vectors = !/特征|矩阵|[AB]\s*[=＝]/.test(plain) && (coordinate.test(plain)
    && (concepts.test(plain) || !/吗|对不对|是否|检查|核验|验算|验证|呢/.test(plain))
    || numeric && (concepts.test(plain) || plain.includes('向量')));
  const vectorGoal = !orthogonalColumns && !changed && !vectors && !explicit && !/[=＝()\d]/.test(plain) && compact.length < 40
    && (concepts.test(compact) || /反过来|交换方向|cosθ/.test(compact));
  const fitInput = explicit && /A\s*[=＝]/.test(plain) && /b\s*[=＝]/.test(plain);
  // A proposed vector (including a bracketed column) is not a new pair
  // of givens. Only send a contiguous student-authored chain to the parser.
  const fitTrial = compact.length <= 250 && !/特征|换题|[A-Bbuvαβ]\s*[=＝]/.test(plain)
    && /[xpr]̂?\s*[=＝]|\\hat\{x\}|最小二乘解|投影|残差/.test(plain)
    && /检查|核对|验算|验证|检验|判断|是否|对不对|对吗|正确吗|吗|呢/.test(plain)
    && /[(\[]|\\begin/.test(plain);
  const fitGoal = !changed && !fitInput && (fitTrial ||
    (!explicit && !vectors && compact.length < 60
      && /最小二乘|正规方程|法方程|投影|残差|距离|列空间|原方程组|A\*?x[=＝]b|A(?:ᵀ|\^T|\.T)A/.test(compact)));
  const needsPair = fitTrial && /最小二乘|列空间|残差|[pr]\s*[=＝]/.test(plain);
  // A proposed x=…,y=… also contains two equal signs. Require a
  // verification request, and keep a new system separate from a trial.
  const point = plain.replaceAll('＝','=').replace(/\r?\n/g,',').replace(/\s/g,'').replace(/^[\u4e00-\u9fff:：]+/,'');
  // A named substitution can refer to a different coordinate on the
  // right. It must still start with an assignment and explicitly ask
  // for verification. A bare system starts a new conversation context.
  const substitution = /^(?:x(?:_?\{?[1-4]\}?|[₁-₄])?|[yzw])=/.test(point)
    && /(?:[,，;；、⇒⟹=]|=>)[\u4e00-\u9fff∴:：]*(?:x(?:_?\{?[1-4]\}?|[₁-₄])?|[yzw])=/.test(point);
  const trial = !changed && !fitInput && !needsPair && !/特征|向量|[AB]\s*[=＝]/.test(plain)
    && /核对|验算|检验|验证|检查|判断|是否|对不对|吗|满足/.test(plain)
    && (substitution || /^(?:(?:x(?:_?\{?[1-4]\}?|[₁-₄])?|[yzw])=[(+−.\d\\\[\-]|\([xyzw\d₁-₄_,，{}]+\)=|[(\[][+−.\d\\\-])/.test(point)
      && !/[+\-*][\d.]*[xyzw]|[xyzw][+\-]/.test(point));
  return { explicit, follow: follow && !changed, repeat, system, trial, vectors, vectorGoal, fitInput, fitGoal, needsPair };
}

export function matrixHistory(question: string, history: Turn[]) {
  const current = matrixTurn(question);
  if (current.trial || current.repeat) {
    const questions: string[] = [];
    for (const turn of history.slice(-4).reverse()) {
      const scope = matrixTurn(turn.question);
      questions.unshift(turn.question);
      if (scope.trial || scope.repeat) continue;
      if (scope.system || scope.fitInput) return questions.length === 1 ? turn.question : questions;
      break;
    }
  }
  if (current.fitGoal || current.repeat) {
    const questions: string[] = [];
    for (const turn of history.slice(-4).reverse()) {
      const scope = matrixTurn(turn.question);
      questions.unshift(turn.question);
      if (scope.fitInput) return questions.length === 1 ? turn.question : questions;
      if (!scope.fitGoal && !scope.repeat) break;
    }
  }
  if (current.needsPair || current.explicit || current.vectors || !(current.follow || current.vectorGoal)) return;
  const trail = [];
  let repeat = current.repeat;
  let forVector = current.vectorGoal;
  for (const turn of history.slice(-4).reverse()) {
    const previous = turn.question;
    const scope = matrixTurn(previous);
    if (scope.fitInput) return;
    trail.unshift(previous);
    if (scope.vectors) return forVector || repeat ? (trail.length === 1 ? previous : trail) : undefined;
    if (scope.vectorGoal && (forVector || repeat)) {
      forVector = true;
      repeat = false;
      continue;
    }
    if (forVector && !scope.repeat) return;
    if (scope.explicit || (repeat && scope.system && !scope.trial)) return trail.length === 1 ? previous : trail;
    if (!scope.follow) return;
    repeat = scope.repeat;
  }
}

export type ReplyReviewBody = { question: string; reply: string; previous?: string | string[] };

// Expose only the selected answer and its numerical question chain to the
// read-only site check. Never include a later turn, a draft or a stored check.
export function replyReview(mode: Mode, turns: Turn[], index: number): ReplyReviewBody | undefined {
  const turn = turns[index];
  if (mode !== 'free' || !turn || turn.origin || !turn.answer.trim() || !turn.question.trim()) return;
  const question = turn.question;
  const previous = matrixHistory(question, turns.slice(Math.max(index - 4, 0), index));
  const {explicit, system, vectors} = matrixTurn(question);
  if (!turn.check && !previous && !explicit && !system && !vectors) return;
  return { question, reply: turn.answer, ...(previous ? {previous} : {}) };
}

export type Piece = { type: 'inline' | 'block' | 'text' | 'bold'; value: string };
// Keep model text as React text nodes. Only explicitly delimited math enters KaTeX.
export function tokens(text: string, budget = { remaining: 60 }) {
  const pattern =
    /\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$\$([\s\S]+?)\$\$|\$([^$\n]+)\$|\*\*([^\n]+?)\*\*/g;
  const pieces: Piece[] = [];
  let end = 0;
  for (const m of text.matchAll(pattern)) {
    const value = (m[1] || m[2] || m[3] || m[4] || m[5]).trim();
    if (!budget.remaining) break;
    if (!value || value.length > 600) continue;
    budget.remaining--;
    if (m.index > end) pieces.push({ type: 'text', value: text.slice(end, m.index) });
    pieces.push({ type: m[5] ? 'bold' : m[1] || m[3] ? 'block' : 'inline', value });
    end = m.index + m[0].length;
  }
  if (end < text.length) pieces.push({ type: 'text', value: text.slice(end) });
  return pieces;
}

export type ReplyLine = {
  kind: 'heading' | 'bullet' | 'line';
  gap: boolean;
  parts: (Piece & { children?: Piece[] })[];
};

// Split prose only. An aligned derivation can span many lines and contains
// TeX row spacing like \\[2mm] that must stay inside the same math segment.
export function replyLines(text: string) {
  const lines: ReplyLine[] = [];
  const budget = { remaining: 60 };
  let parts: ReplyLine['parts'] = [];
  let gap = false;
  function finish() {
    const first = parts[0];
    if (!first || (parts.length === 1 && first.type === 'text' && !first.value.trim())) {
      gap = lines.length > 0;
      parts = [];
      return;
    }
    let kind: ReplyLine['kind'] = 'line';
    if (first.type === 'text') {
      const marker = first.value.match(/^[ \t]{0,3}(#{1,4}|[-*•])[ \t]+/);
      if (marker && (parts.length > 1 || first.value.slice(marker[0].length).trim())) {
        kind = marker[1].startsWith('#') ? 'heading' : 'bullet';
        // Keep list markers in the text. A leading "- " may be a mathematical minus.
        if (kind === 'heading') first.value = first.value.slice(marker[0].length);
        if (!first.value) parts.shift();
      }
    }
    lines.push({ kind, gap, parts });
    parts = [];
    gap = false;
  }
  for (const part of tokens(text, budget)) {
    if (part.type === 'text') {
      part.value.split(/\r\n?|\n/).forEach((value, index) => {
        if (index) finish();
        if (value) parts.push({ type: 'text', value });
      });
    } else if (part.type === 'bold') {
      // Exactly one level of emphasis. Share the limit across the whole reply.
      parts.push({ ...part, children: tokens(part.value, budget) });
    } else {
      parts.push(part);
    }
  }
  finish();
  return lines;
}

// OCR returns raw TeX as its own line. Keep the exact text for persistence
// and API requests. Convert only recognizable standalone formulas for display.
export function questionLines(value: string) {
  const command =
    /\\(?:begin\{(?:[pPbBvV]?matrix|array|cases|aligned)\}|(?:d?frac|tfrac|sqrt|left|sum|int|prod|det|lambda|alpha|beta|cdot|times|pm|vec|theta|pi|lim)\b)|[_^]\{/;
  let budget = 12;
  return value.split('\n').map((line) => {
    const trimmed = line.trim();
    if (budget > 0 && trimmed.length <= 800 && !/[<>\u3400-\u9fff]/.test(trimmed)) {
      const wrapped = trimmed.match(/^(?:\\\[(.+)\\\]|\\\((.+)\\\)|\$\$([^$]+)\$\$|\$([^$]+)\$)$/);
      const formula =
        wrapped?.slice(1).find(Boolean) || (!trimmed.includes('$') && command.test(trimmed) ? trimmed : '');
      if (formula) {
        budget--;
        return { text: line, formula };
      }
    }
    return { text: line, formula: '' };
  });
}
export function chatSnippet(text: string) {
  const readable = questionLines(text)
    .map((row) =>
      row.formula ? (/matrix\}|\\begin\{array\}/.test(row.formula) ? '〔矩阵〕' : '〔公式〕') : row.text,
    )
    .join('\n');
  return replyLines(readable)
    .map(({ parts }) =>
      parts.flatMap((p) => p.children || [p]).map((t) =>
        t.type === 'text' || t.type === 'bold' ? t.value : /[\\{}]/.test(t.value) ? '〔公式〕' : t.value,
      ).join(''),
    )
    .join(' ')
    .replace(/\s+/g, ' ')
    .trim();
}
