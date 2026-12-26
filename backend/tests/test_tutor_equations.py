"""End-to-end parsing tests for typed, pasted and recognised linear expressions."""

from itertools import product

import pytest
import sympy as sp
from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough


@pytest.mark.parametrize(
    'raw',
    [
        '求 [1 2\n3 4] 的秩',
        '求 [1\t2\r\n3\t4] 的秩',
        '求 [1 2；\n3 4] 的秩',
        '求 [1 2\n3 4] 的秩，写出详细步骤',
        '求 [1 2\n3 4] 的秩。',
        '已知 A=[1 2;3 4]，R(A)=?',
        '请给出矩阵 A = [1 2;3 4] 的秩',
        '求 [1 2\n3 4] 的秩，并给出消元过程',
        '求 [[1,2],\n[3,4]] 的秩',
        r'求 \begin{pmatrix}1 &2\\3&4\end{pmatrix} 的秩',
    ],
)
def test_explicit_line_break_is_a_new_row(raw):
    task = read_task(raw)
    assert task and task.a == sp.Matrix([[1, 2], [3, 4]])
    assert calculation(raw).answer == '2'


@pytest.mark.parametrize(
    'raw',
    [
        '解 x/2+y=1,x-y=2',
        '解 1/2x+y=1,x-y=2',
        '请解一下下面的线性方程组：x／２＋y＝１；x－y＝２',
        r'解方程组 \frac{x}{2}+y=1，x-y=2',
        r'\begin{cases} \dfrac{x}{2} + y &= 1\\ x - y &=2\end{cases}',
        '求解方程组 x/2+y=1，x-y=2，写出消元过程',
        'x/2+y=1, x-y=2，求 x,y 的值',
        '求 x/2+y=1;x-y=2 的解',
        '解 x/2+y=1，x-y=2，给出详细解答',
        '算一下 (x+2y)/2=1,x-y=2',
        '求 x/2=1-y, x-2=y',
        '解方程组 0.5·x+y=1;x-y=2',
        '解 x/2+y=1，x-y=2（用初等行变换）',
        'x/2+y=1\nx-y=2，怎么解？',
        r'\begin{aligned}\frac{1}{2}x+y&=1\\x-y&=2\end{aligned}',
        r'求 \frac{1}{2}(x+2y)=1, (x-y)=2',
        r'求 x/\frac{2}{1}+y=1, 2\cdot(x-y)=4',
    ],
)
def test_fractional_coefficients_grouped_terms_and_aligned_latex(raw):
    task = read_task(raw)
    assert task and task.names == ('x', 'y'), raw
    assert task.a * sp.Matrix([2, 0]) == task.b
    work = calculation(raw)
    assert work and work.title == '方程组有唯一解' and work.answer == r'x=2,\quad y=0'


def test_division_applies_to_the_entire_numerator_and_denominator():
    assert read_task('x/2+y=1,x-y=2').a[0, 0] == sp.Rational(1, 2)
    q = r'解 \frac{x+y}{2}=3,\frac{x-y}{2}=1'
    assert walkthrough(q)['frames'][0]['rows'] == [['1/2', '1/2', '3'], ['1/2', '-1/2', '1']]
    assert calculation(q).answer == r'x=4,\quad y=2'
    t = read_task(r'x/\frac{1}{2}+y=5,x-y=1')
    assert t.a == sp.Matrix([[2, 1], [1, -1]])
    assert calculation('解 2(x+y)=6,x-y=-1').answer == r'x=1,\quad y=2'
    assert '无穷多解' in calculation('解 x/2+y=2,x+2y=4').title
    assert '无解' in calculation('解 x/2+y=2,x+2y=3').title
    assert calculation('x₁/2+x₂=1,x₁-x₂=2').answer == r'x_1=2,\quad x_2=0'


