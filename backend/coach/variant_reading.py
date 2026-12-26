"""Structure of independent answers, derived from the question alone.

The number of basis vectors is deliberately unknown here. It is part of what the
student must determine. A preview never computes a rank or validates a solution.
"""

from dataclasses import dataclass


class FormatIssue(ValueError):
    """A learner-facing format correction that contains no answer data."""


@dataclass(frozen=True)
class Reading:
    expression: str
    display: str
    layout: str

    def preview(self):
        return {'reading': self.display, 'layout': self.layout}


def expected_shape(exercise, spec):
    kind = exercise['kind']
    if kind in ('det', 'rank'):
        return ()
    if kind in ('product', 'row'):
        a = exercise['matrices']['A']
        b = exercise['matrices'].get('B', a)
        return len(a), len(b[0])
    if not spec:
        return None
    mode, task = spec['mode'], spec.get('task')
    matrices = spec['matrices']
    a = matrices.get('A')
    if mode == 'spectrum':
        # Either a single row or a single column. Count is checked separately.
        return None
    if mode == 'basis':
        column_space = spec['parameters']['space'] == 'column'
        return (len(a) if column_space else len(a[0])), None
    if mode == 'diagonalizer':
        return len(a), len(a)
    if mode in ('solution', 'nonzero-null', 'eigenvector', 'least-squares'):
        return len(a[0]), 1
    if task in ('quadratic_matrix2', 'quadratic_matrix3'):
        order = 2 if task.endswith('2') else 3
        return order, order
    if task == 'quadratic_congruence':
        return len(matrices['P'][0]), len(matrices['P'][0])
    if task in ('projection_plane', 'projection_line'):
        return len(matrices['b']), 1
    if task == 'combination_reconstruct':
        return len(a), 1
    if task in ('system_inconsistent', 'leading_minors'):
        return 1, 2
    if task in ('inertia_semidefinite', 'inertia_indefinite'):
        return 1, 3
    if task == 'characteristic_coefficients':
        return 1, len(a) + 1
    if task in {
        'det_sparse', 'det_rows', 'det_scale', 'det_inverse_product', 'null_dimension',
        'independence_det', 'independence_rank', 'basis_dimension', 'inner_product',
        'defective_dimension', 'quadratic_value', 'positive_flag',
    }:
        return ()
    return None


def layout(shape):
    return f'{shape[0]} 行 × {shape[1]} 列' if shape else '一个数'


def size_check(exercise, spec, value):
    need = expected_shape(exercise, spec)
    actual = getattr(value, 'shape', ())
    if need is None or actual == need:
        return
    if need == (1, 1) and not actual:
        return
    if not need:
        raise FormatIssue(f'本题只需一个数，当前写成了 {layout(actual)}。请核对题意。')
    if need[1] is None:
        if actual and actual[0] == need[0]:
            return
        raise FormatIssue(f'每个基向量要有 {need[0]} 个分量，并且每个向量占一列。当前读到 {layout(actual)}。')
    if need[1] == 1:
        tip = '可以从上到下按顺序写，用逗号隔开。'
    elif need[0] == 1:
        tip = '请按题目顺序写成一行。'
    else:
        tip = '矩阵内用空格分列，用分号或回车分行。'
    raise FormatIssue(f'本题需要 {layout(need)}，当前读到 {layout(actual)}。{tip}')
