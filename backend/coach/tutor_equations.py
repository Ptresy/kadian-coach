"""Small, bounded parser for the two sides of an explicit linear equation.

Only coordinates and rational constants are built. No user strings are
evaluated as Python or passed through a symbolic expression parser.
"""

from dataclasses import dataclass
import re

import sympy as sp

_TOKEN = re.compile(r'x[1-4]|[xyzw]|(?:[0-9]{1,5}(?:\.[0-9]{1,4})?|\.[0-9]{1,4})|[()+*/\-]')
_NAMES = ('x', 'y', 'z', 'w')


@dataclass(frozen=True)
class Form:
    entries: tuple
    variable: bool = False

    def __post_init__(self):
        if any(abs(x.p) > 10000 or x.q > 10000 for x in self.entries):
            raise ValueError

    def plus(self, other, sign):
        return Form(
            tuple(x + sign * y for x, y in zip(self.entries, other.entries)), self.variable or other.variable
        )

    def scale(self, value):
        return Form(tuple(x * value for x in self.entries), self.variable)


class Side:
    def __init__(self, text, names):
        self.names = names
        self.tokens = _TOKEN.findall(text)
        compact = re.sub(r'[ \t]+', '', text)
        if (
            not self.tokens
            or len(self.tokens) > 64
            or ''.join(self.tokens) != compact
            or re.search(r'(?<=[0-9.])[ \t]+(?=[0-9.])|x[ \t]+[0-9]', text)
        ):
            raise ValueError
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else ''

    def take(self):
        value = self.peek()
        if not value:
            raise ValueError
        self.i += 1
        return value

    def atom(self, depth):
        value = self.take()
        if value == '(':
            if depth >= 6:
                raise ValueError
            result = self.expression(depth + 1)
            if self.take() != ')':
                raise ValueError
            return result
        entries = [sp.Integer(0)] * (len(self.names) + 1)
        if value in self.names:
            entries[self.names.index(value)] = sp.Integer(1)
            return Form(tuple(entries), True)
        if not value[0].isdigit() and value[0] != '.':
            raise ValueError
        entries[-1] = sp.Rational(value)
        return Form(tuple(entries))

    def term(self, depth):
        left = self.atom(depth)
        divided = False
        while self.peek():
            token = self.peek()
            if token in ('*', '/'):
                self.take()
            elif token in self.names or (token == '(' and not divided):
                # 2x and (1/2)x are coefficients. Never read xy as a new name,
                # or silently cancel nonlinear factors such as x(y-y).
                if left.variable:
                    raise ValueError
            else:
                break
            right = self.atom(depth)
            if token == '/':
                denominator = right.entries[-1]
                if divided or right.variable or not denominator:
                    raise ValueError
                left = left.scale(1 / denominator)
                divided = True
            elif left.variable and right.variable:
                raise ValueError
            elif right.variable:
                left = right.scale(left.entries[-1])
            else:
                left = left.scale(right.entries[-1])
        return left

    def expression(self, depth):
        sign = -1 if self.peek() in ('+', '-') and self.take() == '-' else 1
        left = self.term(depth).scale(sign)
        while self.peek() in ('+', '-'):
            sign = -1 if self.take() == '-' else 1
            left = left.plus(self.term(depth), sign)
        return left

    def read(self):
        result = self.expression(0)
        if self.peek():
            raise ValueError
        return result


def coefficients(lines):
    found = set(re.findall(r'x[1-4]|[xyzw]', '\n'.join(lines)))
    names = ('x1', 'x2', 'x3', 'x4') if 'x1' in found else _NAMES
    names = names[: len(found)]
    if not names or set(names) != found:
        raise ValueError
    rows = []
    for line in lines:
        lhs, rhs = line.split('=')
        reduced = Side(lhs, names).read().plus(Side(rhs, names).read(), -1)
        rows.append([*reduced.entries[:-1], -reduced.entries[-1]])
    aug = sp.Matrix(rows)
    return aug[:, :-1], aug[:, -1], tuple(re.sub(r'x(\d)', r'x_\1', n) for n in names)
