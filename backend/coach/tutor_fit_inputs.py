"""Keep named A,b separate from unrelated matrices A,B or vector projections."""
import re
from dataclasses import replace

from .tutor_inputs import Task, _ARRAY, _array

ACTIONS = {
    'system':'Ax=b',
    'normal':'正规方程',
    'least_squares':'最小二乘解',
    'column_projection':'列空间投影',
    'fit_residual':'残差向量',
    'fit_distance':'到列空间的距离',
}
FIT = (set(ACTIONS) - {'system'}) | {'fit_error'}
_A = r'(?:已知|给定|其中)?(?:矩阵)?A='
_B = r'(?:已知|给定|其中)?(?:列?向量)?b='
_SEP = r'[,;；]?'
_DECLARATIONS = re.compile(rf'{_A}@{_SEP}{_B}~(?:\.T)?|{_B}@(?:\.T)?{_SEP}{_A}~')
_SPACE = r'(?:(?:A的?)?列空间|(?:C|Col|col)\(A\))'
_GOALS = {
    'system':r'(?:判断)?(?:方程组)?(?:A\*?x=b|原方程组)(?:是否有解|有解吗)?',
    'least_squares':r'(?:(?:方程组)?A\*?x=b的?)?(?:全部|所有)?最小二乘(?:解|法的解)',
    'normal':r'(?:(?:方程组)?A\*?x=b的?)?(?:最小二乘的?)?(?:正规方程组?|法方程组?)|A\.T\*?A(?:和|与|及|、|,)A\.T\*?b',
    'column_projection':rf'(?:(?:b(?:在|向|到))?{_SPACE}上?的?)?(?:正交)?投影(?:向量)?',
    'fit_residual':r'(?:最小二乘的?)?残差(?:向量)?',
    'fit_distance':rf'(?:b?到{_SPACE}的?)?(?:最短)?距离|最小残差的?范数',
    'fit_error':r'(?:最小二乘的?|最小)?残差平方和',
}
_LEAD = re.compile(r'^(?:那么|那)?(?:再|继续)?(?:请问|帮我|请)?(?:怎么求|如何求|求解|求出|求一下|求|计算一下|计算|算一下|解|写出)?[:：]?')
_TAIL = re.compile(r'(?:呢|是多少|为多少|怎么算|怎么求)?[?？!。]*$')


def _goal(expr):
    expr = _TAIL.sub('', _LEAD.sub('', expr))
    return next((op for op, pattern in _GOALS.items() if re.fullmatch(pattern, expr)), None)


def read_fit(text, previous):
    """Require both givens and consume the entire request before computing."""
    if not text:
        return None
    if not re.search(r'A\s*=', text) or not re.search(r'b\s*=', text):
        if not previous or len(text) > 100:
            return None
        goal = _goal(re.sub(r'\s+', '', text))
        if not goal:
            return None
        from .tutor_inputs import read_task
        prior = read_task(previous[-1], previous[-4:-1])
        return replace(prior, operation=goal, carried=True) if prior and prior.fit_pair else None

    text = re.sub(r'(?<![a-zA-Z0-9_])b\s*=\s*\(([-+.,0-9/ \t]+)\)', r'b=[\1]', text)
    arrays = []

    def mark(match):
        arrays.append(match[0])
        if len(arrays) > 2:
            raise ValueError
        return '@' if len(arrays) == 1 else '~'

    rest = re.sub(r'\s+', '', _ARRAY.sub(mark, text))
    data = _DECLARATIONS.search(rest)
    if not data or len(arrays) != 2:
        return None
    before = rest[:data.start()].rstrip(',;；')
    after = rest[data.end():].lstrip(',;；').rstrip('。?!？')
    if before and after:
        return None
    op = _goal(before or after) if before or after else 'fit_data'
    if not op:
        return None
    a_raw, b_raw = arrays if 'A=@' in data[0] else reversed(arrays)
    a, b = _array(a_raw), _array(b_raw)
    if '.T' in data[0] or (b.rows == 1 and not re.match(r'\[\s*\[', b_raw)):
        b = b.T
    if b.shape != (a.rows, 1):
        return None
    return Task(op, a, b, tuple(f'x_{i+1}' for i in range(a.cols)), fit_pair=True)


def fit_input(task):
    rows = ';'.join(' '.join(map(str, row)) for row in task.a.tolist())
    return 'A=[' + rows + ']，b=(' + ','.join(map(str, task.b)) + ')'
