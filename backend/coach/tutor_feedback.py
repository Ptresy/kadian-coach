"""Short, reproducible checks of the text a learner attached to this turn.

No saved submission, reference solution or model output enters this module.
"""

import sympy as sp

from .engine import diagnose, normalize, parse_value


def _quadratic(check, value):
    coefficients = check['matrices']['C'][0]
    if len(coefficients) == 3:
        diagonal, cross = coefficients[::2], coefficients[1:2]
    else:
        diagonal, cross = coefficients[:3], coefficients[3:]
    n = len(diagonal)
    if value.shape != (n, n):
        return '矩阵维数', f'有 {n} 个变量，需要 {n} 行 {n} 列的对称矩阵。'
    if value != value.T:
        return '对称性', '上三角和下三角对应位置的值不同。题目要求 S 和它的转置相同。'
    for i, k in enumerate(diagonal):
        if value[i,i] != k:
            return '平方项系数', f'第 {i+1} 个对角元是 {value[i,i]}，对应平方项的系数是 {k}。'
    pairs = [(i,j) for i in range(n) for j in range(i+1,n)]
    for (i,j), k in zip(pairs, cross):
        total = value[i,j] + value[j,i]
        if total != k:
            return '交叉项系数', (
                f'位置 ({i+1},{j+1}) 和 ({j+1},{i+1}) 共同贡献一个交叉项。'
                f'你写的两项合计 {total}，题中的系数是 {k}。')
    return None


def _basis(check, a, value):
    params = check['parameters']
    space = params['space']
    if value.rows != (a.rows if space == 'column' else a.cols):
        return '向量维数', '请先核对每个基向量有几个分量。把每个向量写成一列。'
    rank = value.rank()
    if rank < value.cols:
        weights = tuple(value.nullspace()[0])
        extra = f'按 {weights} 依次乘各列再相加，结果为零向量。' if len(str(weights)) < 70 else ''
        return '向量组相关', f'提交了 {value.cols} 个向量，列秩只有 {rank}，这些列不能同时作为基向量。' + extra
    if space == 'column':
        for col in range(value.cols):
            for normal in a.T.nullspace():
                dot = normal.dot(value[:, col])
                if dot:
                    return '列空间', (
                        f'第 {col+1} 列不在 A 的列空间里。向量 {tuple(normal)} 与 A 的每一列都正交，'
                        f'但与这一列的内积是 {dot}，应为 0。')
        dimension = a.rank()
    else:
        coeff = a if space == 'kernel' else a - params['eigenvalue'] * sp.eye(a.rows)
        residual = coeff * value
        for col in range(value.cols):
            if not residual[:, col].is_zero_matrix:
                condition = 'Av = 0' if space == 'kernel' else 'Av = λv'
                i = next(row for row, x in enumerate(residual[:, col]) if x)
                return '空间条件', (f'第 {col+1} 列代入 {condition} 不成立。'
                                f'第 {i+1} 行左边减右边得到 {residual[i,col]}，应为 0。')
        dimension = coeff.cols - coeff.rank()
    return '张成空间', f'这些列线性无关，也在目标空间中。你写了 {rank} 列，目标空间维数是 {dimension}。'


def _course_mismatch(check, value):
    mode = check['mode']
    if mode == 'spectrum':
        from .spectrum_notation import mismatch as spectrum_mismatch
        return spectrum_mismatch(sp.Matrix(check['matrices']['A']), value)
    if not isinstance(value, sp.MatrixBase):
        return None
    if check.get('task') in ('quadratic_matrix2', 'quadratic_matrix3'):
        return _quadratic(check, value)
    if check.get('task') == 'characteristic_coefficients':
        from .characteristic import mismatch
        return mismatch(check, value)
    if mode == 'exact':
        return None
    a = sp.Matrix(check['matrices']['A'])
    if mode == 'diagonalizer':
        if value.shape != a.shape:
            return '矩阵维数', 'P 应该是和 A 同阶的方阵。'
        if value.det() == 0:
            return '列向量相关', '你给出的 P 行列式为零，矩阵不可逆。先检查各列是否线性无关。'
        d = value.inv() * a * value
        for i in range(d.rows):
            for j in range(d.cols):
                if i != j and d[i,j]:
                    return '对角化检验', f'P⁻¹AP 的第 {i+1} 行第 {j+1} 列不为零。请检查 P 的第 {j+1} 列是否为特征向量。'
        return None
    if mode == 'basis':
        return _basis(check, a, value)
    if value.shape != (a.cols, 1):
        return '向量方向', f'当前是 {value.rows} 行 {value.cols} 列，需要 {a.cols} 行的列向量。请核对分量个数和方向。'
    if mode == 'least-squares':
        normal = a.T * (a * value - sp.Matrix(check['matrices']['b']))
        for i, x in enumerate(normal,1):
            if x:
                return '正规方程', f'Aᵀ(Ax−b) 的第 {i} 项为 {x}，应为零。最小二乘不要求原残差处处为零。'
        return None
    if mode == 'solution':
        right = sp.Matrix(check['matrices']['b'])
    elif mode == 'eigenvector':
        right = check['parameters']['eigenvalue'] * value
    elif mode == 'nonzero-null':
        right = sp.zeros(a.rows,1)
    else:
        return None
    for i,(lhs,rhs) in enumerate(zip(a*value, right),1):
        if lhs != rhs:
            if mode == 'eigenvector':
                return '特征向量条件', f'第 {i} 行算得 Av 的分量为 {lhs}，λv 的分量为 {rhs}，两者不等。'
            return '代回检查', f'代回第 {i} 个方程，左边算得 {lhs}，右边是 {rhs}。请对照这一行的系数和各分量。'
    return None


