"""The optional tutor can compute plain linear algebra, never an arbitrary expression."""

from itertools import product

import pytest
import sympy as sp

from coach.tutor_math import calculation, read_task, evaluate


@pytest.mark.parametrize(
    'prompt,operation,expected',
    [
        ('求 A=[[2,3],[1,4]] 的行列式', 'det', '5'),
        ('det([[2,3],[1,4]])', 'det', '5'),
        ('A=[2 3;1 4]，求 |A|。', 'det', '5'),
        ('求矩阵［２　３；１　４］的行列式', 'det', '5'),
        (r'计算 \det\begin{pmatrix} 2&3\\1&4\end{pmatrix}', 'det', '5'),
        (r'求 \(\left[\begin{matrix}1&2\\3&4\end{matrix}\right]\) 的行列式', 'det', '-2'),
        ('求 [1/2 0;0 1/3] 的行列式', 'det', r'\frac{1}{6}'),
        ('A=[[1,2,3],[2,4,6]]，rank(A) 是多少？', 'rank', '1'),
        ('求矩阵 [1 2 3;0 0 0] 的秩', 'rank', '1'),
        ('A=[2 1;1 1]，求逆矩阵', 'inverse', '-1'),
        ('求逆 [1 2;2 4]', 'inverse', '不可逆'),
        ('A=[2 1;1 1] 求 A^{-1}', 'inverse', '-1'),
        ('求 [1 2 3;4 5 6] 的转置', 'transpose', '6'),
        ('A=[[1,2],[3,4]]，求迹', 'trace', '5'),
        ('求矩阵 [2 1;1 2] 的特征值', 'spectrum', '3'),
        ('A=[1 1 0;0 1 0;0 0 3]，求特征值', 'spectrum', '3'),
        ('A=[0 -1;1 0] 求特征值', 'spectrum', 'i'),
        ('A=[1 2;0 1]，B=[2 0;1 3]，求 AB', 'product', '6'),
        ('A=[1 2;0 1]，B=[2 0;1 3]，求 BA', 'product', '5'),
        ('计算 [1 2;3 4] × [2;1]', 'product', '10'),
        ('求解 Ax=b，A=[1 1;2 3]，b=(3,8)', 'system', '2'),
        ('求解：x+y=3，2x+3y=8', 'system', '2'),
        ('x1+x2=3\n2x1+3x2=8，怎么解？', 'system', '2'),
        (r'解方程组 \begin{cases}x+y=3\\2x+3y=8\end{cases}', 'system', '2'),
        ('求解 x₁+x₂=3，2x₁+2x₂=6', 'system', 't'),
        ('x+y=3,2x+2y=5', 'system', '无解'),
        ('A=[1 2;2 4]，求行最简形', 'rref', '2'),
    ],
)
def test_understands_observed_free_question_shapes(prompt, operation, expected):
    work = calculation(prompt)
    assert work and work.operation == operation, prompt
    assert expected in work.answer + work.reason, work
    note = work.note()
    assert note['state'] == 'ok' and note['line'] == 0 and len(note['detail']) <= 380
    assert '本题' not in note['detail'] and work.source


@pytest.mark.parametrize(
    'text',
    [
        '你有什么建议？',
        '举例讲秩',
        '先别告诉我答案，求[1 2;3 4]的行列式',
        '给个提示：A=[1 2;3 4] 的秩',
        '证明 [1 2;3 4] 一定可逆',
        '求 A=[1 2;3 4] 的秩和行列式',
        '求A=[1 2;3 4]的平方的行列式',
        'A=[1 2;3 4]，求 det(A+B)',
        'A=[1 2;3 4]，求 det(B)',
        'A=[1 2;3 4]，那 2A 的逆呢？',
        'A=[1 2;3 4]，求 A^2 的秩',
        '[[1,2],[3]] 的秩',
        'A=[1 2;3 4] 的秩为1',
        '求 [[1e90]] 行列式',
        'A=[a 1;0 a] 求逆',
        '求 1/0 的逆矩阵',
        '求 [1/0 0;0 1] 的秩',
        '求 [1# 2;3 4] 的秩',
        '求 [1;2;3;4;5] 的秩',
        '求 [1 2;3 4] 和 [2 1;1 2] 的逆',
        'A=[1 2;3 4]，B=[2 1;1 2]，求 A+B 的秩',
        'x²+y=1,x-y=2',
        'xy=2, x+y=1',
        'x+y=2, x>0',
        'x1+x3=2, x1-x3=4',
        'x+y=2, x-y=0, x+y=5? 可能有抄错',
        'x+y=2, 2x+3y=8, z≠0',
        'x+y=3,2x+3y=8 只想要提示',
        'x+y=1, x-y=2, 1/0=3',
        'A=' + '[' * 200 + '1' + ']' * 200 + '的秩',
        '求逆 ' + ('1' * 801),
    ],
)
def test_ambiguous_unsupported_or_hint_only_questions_stay_open(text):
    assert calculation(text) is None, text


