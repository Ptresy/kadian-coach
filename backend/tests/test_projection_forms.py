"""Projection shorthand must use the current problem, without peeking at its solution."""
from copy import deepcopy

import pytest
import sympy as sp

from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant, parse_value
from coach.math_input import read_variant
from coach.process_coach import explain
from coach.tutor_feedback import draft_note


def exercise(n):
    ex = get_exercise(f'orthogonality-{n:02d}')
    return ex, {'exercise_id':ex['id'], 'answer':ex['_check']}


@pytest.mark.parametrize('n, text', [
    (2, 'p=u'), (2, 'p=1u'), (2, 'p=+u'), (2, 'p 为 u'), (2, 'u=p'),
    (2, '1u'), (2, 'p=1×u'), (2, 'p=1·u'), (2, 'p=1/1*u'),
    (2, 'p=(5/5)u'), (2, 'p=(3-2)*u'), (2, 'p=5u/5'), (2, 'p=u/1'),
    (2, '投影p=2u-u'), (2, 'p=b+u-b'), (2, 'p=(2-1)u=(1,2)'),
    (2, r'p=\frac{5}{5}u'), (2, 'p=u=(1,2)'),
    (2, r'\operatorname{proj}_{u}b=(4/3)u-u/3'),
    (2, 'p=0.5u+0.5u'), (2, 'p=（5/5）u'),
    (3, 'p=A(-1,1)ᵀ'), (3, 'p=A(-1,1)T'), (3, 'p=A(-1,1)^T'),
    (3, 'p=A(-1,1)'), (3, 'p=A[-1;1]'), (3, 'p=A[[-1],[1]]'),
    (3, 'p=A*(-1 1)^T'), (3, 'p=A[[-1,1]]^T'), (3, 'A[-1;1]'),
    (3, '投影向量为 A(-1，1)ᵀ'), (3, 'p=A·(-1,1)ᵀ'),
    (3, r'p=A\begin{pmatrix}-1\\1\end{pmatrix}'),
    (3, 'p=-a₁+a₂'), (3, 'a2-a1'), (3, 'p=a_2−a_1'),
    (3, 'p=a_{2}-a_{1}'), (3, 'p=2a₂-a₁-a₂'),
    (3, r'p=\frac{2}{2}a_2-a_1'), (3, 'p=a₂−a₁=(0,1,1)'),
    (3, 'p=-1*a₁+1*a₂'), (3, 'p=A(-1,1)=a₂-a₁'),
])
def test_complete_short_forms_are_interpreted_and_can_be_previewed(n, text):
    ex, variant = exercise(n)
    d = diagnose(ex, [text])
    step = d['steps'][0]
    assert d['goal_reached'] and d['status'] == 'verified', step
    assert step['text'] == text and '[[' in step['interpreted_as']
    note = draft_note(ex, [text])
    assert note['state'] == 'ok'
    shown = explain(ex, d)['coach']['detail']
    assert 'b−p=' in shown and shown == note['detail'] and '省略的推导没有核验' in shown
    result = read_variant(variant, text)
    assert check_answer(variant['answer'], result.expression)
    assert 'correct' not in result.preview()
    fake = deepcopy(variant)
    del fake['answer']['value']
    assert read_variant(fake, text) == result


@pytest.mark.parametrize('n, text', [
    (2, 'p=2-1u=(1,2)'), (2, 'p=2-1*u=(1,2)'), (2, 'p=1+0u=(1,2)'),
    (2, 'p=(2)-(1)(1,2)'), (2, 'p=(2)-(1)u'), (2, 'p=1/2u'),
    (2, 'p=(1/0)u'), (2, 'p=u/0'), (2, 'p=0/0*u'), (2, 'p=(5/5)u+'),
    (2, 'p=1 2u'), (2, 'p=1.0.0u'), (2, 'u'), (2, 'p=u?'),
    (2, 'p=ku'), (2, 'p=u1'), (2, 'p=1/2(2,4)'), (2, 'p=(b·u)/(u·u)*u'),
    (3, 'p=A[[-1,1]]'), (3, 'p=A[-1;1]^T'), (3, 'p=A(-1,1,1)^T'),
    (3, 'p=A(-1,1,)'), (3, 'p=A(-1,1)^2'), (3, 'p=A(-1,1)ᵀ+'),
    (3, 'p=a3-a1'), (3, 'p=a₂-a₀'), (3, 'p=a_02-a1'), (3, 'p=a12'),
    (3, 'p=aa₂-a₁'), (3, 'p=a₁a₂'), (3, 'p=1/2a₂-a₁'), (3, 'a₂'),
    (3, 'p=a₂-a₁?'), (3, 'p=A(A^TA)^-1 A^T b'),
    (3, 'p=u'), (2, 'p=a₂-a₁'), (4, 'x=A(5/6,3/2)'),
])
def test_invalid_ambiguous_or_uncomputed_answers_never_pass(n, text):
    ex, variant = exercise(n)
    assert not diagnose(ex, [text])['goal_reached']
    assert draft_note(ex, [text])['state'] != 'ok'
    with pytest.raises(ValueError):
        read_variant(variant, text)


@pytest.mark.parametrize('n,text,what', [
    (2, 'p=2u', '残差正交'), (2, 'p=-u', '残差正交'),
    (2, 'p=b', '投影方向'), (2, 'p=(1/2)u', '残差正交'),
    (3, 'p=A(1,-1)^T', '残差正交'), (3, 'p=a₁-a₂', '残差正交'),
])
def test_complete_but_wrong_multiples_are_graded_as_written(n, text, what):
    ex, variant = exercise(n)
    assert draft_note(ex, [text])['title'] == what
    result = read_variant(variant, text)
    assert not check_answer(variant['answer'], result.expression)


@pytest.mark.parametrize('n,text', [
    (2, 'p=2u=(1,2)'), (3, 'p=A(1,-1)ᵀ=(0,1,1)'), (3, 'p=a1-a2=a2-a1'),
])
def test_original_link_is_not_dropped(n, text):
    ex, variant = exercise(n)
    d = diagnose(ex, [text])
    assert not d['goal_reached'] and d['steps'][0]['chain_position'] == 2
    assert '单独符合题意' in d['steps'][0]['reason']
    with pytest.raises(ValueError, match='不相等'):
        read_variant(variant, text)


def test_seeded_exercises_use_their_own_direction_and_column_vectors():
    for seed in range(36):
        line = generate_variant('orthogonality-02', seed)
        data = line['answer']['matrices']
        u, b = sp.Matrix(data['u']), sp.Matrix(data['b'])
        k = u.dot(b)/u.dot(u)
        for written, factor in [(f'p=({k})u', k), (f'p=({k+1})u', k+1)]:
            value = read_variant(line, written).expression
            assert parse_value(value) == factor*u
            assert check_answer(line['answer'], value) == (factor == k)
        plane = generate_variant('orthogonality-03', seed)
        data = plane['answer']['matrices']
        a, b = sp.Matrix(data['A']), sp.Matrix(data['b'])
        x, y = (a.T*a).inv()*a.T*b
        for written in [f'p=A({x},{y})ᵀ', f'p=({x})a₁+({y})a₂']:
            value = read_variant(plane, written).expression
            assert parse_value(value) == a*sp.Matrix([x,y])
            assert check_answer(plane['answer'], value)
