"""Task-specific mathematical labels and partial work without answer-key guessing."""

import re

import pytest
import sympy as sp
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import FormatIssue, variant_expression
from coach.process_coach import explain
from coach.tutor_feedback import draft_note

R = 'linear-systems-03'
D = 'positive-definite-01'
P = 'positive-definite-02'
N = 'positive-definite-03'
F = 'positive-definite-04'


def check(q, *answers):
    e = get_exercise(q)
    return explain(e, diagnose(e, list(answers)))


@pytest.mark.parametrize(
    'q,raw,read',
    [
        (R, 'r(A)=1，r([A|b])=2', 'r=[[1,2]]'),
        (R, 'r(A|b)=2 r(A)=1', 'r=[[1,2]]'),
        (R, 'rank(A,b)=2；rank(A)=1', 'r=[[1,2]]'),
        (R, '系数矩阵的秩为1，增广矩阵秩为2', 'r=[[1,2]]'),
        (R, r'\operatorname{rank}([A\mid b])=2, R(A)=1', 'r=[[1,2]]'),
        (D, 'Δ₁=2,Δ₂=5', 'm=[[2,5]]'),
        (D, 'Δ2=2*3-1,Δ1=2', 'm=[[2,5]]'),
        (D, r'\Delta_{1}=2,\Delta_2=5', 'm=[[2,5]]'),
        (D, '一阶顺序主子式为2 二阶顺序主子式为5', 'm=[[2,5]]'),
        (P, '正=1 负=0 零=1', 'n=[[1,0,1]]'),
        (P, '零特征值个数为1；正惯性指数为1；负惯性指数为0', 'n=[[1,0,1]]'),
        (P, 'n₋=0,n₀=1,n₊=1', 'n=[[1,0,1]]'),
        (N, 'n_{+}=1,n_{-}=1,n_{0}=0', 'n=[[1,1,0]]'),
        (N, 'n+=1, n-=1, n0=0', 'n=[[1,1,0]]'),
        (F, '非正定', 'p=0'),
        (F, 'A 不正定', 'p=0'),
        (F, 'A不是正定矩阵', 'p=0'),
        ('orthogonality-01', 'uᵀv=-2', 's=-2'),
        ('orthogonality-01', '⟨u,v⟩=-2', 's=-2'),
        ('quadratic-form-04', 'Q(x)=2', 's=2'),
        ('quadratic-form-04', 'xᵀ A x=2', 's=2'),
        ('homogeneous-systems-04', '零空间维数=2', 'd=2'),
        ('basis-dimension-04', 'dim Col(A)=3', 'd=3'),
        ('diagonalization-04', '几何重数为1', 'd=1'),
        ('determinant-properties-03', '|2A|=-96', 'd=-96'),
        ('determinant-properties-04', '|A⁻¹B|=1/2', 'd=1/2'),
        ('determinant-properties-04', 'det(A^{-1}B)=1/2', 'd=1/2'),
    ],
)
def test_labelled_inputs_preserve_meant_result(q, raw, read):
    result = check(q, raw)
    assert result['status'] == 'verified' and result['goal_reached'], result
    assert result['steps'][0]['text'] == raw and result['steps'][0]['interpreted_as'] == read
    spec = get_exercise(q)['_check']
    payload = {'exercise_id': q, 'answer': spec}
    assert check_answer(spec, raw) and check_answer(spec, variant_expression(payload, raw))


@pytest.mark.parametrize(
    'q,lines,reading',
    [
        (R, ['r([A|b])=2', 'rank(A)=1'], 'r=[[1,2]]'),
        (D, ['Δ₂=5', 'Δ1=2'], 'm=[[2,5]]'),
        (P, ['零=1', '负=0', '正=1'], 'n=[[1,0,1]]'),
        (N, ['n+=1', 'n-=1, n0=0'], 'n=[[1,1,0]]'),
    ],
)
def test_rows_can_be_in_any_order_and_partials_remain_open(q, lines, reading):
    spec = get_exercise(q)['_check']
    for i in range(1, len(lines)):
        partial = check(q, *lines[:i])
        assert partial['status'] == 'in_progress' and not partial['goal_reached']
        assert '还需填写' in partial['coach']['detail']
        assert not check_answer(spec, '\n'.join(lines[:i]))
        with pytest.raises(FormatIssue):
            variant_expression({'exercise_id': q, 'answer': spec}, '\n'.join(lines[:i]))
    completed = check(q, *lines)
    assert completed['status'] == 'verified'
    assert [s['text'] for s in completed['steps']] == lines
    assert completed['steps'][-1]['interpreted_as'] == reading
    assert all(s['status'] == 'verified' for s in completed['steps'])
    assert check_answer(spec, '\n'.join(lines))


@pytest.mark.parametrize(
    'q,answers,i,term',
    [
        (D, ['Δ₁=1', 'Δ₂=5'], 0, '一阶'),
        (D, ['Δ₂=5', 'Δ₁=1'], 1, '一阶'),
        (D, ['Δ₁=2,Δ₂=7'], 0, '二阶'),
        (P, ['正=1', '零=1', '负=2'], 2, '负特征值'),
        (R, ['r(A)=1', 'r([A|b])=1'], 1, '增广矩阵'),
        (R, ['r(A)=2,r(A|b)=1'], 0, '系数矩阵'),
    ],
)
def test_first_bad_field_keeps_original_line(q, answers, i, term):
    result = check(q, *answers)
    assert result['first_issue'] == i and result['status'] == 'needs_revision'
    assert term in result['steps'][i]['reason']
    note = draft_note(get_exercise(q), answers)
    assert note['state'] == 'issue' and note['line'] == i + 1 and term in note['detail']
    assert not check_answer(get_exercise(q)['_check'], '\n'.join(answers))


