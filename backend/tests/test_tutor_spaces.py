"""Exact answers and safe refusals for homogeneous equations and eigenspaces."""

from itertools import product

import pytest
import sympy as sp

from coach.tutor_math import calculation, evaluate
from coach.tutor_inputs import Task
from coach.tutor_spaces import _basis, _eigenspace
from coach.tutor_walkthrough import walkthrough


@pytest.mark.parametrize(
    'request_text',
    [
        'A=[1 2 3;2 4 6]，求 Ax=0 的基础解系',
        '给定 A=[1 2 3;2 4 6]，解齐次线性方程组 Ax=0',
        'A=[1 2 3;2 4 6]，求AX=0的通解',
        '求 [1 2 3;2 4 6] 的零空间的一组基',
        '求 [1 2 3;2 4 6] 的核空间',
        'null([1 2 3;2 4 6])',
        '求矩阵 B=[1 2 3;2 4 6]，Bx=0 的基础解系与通解',
        r'求 \(\begin{pmatrix}1&2&3\\2&4&6\end{pmatrix}\) 的基础解系',
        '求 [1 2 3\n2 4 6]x=0 的通解',
    ],
)
def test_basis_contains_one_direction_for_each_free_unknown(request_text):
    work = calculation(request_text)
    assert work and work.operation == 'nullspace'
    assert '(-2,1,0)' in work.answer and '(-3,0,1)' in work.answer
    assert 't_1v_1+t_2v_2' in work.answer and '不唯一' in work.reason
    assert work.source.startswith('B=' if 'B=' in request_text else 'A=')
    site = walkthrough(request_text)
    assert site['kind'] == 'math' and site['answer'] == work.answer
    assert site['frames'][-1]['rows'] == [['1', '2', '3'], ['0', '0', '0']]
    assert site['split'] == 0
    assert len(site['details']) == 4 and 'x_2=t_1' in site['details'][0]['action']
    assert site['details'][-1]['action'].endswith('3-1=2')


@pytest.mark.parametrize('shape', [(1, 1), (2, 1), (3, 2), (4, 4)])
def test_zero_is_not_a_basis_vector(shape):
    w = evaluate(Task('nullspace', sp.eye(*shape)))
    assert '只有零解' in w.title and '空集' in w.reason
    assert 'x=0' in w.answer and 'v_1' not in w.answer
    zero = evaluate(Task('nullspace', sp.zeros(*shape)))
    assert zero.answer.count('^{T}') == shape[1]
    assert '所有' not in zero.reason


def test_exact_nullity_for_rectangular_inputs_including_skipped_pivot_columns():
    for values in product((-1, 0, 1), repeat=4):
        a = sp.Matrix(2, 2, values)
        for m in (a, sp.zeros(2, 1).row_join(a)):
            _, free, basis, _ = _basis(m)
            assert m * basis == sp.zeros(m.rows, len(free))
            assert len(m.nullspace()) == len(free) == basis.rank()
            assert basis[free, :] == sp.eye(len(free))
    _, free, basis, _ = _basis(sp.Matrix([[0, sp.Rational(1, 2), 1, 1], [0, 0, 0, 1]]))
    assert free == [0, 2] and basis == sp.Matrix([[1, 0], [0, -2], [0, 1], [0, 0]])


@pytest.mark.parametrize(
    'phrase',
    [
        '求特征值和特征向量',
        '求所有特征向量',
        '求特征空间的一组基',
        '求特征根、特征向量',
        '求特征值及其对应的特征向量',
        '求特征值与特征向量',
    ],
)
def test_jordan_block_has_only_one_independent_direction(phrase):
    q = 'A=[2 1;0 2]，' + phrase
    work = calculation(q)
    assert work and work.operation == 'eigenvectors'
    assert r'\lambda=2' in work.answer and '(1,0)' in work.answer
    assert '代数重数为 2，几何重数为 1' in work.reason
    assert '不能对角化' in work.reason
    stages = walkthrough(q)['details']
    assert len(stages) == 3 and '特征多项式' in stages[0]['caption'] and '行最简形' in stages[1]['caption']


@pytest.mark.parametrize(
    'q,expected',
    [
        ('求 [2 1;1 2] 的相似对角化', '可在实数域上对角化'),
        ('请判断 [2 1;0 2] 是否可对角化', '不能对角化'),
        ('A=[2 1;0 2]，A能否对角化？', '不能对角化'),
        ('[1 0 0;0 1 0;0 0 1] 可对角化吗', '可在实数域上对角化'),
        ('[1 1;1 0] 对角化', '可在实数域上对角化'),
        ('[0 -1;1 0] 对角化', '不能在实数域上对角化'),
        ('B=[2 1 0;0 3 1;0 0 4]，求B的相似对角化', 'BP=PD'),
    ],
)
def test_answer_separates_field_and_repeated_eigenvalues(q, expected):
    work = calculation(q)
    assert work and work.operation == 'diagonalize'
    assert expected in work.reason
    if work.title == '相似对角化':
        assert 'P&=' in work.answer and 'D&=' in work.answer
        assert work.details[-1][1].endswith('P=D')
    else:
        assert 'P&=' not in work.answer
    if '非实根' in work.reason:
        assert '复数域' in work.reason
    assert len(work.note()['detail']) <= 360


def test_verify_eigenvectors_by_substitution_for_every_small_integer_matrix():
    for values in product((-1, 0, 1), repeat=4):
        a = sp.Matrix(2, 2, values)
        for root in a.eigenvals():
            basis, _ = _eigenspace(a, root)
            assert basis.cols == basis.rank() == 2 - (a - root * sp.eye(2)).rank()
            assert all(sp.expand(z) == 0 for z in a * basis - root * basis)
        work = evaluate(Task('diagonalize', a))
        assert (work.title == '相似对角化') == a.is_diagonalizable()


@pytest.mark.parametrize(
    'q',
    [
        'A=[1 2;2 4]，求Ax=b的基础解系',
        'A=[1 2;2 4]，求Ax=1的通解',
        'A=[1 2;2 4]，求Ax=O',
        'A=[1 2;2 4]，求Bx=0的基础解系',
        'A=[1 2;2 4]，求Ax=0的通解，x1=1',
        'A=[1 2;2 4]，求A²x=0的基础解系',
        'A=[1 2;2 4]，只给提示，求Ax=0的通解',
        '提示 [1 1;0 1] 能否对角化',
        '[1 1;0 1] 能否正交对角化',
        '判断 [1 1;0 1] 能否对角化并求秩',
        '求 [1 2 3;2 3 4] 的特征向量',
        '求 [1 2;2 1] 对应于 λ=3 的单位特征向量',
        '求 [a 2;2 a] 的特征向量',
        '求 [0 1 0;0 0 1;2 0 0] 的对角化',
        '求 [0 1 0;1 1 0;0 0 1] 的特征向量',
        '求 [0 -1;1 0] 在实数域上的对角化',
        '证明 [1 1;0 1] 不能对角化',
    ],
)
def test_do_not_ignore_conditions_change_labels_or_disclose_hint_only_answer(q):
    assert calculation(q) is None
    assert walkthrough(q) == {'kind': 'unsupported'}


def test_can_reuse_explicit_matrix_only():
    before = ['求 A=[2 1;0 2] 的特征值']
    task = calculation('那它的特征向量呢？', before)
    assert task.carried and '(1,0)' in task.answer
    assert not calculation('那它的特征向量呢？', before + ['还有什么例子？'])
    assert calculation('那它的零空间呢？', before).title == '齐次方程组只有零解'
