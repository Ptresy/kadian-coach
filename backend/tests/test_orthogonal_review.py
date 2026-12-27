"""A local verification cannot be contradicted by a later cloud explanation."""
import json

import pytest

from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.orthogonal_review import screen
from coach.process_coach import explain
from coach.step_analysis import _read, prepare, verified_condition

_ANSWERS = {1:'-2', 2:'p=(1,2)', 3:'p=(0,1,1)', 4:'x=(5/6,3/2)'}


def read(n, text):
    item = get_exercise(f'orthogonality-{n:02d}')
    lines = [_ANSWERS[n]]
    checked = explain(item, diagnose(item, lines))
    material = prepare({
        '已提交的步骤': lines, '规则核验': ['verified'],
        '过程类型': checked['coach']['process'], **verified_condition(item, checked),
    })
    feedback = dict(strength='给出了数值。', issue='关注验证条件。', explanation=text, next_step='换一个向量验算。')
    raw = json.dumps({'choices':[{'message':{'content':json.dumps(feedback)}}]})
    result, step, finding = _read(raw, material)
    assert step == 0 and finding == 'clear'
    assert result is None or result['explanation'] == text
    return result


@pytest.mark.parametrize('n, text', [
    (1, 'uᵀv不等于零，所以不正交。'), (1, 'u·v=-2，因此 u 与 v 不正交。'),
    (1, 'v^Tu = −2.00。两向量不垂直。'), (1, '内积不等于 1。'),
    (1, '若 uᵀv=0，则两者正交。'), (1, '当点积为零时，两向量正交。'),
    (1, 'uᵀv=1-1-2。'), (1, 'uᵀu=3。'), (1, '点积是-4/2。'),
    (2, 'p=(1, 2)ᵀ。残差 b−p=(2,-1)。'), (2, 'uᵀ(b−p) = 0。'),
    (2, 'uᵀ(b−p)=(2-2)，残差不等于零。'), (2, 'p-b=(-2,+1)^T。'),
    (2, '如果 b−p=0，b 就在直线上。'), (2, 'p=(0,0)+(1,2)。'),
    (3, 'b−p=(1，1，−1)ᵀ。因此 Aᵀ(b−p)=0。'),
    (3, 'A^{T}(b-p)=(0,0)^T。'), (3, 'p=(0,2/2,1)。'),
    (3, '残差=(-1,-1,1)。'), (3, '残差不等于零。'),
    (2, 'p=u。'), (2, 'p=(1)u。'), (2, 'p=(5/5)·u。'), (2, 'p=1.0u。'),
    (2, '若 p=-u，检验条件就变了。'), (2, 'p≠2u。'),
    (3, 'p=A(-1,1)ᵀ。'), (3, 'p=A · (-2/2,1)^T。'), (3, 'p≠A(1,1)ᵀ。'),
    (3, '如果 p=A(1,1)ᵀ，先检查垂直条件。'), (3, 'p=A(1,1)ᵀ-A(2,0)ᵀ。'),
    (3, '残差=(1,1,-1)。'), (3, '残差不等于(0,0,0)。'),
])
def test_consistent_or_conditional_statements_can_be_shown(n, text):
    assert read(n, text)


@pytest.mark.parametrize('n, text', [
    (1, 'uᵀv=0。'), (1, '两向量正交。'), (1, 'u 和 v 垂直。'), (1, '内积为零。'),
    (1, 'u·v不等于−2。'), (1, 'v·u=1/2。'), (1, 'u^Tv=1/0。'),
    (2, 'uᵀ(b−p)=1。'), (2, 'p=(1,1)ᵀ。'), (2, 'p−b=(2,-1)ᵀ。'),
    (2, 'b−p=0。'), (2, '残差为零向量。'), (2, 'p=(1,2)，原来的方法算错了。'),
    (3, 'b−p=(0,0,0)ᵀ，所以残差为零。'),
    (3, 'p=(0,1,−1)。'), (3, 'Aᵀ(b−p)=(1,0)。'),
    (3, 'b−p=(0,0)。'), (3, 'Aᵀ(b−p)不等于零。'),
    (3, '残差为零。'), (3, '投影向量 p=0。'),
    (1, 'u与v是正交的。'), (1, '两个向量互相垂直。'),
    (2, 'p=2u。'), (2, 'p=(1/2)u。'), (2, 'p=−u。'), (2, 'p≠u。'),
    (2, 'p=0.25·u。'), (2, 'p=(3/0)u。'), (2, 'p=2。'),
    (3, 'p=A(1,-1)ᵀ。'), (3, 'p=A(1,0,-1)ᵀ。'), (3, 'p不等于A(-1,1)ᵀ。'),
    (3, 'p=A · (1,1)^T。'), (3, 'p=A(0/0,0)^T。'),
    (3, '残差=(1,0,1)。'), (3, '残差=(0,0,0)。'),
])
def test_false_numeric_claim_withheld_without_regrading(n, text):
    assert read(n, text) is None


