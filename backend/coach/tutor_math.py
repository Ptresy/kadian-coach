"""Exact linear algebra for the small, explicit data in a free question.

Use bounded rational inputs only. Each result includes its givens and a
calculation or a check that is independent of model output.
"""

from dataclasses import replace

import sympy as sp

from .tutor_inputs import Task, read_task
from .tutor_geometry import geometry
from .tutor_vectors import GEOMETRY
from .tutor_characteristic import characteristic
from .tutor_operations import matrix_operation
from .tutor_spaces import at_eigenvalue, eigenspaces, kernel
from .tutor_work import Work, affine_solution, reduce_rows, tex
from .tutor_fit_inputs import FIT, TRIALS
from .tutor_fit_check import check_trial
from .tutor_fit import fit


def _solution(task, record=None):
    a, b = task.a, task.b
    if b.shape != (a.rows, 1):
        return None
    aug = a.row_join(b)
    r, pivots, actions = reduce_rows(aug, a.cols, record)
    source = 'A=' + tex(a) + r',\quad b=' + tex(b) + r',\quad (' + ','.join(task.names) + ')'
    steps = (*actions, tex(r))
    bad = next((i for i in range(len(pivots), a.rows) if r[i, -1]), None)
    if bad is not None:
        if a.rank() >= aug.rank():
            return None
        return Work(
            'system',
            '方程组无解',
            source,
            '0=' + tex(r[bad, -1]),
            f'消元后第 {bad + 1} 行出现矛盾，系数矩阵和增广矩阵的秩不同，因此无解。',
            steps,
        )
    result, free = affine_solution(a, b, r, pivots)
    entries = [name + '=' + tex(value) for name, value in zip(task.names, result)]
    answer = (
        (r'\begin{aligned}' + r'\\'.join(entries) + r'\end{aligned}')
        if len(entries) > 2
        else r',\quad '.join(entries)
    )
    if free:
        title = '方程组有无穷多解'
        why = f'有 {len(free)} 个自由变量，参数可以取任意实数。代回每个原方程，等式都成立。'
    else:
        title = '方程组有唯一解'
        why = f'每个未知数都有主元，解已逐行代回全部 {a.rows} 个方程。'
    return Work('system', title, source, answer, why, steps)


def _roots(a):
    # Factor only over the rationals. Do not run a general root finder.
    t = sp.Symbol('t')
    poly = sp.Poly(a.charpoly(t).as_expr(), t)
    factors = poly.factor_list()[1]
    roots = []
    for p, k in factors:
        coefs = p.all_coeffs()
        if p.degree() == 1:
            x, y = coefs
            roots.extend([-y / x] * k)
        elif p.degree() == 2:
            x, y, z = coefs
            disc = sp.sqrt(y * y - 4 * x * z)
            roots.extend([(-y + disc) / (2 * x), (-y - disc) / (2 * x)] * k)
        else:
            return None
    if (
        len(roots) != a.rows
        or sp.expand(sum(roots) - a.trace()) != 0
        or sp.expand(sp.prod(roots) - a.det()) != 0
    ):
        return None
    expression = tex(poly.as_expr().subs(t, sp.Symbol('lambda')))
    return expression, roots


