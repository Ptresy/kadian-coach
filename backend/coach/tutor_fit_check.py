"""Substitute the student's vector before offering any solved coefficients."""
import sympy as sp

from .tutor_work import Work, tex
from .tutor_fit_review import fit_facts


def _inside(a, value):
    return a.row_join(value).rank() == a.rank()


def _membership(a, p):
    if not _inside(a, p):
        # Show a concrete obstruction instead of only giving two ranks.
        n = next(v for v in a.T.nullspace() if v.dot(p) != 0)
        if any(a.T*n):
            raise ValueError
        return False, (
            ('这个向量和 A 的每一列都正交。', 'n=' + tex(n) + r',\quad A^{\mathsf T}n=0'),
            ('若 p 是这些列的线性组合，它也必须与 n 正交。', r'n^{\mathsf T}p=' + tex(n.dot(p)) + r'\ne0'),
        )
    coeff, parameters = a.gauss_jordan_solve(p)
    coeff = coeff.subs(dict.fromkeys(parameters, 0))
    if a*coeff != p:
        raise ValueError
    return True, (('找到一组列系数就足以说明 p 在列空间内。', 'p=A' + tex(coeff)),)


def check_trial(task):
    a, b, op = task.a, task.b, task.operation
    candidate = sp.Matrix(task.trial)
    coeff = op in ('check_x', 'check_fit', 'check_exact')
    residual = op == 'check_residual'
    label = 'x' if coeff else 'r' if residual else 'p'
    source = 'A=' + tex(a) + r',\quad b=' + tex(b) + r',\quad ' + label + '=' + tex(candidate)
    details = []
    reversed_sign = False
    direction_conflict = False
    if coeff:
        p = a*candidate
        details.append(('先把你写的系数代回原矩阵。', 'p=Ax=' + tex(p)))
    elif residual:
        # Work throughout with b−p. If the opposite convention is valid,
        # distinguish an unspecified convention from an explicit false sign.
        opposite = task.sign_convention == -1
        p = b+candidate if opposite else b-candidate
        if not any(a.T*candidate) and not _inside(a,p) and _inside(a, 2*b-p):
            opposite = not opposite
            p = 2*b-p
            reversed_sign = True
            direction_conflict = bool(task.sign_convention)
        details.append(('按残差的减法方向还原投影点。', ('p=b+r=' if opposite else 'p=b-r=') + tex(p)))
    else:
        p = candidate
    r = b-p
    if not residual:
        details.append(('检查原向量与这个点之间的差。', 'r=b-p=' + tex(r)))
    member = True
    if not coeff:
        member, evidence = _membership(a,p)
        details.extend(evidence)
    dot = a.T*(candidate if residual else r)
    if dot != sp.Matrix([a.col(j).dot(candidate if residual else r) for j in range(a.cols)]):
        return None
    product = r'A^{\mathsf T}r=' + tex(dot)
    details.append(('把残差分别与 A 的各列做点积。投影要求这些点积都为零。', product))
    issue = True
    if op == 'check_exact' and any(r):
        i = next(i for i, value in enumerate(r) if value)
        title = '不是原方程的精确解'
        reason = f'第 {i+1} 行代入得到 {p[i]}，右端对应值是 {b[i]}。'
        reason += ('它满足最小二乘条件，但原方程要逐行相等。' if not any(dot) else '先核对这一行的乘积和。')
        answer = '(Ax)_{'+str(i+1)+'}=' + tex(p[i]) + r'\ne ' + tex(b[i]) + '=b_{'+str(i+1)+'}'
        details.insert(1, ('从上往下找到第一处与右端不相等的分量。', answer))
    elif direction_conflict:
        title = '残差方向与所写定义相反'
        reason = '向量的大小吻合，但减法方向和你写的定义相反。保持原定义时要把每一项同时变号。'
        answer = 'r=' + tex(-candidate)
        details.insert(0, ('你写的方向对应下面这个点，它不在列空间内。',
                           ('b-r=' if opposite else 'b+r=') + tex(2*b-p)))
        details[1] = ('改用相反方向再还原投影点，检查是符号问题还是数值问题。', details[1][1])
    elif not member:
        title = '还原的点不在列空间内' if residual else '这个点不在列空间内'
        reason = 'p 不在 A 的列空间内。即使候选残差与每一列正交，也需要先确认 p 能写成 A 的列组合。'
        answer = r'p\notin\operatorname{Col}(A)'
    elif any(dot):
        j = next(i for i, value in enumerate(dot) if value)
        title = '不是最小二乘解' if coeff else '残差未与列空间正交'
        reason = (f'残差与第 {j+1} 列的点积为 {dot[j]}，不是零。请先检查这一列的乘积和。')
        answer = 'a_{'+str(j+1)+r'}^{\mathsf T}r=' + tex(dot[j]) + r'\ne0'
        details.append(('只取点积非零的第一列，和你原来的计算比较。', 'a_{'+str(j+1)+'}=' + tex(a.col(j))))
    else:
        issue = False
        answer = product
        if coeff:
            if not any(r):
                title = '既是精确解，也是最小二乘解'
                reason = '代回原方程后 Ax=b，误差已经为零。'
            else:
                title = '不是精确解，但满足最小二乘条件' if op == 'check_x' else '是最小二乘解'
                reason = 'Ax 不等于 b，但 b−Ax 与每一列正交，已经达到最小误差。'
            reason += 'A 的列相关，系数不唯一。' if a.rank() < a.cols else 'A 的列无关，系数唯一。'
        elif residual:
            title = '按反向定义，这个残差成立' if reversed_sign else '这个残差成立'
            reason = ('这里按 Ax−b 核对。若约定 r=b−Ax，向量要整体变号。'
                      if opposite else '这里取 r=b−Ax。还原的点 b−r 在列空间内，且 Aᵀr=0。')
        else:
            title = '是列空间上的正交投影'
            reason = '你写的向量在列空间内，剩下的差与每一列正交。两个条件都满足。'
        details.append(('最短距离的平方可以直接用此残差算出。', r'\|r\|_2^2=' + tex(r.dot(r))))
    return Work(op, title, source, answer, reason, tuple(t for _,t in details),
                issue=issue, details=tuple(details), residual_sign=task.sign_convention,
                fit_check=None if issue else fit_facts(task, p))
