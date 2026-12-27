"""An arbitrary coordinate is evidence about one solution, never about the whole space."""
from fractions import Fraction

import pytest
import sympy as sp

from coach.curriculum import get_exercise
from coach.engine import diagnose, generate_variant
from coach.process_coach import explain
from coach.tutor_feedback import draft_note


XS='linear-systems-02'
VC='homogeneous-systems-01'
CS='linear-combination-03'
EV='eigenvectors-01'


def checked(name, *lines):
    ex=get_exercise(name)
    d=explain(ex,diagnose(ex,list(lines)))
    assert [row['text'] for row in d['steps']]==list(lines)
    assert explain(ex,d)['coach']==d['coach']
    return d


@pytest.mark.parametrize('name,steps,selection', [
    (XS,['取 x₃=0','x=(1,2,0)'],'x₃=0'),
    (XS,['令 x_3=1','x=(1,1,1)'],'x₃=1'),
    (XS,['选取自由变量 x_{3}=2','x=(1,0,2)'],'x₃=2'),
    (XS,['x3=0','x=(1,2,0)'],'x₃=0'),
    (XS,['令 z=1','x=(1,1,1)'],'z=1'),
    (XS,['取 z=1，x=1，y=1'],'z=1'),
    (XS,['取 x₃=0，x=(1,2,0)'],'x₃=0'),
    (XS,['x3=0，x=(1,2,0)'],'x₃=0'),
    (XS,['取x₃=0，得 x=(1,2,0)'],'x₃=0'),
    (XS,['令 x3=0,则 x=(1,2,0)'],'x₃=0'),
    (XS,['x₃取0，x=(1,2,0)'],'x₃=0'),
    (XS,['取x3=0, (1,2,0)'],'x₃=0'),
    (XS,['取x3=0，代回得 x=(1,2,0)'],'x₃=0'),
    (XS,['任取 x3=0，x=(1,2,0)'],'x₃=0'),
    (XS,['取x3=0，x2=2，x1=1'],'x₃=0'),
    (XS,['取x3=0','x1=1,x2=2'],'x₃=0'),
    (XS,['取自由变量x3=0','x2=2','x1=1','x=(1,2,0)'],'x₃=0'),
    (XS,['取x3=0','x1+x2=3','x=(1,2,0)'],'x₃=0'),
    (XS,['x=(1,1,1)','取x3=1'],'x₃=1'),
    (XS,['取 x₃=0','令 x₂=2','x=(1,2,0)'],'x₃=0'),
    (XS,['取x3=0','x2=2','x=(1,2,0)'],'x₃=0'),
    (XS,['x1=1','取x3=0','x=(1,2,0)'],'x₃=0'),
    (XS,[r'取 x_3=\frac{1}{2}','x=(1,3/2,1/2)'],'x₃=1/2'),
    (VC,['取 v₂=1','v=(-2,1)'],'v₂=1'),
    (VC,['取 v₂=1，v₁=-2'],'v₂=1'),
    (VC,['取 v₂=1','v₁=-2'],'v₂=1'),
    (CS,['取 c3=1','c=(1,1,1)'],'c₃=1'),
    (EV,['令 v₂=1，v=(1,1)'],'v₂=1'),
    (EV,['令 v1=-2','v=(-2,-2)'],'v₁=-2'),
])
def test_choice_can_be_followed_by_an_answer_with_skipped_steps(name,steps,selection):
    d=checked(name,*steps)
    coach=d['coach']
    assert d['status']=='verified' and d['goal_reached'],d['steps']
    assert 'equations' not in coach
    assert [c['value'] for c in coach['choices']]==[selection]
    assert coach['label']=='取值和答案一致' and coach['process']=='result_only'
    note=draft_note(get_exercise(name),steps)
    assert note['state']=='ok' and selection in note['detail']


