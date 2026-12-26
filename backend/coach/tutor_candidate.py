"""Check one explicitly supplied eigenvector, without substituting a basis vector."""

import re
import sympy as sp

from .tutor_inputs import _ARRAY, _FIXED_VALUE, Task, _array, _eigen_text, _plain, _scalar, read_task
from .tutor_work import Work, tex

# The names ~, @ and # cannot occur in student input (_plain rejects them).
_VECTOR = re.compile(
    r'(?:(?P<var>[vxξ])\s*=\s*|向量\s*|(?=\([-+.,0-9/\s]+\)(?:\.T)?\s*(?:是|能)))'
    r'(?P<coords>' + _ARRAY.pattern + r'|\([^()\[\]]+\))(?P<transpose>\s*\.T)?'
)
_SOURCE = re.compile(r'(?:([AB])\s*=\s*)?(' + _ARRAY.pattern + ')')
_CHECK = r'(?:对吗|对不对|正确吗|是否正确|行吗|可以吗|成立吗)'
_PRIOR = {
    'given',
    'spectrum',
    'eigenvectors',
    'diagonalize',
    'eigenspace',
    'characteristic',
    'characteristic_equation',
    'candidate',
}


def _column(literal, transpose):
    matrix = _array(literal)
    # Parentheses or one flat list are coordinate notation. A nested
    # matrix or a literal vertical vector preserves its stated orientation.
    if transpose or (matrix.rows == 1 and not re.match(r'\[\s*\[', literal)):
        matrix = matrix.T
    if matrix.cols != 1:
        raise ValueError
    return matrix


def read_candidate(question, previous):
    """Consume every condition, and inherit only from the last relevant turn."""
    if (
        not isinstance(question, str)
        or len(question) > 800
        or not re.search(r'[vxξ]\s*[=＝]|向量', question)
        or not re.search(r'吗|呢|是否|是不是|对不对|判断|检查|核验|验算|验证', question)
    ):
        return None
    # Allow yes/no wording only in this grammar. All other exclusions from
    # _plain still apply, including requests for hints or a proof.
    text = re.sub(r'(?:请)?判断', '核验', question.strip(), count=1)
    text = (
        text.replace('是否为', '是不是')
        .replace('是否是', '是不是')
        .replace('是否正确', '正确吗')
        .replace('对不对', '对吗')
    )
    text = _eigen_text(_plain(text, numeric_tuple=True))
    if not text:
        return None
    vector = _VECTOR.search(text)
    if not vector or (not vector['var'] and '特征向量' not in text):
        return None
    v = _column(vector['coords'], vector['transpose'])
    text = text[: vector.start()] + '~' + text[vector.end() :]
    matrix = _SOURCE.search(text)
    if matrix:
        label = matrix[1] or 'A'
        a = _array(matrix[2])
        text = text[: matrix.start()] + '@' + text[matrix.end() :]
    elif previous:
        prior = read_task(previous[-1], previous[-4:-1])
        if not prior or prior.operation not in _PRIOR:
            return None
        a, label = prior.a, prior.label
    else:
        return None
    if a.rows != a.cols or v.rows != a.rows:
        return None
    root = None
    fixed = _FIXED_VALUE.search(text)
    if fixed:
        root = _scalar(fixed[1])
        text = text[: fixed.start()] + '#' + text[fixed.end() :]
    marker = re.sub(r'[\s,，：:；;]', '', text).rstrip('。？！?!')
    marker = re.sub(r'^(?:请问|帮我|请|那么|那)?(?:已知|给定)?', '', marker)
    marker = marker.replace('矩阵@', '@')
    # Only discard a complete matrix assignment in a data position.
    if marker.startswith('@'):
        marker = marker[1:]
    elif marker.startswith('#@'):
        marker = '#' + marker[2:]
    elif marker.startswith('核验@'):
        marker = '核验' + marker[3:]
    marker = re.sub(r'^(?:请|帮我|那)?(?=核验|检查|验算|验证|~)', '', marker)
    marker = re.sub(r'(?:我写的?|我算出?的?|我得到的?|我?[取用])~', '~', marker)
    marker = marker.replace('~这样写', '~').replace('~这样', '~')
    name = r'(?:' + label + '|@|这个矩阵|该矩阵|原矩阵)'
    context = rf'(?:{name}的?)?'
    at = r'(?:当|在|对应于?|属于)?#(?:时|下)?(?:所?对应于?)?的?'
    what = rf'(?:{at})?{context}(?:{at})?(?:一个)?特征向量'
    predicate = rf'(?:{at})?~(?:是不是|是|能作(?:为)?){what}吗?'
    # A bare assertion needs an explicit check request. A bare v=... or
    # v=...对吗 only carries a specific value from a directly related question.
    if '特征向量' in marker:
        if not (
            marker.startswith(('核验', '检查', '验算', '验证')) or '是不是' in marker or marker.endswith('吗')
        ):
            return None
        if not re.fullmatch(
            rf'(?:核验|检查|验算|验证)?(?:{predicate}|{what}~(?:{_CHECK})?|~是{what}{_CHECK})', marker
        ):
            return None
    else:
        if not re.fullmatch(
            rf'(?:(?:{at})?~(?:#)?(?:{_CHECK}|呢)|~(?:对应于?|属于)#吗|(?:核验|检查|验算|验证)(?:{at})?~#?)',
            marker,
        ):
            return None
        if root is None:
            if matrix or prior.operation not in ('eigenspace', 'candidate') or prior.eigenvalue is None:
                return None
            root = prior.eigenvalue
    if '@' in marker and (not matrix or matrix[1]):
        return None
    return Task('candidate', a, v, (vector['var'] or 'v',), label=label, carried=not matrix, eigenvalue=root)