def mismatch(ex, step):
    """Describe the submitted value only when it is the failed equality."""
    if step['status'] != 'incorrect' or step.get('chain_issue') or '等号接续' in step['reason']:
        return None
    if step.get('parameter_check'):
        return '核对参数与方向',step['reason']
    if step.get('normal_equation'):
        return '正规方程', step['reason']
    if step.get('linear_equation'):
        return '核对方程', step['reason']
    if step.get('choice_check'):
        return '核对分量的选取', step['reason']
    if step.get('named_check'):
        return '逐项核对',step['reason']
    if ex['kind'] == 'rank' and 'rank(A)' in normalize(step.get('interpreted_as') or step['text']):
        a = sp.Matrix(ex['matrices']['A'])
        if a.rows == 2 and not a[0,:].is_zero_matrix and not a[1,:].is_zero_matrix and a.rank() == 1:
            return '行之间的关系', '这两行互为倍数。先把第二行中第一行的倍数消去，再数非零行。'
    check = ex.get('_check')
    if not check:
        return None
    parts = [s.strip() for s in normalize(step.get('interpreted_as') or step['text']).split('=')]
    if check.get('task') in ('inner_product', 'projection_line', 'projection_plane', 'least_squares'):
        from .orthogonal_feedback import explain_error
        try:
            detail = explain_error(check, parts)
            if detail and len(detail[1]) <= 220:
                return detail
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError, sp.matrices.exceptions.MatrixError):
            return None
    if len(parts) != 2:
        return None
    if parts[-1] == check['target']:
        parts.reverse()
    if parts[0] != check['target']:
        return None
    try:
        result = _course_mismatch(check, parse_value(parts[1]))
        if result and step.get('reversed_determinant'):
            from .characteristic import REVERSE_NOTE
            result = result[0], REVERSE_NOTE + result[1]
        if result and len(result[1]) <= 220:
            return result
    except (ValueError, TypeError, KeyError, AttributeError, ArithmeticError, sp.matrices.exceptions.MatrixError):
        return None
    return None


def draft_note(ex, work):
    """Use only the selected draft. Unknown notation and skipped steps stay open."""
    from .process_coach import explain
    from .step_analysis import verified_condition

    if not work or any(len(line) > 800 for line in work):
        return None
    result = explain(ex, diagnose(ex, work))
    coach = result['coach']
    first = result['first_issue']
    title, detail = coach['label'], coach['detail']
    state = 'pending'
    if first is not None:
        if result['status'] == 'needs_revision':
            state = 'issue'
        else:
            title = '写法还需确认'
            from .vector_notation import notation_hint
            from .characteristic import hint as polynomial_hint
            line = normalize(work[first])
            detail = ((result['steps'][first]['reason'] if result['steps'][first].get('format_issue') else '')
                      or polynomial_hint(ex.get('_check'), line) or notation_hint(ex.get('_check'), line)
                      or '这行还不能按规则验证。不能据此判错，也不能认定其后的推导成立。')
        if last := result.get('final_check'):
            detail += '单独核算，末行结果正确。' if last['correct'] else '单独核算，末行结果也不符。'
        elif first < len(work)-1 and result['steps'][-1].get('chain_issue'):
            detail += '另外，末行' + result['steps'][-1]['reason']
    elif result['goal_reached'] and coach['process'] in ('supported','result_only'):
        state = 'ok'
        proof = verified_condition(ex,result).get('等价性核对')
        if proof:
            detail = proof
        elif ex['kind'] == 'det' and coach['process'] == 'supported':
            detail = '展开式的两个乘积、相减的顺序和已写出的数值相符。'
        elif ex['kind'] == 'row':
            detail = '按指定的行变换核对，结果矩阵的各项相符。'
        else:
            detail = '已核对当前结论。'
        if choices := coach.get('choices'):
            detail += '最终向量与本次选定的 ' + '、'.join(item['value'] for item in choices) + ' 一致。'
        if coach['process'] == 'result_only':
            detail += '省略的推导没有核验。'
        if info := coach.get('equations'):
            detail += f"已写出的关系含 {info['independent']} 条独立方程，题设共有 {info['needed']} 条。"
            if coach['process'] == 'supported':
                detail += '未写出的运算没有逐行核验。'
    return {'state': state, 'line': first+1 if first is not None else 0, 'title': title, 'detail': detail}
