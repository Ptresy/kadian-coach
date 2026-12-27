"""Cross-check explicit numeric claims about a verified Euclidean answer.

Only compare a complete literal with a known quantity. A condition, an
unfinished calculation or a different convention for the residual does not
establish a contradictory value. Never return modified model text to a user.
"""

from fractions import Fraction
import re

_NUMBER = r'[+-]?(?:\d{1,24}(?:\.\d{1,24})?|\d{1,24}/\d{1,24})'
_VECTOR = rf'\({_NUMBER}(?:,{_NUMBER}){{1,5}}\)(?:ᵀ|\^T)?'
_DIRECTION = r'(?:u|a(?:[₁₂₃₄]|_?[1-4]))'
_RESIDUAL = (
    rf'(?:{_DIRECTION}[·ᵀ]r|r[·ᵀ]{_DIRECTION}|Aᵀr|r[·ᵀ]r|残差平方和|'
    r'‖(?:r|b-p|p-b|b-Ax|Ax-b)‖²|残差r|r)'
)
_CLAIM = re.compile(
    r'(?<![a-zA-Z0-9_+*/^·ᵀ=-])'
    r'(?P<name>[uv]ᵀ[uv]|[uv]·[uv]|点积|内积|[Au]ᵀ\(b-p\)|b-p|p-b|残差|p|'
    rf'Aᵀ\((?:b-Ax|Ax-b)\)|b-Ax|Ax-b|Ax|x|(?P<residual>{_RESIDUAL}))'
    r'(?P<operator>不等于|不为|不是|≠|=|为|是|等于)'
    rf'(?P<value>零向量|零|{_VECTOR}|{_NUMBER}'
    rf'|A[*·]?(?P<coeff>{_VECTOR})|(?P<scale>(?:[+-]?\({_NUMBER}\)|{_NUMBER})[*·]?|[+-]?)u)'
    r'(?=$|[。，,！；;、:：!]|[.](?!\d))'
)
_ORTHOGONAL = re.compile(
    r'(?:u[与和]v|v[与和]u|两(?:个)?向量)(?:是)?(?P<negative>不)?(?:相互|互相)?(?:正交|垂直)(?:的)?(?=$|[。，,！；;!.])'
)
_CONDITION = re.compile(r'如果|假如|假设|若|当|例如|比如|举例|改成|反例|试试|设想|是否|只有|除非|新(?:的)?残差')
_OTHER_DOT = re.compile(r'^(?:u·v|v·u|vᵀu|点积|内积)$')


def _conditional(text, start):
    clause = re.split(r'[。，；;！!]', text[:start])[-1]
    return _CONDITION.search(clause) is not None


def _residual_target(name, facts):
    """Derive just the named literal. Keep distances distinct from their squares."""
    residual = facts.get('b−p')
    if not isinstance(residual, list):
        return None
    if name in ('r', '残差r'):
        return residual
    if name.startswith('‖') or name in ('残差平方和', 'rᵀr', 'r·r'):
        if 'Ax' in name and 'x' not in facts:
            return None
        return sum(Fraction(t)**2 for t in residual)
    dots = facts.get('Aᵀ(b−p)')
    if name == 'Aᵀr':
        return dots
    direction = name[2:] if name.startswith('r') else name[:-2]
    if direction == 'u':
        return facts.get('uᵀ(b−p)')
    i = int(direction[-1].translate(str.maketrans('₁₂₃₄', '1234')))
    return dots[i-1] if isinstance(dots, list) and 1 <= i <= len(dots) else None


def _agrees(match, facts):
    name, literal = match['name'], match['value']
    if 'x' in facts:
        name = {'Ax':'p', 'b-Ax':'b-p', 'Ax-b':'p-b', 'Aᵀ(b-Ax)':'Aᵀ(b-p)',
                'Aᵀ(Ax-b)':'Aᵀ(b-p)'}.get(name, name)
    if _OTHER_DOT.fullmatch(name):
        name = 'uᵀv'
    key = 'b−p' if name in ('b-p', 'p-b', '残差') else name.replace('-', '−')
    if match['coeff'] is not None or match['scale'] is not None:
        if name != 'p':
            return None
        if match['coeff'] is not None:
            key, literal = 'p 对 A 的列系数', match['coeff']
        else:
            key = 'p 对 u 的系数'
            scale = match['scale'].rstrip('*·')
            sign = -1 if scale.startswith('-') else 1
            raw = scale[1:] if scale.startswith(('+', '-')) else scale
            try:
                literal = str(sign * Fraction(raw.strip('()') or '1'))
            except (ValueError, ZeroDivisionError):
                return False
    if match['residual']:
        values = _residual_target(name, facts)
        if name == 'r' and not literal.startswith('('):
            # The bare scalar r may stand for rank or a free parameter.
            return None
        if name in ('r', '残差r'):
            name = '残差'
    else:
        values = facts.get(key)
    if values is None:
        return None
    column = isinstance(values, list)
    expected = [Fraction(x) for x in (values if column else [values])]
    if name == 'p-b':
        expected = [-x for x in expected]
    try:
        if literal.startswith('('):
            observed = [Fraction(x) for x in literal[1:literal.index(')')].split(',')]
            if name == '残差':
                # Both conventions occur. Only reject a value impossible in either.
                if observed == [-x for x in expected]:
                    return None
        else:
            number = Fraction(0) if literal.startswith('零') else Fraction(literal)
            if column and number:
                return False if name in ('p', 'x') else None
            observed = [number] * len(expected)
    except (ValueError, ZeroDivisionError):
        return False
    negated = match['operator'] in ('不等于', '不为', '不是', '≠')
    return (observed == expected) != negated


def screen(facts, text):
    """Return a string for further conflict checks, or None on a contradiction."""
    s = re.sub(r'\s+', ' ', text)
    s = re.sub(r'(?<!\d) | (?!\d)', '', s)
    s = s.translate(str.maketrans('（）＝−－，⋅∥', '()=--,·‖'))
    s = re.sub(r'\^(?:\{T\}|T)', 'ᵀ', s)
    s = re.sub(r'\^(?:\{2\}|2(?!\d))', '²', s.replace('||', '‖'))
    s = re.sub(r'[<〈⟨]([uv]),([uv])[>〉⟩]', r'\1·\2', s)
    if residual := facts.get('b−p'):
        from .fit_statements import grounded
        zero = not any(Fraction(t) for t in residual)
        s = grounded(s, zero, least_squares='x' in facts)
        if s is None:
            return None
    if 'uᵀv' in facts:
        perpendicular = Fraction(facts['uᵀv']) == 0
        for match in _ORTHOGONAL.finditer(s):
            if not _conditional(s, match.start()) and bool(match['negative']) == perpendicular:
                return None
    spans = []
    for match in _CLAIM.finditer(s):
        agrees = _agrees(match, facts)
        if agrees is None:
            continue
        if (match['residual'] or match['name']=='残差') and not agrees:
            # A new point in a counterexample or a self-check is not the
            # student's submitted point, even when separated by a comma.
            prefix = re.split(r'[。；;！!]', s[:match.start()])[-1]
            if _CONDITION.search(prefix) or re.search(r'(?:改变|换成|尝试|另一个|新的?$)', prefix):
                continue
        if not agrees and not _conditional(s, match.start()):
            return None
        spans.append(match.span())
    # A true "不等于零" must not trip the generic verdict filter.
    for start, end in reversed(spans):
        s = s[:start] + '已核对' + s[end:]
    return s
