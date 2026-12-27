"""Read short Euclidean answers against task labels, without supplying a value."""
import re

from .variant_reading import FormatIssue


_TASKS = {'inner_product', 'projection_line', 'projection_plane', 'least_squares'}
_EQ = r'(?:=|为|是|等于|[:：])'
_PAIR = r'(?:u *(?:和|与|、|及) *v|v *(?:和|与|、|及) *u|两(?:个)?向量)'
_LINE = r'(?:b在(?:直线)?(?:span\(u\)|u)(?:上)?的?)?(?:正交)?投影(?:向量)?p?'
_PLANE = r'(?:b在A的?列空间(?:上)?的?)?(?:正交)?投影(?:向量)?p?'
_PROJECT = r'(?:proj|\\operatorname\{proj\})_(?:\{u\}|u)(?:b|\(b\))'
_SQUARE = r'(?:x̂|\\hat(?:\{x\}|x)|最小二乘解(?:向量)?(?:x|x̂|\\hat(?:\{x\}|x))?)'
_INNER = r'(?:' + _PAIR + r'的?)?(?:内积|点积|点乘|数量积)s?'
_CLAIM = re.compile(
    r'[,;；。]? ?(?:所以|故|因此|从而|∴|⇒|=>)? ?(?:' + _PAIR + r')? ?(不?)(?:相互|互相)?(?:正交|垂直)$'
)
_NE = re.compile(r'\s*(?:≠|!=|\\neq?|不等于)\s*0$')
_HINT = '内积等于零才正交。你写出的内积和后面的判断不一致，请检查这两处。'


def keep_product(text, spec):
    if not spec or spec.get('task') not in _TASKS:
        return text
    # Do this before the general notation pass merges \cdot and \times.
    return re.sub(r'(?<=[uvb])\s*\\cdot(?![a-zA-Z])\s*(?=[uvb](?![a-zA-Z]))', '·', text)


def _dot(cell):
    """Return a pair only for a complete scalar dot product, never a cross product."""
    s = re.sub(r'\s+', '', cell)
    match = re.fullmatch(r'([uvb])(?:\.T\*?|[·⋅])([uvb])', s)
    if match:
        return match[1], match[2]
    for start, end in (('(', ')'), ('⟨','⟩'), ('<','>'), (r'\langle',r'\rangle')):
        if s.startswith(start) and s.endswith(end):
            inner = s[len(start):-len(end)]
            if re.fullmatch('[uvb],[uvb]', inner):
                return inner[0], inner[2]
    return None


def _alias(task, label):
    s = re.sub(r'\s+', '', label)
    if task == 'inner_product':
        return _dot(s) in (('u','v'), ('v','u')) or bool(re.fullmatch(_INNER, s))
    if task == 'projection_line':
        return bool(re.fullmatch(_LINE + '|' + _PROJECT, s))
    if task == 'projection_plane':
        return bool(re.fullmatch(_PLANE, s))
    return bool(re.fullmatch(_SQUARE, s))


def _inner_claim(text):
    """Validate an optional conclusion against the student's own number."""
    from .math_input import _number
    from .engine import parse_value

    if not re.search(r'正交|垂直|≠|!=|\\ne|不等于', text):
        return text
    # A single space keeps split digits separate and bounds suffix matching.
    text = re.sub(r'\s+', ' ', text)
    claim = _CLAIM.search(text)
    prefix = text[:claim.start()].rstrip() if claim else text
    ne = _NE.search(prefix)
    if not claim and not ne:
        return text
    base = prefix[:ne.start()].rstrip() if ne else prefix
    # Neither an isolated assertion nor an unknown label identifies the answer.
    last = re.split(_EQ, base)[-1].strip()
    if not _number(last):
        return text
    zero = parse_value(last) == 0
    if (ne and zero) or (claim and bool(claim[1]) == zero):
        raise FormatIssue(_HINT)
    return base


def _scaled(text):
    """Fold a numeric coefficient into the submitted coordinates, never the givens."""
    from .math_input import _number, compact_matrix
    from .engine import parse_value

    if len(text) > 400 or not any(ch in text for ch in ',;； \t'):
        return text
    # Only consider an explicit number, parenthesized number or a product sign.
    match = re.fullmatch(
        r'(?P<k>[+-]?(?:[0-9.]+(?:/[0-9.]+)?|\([0-9.()+*/ \-]{1,70}\)))\s*'
        r'(?P<times>\*)?\s*(?P<coords>[\[(].*[\])](?:\.T)?)', text, re.S)
    if not match:
        return text
    k = match['k']
    from .projection_forms import grouped
    if not grouped(k):
        raise FormatIssue('系数里的加减要一起放进括号，再乘整个列向量。')
    if ('/' in k and not k.endswith(')') and not match['times']) or not _number(k):
        return text
    column = compact_matrix(match['coords'], 'column')
    if not column and re.fullmatch(r'\[\s*\[[-+.,0-9/*()\]\[ \t]+\]\s*\]', match['coords']):
        column = match['coords']
    if not column:
        return text
    try:
        value, coefficient = parse_value(column), parse_value(k)
    except ValueError:
        return text
    if getattr(value, 'cols', 0) != 1 or value.rows < 2:
        return text
    values = [str(x * coefficient) for x in value]
    return '[[' + '],['.join(values) + ']]'


