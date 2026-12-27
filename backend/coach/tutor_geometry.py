"""Exact Euclidean calculations and checks for two to four real coordinates."""
import math
import sympy as sp

from .tutor_vectors import PROJECTIONS, operands
from .tutor_work import Work, tex


def _symbol(name):
    return {'α': r'\alpha', 'β': r'\beta', 'γ': r'\gamma', 'ξ': r'\xi', 'η': r'\eta'}.get(name, name)


def _factor(value):
    return '(' + tex(value) + ')' if value < 0 else tex(value)


def _product(x, y):
    return x + r'\cdot' + ('' if y.startswith('\\') else ' ') + y


def _norm(name):
    return r'\lVert ' + name + r'\rVert'


def _length(steps, name, vector):
    squares = '+'.join(_factor(n) + '^2' for n in vector)
    square = vector.dot(vector)
    if square < 0 or square != sum(n**2 for n in vector):
        raise ValueError
    length = sp.sqrt(square)
    steps.append(('各坐标平方相加后开算术平方根。',
                  _norm(name) + r'=\sqrt{' + squares + '}=' + tex(length)))
    return length


def _degrees(cosine):
    """Exact special angles only. A general answer is arccos, never a rounded angle."""
    acute = {sp.S.One: 0, sp.sqrt(3)/2: 30, sp.sqrt(2)/2: 45, sp.S.Half: 60, sp.S.Zero: 90}
    deg = acute.get(abs(cosine))
    return (180 - deg if cosine < 0 else deg) if deg is not None else None


def picture(task):
    """Only the 2-D projection has a drawable foot. Coordinates are for display."""
    if task.operation != 'projection' or task.a.rows != 2:
        return None
    u, v = (task.b, task.a) if task.reverse else (task.a, task.b)
    if not v.dot(v):
        return None
    k = u.dot(v) / v.dot(v)
    if u == k*v:
        return None
    return {'start': list(map(float, u)), 'direction': list(map(float, v)),
            'foot': list(map(float, k*v)), 'sign': int(sp.sign(k))}


