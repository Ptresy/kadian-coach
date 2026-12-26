"""Read explicit lists of column vectors and repeated eigenvalues.

Determine the orientation from the notation, never by testing which
orientation would make an answer correct. Preserve nested matrix rows.
"""

import re

from .engine import parse_value

_VECTOR = r'(v|p|b|x|u|α|β|ξ|η)(?:_?\{([1-6])\}|_?([1-6]))'
_TAG = re.compile(_VECTOR + r'\s*=\s*(.+)', re.S)
_OPERAND = re.compile(_VECTOR)
_INDEX = re.compile(r'λ(?:_?\{([1-6])\}|_?([1-6]))')
_COUNT = re.compile(r'(.+?)\s*\(\s*([1-6一二两三四五六])\s*重(?:根)?\s*\)')
_SUB = str.maketrans('₁₂₃₄₅₆', '123456')
_PAIRS = {'(': ')', '[': ']', '{': '}'}


def _parts(value):
    """Split between vectors without splitting between their coordinates."""
    stack, result, start = [], [], 0
    for i, ch in enumerate(value):
        if ch in _PAIRS:
            stack.append(_PAIRS[ch])
        elif ch in ')]}':
            if not stack or ch != stack.pop():
                return []
        elif not stack and ch in ',;；、\n':
            entry = value[start:i].strip()
            if not entry or len(result) >= 6:
                return []
            result.append(entry)
            start = i + 1
    if stack or not value[start:].strip():
        return []
    result.append(value[start:].strip())
    return result


def _plain(text):
    for name, glyph in (('alpha', 'α'), ('beta', 'β'), ('xi', 'ξ'), ('eta', 'η'), ('lambda', 'λ')):
        text = text.replace('\\' + name, glyph)
    text = re.sub(r'(?<=[vpbxuαβξηλ])[₁₂₃₄₅₆](?![₀-₉])', lambda m: m[0].translate(_SUB), text)
    return re.sub(r'[,;；、][ \t]*\r?\n', ',', text.strip())


def _column(raw):
    from .math_input import compact_matrix

    if not raw.startswith(('(', '[')):
        return None
    normalized = compact_matrix(raw, 'column')
    if not normalized and not raw.startswith('[['):
        return None
    try:
        value = parse_value(normalized or raw)
        if value.cols != 1 or value.rows < 2:
            return None
        return [str(x) for x in value]
    except (ValueError, ArithmeticError, AttributeError, TypeError):
        return None


def _label(match):
    return match[1], int(match[2] or match[3])


def vectors(spec, text):
    """Convert v1=(...), v2=(...) or an explicit vector set into columns."""
    from .math_input import _matrix

    text = _plain(text)
    if len(text) > 800:
        return None
    target = spec['target']
    text, named = re.subn(r'^' + re.escape(target) + r'\s*=\s*', '', text)
    in_set = text.startswith('{') and text.endswith('}')
    # The square brackets of a regular matrix always keep their row meaning.
    column_block = text.startswith('[') and text.endswith(']') and text[:-1].rstrip().endswith('.T')
    if in_set or column_block:
        text = text[1:-1]
    text = re.sub(r'(?<=[)\]T])[ \t]+(?=' + _VECTOR + r'\s*=)', ',', text)
    parts = _parts(text)
    if not parts:
        return None
    order = []
    assembly = re.fullmatch(re.escape(target) + r'\s*=\s*[\[(](.+)[\])]', parts[-1])
    if assembly:
        names = re.split(r'[,、]\s*|\s+', assembly[1].strip())
        matches = [_OPERAND.fullmatch(name) for name in names]
        if not all(matches):
            return None
        order = [_label(name) for name in matches]
        parts.pop()
    if not 1 <= len(parts) <= 6:
        return None
    names, columns = [], []
    for item in parts:
        entry = _TAG.fullmatch(item)
        if entry:
            names.append(_label(entry))
            item = entry[4].strip()
        elif not in_set and not item.endswith('.T'):
            return None
        column = _column(item)
        if not column or (columns and len(column) != len(columns[0])):
            return None
        columns.append(column)
    if names:
        if named or (len(names) == 1 and not in_set):
            return None
        if len(names) != len(columns) or len({s for s, _ in names}) != 1:
            return None
        expected = [(names[0][0], i + 1) for i in range(len(columns))]
        if sorted(names) != expected or (order and sorted(order) != expected):
            return None
        by_name = dict(zip(names, columns))
        columns = [by_name[key] for key in order or expected]
    elif order or (not in_set and len(columns) < 2):
        return None
    return target + '=' + _matrix(list(zip(*columns)))


