"""Only the written cell and public label determine whether a response is readable."""

import pytest
from coach.assessment_bank import PACKS
from coach.assessment_items import cell_value, grade, grid, number, public_question, value_of
from coach.engine import parse_value


@pytest.mark.parametrize(
    ('label', 'text', 'answer'),
    [
        ('D', 'Ｄ＝１１。', '11'),
        ('D', '＝ 22÷2', '11'),
        ('D', r'$\boxed{11}$', '11'),
        ('D', r'\(\boxed{D=22/2}\)', '11'),
        ('D', '答案：11', '11'),
        ('(A⁻¹)₁₂', r'(A^{-1})_{12}=-\frac16', '-1/6'),
        ('C₁₃', r'C_{13}=\boxed{08}', '8'),
        ('C₁₃', 'C13：8', '8'),
        ('a₁₂', 'a_12=-3', '-3'),
        ('系数秩', 'rank(A)=2', '2'),
        ('系数矩阵的秩', 'r(A)=2', '2'),
        ('det(A)', '|A|=2', '2'),
        ('det(A²+I)', r'\det(A^2+I)=170', '170'),
        ('正惯性指数', '正惯性指数 = 2', '2'),
        ('t', r'\[t=-\dfrac{4}{2}\]', '-2'),
        ('D', '11.', '11'),
        ('a', r'=\tfrac{3}{-2}', '-3/2'),
        ('a', r'-\frac{1}2', '-1/2'),
        ('a', r'-\frac1{2}', '-1/2'),
        ('D', '００１１／０１', '11'),
    ],
)
def test_numerical_boxes_accept_matching_labels_and_math_delimiters(label, text, answer):
    part = number(label, answer, 3)
    assert cell_value(part, text) == value_of(answer)
    question = {'parts': [part], 'criteria': [], 'solution': [], 'trap': ''}
    assert grade(question, {'cells': [[text]]})['earned'] == 3


@pytest.mark.parametrize(
    ('label', 'text'),
    [
        ('D', 'A=11'),
        ('a₁₂', 'a21=-3'),
        ('C₁₃', 'c13=8'),
        ('t', 't==2'),
        ('D', 'D=5=11'),
        ('D', 'D=11 或 3'),
        ('D', 'wrong=1=11'),
        ('D', 'D=11分'),
        ('D', '11_0'),
        ('D', 'D=1₂'),
        ('D', 'D=1⁄0'),
        ('D', 'D=1 1'),
        ('D', r'D=1\quad1'),
        ('D', r'D=1\left1'),
        ('D', r'D=1\right\displaystyle1'),
        ('D', r'D=\boxed{11} + 1'),
        ('D', r'D=\frac123'),
        ('D', r'$\boxed{11}'),
        ('D', r'\(11\]'),
        ('D', 'D=　'),
        ('C₁₃', 'C1 3=8'),
        ('系数秩', 'rank(B)=2'),
        ('t=0', 't=1'),
        ('t=0', 't=0=2'),
        ('D', 'D=' + '1' * 79),
        ('D', '=1e8'),
        ('D', r'D=1\quad.1'),
        ('D', 'D=0xB'),
    ],
)
def test_do_not_strip_arbitrary_content_or_change_the_destination(label, text):
    with pytest.raises(ValueError):
        cell_value(number(label, 11, 1), text)


def test_semantic_labels_are_not_single_matrix_cells():
    part = grid('A', [[1, 2]], 4)
    with pytest.raises(ValueError):
        cell_value(part, 'A=1')
    assert cell_value(part, r'=\boxed{1}') == 1


@pytest.mark.parametrize('text', [r'1\quad2', r'1\qquad.2', r'1\left\right2', r'1\displaystyle2', r'.2\quad3'])
def test_spacing_commands_never_merge_numbers(text):
    for read in (parse_value, value_of):
        with pytest.raises(ValueError):
            read(text)
    assert parse_value(r'\left(\frac{6}{2}\right)\quad+\quad 1') == 4


def test_every_known_numeric_key_remains_readable_from_the_public_question():
    cells = 0
    for pack in PACKS.values():
        for q in pack['questions']:
            for part, shown in zip(q['parts'], public_question(q)['parts']):
                if part['kind'] == 'choice':
                    continue
                assert 'expected' not in shown
                for value in part['expected']:
                    cells += 1
                    assert cell_value(shown, value) == value_of(value)
    assert cells > 150


def test_wrong_correct_and_inconsistent_have_separate_states():
    q = PACKS['mock-a']['questions'][12]
    r = grade(q, {'cells': [['C13=9'], ['C33=-5'], ['D=2=19']]})
    assert [p['state'] for p in r['parts']] == ['wrong', 'correct', 'format']
    assert r['earned'] == 3
