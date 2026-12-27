"""Exact Gram–Schmidt on the original columns of a small rational matrix.

Keep the directions integral and the squared norms rational. No OCR, student
or provider text is sent to a symbolic parser. Square roots are typeset only.
"""
from dataclasses import dataclass
from math import gcd, isqrt, lcm

import sympy as sp

from .tutor_work import Work, tex


def _primitive(v):
    denominator = lcm(*(int(x.q) for x in v))
    scaled = [int(x * denominator) for x in v]
    return sp.Matrix(scaled) / gcd(*scaled)


@dataclass(frozen=True)
class Factors:
    u: sp.Matrix  # columns are pairwise orthogonal, in discovery order
    squares: tuple
    products: sp.Matrix  # U^T A
    pivots: tuple
    residuals: tuple

    def normalized(self):
        return _matrix(self.u, lambda i, j: self.squares[j])

    def upper(self):
        return _matrix(self.products, lambda i, j: self.squares[i])


def factor(a):
    if not 1 <= a.rows <= 4 or not 1 <= a.cols <= 4 or any(x.is_Rational is not True for x in a):
        raise ValueError('expected a small rational matrix')
    columns, squares, pivots, residuals = [], [], [], []
    for j in range(a.cols):
        column = a[:,j]
        v = column.copy()
        for u, square in zip(columns, squares):
            v -= (u.dot(column) / square) * u
        residuals.append(v)
        if not any(v):
            continue
        direction = _primitive(v)
        columns.append(direction)
        squares.append(direction.dot(direction))
        pivots.append(j)
    u = sp.Matrix.hstack(*columns) if columns else sp.zeros(a.rows,0)
    products = u.T * a
    # With D=diag(norms), Q=U D^-1 and R=D^-1 U^T A. Verify both
    # identities without floating point, root simplification or a matrix inverse.
    rebuilt = sp.zeros(*a.shape)
    for i, (j, square) in enumerate(zip(pivots, squares)):
        if square <= 0 or products[i,j] <= 0 or any(products[i,:j]):
            raise ValueError('invalid pivot')
        rebuilt += u[:,i] * products[i,:] / square
    if u.T * u != sp.diag(*squares) or rebuilt != a:
        raise ValueError('orthogonality or reconstruction failed')
    return Factors(u, tuple(squares), products, tuple(pivots), tuple(residuals))


def _root(square):
    k = isqrt(int(square))
    return str(k) if k*k == square else r'\sqrt{' + str(square) + '}'


def _entry(value, square):
    if not value:
        return '0'
    k = isqrt(int(square))
    if k*k == square:
        return tex(value / k)
    # Pull the sign outside a fraction and prefer sqrt(n) to n/sqrt(n).
    sign = '-' if value < 0 else ''
    if abs(value) == square:
        return sign + _root(square)
    return sign + r'\frac{' + str(abs(value.p)) + '}{' + (
        str(value.q) if value.q != 1 else '') + _root(square) + '}'


def _matrix(data, square):
    rows = ['&'.join(_entry(data[i,j], square(i,j)) for j in range(data.cols)) for i in range(data.rows)]
    return r'\begin{pmatrix}' + r'\\'.join(rows) + r'\end{pmatrix}'


def _column(v):
    return '(' + ','.join(tex(x) for x in v) + r')^{\mathsf T}'


def _total(directions):
    output = ''
    for i, x in enumerate(directions):
        if x:
            output += ('-' if x > 0 else '+') + (tex(abs(x)) if abs(x) != 1 else '') + f'u_{i+1}'
    return output


def _guide(a, f, label):
    rank = len(f.pivots)
    steps, columns = [], []
    used = 0
    letter = label.lower()
    for j, v in enumerate(f.residuals):
        k = j+1
        seq = len(steps)
        coefficients = [f.products[i,j] / f.squares[i] for i in range(used)]
        parts = _total(coefficients)
        action = f'w_{k}={letter}_{k}' + parts + '=' + _column(v)
        if not used:
            caption = f'第 {k} 列，先取原向量。'
        elif not parts:
            caption = f'第 {k} 列与已有方向都正交，各个投影都是零。'
        else:
            caption = f'第 {k} 列，减去沿已有方向的投影。每个系数都要除以该方向的长度平方。'
            coeff = []
            for i, x in enumerate(coefficients):
                fraction = ''
                if f.products[i,j].q == 1 and f.squares[i] != 1 and x.q == 1:
                    fraction = r'\frac{' + str(f.products[i,j]) + '}{' + str(f.squares[i]) + '}='
                coeff.append(r'\frac{' + f'u_{i+1}^T {letter}_{k}' + '}{' +
                             f'u_{i+1}^T u_{i+1}' + '}=' + fraction + tex(x))
            steps.append((caption, r',\quad '.join(coeff)))
            caption = '用刚才算出的系数减去投影。'
        if not any(v):
            columns.append({'start':seq, 'direction':0})
            caption += ('原列是零向量。' if not any(a[:,j]) else '这一列能由前面的列表示。')
            caption += '没有新方向，跳过这列，不能除以零。'
            steps.append((caption,action))
            continue
        steps.append((caption,action))
        used += 1
        columns.append({'start':seq, 'direction':used})
        u, square = f.u[:,used-1], f.squares[used-1]
        norm = _root(square)
        scaled = '' if norm=='1' else r'\frac{1}{' + norm + '}'
        caption = '保留方向，除以长度得到单位列。' if u==v else '先沿同一方向缩放成最简整数列，再除以它的长度。'
        steps.append((caption, f'u_{used}=' + _column(u) + r',\quad ' +
                      f'q_{used}=' + scaled + f'u_{used}'))
    if rank:
        steps.append(('核对每两列的内积。非对角项都是 0。单位化后，每列与自己的内积是 1。',
                      r'U^TU=' + tex(sp.diag(*f.squares)) + r',\quad Q^TQ=I_{' + str(rank) + '}'))
        steps.append(('把原矩阵的每一列投到单位列上，系数按行放进 R，再乘回去检查。',
                      'R=Q^T' + label + r',\quad QR=' + label))
    return steps,columns