def test_zero_inner_product_both_directions():
    correct = {'uᵀv':'0'}
    assert screen(correct, 'u与v正交。')
    assert screen(correct, '两向量不正交。') is None
    assert screen(correct, '点积不等于零。') is None
    assert screen(correct, '如果内积不等于零，两向量不正交。')


@pytest.mark.parametrize('n,statement', [
    (2,'残差 r=(2,-1)，uᵀr=0。'),
    (2,'r=(-2,1)，rᵀu=0。'),
    (2,'‖r‖²=5。'), (2,'||b−p||^2=5。'),
    (2,'如果 r 为零，就说明 b 在直线上。'), (2,'r(A)=1。'),
    (3,'Aᵀr=(0,0)，‖r‖²=3。'), (3,'a₁ᵀr=0。'),
    (3,'r·a_2=0。'), (3,'rᵀr=3。'),
    (3,'若改用其他投影，新的残差平方和是 9。'),
    (3,'设想 a₁ᵀr=1。'), (3,'第 3 列不存在。'),
    (4,'残差 r=(1/6,−1/3,1/6)ᵀ。'),
    (4,'r=(−1/6,1/3,−1/6)ᵀ。'),
    (4,'残差平方和为1/6。'), (4,'‖Ax−b‖²=1/6。'),
    (4,'∥b−Ax∥^2=1/6。'), (4,'‖r‖²≠1。'),
    (4,'如果残差平方和为0，原方程组就有精确解。'),
    (4,'系数变化后，新残差平方和为19/6。'),
    (4,'若尝试 x=(0,0)，残差平方和为21。'),
    (4,'用另一个 x 验算时，新的残差 r=(1,2,4)。'),
])
def test_checked_residual_literals_and_hypotheticals(n, statement):
    assert read(n, statement) is not None


@pytest.mark.parametrize('n,statement', [
    (2,'uᵀr=1。'), (2,'r·u=1/4。'), (2,'残差r=(0,0)。'),
    (2,'‖b-p‖²=2。'), (2,'‖r‖²=4。'),
    (3,'Aᵀr=(0,1)。'), (3,'r=(2,1,-1)。'),
    (3,'a₁ᵀr=1。'), (3,'r·a_2=2。'), (3,'a2^Tr不为0。'),
    (3,'残差平方和为0。'), (3,'rᵀr=4。'),
    (4,'r=(1/6,-1/3,-1/6)。'), (4,'A^Tr=(0,1/3)。'),
    (4,'残差平方和不等于1/6。'), (4,'‖Ax−b‖²=1/3。'),
    (4,'‖b−Ax‖²=1/0。'), (4,'rᵀr=1/3。'),
    (4,'∥r∥^2=1。'), (4,'a₂·r=-1/3。'), (4,'Aᵀr不等于零。'),
])
def test_false_residual_or_column_claim_is_withheld(n, statement):
    assert read(n, statement) is None


def test_out_of_scope_names_are_not_automatically_converted():
    facts = {'p':['0','1','1'], 'b−p':['1','1','-1'], 'Aᵀ(b−p)':['0','0']}
    assert screen(facts, 'a₃ᵀr=1。') is not None
    assert screen(facts, 'uᵀr=1。') is not None
    assert screen(facts, '‖Ax−b‖²=1。') is not None
    assert screen(facts, '‖r‖=1。') is not None
    assert screen(facts, 'r=2。') is not None
    assert screen({'uᵀv':'3'}, 'r=(1,2)，rᵀr=5。') is not None
