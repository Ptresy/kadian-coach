"""Expand explicit projection coordinates using only vectors in the question."""

import re

import sympy as sp

from .engine import parse_value
from .variant_reading import FormatIssue

_UNSIGNED = r'(?:\d{1,16}(?:\.\d{0,16})?|\.\d{1,16})'
_TERM = re.compile(
    rf'(?P<sign>[+-]?)\s*(?:(?P<k>{_UNSIGNED}(?:/{_UNSIGNED})?|\([0-9.()+*/ \-]{{1,68}}\))'
    rf'\s*(?P<times>[*·⋅]?)\s*)?'
    rf'(?P<name>[ub]|a(?:_?\{{\d{{1,2}}\}}|_?\d{{1,2}}|[₀-₉]))'
    rf'(?:\s*/\s*(?P<den>{_UNSIGNED}))?'
)
_SUB = str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789')
_GROUP = '有加减的系数请整体加括号，再乘向量。'
_FRAC = '分数和向量之间请写乘号，或把分数整体加括号。'


def grouped(scale):
    """Parentheses must enclose the whole factor, not just its first and last numbers."""
    text = scale.lstrip('+-').strip()
    if not text.startswith('('):
        return True
    depth = 0
    for i, ch in enumerate(text):
        depth += (ch == '(') - (ch == ')')
        if depth <= 0 and i != len(text)-1:
            return False
    return depth == 0


def _factor(token):
    from .math_input import _number

    k = token['k'] or '1'
    if not grouped(k):
        raise FormatIssue(_GROUP)
    if '/' in k and not (k.startswith('(') or token['times']):
        raise FormatIssue(_FRAC)
    den = token['den'] or '1'
    if not _number(k) or not _number(den) or not (denominator := parse_value(den)):
        raise FormatIssue('请核对向量前的系数和分母，分母不能是零。')
    return (-1 if token['sign'] == '-' else 1) * parse_value(k) / denominator


def combination(cell, data, explicit):
    plane = 'A' in data
    total = sp.zeros(data['b'].rows, 1)
    pos = 0
    for _ in range(6):
        token = _TERM.match(cell, pos)
        if not token or (pos and not token['sign']):
            return None
        name = token['name']
        if plane:
            if not name.startswith('a'):
                return None
            label = name[1:].strip('_{}').translate(_SUB)
            a = data['A']
            if label not in {str(i+1) for i in range(a.cols)}:
                raise FormatIssue(f'A 有 {a.cols} 列，列号从 1 开始。请核对下标。')
            v = a[:, int(label)-1]
        elif name in ('u', 'b'):
            v = data[name]
        else:
            return None
        total += _factor(token) * v
        pos = token.end()
        if pos == len(cell):
            if cell == name and not explicit:
                raise FormatIssue('如果这一项就是最终的投影向量，请在前面写 p=。')
            return total
        while pos < len(cell) and cell[pos].isspace():
            pos += 1
    return None


def _column_product(cell, matrix):
    from .math_input import compact_matrix

    match = re.fullmatch(r'A\s*[*·⋅]?\s*([\[(][0-9.+*/,\[\]()、；;\s-]+[\])])\s*(\.T|T)?', cell)
    if not match:
        return None
    raw = match[1] + ('.T' if match[2] else '')
    literal = compact_matrix(raw, 'column')
    if not literal and raw.startswith('[['):
        literal = raw
    if not literal:
        raise FormatIssue('请在 A 后面写完整的系数列向量，分量之间用逗号隔开。')
    try:
        coeff = parse_value(literal)
    except ValueError as error:
        raise FormatIssue('请检查系数的分数、括号和各个分量。') from error
    if not isinstance(coeff, sp.MatrixBase) or coeff.shape != (matrix.cols, 1):
        raise FormatIssue(f'A 有 {matrix.cols} 列，右侧应乘 {matrix.cols} 行 1 列的系数向量。')
    return matrix * coeff


def expand(spec, cells, *, final):
    """Do not interpret a direction label on a working line as the final p."""
    explicit = len(cells) >= 2 and ('p' in (cells[0], cells[-1]) or not cells[0])
    if not (explicit or (len(cells) == 1 and final)) or len(cells) > 6:
        return cells
    inputs = spec.get('matrices') or {}
    if not any(re.search('[aubA]', cell) for cell in cells) or 'b' not in inputs or not ('A' in inputs or 'u' in inputs):
        return cells
    data = {name: sp.Matrix(rows) for name, rows in inputs.items()}
    out = []
    for cell in cells:
        if not 0 < len(cell) <= 320 or not re.search('[aubA]', cell):
            out.append(cell)
            continue
        value = _column_product(cell, data['A']) if 'A' in data else None
        if value is None:
            value = combination(cell, data, explicit)
        if value is None:
            if 'u' in data and re.fullmatch(r'[0-9.( )*/+\-]+[ub]', cell):
                raise FormatIssue(_GROUP)
            out.append(cell)
            continue
        text = str(value.tolist()).replace(' ', '')
        try:
            parse_value(text)  # keep numeric limits identical to direct coordinates
        except ValueError as error:
            raise FormatIssue('算出的分量超出可读范围，请先化简再填写。') from error
        out.append(text)
    return out