def read_result(spec, text, *, final=True):
    """Map only complete task aliases. Extra math stays for equality checks."""
    if not spec or (task := spec.get('task')) not in _TASKS:
        return text
    if task == 'inner_product':
        text = _inner_claim(text)
    goal = spec['target']
    head = re.split(_EQ, text, maxsplit=1)
    if len(head) == 2 and (_alias(task, head[0]) or head[0].strip() == goal):
        text = goal + '=' + head[1].strip()
    elif len(head) == 1 and _alias(task, head[0]):
        return goal
    if task == 'least_squares':
        if len(head) == 2 and _alias(task, head[0]) and not head[0].strip().endswith('x'):
            text = re.sub(r'^x\s*=\s*(?=x\s*=)', '', text)
    cells = [cell.strip() for cell in text.split('=')]
    if len(cells) > 2 and cells[0] == goal and _alias(task, cells[1]):
        # A repeated definition adds no numeric claim. All other terms stay.
        cells.pop(1)
    if len(cells) == 2 and cells[0] == goal and _alias(task, cells[1]):
        return goal
    if len(cells) >= 2 and cells[0] != goal and _alias(task, cells[-1]):
        cells[-1] = goal
    if task == 'inner_product' and len(cells) <= 2:
        from .math_input import compact_matrix
        candidate = cells[0] if len(cells) == 1 or cells[-1] == goal else (
            cells[-1] if cells[0] == goal else ''
        )
        if re.search(r'[,;；]', candidate) and compact_matrix(candidate, 'column'):
            raise FormatIssue('点积是一个数。若写的是每项乘积，请把各项相加，填写最后的数值。')
    if task != 'inner_product':
        cells = [_scaled(cell) for cell in cells]
    if task in ('projection_line', 'projection_plane'):
        from .projection_forms import expand
        cells = expand(spec, cells, final=final)
    return '='.join(cells)


def dot_expansion(spec, text):
    """Recognize the full coordinate-by-coordinate expansion in a practice step."""
    from .engine import parse_value
    if not spec or spec.get('task') != 'inner_product' or not re.fullmatch(r'[0-9 .()+*\-]{1,100}', text):
        return False
    terms = re.split(r'(?<=[0-9)])(?=[+-])', text.replace(' ', ''))
    u, v = spec['matrices']['u'], spec['matrices']['v']
    if len(terms) != len(u) or re.search(r'\d\s+\d', text):
        return False
    try:
        return all(parse_value(term) == a[0]*b[0] for term, a, b in zip(terms, u, v))
    except ValueError:
        return False


def _product(cell, context):
    pair = _dot(cell)
    if not pair or any(name not in context for name in pair):
        raise ValueError
    return context[pair[0]].dot(context[pair[1]])


def checkpoint_value(spec, term, context):
    """Use only named givens in practice. Never treat a formula as a submitted number."""
    from .engine import parse_value

    task = spec.get('task')
    if task not in _TASKS:
        return parse_value(term, context)
    if task in ('inner_product', 'projection_line') and _dot(term):
        return _product(term, context)
    if task == 'projection_line' and term.endswith(('u', 'b')):
        from .projection_forms import combination
        if (result := combination(term, context, True)) is not None:
            return result
        scale = term[:-1].strip().removesuffix('*').strip()
        fraction = re.sub(r'\s+', '', scale)
        match = re.fullmatch(r'\(([^()]+)\)/\(([^()]+)\)', fraction)
        if not match and fraction.startswith('((') and fraction.endswith('))'):
            match = re.fullmatch(r'\(([^()]+)\)/\(([^()]+)\)', fraction[1:-1])
        if match:
            num, den = (_product(part, context) for part in match.groups())
            if den == 0:
                raise ValueError
            return (num / den) * context[term[-1]]
    if task in ('projection_plane', 'least_squares'):
        compact = re.sub(r'\s+', '', term)
        if re.fullmatch(r'A\.T\*?[Ab]', compact):
            return context['A'].T * context[compact[-1]]
        from .normal_equations import fit_formula
        if formula := fit_formula(compact):
            a, b = context['A'], context['b']
            x = (a.T * a).inv() * a.T * b
            return a*x if formula == 'projection_plane' else x
    return parse_value(term, context)
