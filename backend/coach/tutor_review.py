"""Check explicit characteristic-polynomial and eigenvalue claims in a model reply.

Only operate on the site's independently computed facts from this request. No
claims about unparsed prose, no second provider request, no grading side effects.
"""

import re

import sympy as sp

from .characteristic import _expand
from .engine import normalize, parse_value


_MATH = re.compile(r'\$\$(.+?)\$\$|(?<![\\$])\$(?!\$)([^$\n]+)\$|\\\[(.+?)\\\]|\\\((.+?)\\\)', re.S)
_EXAMPLE = re.compile(r'误写|常见错|不(?:是|要|能|应|可)|错例|反例|举例|另一个(?:例子|矩阵)|比如|假设|例如')
_NUMBER = re.compile(r'[0-9.+*/()\s-]{1,80}')
_COEFF = re.compile(r'[cC](?:_\{(\d)\}|_?(\d)|([₀-₄]))')
_DET = re.compile(r'det\(([^()]+)\)|\|([^|]+)\|')


def _expressions(text):
    # Include plain standalone equations too, but never strip arbitrary prose
    # to turn part of a claim into an assertion.
    offset = 0
    for line in text.splitlines(keepends=True):
        if re.search('[=＝]', line) and not _EXAMPLE.search(line) and not re.search(r'\$|\\[(\[]', line):
            yield line.strip(), offset
        offset += len(line)
    for m in _MATH.finditer(text):
        before = text[max(0, m.start() - 50) : m.start()].rstrip().split('\n')[-1]
        if _EXAMPLE.search(before) or re.match(r'\s*(?:是错|不成立|不对|错误|[×✗])', text[m.end() :]):
            continue
        body = next(x for x in m.groups() if x)
        if len(body) <= 650 and re.search('[=＝]', body) and not _EXAMPLE.search(body):
            yield body, m.start()


def _plain(raw):
    value = re.sub(r'\\(?:bigg?|Bigg?)[lr]?(?![a-zA-Z])', '', raw)
    value = re.sub(r'\\[,;! ]', ' ', value)
    value = re.sub(r'\\[dt]frac', r'\\frac', value)
    value = value.replace(r'\lambda', 'λ').replace(r'\lvert', '|').replace(r'\rvert', '|')
    value = normalize(value.strip().rstrip('。.，,;；'))
    value = re.sub(r'(^|=)\s*\\boxed\{(.+)\}$', r'\1\2', value, flags=re.S)
    return value.replace('·', '*').replace('⋅', '*')


def _number(text):
    if not _NUMBER.fullmatch(text) or '**' in text:
        return None
    try:
        value = parse_value(text)
        return value if isinstance(value, sp.Rational) else None
    except (ValueError, TypeError, ArithmeticError):
        return None


def _convention(label, name):
    m = _DET.fullmatch(label)
    if not m:
        return None
    term = (m[1] or m[2]).replace('E', 'I')
    for v in ('λ', 'x', 't'):
        if term in (name + '-' + v + 'I', name + '-' + v + '*I'):
            return v, True
        if term in (v + 'I-' + name, v + '*I-' + name):
            return v, False
    return None


def _conflict(raw, facts, expected, prefix=''):
    parts = [s.strip() for s in _plain(raw).split('=')]
    if not 2 <= len(parts) <= 12:
        return None
    label = re.sub(r'\s+', '', parts[0])
    nums = [_number(part) for part in parts]
    # Even if only the tail of a chain is a simple rational equality,
    # compare both adjacent operands. An omitted left side stays unknown.
    for x, y in zip(nums, nums[1:]):
        if x is not None and y is not None and x != y:
            return '数值等式'
    if (match := _COEFF.fullmatch(label)) and _unambiguous(prefix, facts):
        sub = next(x for x in match.groups() if x)
        index = ord(sub) - ord('₀') if '₀' <= sub <= '₄' else int(sub)
        if index < len(expected) and any(x is not None and x != expected[-1 - index] for x in nums[1:]):
            return '常数项' if not index else f'{index} 次项的系数'
    order = _convention(label, facts['矩阵名'])
    if not order:
        return None
    var, reversed_order = order
    sign = -1 if reversed_order != facts['矩阵在前'] and (len(expected) - 1) % 2 else 1
    for body in parts[1:]:
        if var not in body or len(body) > 360 or set(re.findall('[λxt]', body)) != {var}:
            continue
        try:
            poly = _expand(body, var)
        except (ValueError, TypeError, ArithmeticError, SyntaxError, RecursionError, sp.PolynomialError):
            continue
        if poly.all_coeffs() != [sign * c for c in expected]:
            return '行列式展开式'
    return None


