"""Small exact characteristic polynomials with a coefficient-by-coefficient derivation."""

from itertools import combinations
import sympy as sp

from .tutor_work import Work, tex


def _term(x):
    return r'\left(' + tex(x) + r'\right)' if x < 0 else tex(x)


def _power_name(degree):
    return '常数项' if degree == 0 else f'{degree} 次项'


def characteristic(task, source):
    a, n = task.a, task.a.rows
    variable = sp.Symbol('lambda' if task.indeterminate == 'λ' else task.indeterminate)
    arg = tex(variable)
    label = task.label
    direction = -1 if task.reverse and n % 2 else 1
    inside = label + '-' + arg + ' I' if task.reverse else arg + ' I-' + label
    determinant = r'\det(' + inside + ')'
    # Compute signed sums of principal minors, independently of charpoly().
    coefficients = [sp.Integer(direction)]
    details = []
    for size in range(1, n + 1):
        sets = list(combinations(range(n), size))
        values = [a.extract(indices, indices).det() for indices in sets]
        sign = direction * (-1) ** size
        total = sign * sum(values)
        coefficients.append(total)
        name = _power_name(n - size)
        if size == n:
            caption = '把变量取成 0。常数项由原矩阵的行列式和整体符号决定。'
        elif size == 1:
            caption = f'{name}取自矩阵的迹。先加主对角线，再看符号。'
        else:
            pairs = '、'.join(''.join(str(i + 1) for i in indices) for indices in sets)
            caption = f'{name}用到全部 {size} 阶主子式。行和列取相同的编号，依次是 {pairs}。'
        summands = '+'.join(_term(v) for v in values)
        action = ('-' if sign == -1 else '') + r'\left(' + summands + r'\right)=' + tex(total)
        details.append((caption, 'c_{' + str(n - size) + '}=' + action))
    if coefficients != [direction * k for k in a.charpoly().all_coeffs()]:
        return None
    polynomial = sp.Poly.from_list(coefficients, variable).as_expr()
    expanded = tex(polynomial)
    equation = task.operation == 'characteristic_equation'
    answer = determinant + '=' + expanded + ('=0' if equation else '')
    lead = '−1' if direction < 0 else '1'
    initial = (a - variable * sp.eye(n)) if task.reverse else (variable * sp.eye(n) - a)
    display = determinant + '=' + tex(initial).replace('pmatrix', 'vmatrix')
    details.insert(
        0, (f'对角线上各取一次变量。最高次为 {n}，首项系数是 {lead}，以下用 c 的下标表示幂次。', display)
    )
    reason = '已将各阶主子式的和按符号组合，并独立核对全部系数。'
    if task.reverse:
        reason += '奇数阶，调换减法顺序要整体变号。' if n % 2 else '偶数阶，调换减法顺序不改变结果。'
    if equation:
        reason += '令特征多项式为零，根就是特征值。'
    return Work(
        task.operation,
        '特征方程' if equation else '特征多项式',
        source,
        answer,
        reason,
        tuple(act for _, act in details),
        details=tuple(details),
        coefficients=tuple(map(str, coefficients)),
        reverse=task.reverse,
    )
