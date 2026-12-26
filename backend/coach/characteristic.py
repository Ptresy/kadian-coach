"""Bounded exact univariate answers for the characteristic polynomial exercise."""

import ast
from dataclasses import dataclass
import re

import sympy as sp

_TASK = 'characteristic_coefficients'
_T = sp.Symbol('t')
_TOKEN = re.compile(r'\d+(?:\.\d+)?|\.\d+|\*\*|[()+*/t-]|\s+')
_VAR = re.compile('[tλx]')
_LABEL = re.compile(r'(?:[fFpPχφ](?:_A|_\{A\})?\(([tλx])\)|特征多项式|c)')
_LINE = re.compile(r'^特征(多项式|方程)\s*(?:(?:为|是)\s*[:：]?|[:：])\s*')
_NAMES = ('t³ 项', 't² 项', 't 项', '常数项')
_HINTS = (
    '按 det(tI−A) 展开，最高次来自三个对角线上的 t 相乘，系数应为 1。',
    '这一项的系数是迹的相反数。把主对角线上的三个数相加，再整体变号。',
    '这一项的系数来自三个二阶主子式的和。行和列选同一对下标，分别取 12、13、23。',
    '把 t 代成 0，得到 det(−A)。三阶时它等于 −det(A)。',
)
REVERSE_NOTE = '三阶时 det(A−tI) 与 det(tI−A) 相差一个负号，已整体变号后核对。'


def _tokens(body):
    """Insert only unambiguous implicit products, preserving number boundaries."""
    tokens = []
    pos = 0
    for match in _TOKEN.finditer(body):
        token = match[0]
        if match.start() != pos or len(tokens) >= 72:
            raise ValueError
        pos = match.end()
        if token.isspace():
            continue
        prev = tokens[-1] if tokens else ''
        if token in ('t', '(') and (prev.endswith(')') or prev[-1:].isdigit() or prev == 't' and token == '('):
            if len(tokens) > 1 and tokens[-2] == '/':
                raise ValueError  # Ask for explicit parentheses around a quotient.
            tokens.append('*')
        if len(token) > 10:
            raise ValueError
        tokens.append(token)
    if pos != len(body) or 't' not in tokens:
        raise ValueError
    return ' '.join(tokens)


def _expand(body, var):
    src = _tokens(body.replace(var, 't'))
    tree = ast.parse(src, mode='eval')
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError

    def visit(node, depth=0):
        if depth > 14:
            raise ValueError
        if isinstance(node, ast.Name) and node.id == 't':
            return sp.Poly(_T, _T, domain=sp.QQ)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return sp.Poly(sp.Rational(ast.get_source_segment(src, node)), _T, domain=sp.QQ)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            inner = visit(node.operand, depth + 1)
            return -inner if isinstance(node.op, ast.USub) else inner
        if not isinstance(node, ast.BinOp):
            raise ValueError
        a = visit(node.left, depth + 1)
        if isinstance(node.op, ast.Pow):
            b = node.right
            if not isinstance(b, ast.Constant) or type(b.value) is not int or not 0 <= b.value <= 4:
                raise ValueError
            if (not b.value and a.is_zero) or a.degree() * b.value > 4:
                raise ValueError
            result = a**b.value
        else:
            b = visit(node.right, depth + 1)
            if isinstance(node.op, ast.Add):
                result = a + b
            elif isinstance(node.op, ast.Sub):
                result = a - b
            elif isinstance(node.op, ast.Mult):
                if a.degree() + b.degree() > 4:
                    raise ValueError
                result = a * b
            elif isinstance(node.op, ast.Div):
                if b.is_zero or any(isinstance(n, ast.Name) for n in ast.walk(node.right)):
                    raise ValueError
                result = a.mul_ground(1 / b.nth(0))
            else:
                raise ValueError
        if any(abs(k.p) > 10**12 or k.q > 10**12 for k in result.all_coeffs()):
            raise ValueError
        return result

    return visit(tree.body)


