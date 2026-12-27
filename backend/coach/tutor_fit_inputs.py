"""Keep named A,b separate from unrelated matrices A,B or vector projections."""
import re
from dataclasses import replace

from .tutor_fit_trial import TRIALS, trial
from .tutor_inputs import Task, _ARRAY, _array

ACTIONS = {
    'system':'Ax=b',
    'normal':'正规方程',
    'least_squares':'最小二乘解',
    'column_projection':'列空间投影',
    'fit_residual':'残差向量',
    'fit_distance':'到列空间的距离',
}
FIT = (set(ACTIONS) - {'system'}) | {'fit_error'} | TRIALS
_A = r'(?:已知|给定|其中)?(?:矩阵)?A='
_B = r'(?:已知|给定|其中)?(?:列?向量)?b='
_SEP = r'[,;；]?'
_DECLARATIONS = re.compile(rf'{_A}@{_SEP}{_B}@(?:\.T)?|{_B}@(?:\.T)?{_SEP}{_A}@')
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
    """Consume two named givens and at most one separately labelled trial."""
    if not text or not (previous or (re.search(r'A\s*=', text) and re.search(r'b\s*=', text))):
        return None
    if re.search(r'A\s*=\s*\([-+.,0-9/ \t]+\)', text):
        return None
    text = re.sub(r'\\hat\s+x(?=\s*=)', 'x̂', text)
    text = re.sub(r'\*\*(?:\\top|\{\\top\})', '.T', text)
    text = re.sub(r'\(([-+.,0-9/ \t]+)\)', r'[\1]', text)
    arrays = []

    def mark(match):
        arrays.append(match[0])
        return '@'

    rest = re.sub(r'\s+', '', _ARRAY.sub(mark, text))
    if len(arrays) > 3:
        return None
    if len(arrays) < 2:
        if not previous or len(text) > (250 if arrays else 100):
            return None
        op = _goal(rest) if not arrays else None
        if not op and not (arrays and re.search(r'x=|x̂|[pr]=|最小二乘|投影|残差|\\hat|精确解|原方程|Ax=b', rest)):
            return None
        from .tutor_inputs import read_task
        prior = read_task(previous[-1], previous[-4:-1])
        if not prior or not prior.fit_pair:
            return None
        if arrays:
            return trial(prior, rest, arrays[0], carried=True)
        return replace(prior, operation=op, carried=True, trial=(), sign_convention=0)

    data = _DECLARATIONS.search(rest)
    if not data:
        return None
    before = rest[:data.start()].rstrip(',;；')
    after = rest[data.end():].lstrip(',;；').rstrip('。?!？')
    if before and after:
        return None
    proposed = arrays.pop(0 if before else -1) if len(arrays) == 3 else None
    a_raw, b_raw = arrays if data[0].index('A=') < data[0].index('b=') else reversed(arrays)
    a, b = _array(a_raw), _array(b_raw)
    if '.T' in data[0] or (b.rows == 1 and not re.match(r'\[\s*\[', b_raw)):
        b = b.T
    if b.shape != (a.rows, 1):
        return None
    pair = Task('fit_data', a, b, tuple(f'x_{i+1}' for i in range(a.cols)), fit_pair=True)
    if proposed:
        return trial(pair, before or after, proposed, carried=False)
    op = _goal(before or after) if before or after else 'fit_data'
    return replace(pair, operation=op) if op else None


def fit_input(task):
    rows = ';'.join(' '.join(map(str, row)) for row in task.a.tolist())
    return 'A=[' + rows + ']，b=(' + ','.join(map(str, task.b)) + ')'
