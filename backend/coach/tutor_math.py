"""Exact linear algebra for the small, explicit data in a free question.

Use bounded rational inputs only. Each result includes its givens and a
calculation or a check that is independent of model output.
"""

from dataclasses import dataclass, replace

import sympy as sp

from .tutor_inputs import Task, read_task


def tex(value):
    if isinstance(value, sp.MatrixBase):
        return (
            r'\begin{pmatrix}'
            + r'\\'.join('&'.join(sp.latex(x) for x in row) for row in value.tolist())
            + r'\end{pmatrix}'
        )
    return sp.latex(value)


@dataclass(frozen=True)
class Work:
    operation: str
    title: str
    source: str
    answer: str
    reason: str
    steps: tuple[str, ...] = ()
    carried: bool = False

    def note(self):
        context = '沿用上一问的矩阵。' if self.carried else ''
        return {
            'state': 'ok',
            'line': 0,
            'title': self.title,
            'detail': context + r'\[' + self.answer + r'\]' + self.reason,
        }

    def reference(self):
        return {
            '项目': self.title,
            '按此计算': self.source,
            '结果': self.answer,
            '复核': self.reason,
            '步骤': list(self.steps),
            '沿用上一问': self.carried,
        }


def reduce_rows(matrix, columns, record=None):
    """Return RREF, pivot positions and elementary operations on the entire row."""
    r = matrix.copy()
    pivots, actions = [], []
    if record:
        record(r, '', '', ())
    for j in range(columns):
        top = len(pivots)
        k = next((i for i in range(top, r.rows) if r[i, j]), None)
        if k is None:
            continue
        if k != top:
            r.row_swap(k, top)
            actions.append(rf'R_{top + 1}\leftrightarrow R_{k + 1}')
            if record:
                record(r, actions[-1], f'交换第 {top + 1} 行与第 {k + 1} 行，选取非零主元。', (top, k))
        scale = r[top, j]
        if scale != 1:
            r[top, :] = r[top, :] / scale
            actions.append(rf'R_{top + 1}\leftarrow {tex(1 / scale)}R_{top + 1}')
            if record:
                record(r, actions[-1], f'第 {top + 1} 行每个数都除以 {scale}，让主元变成 1。', (top,))
        for i in range(r.rows):
            factor = r[i, j]
            if i == top or not factor:
                continue
            r[i, :] = r[i, :] - factor * r[top, :]
            sign = '-' if factor > 0 else '+'
            multiple = '' if abs(factor) == 1 else tex(abs(factor))
            actions.append(rf'R_{i + 1}\leftarrow R_{i + 1}{sign}{multiple}R_{top + 1}')
            if record:
                record(
                    r, actions[-1], f'用第 {top + 1} 行把第 {i + 1} 行第 {j + 1} 列的 {factor} 消成 0。', (i,)
                )
        pivots.append(j)
    return r, tuple(pivots), tuple(actions)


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
    free = [j for j in range(a.cols) if j not in pivots]
    result = sp.zeros(a.cols, 1)
    for i, j in enumerate(free, 1):
        result[j] = sp.Symbol(f't_{i}', real=True)
    for i, j in enumerate(pivots):
        result[j] = r[i, -1] - sum((r[i, k] * result[k] for k in free), sp.Integer(0))
    if a.rank() != len(pivots) or any(sp.expand(t) != 0 for t in a * result - b):
        return None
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
    a, b, op = task.a, task.b, task.operation
    source = task.label[0] + '=' + tex(a)
    if op == 'system':
        return _solution(task, record)
    if op == 'product':
        order = task.label if len(task.label) == 2 else 'AB'
        source += r',\quad ' + order[1] + '=' + tex(b)
        if a.cols != b.rows:
            return Work(
                op,
                '乘积未定义',
                source,
                rf'{a.cols}\ne {b.rows}',
                '按相乘顺序，左矩阵的列数与右矩阵的行数不相等。',
            )
        out = a * b
        check = sum((a[0, k] * b[k, 0] for k in range(a.cols)), sp.Integer(0))
        if check != out[0, 0]:
            return None
        return Work(
            op,
            '矩阵乘积 ' + order,
            source,
            tex(out),
            f'结果为 {a.rows} 行 {b.cols} 列。第一行与第一列做内积得到左上角的 {check}。',
        )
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
    if op == 'spectrum':
        checked = _roots(a)
        if not checked:
            return None
        polynomial, roots = checked
        tag = '包含非实根，按复数域列出。' if any(not x.is_real for x in roots) else ''
        return Work(
            op,
            '特征值与重数',
            source,
            r'\lambda:\ ' + r',\ '.join(tex(x) for x in roots),
            tag + '按代数重数列出。特征值之和等于迹，乘积等于行列式。',
            (r'\det(\lambda I-' + task.label + ')=' + polynomial,),
        )
    return None


def calculation(question, previous=()):
    return checked(read_task(question, previous))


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
