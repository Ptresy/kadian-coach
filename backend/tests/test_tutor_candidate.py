"""Check a supplied vector in place. An eigenbasis answer cannot substitute for it."""

import random

import pytest
import sympy as sp

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough

TARGET = 'B=[7 0;5 4]，求λ=7对应的特征向量'


@pytest.mark.parametrize(
    'question',
    [
        'B=[7 0;5 4],λ=7,v=(3,5)^T 这样对吗',
        'B=[7 0;5 4]，λ=7，v=(3,5) 对吗？',
        r'B=\begin{pmatrix}7&0\\5&4\end{pmatrix}，\lambda=7，v=\begin{pmatrix}3\\5\end{pmatrix}，对吗',
        'B=[7 0;5 4]，请判断v=(3,5)是否为B的特征向量',
        '请判断B=[7 0;5 4]，v=(3,5)是B的特征向量',
        'B=[7 0;5 4]，v=[3 5]ᵀ是不是特征向量',
        'B=[7 0;5 4]，v=[[3],[5]]是B对应于λ=7的特征向量吗',
        'B=[7 0;5 4]，v=[[3,5]]ᵀ，λ=7，正确吗',
        'B=[7 0;5 4]，v=[3;5] 属于λ=7吗',
        'B=[7 0;5 4]，λ=7时，我算出v=(3,5)，对不对？',
        'B=[7 0;5 4]，当λ=7时，v=(3,5)是B的特征向量吗',
        'B=[7 0;5 4]，(3,5)是特征向量吗？',
        'B=[7 0;5 4]，λ=7对应的特征向量v=(3,5)对吗？',
    ],
)
def test_exact_candidate_uses_vector_as_given(question):
    work = calculation(question)
    assert work and work.operation == 'candidate' and not work.carried
    assert work.note()['state'] == 'ok' and 'Bv=7v' in work.answer
    assert '(3,5)' in work.source and '(21,35)' in work.steps[0]
    assert '全部 2 个分量' in work.reason
    site = walkthrough(question)
    assert not site['frames'] and not site['split']
    assert not site.get('issue')
    assert work.reference()['步骤'] == [step['action'] for step in site['details']]


def test_another_eigenspace_is_not_a_wrong_direction():
    q = 'A=[1 2;2 1]，λ=3，v=(1,-1)，对吗？'
    report = calculation(q)
    assert report.note()['state'] == 'issue' and report.note()['line'] == 0
    assert '对应的是 -1' in report.reason and '指定的 3' in report.reason
    assert '第 1 行' in report.reason and 'Av=-1v' in report.steps[-1]
    assert 'Av=3v' not in report.answer
    assert walkthrough(q)['title'] == '特征值不对应'
    assert walkthrough(q)['issue'] is True


def test_a_zero_component_is_still_checked_and_never_used_as_a_divisor():
    work = calculation('A=[1 1;0 2],v=(0,1)是A的特征向量吗？')
    assert '第 1 行' in work.reason and '右边是 0' in work.reason
    assert '第 2 个分量' in work.reason and '唯一可能倍数 2' in work.reason
    assert r'\frac{2}{1}' in work.steps[1] and '不是特征向量' in work.reason
    assert '1' in work.steps[-2] and r'\cdot' in work.steps[-2]
    info = calculation('A=[0 0;0 1]，v=(2,0)是A的特征向量吗')
    assert not info.issue and '特征值为 0' in info.reason
    zero = calculation('A=[0 0;0 1]，v=(0,0)是A的特征向量吗')
    assert zero.issue and '必须非零' in zero.reason and '不能从零向量确定特征值' in zero.reason
    assert zero.note()['state'] == 'issue'


@pytest.mark.parametrize(
    'raw',
    [
        '那 v=(3,5) 呢？',
        r'我写v=(\frac{3}{5},1)，对吗？',
        '那我取v=(-6,-10)呢？',
        'v=(6,10)，λ=7，对不对？',
        '这个矩阵的特征向量v=(3,5)对吗？',
        '向量(3,5)能作为一个特征向量吗？',
        '那 x=(1.5,2.5) 呢？',
    ],
)
def test_only_the_last_related_turn_can_supply_a_matrix_or_a_target(raw):
    check = calculation(raw, [TARGET])
    assert check and check.carried and check.note()['state'] == 'ok'
    assert 'B=' in check.source and '特征值为 7' in check.reason
    assert calculation(raw) is None and calculation(raw, [TARGET, '换个话题']) is None


def test_follow_up_scope_and_round_trip():
    wrong = '那v=(1,1)呢？'
    bad = walkthrough(wrong, [TARGET])
    assert '第 2 行' in bad['reason'] and '左边是 9，右边是 7' in bad['reason']
    assert 'Bv' in bad['answer'] and bad['carried'] and r'\lambda=7' in bad['source']
    improved = calculation('那v=(-3,-5)呢？', [TARGET, wrong])
    assert improved.carried and not improved.issue and '(-3,-5)' in improved.source
    other = calculation('那v=(0,1)是特征向量吗？', [TARGET])
    assert '特征值为 4' in other.reason and not other.issue
    assert calculation('那λ=4呢？', [TARGET, wrong]).operation == 'eigenspace'
    assert calculation('那它的秩呢？', [TARGET, wrong]).answer == '2'
    assert not calculation('A=[1 0;0 2]，v=(0,1)是特征向量吗', [TARGET]).carried
    assert calculation('那v=(1,1)呢？', ['A=[3 0;0 3]，求特征值']) is None


