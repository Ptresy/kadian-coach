"""Exact numeric input shared by exam format checks and grading."""

import re

import sympy as sp

from .engine import normalize, parse_value

_FULL_WIDTH = str.maketrans('０１２３４５６７８９＋－＊／．（）＾⁄', '0123456789+-*/.()^/')
_SUPERSCRIPT = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺', '0123456789-+')


def value_of(text):
    """Use the existing exact arithmetic evaluator, with a much smaller scalar grammar."""
    if not isinstance(text, str) or len(text) > 80:
        raise ValueError('请填简短的数值或分数。')
    # NFKC would turn 2⁴ into 24 and (−2)⁻¹ into (−2)−1. Restrict conversions to
    # the notations we actually support. Indices and circled digits are not scalars.
    if re.search('[₀-₉]', text):
        raise ValueError('请填写数值，不要把下标写入得分格。')
    text = re.sub(
        r'[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+',
        lambda m: '^(' + m[0].translate(_SUPERSCRIPT) + ')',
        text.translate(_FULL_WIDTH),
    )
    expr = normalize(text)
    if (
        not re.fullmatch(r'[0-9.()+*/ \-]+', expr)
        or expr.count('**') > 1
        or expr.count('/') > 8
        or len(expr) > 120
    ):
        raise ValueError('请只填写数值、分数或简单算式。')
    result = parse_value(expr)
    if not isinstance(result, sp.Rational):
        raise ValueError('结果应为有理数。')
    return result


# Limit normalisation to unambiguous keyboard variants. In particular C13,
# c13, C31 and C^13 refer to different things.
_WIDTHS = str.maketrans({c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)})
_INDEXES = str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789')
_LABELS = {
    '系数秩': {'rank(A)', 'r(A)'},
    '系数矩阵的秩': {'rank(A)', 'r(A)'},
    'det(A)': {'|A|', 'detA'},
    'det(B)': {'|B|', 'detB'},
    'det(C)': {'|C|', 'detC'},
}


def _label(value: str) -> str:
    text = value.translate(_WIDTHS).replace('−', '-').strip()
    if re.search(r'[0-9₀-₉]\s+[0-9₀-₉]', text):
        return ''
    text = re.sub(r'\s+', '', text).translate(_INDEXES)
    text = text.replace(r'\det', 'det').replace(r'\Delta', 'Δ')
    text = re.sub(r'_(?:\{(\d+)}|(\d+))', r'\1\2', text)
    text = re.sub(r'\^\{(-?\d+)}', r'^\1', text)
    return re.sub(
        r'[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+',
        lambda m: '^' + m[0].translate(_SUPERSCRIPT),
        text,
    )


def _unwrap(value: str) -> str:
    for _ in range(3):
        for left, right in ((r'\(', r'\)'), (r'\[', r'\]'), ('$$', '$$'), ('$', '$'), (r'\boxed{', '}')):
            if value.startswith(left) and value.endswith(right):
                value = value[len(left) : -len(right)].strip()
                break
        else:
            break
    return value


def cell_value(part, raw: str):
    """Parse exactly one result. The same reader is used before and after submission."""
    if not isinstance(raw, str) or len(raw) > 80:
        raise ValueError('每格最多 80 字。')
    text = _unwrap(raw.strip().translate(_WIDTHS).removesuffix('。').strip())
    if text.startswith('='):
        text = text[1:].strip()
    elif '=' in text or ':' in text:
        label, text = re.split('[:=]', text, maxsplit=1)
        shown = _label(part['label'])
        name = _label(label)
        if name not in {'答案', '结果'} and (
            part['kind'] != 'number' or not name or (name != shown and name not in _LABELS.get(shown, ()))
        ):
            raise ValueError('名称与此格不符，请只保留数值或本格名称。')
        text = text.strip()
    if '=' in text or ':' in text:
        raise ValueError('一格只填一个结果，推导过程请分开写。')
    text = _unwrap(text).replace(r'\dfrac', r'\frac').replace(r'\tfrac', r'\frac')
    # Allow the single-token LaTeX form only when both operands are unambiguous.
    compact = re.fullmatch(r'([+-]?)\\frac(?:\{([+-]?[0-9]+)}|([0-9]))(?:\{([+-]?[0-9]+)}|([0-9]))', text)
    if compact:
        n, d = compact[2] or compact[3], compact[4] or compact[5]
        text = compact[1] + '(' + n + ')/(' + d + ')'
    if re.fullmatch(r'[+\-−]?[0-9]+(?:\s*[/⁄÷]\s*[+\-−]?[0-9]+)?', text):
        text = re.sub(r'(?<![0-9])0+(?=[0-9])', '', text)
    return value_of(text)


def format_report(questions, cells):
    """Public question shapes only. Do not compute a score or compare with any key."""
    issues = []
    checked = 0
    for q, question in enumerate(questions):
        for p, group in enumerate(cells.get(str(q), [])):
            part = question['parts'][p]
            if part['kind'] == 'choice':
                continue
            for i, text in enumerate(group):
                if not text.strip():
                    continue
                checked += 1
                try:
                    cell_value(part, text)
                except (ValueError, TypeError, ArithmeticError, AttributeError):
                    message = '请填一个数、分数或简短算式，检查分母和括号。'
                    if '=' in text.translate(_WIDTHS) or ':' in text.translate(_WIDTHS):
                        message = '请只写本格的结果，检查名称，别把多步等式写进一格。'
                    elif re.search('[₀-₉]', text):
                        message = '这里需要数值，请检查数字下标。'
                    elif re.search(r'[,，;\n；\[\]]', text):
                        message = '一格只填一个数。多行数据可用整块输入。'
                    issues.append({'question': q, 'part': p, 'cell': i, 'message': message})
    return {'checked': checked, 'issues': issues}
