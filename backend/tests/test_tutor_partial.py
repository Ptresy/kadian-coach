"""Checking a few coordinates is neither guessing zero nor grading a full solution."""

import pytest

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_review import review_reply
from coach.tutor_walkthrough import walkthrough

SYS = 'x+y=3，2x+3y=8'
FAMILY = 'x+y=3，2x+2y=6'
OPEN = 'x+y+z=3，2x+2y+2z=6'
MIXED = 'x+y+z=3，y+z=2'
NONE = 'x+y=3，2x+2y=7'


@pytest.mark.parametrize('source,question,entries,missing',[
    (SYS,'x=1，对吗',['1',''],['y']),
    (SYS,'我先算出 y=2，正确吗？',['','2'],['x']),
    ('x=3-y，3y=8-2x','我先算 x=1，这一步对吗？',['1',''],['y']),
    ('2x+y=2，x-y=-1/2',r'我算 x=\frac{1}{2}，对吗',['1/2',''],['y']),
    ('x₁+x₂=3，2x₁+3x₂=8','检查 x₂=2',['','2'],['x_1']),
    ('A=[1 1;2 3]，b=(3,8)','我算 x_1=1 对吗',['1',''],['x_2']),
])
def test_a_forced_coordinate_is_not_a_final_result(source,question,entries,missing):
    work=walkthrough(question,[source])
    p=work['partialTrial']
    assert p['feasible'] and p['missing']==missing
    assert p['remaining']==0 and len(p['forced'])==1 and not p['variable']
    assert work['system']['entries']==entries and not work.get('issue')
    assert work['title']=='所有解都要满足这一步' and not work.get('equationTrial')
    assert calculation(question,[source]).note()['state']=='pending'
    if question.startswith(('我','检查')):
        assert walkthrough(source+'，'+question)['partialTrial']==p


@pytest.mark.parametrize('source,question,fixed,flexible,remaining',[
    (FAMILY,'取 x=-13 可以吗？',[],['x'],0),
    (OPEN,'令 y=2，这步对吗？',[],['y'],1),
    (MIXED,'x=1，对吗？',['x'],[],1),
    (MIXED,'取 y=1，得 x=1，对吗？',['x'],['y'],0),
    ('x₁+x₂+x₃=3，x₂+x₃=2','取 x₃=0 对吗？',[],['x_3'],0),
    ('x+y+z+w=3，2x+y+z+w=4','w=-3,x=1 对吗',['x'],['w'],1),
    ('x+y=3，x+y=3，2x+2y=6','x=1/2，正确吗',[],['x'],0),
    ('x+y-y=3，2x=6','取 y=-1/2，这步对吗',[],['y'],0),
    ('x-x=0,y-y=0','x=2 可以吗',[],['x'],1),
])
def test_which_values_are_chosen_and_which_are_forced(source,question,fixed,flexible,remaining):
    w=walkthrough(question,[source])
    info=w['partialTrial']
    assert info['feasible'] and not info['inconsistent'] and info['remaining']==remaining
    assert info['forced']==fixed and info['variable']==flexible
    assert '唯一解' not in w['reason'] and not w.get('issue')
    assert w['system']['entries'].count('')==len(info['missing'])


@pytest.mark.parametrize('source,trial,original,rows',[
    (SYS,'x=2 对吗？',False,[1,2]),
    (MIXED,'x=0 对吗',False,[1,2]),
    ('x=1,y=2','x=0 对吗',False,[1]),
    (MIXED,'y=2,z=1 对吗',False,[2]),
    (NONE,'x=3 对吗',True,[1,2]),
    ('x-x=1, y=3','x=2 对吗',True,[1]),
    ('x+2y+z=3,2x-y+z=2,3x+y+2z=7','x=0 对吗',True,[1,2,3]),
])
def test_contradiction_has_an_equation_witness(source,trial,original,rows):
    w=walkthrough(trial,[source])
    info=w['partialTrial']
    assert w['issue'] and not info['feasible'] and info['remaining'] is None
    assert info['inconsistent']==original and info['conflict']==rows
    assert ('无解' in w['title'])==original
    assert all('R_'+str(k) in w['details'][-1]['action'] for k in rows)
    assert info['forced']==info['variable']==[]
    assert calculation(trial,[source]).note()['state']=='issue'