@pytest.mark.parametrize(
    'raw',
    [
        'λ=7，v=(3,5)',
        'λ=7，v=(3,5) 对吗？只给提示',
        'λ=7，v=(3,5) 对吗？并证明正交',
        'λ=7，v=(3,5)，且x=1，对吗',
        '求特征值为7的特征向量，v=[3,5]',
        'λ=7 v=(3,5) 是单位特征向量吗',
        'λ=7 v=(3,5) 是左特征向量吗',
        'λ=7,v=(3,5) 是A的特征向量吗',
        'λ=7,v=(3,5),v=(6,10)对吗',
        'λ=7,v=(3,5),λ=4对吗',
        'λ=7 v=(3,5,2) 对吗',
        'λ=7 v=(3,5, ) 对吗',
        'λ=7 v=[[3,5]] 对吗',
        'λ=7 v=[3;5]ᵀ 对吗',
        'λ=7 v=(3*2,5*2) 对吗',
        'λ=7 v=(3/0,5) 对吗',
        r'λ=7 v=(3\frac{1}{2},5) 对吗',
        'λ=7 v=(3 5.2.1) 对吗',
        'λ=7 v=(3.1.5,5) 对吗',
        'λ=7 v=(3 5)ᵀᵀ 对吗',
        'λ=7 v=(3e1,5) 对吗',
        'λ=7 v=(30000,50000) 对吗',
        'λ=7 v=(3,5) 是特征向量吗，同时求特征空间',
        'v=(3,5)是所有特征向量吗',
        'v=(3,5)是特征向量吗？A=[1 2;2 1]',
        'λ=7 v=(3,5) 对吗#',
        'λ=7 v=(3,5) 对吗，但是不确定',
    ],
)
def test_unresolved_conditions_never_generate_a_certificate(raw):
    assert calculation('B=[7 0;5 4]，' + raw) is None
    assert calculation(raw, [TARGET]) is None


def test_unrelated_matrix_expressions_are_unchanged():
    assert calculation('求(1 2;2 1)的特征向量').operation == 'eigenvectors'
    assert calculation('A=[1 0 0;0 1 0]，v=(1,2,3)是特征向量吗？') is None
    assert calculation('v=(1,2)，λ=1，这样对吗？', ['A=[1 0;0 1]，B=[2 1;1 2]，求AB']) is None
    assert calculation('v=(1,2)，λ=1，这样对吗？', ['x+y=3,x-y=-1']) is None


def test_random_rational_matrices_and_candidates_against_independent_rank_and_residual_tests():
    rng = random.Random(4441)
    for i in range(100):
        n = 1 + i % 4
        a = sp.Matrix(n, n, lambda j, k: rng.randrange(-4, 5))
        v = sp.Matrix([sp.Rational(rng.randrange(-3, 4), rng.randint(1, 3)) for _ in range(n)])
        if i % 5 == 0:
            a = rng.randrange(-2, 3) * sp.eye(n)
        raw = 'A=[' + ';'.join(' '.join(map(str, row)) for row in a.tolist()) + ']'
        vec = 'v=(' + ','.join(map(str, v)) + ')'
        query = raw + '，' + vec + '是特征向量吗？'
        task = read_task(query)
        assert task and task.a == a and task.b == v and task.eigenvalue is None
        independent = not v.is_zero_matrix and v.row_join(a * v).rank() == 1
        check = calculation(query)
        assert check and (not check.issue) == independent
        root = rng.randint(-3, 3)
        check = calculation(raw + '，λ=' + str(root) + '，' + vec + '对吗？')
        assert check and (not check.issue) == (
            not v.is_zero_matrix and (a - root * sp.eye(n)) * v == sp.zeros(n, 1)
        )


def test_walkthrough_prefills_only_user_supplied_data():
    assert walkthrough(TARGET)['vector'] == {
        'matrix': 'B=[7 0;5 4]',
        'label': 'B',
        'value': '7',
        'symbol': 'v',
        'entries': [],
        'comparison': [],
        'order': 2,
    }
    assert walkthrough('B=[7 0;5 4]，求特征向量')['vector']['value'] is None
    assert 'vector' not in walkthrough('B=[7 0;5 4]，求特征值')
    assert 'vector' not in walkthrough('B=[7 0;5 4]，求逆矩阵')


@pytest.mark.parametrize(
    'question, entries, comparisons, value, symbol',
    [
        ('λ=7，v=(1,1) 对吗？', ['1', '1'], [['7', '7'], ['9', '7']], '7', 'v'),
        ('λ=7，v=(.6,1) 对吗？', ['3/5', '1'], [['21/5', '21/5'], ['7', '7']], '7', 'v'),
        ('ξ=(0,1) 是B的特征向量吗？', ['0', '1'], [['0', '0'], ['4', '4']], None, 'ξ'),
        ('x=(0,0) 是B的特征向量吗？', ['0', '0'], [], None, 'x'),
        ('λ=4，v=(-3/5,-1) 对吗？', ['-3/5', '-1'], [['-21/5', '-12/5'], ['-7', '-4']], '4', 'v'),
    ],
)
def test_vector_comparison_uses_two_products_without_returning_a_suggested_basis(
    question, entries, comparisons, value, symbol
):
    question = 'B=[7 0;5 4]，' + question
    view = walkthrough(question)['vector']
    assert (view['entries'], view['comparison'], view['value'], view['symbol']) == (
        entries, comparisons, value, symbol
    )
    assert 'comparison' not in calculation(question).reference()
