"""A long row of additions is not the same as deeply nested mathematics."""
import random
from fractions import Fraction

import pytest
import sympy as sp

from coach.assessment_input import value_of
from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, parse_value
from coach.math_input import read_variant
from coach.tutor_feedback import draft_note


@pytest.mark.parametrize('expression,result', [
    ('1' + '+0' * 45, 1),
    ('50' + '-1' * 45, 5),
    ('8−3' + '+1-1' * 20, 5),
    ('11' + '-1/4' * 24, 5),
    ('2.5' + '+0.1' * 25, 5),
    ('(2+3)' + '+2-2' * 20, 5),
    ('35'+'-1'*25+'-(8-3)', 5),
    ('5'+'-0'*22+'-(8-3)+5', 5),
    ('1+2*3-(4+5)'+'+1-1'*20, -2),
    ('25'+'-1'*21+'+2**2-3', 5),
    ('1'+'+1'*49, 50),
])
def test_flat_addition_has_exact_values_with_original_order(expression, result):
    assert parse_value(expression) == result
    if len(expression) <= 80 and expression.count('/') <= 8:
        assert value_of(expression) == result


def test_mixed_signs_against_independent_fraction_arithmetic():
    rng = random.Random(61432)
    for _ in range(100):
        values = [Fraction(rng.randint(-15, 15), rng.choice([1, 2, 3, 4]) if i < 13 else 1) for i in range(22)]
        text = str(values[0]) + ''.join(('+' if x >= 0 else '') + str(x) for x in values[1:])
        assert parse_value(text) == sp.Rational(sum(values))


def test_long_but_valid_result_is_identical_for_preview_submission_and_context():
    ex = get_exercise('det-01')
    payload = {'exercise_id': ex['id'], 'answer': '5'}
    expression = '50' + '-1' * 45
    line = 'det(A)=' + expression + '=5'
    assert diagnose(ex, [line])['goal_reached']
    assert draft_note(ex, [line])['state'] == 'ok'
    result = read_variant(payload, line)
    assert result.expression == '5' and check_answer(payload['answer'], result.expression)
    assert read_variant(payload, expression).expression == expression
    bad = 'det(A)=' + expression + '=6'
    d = diagnose(ex, [bad])
    assert not d['goal_reached'] and d['steps'][0]['chain_position'] == 2
    with pytest.raises(ValueError, match='不相等'):
        read_variant(payload, bad)


def test_large_uncommuted_matrix_sum():
    a = sp.Matrix([[1, 2], [3, 0]])
    b = sp.Matrix([[1, 0], [2, 1]])
    context = {'A': a, 'B': b}
    result = parse_value('A*B' + '-B+A'*12 + '-B*A', context)
    assert result == a*b+12*(a-b)-b*a
    assert context == {'A': a, 'B': b}


@pytest.mark.parametrize('bad', ['1+' * 51 + '1', '1-(' * 22 + '1' + ')' * 22,
                                 '(' * 22 + '1' + '+1)' * 22,'1+2*', '1+[[1]]', '1'+'+1'*23+'/0',
                                 '1'+'+1'*21+'+x', '1'+'+1'*23+'+1 2'])
def test_caps_and_invalid_terms_are_not_skipped(bad):
    with pytest.raises(ValueError):
        parse_value(bad)


@pytest.mark.parametrize('expression,hint', [
    ('1+' * 51 + '1', '拆成'),
    ('1-(' * 22 + '1' + ')' * 22, '嵌套'),
])
def test_repair_instead_of_wrong_answer_for_complex_inputs(expression, hint):
    ex = get_exercise('det-01')
    d = diagnose(ex, ['det(A)='+expression])
    assert d['status'] == 'uncertain' and not d['goal_reached']
    assert d['steps'][0]['format_issue'] and hint in d['steps'][0]['reason']
    assert hint in draft_note(ex, ['det(A)='+expression])['detail']
    with pytest.raises(ValueError, match=hint):
        read_variant({'exercise_id': ex['id'], 'answer': '5'}, expression)


@pytest.mark.parametrize('qid,template', [
    ('det-01', '{}'), ('det-01', '行列式为 {}'), ('det-01', 'det(A)={}=5'),
    ('det-01', '1={}'), ('linear-systems-01', 'x=[[{}],[1]]'),
    ('orthogonality-01', 's={}'), ('orthogonality-01', '{}'),
])
def test_excessive_size_is_repairable_with_or_without_a_label(qid, template):
    raw = template.format('1+' * 51 + '1')
    diagnosis = diagnose(get_exercise(qid), [raw])
    step = diagnosis['steps'][0]
    assert diagnosis['status'] == 'uncertain' and step['channel'] == 'unverified'
    assert step['format_issue'] and '拆成' in step['reason']
    assert step['text'] == raw and not diagnosis['goal_reached']
