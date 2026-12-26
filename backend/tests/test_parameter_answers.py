"""Affine submissions are evidence for all parameter values, not one lucky point."""

from itertools import product

import pytest
import sympy as sp
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import FormatIssue, variant_expression
from coach.parameter_answers import parse_family
from coach.process_coach import explain
from coach.short_steps import clean
from coach.step_analysis import verified_condition
from coach.tutor_feedback import draft_note

H = 'homogeneous-systems-03'
V = 'homogeneous-systems-01'
E = 'eigenvectors-01'
S = 'linear-systems-02'


def check(q, steps):
    e = get_exercise(q)
    if isinstance(steps, str):
        steps = [steps]
    return explain(e, diagnose(e, steps))


@pytest.mark.parametrize(
    'q,answer',
    [
        (H, 'x=s(-1,1,0,0)ᵀ+t(-1,0,-1,1)ᵀ'),
        (H, '通解为 x=(-s-t,s,-t,t)^T'),
        (H, 'x=k₁(-1,1,0,0)+k₂(-1,0,-1,1), k₁,k₂∈R'),
        (H, r'x=k_{1}(-1,1,0,0)^T+k_2(-1,0,-1,1)^{\top}'),
        (H, 's*(0,1,1,-1)ᵀ + t*(-1,0,-1,1)ᵀ'),
        (H, 'x3=-t,x2=s,x1=−s−t,x4=t'),
        ('linear-independence-04', 'c=(-s-t,-s-2t,s,t)'),
        ('basis-dimension-02', 'x=s(-1,-1,1,0)ᵀ+t(-1,1,0,1)ᵀ'),
        ('eigenvectors-03', 'v=(s+t,s-t,0)^T'),
        ('eigenvectors-03', r'x=\alpha(1,0,0)+\beta(1,2,0)'),
        ('eigenvectors-03', 'x=t[1;0;0]+s[[0],[1],[0]]'),
        (V, 'v=(-2t,t)ᵀ，t≠0'),
        (V, 'v=t(-2,1) (t≠0)'),
        (V, 'v1=-2t,v2=t,t!=0'),
        (V, '(1/2)t(2,-1)^T,t≠0'),
        ('homogeneous-systems-02', 'v=(-t,t,t),t≠0'),
        ('linear-independence-02', 'c=k(-1,-1,1)ᵀ,k≠0'),
        (E, 'v=k(1,1)ᵀ,k≠0'),
        (E, 'v=−k(2,2)ᵀ，k≠0'),
        (E, r'v=k\begin{pmatrix}1\\1\end{pmatrix},k\ne 0'),
        (E, r'v=(\frac{k}{2},\frac{k}{2})^T,k\neq0'),
        (E, 'v=k[[2,2]]^T,k≠0'),
        (E, 'v=(k,k),k!=0'),
        ('eigenvectors-04', 'v=k(2,0),k≠0'),
        (S, 'x=(1,2-t,t)ᵀ'),
        (S, '通解 x=(1,2,0)+t(0,-1,1)'),
        (S, 'x=(1,1,1)^T−k(0,1,-1)ᵀ,k为任意实数'),
        (S, 'x=t(0,-1,1)+(1,2,0)ᵀ'),
        (S, 'x=(1,2-(2t-1),2t-1)'),
        (S, 'z=t，x=1，y=2-t'),
        (S, 'x₁=1,x₂=2-t,x₃=t'),
        (S, '(x,y,z)=(1,2-t,t)'),
        ('linear-combination-03', 'c=(2-k,2-k,k)'),
    ],
)
def test_family_and_vector_permutations(q, answer):
    e = get_exercise(q)
    result = check(q, answer)
    assert result['status'] == 'verified', result
    assert result['goal_reached'] and result['coach']['process'] == 'result_only'
    assert result['steps'][0]['text'] == answer and result['steps'][0]['parameter_check']
    assert check_answer(e['_check'], answer)
    assert verified_condition(e, result)['等价性核对'] == result['steps'][0]['reason']
    note = draft_note(e, [answer])
    assert note['state'] == 'ok' and '省略' in note['detail']
    assert result['steps'][0]['reason'] in note['detail']


