"""Lecture-note notation should not erase conditions, feedback or the original answer."""

import pytest

from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import FormatIssue, variant_expression
from coach.process_coach import explain
from coach.short_steps import clean


def grade(key, *steps):
    ex = get_exercise(key)
    result = explain(ex, diagnose(ex, list(steps)))
    assert [s['text'] for s in result['steps']] == list(steps)
    return result


@pytest.mark.parametrize(
    'written',
    [
        r'$$\det(A)=5$$',
        r'\[ \boxed{5} \]',
        r'\det(A)=\dfrac{10}{2}',
        r'\boxed{\frac{10}2}',
        r'$\det(A)$=5',
        r'\( |A| \) = \(5\)',
        r'$\det(A)=\boxed{5}$',
        r'\[ 5\tag{12} \]',
        '最后答案是5。',
        '最后为5',
        '计算得5',
        r'$$\frac{10} 2$$',
        r'\boxed{ \tfrac{15}{3} }',
        r'$$\boxed{\frac{10}{2}}$$',
        r'\[ \det(A) = \boxed{\tfrac{10}2} \]',
        r'$\det(A)$＝$\frac{10}{2}$',
        r'$\frac{10}{2}$=$\det(A)$',
    ],
)
def test_short_conclusions_do_not_receive_process_credit(written):
    out = grade('det-01', written)
    assert out['status'] == 'verified'
    assert out['coach']['process'] == 'result_only'


@pytest.mark.parametrize(
    'line',
    [
        r'\[ |A|=2\times 4 - 3\times 1 = \boxed{5} \]',
        '2(4)-3(1)=5',
        '(2)(4)-(3)(1)=5',
        '2·4-3·1',
        '2•4−3•1',
        '2⋅4−3⋅1=5',
        r'$$2(4)-3(1)=5\tag{1}$$',
    ],
)
def test_proven_integer_products_are_kept(line):
    out = grade('det-01', line)
    assert out['status'] == 'verified' and out['coach']['process'] == 'supported'
    assert '*' in out['steps'][0]['interpreted_as']


def test_dont_overlook_earlier_errors_or_a_wrong_digit_in_a_box():
    result = grade('det-01', r'$$\det A=2(4)+3(1)$$', r'\[=5\]')
    assert result['first_issue'] == 0 and result['status'] == 'needs_revision'
    assert result['final_check'] == {'index': 1, 'correct': True}
    assert grade('det-01', r'\[|A|=8-3=\boxed{6}\]')['status'] == 'needs_revision'
    assert grade('det-04', '4(3)+2(0)=12')['coach']['process'] == 'coincidence'
    assert grade('det-01', r'$$\det(A)$$', r'\[=2(4)-3(1)\]', r'$\boxed{=5}$')['status'] == 'verified'


@pytest.mark.parametrize(
    'written',
    [
        r'\[AB=\begin{pmatrix}4&6\\1&3\end{pmatrix}\]',
        r'AB=\left[\begin{matrix}4&6\\1&3\end{matrix}\right]',
        r'AB=\left(\begin{array}{rr}4&6\\1&3\end{array}\right)',
        r'\boxed{AB=\begin{bmatrix}4&6\\1&3\end{bmatrix}}',
    ],
)
def test_matrix_presentation_keeps_every_column(written):
    assert grade('product-01', written)['status'] == 'verified'


@pytest.mark.parametrize(
    'written',
    [
        r'\begin{cases}x=1\\y=2\end{cases}',
        r'\left\{\begin{aligned}x&=1\\y&=2\end{aligned}\right.',
        r'\[x=\begin{pmatrix}1\\2\end{pmatrix}\]',
        r'\begin{cases}x_1=\frac12+\tfrac12\\x_2=2\end{cases}',
    ],
)
def test_complete_solution_coordinates(written):
    assert grade('linear-systems-01', written)['status'] == 'verified'
    assert (
        grade('linear-systems-01', written.replace('=2', '=8').replace(r'\\2', r'\\8'))['status'] != 'verified'
    )


@pytest.mark.parametrize(
    'written',
    [
        '1/2(10)',
        '2.5(2)',
        r'\frac5{1}2',
        r'\frac123',
        r'\dfrac{5}{1}(1)',
        '5分',
        '5 (正确)',
        r'$$5\tag{2+3}$$',
        r'\[5$$',
        r'\(5\]',
        r'$5$$',
        r'$$5$$6$$',
        r'\boxed{5}{2}',
        r'$\boxed{5}$ $\boxed{6}$',
        r'\boxed{6}=\boxed{5}',
        r'$\det(A)=6$，最后得5',
        r'\[5\]\[6\]',
        r'\[\text{所以}5\]',
        r'$\frac{10}{2}$ 或 6',
    ],
)
def test_uncertain_or_malformed_answers_cannot_look_correct(written):
    assert grade('det-01', written)['status'] != 'verified'


def test_ambiguous_division_and_broken_fences_give_actionable_help_and_no_attempt():
    for raw, expect in [('1/2(3)', '分母'), (r'\frac123', '分数'), (r'\[5$$', '成对')]:
        grade_result = grade('det-01', raw)
        assert expect in grade_result['steps'][0]['reason']
        assert expect in grade_result['coach']['detail'] and not grade_result['goal_reached']
        with pytest.raises(FormatIssue, match=expect):
            variant_expression(generate_variant('det-01', 0), raw)
    for i in range(12):
        data = generate_variant('det-01', i)
        submitted = r'$$\boxed{' + data['answer'] + '}$$'
        result = variant_expression(data, submitted)
        assert check_answer(data['answer'], result)


def test_missing_coordinates_duplicate_assignments_and_array_columns_are_not_filled_in():
    for fragment in [r'x=1\\x=2', r'x=1\\y=2\\z=0', r'x=1\\y=2\\', r'x=1\\y=2+0&\text{如果可逆}']:
        assert grade('linear-systems-01', r'\begin{cases}' + fragment + r'\end{cases}')['status'] != 'verified'
    for shape in ['c', 'c|c', 'ccc']:
        assert (
            grade('product-01', r'\left[\begin{array}{' + shape + r'}4&6\\1&3\end{array}\right]')['status']
            != 'verified'
        )
    assert clean('12 3')[0] == '12 3'
    assert clean('1/2(3)')[0] == '1/2(3)'
    assert clean('2.5(2)')[0] == '2.5(2)'


def test_equation_arrays_still_go_to_the_tutor_equation_reader():
    from coach.tutor_math import calculation

    question = r'求解 \left\{\begin{array}{l}x+y=3\\x-y=1\end{array}\right.'
    assert r'\begin{array}' in clean(question)[0]
    assert calculation(question).answer == r'x=2,\quad y=1'
    assert r'\begin{array}' in clean(r'\begin{array}{cc}x&3\\y&1\end{array}')[0]
