"""A local verification cannot be contradicted by a later cloud explanation."""
import json

import pytest

from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.orthogonal_review import screen
from coach.process_coach import explain
from coach.step_analysis import _read, prepare, verified_condition

_ANSWERS = {1:'-2', 2:'p=(1,2)', 3:'p=(0,1,1)'}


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
