"""Order-sensitive, exact matrix arithmetic with no general expression evaluator."""

from itertools import product
import pytest
import sympy as sp

from coach.tutor_math import calculation, tex, read_task
from coach.tutor_walkthrough import walkthrough

A = sp.Matrix([[1, 2], [0, 1]])
B = sp.Matrix([[2, 0], [1, 3]])
PREFIX = 'A=[1 2;0 1]，B=[2 0;1 3]'


@pytest.mark.parametrize(
    'expr,expected,order',
    [
        ('A+B', A + B, 'AB'),
        ('B+A', B + A, 'BA'),
        ('A−B', A - B, 'AB'),
        ('B-A', B - A, 'BA'),
        ('2A-3B', 2 * A - 3 * B, 'AB'),
        ('-B + 3A', 3 * A - B, 'BA'),
        ('-A-B', -A - B, 'AB'),
        ('0A+2B', 2 * B, 'AB'),
        ('B/2+A', B / 2 + A, 'BA'),
        ('A/2−B/3', A / 2 - B / 3, 'AB'),
        ('2A÷3−B', 2 * A / 3 - B, 'AB'),
        ('-B/4+2A/5', 2 * A / 5 - B / 4, 'BA'),
        ('1/2A+3/4B', A / 2 + 3 * B / 4, 'AB'),
        (r'\frac{1}{2}A - B', A / 2 - B, 'AB'),
        ('0.25*B-2*A', B / 4 - 2 * A, 'BA'),
        ('AB', A * B, 'AB'),
        ('BA', B * A, 'BA'),
    ],
)
def test_declaration_order_and_formula_order_are_distinct(expr, expected, order):
    for q in (PREFIX + '，求 ' + expr, '计算 ' + expr + '，B=[2 0;1 3]，A=[1 2;0 1]'):
        w = calculation(q)
        assert w and w.source.startswith(order[0] + '=')
        assert w.answer.endswith(tex(expected))
        assert len(walkthrough(q)['details']) == 4
        assert all(
            w.details[i * 2 + j][1].endswith('=' + tex(expected[i, j])) for i in range(2) for j in range(2)
        )


@pytest.mark.parametrize(
    'q,expr',
    [
        ('[1 2;0 1]+[2 0;1 3]', A + B),
        ('计算 [1 2;0 1]−[2 0;1 3]', A - B),
        ('2[1 2;0 1]−3[2 0;1 3]', 2 * A - 3 * B),
        ('A=[1 2;0 1]，计算 A^2', A**2),
        ('求 [1 2;0 1] 的平方', A**2),
        ('A=[1 2;0 1]，A²', A**2),
        ('A=[1 2;0 1]，求 A^{3}', A**3),
        ('求 [1 2;0 1] 的立方', A**3),
        ('A=[1 2;0 1]，计算 AᵀA', A.T * A),
        ('A=[1 2;0 1]，计算 AA^T', A * A.T),
        (r'B=[2 0;1 3]，求 B^{\top} B', B.T * B),
        ('B=[2 0;1 3]，求 B×B^T', B * B.T),
    ],
)
def test_exact_entries_for_direct_and_single_matrix_questions(q, expr):
    item = calculation(q)
    assert item and item.answer.endswith(tex(expr)), item
    assert len(item.details) >= expr.rows * expr.cols


def test_followup_uses_names_even_if_the_preceding_product_reversed_them():
    history = [PREFIX + '，求BA']
    for q, expected in [('那AB呢？', A * B), ('再求2B-A', 2 * B - A), ('求 A/2-B/3', A / 2 - B / 3)]:
        w = calculation(q, history)
        assert w and w.carried and w.answer.endswith(tex(expected))
        assert '矩阵 A 和 B' in w.note()['detail']
        history.append(q)
    assert calculation('求 AB', history + ['先换一道题']) is None
    assert calculation('求BA', ['[1 2;0 1]*[2 0;1 3]']) is None
    assert calculation('求 A-B', [PREFIX]).answer.endswith(tex(A - B))
    for q in ('那它的逆呢', '求 2A-2A', '求AB的迹', '给个提示，BA呢', '改用C-B', '那A/0+B呢', '那A/2.5-B呢'):
        assert calculation(q, history) is None


