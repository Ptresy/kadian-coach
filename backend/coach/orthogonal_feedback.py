"""Local Euclidean checks for feedback. Use only the givens and a written value."""

import re

import sympy as sp

from .engine import equal, normalize, parse_value
from .orthogonal_answers import _dot, checkpoint_value


def _column(v):
    return '(' + ','.join(map(str, v)) + ')ᵀ'


def _products(a, b):
    return [x*y for x, y in zip(a, b)]


def _list(terms):
    return '，'.join(map(str, terms))


def _dot_note(first, second, data, value):
    if isinstance(value, sp.MatrixBase):
        return '点积是一个数', '先将相同位置的分量相乘，再把各项相加。最后填写一个数值。'
    a, b = data[first], data[second]
    terms = _products(a, b)
    if (total := sum(terms)) == value:
        return None
    # Different mistakes can yield the same number. Point to the relevant
    # signed product without asserting which computation the student did.
    candidates = [i for i, term in enumerate(terms) if total - 2*term == value]
    clue = '请检查每项的符号，再求和。'
    if len(candidates) == 1:
        i = candidates[0]
        clue = f'可以先核对第 {i+1} 项，({a[i]})×({b[i]})={terms[i]}。'
    return '逐项点积', (f'{first}ᵀ{second} 各项的乘积依次为 {_list(terms)}，'
                    f'它们的和与你写的 {value} 不符。{clue}')


def _projection(task, data, p):
    line = task == 'projection_line'
    a, b = data['u' if line else 'A'], data['b']
    if not isinstance(p, sp.MatrixBase) or p.shape != b.shape:
        clue = '题目要的是 p 的各个分量。'
        if not line and isinstance(p, sp.MatrixBase) and p.shape == (a.cols, 1):
            clue = '如果写的是组合系数 c，还需要用 A 乘 c 得到 p。'
        return '投影向量', f'p 要和 b 同维，写成 {b.rows} 行 1 列。{clue}'
    # The residual alone cannot distinguish p=b from a valid projection.
    for n in a.T.nullspace():
        if dot := n.dot(p):
            if line:
                return '投影方向', (f'p={_column(p)} 不在 u 所在的直线上。取与 u 垂直的 n={_column(n)}，'
                                f'算得 nᵀp={dot}，应为 0。先把 p 写成 u 的倍数。')
            return '投影所属空间', (f'p 不在 A 的列空间中。取 n={_column(n)}，Aᵀn=0，'
                                f'但 nᵀp={dot}。请先用 A 的列向量组合出 p。')
    r = b - p
    for i, dot in enumerate(a.T*r, 1):
        if dot:
            if line:
                return '残差正交', (f'p 在直线上，但 b−p={_column(r)}，uᵀ(b−p)={dot}，应为 0。'
                                '把 p 写成 ku，检查 k 的分母是否用了 uᵀu。')
            return '残差正交', (f'p 在列空间中，但 b−p={_column(r)} 与 A 的第 {i} 列内积为 {dot}，'
                            '应为 0。检查这一列对应的正规方程。')
    return None


def _normal(a, right, name, value):
    gram = name == 'A'
    label = '正规方程的矩阵' if gram else '正规方程的右端'
    expected = a.T*right
    if not isinstance(value, sp.MatrixBase) or value.shape != expected.shape:
        return label, f'Aᵀ{name} 应为 {expected.rows} 行 {expected.cols} 列。请先核对转置后的行列顺序。'
    for i in range(expected.rows):
        for j in range(expected.cols):
            if expected[i,j] != value[i,j]:
                position = f'第 {i+1} 行第 {j+1} 列' if gram else f'第 {i+1} 项'
                other = f'A 的第 {j+1} 列' if gram else 'b'
                products = _list(_products(a[:, i], right[:, j]))
                return label, (f'先核对 Aᵀ{name} 的{position}。把 A 的第 {i+1} 列与{other}做点积，'
                               f'各项乘积为 {products}，它们的和与你写的 {value[i,j]} 不符。')
    return None