def geometry(task):
    op = task.operation
    pairs = operands(task)
    source = r',\quad '.join(_symbol(name) + '=' + tex(col) for name, col in pairs)
    steps = []

    def finish(title, answer, reason):
        return Work(op, title, source, answer, reason, tuple(eq for _, eq in steps), details=tuple(steps),
                    vector_task=True)

    symbol, u = pairs[-1] if task.reverse else pairs[0]
    x = _symbol(symbol)
    if op in ('norm', 'unit'):
        length = _length(steps, x, u)
        if op == 'norm':
            return finish(symbol + ' 的长度', _norm(x) + '=' + tex(length), '长度取非负值。平方后等于这个向量与自身的内积。')
        if not length:
            return finish('零向量不能单位化', _norm(x) + '=0', '零向量没有方向，不能除以零。')
        unit = u / length
        if unit.dot(unit) != 1 or unit.dot(u) != length:
            return None
        answer = r'\frac{' + x + '}{' + _norm(x) + '}=' + tex(unit)
        steps.extend([('每个分量都除以这个长度，方向不变。', answer),
                      ('用与自身的内积核对长度是否为 1。', tex(unit.T) + tex(unit) + '=1')])
        return finish(symbol + ' 的同向单位向量', answer, '已核对长度等于 1，并且与原向量同向。')
    if len(pairs) != 2:
        return None
    direction, v = pairs[0] if task.reverse else pairs[1]
    y = _symbol(direction)
    if op == 'distance':
        diff = u - v
        steps.append(('对应分量相减，得到差向量。', x + '-' + y + '=' + tex(diff)))
        length = _length(steps, x + '-' + y, diff)
        if length**2 != u.dot(u) - 2*u.dot(v) + v.dot(v):
            return None
        return finish('两向量的距离', _norm(x + '-' + y) + '=' + tex(length),
                      '求差向量的长度。交换相减顺序，长度不变。')
    prod = _product(x, y)
    dot = u.dot(v)
    if dot != sum(a*b for a, b in zip(u, v)):
        return None
    terms = '+'.join(_factor(a) + r'\times ' + _factor(b) for a, b in zip(u, v))
    steps.append(('按相同位置配对相乘，再把这些乘积相加。', prod + '=' + terms + '=' + tex(dot)))
    if op == 'inner':
        return finish('欧氏内积', prod + '=' + tex(dot), '结果是一个数。交换两个实向量的顺序，内积不变。')
    if op == 'orthogonal':
        title = '两向量不正交' if dot else '两向量正交'
        if not u.dot(u) or not v.dot(v):
            why = '零向量与任意向量的内积都为零，按内积定义正交。但这里没有定义夹角。'
        else:
            why = ('内积不为零，所以不正交。' if dot else '两个非零向量的内积为零，夹角为 90°。')
        return finish(title, prod + '=' + tex(dot), why)
    if op in ('angle', 'cosine'):
        left, right = _length(steps, x, u), _length(steps, y, v)
        if not left or not right:
            return finish('夹角未定义', _norm(x if not left else y) + '=0',
                          '零向量没有方向。夹角公式会除以零，不能从内积为零推出夹角为 90°。')
        denom = left * right
        if dot**2 > denom**2:
            return None
        cosine = dot / denom
        cos = r'\cos\theta=' + tex(cosine)
        steps.append(('用内积除以两个长度的乘积。', r'\cos\theta=\frac{' + prod + '}{' +
                      _norm(x) + _norm(y) + r'}=\frac{' + tex(dot) + '}{' + tex(denom) + '}=' + tex(cosine)))
        if op == 'cosine':
            return finish('夹角余弦', cos, '余弦值在 −1 到 1 之间。符号与内积相同。')
        degree = _degrees(cosine)
        angle = r'\theta=\arccos\left(' + tex(cosine) + r'\right)'
        if degree is not None:
            angle += '=' + tex(sp.Rational(degree, 180)*sp.pi) + '=' + str(degree) + r'^\circ'
        else:
            # Keep arccos exact and clearly mark the rounded degree reading.
            degrees = math.degrees(math.atan2(math.sqrt(float(denom**2 - dot**2)), float(dot)))
            angle += r'\approx ' + f'{degrees:.2f}' + r'^\circ'
        steps.append(('在 0° 到 180° 之间取反余弦。', angle))
        return finish('两向量的夹角', angle, '余弦为正时夹角小于 90°，为负时大于 90°，为零时等于 90°。')
    if op not in PROJECTIONS:
        return None
    length = _length(steps, y, v)
    if not length:
        return finish('没有投影方向', _norm(y) + '=0',
                      '作为方向的零向量不能确定一条直线。若要投到零子空间，结果则是零向量。')
    scale = dot / v.dot(v)
    foot = scale * v
    residual = u - foot
    if residual.dot(v) != 0 or foot.dot(foot) != (dot / length)**2:
        return None
    answer = r'\operatorname{proj}_{' + y + '}' + x + '=' + tex(foot)
    steps.extend([
        ('有向投影值保留正负号。它是一个数，绝对值才是投影向量的长度。',
         r'\frac{' + prod + '}{' + _norm(y) + '}=' + tex(dot / length)),
    ])
    if op == 'component':
        return finish('有向投影值', steps[-1][1], '它是原向量与方向单位向量的内积。为负表示指向反方向。')
    if op == 'projection_length':
        value = r'\left|' + tex(dot / length) + r'\right|=' + tex(abs(dot / length))
        steps.append(('最后取绝对值，得到非负长度。', value))
        return finish('投影向量的长度', value, '投影长度非负。反转方向向量的指向，不改变这个长度。')
    steps.extend([
        ('方向向量未必长为 1。先求它前面的系数，分母是长度的平方。',
         r'k=\frac{' + prod + '}{' + _product(y, y) + r'}=\frac{' + tex(dot) + '}{' + tex(v.dot(v)) + '}=' + tex(scale)),
        ('按系数缩放方向向量，得到投影向量。', 'p=' + tex(scale) + tex(v) + '=' + tex(foot)),
        ('原向量减去投影，余下部分与方向向量的内积应为零。',
         'r=' + x + '-p=' + tex(residual) + r',\quad ' + _product('r', y) + '=0'),
    ])
    return finish(symbol + ' 在 ' + direction + ' 上的正交投影', answer,
                  '上面是投影向量。有向投影值见演算。已核对原向量减去投影后，剩余向量与 ' + direction + ' 垂直。')