@pytest.mark.parametrize('name,steps,i,fragment', [
    (XS,['取x3=0','x=(1,0,2)'],1,'单独代回'),
    (XS,['x=(1,1,1)','令x3=0'],1,'单独代回'),
    (XS,['x3=1','x=(1,2,0)'],1,'单独代回'),
    (XS,['取 x₃=0，x=(1,0,2)'],0,'单独代回'),
    (XS,['取x3=1','取x2=2','x=(1,1,1)'],1,'矛盾'),
    (XS,['取x3=1','x2=2','x=(1,1,1)'],1,'矛盾'),
    (XS,['x1=2','取x3=0','x=(1,2,0)'],0,'矛盾'),
    (XS,['x3=1','取x3=0','x=(1,2,0)'],1,'矛盾'),
    (XS,['取x3=0','x1+x2=4','x=(1,2,0)'],1,'不能同时'),
    (XS,['令x3=1','令x3=0','x=(1,2,0)'],1,'矛盾'),
    (XS,['取自由变量x1=1','x=(1,2,0)'],0,'唯一确定'),
    (XS,['任取x1=1，x=(1,2,0)'],0,'唯一确定'),
    (XS,['x3=2，x=(1,2,0)'],0,'单独代回'),
    (VC,['令v2=0','v=(0,0)'],0,'只剩零向量'),
    (VC,['令v1=0，v=(0,0)'],0,'只剩零向量'),
    (CS,['取c₃=1','c=(2,2,0)'],1,'单独代回'),
    (EV,['取v1=2','v=(3,3)'],1,'单独代回'),
    (EV,['选取v2=0','v=(1,1)'],0,'只剩零向量'),
    ('linear-systems-04',['取 x2=3','x=(2,1)'],0,'矛盾'),
])
def test_explain_why_a_choice_fails_even_with_a_correct_last_answer(name,steps,i,fragment):
    d=checked(name,*steps)
    assert d['first_issue']==i and not d['goal_reached'] and d['status']=='needs_revision',d
    assert fragment in d['coach']['detail'] and d['steps'][i].get('choice_check' if fragment!='不能同时' else 'linear_equation')
    note=draft_note(get_exercise(name),steps)
    assert note['state']=='issue' and note['line']==i+1 and fragment in note['detail']


@pytest.mark.parametrize('bad',[
    '取x₃=0，x=(1,2,0)+1','取x₃=0，x=(1,2,0)，x₃=2','取x3=0，c=(1,2,0)',
    '令v3=0','令x4=0','取 x3=1/0','取 x3=1 2','取x3=0, x3=2, x1=1',
    '取x3=1','令x3=t','取 x3=0,x=1,y=2','取x₃=0，x=(1,3,0)',
])
def test_unsupported_or_incomplete_work_never_becomes_a_success(bad):
    assert not checked(XS,bad)['goal_reached']


def test_do_not_convert_choices_to_evidence_for_all_solutions():
    d=checked(XS,'取 x3=0')
    assert d['status']=='in_progress' and not d['goal_reached'] and '继续回代' in d['coach']['label']
    assert checked(XS,'x3=0')['status']=='uncertain'
    e=checked(EV,'v₁=v₂','令 v1=1','v=(1,1)')
    assert e['coach']['process']=='supported' and e['coach']['equations']['lines']==[1]
    assert e['coach']['choices']==[{'value':'v₁=1','line':2}]
    assert checked(XS,'取x3=0','x=(1,2-t,t)')['status']=='uncertain'
    # A choice of a forced value can be valid, but it is not a free coordinate.
    u=checked('linear-systems-01','取x₂=2','x=(1,2)')
    assert u['status']=='verified' and 'choices' not in u['coach']


def test_variant_uses_current_givens_and_accepts_both_positive_and_negative_fractions():
    for code in (XS, CS):
        for seed in range(10):
            spec=generate_variant(code,seed)['answer']
            ex={**get_exercise(code),'matrices':spec['matrices'],'_check':spec}
            a,b=(sp.Matrix(spec['matrices'][k]) for k in ('A','b'))
            value=Fraction(seed-4,3)
            x=(a[:,:-1].inv()*(b-a[:,-1]*value)).col_join(sp.Matrix([value]))
            symbol=spec['target']
            answer=symbol+'=('+','.join(map(str,x))+')'
            for offset in (0,1):
                steps=['取'+symbol+'₃='+str(value+offset),answer]
                d=diagnose(ex,steps)
                assert d['status']==('verified' if not offset else 'needs_revision')
