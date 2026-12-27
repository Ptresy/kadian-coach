"""Check student equations by row space, independently of the final answer."""
from dataclasses import dataclass, field
import re

import sympy as sp

from .engine import parse_value
from .math_input import compact_matrix
from .tutor_equations import Side


@dataclass
class Trail:
    """Only independent, explicitly numeric relations count as process evidence."""
    basis: list = field(default_factory=list)
    lines: list = field(default_factory=list)
    repeated: list = field(default_factory=list)
    picks: list = field(default_factory=list)
    needed: int = 0

    def with_choices(self, given):
        if not self.picks:
            return given
        return given.col_join(sp.Matrix([p.row(given.cols - 1) for p in self.picks]))

    def add(self, index, matrix, needed):
        if not needed:
            return
        self.needed = needed
        before = len(self.basis)
        for row in matrix.tolist():
            if len(self.basis) < needed and sp.Matrix([*self.basis, row]).rank() > len(self.basis):
                self.basis.append(row)
        (self.lines if len(self.basis) > before else self.repeated).append(index + 1)

    def summary(self):
        if not self.basis:
            return None
        return {'independent':len(self.basis), 'needed':self.needed, 'lines':self.lines, 'repeated':self.repeated}


def read_rows(text, width, target, allow_single=False):
    """Use a single coordinate convention per block, and no implicit free choices."""
    if target not in ('x','c','v') or not 2 <= width <= 4 or len(text) > 500:
        return None
    env = re.fullmatch(r'\\begin\{(cases|aligned)\}(.+)\\end\{\1\}', text, re.S)
    if env:
        text = re.sub(r'&\s*=', '=', env[2])
    text = text.replace(r'\\', ';').replace('·', '*')
    text = re.sub(r'([xcv])(?:_\{([1-4])\}|_([1-4]))', lambda m: m[1]+(m[2] or m[3]), text)
    if re.search(target + r'[1-4]', text):
        if re.search(r'[a-zA-Z]', re.sub(target + r'[1-4]', '', text)):
            return None
        text = text.replace(target, 'x')
        names = tuple(f'x{i+1}' for i in range(width))
    elif target == 'x' and re.search(r'[yzw]', text):
        names = tuple('xyzw'[:width])
    else:
        return None
    lines = re.split(r'[,;；]\s*|\r?\n+', text.strip())
    if not 1 <= len(lines) <= 4 or any(s.count('=') != 1 for s in lines):
        return None
    if re.search(r'/\s*[\d.]+\s*[xyzw]', text):
        return None
    rows = []
    for line in lines:
        left, right = line.split('=')
        if (not allow_single and len(lines) == 1 and left.strip() in names
                and not re.search('[xyzw]', right)):
            return None
        values = Side(left, names).read().plus(Side(right, names).read(), -1).entries
        if not any(values[:-1]):
            return None
        rows.append([*values[:-1], -values[-1]])
    aug = sp.Matrix(rows)
    return aug[:, :-1], aug[:, -1]


def _given(spec):
    a = sp.Matrix(spec['matrices']['A'])
    if spec['mode'] == 'solution':
        return a, sp.Matrix(spec['matrices']['b'])
    if spec['mode'] == 'eigenvector':
        a = a - spec['parameters']['eigenvalue'] * sp.eye(a.rows)
    return a, sp.zeros(a.rows,1)


def _literal(text, column=False):
    raw = compact_matrix(text, 'column' if column else '')
    if raw is None and text.startswith('[[') and text.endswith(']]'):
        raw = text
    if not raw:
        return None
    value = parse_value(raw)
    return value if isinstance(value, sp.MatrixBase) else None


def _matrix_pair(text, target, width):
    """Numeric block equations, without accepting a row vector as a column."""
    if text.count('=') != 1:
        return None
    left, right = (part.strip() for part in text.split('='))
    for lhs, rhs in ((left,right), (right,left)):
        match = re.fullmatch(r'([\[(].+[\])])\s*[*·]?\s*' + target, lhs, re.S)
        if not match:
            continue
        a = _literal(match[1])
        if a is None or a.cols != width or not 1 <= a.rows <= 4:
            return None
        b = sp.zeros(a.rows, 1) if rhs == '0' else _literal(rhs, True)
        if b is not None and b.shape == (a.rows,1):
            return a,b
    return None


def check_relation(spec, text, trail, index, *, allow_single=False):
    mode, target = spec.get('mode'), spec['target']
    if (mode not in ('solution', 'nonzero-null', 'eigenvector') or target not in ('x','v','c')
            or not 1 <= len(text) <= 500 or '=' not in text):
        return None
    text = re.sub(r'^(?:原方程组?|方程组|(?:消元|代入|整理|化简|回代)(?:后得?|可?得))\s*(?:为|是|[:：])?\s*', '', text)
    if target not in text and not (target == 'x' and re.search('[yzw]', text)):
        return None
    if text.count('=') == 1:
        left, right = re.sub(r'\s+', '', text).split('=')
        for lhs,rhs in ((left,right), (right,left)):
            if lhs not in ('A'+target, 'A*'+target):
                continue
            if (mode=='solution' and rhs=='b') or (mode=='nonzero-null' and rhs=='0'):
                return True, '这与题目给出的方程一致，还需写出符合要求的向量。'
            if mode=='eigenvector' and re.fullmatch(r'(?:-?[0-9]{1,4}\*?|[-+]?)v',rhs) and not re.search(r'\d\s+\d',text):
                scale = rhs[:-1].rstrip('*')
                value = (-1 if scale=='-' else 1) if scale in ('','-','+') else int(scale)
                if value != spec['parameters']['eigenvalue']:
                    return False, '非零特征向量满足 Av=λv。右边 v 的倍数与题目指定的特征值不一致。'
                return True, '特征向量的关系式正确。仍需给出对应的非零向量。'
    width = len(spec['matrices']['A'][0])
    pair = _matrix_pair(text, target, width) or read_rows(text, width, target, allow_single)
    if pair is None:
        return None
    matrix, vector = pair
    a,b = _given(spec)
    rank = a.rank()
    if rank != a.row_join(b).rank() or any(not any(row) for row in matrix.tolist()):
        return None
    # Compare all constraints together. For nonunique solutions, a compatible
    # extra condition is not a consequence; it may be a choice of parameter.
    given = a.row_join(b)
    combined = given.col_join(matrix.row_join(vector))
    if combined.rank() != rank:
        if trail.picks:
            restricted = trail.with_choices(given)
            extra = restricted.col_join(matrix.row_join(vector))
            if extra.rank() == restricted.rank():
                return True, '按前面选定的分量可以推出这条关系。它只对本次选取成立，不额外计入原方程。'
            if extra[:, :-1].rank() < extra.rank():
                return False, '这条关系与前面选定的分量不能同时满足题设。请检查回代时的符号。'
        if combined[:, :-1].rank() == combined.rank():
            if (mode in ('eigenvector','nonzero-null') and combined.rank() == width
                    and not any(combined[:, -1])):
                return False, '这条关系和题设方程合在一起只剩零向量，题目要求非零向量。请检查移项时的符号。'
            return None
        description = '原方程组'
        if mode == 'eigenvector':
            description = '题目要求的特征向量关系式'
        elif mode == 'nonzero-null':
            description = '原齐次方程组'
        return False, f'这组关系和{description}不能同时成立。请检查消元时等号两边是否同步变化，特别留意负号。'
    trail.add(index, matrix, rank)
    if matrix.rank() == rank:
        return True, '这组关系与题设方程同解。'
    return True, '这条关系可以从题设方程推出。'
