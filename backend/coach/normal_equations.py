"""Check normal-equation steps independently of the student's final vector."""
import re

import sympy as sp

from .engine import parse_value
from .math_input import compact_matrix
from .tutor_equations import Side

_LHS = re.compile(r'(?:A\.T\*?A|\(A\.T\*?A\))\*?x')
_RHS = re.compile(r'A\.T\*?b')
_ZERO = re.compile(r'A\.T\*?\((?:A\*?x-b|b-A\*?x)\)')
_FORMULA = re.compile(
    r'(?P<project>A\*?)?\(A\.T\*?A\)(?:\*\*-1|\*\*\(-1\)|⁻¹)\*?(?:A\.T\*?b|\(A\.T\*?b\))'
)


def fit_formula(term):
    match = _FORMULA.fullmatch(re.sub(r'\s+', '', term))
    if match:
        return 'projection_plane' if match['project'] else 'least_squares'
    return None


def result_links(spec, entries):
    """An exact full-column-rank definition can name the target in a variant.

    Do not evaluate the definition or reveal its value in a preview. A separate
    numeric answer is required and all numerical links remain for checking.
    """
    if (not spec or spec.get('task') not in ('projection_plane', 'least_squares')
            or not 3 <= len(entries) <= 5 or entries[0] != spec['target']
            or fit_formula(entries[1]) != spec['task']):
        return entries
    a = sp.Matrix(spec['matrices']['A'])
    if a.rank() != a.cols:
        return entries
    return [entries[0], *entries[2:]]


def _literal(text, column=False):
    raw = compact_matrix(text, 'column' if column else '')
    if raw is None and text.startswith('[[') and text.endswith(']]'):
        raw = text
    if not raw:
        return None
    value = parse_value(raw)
    return value if isinstance(value, sp.MatrixBase) else None


def _block(left, right, gram, rhs):
    lhs = re.sub(r'\s+', '', left)
    if _LHS.fullmatch(lhs):
        matrix = gram
    else:
        match = re.fullmatch(r'([\[(].+[\])])\s*[*·]?\s*x', left, re.S)
        if not match:
            return None
        matrix = _literal(match[1])
    if matrix is None or matrix.shape != gram.shape:
        return None
    vector = rhs if _RHS.fullmatch(re.sub(r'\s+', '', right)) else _literal(right, True)
    if vector is not None and vector.shape == rhs.shape:
        return matrix, vector
    return None


def _rows(text, width):
    """Numeric coefficients only. Keep x1=... answer fields on their usual path."""
    if not re.search(r'x_?\{?[1-4]', text):
        return None
    env = re.fullmatch(r'\\begin\{(cases|aligned)\}(.+)\\end\{\1\}', text, re.S)
    if env:
        text = re.sub(r'&\s*=', '=', env[2])
    text = text.replace(r'\\', ';').replace('·', '*')
    text = re.sub(r'x_\{([1-4])\}|x_([1-4])', lambda m: 'x' + (m[1] or m[2]), text)
    lines = re.split(r'[,;；]\s*|\r?\n+', text.strip())
    if not 1 <= len(lines) <= 4 or any(s.count('=') != 1 for s in lines):
        return None
    if any(re.match(r'^\s*x[1-4]\s*=', s) or re.search(r'/\s*[\d.]+\s*x', s) for s in lines):
        return None
    names = tuple(f'x{i+1}' for i in range(width))
    rows = []
    for line in lines:
        left, right = line.split('=')
        fields = Side(left, names).read().plus(Side(right, names).read(), -1).entries
        if not any(fields[:-1]):
            return None
        rows.append([*fields[:-1], -fields[-1]])
    aug = sp.Matrix(rows)
    return aug[:, :-1], aug[:, -1]


def check_line(spec, text):
    if (spec.get('task') != 'least_squares' or not 1 <= len(text) <= 500
            or '=' not in text or 'x' not in text):
        return None
    text = re.sub(r'^(?:正规方程组?|法方程组?)\s*(?:为|是|[:：])?\s*', '', text)
    text = re.sub(r'x̂|\\hat(?:\{x\}|x)', 'x', text)
    if not re.search(r'A\.T|x_?\{?[1-4]|[\])]\s*[*·]?\s*x', text):
        return None
    a, b = (sp.Matrix(spec['matrices'][key]) for key in ('A', 'b'))
    gram, rhs = a.T*a, a.T*b
    block = None
    if text.count('=') == 1:
        left, right = (part.strip() for part in text.split('='))
        for term, endpoint in ((left, right), (right, left)):
            if not _ZERO.fullmatch(re.sub(r'\s+', '', term)):
                continue
            zero = sp.zeros(a.cols, 1) if endpoint == '0' else _literal(endpoint, True)
            if zero is None or zero.shape != rhs.shape:
                return None
            for index, entry in enumerate(zero, 1):
                if entry:
                    return False, (f'正规方程要求残差与每一列正交。你写的第 {index} 项非零，'
                                   f'请重新检查与 A 第 {index} 列的内积。')
            return True, '残差与每一列正交，这与正规方程等价。'
        block = _block(left, right, gram, rhs) or _block(right, left, gram, rhs)
    pair = block or _rows(text, a.cols)
    if pair is None:
        return None
    matrix, vector = pair
    # These exercises have independent columns. In a new rank-deficient task
    # choosing a particular minimizer need not be a consequence of every row.
    if a.rank() != a.cols or any(not any(row) for row in matrix.tolist()):
        return None
    normal = gram.row_join(rhs)
    for i, row in enumerate(matrix.row_join(vector).tolist()):
        if normal.col_join(sp.Matrix([row])).rank() > a.cols:
            position = f'第 {i+1} 行' if matrix.rows > 1 else '这条等式'
            column = next((j+1 for j in range(gram.rows) if matrix.row(i) == gram.row(j)), None)
            clue = (f'左侧系数对应 A 的第 {column} 列。请把这一列与 b 做内积，检查右端。'
                    if column else '请检查系数、符号以及等号右边是否同步变换。')
            return False, f'正规方程无法推出{position}。{clue}'
    if matrix.rank() == a.cols:
        return True, '这组方程与正规方程等价。'
    return True, '这条关系可以从正规方程推出。'