def test_two_cells_can_each_be_possible_but_conflict_together():
    for q in ['y=2','z=1']:
        assert walkthrough(q+' 对吗',[MIXED])['partialTrial']['feasible']
    msg='y=2,z=1 对吗'
    assert '不能同时成立' in walkthrough(msg,[MIXED])['title']
    assert not walkthrough('x=1,y=1,z=1 对吗',[MIXED,msg]).get('issue')
    assert walkthrough('展开步骤',[MIXED,msg])['partialTrial']==walkthrough(msg,[MIXED])['partialTrial']


@pytest.mark.parametrize('text',[
    'x=1 是唯一解吗？','x=1 是解吗？','x=1 是通解吗？','我得到的全部解是 x=1 吗？',
    '(1,)对吗？','(1)对吗？','x=(1)对吗？','x=[1]对吗？','x=1,x=2 对吗？','x=t 对吗',
    'x=1/0 对吗？','x=1，这步对吗？只要提示','x=1 对吗，顺便求逆','如果 x=1 对吗？',
    'y=1 或 y=2 对吗？','z=1，对吗','x₁=1 对吗？','x=1'
])
def test_do_not_interpret_short_tuples_or_overclaim(text):
    assert walkthrough(text,[SYS])['kind']=='unsupported'


@pytest.mark.parametrize('source',[
    SYS, MIXED, NONE, 'x+x=1,y/2=2','x_1+x_2=0,x_2-x_1=1',
    'x+y-y=1，2x=2','x-x=0,y-y=0','x-y/2=-1/3，2x+y=0',
])
def test_editor_source_roundtrips_and_never_gives_the_computed_answer(source):
    form=walkthrough(source)['system']
    orig=read_task(source)
    back=read_task(form['input'])
    assert orig.a==back.a and orig.names==back.names and orig.b==back.b
    assert form['entries']==['']*orig.a.cols
    assert form['names']==[k.replace('_','') for k in orig.names]
    q=form['input']+'，我算 '+form['names'][0]+'=1 对吗？'
    verified=walkthrough(q)
    assert verified['partialTrial'] and verified['system']['entries'][0]=='1'


@pytest.mark.parametrize('source,trial,reply,flag',[
    (FAMILY,'x=2 对吗','方程组有唯一解。',True),
    (SYS,'x=1 对吗','原方程组有无穷多解。',True),
    (FAMILY,'x=2 对吗','你的取值无法补全。',True),
    (FAMILY,'x=2 对吗','这个取值不可能成立吗？',False),
    (SYS,'x=1 对吗','原方程组有唯一解。',False),
    (SYS,'x=2 对吗','原方程组无解。',True),
    (SYS,'x=2 对吗','你的取值可以补全。',True),
    (SYS,'x=2 对吗','如果原方程组无解，回来看题目。',False),
    (NONE,'x=3 对吗','原方程组有解。',True),
    (NONE,'x=3 对吗','原方程组无解。',False),
])
def test_review_only_directly_conflicting_scope(source,trial,reply,flag):
    info=calculation(trial,[source]).reference()['部分取值核对']
    assert info['还没填']==['y']
    review=review_reply(trial,[source],reply)
    assert bool(review['correction'])==flag


def test_fixed_coordinate_does_not_make_the_whole_solution_unique():
    q='我先算 x=1，这步对吗？'
    w=walkthrough(q,[MIXED])
    assert w['partialTrial']['forced']==['x'] and w['partialTrial']['originalFree']==1
    assert review_reply(q,[MIXED],'原方程组有唯一解。')['correction']
    assert 'y + z=2' in w['details'][0]['action']


def test_exact_equations_in_the_fit_menu_keep_their_own_trial_editor():
    work=walkthrough('A=[1 0;1 1;1 2]，b=(1,2,4)，求 Ax=b')
    assert work['fit'] and work['vector']['fit'] and 'system' not in work