def multiplicities(spec, text):
    """λ₁=λ₂=a and a(二重) both explicitly supply two values, never infer a copy."""
    from .math_input import _assemble, _matrix, _number

    text = _plain(text)
    if len(text) > 800 or ('重' not in text and text.count('=') < 2):
        return None
    text = re.sub(r'^(?:特征值(?:为|是|[:：=])|L\s*=)\s*', '', text)
    keyed, plain = [], []
    for item in _parts(text):
        terms = [s.strip() for s in item.split('=')]
        last = terms.pop()
        repeat = _COUNT.fullmatch(last)
        factor = '1'
        if repeat:
            factor = repeat[2].translate(str.maketrans('一二两三四五六', '1223456'))
            last = repeat[1].strip()
        if not _number(last):
            return None
        if not terms or terms == ['λ']:
            plain.extend([last] * int(factor))
        else:
            if repeat:
                return None
            for term in terms:
                label = _INDEX.fullmatch(term)
                if not label:
                    return None
                keyed.append((int(label[1] or label[2]), last))
    if keyed and not plain:
        return _assemble(spec, keyed)
    if plain and not keyed and len(plain) == len(spec['matrices']['A']):
        return spec['target'] + '=' + _matrix([plain])
    return None


def collect_notation(spec, lines):
    """Group the final contiguous notation only. A broken run stays visible."""
    if not spec or len(lines) < 2 or spec['mode'] not in ('basis', 'diagonalizer', 'spectrum'):
        return {}
    is_list = spec['mode'] == 'spectrum'
    pattern = (
        r'(?:λ|特征值|L\s*=)' if is_list else r'(?:' + _VECTOR + r'\s*=|' + spec['target'] + r'\s*=\s*[\[(])'
    )
    start = len(lines)
    while start and re.match(pattern, _plain(lines[start - 1])):
        start -= 1
    if not 2 <= len(lines) - start <= 7:
        return {}
    raw = '\n'.join(lines[start:])
    merged = multiplicities(spec, raw) if is_list else vectors(spec, raw)
    return {**dict.fromkeys(range(start, len(lines) - 1)), len(lines) - 1: merged} if merged else {}


def notation_hint(spec, text):
    """Help repair an unreadable group. Do not call a partial group incorrect."""
    if not spec:
        return ''
    from .parameter_answers import family_hint
    from .named_answers import output_hint
    if hint := output_hint(spec,text):
        return hint
    if hint := family_hint(spec,text):
        return hint
    plain = _plain(text)
    if spec['mode'] in ('basis', 'diagonalizer') and re.match(_VECTOR + r'\s*=', plain):
        if spec['mode'] == 'basis' and plain.count('=') == 1 and vectors(spec, '{' + plain + '}'):
            return '只读到一个编号向量。如果这是全部，请用花括号标明向量组，例如 {v1=(…)}。还有其他向量时，请接着编号。'
        return '每个向量单独写成 v1=(…)、v2=(…)。从 1 开始连续编号，不重复、不混用字母，各向量的分量个数相同。'
    if spec['mode'] == 'spectrum':
        from .spectrum_notation import read
        if (listed := read(spec, text)) and listed.issue:
            return listed.issue
        if re.match(r'λ|特征值', plain):
            return '从 λ1 开始逐个编号，重根可写 λ1=λ2=同一个数。也可仅用逗号列出全部数值，重根按重数重复填。'
    return ''
