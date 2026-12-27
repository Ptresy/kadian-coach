"""Assess a few named coordinates without silently filling any blanks."""

import re

import sympy as sp

from .tutor_work import Work, affine_solution, reduce_rows, tex


def _names(names):
    return '、'.join(name.replace('_', '') for name in names)


def _conflict(a, b):
    """Track a linear combination yielding 0 = nonzero; verify it independently."""
    augmented = a.row_join(b).row_join(sp.eye(a.rows))
    reduced, pivots, _ = reduce_rows(augmented, a.cols)
    row = next((i for i in range(len(pivots),a.rows) if reduced[i,a.cols]),None)
    if row is None:
        raise ValueError('no contradiction')
    witness = reduced[row, a.cols+1:]
    scale = sp.ilcm(*(v.q for v in witness))
    coeffs = witness*scale
    divisor = sp.igcd(*coeffs)
    coeffs = coeffs/divisor
    diff = (coeffs*b)[0]
    if not diff or not (coeffs*a).is_zero_matrix:
        raise ValueError('inconsistent witness')
    combination = ''
    rows = []
    for index, c in enumerate(coeffs,1):
        if not c:
            continue
        rows.append(index)
        combination += ('-' if c < 0 else '+' if combination else '')
        combination += (tex(abs(c)) if abs(c)!=1 else '') + 'R_' + str(index)
    return rows, combination, diff


def check_partial(task):
    a, b = task.a, task.b
    known = task.positions
    missing = [j for j in range(a.cols) if j not in known]
    names = [task.names[j] for j in missing]
    candidate = sp.Matrix(task.trial)
    discussion = r',\quad '.join(task.names[i]+'='+tex(value) for i,value in zip(known,candidate))
    source = 'A='+tex(a)+r',\quad b='+tex(b)+r',\quad ('+','.join(task.names)+')'
    residual = b - a[:,list(known)]*candidate
    c = a[:,missing]
    rank = a.rank()
    original_bad = rank != a.row_join(b).rank()
    possible = c.rank() == c.row_join(residual).rank()
    info = {'values':discussion, 'missing':names, 'feasible':possible,
            'originalFree':None if original_bad else a.cols-rank,
            'forced':[], 'variable':[], 'remaining':None, 'conflict':[], 'inconsistent':original_bad}
    details = []
    if not original_bad:
        remaining = sp.Matrix([sp.Symbol(k) for k in names])
        equations = r',\quad '.join(tex(lhs)+'='+tex(rhs) for lhs,rhs in zip(c*remaining,residual))
        details.append(('按原题顺序代入，只把 '+_names(names)+' 留在左边。',equations))
    if not possible:
        rows, comb, diff = _conflict(a,b) if original_bad else _conflict(c,residual)
        info['conflict'] = rows
        stage = '原方程' if original_bad else '代入后的方程'
        where = '、'.join(str(i) for i in rows)
        details.append((f'将{stage}中第 {where} 式按下面的系数组合，左边全部消去，右边却是 {diff}。',
                        comb+r'\Rightarrow 0='+tex(diff)))
        answer = r'0\ne '+tex(diff)
        if original_bad:
            title = '原方程组本身无解'
            reason = '还没代入你的值，原方程就有矛盾。请先核对题目中的数字和符号。'
        else:
            title = '这些值不能同时成立' if len(known)>1 else '代入后出现矛盾'
            reason = f'原题有解，但代入后第 {where} 式产生矛盾。无论怎样填其余变量都不成立。'
    else:
        reduced,pivots,_ = reduce_rows(c.row_join(residual), c.cols)
        # Verify the entire residual family, not just an arbitrary completion.
        _, free = affine_solution(c,residual,reduced,pivots)
        mutable = a.nullspace()
        fixed = [j for j in known if not any(v[j] for v in mutable)]
        flexible = [j for j in known if j not in fixed]
        info.update(forced=[task.names[i] for i in fixed], variable=[task.names[i] for i in flexible],
                    remaining=len(free))
        title = '这些值可以保留' if fixed and flexible else (
            '所有解都要满足这一步' if fixed else '这是一种可行取法')
        reason = ''
        if fixed:
            reason += _names(info['forced'])+' 在所有解里取值相同。'
        if flexible:
            reason += _names(info['variable'])+' 也可随整组解改变。'
        reason += '接下来求 '+_names(names)+'。'
        reason += f'还剩 {len(free)} 个自由变量。' if free else '按这组取值可以唯一补全。'
        answer = r'\operatorname{rank}(C)=\operatorname{rank}([C,d])='+str(len(pivots))
        details.append(('记剩余未知数的系数为 C，右侧常数为 d。加入 d 后秩不变，没有出现矛盾行。',
                        'C='+tex(c)+r',\quad d='+tex(residual)+r',\quad '+answer))
    return Work('partial_system',title,source,answer,reason,tuple(f for _,f in details),
                issue=not possible,details=tuple(details),partial_trial=info)


def editor(task):
    """Regenerate a short, exact question. Never prefill a computed solution."""
    from .tutor_inputs import _equations

    names = [name.replace('_','') for name in task.names]
    if task.a.rows<2 or not 1<=len(names)<=4:
        return None
    lines = []
    for i,row in enumerate(task.a.tolist()):
        # Preserve a variable even if its entire column disappeared on
        # simplification. The compact form must round-trip exactly.
        expr = ''
        for j,(v,name) in enumerate(zip(row,names)):
            if not v and (i or any(task.a[:,j])):
                continue
            sign = '-' if v < 0 else '+' if expr else ''
            expr += sign + (str(abs(v))+'*' if abs(v)!=1 else '') + name
        lines.append((expr or '0')+'='+str(task.b[i]))
    text = ', '.join(lines)
    try:
        original = _equations(text)
    except (ArithmeticError,ValueError):
        return None
    if (not original or original.names!=task.names or original.a!=task.a or original.b!=task.b
            or len(text)>600):
        return None
    entries = [''] * len(names)
    for j,value in zip(task.positions or range(len(names)),task.trial):
        entries[j] = str(value)
    return {'input':text, 'names':names, 'entries':entries, 'claim':task.system_claim or '解'}


def review_partial(reference, text):
    p = reference['部分取值核对']
    # Partial evidence says nothing about intermediate work or the whole
    # solution. Limit corrections to explicit, unqualified scope errors.
    wrong = []
    if p['原题本身无解']:
        wrong += ['原方程组有解','原方程组有唯一解','原方程组有无穷多解']
    else:
        wrong += ['原方程组无解','方程组无解','该方程组无解']
        if p['原题自由度']:
            wrong += ['原方程组有唯一解','方程组有唯一解']
        else:
            wrong += ['原方程组有无穷多解','方程组有无穷多解']
    if p['能否补全']:
        wrong += ['你的取值无法补全','你写的值不能补全','这个取值不可能成立','你的取值不成立']
        if p['原题自由度']:
            wrong += ['这是唯一解']
    else:
        wrong += ['你的取值可以补全','你写的值可以补全','这一步完全正确']
    for sentence in re.split(r'[。!\n！]',text):
        if re.search('如果|若|假如|是否|吗|[?？]',sentence):
            continue
        statement = re.split(r'[，,：:]',re.sub(r'[\s*]','',sentence),1)[0].rstrip('.')
        if statement in wrong:
            return ('云端结论与代回检验不一致。'+reference['项目']+'。\n\n'
                    +r'\['+p['学生代入']+r'\]'+'\n'+reference['复核']+'\n'
                    +r'\['+reference['结果']+r'\]')
    return None
