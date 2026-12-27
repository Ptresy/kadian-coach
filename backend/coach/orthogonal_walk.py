"""Explain a verified answer from the public vectors and exact arithmetic only."""

from fractions import Fraction

import sympy as sp


def _vector(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 4:
        raise ValueError
    return sp.Matrix([sp.Rational(Fraction(s)) for s in items])


def _col(vector):
    return '(' + ','.join(map(str, vector)) + ')ᵀ'


def _sum(terms):
    first, *rest = terms
    return str(first) + ''.join((' − ' if term < 0 else ' + ') + str(abs(term)) for term in rest)


def _dot(name, a, b):
    return f'{name} = {_sum(x*y for x, y in zip(a, b))} = {a.dot(b)}'


def _norm2(vector):
    return vector.dot(vector)


def _row(label, value):
    return {'label': label, 'value': value}


def _dot_walk(u, v):
    value = u.dot(v)
    plus, minus = _norm2(u+v), _norm2(u-v)
    return {
        'title': '点积的符号说明什么？',
        'rows': [
            _row('按位置相乘，再求和', _dot('uᵀv', u, v)),
            _row('用长度交叉核对', f'‖u+v‖² − ‖u−v‖² = {plus} − {minus} = {4*value}'),
        ],
        'why': (f'展开两个平方后，‖u‖² 和 ‖v‖² 抵消，只剩 4uᵀv。代入可得 uᵀv={value}。'
                + ('点积为零，所以两向量正交。' if not value else '点积非零，所以两向量不正交。')),
        'question': '把 v 换成 −v，新的点积是什么符号？',
        'options': ['正', '零', '负'],
        'correct': 0 if value < 0 else 2 if value > 0 else 1,
        'explain': f'第二个向量的每一项都变号，uᵀ(−v) = −({value}) = {-value}。',
    }


def _projection_walk(a, b, coeff, p, *, line, fit):
    r = b - p
    if a*coeff != p or any(a.T*r):
        return None
    if line:
        formula = f'p = ({coeff[0]})u = {_col(p)}'
    else:
        formula = f'p = A{_col(coeff)} = {_col(p)}'
    rows = [
        _row('由系数得到投影' if fit else '验证投影在目标空间内', formula),
        _row('用原向量减去投影', f'r = b − p = {_col(r)}'),
    ]
    for j in range(a.cols):
        name = 'u' if line else 'a' + '₁₂₃₄'[j]
        rows.append(_row('检验方向向量' if line else f'检验 A 的第 {j+1} 列',
                         _dot(name+'ᵀr', a.col(j), r)))
    distance = _norm2(r)
    rows.append(_row('残差平方和', f'‖r‖² = {_sum(t**2 for t in r)} = {distance}'))
    j = next((k for k in range(a.cols) if any(a.col(k))), None)
    if j is None:
        return None
    k = _norm2(a.col(j))
    delta = 2 if k.is_even else 1
    increase = delta**2 * k
    options = sorted({sp.Integer(0), k, 4*k})
    if fit:
        change = f'只把 x 的第 {j+1} 个分量增加 {delta}'
    else:
        direction = 'u' if line else 'a' + '₁₂₃₄'[j]
        change = f'把投影点换成 p + {delta if delta != 1 else ""}{direction}'
    reason = '只有 q=p 时取等号。'
    if fit:
        reason += ('A 的列线性无关，所以 x 也唯一。' if a.rank() == a.cols else
                   'A 的列线性相关，所以投影点唯一，系数却可以不同。')
    return {
        'title': '为什么这个 x 让残差最小？' if fit else '为什么这个投影点最近？',
        'rows': rows,
        'why': (
            '在同一子空间内另取一点 q。残差 r 与 p−q 正交，所以两个方向的长度平方可以相加。'
            f'‖b−q‖² = {distance} + ‖p−q‖² ≥ {distance}。'
            + reason
        ),
        'question': f'{change}，残差平方和会增加多少？',
        'options': [str(t) for t in options],
        'correct': options.index(increase),
        'explain': (f'沿这个方向移动 {delta} 倍，位移长度的平方是 {delta}² × {k} = {increase}。'
                    f'新的残差平方和为 {distance} + {increase} = {distance+increase}。'),
    }


def walk(check, facts):
    """Skip unsupported shapes instead of changing a verified diagnosis."""
    try:
        data = {name: sp.Matrix(rows) for name, rows in check['matrices'].items()}
        if any(not (1 <= m.rows <= 4 and 1 <= m.cols <= 4) or not all(
            isinstance(z, sp.Rational) for z in m
        ) for m in data.values()):
            return None
        task = check['task']
        if task == 'inner_product':
            u, v = data['u'], data['v']
            if u.cols == v.cols == 1 and u.shape == v.shape and u.dot(v) == Fraction(facts['uᵀv']):
                return _dot_walk(u, v)
            return None
        if task not in ('projection_line', 'projection_plane', 'least_squares'):
            return None
        line, fit = task == 'projection_line', task == 'least_squares'
        a, b, p = data['u' if line else 'A'], data['b'], _vector(facts['p'])
        coeff = _vector([facts['p 对 u 的系数']] if line else facts['x' if fit else 'p 对 A 的列系数'])
        if (a.rows != b.rows or b.cols != 1 or p.shape != b.shape or (line and a.cols != 1)
                or coeff.rows != a.cols or _vector(facts['b−p']) != b - p):
            return None
        return _projection_walk(a, b, coeff, p, line=line, fit=fit)
    except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError, IndexError):
        return None