@pytest.mark.parametrize(
    'raw',
    [
        'x/y=2,x+y=3',
        'x/(2+y)=1,x-y=2',
        'x/0+y=1,x-y=2',
        '3/x+y=3,x-y=2',
        'x/(y-y+2)+y=1,x-y=2',
        'x(y-y)+y=2,x-y=2',
        '(x+1)*(x-1)=2,x-y=2',
        '2xy=1,x-y=2',
        'x//2+y=1,x-y=2',
        'x/2/2+y=1,x-y=2',
        'x=x,x^2=1',
        'xy=3,x+y=2',
        'x2x1=3,x1+x2=2',
        'x^2-y=1,x+y=2',
        'x/2+y=1,x-y=2，求x的最大值',
        'x/2+y=1,x-y=2，只提示',
        'x/2+y=1 --2,x-y=2',
        'x/2+y=1+,x-y=2',
        'x/2+y==1,x-y=2',
        'x/2+y=1,x-y=2，且 x>0',
        'x/2+y=1，x-y=2, z=0，假设 y=1',
        'x/2+y=1,x-y=2，求解并证明秩为2',
        '求 [1 2\n3] 的秩',
        '求 [1 2\n\n3 4] 的秩',
        '求 [1,2\n3,,4] 的秩',
        '求 [1 2;;3 4] 的秩',
        '求 [1 2\n3 4] 的秩=1',
        '求 [1 2\n3 4] 的秩和逆',
        '求 [1 2;3 4] 的秩，详细步骤，别给答案',
        r'\begin{cases}x+y=3\\x-y=2\end{aligned}',
        'x 1+y=3,x-y=2',
        '1 2x+y=5,x-y=2',
        'x/2 y=3,x+y=1',
        '求 1/(2x)+y=1,x+y=2',
        'x/0.00001=1,x+y=2',
        'x/1000000=1,x+y=2',
        'x' + '+' + '(' * 75 + '1' + ')' * 75 + '=1,x+y=2',
        '1e2x+y=3,x-y=2',
        'x/2+y=1,x-y=2;z<=1',
        'x1+x3=2,x1-x3=1',
        'x/2+y=1,x-y=2，求解另一个问题',
    ],
)
def test_uncertain_or_nonlinear_input_does_not_get_a_numeric_badge(raw):
    assert calculation(raw) is None, raw


def test_many_signed_fractions_against_independent_matrix_construction():
    for a, b, c in product((-3, -1, 1, 3), (2, 3, 5), (-2, 0, 4)):
        prompt = f'{a}(x-2y)/{b}={c}, x+y=1'
        task = read_task(prompt)
        assert task.a == sp.Matrix([[sp.Rational(a, b), sp.Rational(-2 * a, b)], [1, 1]])
        assert task.b == sp.Matrix([c, 1])
        with_latex = read_task(r'\frac{' + str(a) + '(x-2y)}{' + str(b) + '}=' + str(c) + ',x+y=1')
        assert with_latex.a == task.a and with_latex.b == task.b
        assert calculation(prompt).title == '方程组有唯一解'


def test_query_marks_and_unicode_inverse_only_when_the_goal_is_explicit():
    assert calculation('A=[1 2;3 4], 求 A⁻¹').operation == 'inverse'
    assert calculation('求 det([1 2;3 4])=?').answer == '-2'
    assert calculation('求 A=[1 2;3 4] 的逆矩阵 (用初等行变换)').operation == 'inverse'
    assert calculation('求 A=[1 2;3 4] 的逆矩阵，保留整数') is None
    assert calculation('A=[1 2;3 4], 求 (A+A)⁻¹') is None


@pytest.mark.parametrize(
    'prompt',
    [
        r'解 \left\{\begin{aligned} x+y &= 3\\x-y &= 1\end{aligned}\right.',
        r'求解 \left\{\begin{array}{l}x+y=3\\x-y=1\end{array}\right.',
        r'求解下列方程组：\begin{cases}x+y=3\\[3pt]x-y=1\end{cases}',
        r'解：$\frac12x+y=2$，$x-y=1$',
        r'求解 \[x/\frac{1}{2}+y=5,x-y=1\]',
        r'解方程组 x+y=3，x-y=1，给出详细过程',
        r'帮我解下面的方程组：x+y=3，x-y=1 并写出消元步骤',
    ],
)
def test_recognized_equations_and_style_request_suffixes(prompt):
    assert calculation(prompt).answer == r'x=2,\quad y=1'


@pytest.mark.parametrize(
    'prompt',
    [
        r'解方程组 2\frac{1}{2}x+y=1,x-y=0',
        r'解 \frac123x+y=1,x-y=1',
        r'解 \( x+y=1, x-y=2',
        r'解 \[ x+y=1, x-y=2 \)',
        r'解 x+y=1, x-y=2 \)',
        r'x+y=3,x-y=1，给出详细过程，以及第三个方程',
        '求[1 2\n3 4]的秩，详细过程，且 A 是对称矩阵',
    ],
)
def test_unmatched_fences_mixed_numbers_and_conditions_stay_open(prompt):
    assert calculation(prompt) is None
