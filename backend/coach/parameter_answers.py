"""Bounded real affine vector families, without symbolic execution of user input.

A family is checked coefficient by coefficient. In particular a valid value at
t=0 is never sufficient to verify a non-constant family of particular solutions.
"""

from dataclasses import dataclass
import re

import sympy as sp

from .tutor_equations import Side

_SUB = str.maketrans('₁₂₃₄', '1234')
_PARAMETER = re.compile(r'[kstcαβ](?:[1-4])?(?![\d_.])')
_NONZERO = re.compile(r'(?:(?:[,;；]\s*)([kstcαβ][1-4]?)\s*≠\s*0|\(\s*([kstcαβ][1-4]?)\s*≠\s*0\s*\))$')
_REAL = re.compile(
    r'[,;；]\s*((?:[kstcαβ][1-4]?\s*[,、]\s*){0,3}[kstcαβ][1-4]?)\s*(?:∈\s*(?:R|ℝ)|为任意实数|任意)$'
)
_ALLOWED = {'nonzero-null', 'eigenvector', 'basis', 'solution'}


@dataclass(frozen=True)
class Family:
    names: tuple[str, ...]
    offset: sp.Matrix
    directions: sp.Matrix
    claims_general: bool

    def display(self, spec):
        if spec['mode'] == 'basis':
            return self.reading(spec)
        values = []
        if spec['mode'] == 'solution':
            values.append(str(self.offset.tolist()).replace(' ', ''))
        for i, name in enumerate(self.names):
            values.append(name + '*' + str(self.directions[:, i].tolist()).replace(' ', ''))
        condition = '' if spec['mode'] == 'solution' else ',' + self.names[0] + '≠0'
        return spec['target'] + '=' + '+'.join(values) + condition

    def reading(self, spec):
        """Return a displayable representative or the ordered basis columns."""
        value = self.offset if spec['mode'] == 'solution' else self.directions
        return spec['target'] + '=' + str(value.tolist()).replace(' ', '')

    def verify(self, spec):
        from .course_exercises import _matches

        a = sp.Matrix(spec['matrices']['A'])
        mode = spec['mode']
        u = self.directions
        if u.rows != a.cols:
            return False, f'每个向量都要有 {a.cols} 个分量，当前读到 {u.rows} 个。'
        if mode == 'solution':
            rhs = sp.Matrix(spec['matrices']['b'])
            lhs = a * self.offset
            for i, (p, q) in enumerate(zip(lhs, rhs), 1):
                if p != q:
                    return False, f'所有参数取 0 时，第 {i} 个方程左端为 {p}，右端为 {q}。请先检查常数项。'
        if mode == 'eigenvector' or spec.get('parameters', {}).get('space') == 'eigenspace':
            lam = spec['parameters']['eigenvalue']
            a = a - lam * sp.eye(a.rows)
            formula = f'(A−{lam}I)'
        else:
            formula = 'A'
        residual = a * u
        for j, name in enumerate(self.names):
            for i in range(residual.rows):
                if residual[i, j]:
                    return (
                        False,
                        f'把 {name} 的系数向量乘上 {formula} 后，第 {i + 1} 个分量是 {residual[i, j]}，应为 0。检查 {name} 前的分量和符号。',
                    )
        if mode == 'solution':
            if self.claims_general and u.rank() != a.cols - a.rank():
                return (
                    False,
                    '每个参数值都给出一个解，但所写方向还没有覆盖完整解空间。若只交特解，可直接写一个数值向量。',
                )
            return bool(
                _matches(spec, self.offset)
            ), f'常数向量代回得到 b，{len(self.names)} 个参数方向分别代回都得到零向量。参数任取实数均满足方程。'
        if mode == 'basis':
            rank = u.rank()
            needed = a.cols - a.rank()
            if rank != u.cols:
                return (
                    False,
                    f'给出的 {u.cols} 个方向都满足方程，但只有 {rank} 个独立方向。基向量之间不能线性相关。',
                )
            if u.cols != needed:
                return (
                    False,
                    f'给出的方向可代回，但只有 {u.cols} 个。目标空间维数为 {needed}，请检查是否漏掉了自由变量。',
                )
            return bool(
                _matches(spec, u)
            ), f'按 {"、".join(self.names)} 的顺序取系数向量为列。已核对每列、线性无关性和空间维数 {needed}。'
        if not any(u):
            return False, '参数即使非零，系数向量为零时整个向量仍是零向量。题目需要非零向量。'
        return bool(
            _matches(spec, u)
        ), f'取 {self.names[0]} = 1 核对方向向量。它非零且满足方程，乘任意非零实数仍成立。'


