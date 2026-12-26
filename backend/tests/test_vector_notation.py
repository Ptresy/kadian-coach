"""Column labels and multiplicities must not give the grader permission to guess."""

import pytest
from fastapi.testclient import TestClient
import sympy as sp

from coach.app import create_app
from coach.curriculum import get_exercise
from coach.course_exercises import check_course_answer
from coach.engine import diagnose, parse_value
from coach.math_input import variant_expression
from coach.tutor_feedback import draft_note
from coach.process_coach import explain


@pytest.mark.parametrize(
    'key,lines,reading',
    [
        ('basis-dimension-01', ['v1=(1,0,1)', 'v2=(0,1,1)'], 'B=[[1,0],[0,1],[1,1]]'),
        ('basis-dimension-01', ['v₁=(1,0,1)ᵀ，v₂=(0,1,1)ᵀ'], 'B=[[1,0],[0,1],[1,1]]'),
        ('basis-dimension-01', ['v2=(0,1,1)', 'v1=(1,0,1)'], 'B=[[1,0],[0,1],[1,1]]'),
        ('basis-dimension-01', ['v1=(1,0,1)', 'v2=(0,1,1)', 'B=(v₂,v₁)'], 'B=[[0,1],[1,0],[1,1]]'),
        ('basis-dimension-01', [r'\alpha_{2}=(0,1,1)^\top, \alpha_1=(1,0,1)^{T}'], 'B=[[1,0],[0,1],[1,1]]'),
        ('basis-dimension-01', ['ξ₁=(2,1,3)，ξ₂=(1,1,2)'], 'B=[[2,1],[1,1],[3,2]]'),
        ('basis-dimension-01', ['v1=[1;0;1] v2=[0;1;1]'], 'B=[[1,0],[0,1],[1,1]]'),
        (
            'basis-dimension-01',
            [r'v_1=\begin{pmatrix}1\\0\\1\end{pmatrix}', r'v_2=\begin{pmatrix}0\\1\\1\end{pmatrix}'],
            'B=[[1,0],[0,1],[1,1]]',
        ),
        ('basis-dimension-01', ['b1=(1/2,0,1/2);b2=(0,-3,-3)'], 'B=[[1/2,0],[0,-3],[1/2,-3]]'),
        ('basis-dimension-01', ['B={(1,0,1),(0,1,1)}'], 'B=[[1,0],[0,1],[1,1]]'),
        ('basis-dimension-01', ['{(1,0,1), (0,1,1)}'], 'B=[[1,0],[0,1],[1,1]]'),
        ('basis-dimension-02', ['v1=(-1,-1,1,0)', 'v2=(-1,1,0,1)'], 'B=[[-1,-1],[-1,1],[1,0],[0,1]]'),
        ('homogeneous-systems-03', ['v1=(-1,1,0,0)', 'v2=(-1,0,-1,1)'], 'B=[[-1,-1],[1,0],[0,-1],[0,1]]'),
        ('linear-independence-04', ['ξ1=(-1,-1,1,0)', 'ξ2=(-1,-2,0,1)'], 'N=[[-1,-1],[-1,-2],[1,0],[0,1]]'),
        ('diagonalization-01', ['P=[(1,0)ᵀ,(1,1)ᵀ]'], 'P=[[1,1],[0,1]]'),
        ('diagonalization-01', ['p2=(1,1)', 'p1=(1,0)', 'P=[p1 p2]'], 'P=[[1,1],[0,1]]'),
        ('diagonalization-02', ['(2,2)^T,(-3,3)^T'], 'P=[[2,-3],[2,3]]'),
        ('diagonalization-03', ['v1=(1,1,0)', 'v2=(1,-1,0)', 'v3=(1,1,1)'], 'P=[[1,1,1],[1,-1,1],[0,0,1]]'),
        ('eigenvectors-03', ['α1=(1,2,0)', 'α2=(1,3,0)'], 'B=[[1,1],[2,3],[0,0]]'),
        ('eigenvalues-03', ['λ1=λ2=1', 'λ3=3'], 'L=[[1,1,3]]'),
        ('eigenvalues-03', ['λ₁=3，λ₂=λ₃=1'], 'L=[[3,1,1]]'),
        ('eigenvalues-03', [r'\lambda_1=\lambda_2=1, \lambda_3=3'], 'L=[[1,1,3]]'),
        ('eigenvalues-03', ['λ=1（二重），λ=3'], 'L=[[1,1,3]]'),
        ('eigenvalues-03', ['特征值为1（二重根），3'], 'L=[[1,1,3]]'),
        ('eigenvalues-03', ['L=3,1(2重)'], 'L=[[3,1,1]]'),
    ],
)
def test_every_path_reads_the_same_explicit_columns_or_roots(key, lines, reading):
    ex = get_exercise(key)
    joined = '\n'.join(lines)
    for steps in (lines, [joined]):
        result = diagnose(ex, steps)
        assert result['goal_reached'] and result['status'] == 'verified', result
        assert [x['text'] for x in result['steps']] == steps
        assert result['steps'][-1]['interpreted_as'] == reading
        assert all(s['status'] == 'narration' for s in result['steps'][:-1])
        assert draft_note(ex, steps)['state'] == 'ok'
    assert check_course_answer(ex['_check'], joined)
    assert variant_expression({'exercise_id': key}, joined) == reading.split('=')[1]