def test_matrix_pair_and_order_dependent_menu():
    expected = {'AB': A * B, 'BA': B * A, 'A+B': A + B, 'A−B': A - B, 'B−A': B - A}
    for raw in [PREFIX, 'B=[2 0;1 3]；A=[1 2;0 1]', '已知矩阵 A=[1 2;0 1]，矩阵 B=[2 0;1 3]']:
        menu = walkthrough(raw)
        assert menu['kind'] == 'pair' and menu['compatible'] and 'answer' not in menu
        assert [x['label'] for x in menu['operands']] == ['A', 'B']
        assert set(menu['actions']) == set(expected)
        for label in menu['actions']:
            assert walkthrough(raw + '，求' + label)['answer'].endswith(tex(expected[label]))
    assert calculation('那它的迹呢', [PREFIX]) is None
    assert calculation('那它的迹呢', [PREFIX + '，求A+B']) is None


def test_rectangular_menu_in_both_orders_and_every_shape():
    def raw(n, m):
        return '[' + ';'.join(' '.join('1' for _ in range(m)) for _ in range(n)) + ']'

    for m, n, p, q in product(range(1, 5), repeat=4):
        text = 'A=' + raw(m, n) + ',B=' + raw(p, q)
        choice = walkthrough(text)
        operations = choice['actions']
        assert ('AB' in operations) == (n == p)
        assert ('BA' in operations) == (q == m)
        assert ('A+B' in operations) == ((m, n) == (p, q))
        assert choice['compatible'] == bool(operations)
    assert '不能相加减' in calculation('A=[1 2], B=[3;4],求 A+B').title
    assert '未定义' in calculation('求[1 2;3 4;5 6]的平方').title
    assert calculation('求 [1 2 3;1 2 3] 的立方').operation == 'cube'


def test_rectangular_gram_products_preserve_their_distinct_orders():
    a = sp.Matrix([[1, 2, 3], [4, 5, 6]])
    for op, value in [('A^TA', a.T * a), ('AA^T', a * a.T)]:
        question = 'A=[1 2 3;4 5 6]，求 ' + op
        w = calculation(question)
        assert w and w.answer.endswith(tex(value)) and len(w.details) == value.rows**2
    assert calculation('原矩阵的平方呢', ['求 A=[1 2;3 4] 的秩']).carried


@pytest.mark.parametrize(
    'q',
    [
        PREFIX + '，求A+B的秩',
        PREFIX + '，求(A+B)的逆',
        PREFIX + '，求AB或BA',
        PREFIX + '，求A--B',
        PREFIX + '，给点提示求A-B',
        PREFIX + '，求 2 3A-2B',
        PREFIX + '，求 1/0A+2B',
        PREFIX + '，求 1e9A+B',
        PREFIX + '，求 A+B=0',
        PREFIX + '，求 B+A+B',
        PREFIX + '，求 2A-A',
        PREFIX + '，求AB+A',
        'A=[1 2;3 4]，求A²的行列式',
        'A=[1 2;3 4]，求A^20',
        'A=[1 2;3 4]，求A^0.2',
        'A=[1 2;3 4]，求 A^TB',
        'A=[1 2;3 4]，求 A^TA的逆',
        'A=[1 2;3 4]，B=[2 0;1 1]，求 A^2',
        '[1 2;3 4] [2 0;1 1]',
        'A=[1 2;3 4]，A=[1 2;2 3]，求A+B',
    ],
)
def test_extra_operations_unsupported_weights_and_labels_are_never_discarded(q):
    assert calculation(q) is None, read_task(q)
    assert walkthrough(q) == {'kind': 'unsupported'}
