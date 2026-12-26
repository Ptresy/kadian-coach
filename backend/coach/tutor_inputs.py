"""Read a narrow, unambiguous subset of free questions about small rational matrices."""

from dataclasses import dataclass
import re

import sympy as sp

from .short_steps import clean


@dataclass(frozen=True)
class Task:
    operation: str
    a: sp.Matrix
    b: sp.Matrix | None = None
    names: tuple[str, ...] = ()
    carried: bool = False
    label: str = 'A'


_BLOCK = re.compile(r'提示|不[要给用必]|别|只需|仅|思路|判断|是否|证明|对不对|反例|能否|假设|如果|若|取值|模仿')
_NUM = r'(?:[0-9]{1,5}(?:\.[0-9]{1,4})?|\.[0-9]{1,4})(?:/[0-9]{1,5})?'
_TERM = re.compile(rf'([+-]?)((?:{_NUM})?)(\*?)(x[1-4]|[xyzw])?')
_ARRAY = re.compile(r'\[\s*\[[^\[\]]+\](?:\s*,\s*\[[^\[\]]+\])*\s*\]|\[[^\[\]]+\]|\([^()\[\]]*;[^()\[\]]+\)')
_OMIT = re.compile(
    r'请问|帮我|如何计算|计算一下|怎么求|如何求|求一下|计算|求出|求解|请|求|已知|给定|是多少|等于多少|怎么算|多少|算一下|的|呢|[\s。？?，,：:!！]'
)
_OPS = {
    'det': '行列式(?:的值)?|det',
    'rank': '秩|rank|r|R',
    'inverse': r'逆矩阵|逆|求逆|inv|\*\*-1',
    'transpose': r'转置|transpose|\.T',
    'trace': '迹|trace|tr',
    'spectrum': '所有特征值|特征值|特征根',
    'rref': '化为行最简形|行最简形|最简行阶梯形|rref',
}


def _scalar(literal):
    if not re.fullmatch(r'[+-]?' + _NUM, literal):
        raise ValueError
    numerator, _, denominator = literal.partition('/')
    if denominator and int(denominator) == 0:
        raise ValueError
    # Only decimal digits and a leading sign can reach Rational, never a formula.
    value = sp.Rational(numerator) / int(denominator or 1)
    if abs(value.p) > 10000 or value.q > 10000:
        raise ValueError
    return value


def _array(s):
    body = s[1:-1].strip().replace('；', ';')
    if body.startswith('[') and body.endswith(']'):
        lines = re.split(r'\]\s*,\s*\[', body[1:-1])
    else:
        lines = body.split(';')
    if not 1 <= len(lines) <= 4:
        raise ValueError
    rows = []
    for line in lines:
        items = line.split(',') if ',' in line else line.split()
        if not 1 <= len(items) <= 4 or (rows and len(items) != len(rows[0])):
            raise ValueError
        rows.append([_scalar(n.strip()) for n in items])
    return sp.Matrix(rows)


def _op(value, variable):
    for op, root in _OPS.items():
        marker = re.sub(root, '#', value)
        if marker.count('#') != 1:
            continue
        marker = _OMIT.sub('', marker).replace('矩阵', '')
        if marker in {'#', '#' + variable, variable + '#', '#(' + variable + ')'}:
            return op
    return None


def _matrices(text):
    matrices = []

    def found(match):
        if len(matrices) >= 2:
            raise ValueError
        matrices.append(_array(match[0]))
        return '@' if len(matrices) == 1 else '~'

    # A single list is a column only when explicitly attached to b in Ax=b.
    text = re.sub(r'\bb\s*=\s*\(([-+.,0-9/ ]+)\)(?:\.T)?', r'b=[\1]', text)
    rest = _ARRAY.sub(found, text).strip()
    if not matrices or re.search(r'[\[\]]', rest):
        return None
    left = matrices[0]
    if len(matrices) == 2:
        right = matrices[1]
        compact = _OMIT.sub('', rest).replace('矩阵', '')
        if compact == '@*~':
            return Task('product', left, right, label='AB')
        for first, second in (('A', 'B'), ('B', 'A')):
            operands = {first: left, second: right}
            data = first + '=@' + second + '=~'
            for product in ('AB', 'BA'):
                order = '*'.join(product)
                if compact in {data + order, order + data, data + product, product + data}:
                    return Task('product', operands[product[0]], operands[product[1]], label=product)
        if compact in ('Ax=bA=@b=~', 'A=@b=~Ax=b', 'A*x=bA=@b=~', 'A=@b=~A*x=b'):
            if right.rows == 1 and right.cols > 1 and not re.search(r'b\s*=\s*\[\s*\[', text):
                right = right.T
            if right.shape == (left.rows, 1):
                return Task('system', left, right, tuple(f'x_{i + 1}' for i in range(left.cols)))
        return None
    match = re.search(r'([AB])\s*=\s*@', rest)
    var = match[1] if match else '@'
    if match:
        rest = rest[: match.start()] + rest[match.end() :]
    op = _op(rest, var)
    return Task(op, left, label=var if match else 'A') if op else None


