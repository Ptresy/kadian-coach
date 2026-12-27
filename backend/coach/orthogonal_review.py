"""Cross-check explicit numeric claims about a verified Euclidean answer.

Only compare a complete literal with a known quantity. A condition, an
unfinished calculation or a different convention for the residual does not
establish a contradictory value. Never return modified model text to a user.
"""

from fractions import Fraction
import re

_NUMBER = r'[+-]?(?:\d{1,24}(?:\.\d{1,24})?|\d{1,24}/\d{1,24})'
_VECTOR = rf'\({_NUMBER}(?:,{_NUMBER}){{1,5}}\)(?:ᵀ|\^T)?'
_CLAIM = re.compile(
    r'(?<![a-zA-Z0-9_+*/^·ᵀ=-])'
    r'(?P<name>[uv]ᵀ[uv]|[uv]·[uv]|点积|内积|[Au]ᵀ\(b-p\)|b-p|p-b|残差|p)'
    r'(?P<operator>不等于|不为|不是|≠|=|为|是|等于)'
    rf'(?P<value>零向量|零|{_VECTOR}|{_NUMBER})'
    r'(?=$|[。，,！；;、:：!]|[.](?!\d))'
)
_ORTHOGONAL = re.compile(
    r'(?:u[与和]v|v[与和]u|两(?:个)?向量)(?P<negative>不)?(?:相互|互相)?(?:正交|垂直)(?=$|[。，,！；;!.])'
)
_CONDITION = re.compile(r'如果|假如|假设|若|当|例如|比如|举例|改成|反例|试试|设想|是否')
_OTHER_DOT = re.compile(r'^(?:u·v|v·u|vᵀu|点积|内积)$')


def _conditional(text, start):
    clause = re.split(r'[。，；;！!]', text[:start])[-1]
    return _CONDITION.search(clause) is not None


def _agrees(match, facts):
    name, literal = match['name'], match['value']
    if _OTHER_DOT.fullmatch(name):
        name = 'uᵀv'
    key = 'b−p' if name in ('b-p', 'p-b', '残差') else name.replace('-', '−')
    if key not in facts:
        return None
    values = facts[key]
    column = isinstance(values, list)
    expected = [Fraction(x) for x in (values if column else [values])]
    if name == 'p-b':
        expected = [-x for x in expected]
    try:
        if literal.startswith('('):
            if name == '残差':
                return None  # conventions r=b-p and r=p-b both occur
            observed = [Fraction(x) for x in literal[1:literal.index(')')].split(',')]
        else:
            number = Fraction(0) if literal.startswith('零') else Fraction(literal)
            if column and number:
                return None
            observed = [number] * len(expected)
    except (ValueError, ZeroDivisionError):
        return False
    negated = match['operator'] in ('不等于', '不为', '不是', '≠')
    return (observed == expected) != negated


def screen(facts, text):
    """Return a string for further conflict checks, or None on a contradiction."""
    s = re.sub(r'\s+', ' ', text)
    s = re.sub(r'(?<!\d) | (?!\d)', '', s)
    s = s.translate(str.maketrans('（）＝−－，⋅', '()=--,·'))
    s = re.sub(r'\^(?:\{T\}|T)', 'ᵀ', s)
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
        if not agrees and not _conditional(s, match.start()):
            return None
        spans.append(match.span())
    # A true "不等于零" must not trip the generic verdict filter.
    for start, end in reversed(spans):
        s = s[:start] + '已核对' + s[end:]
    return s
