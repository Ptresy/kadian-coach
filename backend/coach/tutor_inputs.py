"""Read a narrow, unambiguous subset of free questions about small rational matrices."""

from dataclasses import dataclass, replace
import re

import sympy as sp

from .short_steps import clean
from .back_substitution import BackSubstitution
from .tutor_equations import coefficients


@dataclass(frozen=True)
class Task:
    operation: str
    a: sp.Matrix
    b: sp.Matrix | None = None
    names: tuple[str, ...] = ()
    carried: bool = False
    label: str = 'A'
    weights: tuple[sp.Rational, ...] = ()
    named_pair: bool = False
    indeterminate: str = 'λ'
    reverse: bool = False
    eigenvalue: sp.Rational | None = None
    fit_pair: bool = False
    trial: tuple[sp.Rational, ...] = ()
    sign_convention: int = 0
    qr_submission: tuple[str, str] | None = None
    system_claim: str = ''
    positions: tuple[int, ...] = ()
    substitution: BackSubstitution | None = None


_BLOCK = re.compile(r'提示|不[要给用必]|别|只需|仅|思路|判断|是否|证明|对不对|反例|能否|假设|如果|若|取值|模仿')
_NUM = r'(?:[0-9]{1,5}(?:\.[0-9]{1,4})?|\.[0-9]{1,4})(?:/[0-9]{1,5})?'
_ARRAY = re.compile(r'\[\s*\[[^\[\]]+\](?:\s*,\s*\[[^\[\]]+\])*\s*\]|\[[^\[\]]+\]|\([^()\[\]]*;[^()\[\]]+\)')
_OMIT = re.compile(
    r'请问|帮我|如何计算|计算一下|怎么求|如何求|求一下|计算|求出|求解|请|求|已知|给定|是多少|等于多少|为多少|怎么算|多少|算一下|的|呢|[\s。？?，,：:!！]'
)
_QR_FACTOR = re.compile(r'^(?:那么|那)?(?:它的?|对应的?)?(?:请)?(?:求出|求|给出|写出|查看|看)?(?:矩阵)?([QR])(?:矩阵)?(?:是多少|是什么|怎么算|怎么求)?呢?[?？。]?$')
_OPS = {
    'qr': r'(?:紧凑|经济型|薄|简化)?(?i:QR)\s*(?:分解|因式分解)?',
    'orthonormal': r'(?:列空间的?)?(?:一组)?(?:标准正交基|规范正交基|单位正交基)|(?:列向量的?)?(?:标准正交化|正交单位化)',
    'orthogonalize': r'(?:列空间的?)?(?:一组)?正交基|(?:列向量的?)?(?:(?:施密特|施米特|格拉姆[-·]?施密特|(?i:gram[- ]?schmidt))的?)?正交化',
    'det': '行列式(?:的值)?|det',
    'rank': '秩|rank|r|R',
    'inverse': r'逆矩阵|逆|求逆|inv|\*\*-1',
    'transpose': r'转置|transpose|\.T',
    'trace': '迹|trace|tr',
    'ata': '转置乘自身',
    'aat': '自身乘转置',
    'square': r'平方|二次方|\*\*2',
    'cube': r'立方|三次方|\*\*3',
    'characteristic': '特征多项式|charpoly',
    'characteristic_equation': '特征方程',
    'spectrum': '所有特征值|特征值|特征根',
    'eigenvectors': r'(?:所有|全部)?(?:特征[值根](?:和|与|及|、|,|以及)(?:其)?(?:对应的?)?)?特征向量|特征空间的?(?:一组)?基',
    'diagonalize': '相似对角化|对角化',
    'nullspace': r'(?:零空间|核空间)(?:的?(?:一组)?基)?|基础解系(?:和通解|与通解|及通解)?|nullspace|null|ker',
    'rref': '化为行最简形|行最简形|行最简阶梯形|最简行阶梯形|rref',
}


def _scalar(literal):
    if not re.fullmatch(r'[+-]?' + _NUM, literal):
        raise ValueError
    numerator, _, denominator = literal.partition('/')
    if denominator and int(denominator) == 0:
        raise ValueError
    # Only decimal digits and a leading sign can reach Rational, never a formula.
    value = sp.Rational(numerator) / int(denominator or 1)
    if abs(value.p) > 10000 or value.q > 10000:
        raise ValueError
    return value


