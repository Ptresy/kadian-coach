"""Handle presentation-only notation without selecting a convenient part of a student's work."""

import re

_DELIMS = (('$$', '$$'), ('$', '$'), (r'\(', r'\)'), (r'\[', r'\]'))
_BOX = re.compile(r'\\boxed\s*\{(.*)\}', re.S)
_FRACTION = re.compile(
    r'\\(?:d|t)?frac\s*(?:\{\s*([+-]?\d+)\s*\}|(\d))\s*(?:\{\s*([+-]?\d+)\s*\}|(\d)(?![\d.]))'
)
_CASES = re.compile(r'\\begin\{(cases|aligned)\}(.+?)\\end\{\1\}', re.S)
_EQUATION = re.compile(r'(?:[xyzw]|(?:[xcvbpλ]|\\lambda)(?:_?\d|_\{\d\}|[₁-₆]))\s*&?\s*=\s*[^=&]+')
_MATRIX = r'(\\begin\{matrix\}(?:(?!\\(?:begin|end)\{).)*?\\end\{matrix\})'
_ARRAY = re.compile(r'\\begin\{array\}\{([clr]{1,6})\}((?:(?!\\(?:begin|end)\{).)*?)\\end\{array\}', re.S)


def _unbox(text):
    for _ in range(4):
        original = text
        for left, right in _DELIMS:
            if text.startswith(left) and text.endswith(right) and len(text) > len(left) + len(right):
                body = text[len(left) : -len(right)]
                if left in body or right in body or ('$' in left and '$' in body):
                    continue
                text = body.strip()
                break
        else:
            box = _BOX.fullmatch(text)
            if not box:
                break
            depth = 0
            for ch in box[1]:
                depth += (ch == '{') - (ch == '}')
                if depth < 0:
                    return text
            if depth or not box[1].strip():
                break
            text = box[1].strip()
        if text == original:
            break
    return text


def _assignments(text):
    """Translate one complete list of component assignments, never a derivation."""
    wrapped = re.fullmatch(r'\\left\\\{\s*(.+)\s*\\right\.', text, re.S)
    candidate = wrapped[1].strip() if wrapped else text
    match = _CASES.fullmatch(candidate)
    if not match:
        return text
    rows = [row.strip() for row in match[2].split(r'\\')]
    if not 2 <= len(rows) <= 6 or not all(_EQUATION.fullmatch(row) for row in rows):
        return text
    return ','.join(row.replace('&', '') for row in rows)


def _array(match):
    width = len(match[1])
    # An array is also used as the row layout of a system of equations.
    # Only numeric cells can be a matrix, never turn a relation into an entry.
    numeric = re.sub(r'\\(?:[dt]?frac|cdot|times|div)(?![a-zA-Z])', '', match[2])
    if re.search(r'[^0-9./*+×÷−·(){}&\s\\-]', numeric):
        return match[0]
    rows = match[2].strip().split(r'\\')
    if not 1 <= len(rows) <= 6 or any(
        len(row.split('&')) != width or any(not cell.strip() for cell in row.split('&')) for row in rows
    ):
        return match[0]
    return r'\begin{matrix}' + match[2] + r'\end{matrix}'


def presentation(text):
    """Peel matched math fences, or fences around complete equality operands."""
    value = _unbox(text.strip())
    if value != text.strip():
        # Only an equation number in a whole, fenced display. No arbitrary
        # trailing prose and no other tags may be dropped.
        value = re.sub(r'\s*\\tag\{[0-9]{1,3}\}$', '', value)
    value = _assignments(value)
    parts = value.split('=')
    if 2 <= len(parts) <= 6:
        value = '='.join(_unbox(part.strip()) for part in parts)
    # Redundant grouping around a bare matrix is common in OCR and lecture notes.
    # Determinant and norm fences and augmented arrays must retain their meaning.
    value = _ARRAY.sub(_array, value)
    for left, right in ((r'\[', r'\]'), (r'\(', r'\)')):
        value = re.sub(r'\\left' + left + r'\s*' + _MATRIX + r'\s*\\right' + right, r'\1', value, flags=re.S)
    value = _FRACTION.sub(lambda m: r'\frac{' + (m[1] or m[2]) + '}{' + (m[3] or m[4]) + '}', value)
    value = re.sub(r'\\[dt]frac(?=\{)', r'\\frac', value)
    return re.sub(r'(?<=[0-9)])\s*[·⋅∙•]\s*(?=[0-9(])', '*', value)


def products(text):
    """Only adjacent integer factors. Never guess 1/2(3), 1.2(3) or symbolic calls."""
    cells = text.split('=')
    for i, cell in enumerate(cells):
        if '**' not in cell and re.fullmatch(r'[0-9+*() \t-]+', cell):
            cells[i] = re.sub(r'(?<=[0-9)])(?=\()', '*', cell)
    return '='.join(cells)


def incomplete_list(text):
    if re.search(r'[,;；、]\s*\]', text):
        return '矩阵中有一项没写完。请补齐数值，或删掉方括号前多余的分隔符。'
    if text.count('=') >= 2 and re.search(r'[,;；、]\s*$', text):
        return '最后一个分隔符后没有内容。请补齐分量，或删掉末尾多余的分隔符。'
    return ''


def issue(text):
    """Give a concrete repair only when an arithmetic form could mean two things."""
    if hint := incomplete_list(text):
        return hint
    if re.search(r'/\s*\d+\s*\(', text):
        return '除号后紧接括号有两种读法。相乘可写 (1/2)*3，整体作分母可写 1/(2*3)。'
    if re.search(r'\\[dt]?frac', text):
        return r'分数没有读完整。请用斜杠分隔，或给分子和分母各加一组花括号，例如 \frac{3}{10}。'
    if '$' in text or re.search(r'\\[\[\]()]', text):
        return '请核对公式两侧的定界符是否成对。也可以去掉公式外框，只保留一条完整的等式。'
    return ''