def _supported(spec):
    if not spec or spec.get('mode') not in _ALLOWED:
        return False
    if spec['mode'] == 'basis':
        return spec.get('parameters', {}).get('space') in ('kernel', 'eigenspace')
    return True


def _normal(text):
    text = text.replace(r'\alpha', 'α').replace(r'\beta', 'β').replace('!=', '≠').replace('·', '*')
    text = re.sub(r'\\neq?(?![a-zA-Z])', '≠', text)
    text = text.replace(r'\mathbb{R}', 'R').replace(r'\in ', '∈').replace(r'\inR', '∈R')
    text = re.sub(r'(?<=[kstcαβ])([₁₂₃₄])(?![₀-₉])', lambda m: m[1].translate(_SUB), text)
    text = re.sub(r'(?<=[kstcαβ])_(?:\{([1-4])\}|([1-4]))(?![0-9])', lambda m: m[1] or m[2], text).strip()
    text = re.sub(r'[,;；]?[ \t]*\r?\n[ \t]*(?=[kstcαβ][1-4]?\s*(?:≠|∈))', ',', text)
    return text


def _component_form(spec, text):
    """Coordinates may be on several lines. Require every label exactly once."""
    count = len(spec['matrices']['A'][0])
    key = 'x' if spec['mode'] == 'basis' else spec['target']
    named = tuple('xyzw'[:count])
    numbered = tuple(key + str(i + 1) for i in range(count))
    text = re.sub(r'([xvc])_(?:\{([1-4])\}|([1-4]))', lambda m: m[1] + (m[2] or m[3]), text)
    if not 2 <= count <= 4:
        return None
    if text.count('=') == 1 and key == 'x':
        lhs, rhs = text.split('=')
        lhs = re.sub(r'[ \t]+', '', lhs)
        if lhs in ('(' + ','.join(named) + ')', '(' + ','.join(numbered) + ')'):
            return rhs.strip()
        return None
    if text.count('=') != count:
        return None
    parts = re.split(r'[,、;；]\s*|\r?\n+|\s+(?=[xyzwvc][1-4]?\s*=)', text)
    if len(parts) != count:
        return None
    values = {}
    for part in parts:
        label, sep, body = part.partition('=')
        label = label.strip()
        if not sep or not body.strip() or label in values:
            return None
        values[label] = body.strip()
    if set(values) == set(numbered):
        order = numbered
    elif key == 'x' and set(values) == set(named):
        order = named
    else:
        return None
    return '(' + ','.join(values[k] for k in order) + ')'


def _terms(expr):
    """Find signs outside coordinate brackets without merging separate numbers."""
    depth = []
    pos = 1 if expr.startswith(('+', '-')) else 0
    start = 0
    for i, ch in enumerate(expr):
        if ch in '([':
            depth.append(')' if ch == '(' else ']')
            if len(depth) > 8:
                raise ValueError
        elif ch in '])':
            if not depth or depth.pop() != ch:
                raise ValueError
        elif i >= pos and ch in '+-' and not depth:
            yield expr[start:i].strip()
            start = i
    if depth:
        raise ValueError
    yield expr[start:].strip()


def _coords(raw):
    # A tuple is a list of coordinates. Explicit matrix dimensions are binding.
    transposed = raw.endswith('.T')
    if transposed:
        raw = raw[:-2].rstrip()
    if not raw or (raw[0], raw[-1]) not in {('(', ')'), ('[', ']')}:
        raise ValueError
    if raw.startswith('[[') and raw.endswith(']]'):
        rows = re.split(r'\]\s*,\s*\[', raw[2:-2])
        if transposed:
            if len(rows) != 1:
                raise ValueError
            return rows[0].split(',')
        if any(',' in row for row in rows):
            raise ValueError
        return rows
    body = raw[1:-1]
    if re.search('[;；]', body):
        if transposed or ',' in body:
            raise ValueError
        return re.split('[;；]', body)
    return body.split(',')


