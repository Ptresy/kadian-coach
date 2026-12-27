"""A proposed coefficient, projection or residual is never a new right side."""
import re
from dataclasses import replace

from .tutor_inputs import _array

TRIALS = {'check_x', 'check_fit', 'check_exact', 'check_projection', 'check_residual'}
_SOLUTION = r'(?:Ax=b的?)?最小二乘解'
_EXACT = r'(?:(?:原方程组?|Ax=b)的?(?:精确)?解|精确解)'
_PROJECTION = r'(?:(?:b在)?(?:A的?)?列空间上?的?)?(?:正交)?投影(?:向量)?'
_RESIDUAL = r'(?:最小二乘的?)?残差(?:向量)?'
_ROLES = (('check_fit', _SOLUTION), ('check_exact', _EXACT),
          ('check_projection', _PROJECTION), ('check_residual', _RESIDUAL))
_PREFIX = re.compile(r'^(?:那么|那)?(?:再|继续)?(?:请问|帮我|请)?(?P<ask>检查|核对|验算|验证|检验|判断)?(?:一下)?'
                     r'(?:我的|我算的|我算出(?:的)?|我得到的|我写的|我算得)?[:：]?')
_CHECK = r'(?:是否正确|正确吗|是对的吗|对吗|对不对|可以吗)'


def _role(text):
    return next((op for op, pattern in _ROLES if re.fullmatch(pattern, text)), None)


def _purpose(expression, carried):
    """Parse both sides of the candidate literal, keeping explicit sign conventions."""
    if expression.count('@') != 1:
        return None
    intro = _PREFIX.match(expression)
    head, tail = expression[intro.end():].rstrip('。？！?!').split('@')
    transposed = tail.startswith('.T')
    tail = tail.removeprefix('.T').removeprefix(',')
    label = head.replace(r'\hat{x}', 'x̂').replace(r'\hat x', 'x̂')
    sign = 0
    if label == 'x=':
        role = 'check_x'
    elif re.fullmatch(r'(?:最小二乘解)?x̂=|最小二乘解x=', label):
        role = 'check_fit'
    elif re.fullmatch(rf'(?:{_PROJECTION})?p=', label):
        role = 'check_projection'
    elif m := re.fullmatch(rf'(?:{_RESIDUAL})?r=(?:(b-Ax|b-p|Ax-b|p-b)=)?', label):
        role = 'check_residual'
        if m[1]:
            sign = 1 if m[1].startswith('b-') else -1
    elif label and label[-1] in '是=为' and (name := _role(label[:-1])):
        role = name
    elif not label:
        role = None
    else:
        return None

    requested = None
    if tail in ('满足Ax=b吗', '是否满足Ax=b', '是否满足Ax=b吗'):
        requested = 'check_exact'
    elif not re.fullmatch(_CHECK, tail) and (m := re.fullmatch(r'(?:是否为|是否是|是不是|是)(.+)', tail)):
        target = m[1].removesuffix('吗')
        requested = _role(target)
        if not requested or not (intro['ask'] or tail.startswith(('是否','是不是')) or tail.endswith('吗')):
            return None
    elif not (re.fullmatch(_CHECK, tail) or (intro['ask'] and not tail)
              or (tail == '吗' and label.endswith('是')) or (carried and tail == '呢')):
        return None
    if requested:
        if role is not None and role != requested and not (
            role == 'check_x' and requested in ('check_fit', 'check_exact')
        ):
            return None
        role = requested
    return (role, sign, transposed) if role else None


def trial(pair, expr, raw, *, carried):
    if not (goal := _purpose(expr, carried)):
        return None
    op, direction, transpose = goal
    value = _array(raw)
    if transpose or (value.rows == 1 and not re.match(r'\[\s*\[', raw)):
        value = value.T
    expected = pair.a.cols if op in ('check_x','check_fit','check_exact') else pair.a.rows
    if value.shape != (expected, 1):
        return None
    return replace(pair, operation=op, trial=tuple(value), sign_convention=direction, carried=carried)
