"""Characteristic polynomials are checked by coefficients, not trial points."""

import pytest
import sympy as sp
from fastapi.testclient import TestClient
from coach.app import create_app
from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import FormatIssue, variant_expression
from coach.process_coach import explain
from coach.step_analysis import verified_condition
from coach.tutor_feedback import draft_note

KEY = 'eigenvalues-04'
P = 't^3-9t^2+26t-24'
FACTORED = '(t-2)(t-3)(t-4)'
E = get_exercise(KEY)
SPEC = E['_check']
C = '[[1,-9,26,-24]]'
PAYLOAD = {'exercise_id': KEY, 'answer': SPEC}


@pytest.mark.parametrize(
    'text',
    [
        P,
        FACTORED,
        'χ_A(t) = (t-4)(t-3)(t-2)',
        r'\chi_{A}(\lambda)=(\lambda-4)(\lambda-2)(\lambda-3)',
        r'\det(\lambda I-A)=\lambda^{3}-9\lambda^2+26\lambda-24',
        r'\det(tI-A)=\left(t^2 - 5t+6\right)\left(t-4\right)',
        'p(t)=det(tI-A)=' + P,
        'det (λ I - A)=λ³−9λ²+26λ−24',
        'det(A-λI)=(2-λ)(3-λ)(4-λ)',
        '特征方程为：|A−λE|=(2−λ)(3−λ)(4−λ)=0',
        '特征多项式为 f(λ)=det(λE-A)=λ³−9λ²+26λ−24',
        r'\left\lvert A-tI\right\rvert=-(t-2)(t-3)(t-4)',
        'det(A-t*I)=-t^3+9t^2-26t+24',
        '|A−tI|=-(t-2)(t-3)(t-4)=0',
        '|tI−A|=t³−9t²+26t−24',
        'f(x)=x³ - 9x² + 26x - 24',
        'p(t)=t(t²-9t+26)-24',
        'P_A(t)=(t-2)·(t-3)·(t-4)',
        '特征多项式为(t−2)（t−3）（t−4）',
        '所以，特征多项式：-24+26t-9t^2+t^3。',
        'c=t³-9t²+26t-24',
        'f(t)=' + FACTORED + '=' + P,
        '=' + FACTORED,
        r'\frac{2t^{3}-18t^{2}+52t-48}{2}',
        '0.5(2t³-18t²+52t-48)',
        '(t-3)^3-(t-3)',
        r'$\boxed{(t-3)^{3}-(t-3)}$',
        't³-9t²+26t-24=0',
    ],
)
def test_shorthand_factors_and_conventions(text):
    result = explain(E, diagnose(E, [text]))
    assert result['status'] == 'verified' and result['goal_reached'], result
    step = result['steps'][0]
    assert step['text'] == text and step['interpreted_as'] == 'c=' + C
    assert '逐项核对' in step['reason']
    assert ('整体变号' in step['reason']) == step['reversed_determinant']
    assert verified_condition(E, result)['等价性核对'] == step['reason']
    assert check_answer(SPEC, text)
    assert variant_expression(PAYLOAD, text) == C


@pytest.mark.parametrize(
    'text,label,why',
    [
        ('t³-8t²+26t-24', 't²', '迹'),
        ('(t-3)^3', 't 项', '主子式'),
        ('t³-9t²+26t+24', '常数项', '−det(A)'),
        ('t²+26t-24', 't³', '对角线'),
        ('-(t-2)(t-3)(t-4)', '整体倍数', '根相同'),
        ('det(A-tI)=' + P, '整体倍数', '已整体变号'),
        ('2(t-2)(t-3)(t-4)=0', '整体倍数', '首项'),
        ('1,-9,25,-24', 't 项', '主子式'),
        ('1,-9,26', '系数个数', '占位'),
    ],
)
def test_wrong_coefficients_are_explained_without_guessing_intent(text, label, why):
    assert not check_answer(SPEC, text)
    note = draft_note(E, ['2+2=4', text])
    assert note['state'] == 'issue' and note['line'] == 2, note
    assert label in note['title'] and why in note['detail'], note


