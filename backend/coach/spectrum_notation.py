"""Unambiguous shorthand and exact feedback for the list of all real eigenvalues."""

from dataclasses import dataclass
import re

import sympy as sp

from .engine import parse_value
from .math_input import _assemble, _matrix, _number
from .vector_notation import _INDEX, _parts, _plain

_HEAD = re.compile(r'^(?:特征值(?:集合)?(?:分别)?\s*(?:为|是|[:：=])|(?:L|λ)\s*(?:=|∈))\s*')
_SUBSCRIPT = r'λ(?:_?\{[1-6]\}|_?[1-6])'
_INDEXED = re.compile(
    r'^(\()?(' + _SUBSCRIPT + r'(?:\s*[,、]\s*' + _SUBSCRIPT + r'){1,5})(\))?\s*(?:分别)?(?:=|为|是)\s*(.+)$'
)
_PAIR = re.compile(r'±\s*((?:\d+(?:\.\d+)?|\.\d+)(?:/\d+)?|\(\(\d+\)/\(\d+\)\))')


@dataclass(frozen=True)
class ListReading:
    expression: str = ''
    issue: str = ''


def count_note(order, size):
    return (
        f'按代数重数计算，{order} 阶矩阵应为 {order} 项，当前写了 {size} 项。'
        '重根可按重数重复列出，或在数值后注明“二重”等。'
    )


def read(spec, text):
    """Use only matrix size for parsing. Never use a root to fill another slot."""
    if not spec or spec.get('mode') != 'spectrum' or not text or len(text) > 800:
        return None
    text = re.sub(r'\\in(?![a-zA-Z])', '∈', _plain(text))
    text = re.sub(r'\\pm(?![a-zA-Z])', '±', text)
    text = re.sub(r'(?i)lambda', 'λ', text)
    n = len(spec['matrices']['A'])
    if indexed := _INDEXED.fullmatch(text):
        if bool(indexed[1]) != bool(indexed[3]):
            return None
        labels = [_INDEX.fullmatch(x.strip()) for x in re.split(r'[,、]', indexed[2])]
        if not all(labels):
            return None
        indexes = [int(m[1] or m[2]) for m in labels]
        right = indexed[4].strip().replace('和', ',')
        if right.startswith('(') and right.endswith(')') and len(_parts(right[1:-1])) > 1:
            right = right[1:-1]
        values = _parts(right)
        if not values or not all(_number(v) for v in values):
            return None
        if len(indexes) != len(values):
            return ListReading(issue='左边的下标个数和右边的数值个数不一致，请逐一对应。')
        if sorted(indexes) != list(range(1, n + 1)):
            return ListReading(issue=f'左边应有 {n} 个下标，从 1 开始连续编号，每个下标只出现一次。')
        return ListReading(expression=_assemble(spec, list(zip(indexes, values))))

    values = []
    body = _HEAD.sub('', text, count=1)
    if body.startswith(r'\{') and body.endswith(r'\}'):
        values = _parts(body[2:-2])
    elif body.startswith('{') and body.endswith('}'):
        values = _parts(body[1:-1])
    elif '∈' in text or '集合' in text:
        return None
    elif '和' in body and text.startswith(('特征值', 'λ')) and body != text:
        values = _parts(body.replace('和', ','))
    elif '或' in body:
        # Do not treat a verbal guess or an unlabelled choice as a list.
        if body == text or text.startswith('L') or (text.startswith('λ') and body.startswith('λ')):
            return None
        values = [re.sub(r'^λ\s*=\s*', '', s.strip()) for s in re.split(r'或者?', body)]
    elif pair := _PAIR.fullmatch(body):
        values = [pair[1], '-' + pair[1]]
    else:
        return None
    if not values or len(values) > 6 or not all(_number(v) for v in values):
        return None
    if len({parse_value(v) for v in values}) != len(values):
        return ListReading(issue='这种写法不能确定重复次数。请用逗号列出全部特征值，或标明重数。')
    if len(values) != n:
        return ListReading(issue=count_note(n, len(values)))
    return ListReading(expression=spec['target'] + '=' + _matrix([values]))


def mismatch(a, value):
    """Find the first invalid factor, without disclosing the remaining roots."""
    n = a.rows
    if not isinstance(value, sp.MatrixBase):
        return ('特征值个数', count_note(n, 1)) if getattr(value, 'is_Rational', False) else None
    if value.shape not in ((1, n), (n, 1)):
        if 1 in value.shape:
            return '特征值个数', count_note(n, len(value))
        return '特征值个数', f'请列成一行或一列。按代数重数计算，应为 {n} 项。'
    t = sp.Symbol('t')
    polynomial = sp.Poly(a.charpoly(t).as_expr(), t, domain=sp.QQ)
    rest = polynomial
    used = {}
    for i, root in enumerate(value, 1):
        if root.is_Rational is not True:
            return None
        if rest.eval(root) != 0:
            if root in used:
                why = f'出现次数已超过代数重数。前面已使用 {used[root]} 次，剩余因式不能再除以这个一次因子'
            else:
                residual = polynomial.eval(root)
                why = '代入特征多项式后不为零'
                if len(str(residual)) <= 40:
                    why += f'。按 p(t)=det(tI−A) 计算，p({root})={residual}'
            return '特征值核对', f'第 {i} 个数 {root} {why}。改变排列顺序不影响结果。'
        rest = rest.exquo(sp.Poly(t - root, t, domain=sp.QQ))
        used[root] = used.get(root, 0) + 1
    return None
