"""A numerical choice for one solution is not an equation satisfied by all solutions."""
from dataclasses import dataclass
import re

import sympy as sp

from .engine import parse_value
from .linear_steps import _given
from .math_input import _number, expand_notation
from .short_steps import clean


_PICK = re.compile(
    r'^(?P<verb>不妨取|先取|选取|任取|取|令|选|设)?\s*'
    r'(?P<free>自由变量|自由未知量|自由元|自由分量)?\s*'
    r'(?P<symbol>[xcv](?:_\{[1-4]\}|_?[1-4])|[xyzw])\s*(?P<op>=|取值为|取|为)\s*'
    r'(?P<value>[0-9.+*/() \-]{1,80}?)(?:\s*[,;；\n]\s*(?P<answer>.+))?$'
)
_SUPPORTED = {'solution','nonzero-null','eigenvector'}


@dataclass(frozen=True)
class Pick:
    index: int
    j: int
    symbol: str
    value: sp.Rational
    explicit: bool
    free: bool
    inline: bool
    inferred: bool = False

    def row(self, width):
        return [int(i == self.j) for i in range(width)] + [self.value]

    def label(self):
        name = self.symbol.translate(str.maketrans('1234','₁₂₃₄'))
        return f'{name}={self.value}'


def _declaration(text):
    # A following “其中” qualifies the very same vector, not a second answer.
    named = re.fullmatch(
        r'((?:[xcv]\s*=\s*)?[\[(][^=]+[\])](?:\.T)?)\s*[,;；\n]\s*(其中)?\s*(.+)', text
    )
    if named:
        point, where, suffix = named.groups()
        pick = _PICK.fullmatch(suffix)
        if pick and not pick['answer'] and (where or pick['verb'] or pick['free']):
            lead = '取' if not pick['verb'] else ''
            text = lead + suffix + ',' + point
    return _PICK.fullmatch(text)


def picked_vector(spec, text):
    """Parse only what the student wrote. The preview must not solve the exercise."""
    from .variant_reading import FormatIssue
    prepared, choices = prepare_picks(spec, [text])
    choice = choices.get(0)
    if not choice or not choice.inline:
        if choice and choice.explicit:
            raise FormatIssue(f'读到取值 {choice.label()}。请再写完整向量，或直接填写各分量。')
        return None
    point = parse_value(prepared[0].split('=', 1)[1])
    if point[choice.j] != choice.value:
        raise FormatIssue(f'写了 {choice.label()}，向量第 {choice.j+1} 个分量却是 {point[choice.j]}。请统一这两个值。')
    return choice, point, prepared[0]


def prepare_picks(spec, steps):
    if spec.get('mode') not in _SUPPORTED:
        return steps, {}
    goal = spec['target']
    width = len(spec['matrices']['A'][0])
    picks, result = {}, steps.copy()
    for i, raw in enumerate(steps):
        text, _ = clean(raw, spec=spec)
        m = _declaration(text)
        if not m:
            continue
        symbol = re.sub('[_{}]', '', m['symbol'])
        if len(symbol)==1:
            if goal != 'x':
                continue
            column = 'xyzw'.index(symbol)
        else:
            if symbol[0] != goal:
                continue
            column = int(symbol[1])-1
        if column >= width:
            continue
        explicit = bool(m['verb'] or m['free'] or m['op'].startswith('取'))
        if not explicit and symbol == goal:
            continue
        # Keep the original answer grammar for parameter families, chains,
        # multiple assignments and independent numeric vectors.
        literal = m['value'].strip()
        if not _number(literal):
            continue
        number = parse_value(literal)
        if max(abs(number.p), number.q) > 10000:
            continue
        if m['answer']:
            rest = re.sub(r'^(?:则|代回得|回代得|代入得)\s*', '', m['answer'])
            answer, _ = clean(rest, spec=spec)
            from .result_phrases import read_label
            answer = read_label(answer, spec=spec)
            if not explicit and len(symbol)>1 and answer.startswith(('(', '[')):
                answer = goal + '=' + answer
            if not explicit and not re.fullmatch(goal + r'\s*=\s*[\[(][^=]+',answer):
                continue
            if explicit and answer.startswith(('(', '[')):
                answer = goal + '=' + answer
            from .component_groups import read
            group = read(spec, symbol+'='+literal+','+answer)
            if group and group.expression:
                answer = group.expression
            elif not re.fullmatch(goal + r'\s*=\s*[\[(][^=]+', answer):
                continue
            try:
                expanded = expand_notation(spec, answer)
                point = parse_value(expanded.split('=',1)[1])
            except (ValueError, ArithmeticError, IndexError, TypeError, AttributeError):
                continue
            if not isinstance(point,sp.MatrixBase) or point.shape != (width,1):
                continue
            result[i] = expanded
            explicit = True
        elif explicit:
            # This lets a chosen component participate in an otherwise
            # complete submission, e.g. 取 v₂=1 on one line and v₁=-2 next.
            result[i] = symbol+'='+literal
        free = bool(m['free'] or m['verb']=='任取')
        inferred = bool(m['answer'] and re.match(
            r'^(?:所以|因此|从而|故|则|代回得|回代得|代入得|可得|于是|∴|⇒)', m['answer'].strip()))
        picks[i] = Pick(i,column,symbol,number,explicit,free,bool(m['answer']),inferred)
    return result, picks


