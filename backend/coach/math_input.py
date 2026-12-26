"""Context-sensitive notation for numeric matrices, lists and coordinates.

Only the *question* determines orientation. Do not reshape explicit matrices,
fill in missing components, or guess which number the learner meant to type.
"""
import re

_COLUMNS = {'solution', 'least-squares', 'nonzero-null', 'eigenvector'}
_COLUMN_TASKS = {'combination_reconstruct', 'projection_line', 'projection_plane'}
_ROW_TASKS = {'system_inconsistent', 'characteristic_coefficients', 'leading_minors',
              'inertia_semidefinite', 'inertia_indefinite'}
_PAIRS = {'[': ']', '(': ')'}
_NUMBER = re.compile(r'[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:/[0-9]+)?')
_NUMBERED = re.compile(r'([xcvbpλ])(?:_?\{([1-6])\}|_?([1-6]))\s*=\s*(.+)')


class FormatIssue(ValueError):
    """A fixed, learner-facing correction that contains no answer data."""


def orientation(spec):
    if not spec:
        return ''
    if spec['mode'] in _COLUMNS or spec.get('task') in _COLUMN_TASKS:
        return 'column'
    if spec['mode'] == 'spectrum' or spec.get('task') in _ROW_TASKS:
        return 'row'
    return ''


def _number(part):
    from .engine import parse_value
    if len(part) > 80 or not re.fullmatch(r'[0-9.()+*/ \-]+', part):
        return False
    try:
        return parse_value(part).is_Rational is True
    except (ValueError, TypeError, ArithmeticError, AttributeError):
        return False


def _row(s):
    if ',' in s:
        cells = [v.strip() for v in s.split(',')]
    else:
        cells = s.split()
        # Inside a space-delimited row, a sign must be attached to its entry.
        if len(cells) > 1 and not all(_NUMBER.fullmatch(x) for x in cells):
            return []
    if not 1 <= len(cells) <= 6 or not all(_number(v) for v in cells):
        return []
    return cells


def _matrix(rows):
    return '[' + ','.join('[' + ','.join(row) + ']' for row in rows) + ']'


def compact_matrix(text, direction=''):
    """Translate [a b; c d] and, for vector tasks, (a,b) or (a,b)^T."""
    from .engine import parse_value
    text = text.strip().replace('；', ';').replace('、', ',')
    transpose = text.endswith('.T')
    if transpose:
        text = text[:-2].rstrip()
        if text.startswith('[[') and text.endswith(']]'):
            try:
                return _matrix([[str(x) for x in row] for row in parse_value(text).T.tolist()])
            except (ValueError, TypeError, ArithmeticError, AttributeError):
                return None
    wrapped = text and text[0] in _PAIRS and text[-1] == _PAIRS[text[0]]
    if wrapped:
        text = text[1:-1].strip()
    elif transpose:
        return None
    if not text or '[' in text or ']' in text:
        return None
    if ';' in text:
        rows = [_row(s) for s in text.split(';')]
        if not (2 <= len(rows) <= 6 and rows[0] and all(len(r)==len(rows[0]) for r in rows)):
            return None
    elif direction and (',' in text or wrapped):
        cells = _row(text)
        if len(cells) < 2:
            return None
        rows = [[v] for v in cells] if direction == 'column' and not transpose else [cells]
    else:
        return None
    if transpose:
        rows = list(zip(*rows))
    return _matrix(rows)


def _component(spec, text):
    match = _NUMBERED.fullmatch(text.strip().replace(r'\lambda', 'λ'))
    if not match:
        return None
    symbol, index, simple, value = match.groups()
    if symbol != ('λ' if spec['mode'] == 'spectrum' else spec['target']) or not _number(value):
        return None
    return int(index or simple), value


def _assemble(spec, parts):
    if not parts or not all(parts):
        return None
    count = len(spec['matrices']['A']) if spec['mode'] == 'spectrum' else len(spec['matrices']['A'][0])
    coords = dict(parts)
    if len(parts) != count or sorted(coords) != list(range(1, count+1)):
        return None
    vals = [coords[i] for i in range(1,count+1)]
    return spec['target'] + '=' + _matrix([vals] if spec['mode'] == 'spectrum' else [[v] for v in vals])