@pytest.mark.parametrize(
    'raw',
    [
        'v1=(1,0,1),v1=(0,1,1)',
        'v1=(1,0,1);v3=(0,1,1)',
        'v1=(1,0,1),u2=(0,1,1)',
        'v1=(1,0,1),v2=(0,1)',
        'v1=(1,0,1),v2=(0,1,1),',
        'v1=(1,0,1),,v2=(0,1,1)',
        'v1=(1,0,1),v2=(0,1,1) 或者相反',
        'v1=(1,0,1)\nv2=(0,1,1)\nv2=(0,1,1)',
        'v1=(1,0,1)\nv2=(0,1,1)\nB=(v1,v1)',
        'v1=(1,0,1)\nv2=(0,1,1)\nB=(v1,w2)',
        'v1=(1,0,1),v2=(0,1,1),P=(v1,v2)',
        'v1=(1,0,1),v2=(0,1,1),B=(v1,v2]',
        'v1=(1,0,1),v2=(0,1,1),B=(v1)',
        'v1=[[1,0,1]],v2=[[0,1,1]]',
        'v1=(1,0,1),v2=(0,1,1),v3=(1,0,1)',
        'v1=(1/0,0,1),v2=(0,1,1)',
        'v1=(1,0,1),v2=(0,1,1),1=2',
        'v1=(1,0,1),v2=(0,1,1),v3=',
        'v1=(1,0,1), v2=(0,1,1) #',
        'B=[[1,0,1],[0,1,1]]',
        'B=[(1,0,1),(0,1,1)]',
        'B=(1,0,1),(0,1,1)',
        'N={(1,0,1),(0,1,1)}',
        'B=v1=(1,0,1),v2=(0,1,1)',
        'v1=(1,0,1),v2=(0,1,1)ᵀᵀ',
        'v1=(1,0,1),v2=(0,1,1),v3=(0,0,0)',
    ],
)
def test_unsafe_or_incomplete_group_is_never_accepted(raw):
    ex = get_exercise('basis-dimension-01')
    assert not check_course_answer(ex['_check'], raw)
    for lines in ([raw], raw.splitlines()):
        result = diagnose(ex, lines)
        assert not result['goal_reached'] and result['status'] != 'verified', result


@pytest.mark.parametrize(
    'raw',
    [
        'λ1=λ1=1,λ3=3',
        'λ1=λ3=1,λ4=3',
        'λ1=λ2=1',
        'λ1=λ2=3,λ3=1',
        'λ=1（三重）,3',
        '1(二重),3(二重)',
        '1 (二重),2',
        '1（二重）, 3x',
        '1（二重），λ3=3',
        'λ1=1（二重）,λ3=3',
        '1（二重）,3,',
        '1（二重）和3',
        'L=1，3',
        'λ1=1,1,λ2=3',
    ],
)
def test_never_infer_missing_multiplicity_or_ignore_a_condition(raw):
    ex = get_exercise('eigenvalues-03')
    assert not check_course_answer(ex['_check'], raw)
    assert not diagnose(ex, [raw])['goal_reached']


def test_explicit_matrix_keeps_its_shape_even_when_transposition_would_pass():
    ex = get_exercise('diagonalization-01')
    for text in ['P=[[1,0],[1,1]]', 'P=[1 0;1 1]', 'P=[(1,0),(1,1)]']:
        assert not diagnose(ex, [text])['goal_reached']
        assert parse_value(variant_expression({'exercise_id': ex['id']}, text)) == sp.Matrix([[1, 0], [1, 1]])
    assert diagnose(ex, ['P=[[1,0],[1,1]]^T'])['goal_reached']


def test_vector_list_does_not_apply_to_unrelated_targets():
    for key in ('quadratic-form-03', 'linear-systems-01', 'eigenvectors-01'):
        ex = get_exercise(key)
        assert not diagnose(ex, ['v1=(1,0)', 'v2=(0,1)'])['goal_reached']


def test_mismatches_explain_the_actual_failure_and_keep_prior_errors():
    ex = get_exercise('basis-dimension-01')
    bad = ['v1=(1,0,1)', 'v2=(0,1,2)']
    note = draft_note(ex, bad)
    assert note['state'] == 'issue' and '第 2 列' in note['detail'] and '内积' in note['detail']
    dependent = draft_note(ex, ['v1=(1,0,1)', 'v2=(2,0,2)'])
    assert '列秩只有 1' in dependent['detail'] and '(-2, 1)' in dependent['detail']
    group = ['v1=(1,0,1)', 'v2=(0,1,1)']
    run = diagnose(ex, ['2+3=6', *group])
    assert run['first_issue'] == 0 and run['final_check'] == {'index': 2, 'correct': True}
    error = explain(ex, diagnose(ex, [*group, group[-1]]))
    assert error['status'] == 'uncertain' and '编号' in error['coach']['detail']
    assert '编号' in draft_note(ex, [*group, group[-1]])['detail']


def test_unreadable_columns_never_cost_an_attempt_on_the_randomized_task(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        guest = client.post('/api/auth/guest', json={}).json()
        client.headers['Authorization'] = 'Bearer ' + guest['token']
        solution = ['v1=(1,0,1)', 'v2=(0,1,1)']
        session = client.post(
            '/api/sessions', json={'exercise_id': 'basis-dimension-01', 'steps': solution}
        ).json()
        variant = client.post('/api/sessions/' + session['id'] + '/variant', json={}).json()
        path = '/api/variants/' + variant['id'] + '/answer'
        for text in ['v1=(1,0,1),v1=(0,1,1)', 'v1=(1,0,1),v2=(0,1)']:
            resp = client.post(path, json={'answer': text})
            assert resp.status_code == 422 and '编号' in resp.json()['detail']
        submitted = client.post(path, json={'answer': 'v1=(1,0,1),v2=(2,0,2)'}).json()
        assert submitted['attempts'] == 1 and not submitted['correct']