def explain_error(check, parts):
    """Identify only an unambiguous calculation; an inconsistent chain takes priority."""
    task, target = check.get('task'), check['target']
    if task not in ('inner_product', 'projection_line', 'projection_plane', 'least_squares'):
        return None
    if not 2 <= len(parts) <= 6:
        return None
    data = {name: sp.Matrix(rows) for name, rows in check['matrices'].items()}
    for terms in (parts, parts[::-1]):
        left = re.sub(r'\s+', '', terms[0])
        pair, normal = _dot(left), re.fullmatch(r'A\.T\*?([Ab])', left)
        if left != target and not pair and not normal:
            continue
        values = [checkpoint_value(check, s, data) for s in terms[1:]]
        if any(not equal(x, values[0]) for x in values[1:]):
            return None
        value = values[0]
        if left == target:
            if task == 'inner_product':
                return _dot_note('u', 'v', data, value)
            if task in ('projection_line', 'projection_plane'):
                return _projection(task, data, value)
            return None
        if pair and all(name in data for name in pair):
            return _dot_note(*pair, data, value)
        if normal and 'A' in data and normal[1] in data:
            return _normal(data['A'], data[normal[1]], normal[1], value)
    return None


def evidence(check, steps) -> tuple[str, dict] | None:
    """Recompute the claimed value independently, without completing skipped work."""
    from .course_exercises import SAMPLE_PREFIX

    task, target = check['task'], check['target']
    data = {name: sp.Matrix(rows) for name, rows in check['matrices'].items()}
    for step in reversed(steps):
        if step.get('status') != 'verified':
            continue
        text = step.get('interpreted_as') or step['text'].removeprefix(SAMPLE_PREFIX)
        parts = [s.strip() for s in normalize(text).split('=')]
        if parts[-1] == target:
            parts.reverse()
        if len(parts) < 2 or parts[0] != target:
            continue
        try:
            value = parse_value(parts[-1])
            if any(not equal(checkpoint_value(check, part, data), value) for part in parts[1:-1]):
                return None
        except ValueError:
            return None
        if task == 'inner_product':
            terms = _products(data['u'], data['v'])
            if sum(terms) != value:
                return None
            claim = '正交' if value == 0 else '不正交'
            text = f'各项乘积为 {_list(terms)}，相加得到 uᵀv={value}，所以两个向量{claim}。'
            return text, {'uᵀv': str(value)}
        if task == 'least_squares':
            a, b = data['A'], data['b']
            if not isinstance(value, sp.MatrixBase) or value.shape != (a.cols, 1):
                return None
            p = a * value
            r = b - p
            if any(a.T * r):
                return None
            text = (f'代入 x={_column(value)}，Ax={_column(p)}。'
                    f'残差 b−Ax={_column(r)}，Aᵀ(b−Ax)={_column(a.T*r)}。'
                    '残差与每一列正交，满足正规方程。')
            return text, {
                'x': list(map(str, value)), 'p': list(map(str, p)),
                'b−p': list(map(str, r)), 'Aᵀ(b−p)': list(map(str, a.T*r)),
            }
        if _projection(task, data, value):
            return None
        r = data['b'] - value
        facts = {'p': list(map(str, value)), 'b−p': list(map(str, r))}
        if task == 'projection_line':
            u = data['u']
            if u.dot(u) == 0:
                return None
            k = u.dot(value) / u.dot(u)
            text = f'p 在直线上，p=({k})u。残差 b−p={_column(r)}，uᵀ(b−p)=0。'
            return text, {**facts, 'p 对 u 的系数': str(k), 'uᵀ(b−p)': '0'}
        a = data['A']
        coeff, params = a.gauss_jordan_solve(value)
        if params.rows:
            return None
        text = (f'p 属于列空间，p=A{_column(coeff)}。残差 b−p={_column(r)}，'
                f'Aᵀ(b−p)={_column(a.T*r)}，与每一列都正交。')
        return text, {**facts, 'p 对 A 的列系数': list(map(str, coeff)), 'Aᵀ(b−p)': list(map(str, a.T*r))}
    return None