@pytest.mark.parametrize(
    'raw',
    [
        'det(tI-A)',
        'det(tI-A)=0',
        'f(t)=(x-2)(x-3)(x-4)',
        'p(t)=det(A-λI)=' + P,
        't/0',
        't^(-1)',
        't^999999999',
        't^(3^2)',
        't**3**1',
        't**3.0',
        't³-9λ²+26t-24',
        'λ=2,3,4',
        'c(t)=' + P,
        'P_B(t)=' + P,
        'p(t)=' + P + '+0/(t-t+1)',
        P + '+0/t',
        P + '+0*(t/t)',
        P + '+0*t^100',
        P + '=1',
        P + '=t^3-8t²+26t-24',
        '(t-2)(t-3)(t-4)=0=1',
        '(t-2)(t-3)(t-4) 或 t+1',
        't³-9t²+2 6t-24',
        't³-9t²+26t-2 4',
        '(t-2)(t-3)(t-4)+0**0',
        P + ';x=1',
        't.__class__',
        'open(t)',
        'sin(t)',
        't³-9t²+26t-24#note',
        '1/2t^3',
        't^4',
        '1000000000t³',
        't^{0}3-9t^2+26t-24',
        '特征方程为' + P,
        '|A−tB|=-(t-2)(t-3)(t-4)',
        't//2',
        '0*t**4+' + '1' * 80,
        '(' * 150 + 't' + ')' * 150,
        't+' * 140 + 't',
        '(t-2)(t-3)(t-4)' + '+0' * 390,
    ],
)
def test_unknown_unsafe_or_ambiguous_never_inferred(raw):
    assert not check_answer(SPEC, raw)
    assert not diagnose(E, [raw])['goal_reached']
    with pytest.raises((FormatIssue, ValueError)):
        variant_expression(PAYLOAD, raw)


def test_final_result_does_not_erase_earlier_errors():
    result = diagnose(E, ['2+2=3', FACTORED])
    assert result['first_issue'] == 0 and result['final_check'] == {'index': 1, 'correct': True}
    assert not result['goal_reached']
    assert not check_answer(get_exercise('linear-combination-01')['_check'], P)
    assert check_answer(SPEC, '1,-9,26,-24')


def test_generated_polynomials_are_computed_from_public_matrices():
    t = sp.Symbol('t')
    for seed in range(24):
        payload = generate_variant(KEY, seed)
        spec = payload['answer']
        a = sp.Matrix(spec['matrices']['A'])
        poly = (t * sp.eye(3) - a).det()
        for expr in [str(poly), str(sp.factor(poly)), 'det(A-tI)=' + str(-poly)]:
            assert check_answer(spec, expr)
            assert check_answer(spec, variant_expression(payload, expr))
        assert not check_answer(spec, str(poly + t - 1))
        assert not check_answer(spec, P)


def test_mixed_symbol_and_unexpanded_determinant_are_not_charged(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as c:
        guest = c.post('/api/auth/guest', json={}).json()
        c.headers['Authorization'] = 'Bearer ' + guest['token']
        session = c.post('/api/sessions', json={'exercise_id': KEY, 'steps': [P]}).json()
        variant = c.post('/api/sessions/' + session['id'] + '/variant', json={}).json()
        path = '/api/variants/' + variant['id'] + '/answer'
        for raw in ['t³+x', 'det(tI-A)=0', 't³-', 't³=λ', 'p(t)=t³-1=t³+1']:
            error = c.post(path, json={'answer': raw})
            assert error.status_code == 422 and '不计作答' in error.json()['detail']
        import re

        a = sp.Matrix(3, 3, list(map(int, re.findall(r'-?\d+', variant['latex']))))
        answer = str(sp.factor(a.charpoly('t').as_expr()))
        grade = c.post(path, json={'answer': answer}).json()
        assert grade['first_correct'] and grade['correct'] and grade['attempts'] == 1