def _array(s):
    body = s[1:-1].replace('\r\n', '\n').replace('\r', '\n').replace('；', ';')
    if re.search(r'(?:^|[;\n\t]) *\t|\t *(?:$|[;\n])', body):
        raise ValueError
    body = body.strip()
    if body.startswith('[') and body.endswith(']'):
        lines = re.split(r'\]\s*,\s*\[', body[1:-1])
        if any('\n' in line.strip() for line in lines):
            raise ValueError
    else:
        lines = re.split(r';[ \t]*\n|[;\n]', body)
    if not 1 <= len(lines) <= 4:
        raise ValueError
    rows = []
    for line in lines:
        items = line.split(',') if ',' in line else line.split()
        if not 1 <= len(items) <= 4 or (rows and len(items) != len(rows[0])):
            raise ValueError
        rows.append([_scalar(n.strip()) for n in items])
    return sp.Matrix(rows)


def _op(value, variable):
    compact = _OMIT.sub('', value).removeprefix('矩阵')
    if variable in ('A', 'B'):
        if compact in (variable + '.T' + variable, variable + '.T*' + variable):
            return 'ata'
        if compact in (variable + variable + '.T', variable + '*' + variable + '.T'):
            return 'aat'
    # The explicit zero right side is essential. A nonzero or unknown b
    # cannot be discarded when a student asks about a particular system.
    prefix = r'(?:解)?(?:齐次(?:线性)?方程组)?'
    equation = re.escape(variable) + r'\*?[xX]=0'
    goal = r'(?:通解|基础解系(?:(?:和|与|及|、)通解)?)?'
    if re.fullmatch(prefix + equation + goal, compact):
        return 'nullspace'
    for op, root in _OPS.items():
        marker = re.sub(root, '#', value)
        if marker.count('#') != 1:
            continue
        marker = _OMIT.sub('', marker).replace('矩阵', '')
        if op in ('qr', 'orthogonalize', 'orthonormal'):
            marker = re.sub(r'^(?:给出|写出|对|将|把|给)?(?:其)?', '', marker)
            marker = re.sub(r'(?:进行|做|作|做一次|化为|求一组)#$', '#', marker)
            marker = re.sub(r'列向量#$', '#', marker)
        if marker in {'#', '#' + variable, variable + '#', '#(' + variable + ')'}:
            return op
    return None


_OP_START = re.compile(r'^(?:请问|帮我|请)?(?:求出|求解|求|计算一下|计算|算一下)?(?:矩阵)?[:：]?')
_PAIR = re.compile(r'(?:已知|给定)?(?:矩阵)?([AB])=@[,;；]?(?:矩阵)?([AB])=~')
_TERM = r'(?:(' + _NUM + r')\*?)?([AB])(?:/([0-9]{1,5}))?'
_SUM = re.compile(r'([+-]?)' + _TERM + r'([+-])' + _TERM)


def _pair_task(rest, left, right):
    """Read two complete declarations or a literal two-matrix expression.

    Never remove words or decimal separators between digits of a coefficient.
    Keep the operand order, including B-A and BA when A was declared first.
    """
    if re.search(r'(?<=[\d.])\s+(?=[\d.])', rest):
        return None
    text = re.sub(r'\s+', '', rest).rstrip('。?？!')
    data = _PAIR.search(text)
    if data:
        if data[1] == data[2]:
            return None
        operands = {data[1]: left, data[2]: right}
        before = text[: data.start()].rstrip(',;；')
        after = text[data.end() :].lstrip(',;；')
        if before and after:
            return None
        if not before and not after:
            return Task('pair', operands['A'], operands['B'], label='AB', named_pair=True)
        expression = before or after
    else:
        if re.search(r'[AB]', text):
            return None
        operands = {'A': left, 'B': right}
        expression = text.replace('@', 'A').replace('~', 'B')
    expression = _OP_START.sub('', expression)
    if not data and expression in ('AB', 'BA'):
        return None
    if expression in ('AB', 'BA', 'A*B', 'B*A'):
        order = expression.replace('*', '')
        return Task('product', operands[order[0]], operands[order[1]], label=order, named_pair=bool(data))
    match = _SUM.fullmatch(expression)
    if not match or match[3] == match[7]:
        return None
    first, second = match[3], match[7]

    def coefficient(sign, number, divisor):
        value = _scalar(sign + (number or '1'))
        if divisor is not None:
            if int(divisor) == 0:
                raise ValueError
            value = _scalar(str(value / int(divisor)))
        return value

    coeffs = tuple(coefficient(match[i], match[i + 1], match[i + 3]) for i in (1, 5))
    return Task(
        'combination',
        operands[first],
        operands[second],
        label=first + second,
        weights=coeffs,
        named_pair=bool(data),
    )


