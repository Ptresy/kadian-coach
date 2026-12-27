"""One-line work is evaluated in full, never reduced to its final number."""

from itertools import permutations

import pytest

from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose
from coach.math_input import read_variant
from coach.process_coach import explain
from coach.step_analysis import verified_condition
from coach.tutor_feedback import draft_note
from coach.tutor_hint import exercise_hint
from coach.variant_reading import FormatIssue

UNIQUE='linear-systems-01'
PARTICULAR='linear-systems-02'


def data(key):
    ex=get_exercise(key)
    return ex,{'exercise_id':key,'answer':ex['_check']}


@pytest.mark.parametrize('key,raw,expected',[
    (UNIQUE,'y=2，故x=1','x=[[1],[2]]'),
    (UNIQUE,'x2=2，代回得 x1=3-x2','x=[[1],[2]]'),
    (UNIQUE,'先消元得 y=2，再代入得 x=1','x=[[1],[2]]'),
    (UNIQUE,'先消元得到 y=2，回代得到 x=3-y=1','x=[[1],[2]]'),
    (UNIQUE,'y=2 ⇒ x=3-y','x=[[1],[2]]'),
    (UNIQUE,'y=2 => x=1','x=[[1],[2]]'),
    (UNIQUE,'x=3−y=1，y=2','x=[[1],[2]]'),
    (UNIQUE,'x₁=1，x₂=3-x₁','x=[[1],[2]]'),
    (UNIQUE,'x_{2}=2，x_1=3-x_{2}','x=[[1],[2]]'),
    (UNIQUE,'x=3-y\ny=2','x=[[1],[2]]'),
    (UNIQUE,'x=1,y=(8-2x)/3','x=[[1],[2]]'),
    (UNIQUE,'2x+2y=6，2x+3y=8，故y=2，x=1','x=[[1],[2]]'),
    (UNIQUE,'唯一解是(1,2)','x=[[1],[2]]'),
    (UNIQUE,'方程组的唯一解为 x=(1,2)^T','x=[[1],[2]]'),
    (UNIQUE,'唯一解：y=2，x=1','x=[[1],[2]]'),
    ('linear-systems-04','唯一解是 (2,1)','x=[[2],[1]]'),
    (PARTICULAR,'y=2-z，x=1，取z=0','x=[[1],[2],[0]]'),
    (PARTICULAR,'取z=1/3，故y=2-z，x=1','x=[[1],[5/3],[1/3]]'),
    (PARTICULAR,'x=1，故y=2-z，取z=1','x=[[1],[1],[1]]'),
    (PARTICULAR,'y=1⇒z=1，x=1','x=[[1],[1],[1]]'),
    ('linear-combination-01','c₂=-1，故c₁=1-c₂','c=[[2],[-1]]'),
    ('orthogonality-04','x2=3/2，x1=7/3-x2','x=[[5/6],[3/2]]'),
    ('eigenvectors-01','v1=v2=1','v=[[1],[1]]'),
    ('homogeneous-systems-01','v2=1，v1=-2v2','v=[[-2],[1]]'),
])
def test_each_route_reads_the_same_point_without_requiring_elimination(key,raw,expected):
    ex,payload=data(key)
    diagnosis=explain(ex,diagnose(ex,[raw]))
    assert diagnosis['goal_reached'] and diagnosis['status']=='verified',diagnosis
    step=diagnosis['steps'][0]
    assert step['text']==raw and step['interpreted_as']==expected
    assert step['substitution_check'] and diagnosis['coach']['process']=='result_only'
    assert draft_note(ex,[raw])['state']=='ok'
    assert '等价性核对' in verified_condition(ex,diagnosis)
    preview=read_variant(payload,raw)
    assert preview.expression==raw and preview.display==expected
    assert check_answer(payload['answer'],preview.expression)
    assert 'correct' not in preview.preview()


