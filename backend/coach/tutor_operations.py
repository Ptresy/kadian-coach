"""Exact entry-wise combinations, small powers and transpose products."""

import sympy as sp

from .tutor_work import Work, tex


def _factor(x):
    return '(' + tex(x) + ')' if x < 0 else tex(x)


def _scale(x, symbol, first):
    sign = '-' if x < 0 else '' if first else '+'
    return sign + ('' if abs(x) == 1 else tex(abs(x))) + symbol


def _shape(a):
    return rf'{a.rows}\times {a.cols}'


def _dimensions(a, b):
    return _shape(a) + r'\ne ' + _shape(b)


def _combination(task, source):
    a, b = task.a, task.b
    left, right = task.label
    x, y = task.weights
    operation = _scale(x, left, True) + _scale(y, right, False)
    source += r',\quad ' + right + '=' + tex(b)
    if a.shape != b.shape:
        return Work(
            task.operation,
            '矩阵不能相加减',
            source,
            _dimensions(a, b),
            '矩阵加减要求行数和列数都对应相等。乘以常数不会改变矩阵的行列数。',
        )
    out = x * a + y * b
    details = []
    for i in range(a.rows):
        for j in range(a.cols):
            lhs = a[i, j] * x
            rhs = b[i, j] * y
            if out[i, j] != lhs + rhs:
                return None
            expr = (
                tex(x)
                + r'\cdot '
                + _factor(a[i, j])
                + ('+' if y >= 0 else '-')
                + tex(abs(y))
                + r'\cdot '
                + _factor(b[i, j])
            )
            details.append(
                (
                    f'取两个矩阵的第 {i + 1} 行第 {j + 1} 列，带上各自系数后相加。',
                    rf'c_{{{i + 1}{j + 1}}}=' + expr + '=' + tex(lhs + rhs),
                )
            )
    return Work(
        task.operation,
        '同型矩阵的线性组合',
        source,
        operation + '=' + tex(out),
        f'按同一位置计算，不做行乘列。结果仍为 {a.rows} 行 {a.cols} 列。',
        (operation,),
        details=tuple(details),
    )


def _multiply(a, b):
    """Check each entry independently of the matrix multiplication operation."""
    out = a * b
    steps = []
    for i in range(a.rows):
        for j in range(b.cols):
            pairs = [(a[i, k], b[k, j]) for k in range(a.cols)]
            total = sum((x * y for x, y in pairs), sp.Integer(0))
            if total != out[i, j]:
                raise ValueError
            terms = '+'.join(_factor(x) + r'\cdot ' + _factor(y) for x, y in pairs)
            steps.append(
                (
                    f'左边第 {i + 1} 行与右边第 {j + 1} 列对应相乘，再相加。',
                    rf'c_{{{i + 1}{j + 1}}}=' + terms + '=' + tex(total),
                )
            )
    return out, steps


def matrix_operation(task, source):
    op, a, b, name = task.operation, task.a, task.b, task.label
    if op == 'combination':
        return _combination(task, source)
    if op == 'product':
        order = name if len(name) == 2 else 'AB'
        source += r',\quad ' + order[1] + '=' + tex(b)
        if a.cols != b.rows:
            return Work(
                op,
                '乘积未定义',
                source,
                rf'{a.cols}\ne {b.rows}',
                '按相乘顺序，左矩阵的列数与右矩阵的行数不相等。',
            )
        out, details = _multiply(a, b)
        reason = f'结果为 {a.rows} 行 {b.cols} 列。第一行与第一列做内积得到左上角的 {out[0, 0]}。'
        return Work(op, '矩阵乘积 ' + order, source, tex(out), reason, details=tuple(details))
    if op in ('square', 'cube'):
        if not a.is_square:
            return Work(
                op, '矩阵幂未定义', source, rf'{a.cols}\ne {a.rows}', '该矩阵的列数不等于行数，不能和自己相乘。'
            )
        power = 2 if op == 'square' else 3
        square, details = _multiply(a, a)
        out = square
        steps = [name + '^2=' + tex(square)]
        if power == 3:
            out, details = _multiply(square, a)
            details.insert(0, ('先把原矩阵与自身相乘得到平方，再用平方乘原矩阵。', steps[0]))
        if out != a**power:
            return None
        label = '平方' if power == 2 else '立方'
        return Work(
            op,
            '矩阵的' + label,
            source,
            name + '^' + str(power) + '=' + tex(out),
            '矩阵的' + label + '要按行与列相乘。每个位置的乘积之和都已复核。',
            tuple(steps),
            details=tuple(details),
        )
    if op in ('ata', 'aat'):
        first = op == 'ata'
        left, right = (a.T, a) if first else (a, a.T)
        order = name + '^T' + name if first else name + name + '^T'
        out, details = _multiply(left, right)
        if out.T != out or any(v < 0 for v in out.diagonal()):
            return None
        kind = '列' if first else '行'
        reason = f'这是原矩阵各{kind}的两两内积，结果是 {out.rows} 阶对称矩阵。对角线是每一{kind}的长度平方。'
        return Work(
            op,
            '转置乘积',
            source,
            order + '=' + tex(out),
            reason,
            (name + '^T=' + tex(a.T),),
            details=tuple(details),
        )
    return None