def dependencies(a, label):
    """Only original column identities. A zero residual need not mean equality."""
    facts = []
    for j in range(a.cols):
        column = a[:, j]
        if not any(column):
            facts.append(f'第 {j+1} 列全为零')
            continue
        for i in range(j):
            old = a[:,i]
            if not any(old):
                continue
            k = next(k for k,x in enumerate(old) if x)
            scale = column[k] / old[k]
            if column == old * scale:
                name = label.lower()
                facts.append(f'{name}_{j+1}=({scale})×{name}_{i+1}，' +
                             ('两列相等' if scale==1 else '两列成比例但不相等'))
                break
    return facts


def decompose(task):
    a, op, label = task.a, task.operation, task.label
    f = factor(a)
    rank = len(f.pivots)
    title = {'qr':'紧凑 QR 分解', 'orthogonalize':'施密特正交化', 'orthonormal':'列空间的标准正交基',
             'qr_q':'QR 中的 Q', 'qr_r':'QR 中的 R'}[op]
    skipped = [j+1 for j in range(a.cols) if j not in f.pivots]
    steps,columns = _guide(a,f,label)
    actual = []
    if not rank:
        answer = r'\operatorname{rank}(' + label + r')=0,\quad \mathcal{B}=\varnothing'
        reason = '各列都是零向量。列空间只有零向量，基为空。不能把零向量单位化。'
        if op.startswith('qr'):
            reason += f'按秩取紧凑分解时，Q 有 {a.rows} 行 0 列，R 有 0 行 {a.cols} 列，乘积是原零矩阵。'
    else:
        if op=='orthogonalize':
            actual.append('U=' + tex(f.u))
            reason = 'U 的列是列空间的一组正交基，长度不一定是 1。各列可分别乘非零常数。'
        elif op in ('orthonormal', 'qr_q'):
            actual.append('Q=' + f.normalized())
            reason = 'Q 的列是列空间的一组标准正交基。它们两两垂直，每列的长度是 1。'
        else:
            if op=='qr':
                actual.append('Q=' + f.normalized())
            actual.append('R=' + f.upper())
            reason = (f'Q 是 {a.rows}×{rank}，R 是 {rank}×{a.cols}。'
                      '已核对 Q 的列标准正交，且 QR 等于原矩阵。')
        if skipped:
            reason += '第 ' + '、'.join(map(str,skipped)) + ' 列未增加新方向。'
            if op in ('qr','qr_r'):
                reason += 'R 保留所有原列对应的系数。'
        answer = actual[0] if len(actual)==1 else r'\begin{gathered}' + r'\\[4pt]'.join(actual) + r'\end{gathered}'
        if len(answer) + len(reason) > 308:
            # Compact, still numerical form. Each normalized column is u_i/d_i.
            diagonal = r'D=\operatorname{diag}(' + ','.join(map(_root,f.squares)) + ')'
            formulas = ['U='+tex(f.u)]
            if op!='orthogonalize':
                formulas.extend([diagonal,'Q=UD^{-1}' + (r',\quad R=Q^T'+label if op in ('qr','qr_r') else '')])
            answer = r'\begin{gathered}' + r'\\'.join(formulas) + r'\end{gathered}'
    if max([len(item) for item in actual]+[0])>590:
        return None
    return Work(op, title, label+'='+tex(a), answer, reason,
                tuple(formula for _,formula in steps), details=tuple(steps),
                qr={'rank':rank, 'columns':columns, 'factors':actual, 'skipped':skipped},
                qr_data={'原矩阵': [[str(x) for x in row] for row in a.tolist()],
                         '原列关系': dependencies(a,label)})
