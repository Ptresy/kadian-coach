"""The tutor should expose a failed condition, never infer an unobserved mistake."""
from copy import deepcopy
from random import Random

import pytest
import sympy as sp

from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.process_coach import explain
from coach.step_analysis import verified_condition
from coach.tutor_feedback import draft_note, mismatch


def problem(n):
    return get_exercise(f'orthogonality-{n:02d}')


@pytest.mark.parametrize('n,entry,label,proof', [
    (1, 'v·u=0，故正交', '逐项点积', '1，-1，-2'),
    (1, 's=2', '逐项点积', '第 3 项'),
    (1, 's=1+1+2=4', '逐项点积', '1，-1，-2'),
    (1, 's=[[1],[-2],[3]]', '点积是一个数', '数值'),
    (2, '(3,1)', '投影方向', '不在'),
    (2, 'p=b', '投影方向', '不在'),
    (2, 'p=(0,0)', '残差正交', 'uᵀ(b−p)=5'),
    (2, '(2,4)', '残差正交', 'uᵀ(b−p)=-5'),
    (2, 'p=2u=(2,4)', '残差正交', 'uᵀ(b−p)=-5'),
    (2, 'p=5', '投影向量', '2 行 1 列'),
    (2, 'p=[[1,2]]', '投影向量', '2 行 1 列'),
    (2, 'u·b=4', '逐项点积', '3，2'),
    (2, 'bᵀu=3+3=6', '逐项点积', '3，2'),
    (2, 'uᵀu=1', '逐项点积', '1，4'),
    (2, '4=bᵀu', '逐项点积', '3，2'),
    (3, 'p=(1,2,0)', '投影所属空间', 'nᵀp=-3'),
    (3, 'p=(0,0,0)', '残差正交', '第 1 列'),
    (3, 'p=(0,0,0)', '残差正交', '内积为 1'),
    (3, 'p=(-1,1)', '投影向量', '系数'),
    (3, 'AᵀA=[[2,4],[3,6]]', '正规方程的矩阵', '第 1 行第 2 列'),
    (3, 'Aᵀb=(1,5)', '正规方程的右端', '第 2 项'),
    (4, 'A^Tb=(7,9)', '正规方程的右端', '第 2 项'),
    (4, 'A^TA=[[3,3],[3,4]]', '正规方程的矩阵', '第 2 行第 2 列'),
    (4, '[[1],[10]]=A^Tb', '正规方程的右端', '第 1 项'),
    (4, 'AᵀA=[[3,3]]', '正规方程的矩阵', '2 行 2 列'),
    (4, 'Aᵀb=[[7,10]]', '正规方程的右端', '2 行 1 列'),
])
def test_error_explains_a_specific_constraint(n, entry, label, proof):
    ex = problem(n)
    diagnosis = explain(ex, diagnose(ex, [entry]))
    assert diagnosis['status'] == 'needs_revision' and not diagnosis['goal_reached']
    step = diagnosis['steps'][0]
    assert step['status'] == 'incorrect' and step['text'] == entry
    assert step.get('issue_label') == label, step
    assert proof in step['reason'] and 0 < len(step['reason']) <= 220
    note = draft_note(ex, [entry])
    assert note['title'] == label and note['state'] == 'issue'
    assert note['line'] == 1 and note['detail'] == step['reason']


@pytest.mark.parametrize('n,entry,proof', [
    (1, 's=-2', '1，-1，-2'),
    (1, 'v·u=-2，故不正交', '不正交'),
    (2, '投影为(1,2)', 'uᵀ(b−p)=0'),
    (2, 'p=(u·b)/(u·u)*u=(1,2)', 'b−p=(2,-1)ᵀ'),
    (3, 'p=(0,1,1)', 'Aᵀ(b−p)=(0,0)ᵀ'),
    (3, 'p=(0,1,1)', 'b−p=(1,1,-1)ᵀ'),
])
def test_positive_evidence_only_after_verification(n, entry, proof):
    ex = problem(n)
    diagnosis = explain(ex, diagnose(ex, [entry]))
    assert diagnosis['goal_reached']
    evidence = verified_condition(ex, diagnosis)['等价性核对']
    assert proof in evidence and proof in draft_note(ex, [entry])['detail']
    assert mismatch(ex, diagnosis['steps'][0]) is None