def test_followup_uses_last_explicit_matrix_not_model_text_or_an_older_topic():
    context = ['A=[2 3;1 4]的行列式是多少？']
    for prompt in ('那它的逆呢？', '再求这个矩阵的秩', '那它的特征值呢'):
        record = calculation(prompt, context)
        assert record and record.carried
    assert calculation('那它的逆呢？', context + ['给我讲讲子空间']) is None
    assert calculation('那它的逆呢？', context + ['A=[a 1;0 a]的秩']) is None
    latest = calculation('A=[1 2;2 4]，求逆', context)
    assert not latest.carried and '不可逆' in latest.reason
    assert calculation('那它的秩呢？', ['A=[1 2;3 4],B=[1 0;0 1]求AB']) is None
    assert calculation('那另一个矩阵的秩呢？', context) is None
    assert calculation('那它的逆呢？', []) is None


def test_calculation_keeps_the_students_labels_and_multiplication_order():
    for raw in ('A=[1 2;0 1]，B=[2 0;1 3]，求 BA', '求BA，B=[2 0;1 3]，A=[1 2;0 1]'):
        result = calculation(raw)
        assert result.source.startswith(r'B=\begin{pmatrix}2&0')
        assert 'BA' in result.title and '2&4' in result.answer and '1&5' in result.answer
    assert calculation('求 B=[1 2;0 1] 的逆').source.startswith('B=')
    assert calculation('那它的秩呢？', ['求 B=[1 2;0 1] 的逆']).source.startswith('B=')


@pytest.mark.parametrize(
    'raw',
    [
        '求解： x + y = 3；\n 2x + 3y = 8',
        'x+y=3,2x+3y=8，求x和y',
        '解方程组 x + y = 3, 3y + 2x = 8',
        r'\begin{cases}x+y=3\\2x+3y=8\end{cases}',
        'x+y=3, 3y = 8 - 2*x',
    ],
)
def test_consistent_coordinates(raw):
    w = calculation(raw)
    assert 'x=1' in w.answer and 'y=2' in w.answer
    assert w.steps and '唯一' in w.title


def test_reduction_on_singular_and_nonsingular_exact_inputs():
    from coach.tutor_math import reduce_rows, tex

    for values in product((-2, 0, 1), repeat=4):
        a = sp.Matrix(2, 2, values)
        b = sp.Matrix([1, 0])
        work = evaluate(read_task(f'求 {a.tolist()} 的行列式'))
        assert work.answer == tex(a.det())
        rows, pivots, operations = reduce_rows(a.row_join(b), a.cols)
        assert a.rref()[1] == pivots
        assert rows[:, :2] == a.rref()[0]
        if a.det():
            assert rows[:, 2] == a.inv() * b
            assert calculation(f'求{a.tolist()}的逆').answer == tex(a.inv())
        if not operations:
            assert a.row_join(b) == rows


def test_repeated_and_nonreal_roots_with_exact_residuals():
    for raw in ('A=[0 -1;1 0] 的特征值', '[1 2;1 3]求特征值', '求[2 1 0;0 2 0;0 0 2]的特征值'):
        result = calculation(raw)
        assert result.operation == 'spectrum' and result.steps
    assert '复数' in calculation('A=[0 -1;1 0] 的特征值').reason
    assert calculation('求[2 1 0;0 2 0;0 0 2]的特征值').answer.count('2') == 3
    assert calculation('A=[0 0 2;1 0 0;0 1 0] 的特征值') is None


def test_fractions_in_system_and_rank_deficiency():
    assert calculation('解 x/2+y=1,x-y=2').answer == r'x=2,\quad y=0'
    assert calculation('解 x/0+y=1,x-y=2') is None
    assert 'x=2' in calculation('解 1/2x+y=1,x-y=2').answer
    assert '无穷' in calculation('x+y+z=3,y+z=2').title
    assert '乘积未定义' in calculation('计算 [1 2] × [1 2]').title
    assert calculation('求[1 2 3;3 4 5]的逆') is None
    assert calculation('A=[1 2;0 1]，求 A+A 的秩') is None
    assert calculation('A=[1 2;0 1]，A的秩=2') is None
    assert calculation('已知A=[1 2;3 4]，求det(B)') is None
    assert calculation('求 [1 2;1 2] 的秩，不给答案') is None