def collect_components(spec, lines):
    """Only join a complete contiguous run of explicitly numbered entries."""
    grouped = {}
    if not spec or spec['mode'] not in _COLUMNS | {'spectrum'}:
        return grouped
    parts = []
    for end, text in enumerate([*lines, '']):
        entry = _component(spec, text)
        if entry:
            parts.append(entry)
            continue
        if len(parts) >= 2 and (merged := _assemble(spec, parts)):
            grouped.update(dict.fromkeys(range(end-len(parts), end-1)))
            grouped[end-1] = merged
        parts.clear()
    return grouped


def expand_notation(spec, text):
    """Return a reading, never a correctness decision."""
    direction = orientation(spec)
    if spec and spec['mode'] in _COLUMNS | {'spectrum'}:
        text = text.replace(r'\lambda', 'λ')
        if text.count('=') >= 2:
            parts = re.split(r'[,、;；]\s*|\s+(?=[xcvbpλ]_?\{?[1-6]\}?\s*=)', text)
            linked = _assemble(spec, [_component(spec, p) for p in parts])
            if linked:
                return linked
        if spec['mode'] == 'spectrum':
            text = re.sub(r'^(?:特征值(?:为|是|[:：=])|λ\s*=)\s*', spec['target']+'=', text)
    if direction or ';' in text or '；' in text:
        sides = text.split('=')
        return '='.join(compact_matrix(part, direction) or part.strip() for part in sides)
    return text


def variant_expression(payload, submitted):
    """Validate the final-answer format before an independent attempt is spent."""
    from .short_steps import clean, _aliases
    from .curriculum import get_exercise
    from .engine import normalize, parse_value
    ex = get_exercise(payload['exercise_id'])
    if ex['kind'] == 'assumption':
        text = re.sub(r'[\s。.!！]', '', submitted)
        text = {'是': '能', '否': '不能', 'A可逆': '可逆', 'A不可逆': '不可逆'}.get(text, text)
        if text not in {'不能', '不可逆', '不能求逆', '不能求逆矩阵', '不可逆矩阵',
                        '能', '可以', '可逆', '能求逆'}:
            raise FormatIssue('请填“能”或“不能”。')
        return text
    goal = normalize(ex['goal'])
    raw, _ = clean(submitted)
    text = expand_notation(ex.get('_check'), raw)
    if ex.get('_check', {}).get('mode') in _COLUMNS | {'spectrum'}:
        indices = re.findall(r'(?:[xcvbpλ])_?\{?([1-6])\}?\s*=', text)
        if len(indices) != len(set(indices)):
            raise FormatIssue('同一个下标写了多次。每个分量只写一次，编号从 1 开始。')
        if indices:
            raise FormatIssue('请检查分量编号是否连续，从 1 开始，每项之间用逗号隔开。')
    text = re.sub(r'^(行列式(?:的值)?|(?:矩阵)?A的秩|秩)\s*(?:为|是|[:：])\s*', r'\1=', text)
    entries = [p.strip() for p in text.split('=')]
    if len(entries) == 2:
        symbols = _aliases(ex) | {goal}
        if entries[1].replace(' ', '') in symbols:
            entries.reverse()
        if entries[0] and entries[0].replace(' ', '') not in symbols:
            raise FormatIssue('等号左边的量和题目不符。可以省掉名称，直接填结果。')
        entries.pop(0)
    if len(entries) != 1 or not entries[0]:
        raise FormatIssue('请填一个完整的最终结果，不需要写推导。')
    value = parse_value(entries[0])
    if (ex['kind'] == 'product' and len(ex['matrices']['A']) == 1
            and len(ex['matrices']['B'][0]) == 1 and getattr(value, 'is_number', False)):
        return '[[' + entries[0] + ']]'
    return entries[0]