_FIXED_VALUE = re.compile(
    r'(?:(?:特征[值根]\s*)?λ(?:_?[1-4]|_\{[1-4]\}|[₁-₄])?\s*(?:=|为|取)|特征[值根]\s*(?:为|是|取|=)?)'
    r'\s*([+-]?' + _NUM + ')'
)
_FIXED_GOAL = (
    r'(?:(?:全部|所有|任意|一个|一组)?(?:非零)?特征向量|特征空间(?:一组基|基|维数)?|几何重数)'
)


def _eigen_text(value):
    text = re.sub(r'\\?lambda', 'λ', value, flags=re.I)
    text = re.sub(r'([+-])[ \t]+(?=[0-9.])', r'\1', text)
    return re.sub(r'(?<=\d)[ \t]*/[ \t]*(?=\d)', '/', text)


def _target(value, variable):
    """Read exactly one numeric eigenvalue and one goal, without guessing an omitted condition."""
    text = _eigen_text(value)
    match = _FIXED_VALUE.search(text)
    if not match:
        return None
    marker = _OMIT.sub('', text[:match.start()] + '#' + text[match.end():]).replace('矩阵', '')
    marker = marker.removeprefix('只')
    # A literal matrix must belong to this question. A named matrix may be
    # supplied in a separate assignment or in the preceding student turn.
    if (variable == '@' and marker.count('@') != 1) or marker.count(variable) > 1:
        return None
    prefix = re.escape(variable)
    front = r'(?:当|在|属于|对应于?)?#(?:时|下)?(?:所?对应于?)?'
    direct = prefix + '?' + front + _FIXED_GOAL
    reversed_question = front + prefix + _FIXED_GOAL
    trailing = prefix + '?' + _FIXED_GOAL + r'(?:对应于?|属于)#'
    if not re.fullmatch('|'.join((direct, reversed_question, trailing)), marker):
        return None
    return _scalar(match[1])


def _single(value, variable, a, *, carried=False):
    label = 'A' if variable == '@' else variable
    if (root := _target(value, variable)) is not None:
        return Task('eigenspace', a, label=label, carried=carried, eigenvalue=root)
    if op := _op(value, variable):
        return Task(op, a, label=label, carried=carried)
    # Preserve both the variable and the order of subtraction in an explicit
    # determinant. A different matrix name or an extra clause vetoes the task.
    compact = _OMIT.sub('', value).replace(r'\lambda', 'λ')
    compact = compact.replace(r'\lvert', '|').replace(r'\rvert', '|')
    match = re.fullmatch(r'(?:det\(([^()]+)\)|\|([^|]+)\|)(=0)?', compact)
    if not match:
        return None
    inner = match[1] or match[2]
    for symbol in ('t', 'λ', 'x'):
        factor = symbol + 'I'
        arg = inner.replace('E', 'I').replace(symbol + '*I', factor)
        if arg in (factor + '-' + variable, variable + '-' + factor):
            op = 'characteristic_equation' if match[3] else 'characteristic'
            return Task(op, a, carried=carried, label=label,
                        indeterminate=symbol, reverse=arg.startswith(variable))
    return None


def _matrices(text):
    matrices = []

    def found(match):
        if len(matrices) >= 2:
            raise ValueError
        matrices.append(_array(match[0]))
        return '@' if len(matrices) == 1 else '~'

    rest = _ARRAY.sub(found, text).strip()
    if not matrices or re.search(r'[\[\]]', rest):
        return None
    left = matrices[0]
    if len(matrices) == 2:
        right = matrices[1]
        if pair := _pair_task(rest, left, right):
            return pair
        compact = _OMIT.sub('', rest).replace('矩阵', '')
        if compact == '@*~':
            return Task('product', left, right, label='AB')
        for first, second in (('A', 'B'), ('B', 'A')):
            operands = {first: left, second: right}
            data = first + '=@' + second + '=~'
            for product in ('AB', 'BA'):
                order = '*'.join(product)
                if compact in {data + order, order + data, data + product, product + data}:
                    return Task(
                        'product', operands[product[0]], operands[product[1]], label=product, named_pair=True
                    )
        return None
    match = re.search(r'([AB])\s*=\s*@', rest)
    var = match[1] if match else '@'
    if match:
        rest = rest[: match.start()] + rest[match.end() :]
    bare = re.sub(r'\s+', '', rest)
    if re.fullmatch(r'(?:已知|给定)?(?:矩阵)?[:：]?' + ('' if match else '@') + r'[,。]?', bare):
        return Task('given', left, label=var if match else 'A')
    return _single(rest, var, left)