def separate_picks(readings, picks):
    """Do not absorb an explicit choice into a partial component group.

    Only reopen a group when every line can be checked on its own. In
    particular a malformed coordinate must not vanish behind an anchor.
    """
    separate = set()
    for end, reading in enumerate(readings):
        if not reading.format_hint or end not in picks:
            continue
        start = end
        while start and readings[start-1].component and readings[start-1].anchor:
            start -= 1
        if start == end:
            continue
        items = [picks.get(i) for i in range(start,end+1)]
        if (all(p and not p.inline for p in items) and any(p.explicit for p in items)
                and len({len(p.symbol) for p in items})==1):
            separate.update(range(start,end+1))
    return separate


def discrepancy(picks, vector):
    for pick in picks:
        actual = vector[pick.j]
        if actual != pick.value:
            return (f'这组向量单独代回符合题意，但第 {pick.index+1} 步取了 {pick.label()}，'
                    f'向量的第 {pick.j+1} 个分量却是 {actual}。请统一这两处取值。')
    return ''


def select(spec, pick, trail, *, grouped=False):
    a,b = _given(spec)
    given = a.row_join(b)
    rank = a.rank()
    if given.rank() != rank:
        return None
    row = sp.Matrix([pick.row(a.cols)])
    free = given.col_join(row)[:, :-1].rank() != rank
    if not free and not pick.explicit and not grouped:
        return None
    if not free and pick.free:
        return False, f'{pick.symbol} 已被题设方程唯一确定，不能把它当成可任取的自由变量。'
    fixed = trail.with_choices(given)
    combined = fixed.col_join(row)
    size = combined[:, :-1].rank()
    if combined.rank() != size:
        return False, f'取 {pick.label()} 后方程相互矛盾。请检查题设和前面已经选定的分量。'
    if pick.inferred and size < a.cols:
        return False, (f'取 {pick.label()} 后仍有自由变量。仅凭这个条件不能直接推出指定向量。'
                       '如果只想构造一组解，请再写明其他分量是怎样选的。')
    if spec['mode'] != 'solution' and size == a.cols and not any(combined[:, -1]):
        return False, f'取 {pick.label()} 后只剩零向量，这道题要求非零向量。试着选择一个能保留非零解的值。'
    if not free:
        return True, f'{pick.label()} 与题设一致。这个分量已由方程确定，并非自由选取。'
    if any(old.j == pick.j for old in trail.picks):
        return True, f'{pick.label()} 和之前的选取相同。'
    if size == fixed[:, :-1].rank():
        return True, f'{pick.label()} 符合题设，这个值已经由前面的选取和题设共同确定。'
    trail.picks.append(pick)
    return True, (f'取 {pick.label()} 可以构造符合条件的解。'
                  '这是你为本次作答选择的值，其他解可以不同。')