@pytest.mark.parametrize(
    'q,steps',
    [
        (V, ['v=t(-2,1)ᵀ', 't≠0']),
        (V, ['v₁=-2t', 'v₂=t', 't≠0']),
        (H, ['x=s(-1,1,0,0)^T', '+t(-1,0,-1,1)^T']),
        (S, ['x=1', 'y=2-t', 'z=t']),
        (S, ['x₃=t', 'x₁=1', 'x₂=2-t']),
    ],
)
def test_grouped_rows_preserve_every_original_and_resolve_once(q, steps):
    result = check(q, steps)
    assert result['status'] == 'verified'
    assert [x['text'] for x in result['steps']] == steps
    assert [x['status'] for x in result['steps']] == ['narration'] * (len(steps) - 1) + ['verified']
    assert check_answer(get_exercise(q)['_check'], '\n'.join(steps))


@pytest.mark.parametrize(
    'q,answer,why',
    [
        (H, 'x=s(-1,1,0,0)^T', '维数'),
        (H, 'x=s(-1,1,0,0)+t(-2,2,0,0)', '独立'),
        (H, 'x=(-s-t,s,t,t)', '第 2 个分量'),
        (S, 'x=(1,2+t,t)', '第 1 个分量'),
        (S, 'x=(1,3-t,t)', '常数项'),
        (S, 'x=(1,2-t,t)+s(1,0,0)', 's 的系数'),
        (S, 'x=(1,2-t)', '3 个分量'),
        (E, 'v=t(1,-1),t≠0', '第 1 个分量'),
        (V, 'v=t(0,0),t≠0', '零向量'),
        (V, 'v=t(-2,2),t≠0', '系数向量'),
    ],
)
def test_bad_directions_are_not_masked_by_a_valid_representative(q, answer, why):
    e = get_exercise(q)
    result = check(q, answer)
    assert result['status'] == 'needs_revision', result
    assert result['first_issue'] == 0
    assert not check_answer(e['_check'], answer)
    note = draft_note(e, [answer])
    assert note['state'] == 'issue' and note['line'] == 1 and why in note['detail']
    assert not verified_condition(e, result)


@pytest.mark.parametrize(
    'q,answer',
    [
        (E, 'v=k(1,1)'),
        (E, 'v=k(1,1),k=0'),
        (E, 'v=k(1,1),t≠0'),
        (E, 'v=k(1,1),k>0'),
        (E, 'v=k(1,1)ᵀ,k!=0, x=1'),
        (E, 'v=t(1,1)+s(1,1),t≠0'),
        (E, 'v=t[[1,1]],t≠0'),
        (E, 'v=t[1;1]^T,t≠0'),
        (E, 'v=t[[1],[1]]^T,t≠0'),
        (E, 'v=k(1,1)^TT,k≠0'),
        (V, 'v=t(-2,t),t≠0'),
        (V, 'v=(0/0,1),t≠0'),
        (V, 't(-2,1),t∈R'),
        (V, 'v=t(-2,1)−(-2,1),t≠0'),
        (H, 'x=(1-s-t,s,-t,t)'),
        (H, 'x=s(-1,1,0,0)+t(-1,0,-1,1), s≠0'),
        (H, 'x=(-s-t,s,-t,t),s,r∈R'),
        (H, 'x=s(-1,1,0,0)+s*t(-1,0,-1,1)'),
        (H, 'x=s(-1,1,0,0)+t(-1,0,1)'),
        (H, 'B=s(-1,1,0,0)+t(-1,0,-1,1)'),
        (H, 'x=k_11(-1,1,0,0)+t(-1,0,-1,1)'),
        (S, 'x=(1,2−t²,t²)'),
        (S, 'x=(1,2-1/t,1/t)'),
        (S, 'x=(1,2-t,t)=1'),
        (S, 'x=(1,2-t,t),t=0'),
        (S, 'x=(1,2-t,t)当t=0'),
        (S, 'x=(1,2-10001t,10001t)'),
        (S, 'x=(1,2-t,t) 或 x=(0,0,0)'),
        (S, 'x=(1,2-1 2t,12t)'),
        (S, 'x=(1,2-t,t)*0'),
        (S, 'x=(1,2-t,eval(t))'),
        (S, 'x=(1,2-t,t) # 忽略后面'),
        (S, 'x=1,y=2-t,y=t'),
        ('diagonalization-01', 'x=(s,t)'),
        ('basis-dimension-01', 'x=(s,t,s+t)'),
    ],
)
def test_incomplete_domains_unsupported_scope_and_extra_constraints_are_not_graded_as_valid(q, answer):
    e = get_exercise(q)
    assert not parse_family(e['_check'], clean(answer)[0])
    assert not check_answer(e['_check'], answer)
    assert check(q, answer)['status'] != 'verified'


