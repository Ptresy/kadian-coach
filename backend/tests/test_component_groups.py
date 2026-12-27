"""Consistent reading of labelled components in steps, drafts and new exercises."""

from itertools import permutations

import pytest

from coach.course_exercises import check_course_answer
from coach.engine import diagnose, get_exercise
from coach.math_input import FormatIssue, read_variant
from coach.process_coach import explain
from coach.tutor_feedback import draft_note


def task(key):
    ex = get_exercise(key)
    return ex, {'exercise_id':key, 'answer':ex['_check']}


@pytest.mark.parametrize('key,lines,expected', [
    ('linear-systems-01',['x=1，','y=2'],'x=[[1],[2]]'),
    ('linear-systems-01',['解得 x=1；','所以 y=2。'],'x=[[1],[2]]'),
    ('linear-systems-01',['{y=2，x=1}'],'x=[[1],[2]]'),
    ('linear-systems-01',['{x=1，','y=2}'],'x=[[1],[2]]'),
    ('linear-systems-01',['｛y=2，x=1｝'],'x=[[1],[2]]'),
    ('linear-systems-01',[r'\left\{ x_{1}=1, x_{2}=2\right\}'],'x=[[1],[2]]'),
    ('linear-systems-01',['x=1，\ny=2'],'x=[[1],[2]]'),
    ('linear-systems-01',['y=2，','因此 x=1'],'x=[[1],[2]]'),
    ('linear-systems-02',['x=1，y=1/3，','z=5/3'],'x=[[1],[1/3],[5/3]]'),
    ('linear-systems-02',['y=1/3','z=5/3; x=1'],'x=[[1],[1/3],[5/3]]'),
    ('linear-systems-02',['x₃=1，','x₁=1，x₂=1'],'x=[[1],[1],[1]]'),
    ('linear-systems-02',['x₃=1；','x₁=1，','x₂=1'],'x=[[1],[1],[1]]'),
    ('linear-combination-01',['c2=-1,','c1=2'],'c=[[2],[-1]]'),
    ('eigenvectors-01',['v₁=1，','v₂=1'],'v=[[1],[1]]'),
    ('homogeneous-systems-01',['v₂=1；','v₁=-2'],'v=[[-2],[1]]'),
    ('orthogonality-04',['x=5/6,','y=3/2'],'x=[[5/6],[3/2]]'),
])
def test_same_reading_in_all_inputs(key, lines, expected):
    ex, new = task(key)
    raw = '\n'.join(lines)
    result = diagnose(ex,lines)
    assert result['goal_reached'] and result['first_issue'] is None, result
    assert [s['text'] for s in result['steps']] == lines
    assert result['steps'][-1]['interpreted_as']==expected
    assert draft_note(ex,lines)['state']=='ok'
    assert check_course_answer(ex['_check'],raw)
    assert read_variant(new,raw).display==expected


@pytest.mark.parametrize('key,lines,message', [
    ('linear-systems-01',['x=1'],'还缺 y'),
    ('linear-systems-01',['y=2'],'还缺 x'),
    ('linear-systems-01',['x=2','x=2'],'重复'),
    ('linear-systems-01',['x=1，','x₂=2'],'混用'),
    ('linear-systems-01',['x₁=1','x₁=2'],'同一个下标'),
    ('linear-systems-01',['x1=1','x3=2'],'分量编号'),
    ('linear-systems-01',['{x=1,z=2}'],'z'),
    ('linear-systems-02',['x=1','z=1'],'还缺 y'),
    ('linear-systems-02',['z=1，x=1'],'还缺 y'),
    ('linear-systems-02',['x₃=1','x₁=1'],'还缺 x2'),
    ('linear-combination-01',['c₁=2'],'还缺 c2'),
    ('eigenvectors-01',['v₂=-1'],'还缺 v1'),
])
def test_incomplete_is_not_a_math_mistake(key,lines,message):
    ex, new=task(key)
    d=explain(ex,diagnose(ex,lines))
    assert d['status']=='uncertain' and not d['goal_reached'] and 'final_check' not in d
    i=d['first_issue']
    assert d['steps'][i]['format_issue'] and message in d['coach']['detail']
    assert not any(s['status']=='incorrect' for s in d['steps'])
    note=draft_note(ex,lines)
    assert note['state']=='pending' and message in note['detail']
    assert not check_course_answer(ex['_check'],'\n'.join(lines))
    with pytest.raises(FormatIssue, match=message):
        read_variant(new,'\n'.join(lines))


@pytest.mark.parametrize('lines', [
    ['x=1','y=2，'], ['x=1，','，y=2'], ['x=1,,','y=2'],
    ['{x=1','y=2'],['x=1，','y=2}'],['x=1','说明一下','y=2'],
    ['x=1','w=0','y=2'], ['x=1','y=2','x=1'], ['x=1','y=2','0=2'],
    ['x=1','y=2 且 x<0'],['x=1=0','y=2'],['x=1','y=2？'],['x=1或2','y=2'],
    ['x₁=1,','v₂=2'],['x₁=1,','x3=8,','x₂=2'], ['x=1，','y=2/0'],
    ['{x=1,y=2} 或 {x=2,y=1}'], ['1=2','x=1，','y=2'],
    ['x=1，','y=1','y=2'],['x=1，','y=2','z=3'],
])
def test_never_erase_unverified_steps_or_guess_a_component(lines):
    ex, new=task('linear-systems-01')
    assert not diagnose(ex,lines)['goal_reached']
    raw='\n'.join(lines)
    assert not check_course_answer(ex['_check'],raw)
    with pytest.raises(ValueError):
        read_variant(new,raw)


def test_earlier_barrier_and_the_order_of_the_actual_solution_are_preserved():
    ex,_=task('linear-systems-02')
    for terms in permutations(['x=1','y=1/3','z=5/3']):
        for pos in [1,2]:
            lines = [','.join(terms[:pos])+'，',','.join(terms[pos:])]
            d=diagnose(ex,['2=3',*lines])
            assert d['first_issue']==0 and d['final_check']=={'index':2,'correct':True}
            assert not d['goal_reached']
            assert d['steps'][-1]['interpreted_as']=='x=[[1],[1/3],[5/3]]'
    for lines in [['y=1，','x=2，z=1'],['x=2,y=1','z=1']]:
        d=diagnose(ex,lines)
        assert d['status']=='needs_revision' and d['first_issue']==1
        assert draft_note(ex,lines)['state']=='issue'


def test_keep_complete_alternative_solutions_separate_and_full_prior_errors_visible():
    ex,_=task('linear-systems-02')
    d=diagnose(ex,['x=1,y=1,z=1','x=1,y=0,z=2'])
    assert d['goal_reached'] and all(s['status']=='verified' for s in d['steps'])
    d=diagnose(ex,['x=(0,0,0)','x=1, y=1，','z=1'])
    assert not d['goal_reached'] and d['first_issue']==0
    assert d['final_check']=={'index':2, 'correct':True}