def _unambiguous(text, facts):
    # A derivation may first compute the opposite determinant, then flip the
    # sign. An unqualified c_i may refer to either polynomial in that case.
    if re.search(r'按降幂编号|从最高次(?:开始)?编号|下标.{0,6}(?:降序|降幂)', text):
        return False
    if len(facts['降幂系数']) % 2:
        return True
    compact = re.sub(r'\s+', '', _plain(text)).replace('E', 'I')
    for m in _DET.finditer(compact):
        order = _convention(m[0], facts['矩阵名'])
        if order and order[1] != facts['矩阵在前']:
            return False
    return True


def review_reply(question, previous, reply):
    """Recompute from the selected student's questions; the reply is untrusted."""
    from .tutor_math import calculation
    trail = previous if isinstance(previous, list) else [previous] if previous else []
    work = calculation(question, trail)
    if not work:
        return {'kind': 'unsupported'}
    ref = work.reference()
    correction = reviewed_steps(ref, reply)
    # A missing contradiction is not evidence that the full answer is correct.
    return {
        'kind': 'review',
        'scope': 'eigen' if work.eigen_check else 'polynomial' if work.coefficients else
                 'normal' if work.operation == 'normal' else 'fit' if work.fit_check else
                 'qr' if work.qr or work.qr_trial else 'calculation',
        'source': work.source,
        'correction': correction,
        'title': work.title,
        'answer': work.answer,
        'reason': work.reason,
    }


def reviewed_steps(reference, text):
    """If a checkable contradiction is found, rebuild the explanation from site data."""
    if reference and '部分取值核对' in reference:
        from .tutor_partial import review_partial
        return review_partial(reference, text)
    if reference and '方程组代回' in reference:
        from .tutor_system_trial import review_system
        return review_system(reference, text)
    if reference and '学生的QR分解' in reference:
        from .tutor_qr_trial import review_trial
        return review_trial(reference, text)
    if reference and '正交化复算' in reference:
        from .tutor_qr_review import review_qr
        return review_qr(reference, text)
    if reference and '特征值核对' in reference:
        from .tutor_eigen_review import review_eigen
        return review_eigen(reference, text)
    if reference and '最小二乘核对' in reference:
        from .tutor_fit_review import review_fit
        return review_fit(reference, text)
    if not reference or not (facts := reference.get('多项式核对')):
        return None
    expected = [sp.Rational(k) for k in facts['降幂系数']]
    for raw, start in _expressions(text):
        mismatch = _conflict(raw, facts, expected, text[:start])
        if not mismatch:
            continue
        note = f'云端讲解中的{mismatch}与本题验算不一致。下面按原题重新计算。'
        steps = [note]
        for i, (why, formula) in enumerate(zip(facts['步骤说明'], reference['步骤']), 1):
            steps.append(f'**第 {i} 步**  {why}\n\\[{formula}\\]')
        steps.append('按幂次从高到低合并各项。\n\\[' + reference['结果'] + r'\]')
        result = '\n\n'.join(steps)
        if len(result) > 2400:
            return note + '\n\n' + reference['复核'] + '\n\\[' + reference['结果'] + r'\]'
        return result
    return None
