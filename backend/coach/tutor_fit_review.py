"""Check explicit claims against the unique fitted point, even if x is not unique.

All model text is untrusted. We read only complete rational literals. No
arithmetic strings, formulas, approximations or model data reach a CAS.
"""
from fractions import Fraction
import re


def fit_facts(task, point):
    return {
        '矩阵': [[str(t) for t in row] for row in task.a.tolist()],
        '投影': [str(t) for t in point],
        '正向残差': [str(t) for t in task.b - point],
        '列满秩': task.a.rank() == task.a.cols,
    }


_Q = r'[+-]?[0-9]{1,32}(?:/[0-9]{1,32})?'
_FRACTION = re.compile(r'\\(?:[dt]?frac)(?:\{([+-]?[0-9]{1,32})\}|([0-9]))(?:\{([0-9]{1,32})\}|([0-9]))(?![0-9])')
_COLUMN = re.compile(r'\\begin\{([pb]?matrix)\}([^{}]{1,420})\\end\{\1\}')
_LIST = rf'{_Q}(?:[,;]{_Q}){{1,3}}'
_VECTOR = rf'(?:\({_LIST}\)|\[{_LIST}\])ᵀ?'
_SQUARE = r'(?:‖(?:r|b-p|p-b|b-Ax|Ax-b)‖(?:_?2)?²|残差平方和|最小误差平方|rᵀr)'
_LHS = (
    r'(?:Aᵀ(?:r|\((?:b-Ax|Ax-b|b-p|p-b)\))|p=Ax|'
    r'(?:r=)?(?:b-Ax|Ax-b|b-p|p-b)|Ax|x|p|残差向量|残差r|残差|r|' + _SQUARE + r')'
)
_CLAIM = re.compile(
    rf'(?<![a-zA-Z0-9_+*/^·ᵀ=<>-])(?P<name>{_LHS})(?P<op>为|是|等于|=|≠|不是|不等于|不为)'
    rf'(?P<value>零向量|零|{_VECTOR}|{_Q})'
    r'(?=$|[。，,！；;、:：!\n]|[.](?!\d))'
)
_NOT_ASSERTION = re.compile(
    r'如果|假如|假设|设想|若|当|例如|比如|举例|算错|误写|错误|误以为|改成|改为|换成|改用|尝试|'
    r'不同于|而非|并非|并不是|未必|不一定|不是说|不是指|不能说|所谓|据说|取另|试试|反例|假定|是否|是不是|能否|你的猜测|你原来|原稿|你写|候选|假使|对比|比较|考虑|'
    r'不应|不可以|不能|不要|不妨|别把|错在|扰动|一个例子|暂取|临时|初始|迭代|近似|精确到|约为|保留|'
    r'误区|误算|有人|反证|不成立|不满足|有误|错解|不正确|不对|不合适|应排除|可以排除|否定|不可能|被否定|'
    r'只有|除非|新(?:的)?残差|新投影|新系数|另一组|假定|另一个|'
    r'(?:令|设|取)(?:x|p|r)=|而不是|不是(?:正确的?|最小二乘|答案|投影|残差|解|[xpr]=|Ax=)|[？?]'
)
_COLUMN_CLAIM = re.compile(
    r'(?:最小二乘解|最优系数|系数向量|系数x)(?:是)?(?P<negative>并不|并非|不)?唯一(?:的)?(?=$|[。，,；;！!\n])'
)
_DEFAULT = re.compile(
    r'(?:按(?:照)?|根据|沿用|采用|使用)你(?:所)?(?:写(?:出)?|选(?:择)?|给(?:出)?|定义|指定|约定)?的'
    r'(?:残差)?(?:符号|方向|约定|定义|写法|记法|减法顺序)[,:：）)]?r=(?:b-Ax|Ax-b|b-p|p-b)'
)


def _clean(text):
    text = text.translate(str.maketrans('（）＝−－，∥', '()=--,‖'))
    text = re.sub(r'\\(?:left|right|bigg?|Bigg?|quad|qquad)(?![a-zA-Z])|(?<!\\)\\[,;!:\s\[\]()$]|\$|\*\*', '', text)
    text = re.sub(r'\\(?:mathbf|boldsymbol|hat)\{([xpArb])\}', r'\1', text)
    text = text.replace('x̂','x').replace(r'\hat x','x').replace(r'\hat{x}','x')
    text = re.sub(r'\^(?:\{(?:\\mathsf\s*\{?T\}?|\\top|T)\}|\\top|T)', 'ᵀ', text)
    text = re.sub(r'\\(?:[lr]?Vert|\|)|\|\|', '‖', text)
    text = text.replace('_{2}', '_2').replace('₂', '_2')
    text = re.sub(r'\^(?:\{2\}|2(?!\d))','²',text)
    text = _FRACTION.sub(lambda m: (m[1] or m[2])+'/'+(m[3] or m[4]), text)
    text = re.sub(r'[ \t\r]+', ' ', text)
    text = re.sub(r'(?<![0-9]) | (?![0-9])', '', text)

    def column(m):
        values = re.split(r'\\\\(?:\[[0-9]{1,2}pt\])?', m[2].strip())
        if 2 <= len(values) <= 4 and all(re.fullmatch(_Q, n.strip()) for n in values):
            return '(' + ','.join(n.strip() for n in values) + ')'
        return m[0]

    text = _COLUMN.sub(column, text)
    return text.replace(r'\neq', '≠')


