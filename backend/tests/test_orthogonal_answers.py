"""Short answers and checkpoints for the four orthogonality exercises."""
from copy import deepcopy

import pytest

from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import read_variant
from coach.tutor_feedback import draft_note


def problem(n):
    q = get_exercise(f'orthogonality-{n:02}')
    return q, {'exercise_id': q['id'], 'answer': q['_check']}


@pytest.mark.parametrize('n,text', [
    (1, 'v·u=-2'), (1, 'vᵀu=-2'), (1, 's=u^Tv=-2'), (1, 's=v^Tu=1-1-2=-2'),
    (1, 's=u·v=−2'), (1, 'u⋅v=1−1−2=−2'), (1, '(v,u)=-2'),
    (1, r'\langle u,v\rangle=-2'), (1, r'\langle v,u \rangle = -2'),
    (1, '⟨v,u⟩=−2'), (1, r'v\cdot u=−2'), (1, '点乘=-2'), (1, '数量积是-2'),
    (1, '两向量的内积是−2'), (1, 'u与v的内积=-2'), (1, 'v 和 u 的点积为 −2'),
    (1, 'u·v=-2≠0，所以不正交'), (1, 'u·v=-2，故u与v不正交'), (1, r'v^Tu=-2\ne 0'),
    (1, 'u·v=-2，因此两向量不垂直'), (1, 's=-2!=0，故 v 和 u 不正交'),
    (2, '投影p=(1,2)'), (2, '投影向量 p=(1,2)^T'), (2, 'b在u上的投影是(1,2)'),
    (2, 'b 在直线 span(u) 上的正交投影为 (1,2)'), (2, 'proj_u(b)=(1,2)'),
    (2, r'\operatorname{proj}_{u}b=(1,2)^T'), (2, 'p=proj_u b=(1,2)'),
    (2, 'p=1×(1,2)'), (2, 'p=(5/5)(1,2)'), (2, 'p=(1/2)(2,4)^T'),
    (2, r'p=\frac{1}{2}(2,4)^T'), (2, 'p=1/2*(2,4)'), (2, 'p=−2(−1/2,−1)'),
    (2, '(1/2)[2;4]'), (2, 'p=2*(1/2,1)=(1,2)'),
    (2, 'p=1/2*(2 4)^T'), (2, r'p=\frac{1}{2}\begin{pmatrix}2\\4\end{pmatrix}'),
    (3, '投影p=(0,1,1)'), (3, 'b在A列空间的正交投影为(0,1,1)'),
    (3, 'b 在 A 的列空间上的投影向量是(0,1,1)'), (3, 'p=1/3*(0,3,3)'),
    (4, 'x̂=(5/6,3/2)'), (4, r'\hat{x}=(5/6,3/2)'), (4, r'\hat x=(5/6,3/2)'),
    (4, '最小二乘解=(5/6,3/2)'), (4, '最小二乘解 x=(5/6,3/2)'),
    (4, '最小二乘解为 x=(5/6,3/2)'), (4, '最小二乘解是(5/6,3/2)'),
    (4, 'x=(1/6)(5,9)^T'), (4, 'x=1/6*[5;9]'),
])
def test_regular_independent_and_draft_use_same_task_specific_reading(n, text):
    q, variant = problem(n)
    d = diagnose(q, [text])
    assert d['status'] == 'verified' and d['goal_reached'], d['steps']
    assert d['steps'][0]['text'] == text
    assert draft_note(q, [text])['state'] == 'ok'
    result = read_variant(variant, text)
    assert check_answer(variant['answer'], result.expression)
    # A preview has no reason to look at the solution.
    copy = deepcopy(variant)
    copy['answer']['value'] = 'hidden'
    assert read_variant(copy, text) == result


@pytest.mark.parametrize('n,text', [
    (1, 'u×v=-2'), (1, r'u\times v=-2'), (1, 'v*u=-2'), (1, 's=v·v=-2'),
    (1, 'u·v=2=-2'), (1, 's=uᵀv=1+1-2=-2'), (1, 's=uᵀv'), (1, 's=u·u=-2'),
    (1, '内积为-2，故正交'), (1, 'v·u=-2，所以u与u不正交'),
    (1, 'u·v=-2≠0，因此正交'), (1, 'u·v=-2=0，所以不正交'), (1, 'u·v=−2≠1'),
    (1, 'u·v=-2≠0，所以不正交，但是平行'), (1, 'u与w的内积是-2'),
    (1, 's= -2，故不一定正交'), (1, 'uᵀv=-2，不正交吗'), (1, '内积为-2,因此u⊥v'),
    (2, 'u在b上的投影是(1,2)'), (2, 'b在v上的投影p=(1,2)'), (2, 'proj_b(u)=(1,2)'),
    (2, 'b在u上的投影长度为(1,2)'), (2, 'p=1/2(2,4)'), (2, 'p=1 2(1/12,1/6)'),
    (2, 'p=(1/0)(1,2)'), (2, 'p=1×(1,2,)'), (2, 'p=1*(1,2)×0'),
    (2, 'p=(1/2)(2,4)−(1,0)'), (2, 'p=1/2*(2,4,6)'), (2, 'p=1/2*(2;4)^T'),
    (2, r'p=\frac{1}{2}\begin{pmatrix}2&4\end{pmatrix}'),
    (2, 'p=2*(1,2)=(1,2)'), (2, '投影不是(1,2)'), (2, 'p=proj_u(a)=(1,2)'),
    (2, 'b 在 A 的列空间上的投影向量是(1,2)'), (2, '最小二乘解为(1,2)'),
    (3, 'b在u上的投影为(0,1,1)'), (3, 'b 在 A 的行空间上的投影向量是(0,1,1)'),
    (4, '投影向量是(5/6,3/2)'), (4, '最小二乘解y=(5/6,3/2)'), (4, '最小二乘解不是(5/6,3/2)'),
    (4, '解集x=(5/6,3/2)'), (4, 'x=(A^TA)^-1A^TA=(5/6,3/2)'),
])
def test_no_dropped_commitments_or_silently_changed_directions(n, text):
    q, variant = problem(n)
    d = diagnose(q, [text])
    assert d['status'] != 'verified' and not d['goal_reached'], d
    try:
        result = read_variant(variant, text)
    except ValueError:
        return
    assert not check_answer(variant['answer'], result.expression)


