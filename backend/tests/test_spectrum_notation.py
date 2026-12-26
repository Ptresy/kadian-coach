"""The same explicit root list must be understood in all three entry points."""

from collections import Counter

import pytest
import sympy as sp

from coach.course_exercises import build_variant, check_course_answer
from coach.curriculum import get_exercise
from coach.engine import diagnose, parse_value
from coach.math_input import FormatIssue, variant_expression
from coach.process_coach import explain
from coach.spectrum_notation import mismatch, read
from coach.tutor_feedback import draft_note


@pytest.mark.parametrize(
    'text,values',
    [
        ('λ=3或1', [3, 1]),
        ('λ=3 或 λ=1', [3, 1]),
        (r'\lambda = 3 或者 \lambda=1', [3, 1]),
        ('特征值分别为1和3', [1, 3]),
        ('特征值集合是{3,1}', [3, 1]),
        ('{1,3}', [1, 3]),
        ('λ∈{3,1}', [3, 1]),
        (r'\lambda\in\{1,3\}', [1, 3]),
        (r'$\lambda\in\{3,\frac22\}$', [3, 1]),
        ('λ1,λ2=3,1', [3, 1]),
        ('λ₁、λ₂分别为1和3', [1, 3]),
        ('（λ₂，λ₁）=（1，3）', [3, 1]),
        (r'(\lambda_{2},\lambda_1)=(1,3)', [3, 1]),
        ('λ₁、λ₂、λ₃分别是1，1，3', [1, 1, 3]),
        ('λ3,λ1,λ2=3,1,1', [1, 1, 3]),
    ],
)
def test_short_forms_are_read_back_in_numbered_order(text, values):
    key = 'eigenvalues-01' if len(values) == 2 else 'eigenvalues-03'
    ex = get_exercise(key)
    result = explain(ex, diagnose(ex, [text]))
    assert result['status'] == 'verified' and result['goal_reached'], result
    line = result['steps'][0]
    assert line['text'] == text
    assert parse_value(line['interpreted_as'].split('=')[1]) == sp.Matrix([values])
    assert parse_value(variant_expression({'exercise_id': key}, text)) == sp.Matrix([values])
    assert check_course_answer(ex['_check'], text)
    note = draft_note(ex, [text])
    assert note['state'] == 'ok' and '省略' in note['detail']


@pytest.mark.parametrize(
    'text',
    [
        'λ=3或',
        'λ=λ=1或3',
        '1 或 3',
        'λ=3或者',
        'λ=1或λ2=3',
        'λ=1或1',
        'λ=1或3或1',
        'λ=±0',
        'λ=±1+2',
        'λ=±1/0',
        'λ∈1,3',
        'λ∈{1,1}',
        'λ∈{1,3}或4',
        'λ∈{1,3,}',
        'λ∈{1,3)',
        '=1或3',
        '{3,1}，',
        '{3,1,3}',
        r'\lambda\int\{1,3\}',
        r'\lambda\in{3,1\}',
        'λ1,λ2=(1,3',
        'λ2,λ1)=1,3',
        '(λ1,λ2=1,3',
        'λ1,λ1=1,3',
        'λ1,λ3=1,3',
        'λ1,λ2=1',
        'λ1,λ2=1,3,2',
        'λ1,λ2=1,3且x>0',
        'λ1,λ2=1,',
        'λ=3或1，条件另计',
        'x=1或3',
        'L=1或3',
    ],
)
def test_do_not_insert_or_drop_a_root_or_guess_through_bad_punctuation(text):
    ex = get_exercise('eigenvalues-01')
    assert not check_course_answer(ex['_check'], text)
    assert not diagnose(ex, [text])['goal_reached']
    with pytest.raises(ValueError):
        variant_expression({'exercise_id': ex['id']}, text)


@pytest.mark.parametrize(
    'text,needle',
    [
        ('λ=1', '当前写了 1 项'),
        ('λ=1或3', '当前写了 2 项'),
        ('{1,3}', '当前写了 2 项'),
        ('{1,1,3}', '重复次数'),
        ('λ1,λ2,λ3=1,3', '不一致'),
        ('λ1,λ1,λ3=1,1,3', '下标'),
        ('1,3', '当前写了 2 项'),
        ('L=[[1],[3]]', '当前写了 2 项'),
        ('1,1,3,3', '当前写了 4 项'),
        ('[[1,3],[1,3]]', '一行或一列'),
    ],
)
def test_wrong_number_or_shape_gives_repairable_feedback_without_using_a_key(text, needle):
    ex = get_exercise('eigenvalues-03')
    payload = {'exercise_id': ex['id']}
    with pytest.raises(FormatIssue, match=needle):
        variant_expression(payload, text)
    result = explain(ex, diagnose(ex, [text]))
    assert result['status'] != 'verified' and needle in result['coach']['detail']
    assert needle in draft_note(ex, [text])['detail']


def test_complete_but_wrong_answer_is_a_real_attempt_with_exact_feedback():
    ex = get_exercise('eigenvalues-01')
    text = 'λ=1或2'
    assert variant_expression({'exercise_id': ex['id']}, text) == '[[1,2]]'
    assert not check_course_answer(ex['_check'], text)
    result = explain(ex, diagnose(ex, [text]))
    assert result['status'] == 'needs_revision' and 'p(2)=-1' in result['coach']['detail']
    assert '第 2 个数' in result['coach']['detail'] and '3' not in result['coach']['detail']
    note = draft_note(ex, [text, 'λ=1或3'])
    assert note['state'] == 'issue' and note['line'] == 1
    assert 'p(2)=-1' in note['detail'] and '末行结果正确' in note['detail']
    result = explain(ex, diagnose(ex, ['λ=1,1']))
    assert '出现次数已超过代数重数' in result['coach']['detail']
    assert 'p(1)=' not in result['coach']['detail']


def test_plus_minus_is_lexical_and_never_chosen_by_correctness():
    spec = {'target': 'L', 'mode': 'spectrum', 'matrices': {'A': [[2, 0], [0, -2]]}}
    assert check_course_answer(spec, r'\lambda=\pm 2')
    assert check_course_answer(spec, '±2')
    assert not check_course_answer(spec, 'λ=±3')
    assert read(spec, r'λ=±1/2').expression == 'L=[[1/2,-1/2]]'
    assert not read(dict(spec, mode='solution'), '±2')
    assert not read(spec, '1' * 802)
    assert mismatch(sp.diag(1, 3), sp.Matrix([[1, sp.Rational(3, 2)]]))[1].find('p(3/2)=-3/4') >= 0


@pytest.mark.parametrize('key', ['eigenvalues-01', 'eigenvalues-02', 'eigenvalues-03'])
def test_independent_variants_agree_with_exact_roots_and_do_not_recycle_the_original(key):
    ex = get_exercise(key)
    for seed in range(16):
        variant = build_variant(ex, seed)
        spec = variant['answer']
        a = sp.Matrix(spec['matrices']['A'])
        expected = Counter(a.eigenvals())
        roots = list(reversed(list(expected.elements())))
        if len(roots) == 2:
            text = 'λ=' + str(roots[0]) + '或' + str(roots[1])
        else:
            text = 'λ₁,λ₂,λ₃=' + ','.join(map(str, roots))
        assert check_course_answer(spec, text)
        actual = parse_value(variant_expression(variant, text))
        assert Counter(actual) == expected and mismatch(a, actual) is None
        actual[0] = 123
        assert '第 1 个数 123' in mismatch(a, actual)[1]
