"""A worked verification must never stand in for a student's omitted proof."""
import json
from random import Random

import pytest
import sympy as sp

from coach import cloud_review
from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.process_coach import explain
from coach.step_analysis import analyze, prepare, verified_condition


def problem(n):
    return get_exercise(f'orthogonality-{n:02d}')


@pytest.mark.parametrize('n,entry,needle,answer', [
    (1, '-2', '1 − 1 − 2 = -2', '正'),
    (1, 'uᵀv=1-1-2=-2', '5 − 13 = -8', '正'),
    (2, 'p=u', '2 − 2 = 0', '5'),
    (3, 'p=a₂-a₁', '1 + 1 − 2 = 0', '8'),
    (4, 'x=(5/6,3/2)', '1/6 − 1/3 + 1/6 = 0', '3'),
    (4, 'x=(AᵀA)⁻¹Aᵀb=(5/6,3/2)', '0 − 1/3 + 1/3 = 0', '3'),
])
def test_walk_uses_this_answer_without_grading_the_missing_work(n, entry, needle, answer):
    ex = problem(n)
    d = explain(ex, diagnose(ex, [entry]))
    assert d['goal_reached'] and d['coach']['process'] == 'result_only'
    assert '省略' in d['coach']['detail']
    tour = d['coach']['walk']
    assert any(needle in row['value'] for row in tour['rows'])
    assert tour['options'][tour['correct']] == answer
    assert len(set(tour['options'])) == 3
    assert '为什么' in tour['title'] or '符号' in tour['title']
    assert tour['question'] and tour['why'] and tour['explain']
    assert len(d['steps']) == 1 and d['steps'][0]['text'] == entry


@pytest.mark.parametrize('n,steps', [
    (1, ['0']), (2, ['p=(0,0)']), (3, ['Aᵀb=(1,3)']),
    (4, ['AᵀAx=Aᵀb']), (4, ['3x₁+5x₂=9','x=(5/6,3/2)']),
    (4, ['x=(1/2,3/2)']), (4, ['不确定']),
])
def test_no_walk_until_all_conditions_pass(n, steps):
    ex = problem(n)
    d = explain(ex, diagnose(ex, steps))
    assert not d['goal_reached'] and 'walk' not in d['coach']
    assert not verified_condition(ex, d)


def test_walk_rechecks_facts_and_never_discloses_a_supplied_answer():
    from coach.orthogonal_walk import walk

    ex = problem(4)
    check = ex['_check']
    facts = verified_condition(ex, diagnose(ex, ['x=(5/6,3/2)']))['已验数值']
    other = {**check, 'answer':'private-marker', 'goal':'another-marker'}
    tour = walk(other, facts)
    assert 'marker' not in json.dumps(tour) and '1/6' in tour['why']
    assert walk(check, {**facts, 'x':['3/2','5/6']}) is None
    assert walk(check, {**facts, 'b−p':['0','0','0']}) is None
    assert walk(check, {**facts, 'p':'234'}) is None
    assert walk(check, {}) is None
    assert walk({}, facts) is None
    assert walk({'task':'inner_product','matrices':{'u':[[1]],'v':[[2]]}}, {'uᵀv':'1'}) is None


@pytest.mark.parametrize('u,v,answer', [
    ([0,0],[1,2], '零'), ([2,-1],[-1,-2], '零'), ([1,2],[3,4], '负'), ([-1,2],[0,-1], '正'),
])
def test_dot_walk_with_signs_and_zero(u, v, answer):
    from coach.orthogonal_walk import walk

    tour = walk({'task':'inner_product','matrices':{'u':u,'v':v}}, {'uᵀv':str(sum(x*y for x,y in zip(u,v)))})
    assert tour['options'][tour['correct']] == answer


def test_projection_minimum_and_quiz_against_independent_direct_perturbations():
    from coach.orthogonal_walk import walk

    rand = Random(1423)
    for _ in range(50):
        a = sp.Matrix(3,2,[rand.randint(-3,3) for _ in range(6)])
        if not any(a):
            continue
        x = sp.Matrix([sp.Rational(rand.randint(-5,5),rand.randint(1,4)) for _ in range(2)])
        p = a*x
        r = a.T.nullspace()[0]
        b = r+p
        facts = {'p':list(map(str,p)), 'b−p':list(map(str,r)), 'x':list(map(str,x))}
        tour = walk({'task':'least_squares','matrices':{'A':a.tolist(),'b':b.tolist()}}, facts)
        col = 0 if any(a.col(0)) else 1
        assert f'第 {col+1} 个分量' in tour['question']
        other = x.copy()
        other[col] += 2 if '增加 2' in tour['question'] else 1
        difference = (b-a*other).dot(b-a*other)-r.dot(r)
        assert tour['options'][tour['correct']] == str(difference)


def test_dependent_columns_are_not_mistaken_for_unique_coefficients():
    from coach.orthogonal_walk import walk

    a = {'task':'least_squares','matrices':{'A':[[0,1],[0,2]],'b':[[1],[0]]}}
    facts = {'p':['1/5','2/5'], 'b−p':['4/5','-2/5'], 'x':['-3','1/5']}
    tour = walk(a, facts)
    assert '系数却可以不同' in tour['why'] and '第 2 个分量' in tour['question']


@pytest.mark.parametrize('malformed', [False, True])
def test_one_review_only_sends_the_arithmetic_and_not_the_quiz(monkeypatch, malformed):
    ex = problem(4)
    steps = ['3x₁+3x₂=7','2x₂=3','x=(5/6,3/2)']
    d = explain(ex, diagnose(ex, steps))
    material = prepare({
        **verified_condition(ex, d), '题目':ex['prompt'], '公式':ex['latex'],
        '已提交的步骤':steps, '规则核验':[s['status'] for s in d['steps']], '过程类型':d['coach']['process'],
    })
    calls = []

    def fake(settings, payload):
        calls.append(payload)
        feedback = dict(strength='系数正确。', issue='检验第二列。', explanation='残差与两列都正交。', next_step='换系数时，距离会减小吗？')
        text = '{"issue":"hidden-cloud-content",' if malformed else json.dumps(feedback)
        return json.dumps({'choices':[{'finish_reason':'stop','message':{'content':text}}]})

    monkeypatch.setattr(cloud_review, '_completion', fake)
    report = analyze(('x','demo'), material)
    assert len(calls) == 1 and calls[0]['response_format'] == {'type':'json_object'}
    system, user = [m['content'] for m in calls[0]['messages']]
    assert system.count('{"strength"') == 1 and '半角' in system
    sent = json.loads(user)
    assert '0 − 1/3 + 1/3 = 0' in user and '复算过程' in sent
    assert 'options' not in user and d['coach']['walk']['question'] not in user
    assert all(s['text'] == raw for s, raw in zip(sent['原稿'], steps))
    assert report['analysis']['withheld'] is malformed and report['analysis']['finding'] == 'clear'
    assert 'hidden-cloud-content' not in json.dumps(report)
    if malformed:
        assert '1/6' in report['feedback']['explanation'] and '正交' in report['feedback']['explanation']
        assert report['analysis']['format_issue'] == 'invalid_json'
        assert report['analysis']['format_detail'] == 'incomplete'