def _equations(text):
    text = re.sub(
        r'^(?:请|帮我)?(?:求解|解一下|解|计算|算一下|求)?(?:下列|下面的|这个)?(?:线性)?(?:方程组)?\s*[:：]?\s*',
        '',
        text,
    )
    text = re.sub(
        r'\s*[,，]?\s*(?:的解|怎么解|求解|求通解|求\s*x\s*[,和]\s*y(?:\s*的值)?)?[?？。]?\s*$',
        '',
        text,
    )
    if text.startswith(r'\{') and text.endswith('.'):
        text = text[2:-1].strip()
    env = re.fullmatch(r'\\begin\{(cases|aligned|array)}(.*)\\end\{\1}', text, re.S)
    if env:
        text = re.sub(r'&\s*=', '=', env[2])
        if env[1] == 'array':
            text = re.sub(r'^\s*\{[lcr]{1,2}}', '', text)
    text = text.replace(r'\\', ';').replace('·', '*')
    text = re.sub(r'x_\{([1-4])\}|x_([1-4])', lambda m: 'x' + (m[1] or m[2]), text)
    lines = re.split(r'[,;；]\s*|\r?\n+', text.strip())
    if not 2 <= len(lines) <= 4 or any(s.count('=') != 1 for s in lines):
        return None
    return Task('system', *coefficients(lines))


def _plain(question, *, numeric_tuple=False, orthogonal=False):
    # A complete diagonalizability question has an exact answer. Keep the
    # normal exclusions for all other predicates and for hint-only requests.
    if isinstance(question, str) and len(question) <= 800:
        question, matched = re.subn(
            r'(?:(?:是否可(?:以)?|能否|可否)(?:相似)?对角化|(?:可以|可|能)(?:相似)?对角化吗)',
            '相似对角化',
            question,
        )
        if matched == 1:
            question = re.sub(r'^\s*(?:请)?判断', '', question)
    if (
        not isinstance(question, str)
        or not 1 <= len(question) <= 800
        or _BLOCK.search(re.sub('判断|是否', '', question) if orthogonal else question)
        or any(t in question for t in ('@', '~', '#'))
    ):
        return ''
    value = re.sub(r'\\left\[\s*(\\begin\{matrix\}.*?\\end\{matrix\})\s*\\right\]', r'\1', question, flags=re.S)
    value = re.sub(
        r'\\begin\{vmatrix\}(.*?)\\end\{vmatrix\}', r'det(\\begin{matrix}\1\\end{matrix})', value, flags=re.S
    )
    value = re.sub(r'(?<!\|)\|([ +.,0-9/\-]+(?:[;；][ +.,0-9/\-]+)+)\|(?!\|)', r'det([\1])', value)
    # Paired fences only. A missing end must not turn into an apparent solution.
    value = re.sub(
        r'\\\((.+?)\\\)|\\\[(.+?)\\\]|\$\$(.+?)\$\$|\$([^$\n]+)\$',
        lambda m: ' ' + next(x for x in m.groups() if x) + ' ',
        value,
        flags=re.S,
    )
    value = re.sub(r'\\\\\[\d{1,2}(?:pt|px)]', r'\\\\', value)
    value = value.replace(r'\dfrac', r'\frac').replace(r'\tfrac', r'\frac')
    if re.search(r'[0-9.]\s*\\frac', value):
        return ''
    value = re.sub(r'\\frac([0-9])([0-9])(?![0-9.])', r'\\frac{\1}{\2}', value)
    if numeric_tuple or '[' in value or re.search(r'\\begin\{[pb]?matrix}', value) or re.search(r'λ|\\lambda|特征[值根]', value):
        value = re.sub(r'\\frac\{(-?\d+)\}\{(\d+)\}', r'\1/\2', value)
    value = clean(value.replace('⁻¹', '^-1'))[0].strip()
    value = re.sub(r'^请(?:给出|写出)', '求', value)
    value = re.sub(r'\s*=\s*[?？]$', '', value)
    # Only remove explicit requests about the style of an explanation.
    # Extra mathematical conditions always veto a calculation.
    value = re.sub(
        r'\s*(?:(?:,\s*并?|并)(?:请)?(?:给出|写出)?(?:详细步骤|详细解答|详细过程|消元过程|消元步骤|求解过程|解题过程)|\(用初等行变换\))[。?？]?$',
        '',
        value,
    )
    return value.strip()


_AGAIN = re.compile(
    r'请从上次讲完的最后一步继续,补完后面的推导和结论|'
    r'把刚才的计算逐步展开,解释每一步的依据|这道题算完后,怎样用另一种方法快速自检|'
    r'求详细(?:步骤|过程)|(?:请)?(?:展开步骤|写出详细步骤|给出详细过程|复核上面的计算|再算一遍|能再详细一点吗)'
)