@pytest.mark.parametrize('n,steps,label', [
    (2, ['uᵀb=4', 'p=(1,2)'], '逐项点积'),
    (3, ['AᵀA=[[2,4],[3,6]]', 'p=(0,1,1)'], '正规方程的矩阵'),
    (4, ['Aᵀb=(7,9)', 'x=(5/6,3/2)'], '正规方程的右端'),
    (2, ['p=2u=(1,2)'], '连等式核对'),
    (1, ['s=2=-2'], '连等式核对'),
])
def test_early_error_and_correct_last_value_remain_distinct(n, steps, label):
    ex = problem(n)
    d = explain(ex, diagnose(ex, steps))
    assert d['coach']['label'] == label and d['first_issue'] == 0
    assert not d['goal_reached'] and not verified_condition(ex, d)
    if len(steps) > 1:
        assert d['final_check']['correct']
        assert '末行结果正确' in draft_note(ex, steps)['detail']


@pytest.mark.parametrize('n,entry', [
    (1, 'u×v=-2'), (1, 's=uᵀv'), (1, '1=2'), (1, 'u·v=-2，故正交'),
    (2, 'uᵀb=5'), (2, 'p=(b·u)/(u·u)*u'), (2, 'p=我不确定'),
    (3, 'AᵀA=[[2,3],[3,6]]'), (3, 'Aᵀb=(1,3)'), (4, 'Aᵀb=(7,10)'),
])
def test_no_hint_masquerading_as_a_proof_on_unknown_or_unfinished_work(n, entry):
    ex = problem(n)
    d = explain(ex, diagnose(ex, [entry]))
    assert not d['goal_reached'] and not verified_condition(ex, d)
    assert not mismatch(ex, d['steps'][0])

def test_hints_follow_public_givens_without_reading_a_key():
    rng = Random(627013)
    for n in (2, 3):
        ex = deepcopy(problem(n))
        check = ex['_check']
        check.pop('value')
        for _ in range(45):
            q = rng.randint(1, 9)
            a = sp.Matrix([1, q]) if n == 2 else sp.Matrix([[1, q], [0, 1], [1, q+1]])
            b = sp.Matrix([rng.randint(-7, 7) for _ in range(a.rows)])
            check['matrices'] = {'u' if n == 2 else 'A': a.tolist(), 'b': b.tolist()}
            # Solve the defining conditions, then independently perturb along
            # and perpendicular to the column space.
            p = a * (a.T*a).inv() * a.T*b
            outside = sp.Matrix([-q, 1]) if n == 2 else sp.Matrix([-1, -1, 1])
            for candidate, expected in [
                (p, None), (p+a[:,0], '残差正交'),
                (p+outside, '投影方向' if n == 2 else '投影所属空间'),
            ]:
                item = {'status':'incorrect', 'text':'p='+str(candidate.tolist()), 'reason':''}
                result = mismatch(ex, item)
                if expected:
                    assert result and result[0] == expected
                else:
                    assert result is None


def test_unsupported_and_incomplete_work_cannot_create_evidence():
    for n, entry in [(1, 's=1'), (1, 's=2=-2'), (2, 'p=2u=[[1],[2]]'),
                     (2, 'p=[[3],[1]]'), (3, 'p=[[0],[0],[0]]')]:
        ex = problem(n)
        # Even a stale 'verified' label requires a fresh numerical check.
        d = {'status':'verified', 'goal_reached':True, 'steps':[{'status':'verified','text':entry}]}
        assert verified_condition(ex, d) == {}
        d['steps'][0]['text'] = '未得到数值'
        assert verified_condition(ex, d) == {}


@pytest.mark.parametrize('text', ['s=(1,-1,-2)', '1,-1,-2', 'v·u=1,-1,-2', '(1,-1,-2)=s'])
def test_unlabelled_list_of_terms_is_repairable_not_graded(text):
    from coach.math_input import read_variant

    ex = problem(1)
    note = draft_note(ex, [text])
    assert note['state'] == 'pending' and '点积是一个数' in note['detail']
    assert diagnose(ex, [text])['status'] == 'uncertain'
    with pytest.raises(ValueError, match='点积是一个数'):
        read_variant({'exercise_id': ex['id'], 'answer': ex['_check']}, text)

@pytest.mark.parametrize('entry', ['1 -1 -2', 's=(1 -1 -2)', 's=1 - 1 - 2', 's=(1-1-2)'])
def test_signed_arithmetic_stays_a_scalar(entry):
    assert diagnose(problem(1), [entry])['goal_reached']
