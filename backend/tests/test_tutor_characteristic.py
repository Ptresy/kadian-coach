"""Derive all coefficients from principal minors, including singular matrices."""

import random
import pytest
import sympy as sp
from coach.tutor_math import calculation, read_task
from coach.tutor_walkthrough import walkthrough


def _matrix(a):
    return '[' + ';'.join(' '.join(map(str, row)) for row in a.tolist()) + ']'


@pytest.mark.parametrize('n', [1, 2, 3, 4])
@pytest.mark.parametrize('seed', range(6))
def test_each_coefficient_and_both_sign_conventions_against_symbolic_determinant(n, seed):
    rng = random.Random(seed)
    a = sp.Matrix(n, n, lambda i, j: sp.Rational(rng.randint(-4, 5), rng.randint(1, 3)))
    if seed == 0:
        a[n - 1, :] = sp.zeros(1, n)
    t = sp.Symbol('t')
    raw = 'B=' + _matrix(a)
    for label, m in [('tI-B', t * sp.eye(n) - a), ('B-tI', a - t * sp.eye(n))]:
        work = calculation(raw + '，求det(' + label + ')')
        assert work and work.source.startswith('B=')
        expected = sp.Poly(m.det(), t)
        assert work.answer.split('=')[1] == sp.latex(expected.as_expr())
        assert len(work.details) == 1 + n
        for i, (_, step) in enumerate(work.details[1:]):
            k = n - i - 1
            assert step.startswith('c_{' + str(k) + '}=')
            assert step.endswith('=' + sp.latex(expected.nth(k)))
        assert work.reference()['步骤'] == [line for _, line in work.details]
        assert work.answer in work.note()['detail']


@pytest.mark.parametrize(
    'q',
    [
        '求 [2 1;1 2] 的特征多项式',
        '[2 1;1 2]，求特征多项式',
        'A=[2 1;1 2]，求A的特征多项式，给出详细步骤',
        '已知矩阵 A=[2 1;1 2]，计算 charpoly(A)',
        r'A=[2 1;1 2]，求\det(\lambda I-A)',
        '求 |λE-[2 1;1 2]|',
        r'B=[2 1;1 2],\left\lvert B-\lambda E\right\rvert',
    ],
)
def test_bare_latex_and_named_matrices(q):
    w = calculation(q)
    assert w and w.answer.endswith(r'\lambda^{2} - 4 \lambda + 3')
    assert w.title == '特征多项式' and '迹' in w.details[1][0]
    assert '常数项' in w.details[2][0]
    assert len(w.details) == 3


def test_polynomial_without_closed_form_rational_roots():
    a = 'A=[0 0 1;1 0 1;0 1 0]'
    assert calculation(a + '，求特征值') is None
    w = walkthrough(a + '，求特征方程')
    assert w['kind'] == 'math' and w['answer'].endswith(r'\lambda^{3} - \lambda - 1=0')
    assert '12、13、23' in w['details'][2]['caption']
    assert not w['carried'] and not w['frames']


def test_continuation_carries_the_matrix_not_an_answer():
    q = 'B=[1 1 0;0 2 1;0 0 3]'
    history = [q, '那它的逆矩阵呢？', '继续求原矩阵的特征多项式']
    item = walkthrough('再求 det(B-xI)=0', history)
    assert item['carried'] and item['source'].startswith('B=')
    assert item['answer'] == r'\det(B-x I)=- x^{3} + 6 x^{2} - 11 x + 6=0'
    assert '奇数阶' in item['reason'] and len(item['details']) == 4
    assert calculation('那它的特征方程呢？', [*history, '帮我证明一下']) is None
    assert calculation('求 det(A-λI)', history) is None
    assert calculation('再求特征方程', ['A=[1],B=[2]']) is None


@pytest.mark.parametrize(
    'bad',
    [
        '请只给提示，求[1 2;3 4]的特征多项式',
        'A=[1 2;3 4]，求 det(A-tB)',
        'A=[1 2;3 4]，求det(A-I)',
        'A=[1 2;3 4]，求 det(A-λI)=1',
        'A=[1 2;3 4]，求det(B-λI)',
        'A=[1 2;3 4]，det(λI-A)且λ=2',
        '[1 2 3;4 5 6]的特征方程',
        '证明[1 2;1 2]的特征多项式是t²-3t',
        'A=[1 2;3 4]，求特征多项式再求逆',
        'A=[1 2;3 4]，B=[1 0;0 1]，求特征方程',
        '求 [a 2;1 1] 的特征多项式',
    ],
)
def test_never_omit_conditions_or_guess_a_matrix(bad):
    assert calculation(bad) is None
    assert walkthrough(bad)['kind'] == 'unsupported'


def test_square_menu_only():
    for raw, available in [('[1]', True), ('[2 3;5 6]', True), ('[1 2 3]', False)]:
        menu = walkthrough(raw)
        for op in ('特征多项式', '特征方程'):
            assert (op in menu['actions']) == available
            if available:
                assert read_task(raw + '，求' + op).a == read_task(raw).a