def test_never_overwrite_an_earlier_mistake_or_turn_an_equals_sign_into_a_new_family():
    for answer, correct in [('x=(1,2-t,t)', True), ('x=(1,2+t,t)', False)]:
        z = check(S, ['2+2=3', answer])
        assert z['first_issue'] == 0 and z['steps'][1]['status'] == 'dependent'
        assert z['final_check'] == {'index': 1, 'correct': correct}
    assert check(S, ['x=(1,2-t,t)', '= (1,2,0)'])['status'] != 'verified'


def test_random_particular_solutions_match_direct_substitution_not_only_t_zero():
    for seed in range(4):
        payload = generate_variant(S, seed)
        spec = payload['answer']
        a = sp.Matrix(spec['matrices']['A'])
        b = sp.Matrix(spec['matrices']['b'])
        offset = (a[:, :2].inv() * b).col_join(sp.Matrix([0]))
        assert a * offset == b
        valid = a.nullspace()[0]
        family = 'x=(' + ','.join(map(str, offset)) + ')+t(' + ','.join(map(str, valid)) + ')'
        assert check_answer(spec, family)
        for dx, dy, dz in product(range(-2, 3), (-1, 0, 1), (-1, 1)):
            direction = sp.Matrix([dx, dy, dz])
            raw = 'x=(' + ','.join(map(str, offset)) + ')+t(' + ','.join(map(str, direction)) + ')'
            assert variant_expression(payload, raw) == raw
            expected = all(a * (offset + t * direction) == b for t in (-1, 0, 1))
            assert check_answer(spec, raw) == expected


def test_ordinary_numeric_coefficient_still_valid_after_parameter_support():
    payload = {
        'exercise_id': 'linear-combination-01',
        'answer': get_exercise('linear-combination-01')['_check'],
    }
    assert variant_expression(payload, 'c=[[3],[-2]]') == '[[3],[-2]]'
    with pytest.raises(FormatIssue):
        variant_expression({'exercise_id': E, 'answer': get_exercise(E)['_check']}, 'v=k(1,1)')


def test_unconfirmed_parameter_does_not_spend_a_random_attempt(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as c:
        token = c.post('/api/auth/guest', json={}).json()['token']
        c.headers['Authorization'] = 'Bearer ' + token
        session = c.post('/api/sessions', json={'exercise_id': V, 'steps': ['v=t(-2,1)ᵀ', 't≠0']}).json()
        assert session['diagnosis']['goal_reached']
        variant = c.post('/api/sessions/' + session['id'] + '/variant', json={}).json()
        path = '/api/variants/' + variant['id'] + '/answer'
        for raw in ['v=t(-2,1)', 'v=t(-2,1),k≠0', 'v=t(-2,1),t!=0,if true']:
            response = c.post(path, json={'answer': raw})
            assert response.status_code == 422 and '不计作答' in response.json()['detail']
        wrong = c.post(path, json={'answer': 'v=t(0,0),t≠0'}).json()
        assert not wrong['correct'] and wrong['attempts'] == 1