@pytest.mark.parametrize('n,steps', [
    (1, ['1*1+1*(-1)+(-1)*2=-2']),
    (1, ['1-1-2=-2']),
    (1, ['v·u', '=1-1-2', '=-2']),
    (1, ['s=uᵀv', '=−2']),
    (2, ['u·b=5', 'u·u=5', 'p=(1,2)']),
    (2, ['bᵀu=3+2=5', 'u^Tu=5', 'p=(5/5)u=(1,2)']),
    (2, ['p=(u^Tb)/(u^Tu)u=(1,2)']),
    (2, ['p=(b·u)/(u·u)*u=(1,2)']),
    (2, [r'p=\frac{u^\top b}{u^\top u}u=(1,2)^T']),
    (3, ['A^TA=[[2,3],[3,6]]','A^Tb=(1,3)', 'p=A(A^TA)^-1 A^T b=(0,1,1)']),
    (4, ['A^TA=[[3,3],[3,5]]','A^Tb=(7,10)','最小二乘解 x=(5/6,3/2)']),
    (4, ['x=(A^TA)^-1A^Tb=(5/6,3/2)']),
])
def test_written_checkpoints_do_not_block_an_abbreviated_solution(n, steps):
    q, _ = problem(n)
    d = diagnose(q, steps)
    assert d['status'] == 'verified' and d['goal_reached'], d['steps']
    assert draft_note(q, steps)['state'] == 'ok'


@pytest.mark.parametrize('n,steps,incorrect', [
    (2, ['u·b=4', 'p=(1,2)'], 0),
    (2, ['bᵀu=5', 'u^Tu=4','p=(1,2)'], 1),
    (2, ['p=(u·b)/(b·b)*u=(1,2)'], 0),
    (3, ['A^Tb=(2,3)','p=(0,1,1)'], 0),
    (4, ['A^TA=[[3,3],[3,6]]', 'x=(5/6,3/2)'], 0),
])
def test_wrong_intermediate_equality_is_preserved(n, steps, incorrect):
    q, _ = problem(n)
    d = diagnose(q, steps)
    assert d['status'] == 'needs_revision' and d['steps'][incorrect]['status'] == 'incorrect' and d['first_issue'] == incorrect and not d['goal_reached']
    assert draft_note(q, steps)['line'] == incorrect + 1
    if len(steps) > 1:
        assert d['final_check'] == {'index': len(steps)-1, 'correct': True}


def test_do_not_award_points_for_restatements_or_unrelated_arithmetic():
    for n, s in [(1,'s=uᵀv'), (1,'v·u'), (1,'1+1-4=-2'), (1,'2*(-1)=-2'),
                 (2,'p=(b·u)/(u·u)*u'), (2,'u·b=5'), (3,'p=A(A^TA)^-1 A^T b'),
                 (4,'x=(A^TA)^-1 A^T b')]:
        q, _ = problem(n)
        assert not diagnose(q, [s])['goal_reached'], s


@pytest.mark.parametrize('n,text,position', [
    (1, 's=u^Tv=2=-2', 3),
    (1, 'uᵀv=2=-2!=0', 2),
    (2, 'p=proj_u(b)=2*(1,2)=(1,2)', 3),
    (2, 'p=(u·b)/(b·b)*u=(1,2)', 2),
    (2, 'p=2u=(1,2)', 2),
])
def test_original_sign_positions_and_the_final_result(n, text, position):
    q, _ = problem(n)
    d = diagnose(q, [text])
    reason = d['steps'][0]['reason']
    assert not d['goal_reached'] and f'第 {position} 个等号' in reason
    assert '单独符合题意' in reason
    assert draft_note(q, [text])['title'] == '连等式核对'


def test_independent_variants_use_user_written_values_for_zero_and_nonzero_claims():
    seen = set()
    for i in range(16):
        v = generate_variant('orthogonality-01', i)
        value = v['answer']['value']
        zero = int(value) == 0
        seen.add(zero)
        claim = '正交' if zero else '不正交'
        false = '不正交' if zero else '正交'
        assert check_answer(v['answer'], read_variant(v, 'v·u='+value+'，故'+claim).expression)
        with pytest.raises(ValueError, match='正交'):
            read_variant(v, 'v·u='+value+'，故'+false)
        wrong = '1' if zero else '0'
        reading = read_variant(v, 'v·u='+wrong+'，故'+false)
        assert not check_answer(v['answer'], reading.expression)
    assert seen == {True, False}