@pytest.mark.parametrize(
    'q,text',
    [
        (R, 'r(A)=1,r(A)=2'),
        (R, 'r(A)=1,r(Ab)=2'),
        (R, 'r(A)=1,r([A|B])=2'),
        (R, 'r(A)=1,r(A|b)=2,所以有解'),
        (R, 'r(A)=1 | r(A|b)=2'),
        (D, 'Δ1=2,Δ1=5'),
        (D, 'Δ1=2,Δ2=1/0'),
        (D, 'Δ₁=2 Δ₂=5,,'),
        (P, '正=1,负=0,正=1'),
        (P, '正=1,负=0,零=1,正定'),
        (P, 'n{+=1,n-=0,n0=1'),
        (P, 'p=1,q=0,r=1'),
        (P, 'n+=1,n-=0,n0=1说明全为正'),
        (N, '正=1 负=1 未知=0'),
        (F, 'A是不是正定矩阵'),
        (F, 'A一定不定'),
        (F, '不是非正定'),
        (F, '非正定，因为特征值全为正'),
        (F, '半正定'),
        (F, 'A正定吗'),
        (F, 'A是否正定'),
        ('determinant-properties-03', '|A|=-96'),
        ('determinant-properties-04', '|B⁻¹A|=1/2'),
        ('orthogonality-01', 'uᵀu=-2'),
        ('quadratic-form-04', 'Q(y)=2'),
    ],
)
def test_extra_claims_ambiguous_missing_or_mismatched_labels_never_accepted(q, text):
    assert not check_answer(get_exercise(q)['_check'], text)
    assert not check(q, text)['goal_reached']


def test_duplicate_lines_must_be_clarified_not_silently_overwritten():
    assert check(D, 'Δ1=2', 'Δ1=2', 'Δ2=5')['status'] == 'uncertain'
    raw = ['1=7', 'Δ₂=5', 'Δ₁=2']
    z = check(D, *raw)
    assert z['first_issue'] == 0 and z['final_check'] == {'index': 2, 'correct': True}


def test_boolean_task_uses_the_generated_matrix():
    flags = set()
    # Include the semidefinite boundary fixture used by the course catalog.
    for seed in range(40):
        payload = generate_variant(F, seed)
        spec = payload['answer']
        positive = spec['value'] == '1'
        flags.add(positive)
        for label, want in [('正定', positive), ('A是正定矩阵', positive), ('非正定', not positive)]:
            assert check_answer(spec, variant_expression(payload, label)) == want
    assert len(flags) == 2


def test_no_attempt_consumed_for_ambiguous_or_partial_rank_pair(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as c:
        token = c.post('/api/auth/guest', json={}).json()['token']
        c.headers['Authorization'] = 'Bearer ' + token
        base = c.post('/api/sessions', json={'exercise_id': R, 'steps': ['r(A)=1', 'r(A|b)=2']}).json()
        variant = c.post('/api/sessions/' + base['id'] + '/variant', json={}).json()
        path = '/api/variants/' + variant['id'] + '/answer'
        for raw in ['r(A)=1', 'r(A)=1,r(A)=1', 'r(A|b)=2，r(A)=1，增广矩阵的秩为2']:
            resp = c.post(path, json={'answer': raw})
            assert resp.status_code == 422 and '不计作答' in resp.json()['detail']
        data = list(map(int, re.findall(r'-?\d+', variant['latex'])))
        a, b = sp.Matrix(3, 2, data[:6]), sp.Matrix(3, 1, data[6:])
        answer = f'r(A|b)={a.row_join(b).rank()}，r(A)={a.rank()}'
        grade = c.post(path, json={'answer': answer}).json()
        assert grade['attempts'] == 1 and grade['correct'] and grade['first_correct']


@pytest.mark.parametrize('seed', [0, 1, 2, 8, 19])
@pytest.mark.parametrize(
    'q,key,template,stale',
    [
        ('determinant-properties-03', 'scale', 'det({}A)', 'det(2A)'),
        ('determinant-properties-03', 'scale', '|{}A|', '|2A|'),
        ('diagonalization-04', 'eigenvalue', 'dim E_{{{}}}', 'dim E₁'),
        ('diagonalization-04', 'eigenvalue', 'dim E{}', 'dim E_1'),
    ],
)
def test_variant_names_match_the_given_problem(q, key, template, stale, seed):
    payload = generate_variant(q, seed)
    spec = payload['answer']
    label = template.format(spec['parameters'][key])
    suffix = '=' + spec['value']
    assert check_answer(spec, label + suffix)
    assert check_answer(spec, variant_expression(payload, label + suffix))
    assert not check_answer(spec, stale + suffix)
    with pytest.raises(FormatIssue):
        variant_expression(payload, stale + suffix)