@dataclass(frozen=True)
class Polynomial:
    expression: str
    reverse: bool
    equation: bool

    def reason(self):
        intro = REVERSE_NOTE if self.reverse else ''
        subject = '方程左边' if self.equation else '多项式'
        return intro + f'已按 det(tI−A) 的约定展开{subject}，按降幂逐项核对全部系数。'


def _determinant(label, var):
    inner = re.fullmatch(r'det\(([^()]+)\)|\|([^|]+)\|', label)
    if inner:
        argument = (inner[1] or inner[2]).replace('E', 'I').replace(var + '*I', var + 'I')
        if argument == var + 'I-A':
            return 1
        if argument == 'A-' + var + 'I':
            return -1
    return 0


def read(spec, text):
    """Only an explicit reversed determinant changes the sign convention."""
    if not spec or spec.get('task') != _TASK or not 1 <= len(text) <= 360:
        return None
    text = text.replace(r'\lambda', 'λ').replace(r'\chi', 'χ').replace(r'\varphi', 'φ')
    text = text.replace('·', '*').replace('⋅', '*').replace(r'\,', ' ')
    text = text.replace(r'\lvert', '|').replace(r'\rvert', '|').strip()
    if prefix := _LINE.match(text):
        text = text[prefix.end() :]
        if prefix[1] == '方程' and not re.search(r'=\s*0$', text):
            return None
    parts = [part.strip() for part in text.split('=')]
    if len(parts) > 5 or not all(parts):
        return None
    head = re.sub(r'\s+', '', parts[0])
    symbol = None
    if match := _LABEL.fullmatch(head):
        symbol = match[1]
        parts.pop(0)
    variables = set(_VAR.findall(re.sub(r'det\s*\(', '(', ' '.join(parts))))
    if len(variables) != 1 or symbol and symbol not in variables:
        return None
    var = variables.pop()
    convention = _determinant(re.sub(r'\s+', '', parts[0]), var)
    if convention:
        parts.pop(0)
    equation = len(parts) > 1 and parts[-1] == '0'
    if equation:
        parts.pop()
    if not 1 <= len(parts) <= 2:
        return None
    try:
        terms = [_expand(body, var) for body in parts]
    except (ArithmeticError, ValueError, TypeError, SyntaxError, RecursionError, sp.PolynomialError):
        return None
    if len(terms) == 2 and terms[0] != terms[1]:
        return None
    n = len(spec['matrices']['A'])
    poly = -terms[0] if convention == -1 and n % 2 else terms[0]
    if poly.degree() > n:
        return None
    coeffs = [poly.nth(i) for i in range(n, -1, -1)]
    # Keep the canonical row within the numeric reader's literal bounds.
    if any(abs(k.p) > 10**8 or k.q > 10**8 for k in coeffs):
        return None
    row = ','.join(map(str, coeffs))
    return Polynomial(spec['target'] + '=[[' + row + ']]', convention == -1 and n % 2 == 1, equation)


def hint(spec, text):
    if spec and spec.get('task') == _TASK and re.search(r'[tλx]|\\lambda|特征多项式', text):
        return '请用同一个字母写三次多项式，可保留因式。分母只能是非零数。也可按降幂填写四个系数。'
    return ''


def mismatch(spec, value):
    from .engine import parse_value

    expected = parse_value(spec['value'])
    if value.shape != expected.shape:
        return '系数个数', '三次到常数共四项。不存在的幂也要用 0 占位。'
    if value[0] not in (0, 1) and value == expected * value[0]:
        return '整体倍数', (
            '两式的根相同。特征方程两边可同乘非零数，本题要求 det(tI−A) 的系数，'
            f'需要把首项系数从 {value[0]} 化成 1。'
        )
    for i, actual in enumerate(value):
        if expected[i] != actual:
            return _NAMES[i] + '系数' if i < 3 else _NAMES[i], f'你填的是 {actual}。' + _HINTS[i]
    return None