def _tuple(column):
    return '(' + ','.join(tex(x) for x in column) + r')^{\mathsf T}'


def _factor(value):
    return '(' + tex(value) + ')' if value < 0 else tex(value)


def verify_vector(task):
    """A nonzero coordinate determines the sole possible ratio, even if it is zero."""
    a, v, root = task.a, task.b, task.eigenvalue
    if a.rows != a.cols or v.shape != (a.cols, 1):
        return None
    actual = a * v
    var = task.names[0]
    symbol = r'\xi' if var == 'ξ' else var
    name = task.label
    product = name + symbol
    source = name + '=' + tex(a) + r',\quad ' + symbol + '=' + _tuple(v)
    if root is not None:
        source += r',\quad \lambda=' + tex(root)
    pattern = product + r'=\lambda ' + symbol
    start = product + '=' + _tuple(actual)
    details = []
    pivot = next((i for i, entry in enumerate(v) if entry), None)
    if pivot is None:
        return Work(
            'candidate',
            '零向量不能作特征向量',
            source,
            pattern + '=0',
            '等式对任何 λ 都成立，但特征向量必须非零。不能从零向量确定特征值。',
            (start,),
            details=(('先检查非零条件。', symbol + '=0'),),
            issue=True,
        )
    details.append(('用原矩阵左乘你给出的非零列向量。', start))
    ratio = actual[pivot] / v[pivot]
    if root is None:
        root = ratio
        steps = rf'\lambda=\frac{{{tex(actual[pivot])}}}{{{tex(v[pivot])}}}={tex(root)}'
        details.append((f'第 {pivot + 1} 个分量非零。若方向成立，只有这个倍数可能满足全部分量。', steps))
    scaled = root * v
    details.append((f'把每个分量都乘以 {root}，包括为零的分量。', r'\lambda ' + symbol + '=' + _tuple(scaled)))
    delta = actual - scaled
    if delta != (a - root * sp.eye(a.rows)) * v:
        raise ValueError
    first = next((i for i, entry in enumerate(delta) if entry), None)
    if first is None:
        title = '核验通过 · 特征向量'
        reason = f'向量非零，全部 {a.rows} 个分量都成立，对应特征值为 {root}。这个向量的任意非零倍数也成立。'
        answer = product + '=' + tex(root) + symbol + r',\quad ' + symbol + r'\ne0'
        details.append(('两边逐项相减，差向量为零。', product + r'-\lambda ' + symbol + '=' + _tuple(delta)))
    else:
        i = first
        different = root != ratio and actual == ratio * v
        title = '特征值不对应' if different else '代入后不成立'
        reason = f'第 {i + 1} 行不相等。左边是 {actual[i]}，右边是 {scaled[i]}。'
        if different:
            reason += f'向量确实是特征向量，但对应的是 {ratio}，与指定的 {root} 不同。'
        elif task.eigenvalue is None:
            reason += f'用第 {pivot + 1} 个分量确定的唯一可能倍数 {root} 不满足全部分量，所以它不是特征向量。'
        else:
            reason += f'这个向量不满足指定的 λ={root}。'
        answer = rf'({product})_{{{i + 1}}}={tex(actual[i])}\ne {tex(scaled[i])}=(\lambda {symbol})_{{{i + 1}}}'
        terms = '+'.join(_factor(a[i, j]) + r'\cdot ' + _factor(v[j]) for j in range(a.cols))
        details.append((f'把第 {i + 1} 行和向量逐项相乘后相加。', terms + '=' + tex(actual[i])))
        details.append(('只要一行不相等，这个等式就不成立。', answer))
        if different:
            details.append(
                (
                    '把对应的特征值代回，核对每个分量。',
                    product + '=' + tex(ratio) + symbol + '=' + _tuple(actual),
                )
            )
    return Work(
        'candidate',
        title,
        source,
        answer,
        reason,
        tuple(expr for _, expr in details),
        details=tuple(details),
        issue=first is not None,
        comparison=tuple((str(left), str(right)) for left, right in zip(actual, scaled)),
    )