def evaluate(task: Task, record=None):
    a, op = task.a, task.operation
    if op in GEOMETRY:
        return None if op == 'vectors' else geometry(task)
    source = task.label[0] + '=' + tex(a)
    if op == 'check_qr':
        from .tutor_qr_trial import check_trial as check_qr_trial
        return check_qr_trial(task)
    if op in ('qr', 'orthogonalize', 'orthonormal', 'qr_q', 'qr_r'):
        from .tutor_qr import decompose
        return decompose(task)
    if op == 'nullspace':
        return kernel(task, record)
    if op == 'system':
        return _solution(task, record)
    if op == 'check_system':
        from .tutor_system_trial import verify_system
        return verify_system(task)
    if op == 'partial_system':
        from .tutor_partial import check_partial
        return check_partial(task)
    if op in TRIALS:
        return check_trial(task)
    if op in FIT:
        return fit(task, record)
    if op in ('combination', 'product', 'square', 'cube', 'ata', 'aat'):
        return matrix_operation(task, source)
    if op == 'transpose':
        return Work(op, '转置矩阵', source, tex(a.T), f'原来的每一行变成一列，得到 {a.cols} 行 {a.rows} 列。')
    if op in ('rank', 'rref'):
        r, pivots, actions = reduce_rows(a, a.cols, record)
        if r != a.rref()[0] or len(pivots) != a.rank():
            return None
        ans = tex(r) if op == 'rref' else str(len(pivots))
        return Work(
            op,
            '行最简形' if op == 'rref' else '矩阵的秩',
            source,
            ans,
            f'行化简后有 {len(pivots)} 个主元，秩为 {len(pivots)}。',
            (*actions, tex(r)),
        )
    if a.rows != a.cols:
        return None
    if op == 'eigenspace':
        return at_eigenvalue(task, record)
    if op == 'candidate':
        from .tutor_candidate import verify_vector
        return verify_vector(task)
    if op in ('characteristic', 'characteristic_equation'):
        return characteristic(task, source)
    if op == 'trace':
        return Work(op, '矩阵的迹', source, tex(a.trace()), '把主对角线上的元素相加。')
    if op == 'det':
        d = a.det()
        if a.rows == 2:
            left, right = a[0, 0] * a[1, 1], a[0, 1] * a[1, 0]
            if left - right != d:
                return None
            why = f'主对角线乘积为 {left}，副对角线乘积为 {right}。前者减去后者。'
        else:
            if a.berkowitz_det() != d:
                return None
            why = '已用两种行列式算法复核。可沿零元素较多的行或列展开。'
        return Work(op, '行列式', source, tex(d), why)
    if op == 'inverse':
        d = a.det()
        if not d:
            return Work(op, '逆矩阵不存在', source, r'\det(' + task.label + ')=0', '行列式为零，矩阵不可逆。')
        n = a.rows
        r, pivots, actions = reduce_rows(a.row_join(sp.eye(n)), n, record)
        inverse = r[:, n:]
        if r[:, :n] != sp.eye(n) or inverse * a != sp.eye(n) or a * inverse != sp.eye(n):
            return None
        return Work(
            op,
            '逆矩阵',
            source,
            tex(inverse),
            f'行列式为 {d}。原矩阵与结果按两种顺序相乘都得到单位矩阵。',
            actions,
        )
    if op in ('spectrum', 'eigenvectors', 'diagonalize'):
        checked = _roots(a)
        if not checked:
            return None
        polynomial, roots = checked
        if op != 'spectrum':
            return eigenspaces(task, polynomial, roots)
        tag = '包含非实根，按复数域列出。' if any(not x.is_real for x in roots) else ''
        return Work(
            op,
            '特征值与重数',
            source,
            r'\lambda:\ ' + r',\ '.join(tex(x) for x in roots),
            tag + '按代数重数列出。特征值之和等于迹，乘积等于行列式。',
            (r'\det(\lambda I-' + task.label + ')=' + polynomial,),
            targets=tuple(dict.fromkeys(str(x) for x in roots if x.is_Rational and abs(x.p) <= 10000 and x.q <= 10000)),
        )
    return None


def calculation(question, previous=()):
    task = read_task(question, previous)
    work = checked(task)
    if work and task.operation in ('spectrum', 'eigenspace', 'eigenvectors', 'candidate', 'diagonalize'):
        from .tutor_eigen_review import eigen_facts
        return replace(work, eigen_check=eigen_facts(task))
    return work


def checked(task, record=None):
    if not task:
        return None
    try:
        work = evaluate(task, record)
        if (
            not work
            or len(work.note()['detail']) > 360
            or len(work.source) > 500
            or sum(map(len, work.steps)) > 1300
        ):
            return None
        if task.carried:
            work = replace(work, carried=True)
        return work
    except (ValueError, TypeError, ArithmeticError, sp.matrices.exceptions.MatrixError, sp.PolynomialError):
        return None