def _read(expr, names):
    tokens = tuple('x' + str(i + 1) for i in range(len(names)))

    def scalar(text):
        if re.search(r'[^\d.\s()+*/kstcαβ-]', text):
            raise ValueError
        mapped = _PARAMETER.sub(lambda m: tokens[names.index(m[0])], text)
        return Side(mapped, tokens).read()

    total = None
    for index, term in enumerate(_terms(expr)):
        if index >= 6:
            raise ValueError
        # The first opening bracket at depth zero containing vector separators
        # starts the vector. A grouped rational coefficient may precede it.
        begin = None
        depth = 0
        for i, ch in enumerate(term):
            if ch in '([':
                if not depth:
                    begin = i
                depth += 1
            elif ch in '])':
                depth -= 1
            elif ch in ',;；' and depth:
                break
        else:
            raise ValueError
        if begin is None:
            raise ValueError
        factor = term[:begin].strip()
        if factor.endswith('*'):
            factor = factor[:-1].strip()
            if not factor or factor in ('-', '+'):
                raise ValueError
        if factor in ('', '-', '+'):
            factor += '1'
        weight = scalar(factor)
        cells = _coords(term[begin:])
        if not 2 <= len(cells) <= 6 or total and len(total) != len(cells):
            raise ValueError
        values = []
        for cell in cells:
            entry = scalar(cell)
            if entry.variable and weight.variable:
                raise ValueError
            values.append(
                weight.scale(entry.entries[-1]) if weight.variable else entry.scale(weight.entries[-1])
            )
        total = values if not total else [x.plus(y, 1) for x, y in zip(total, values)]
    table = sp.Matrix([f.entries for f in total])
    return table[:, -1], table[:, :-1]


def parse_family(spec, text):
    if not _supported(spec) or not isinstance(text, str) or not 1 <= len(text) <= 550:
        return None
    text = _normal(text)
    mode = spec['mode']
    nz = _NONZERO.search(text)
    domain = _REAL.search(text)
    if nz or domain:
        text = text[: (nz or domain).start()].strip()
    general = bool(re.match(r'^通解', text))
    if general:
        if mode not in ('basis', 'solution'):
            return None
        text = re.sub(r'^通解\s*(?:为|是|[:：])?\s*', '', text)
    if '=' in text and (coordinates := _component_form(spec, text)):
        text = coordinates
    elif '=' in text:
        if text.count('=') != 1:
            return None
        lhs, rhs = text.split('=')
        labels = {spec['target']}
        if mode == 'basis':
            labels = (
                {'x', 'v'}
                if spec['parameters']['space'] == 'eigenspace'
                else {'x', 'c'}
                if spec['target'] == 'N'
                else {'x'}
            )
        if lhs.strip() not in labels:
            return None
        text = rhs.strip()
    names = tuple(dict.fromkeys(_PARAMETER.findall(text)))
    if not 1 <= len(names) <= 4 or spec['target'] == 'c' and any(n.startswith('c') for n in names):
        return None
    if mode in ('nonzero-null', 'eigenvector'):
        if len(names) != 1 or not nz or names[0] != (nz[1] or nz[2]):
            return None
    elif nz:
        return None
    if domain:
        given = re.split(r'\s*[,、]\s*', domain[1])
        if len(given) != len(names) or set(given) != set(names):
            return None
    try:
        offset, dirs = _read(text, names)
    except (ValueError, TypeError, IndexError, AttributeError, ArithmeticError):
        return None
    if mode != 'solution' and any(offset):
        return None
    if mode == 'solution' and not any(dirs):
        return None
    return Family(names, offset, dirs, general)


def collect_family(spec, lines):
    if len(lines) < 2 or not _supported(spec):
        return {}
    for start in range(max(0, len(lines) - 5), len(lines) - 1):
        selected = lines[start:]
        if not all(
            re.match(r'^(?:[+-]|[kstcαβ]\S{0,3}\s*(?:≠|!=|\\ne|∈)|[xyzwvc]\S{0,4}\s*=)', s.strip())
            for s in selected[1:]
        ):
            continue
        combined = '\n'.join(selected)
        if family := parse_family(spec, combined):
            return {**dict.fromkeys(range(start, len(lines) - 1)), len(lines) - 1: family}
    return {}


def family_hint(spec, text):
    if not _supported(spec) or len(text) > 800:
        return ''
    if spec['target'] == 'c' and re.search(r'c_?\{?[1-6]\}?\s*=', text):
        return ''
    raw = _normal(text)
    raw = re.sub(r'^[xvc]\s*=', '', raw)
    if spec['target'] == 'c' and not any(not p.startswith('c') for p in _PARAMETER.findall(raw)):
        return ''
    if not (re.search(r'[,;；]', raw) and re.search(r'[\[(]', raw) and _PARAMETER.search(raw)):
        return ''
    if spec['mode'] in ('eigenvector', 'nonzero-null'):
        return '可直接填非零向量。若带参数，写成 t(各分量)ᵀ，t≠0，参数名称要前后一致。'
    if spec['mode'] == 'basis':
        return '每个自由参数配一个方向向量，用加号相连，例如 s(…)ᵀ+t(…)ᵀ。也可直接按列填基矩阵。'
    return '用逗号分隔坐标。可写常数向量加自由参数乘方向向量，也可直接给出一组数值解。'
