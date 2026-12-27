"""Check only assertions supported by the given operands. Keep hypothetical methods intact."""
from fractions import Fraction
from random import Random

import pytest

from coach.tutor_fit_review import conflict
from coach.tutor_math import calculation
from coach.tutor_review import reviewed_steps, review_reply

BASE = 'A=[1 0;1 1;1 2]，b=(1,2,4)'
ASK = '我的x=(5/6,3/2)对吗？'
DATA = calculation(ASK, [BASE]).reference()
RANK = calculation('A=[1 2;2 4],b=(1,0)，求最小二乘解').reference()
FACTS = DATA['最小二乘核对']['已验数据']


@pytest.mark.parametrize('claim,label', [
    ('x=(0,1)','系数'), ('x=[1;2]','系数'), ('x̂=(5/6,5/2)ᵀ。','系数'),
    (r'$$\hat{x}=\begin{pmatrix}\frac{5}{6}\\[2pt]1\end{pmatrix}$$','系数'),
    (r'\[p=Ax=\begin{pmatrix}\tfrac56\\[2pt]\tfrac73\\[2pt]\tfrac{22}{6}\end{pmatrix}\]','投影'),
    (r'\[r=\begin{bmatrix}\frac{1}{6}\\[3pt]\frac13\\[3pt]\frac{1}{6}\end{bmatrix}\]','残差向量'),
    (r'投影为 \(p=Ax=\begin{bmatrix}\tfrac56\\\tfrac73\\\tfrac{22}{6}\end{bmatrix}\)。','投影'),
    ('p=Ax=(5/6,7/3,2)','投影'), ('Ax=(1,2,4)','投影'), ('p=(1,2,4)','投影'),
    ('r=b-Ax=(-1/6,1/3,-1/6)ᵀ','按 b−Ax'), ('Ax−b=(1/6,-1/3,1/6)ᵀ','按 Ax−b'),
    ('b−p=零向量','按 b−Ax'),('p−b=(1/6,-1/3,1/6)','按 Ax−b'),
    ('残差向量=(0,0,0)','残差向量'), ('r=(1/6,1/3,1/6)','残差向量'),
    ('残差平方和=1/3','平方和'), ('‖r‖²=0','平方和'), ('rᵀr=3','平方和'),
    (r'$\|b-Ax\|_2^2=\frac{5}{6}$。','平方和'),
    ('Aᵀr=(1,0)','内积'), ('Aᵀr≠0','内积'), ('Aᵀ(Ax-b)=(0,1)','内积'),
    (r'$A^{\mathsf T}r=\begin{pmatrix}0\\-1\end{pmatrix}$。','内积'),
    ('最小二乘解不唯一。','唯一'),
    ('p≠(5/6,7/3,23/6)。','投影'),
])
def test_incompatible_claim_recomputed_without_quoting_the_reply(claim, label):
    result = reviewed_steps(DATA, '不可转述。'+claim)
    assert result and label in result and '不可转述' not in result
    assert DATA['结果'] in result and DATA['复核'] in result and len(result) <= 2400