@pytest.mark.parametrize('key,raw,fragment',[
    (UNIQUE,'y=1，故x=2','第 2 式'),
    (UNIQUE,'x=3-y=1，y=3','第 1 个式子'),
    (UNIQUE,'x=1，y=x+2=2','第 2 个式子'),
    (UNIQUE,'x+y=4，故x=1，y=2','第 1 个式子'),
    ('linear-systems-04','x=3-y,y=2','第 2 式'),
    (PARTICULAR,'唯一解是 (1,2,0)','自由变量'),
    (PARTICULAR,'唯一解为x=1,y=0,z=2','自由变量'),
    (PARTICULAR,'x=1⇒y=1，z=1','额外选择'),
    (PARTICULAR,'先消元得x=1，y=2，z=0','额外选择'),
    (PARTICULAR,'令x=1，所以 y=1,z=1','自由变量'),
    (PARTICULAR,'先取 x=1，故 x=(1,1,1)','自由变量'),
    ('eigenvectors-01','v1=v2=0','非零'),
])
def test_a_correct_looking_point_never_erases_an_incorrect_claim(key,raw,fragment):
    ex,payload=data(key)
    d=explain(ex,diagnose(ex,[raw]))
    assert not d['goal_reached'] and d['status']=='needs_revision'
    assert fragment in d['coach']['detail']
    assert not check_answer(payload['answer'],raw)
    note=draft_note(ex,[raw])
    assert note['state']=='issue' and note['line']==1 and fragment in note['detail']
    assert exercise_hint(ex,[raw])['line']==1
    assert not verified_condition(ex,d)
    try:
        preview=read_variant(payload,raw)
    except FormatIssue as error:
        assert '等号' in str(error)
    else:
        assert not check_answer(payload['answer'],preview.expression)


@pytest.mark.parametrize('bad',[
    'y=2，故x=1，', 'y=2，，x=1', 'y=2，所以x=1,x=1', 'y=2，所以x=1，x<0',
    'y=2 ⇒ x=3-y，或x=8','x+y=3⇒y=2','x=1，故y=y+1','x=1，故y=3-x，未证明',
    'y=2⇒x=1/0', 'x=1,y=1/2x+3/2', 'x=1,y=x²+1','x=3-y，y=3-x',
    'x=3-y，x=1','x=1，所以x2=2', 'y=2，故x1=1', 'y=2，故z=1',
    'x=1且y=2=2', 'y=2⇒x=', 'y=2⇒x=1，0=2', 'x=1，故 y=1 2',
    '唯一解 (1,2) 或 (2,1)','非唯一解 (1,2)','唯一解是（1，2），另有解',
    '(1,2)t','(1,2)^t+1','(1,2)^t=0','(1,2)**t','(1,t)^t',
    'x=3-y，y='+'('*30+'2'+')'*30,'x=1⇒y=2+'+'1-'*200+'1',
])
def test_unsupported_incomplete_or_conflicting_work_never_passes(bad):
    ex,payload=data(UNIQUE)
    assert not diagnose(ex,[bad])['goal_reached']
    assert not check_answer(payload['answer'],bad)
    try:
        preview=read_variant(payload,bad)
    except ValueError:
        return
    assert not check_answer(payload['answer'],preview.expression)


def test_order_duplicates_prior_choices_and_independent_endpoint():
    ex,payload=data(PARTICULAR)
    for parts in permutations(['x=1','y=2-z','z=1/3']):
        assert check_answer(payload['answer'],'，'.join(parts))
    d=diagnose(ex,['取z=1','x=1，y=2-z，z=0'])
    assert not d['goal_reached'] and d['first_issue']==1 and '第 1 步' in d['steps'][1]['reason']
    other,_=data(UNIQUE)
    for raw,ok in [('x=3-y，y=2',True),('x=4-y=1，y=2',False)]:
        d=diagnose(other,['1=2',raw])
        assert d['first_issue']==0 and not d['goal_reached']
        assert d['final_check']=={'index':1,'correct':ok}


def test_reading_is_independent_of_the_reference_solution():
    _,payload=data(UNIQUE)
    for raw in ('唯一解是(1,2)','y=2，故x=3-y'):
        before=read_variant(payload,raw)
        assert check_answer(payload['answer'],before.expression)
        changed={**payload,'answer':{**payload['answer'],'matrices':{'A':[[1,1],[2,2]],'b':[[3],[6]]}}}
        assert read_variant(changed,raw)==before
        assert check_answer(changed['answer'],before.expression)==('唯一解' not in raw)


@pytest.mark.parametrize('text',['(1,2)^t','x=(1,2)^{t}','（1，2）^t'])
def test_lowercase_transpose_only_on_numeric_column_answers(text):
    ex,data_set=data(UNIQUE)
    assert diagnose(ex,[text])['goal_reached']
    assert check_answer(data_set['answer'],read_variant(data_set,text).expression)