def _recheck(text, previous):
    """Only replay an exact computation. Never treat an AI answer as source data."""
    if not previous:
        return None
    text = _eigen_text(text).rstrip('。?？!！').strip()
    if _AGAIN.fullmatch(re.sub(r'\s+', '', text)):
        prior = read_task(previous[-1], previous[-4:-1])
        if prior and prior.operation not in ('given', 'pair', 'vectors', 'fit_data'):
            return replace(prior, carried=True)
        return None
    follow = re.fullmatch(r'(?:那)?(?:我写的)?(?:这个|该)向量\s*(?:对应于?|属于)\s*(.+)', text)
    if not follow:
        return None
    target = follow[1].removesuffix('吗').strip()
    root = None
    if target not in ('哪个特征值', '什么特征值', '哪个特征根'):
        fixed = _FIXED_VALUE.fullmatch(target)
        if not fixed:
            return None
        root = _scalar(fixed[1])
    prior = read_task(previous[-1], previous[-4:-1])
    if prior and prior.operation == 'candidate':
        return replace(prior, eigenvalue=root, carried=True)
    return None


def read_task(question, previous=()):
    """An unrecognized clause vetoes the whole calculation, never just the clause."""
    try:
        if isinstance(question, str) and 'Q' in question and 'R' in question and re.search(r'[QR]\}?\s*[=＝]', question):
            from .tutor_qr_trial import read_trial
            return read_trial(question, previous)
        from .tutor_candidate import read_candidate
        if candidate := read_candidate(question, previous):
            return candidate
        from .tutor_vectors import read_vectors
        if vectors := read_vectors(question, previous):
            return vectors
        text = _plain(question)
        from .tutor_fit_inputs import read_fit
        # These predicates must match the entire fit grammar. They do not
        # bypass the general question filter for other calculations.
        prompt = text
        if isinstance(question, str) and re.search(r'是否|判断|对不对|\\(?:d|t)?frac', question):
            prompt = _plain(question.replace('对不对', '对吗'), numeric_tuple=True, orthogonal=True)
        if fit := read_fit(prompt, previous):
            return fit
        from .tutor_system_trial import read_system_trial
        if answer := read_system_trial(prompt, previous):
            return answer
        if not text:
            return None
        if repeated := _recheck(text, previous):
            return repeated
        if '[' in text or re.search(r'\([^()=]*[;；][^()=]*\)', text):
            return _matrices(text)
        target = bool(_FIXED_VALUE.search(_eigen_text(text)))
        if '=' in text and not (previous and (target or 'det' in text or '|' in text or r'\lvert' in text)):
            return _equations(text)
        factor = _QR_FACTOR.fullmatch(re.sub(r'\s+', '', text))
        if previous and (target or factor or re.search(r'那|它|再求|这个矩阵|刚才|上面|原矩阵|该矩阵|继续求|[AB]|(?i:QR)|正交化|正交基|正交单位化', text)):
            # Resolve only a contiguous chain of requests about the same original
            # matrix. No assistant text, guesses across a topic change or label swaps.
            prior = read_task(previous[-1], previous[-4:-1])
            if prior and prior.named_pair:
                # Only carry named A,B into another explicit two-operand expression.
                # The immediately preceding operation may have reversed the order.
                expr = re.sub(r'^(?:那么|那)?(?:再|继续)?', '', text)
                expr = re.sub(r'呢?[?？。]?$', '', expr).strip()
                if 'A' not in expr or 'B' not in expr:
                    return None
                pair = _pair_task(prior.label[0] + '=@,' + prior.label[1] + '=~,' + expr, prior.a, prior.b)
                return replace(pair, carried=True) if pair else None
            if factor and prior and prior.operation in ('qr','qr_q','qr_r'):
                return replace(prior, operation='qr_'+factor[1].lower(), carried=True)
            if prior and (prior.operation in _OPS or prior.operation in ('given', 'ata', 'aat', 'eigenspace', 'candidate', 'qr_q', 'qr_r', 'check_qr')):
                marker = re.sub(r'那么|那|它|这个矩阵|刚才|上面|原矩阵|该矩阵', '', text)
                marker = re.sub(r'(?:再|继续)求', '求', marker)
                if prior.operation in ('eigenspace', 'candidate') and _FIXED_VALUE.fullmatch(
                    _eigen_text(re.sub(r'呢?[?？。]?$', '', marker.strip()).strip())
                ):
                    marker += '对应的特征向量'
                return _single(marker, prior.label, prior.a, carried=True)
    except (ValueError, ArithmeticError, TypeError, IndexError, AttributeError):
        return None
    return None
