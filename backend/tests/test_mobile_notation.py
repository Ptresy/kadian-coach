"""Real mobile input: line breaks between rows and named coordinates."""

import pytest
from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.course_exercises import check_course_answer
from coach.math_input import variant_expression
from coach.process_coach import explain
from coach.tutor_feedback import draft_note


@pytest.mark.parametrize(
    'key,raw,expected',
    [
        ('row-01', '[1 2\n0 1]', 'A=[[1,2],[0,1]]'),
        ('row-01', 'A=［1，2\r\n0，1］', 'A=[[1,2],[0,1]]'),
        ('row-01', '1\t2\n0\t1', 'A=[[1,2],[0,1]]'),
        ('row-01', '[1 2;\n0 1]', 'A=[[1,2],[0,1]]'),
        ('product-01', 'AB=(4 6\n1 3)', 'A*B=[[4,6],[1,3]]'),
        ('product-01', '4,6\n1,3', 'A*B=[[4,6],[1,3]]'),
        ('quadratic-form-01', 'S=[2 3\n3 4]', 'S=[[2,3],[3,4]]'),
        ('linear-systems-01', 'x=1，y=2', 'x=[[1],[2]]'),
        ('linear-systems-01', 'y=2; x=1', 'x=[[1],[2]]'),
        ('linear-systems-01', 'x = 1 y = 2', 'x=[[1],[2]]'),
        ('linear-systems-01', '(x,y)=(1,2)', 'x=[[1],[2]]'),
        ('linear-systems-01', '（x，y）＝（１，２）ᵀ', 'x=[[1],[2]]'),
        ('linear-systems-01', '(x₁,x₂)=(1,2)', 'x=[[1],[2]]'),
        ('linear-systems-01', 'x = [1\n2]', 'x=[[1],[2]]'),
        ('linear-systems-02', 'x=1，y=1/3，z=5/3', 'x=[[1],[1/3],[5/3]]'),
        ('linear-systems-02', '(x, y, z) = (1, 1/3, 5/3)', 'x=[[1],[1/3],[5/3]]'),
        ('det-01', 'D=5', 'det(A)=5'),
        ('det-01', r'det(A)=\boxed{5}', 'det(A)=5'),
        ('det-01', r'$\boxed{D=5}$', 'det(A)=5'),
        ('rank-01', r'r(A)=\boxed{1}', 'rank(A)=1'),
    ],
)
def test_the_same_expression_works_in_the_coach_and_retry(key, raw, expected):
    q = get_exercise(key)
    d = diagnose(q, [raw])
    assert d['goal_reached'] and d['first_issue'] is None, d
    assert d['steps'][0]['text'] == raw
    assert d['steps'][0].get('interpreted_as') == expected
    if q['kind'] == 'course':
        assert check_course_answer(q['_check'], raw)
    assert variant_expression({'exercise_id': key}, raw) == expected.split('=')[1]
    assert draft_note(q, [raw])['state'] == 'ok'


@pytest.mark.parametrize(
    'key,lines,expected',
    [
        ('row-01', ['[1 2', '0 1]'], 'A=[[1,2],[0,1]]'),
        ('row-01', ['1 2', '0 1'], 'A=[[1,2],[0,1]]'),
        ('row-01', ['A=[1,2;', '0,1]'], 'A=[[1,2],[0,1]]'),
        ('product-01', ['AB = [4 6', '1 3]'], 'A*B=[[4,6],[1,3]]'),
        ('quadratic-form-01', ['2,3', '3,4'], 'S=[[2,3],[3,4]]'),
        ('linear-systems-01', ['x=1', 'y=2'], 'x=[[1],[2]]'),
        ('linear-systems-02', ['z=5/3', 'x=1', 'y=1/3'], 'x=[[1],[1/3],[5/3]]'),
    ],
)
def test_mobile_return_key_joins_only_complete_results(key, lines, expected):
    q = get_exercise(key)
    d = explain(q, diagnose(q, lines))
    assert d['goal_reached'] and d['first_issue'] is None, d
    assert d['steps'][-1]['interpreted_as'] == expected
    assert [row['text'] for row in d['steps']] == lines
    assert all(row['status'] == 'narration' for row in d['steps'][:-1])
    assert d['coach']['process'] == 'result_only'
    assert draft_note(q, lines)['state'] == 'ok'


@pytest.mark.parametrize(
    'key,lines',
    [
        ('row-01', ['1 2', '0']),
        ('row-01', ['[1 2', '0 1']),
        ('row-01', ['[1 2', '0 1)']),
        ('row-01', ['1 2', '算一下', '0 1']),
        ('row-01', ['[1 2\n\n0 1]']),
        ('row-01', ['[1 2\n0 1]\n9']),
        ('row-01', ['[1 2', '0 1]', '[1 2', '0 1]']),
        ('product-01', ['4 6', '1 3', '1 2']),
        ('linear-systems-01', ['x=1', 'y=2', 'z=3']),
        ('linear-systems-01', ['x=1', 'x=2']),
        ('linear-systems-01', ['x=2', 'y=1']),
        ('linear-systems-01', ['x=1', 'x₂=2']),
        ('linear-systems-01', ['y=2', 'z=1']),
        ('linear-systems-01', ['x=1', '推导', 'y=2']),
        ('linear-systems-01', ['(y,x)=(1,2)']),
        ('linear-systems-01', ['(x,y)=(1,2,0)']),
        ('linear-systems-01', ['x=1,y=2,y=3']),
        ('linear-systems-01', ['x=1,y=2，z=0']),
        ('linear-systems-01', ['x=1,y=2，x<0']),
        ('linear-systems-01', ['x=1,y=2 或 -2']),
        ('linear-systems-01', ['x=1,y=2,']),
        ('linear-systems-01', ['x=1 y=2 x=1']),
        ('linear-systems-01', ['x=1', 'y=2', 'x=4']),
        ('linear-systems-01', ['[[1,2]]']),
        ('linear-systems-02', ['x=1,y=1/3']),
        ('linear-systems-02', ['x=1,y=1/3, w=5/3']),
        ('eigenvectors-01', ['x=2,y=2']),
        ('det-01', ['1', '2', '5']),
        ('det-01', [r'D=\boxed{5}+1']),
        ('det-01', [r'D=\boxed{5']),
        ('det-01', ['D=5，或6']),
    ],
)
def test_incomplete_or_conflicting_rows_cannot_read_as_correct(key, lines):
    d = diagnose(get_exercise(key), lines)
    assert not d['goal_reached'], d


def test_earlier_blocker_survives_correct_multiline_target():
    q = get_exercise('row-01')
    d = diagnose(q, ['R2 <- R2 + 2*R1', '[1 2', '0 1]'])
    assert d['first_issue'] == 0 and d['final_check'] == {'index': 2, 'correct': True}
    assert not d['goal_reached']
    good = diagnose(q, ['R2 <- R2 - 2*R1', '[1 2', '0 1]'])
    assert good['goal_reached'] and good['first_issue'] is None


def test_no_credit_for_swapped_rows_or_wrong_result_but_show_what_was_read():
    for key, lines in [('row-01', ['[0 1', '1 2]']), ('linear-systems-01', ['y=1', 'x=2'])]:
        d = diagnose(get_exercise(key), lines)
        assert not d['goal_reached'] and d['first_issue'] == 1, d
        assert d['steps'][1]['status'] == 'incorrect' and d['steps'][1]['interpreted_as']
