"""On-demand, read-only explanations of the same exact calculations used by chat."""

import sympy as sp

from .tutor_inputs import read_task
from .tutor_math import checked, tex


def _factor(value):
    return r'\left(' + tex(value) + r'\right)' if value < 0 else tex(value)


def _details(task, result):
    a, b = task.a, task.b
    if result.details:
        for caption, action in result.details:
            yield {'caption': caption, 'action': action}
        return
    if result.operation == 'det' and a.rows > 1:
        # Minimise the number of nonzero terms but still account for every column.
        i = min(range(a.rows), key=lambda k: sum(bool(x) for x in a.row(k)))
        total = sp.Integer(0)
        for j in range(a.cols):
            minor = a.minor_submatrix(i, j)
            sign = (-1) ** (i + j)
            factor = a[i, j]
            term = sign * factor * minor.det()
            total += term
            yield {
                'caption': f'沿第 {i + 1} 行展开。去掉第 {i + 1} 行和第 {j + 1} 列，'
                f'行列编号之和为 {i+j+2}，余子式前的符号因子为 {sign}。',
                'action': ('-' if sign == -1 else '')
                + _factor(factor)
                + r'\cdot'
                + tex(minor).replace('pmatrix', 'vmatrix')
                + '='
                + tex(term),
            }
        if total != a.det():
            raise ValueError
    elif result.operation == 'product' and a.cols == b.rows:
        for i in range(a.rows):
            for j in range(b.cols):
                products = [a[i, k] * b[k, j] for k in range(a.cols)]
                terms = [_factor(a[i, k]) + r'\cdot' + _factor(b[k, j]) for k in range(a.cols)]
                yield {
                    'caption': f'左边第 {i + 1} 行与右边第 {j + 1} 列对应相乘，再相加。',
                    'action': rf'c_{{{i + 1}{j + 1}}}=' + '+'.join(terms) + '=' + tex(sum(products)),
                }
    elif result.operation == 'trace':
        yield {
            'caption': '从左上到右下，取主对角线。',
            'action': '+'.join(_factor(a[i, i]) for i in range(a.rows)) + '=' + result.answer,
        }
    elif result.operation == 'spectrum':
        yield {'caption': '令特征多项式为零，按重数取根。', 'action': result.steps[0]}


def walkthrough(question: str, previous: str | None = None):
    unavailable = {'kind': 'unsupported'}
    task = read_task(question, [previous] if previous else [])
    if not task:
        return unavailable
    frames = []
    split = task.a.cols if task.operation in ('system', 'inverse') else 0

    def record(matrix, action, caption, changed):
        if not action:
            caption = {
                'inverse': '在右侧拼接单位矩阵。接下来整行变换，两边一起算。',
                'system': '竖线左边是各未知数的系数，右边是常数项。',
                'nullspace': '右端全为零，只需化简系数矩阵。先找主元列，再确定自由变量。',
            }.get(task.operation, '从原矩阵开始，每次只做一次初等行变换。')
        frames.append(
            {
                'rows': [[str(cell) for cell in row] for row in matrix.tolist()],
                'action': action,
                'caption': caption,
                'changed': list(changed),
            }
        )

    result = checked(task, record)
    if not result:
        return unavailable
    try:
        details = list(_details(task, result))
    except (ArithmeticError, TypeError, ValueError, sp.matrices.exceptions.MatrixError):
        return unavailable
    return {
        'kind': 'math',
        'title': result.title,
        'answer': result.answer,
        'source': result.source,
        'reason': result.reason,
        'carried': result.carried,
        'frames': frames,
        'split': split,
        'details': details,
    }
