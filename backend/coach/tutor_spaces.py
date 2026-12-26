"""Small exact nullspaces and eigenspaces for the optional study calculator."""

from collections import Counter

import sympy as sp

from .tutor_work import Work, reduce_rows, tex


def _basis(a, record=None):
    """One vector per free variable. Recheck both inclusion and dimension."""
    r, pivots, actions = reduce_rows(a, a.cols, record)
    if r != a.rref()[0] or len(pivots) != a.rank():
        raise ValueError
    free = [i for i in range(a.cols) if i not in pivots]
    columns = sp.zeros(a.cols, len(free))
    for j, column in enumerate(free):
        columns[column, j] = 1
        for i, pivot in enumerate(pivots):
            columns[pivot, j] = -r[i, column]
    if columns.rank() != len(free) or any(a * columns):
        raise ValueError
    return r, free, columns, actions


def _vector(v):
    return '(' + ','.join(tex(x) for x in v) + ')^{T}'


def _lines(lines):
    if len(lines) == 1:
        return lines[0].replace('&=', '=')
    return r'\begin{aligned}' + r'\\'.join(lines) + r'\end{aligned}'


def kernel(task, record=None):
    a = task.a
    source = task.label + '=' + tex(a)
    r, free, columns, actions = _basis(a, record)
    steps = (*actions, tex(r))
    if not free:
        return Work(
            task.operation,
            '齐次方程组只有零解',
            source,
            r'x=0,\quad \ker ' + task.label + r'=\{0\}',
            f'每一列都有主元，秩等于未知数个数 {a.cols}。零空间的维数为 0，基是空集，零向量不能作基向量。',
            steps,
            details=(('没有自由变量。令右端为零，所有主元变量都只能取零。', 'x=0'),),
        )
    names = [f'x_{j + 1}' for j in free]
    coefficients = [f't_{i + 1}' for i in range(len(free))]
    vectors = [f'v_{i + 1}' for i in range(len(free))]
    equations = []
    details = [
        (
            '没有主元的列对应自由变量。给每个自由变量一个独立的参数。',
            r',\quad '.join(x + '=' + t for x, t in zip(names, coefficients)),
        )
    ]
    for j, name in enumerate(vectors):
        vector = _vector(columns[:, j])
        equations.append(name + '&=' + vector)
        details.append(
            (
                f'令第 {free[j] + 1} 个未知数为 1，其余自由变量取 0，回代求出主元变量。',
                name + '=' + vector + r',\quad ' + task.label + name + '=0',
            )
        )
    answer = 'x&=' + '+'.join(t + v for t, v in zip(coefficients, vectors))
    details.append(
        (
            '这些向量的自由分量组成单位阵，所以线性无关。向量个数等于未知数个数减去秩，已经张成全部解。',
            rf'\dim\ker {task.label}={a.cols}-{a.rank()}={len(free)}',
        )
    )
    return Work(
        task.operation,
        '基础解系与通解',
        source,
        _lines([*equations, answer]),
        f'共 {len(free)} 个基向量，分别代入都得到零向量。各参数独立取任意实数，基的选法不唯一。',
        steps,
        details=tuple(details),
    )


def at_eigenvalue(task, record=None):
    """Solve only the requested eigenspace, even when other roots are unknown."""
    a, value = task.a, task.eigenvalue
    n = a.rows
    shifted = a - value * sp.eye(n)
    r, free, columns, actions = _basis(shifted, record)
    # The order of this rational root needs neither a full factorization nor
    # approximations of any other eigenvalues.
    t = sp.Symbol('t')
    p, count = sp.Poly(a.charpoly(t).as_expr(), t, domain=sp.QQ), 0
    factor = sp.Poly(t - value, t, domain=sp.QQ)
    while p.eval(value) == 0:
        count += 1
        p = p.exquo(factor)
    if bool(count) != bool(free) or len(free) > count or a * columns != value * columns:
        raise ValueError
    name = task.label
    source = name + '=' + tex(a)
    at = r'\lambda=' + tex(value)
    equation = '(' + name + r'-\lambda I)x=0'
    rank = r'\operatorname{rank}(' + name + r'-\lambda I)=' + str(n - len(free))
    steps = (at + r',\quad ' + equation, tex(shifted), *actions, tex(r), rank)
    if not free:
        det = shifted.det()
        if not det:
            raise ValueError
        check = r'\det(' + name + r'-\lambda I)=' + tex(det) + r'\ne 0'
        return Work(
            task.operation,
            '指定值不是特征值',
            source,
            at + r',\quad x=0',
            f'代入 {value} 后矩阵满秩，齐次方程只有零解。零向量不能作特征向量，请核对题目给的数。',
            (*steps, check),
            details=(('每一列都有主元，没有自由变量。', rank), ('再用非零行列式核对。', check)),
        )
    dim = len(free)
    basis = [_vector(columns[:, i]) for i in range(dim)]
    answer = _lines([at] + [rf'v_{{{i + 1}}}&=' + v for i, v in enumerate(basis)])
    names = '、'.join(f'x{i + 1}' for i in free)
    multiplicity = _lines(
        [
            r'p(t)&=\left(' + tex(t - value) + r'\right)^{' + str(count) + '}q(t)',
            'q(t)&=' + tex(p.as_expr()),
            'q(' + tex(value) + ')&=' + tex(p.eval(value)) + r'\ne 0',
        ]
    )
    details = [
        (f'自由变量为 {names}。阶数减去秩，得到特征空间维数。', rank + rf',\quad {n}-{n - dim}={dim}'),
        ('依次把一个自由变量取 1，其余自由变量取 0，由主元行解出一组基。', answer),
        (
            f'从特征多项式 p(t) 中提出 {count} 个相同的一次因子。剩下的商在 {value} 处非零，所以代数重数是 {count}。',
            multiplicity,
        ),
    ]
    for i in range(dim):
        vector = 'v_{' + str(i + 1) + '}'
        details.append(
            (
                '代回原矩阵，检查向量非零并满足特征方程。',
                name + vector + '=' + _vector(a * columns[:, i]) + r'=\lambda ' + vector,
            )
        )
    reason = f'{value} 的代数重数为 {count}，几何重数为 {dim}。' + (
        '这个方向的任意非零倍数都可以。' if dim == 1 else '基向量的任意非零线性组合都可以作特征向量。'
    )
    return Work(
        task.operation,
        '指定特征值的特征空间',
        source,
        answer,
        reason,
        (*steps, multiplicity),
        details=tuple(details),
    )


