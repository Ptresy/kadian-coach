"""Verified Euclidean least squares over bounded, explicitly supplied rational data."""
import sympy as sp

from .tutor_work import Work, affine_solution, reduce_rows, tex
from .tutor_fit_review import fit_facts


def _normal_steps(a, b, gram, rhs):
    def inner(x, y):
        def show(v):
            return '(' + tex(v) + ')' if v < 0 else tex(v)
        return '+'.join(show(i) + r'\cdot ' + show(j) for i, j in zip(x, y)) + '=' + tex(x.dot(y))

    return (
        ('最接近 b 的向量在 A 的列空间内。剩下的差与每一列正交。', r'A^{\mathsf T}(b-Ax)=0'),
        ('左侧取 A 的各列两两做内积。先看第 1 行第 1 列。', r'a_1^{\mathsf T}a_1=' + inner(a[:,0], a[:,0])),
        ('右侧取 A 的每一列与 b 做内积。这里是第一项。', r'a_1^{\mathsf T}b=' + inner(a[:,0], b)),
        ('按原来的列序排列。即使 A 的列相关，正规方程仍然有解。', tex(gram) + 'x=' + tex(rhs)),
    )


def fit(task, record=None):
    a, b, op = task.a, task.b, task.operation
    if b is None or b.shape != (a.rows, 1):
        return None
    source = 'A=' + tex(a) + r',\quad b=' + tex(b)
    gram, rhs = a.T * a, a.T * b
    if gram != sp.Matrix(a.cols, a.cols, lambda i, j: a[:,i].dot(a[:,j])):
        return None
    if rhs != sp.Matrix([a[:,i].dot(b) for i in range(a.cols)]):
        return None
    normal = _normal_steps(a, b, gram, rhs)
    if op == 'normal':
        return Work(
            op, '最小二乘的正规方程', source, normal[-1][1],
            '令残差 b−Ax 与 A 的每一列正交，得到 AᵀAx=Aᵀb。这里不要求 AᵀA 可逆。',
            tuple(action for _,action in normal), details=normal, fit_check=fit_facts(task),
        )

    reduced, pivots, moves = reduce_rows(gram.row_join(rhs), a.cols, record)
    coeff, free = affine_solution(gram, rhs, reduced, pivots)
    projection = (a*coeff).applyfunc(sp.expand)
    if projection.free_symbols or len(pivots) != a.rank():
        return None
    residual = b - projection
    if any(a.T * residual) or projection.dot(residual) != 0:
        return None
    square = residual.dot(residual)
    if square < 0 or b.dot(b) != projection.dot(projection) + square:
        return None
    # Use a literal radical instead of factoring very large intermediate integers.
    distance = (tex(sp.sqrt(square)) if max(int(square.p).bit_length(),int(square.q).bit_length()) <= 72
                else r'\sqrt{' + tex(square) + '}')
    family = (f'{len(free)} 个自由参数可取任意实数。系数可以不同，投影仍唯一。'
              if free else 'A 的列线性无关，系数唯一。')
    consistency = '原方程 Ax=b 无精确解。' if square else '残差为零，所得系数也满足原方程 Ax=b。'
    x = r'\hat{x}=' + tex(coeff)
    p = 'p=' + tex(projection)
    r = 'r=b-p=' + tex(residual)
    if op == 'least_squares':
        title = '有无穷多组最小二乘解' if free else '最小二乘解唯一'
        answer, reason = x, consistency + family + '代回已验证 Aᵀ(b−Ax)=0。'
    elif op == 'column_projection':
        title, answer = '列空间上的正交投影', p
        reason = 'p 在 A 的列空间内，残差 b−p 与每一列正交，所以 p 是其中离 b 最近的点。' + family
    elif op == 'fit_residual':
        title, answer = '最小二乘残差', r
        reason = '这里取 r=b−p。已核对 Aᵀr=0。' + ('残差非零，原方程无精确解。' if square else '残差为零，原方程有精确解。')
    elif op == 'fit_distance':
        title, answer = 'b 到列空间的距离', r'd=\|b-p\|_2=' + distance
        reason = '这是残差向量的欧氏长度。先把各分量的平方相加，再开平方。'
    elif op == 'fit_error':
        title, answer = '最小残差平方和', r'\|b-p\|_2^2=' + tex(square)
        reason = '把最优残差的各分量平方相加。这是到列空间的距离的平方。'
    else:
        return None
    details = (
        ('从化简后的正规方程读出系数。' + family, x),
        ('把系数代入原来的 A。' + ('自由参数在乘积中消去。' if free else ''), r'p=A\hat{x}=' + tex(projection)),
        ('用原来的 b 减去投影向量，求残差。', r),
        ('残差与 A 的每一列正交。这也能检验前面的计算。', r'A^{\mathsf T}r=' + tex(a.T*residual)),
        ('对任意系数 y，两部分互相垂直。右边第二项非负，第一项就是能达到的最小误差平方。',
         r'\|b-Ay\|_2^2=\|r\|_2^2+\|p-Ay\|_2^2'),
        ('先算残差平方和，开平方得到最短距离。', r'\|r\|_2^2=' + tex(square) + r',\quad d=' + distance),
    )
    # The phone already has every elimination frame. Bound the cloud reference
    # by retaining the complete normal equation and reduced augmented matrix.
    start = (normal[0][1], normal[-1][1])
    end = (tex(reduced), *(s for _, s in details))
    steps = (*start, *moves, *end)
    if sum(map(len, steps)) > 1300:
        steps = (*start, *end)
    return Work(op, title, source, answer, reason, steps, details=details,
                fit_check=fit_facts(task, projection))