def _equations(text):
    text = re.sub(r'^(?:请|帮我)?(?:求解|解|计算|求)?(?:下列|这个)?(?:线性)?(?:方程组)?\s*[:：]?\s*', '', text)
    text = re.sub(r'\s*[,，]?(?:怎么解|求解|求通解|求x和y|求x,y)?[?？。]?\s*$', '', text)
    text = text.replace(r'\begin{cases}', '').replace(r'\end{cases}', '').replace(r'\\', ';')
    text = re.sub(r'x_\{([1-4])\}|x_([1-4])', lambda m: 'x' + (m[1] or m[2]), text)
    if re.search(r'\d[ \t]+\d', text):
        return None
    lines = [re.sub(r'[ \t]+', '', line) for line in re.split(r'[,;；]\s*|\r?\n+', text.strip())]
    if not 2 <= len(lines) <= 4 or any(s.count('=') != 1 for s in lines):
        return None
    found = set(re.findall(r'x[1-4]|[xyzw]', text))
    names = ('x1', 'x2', 'x3', 'x4') if 'x1' in found else ('x', 'y', 'z', 'w')
    if not found or set(names[: len(found)]) != found:
        return None
    names = names[: len(found)]
    rows = []
    for line in lines:
        vector = [sp.Integer(0)] * (len(names) + 1)
        for side, sign in zip(line.split('='), (1, -1)):
            terms = re.findall(r'[+-]?[^+-]+', side)
            if not terms or len(terms) > 10 or ''.join(terms) != side:
                return None
            for term in terms:
                m = _TERM.fullmatch(term)
                if not m or (m[3] and not (m[2] and m[4])):
                    return None
                factor = sign * (-1 if m[1] == '-' else 1) * _scalar(m[2] or '1')
                if m[4]:
                    vector[names.index(m[4])] += factor
                else:
                    vector[-1] -= factor
        rows.append(vector)
    aug = sp.Matrix(rows)
    if any(abs(x.p) > 10000 or x.q > 10000 for x in aug):
        return None
    return Task('system', aug[:, :-1], aug[:, -1], tuple(re.sub(r'x(\d)', r'x_\1', n) for n in names))


def _plain(question):
    if (
        not isinstance(question, str)
        or not 1 <= len(question) <= 800
        or _BLOCK.search(question)
        or any(t in question for t in ('@', '~', '#'))
    ):
        return ''
    value = re.sub(r'\\left\[\s*(\\begin\{matrix\}.*?\\end\{matrix\})\s*\\right\]', r'\1', question, flags=re.S)
    value = re.sub(
        r'\\begin\{vmatrix\}(.*?)\\end\{vmatrix\}', r'det(\\begin{matrix}\1\\end{matrix})', value, flags=re.S
    )
    value = re.sub(r'(?<!\|)\|([ +.,0-9/\-]+(?:[;；][ +.,0-9/\-]+)+)\|(?!\|)', r'det([\1])', value)
    value = re.sub(r'\\(?:d?frac|tfrac)\{(-?\d+)\}\{(\d+)\}', r'\1/\2', value)
    value = value.replace(r'\(', '').replace(r'\)', '').replace(r'\[', '').replace(r'\]', '')
    # Leave literal delimiters intact. Only strip matched math fences.
    if value.count('$') == 2:
        value = value.replace('$', '')
    return clean(value)[0].strip()


def read_task(question, previous=()):
    """An unrecognized clause vetoes the whole calculation, never just the clause."""
    try:
        text = _plain(question)
        if not text:
            return None
        if '[' in text or ('(' in text and (';' in text or '；' in text)):
            return _matrices(text)
        if '=' in text:
            return _equations(text)
        if previous and re.search('那|它|再求|这个矩阵|刚才|上面', text):
            marker = re.sub(r'那|它|这个矩阵|刚才|上面', '', text).replace('再求', '求')
            op = _op(marker, 'A')
            prior = read_task(previous[-1]) if op else None
            if prior and prior.operation in _OPS:
                return Task(op, prior.a, carried=True, label=prior.label)
    except (ValueError, ArithmeticError, TypeError, IndexError, AttributeError):
        return None
    return None