def _eigenspace(a, root):
    shifted = a - root * sp.eye(a.rows)
    if root.is_Rational:
        r, _, columns, _ = _basis(shifted)
        return columns, tex(r)
    # For a rational 2-by-2 matrix a nonrational root is simple, and
    # a nonzero off-diagonal entry gives a vector without radical elimination.
    if a.rows != 2 or not a[0, 1]:
        raise ValueError
    v = sp.Matrix([a[0, 1], root - a[0, 0]])
    if any(sp.expand(x) for x in shifted * v):
        raise ValueError
    return v, ''


def eigenspaces(task, polynomial, roots):
    a = task.a
    source = task.label + '=' + tex(a)
    poly = r'\det(\lambda I-' + task.label + ')=' + polynomial
    steps, details = [poly], [('先计算特征多项式。每个根的重数是它的代数重数。', poly)]
    rows, vectors, diagonal, repeated = [], [], [], []
    complex_roots = any(not x.is_real for x in roots)
    for root, count in Counter(roots).items():
        columns, reduced = _eigenspace(a, root)
        if not 1 <= columns.cols <= count:
            raise ValueError
        if count > 1:
            repeated.append(f'λ={root} 的代数重数为 {count}，几何重数为 {columns.cols}。')
        vectors.extend(columns[:, i] for i in range(columns.cols))
        diagonal.extend([root] * columns.cols)
        label = r'\lambda=' + tex(root)
        matrix = '(' + task.label + r'-\lambda I)x=0'
        how = f'代数重数 {count}。'
        if reduced:
            how += '解对应齐次方程，下面给出系数矩阵的行最简形。'
            formula = label + r',\quad ' + task.label + r'-\lambda I\longrightarrow ' + reduced
        else:
            how += '取第一行的两个系数，交换位置后将第二个变号，再代回两行。'
            formula = label + r',\quad ' + matrix
        details.append((how, formula))
        basis = [_vector(columns[:, i]) for i in range(columns.cols)]
        rows.extend([label + r':\quad ' + basis[0], *basis[1:]])
        details.append(
            (
                f'得到 {columns.cols} 个线性无关的基向量，几何重数是 {columns.cols}。每个都满足原特征方程。',
                _lines([label, *basis]),
            )
        )
        steps.append(formula)
    p = sp.Matrix.hstack(*vectors)
    d = sp.diag(*diagonal)
    if any(sp.expand(x) for x in a * p - p * d):
        raise ValueError
    if complex_roots or any(not x.is_Rational for x in roots):
        if p.shape != (2, 2) or sp.expand(p.det()).is_zero is not False:
            raise ValueError
    elif p.rank() != len(vectors):
        raise ValueError
    complete = len(vectors) == a.rows
    domain = '复数域' if complex_roots else '实数域'
    conclusion = (
        f'有 {a.rows} 个线性无关的特征向量，可在{domain}上对角化。'
        if complete
        else f'最多选出 {len(vectors)} 个线性无关的特征向量，少于阶数 {a.rows}，不能对角化。'
    )
    if complex_roots:
        conclusion += '含非实根，不能在实数域上对角化。'
    title = '特征值与特征空间的基'
    answer = _lines(rows)
    reason = '同一特征值下，基向量的任意非零线性组合也是特征向量。' + conclusion
    if task.operation == 'diagonalize':
        title = '相似对角化' if complete else '不能对角化'
        reason = conclusion
        if complete:
            answer = _lines(['P&=' + tex(p), 'D&=' + tex(d)])
            reason += '按列配对，已验证 P 可逆且 ' + task.label + 'P=PD。'
            details.append(
                (
                    '按特征向量的列顺序放入特征值，验证等式。',
                    task.label + r'P=PD,\quad P^{-1}' + task.label + 'P=D',
                )
            )
    return Work(
        task.operation, title, source, answer, ''.join(repeated) + reason, tuple(steps), details=tuple(details)
    )
