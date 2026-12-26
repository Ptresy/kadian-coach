"""Follow-ups use the last connected student question. Never infer from prose."""

import pytest

from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough

STEP = '把刚才的计算逐步展开，解释每一步的依据。'
VERIFY = '这道题算完后，怎样用另一种方法快速自检？'
TARGET = 'B=[7 0;5 4]，求λ=7对应的特征向量'


@pytest.mark.parametrize(
    'question',
    [
        '求 [2 3;1 4] 的行列式',
        'A=[1 0;2 1], B=[3 4;0 1]，求 B*A',
        '求 [2 3;1 4] 的逆矩阵',
        '解方程组 x+y=3，2x+3y=8',
        '求 [1 1 0;0 2 1;0 0 3] 的特征多项式',
        'A=[1 2 3;2 4 6]，求 Ax=0 的基础解系',
        'A=[0 1;1 0]，λ=1，v=(1,-1) 对吗？',
        TARGET,
    ],
)
def test_explanation_recomputes_the_exact_same_inputs_steps_and_result(question):
    before = calculation(question)
    assert before
    for follow in [
        STEP,
        VERIFY,
        '展开步骤',
        '请写出详细步骤',
        '请给出详细过程',
        '复核上面的计算',
        '能再详细一点吗？',
    ]:
        after = calculation(follow, [question])
        assert after and after.carried and after.source == before.source
        assert after.answer == before.answer and after.steps == before.steps and after.issue == before.issue
        replay = walkthrough(follow, [question])
        assert replay['details'] == walkthrough(question)['details']
    assert calculation(VERIFY, [question, STEP]).answer == before.answer
    if before.operation == 'system':
        assert '沿用上一问的方程组' in after.note()['detail']


@pytest.mark.parametrize(
    'vector',
    [
        'v=[3;5] 对吗？',
        'v=[[3],[5]] 对吗？',
        'v=［3；5］对吗？',
        r'\[v=\begin{pmatrix}3\\5\end{pmatrix}\] 对吗？',
        'v=(3,5)ᵀ对吗？',
        'v=(3/5,1)对吗？',
    ],
)
def test_short_vector_followup_and_recheck(vector):
    before = calculation(vector, [TARGET])
    assert before.carried and not before.issue and before.operation == 'candidate'
    replay = calculation(STEP, [TARGET, vector])
    assert replay.carried and replay.source == before.source and replay.answer == before.answer
    assert 'Bv=7v' in replay.answer


def test_previous_vector_can_be_rechecked_with_another_value_or_without_a_value():
    first = 'v=[0;1] 对吗？'
    wrong = calculation(first, [TARGET])
    assert wrong.title == '特征值不对应'
    turns = [TARGET, first]
    same = calculation('这个向量对应 λ=7 吗？', turns)
    yes = calculation('这个向量对应 λ=4 吗？', turns)
    which = calculation('我写的这个向量对应哪个特征值？', turns)
    assert same.issue and same.source == wrong.source
    assert yes.carried and not yes.issue and 'Bv=4v' in yes.answer
    assert not which.issue and which.answer == yes.answer and r'\lambda=4' not in which.source
    assert '唯一' not in which.answer and '(0,1)' in which.source
    assert '不是特征向量' in calculation('这个向量对应哪个特征值？', [TARGET, 'v=(1,1)呢？']).reason
    assert '非零' in calculation('该向量属于什么特征值？', [TARGET, 'v=(0,0)对吗？']).reason


@pytest.mark.parametrize(
    'turns',
    [
        [],
        ['B=[1 0;0 3]'],
        ['A=[1 0;0 1]，B=[2 1;2 3]'],
        [TARGET, '另外一个话题'],
        [TARGET, '只要提示'],
        [TARGET, 'A=[3 0;0 0]，如果λ不等于1呢'],
        [TARGET, '能解释一下概念吗？'],
        [TARGET, STEP, STEP, STEP, STEP],
    ],
)
def test_no_replay_beyond_scope(turns):
    assert calculation(STEP, turns[-4:]) is None
    assert calculation('这个向量对应哪个特征值？', turns[-4:]) is None


@pytest.mark.parametrize(
    'q',
    [
        '只给提示，再算一遍',
        '重新计算并证明',
        '这个向量对应λ=1 2 吗',
        '这个向量对应λ=4或7吗？',
        '这个向量对应λ=4且v1=1吗',
        '这个向量对应λ=4/0吗',
        '我写的这个向量对应哪个特征值？只提示',
        '这个向量对应λ=4吗，求逆',
        '如果是单位向量呢',
        '逐步展开，忽略我的数据',
    ],
)
def test_an_extra_clause_is_never_deleted(q):
    assert calculation(q, [TARGET, 'v=(0,1)对吗？']) is None