@pytest.mark.parametrize('claim', [
    'x=(5/6,3/2)', 'r=(1/6,-1/3,1/6)','残差为(-1/6,1/3,-1/6)',
    'r=Ax-b=(-1/6,1/3,-1/6)', 'r=b−p=(1/6,-1/3,1/6)',
    'Ax=(5/6,7/3,23/6)','Aᵀr=(0,0)','Aᵀ(Ax-b)=0','残差平方和=1/6',
    '‖r‖²=1/6', '‖r‖=1/6','最小二乘解唯一。', '投影不唯一的说法不对。',
    '若 x=(0,0)，则 Ax=(0,0,0)。','试试另一点，x=(0,0)。',
    '如果换成 x=(0,0)，\n那么 p=(0,0,0)。','不要误写成 x=(1,2)。',
    'p=(0,0,0) 是不成立的。','x=(0,0) 是另一个例子。','例如：\nAᵀr=(1,0)。',
    'x=(0,0)？','x=(0,1)+t(1,0)','x≈(0.83,1.5)','x=(5/6,1.5)',
    '把 x=(0,0)，代回可见它不是正确的最小二乘解。','x=(0,0)，这不是最小二乘解。',
    '有人会算成 p=(1,2,4)，这是个误区。','不是 p=(0,0,0)，而是 p=(5/6,7/3,23/6)。',
    'x=(0,0)，显然不满足正规方程。','举例来说，若取 x=(0,0)，那么 r=(1,2,4)。',
    'x=(0,1) 是否也成立？','x=(0,1)/2','x=(1/0,1)','x=(1/3,2,3)','x₁=2',
    'x=__import__("foo")','x1=(0,1)','Ax=(0,0)','x1+x=(1,2)',
    '若残差恰为零，x 就是原方程的解。', 'x=(0,0) 只是一个猜想。',
    r'\[p=Ax=\begin{pmatrix}\tfrac56\\[2pt]\tfrac73\\[2pt]\tfrac{23}{6}\end{pmatrix}\]',
    r'\[r=\begin{pmatrix}1-5/6\\2-7/3\\4-23/6\end{pmatrix}\]',
    'x=('+'1'*2330+',2)', r'\frac{'*380, '\\'*2399,
])
def test_not_an_assertion_of_an_incompatible_value(claim):
    assert reviewed_steps(DATA, claim) is None


@pytest.mark.parametrize('claim', ['x=(-9/5,1)','x=(1/5,0)','x=(1/5-2t,t)','p=(1/5,2/5)','最小二乘解不唯一。'])
def test_accept_different_solutions_of_a_rank_deficient_system(claim):
    assert reviewed_steps(RANK, claim) is None


def test_detect_a_wrong_member_of_the_solution_family_and_false_uniqueness():
    assert '系数' in reviewed_steps(RANK, 'x=(1/5,1)')
    assert '唯一' in reviewed_steps(RANK, '最小二乘解唯一。')


@pytest.mark.parametrize('text', ['按你写的方向 r=b-Ax','根据你给出的定义：r=b−p。','按你的约定 r=Ax−b。'])
def test_no_convention_imputed_to_the_student(text):
    report = review_reply(ASK, [BASE], text)
    assert report['scope'] == 'fit' and '没有指定' in report['correction']
    ref = calculation('r=Ax-b=(-1/6,1/3,-1/6)对吗？', [BASE]).reference()
    assert '明示 r=Ax−b' in ref['最小二乘核对']['方向来源']
    assert reviewed_steps(ref, '按你的约定 r=Ax−b。') is None


def test_no_replacement_for_a_discussion_of_a_wrong_candidate_or_a_setup_only():
    for question in ('x=(0,0)对吗', 'p=(1,2,4)是投影吗', '求正规方程'):
        ref = calculation(question, [BASE]).reference()
        assert '已验数据' not in ref['最小二乘核对']
        assert reviewed_steps(ref, 'x=(0,0)') is None
    assert '学生未指定' in DATA['最小二乘核对']['方向来源']


def test_arbitrary_coefficients_compared_by_image_not_by_coordinates():
    rng = Random(1426)
    for _ in range(110):
        u = [rng.randint(-6,6) for _ in range(3)]
        t, c = rng.choice([-3,-2,-1,1,2,3]), rng.randint(-6,6)
        a = [[str(i),str(t*i)] for i in u]
        data = {'矩阵':a, '投影':[str(i*c) for i in u], '正向残差':['0']*3, '列满秩':False}
        y = Fraction(rng.randint(-3,3), rng.randint(1,4))
        x = c-t*y
        assert conflict(data, f'x=({x},{y})') is None
        assert bool(conflict(data, f'x=({x+1},{y})')) == any(u)
