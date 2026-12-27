"""On-demand, read-only explanations of the same exact calculations used by chat."""

import sympy as sp

from .tutor_inputs import read_task
from .tutor_fit_inputs import ACTIONS, FIT, TRIALS, fit_input
from .tutor_math import checked, tex
from .tutor_vectors import actions, operands, vector_input
from .tutor_geometry import picture


def _factor(value):
    return r'\left(' + tex(value) + r'\right)' if value < 0 else tex(value)


def _details(task, result):
    a = task.a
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
                f'行列编号之和为 {i + j + 2}，余子式前的符号因子为 {sign}。',
                'action': ('-' if sign == -1 else '')
                + _factor(factor)
                + r'\cdot'
                + tex(minor).replace('pmatrix', 'vmatrix')
                + '='
                + tex(term),
            }
        if total != a.det():
            raise ValueError
    elif result.operation == 'trace':
        yield {
            'caption': '从左上到右下，取主对角线。',
            'action': '+'.join(_factor(a[i, i]) for i in range(a.rows)) + '=' + result.answer,
        }
    elif result.operation == 'spectrum':
        yield {'caption': '令特征多项式为零，按重数取根。', 'action': result.steps[0]}


def _choose_matrix(task, question):
    a = task.a
    actions = ['秩', '行最简形', '转置', '零空间', '施密特正交化', '标准正交基', 'QR 分解', '转置乘自身', '自身乘转置']
    if a.rows == a.cols:
        actions = ['行列式', '逆矩阵', *actions, '迹', '特征值', '特征多项式', '特征方程',
                   '特征向量', '相似对角化', '平方', '立方']
    return {
        'kind': 'matrix',
        'source': task.label + '=' + tex(a),
        'label': task.label,
        'entries': [[str(cell) for cell in row] for row in a.tolist()],
        'rows': a.rows,
        'columns': a.cols,
        'actions': [name for name in actions if len(question) + len(name) + 2 <= 800],
    }


def _operands(named):
    return [
        {
            'label': label,
            'entries': [[str(x) for x in row] for row in value.tolist()],
            'rows': value.rows,
            'columns': value.cols,
        }
        for label, value in named
    ]


def _choose_pair(task, question):
    a, b = task.a, task.b
    choices = []
    if a.shape == b.shape:
        choices.extend(['A+B', 'A−B', 'B−A'])
    if a.cols == b.rows:
        choices.append('AB')
    if b.cols == a.rows:
        choices.append('BA')
    return {
        'kind': 'pair',
        'operands': _operands([('A', a), ('B', b)]),
        'compatible': bool(choices),
        'actions': [name for name in choices if len(question) + len(name) + 2 <= 800],
    }


def walkthrough(question: str, previous: str | list[str] | None = None):
    unavailable = {'kind': 'unsupported'}
    trail = previous if isinstance(previous, list) else [previous] if previous else []
    task = read_task(question, trail)
    if not task:
        return unavailable
    if task.operation == 'fit_data':
        return {
            'kind': 'fit',
            'input': fit_input(task),
            'source': ['A=' + tex(task.a), 'b=' + tex(task.b)],
            'operands': _operands([('A', task.a), ('b', task.b)]),
            'actions': list(ACTIONS.values()),
        }
    if task.operation == 'pair':
        return _choose_pair(task, question)
    if task.operation == 'given':
        return _choose_matrix(task, question)
    if task.operation == 'vectors':
        source = vector_input(task)
        return {
            'kind': 'vectors',
            'input': source,
            'operands': [{'label': name, 'values': [str(x) for x in col]} for name, col in operands(task)],
            'actions': actions(task, 800 - len(source)),
        }
    frames = []
    fitting = task.operation in FIT and task.operation != 'normal' and task.operation not in TRIALS
    split = task.a.cols if fitting or task.operation in ('system', 'inverse') else 0

    def record(matrix, action, caption, changed):
        if not action:
            caption = {
                'inverse': '在右侧拼接单位矩阵。接下来整行变换，两边一起算。',
                'system': '竖线左边是各未知数的系数，右边是常数项。',
                'nullspace': '右端全为零，只需化简系数矩阵。先找主元列，再确定自由变量。',
                'eigenspace': f'把 λ={task.eigenvalue} 代入 {task.label}−λI，主对角线分别减去该值。下面化简这个齐次方程组的系数矩阵。',
            }.get(task.operation, '从原矩阵开始，每次只做一次初等行变换。')
            if fitting:
                caption = '先列正规方程。竖线左侧是 A 各列两两的内积，右侧是每一列与 b 的内积。'
                action = r'A^{\mathsf T} A x=A^{\mathsf T}b'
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
    extra = {}
    if result.qr:
        extra['qr'] = result.qr
    if result.qr_trial:
        extra['qrTrial'] = result.qr_trial
    if result.equation_trial:
        extra['equationTrial'] = result.equation_trial
    if result.partial_trial:
        extra['partialTrial'] = result.partial_trial
    if task.operation in ('system','check_system','partial_system') and not task.fit_pair:
        from .tutor_partial import editor
        if form := editor(task):
            extra['system'] = form
    if task.fit_pair:
        extra['fit'] = {'input': fit_input(task), 'operation': task.operation}
        option = {
            'system': 'check_x', 'normal': 'check_fit', 'least_squares':'check_fit',
            'column_projection': 'check_projection', 'fit_residual':'check_residual',
            'fit_distance': 'check_residual', 'fit_error': 'check_residual',
        }.get(task.operation, task.operation)
        if option in TRIALS:
            symbol = {'check_projection':'p', 'check_residual':'r'}.get(option, 'x')
            extra['vector'] = {
                'matrix': fit_input(task), 'label': 'A', 'symbol': symbol,
                'order': task.a.cols if symbol == 'x' else task.a.rows,
                'value': None, 'entries': list(map(str, task.trial)), 'comparison': [],
                'fit': option, 'direction': task.sign_convention,
            }
    if result.vector_task:
        extra['geometry'] = {
            'input': vector_input(task),
            'names': list(task.names),
            'reverse': task.reverse,
            'operation': task.operation,
        }
        if plot := picture(task):
            extra['geometry']['picture'] = plot
    if result.issue:
        extra['issue'] = True
    if result.targets or task.operation in ('candidate', 'eigenvectors', 'eigenspace'):
        rows = [' '.join(str(x) for x in row) for row in task.a.tolist()]
        source = task.label + '=[' + ';'.join(rows) + ']'
        if result.targets:
            extra['eigen'] = {'matrix': source, 'values': list(result.targets)}
        if task.operation in ('candidate', 'eigenvectors', 'eigenspace'):
            # Only the original data & the student's own vector are editable.
            # Never seed a trial with a computed basis or an inferred value.
            checking = task.operation == 'candidate'
            extra['vector'] = {
                'matrix': source,
                'label': task.label,
                'order': task.a.rows,
                'value': str(task.eigenvalue) if task.eigenvalue is not None else None,
                'symbol': task.names[0] if checking else 'v',
                'entries': [str(x) for x in task.b] if checking else [],
                'comparison': [list(pair) for pair in result.comparison],
            }
    return {
        **extra,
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