def _parse(literal):
    if literal in ('零向量', '零'):
        return Fraction(0)
    if literal[0] in '[(':
        return tuple(Fraction(t) for t in re.split('[,;]', literal.rstrip('ᵀ')[1:-1]))
    return Fraction(literal)


def _different(match, a, p, r):
    name, value = match['name'], _parse(match['value'])
    negative = match['op'] in ('≠', '不是', '不等于', '不为')
    if re.fullmatch(_SQUARE, name):
        if isinstance(value, tuple):
            return None
        equal, label = value == sum(v*v for v in r), '残差平方和'
    elif name == 'x':
        # Different coordinates in the same affine solution set are valid.
        if not isinstance(value, tuple) or len(value) != len(a[0]) or negative:
            return None
        image = tuple(sum(x*y for x, y in zip(row, value)) for row in a)
        equal, label = image == p, '系数代回所得的投影'
    elif name.startswith('Aᵀ'):
        if isinstance(value, tuple) and len(value) != len(a[0]):
            return None
        equal, label = (not any(value) if isinstance(value, tuple) else not value), '残差与各列的内积'
    else:
        if not isinstance(value, tuple):
            if value or name == 'r':
                return None
            value = (Fraction(0),) * len(p)
        if len(value) != len(p):
            return None
        if name in ('p', 'p=Ax', 'Ax'):
            equal, label = value == p, '投影向量'
        else:
            forward = name.removeprefix('r=')
            reverse = tuple(-v for v in r)
            if forward in ('b-p','b-Ax'):
                equal, label = value == r, '按 b−Ax 计算的残差'
            elif forward in ('p-b','Ax-b'):
                equal, label = value == reverse, '按 Ax−b 计算的残差'
            elif not negative:
                equal, label = value in (r, reverse), '残差向量'
            else:
                return None
    return label if negative == equal else None


def conflict(evidence, text):
    a = tuple(tuple(map(Fraction, row)) for row in evidence['矩阵'])
    p, r = (tuple(map(Fraction, evidence[key])) for key in ('投影','正向残差'))
    from .fit_statements import grounded
    s = grounded(_clean(text), not any(r), least_squares=True)
    if s is None:
        return '原方程是否能精确满足或残差是否为零的说法'
    for clause in re.split(r'[。！!；]|(?<![0-9])\.(?![0-9])', s):
        if _NOT_ASSERTION.search(clause):
            continue
        for m in _COLUMN_CLAIM.finditer(clause):
            if bool(m['negative']) == evidence['列满秩']:
                return '最小二乘系数是否唯一的说法'
        for match in _CLAIM.finditer(clause):
            try:
                if label := _different(match, a, p, r):
                    return label
            except (ValueError, ZeroDivisionError):
                continue
    return None


def review_fit(reference, text):
    fit = reference['最小二乘核对']
    facts = fit.get('已验数据')
    if not facts:
        return None
    label = conflict(facts, text)
    if label:
        note = f'云端讲解中的{label}与本站验算不一致。下面按题目给出的 A 和 b 重新核对。'
    elif fit['请求'] in ('check_fit','check_x','check_exact','check_projection') and _DEFAULT.search(_clean(text)):
        note = '原稿没有指定残差方向。这里由本站选用 r=b−Ax，换成 Ax−b 时所有分量同时变号。'
    else:
        return None
    explanation = [note, reference['项目'] + '。' + reference['复核']]
    formulas = reference['步骤'][-len(reference['步骤说明']):]
    for caption, formula in zip(reference['步骤说明'], formulas):
        if formula != reference['结果']:
            explanation.append(caption + r'\[' + formula + r'\]')
    result = r'\[' + reference['结果'] + r'\]'
    output = '\n\n'.join([*explanation, result])
    return output if len(output) <= 2400 else '\n\n'.join([*explanation[:2], result])
