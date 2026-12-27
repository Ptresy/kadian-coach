"""Numerical satisfaction must not conceal a bad equality or implication."""

import pytest

from coach.tutor_hint import free_hint
from coach.tutor_math import calculation
from coach.tutor_review import review_reply
from coach.tutor_walkthrough import walkthrough


GIVEN = 'x+y=3，2x+3y=8'
MANY = 'x+y+z=3，y+z=2'
BAD = '我算 x=1，y=x+2=2 对吗？'
GAP = '我算 x=1⇒y=1,z=1 对吗？'


@pytest.mark.parametrize('given,attempt',[
    (GIVEN,'我先消元得 y=2，再代入得 x=3-y 对吗？'),
    (GIVEN,'先消元得 y=2，再代入得 x=3-y 对吗？'),
    (GIVEN,'我先算出 y=2，故 x=3-y 对吗'),
    (GIVEN,'请检查 x=3-y，y=2'),
    (GIVEN,'我算 x=1，y=x+1=2 对吗？'),
    (GIVEN,'我算 x=1⇒y=2 对吗？'),
    ('x₁+x₂=3,2x₁+3x₂=8','x₂=2，x_{1}=3-x_2，对吗？'),
    ('A=[1 1;2 3]，b=(3,8)','我算 x1=1，x2=3-x1 对吗？'),
    ('2x+y=2，x-y=-1/2',r'我算得 x=\frac{1}{2}，所以 y=2-2x 对不对？'),
    (MANY,'取 y=1，故 z=1，x=1 对吗'),
    (MANY,'先取 z=1/3，代回得 y=2-z，x=1 正确吗？'),
    (MANY,'x=1，那取y=1，故z=2-y 对吗？'),
    (MANY,'x=1，取 y=1，所以 z=1 对吗？'),
    (MANY,'x=1，y=z=1 对吗？'),
])
def test_student_assignments_are_substituted_without_solving_missing_values(given,attempt):
    value=walkthrough(attempt,[given])
    assert value['kind']=='math' and value['carried'] and not value.get('issue')
    check=value['equationTrial']
    assert all(check['matches']) and check['inline']['state']=='consistent'
    assert all(r['equal'] and r['calculation'] for r in check['inline']['rows'])


def test_bad_equality_survives_a_correct_last_answer_and_repeated_check():
    for value in (walkthrough(GIVEN+'，'+BAD,[MANY]),walkthrough(BAD,[GIVEN]),
                  walkthrough('展开步骤',[GIVEN,BAD])):
        assert value['issue'] and '回代有误' in value['title']
        proposal=value['equationTrial']
        assert proposal['matches']==[True,True] and proposal['unique']
        assert proposal['inline']['state']=='equality'
        assert proposal['inline']['rows']==[
            {'formula':'x=1','calculation':'1=1','equal':True},
            {'formula':'y=x + 2=2','calculation':r'2\ne 3\ne 2','equal':False},
        ]
        assert '第 2 个式子' in value['reason'] and '第 1 个等号' in value['reason']
        assert value['system']['entries']==['1','2']
    fixed=walkthrough('我算 x=1，y=x+1=2 对吗？',[GIVEN,BAD])
    assert not fixed.get('issue') and fixed['equationTrial']['inline']['state']=='consistent'


def test_deduction_gap_is_not_a_numeric_mistake():
    proposal=walkthrough(GAP,[MANY])
    assert proposal['issue'] and '推论缺条件' in proposal['title']
    p=proposal['equationTrial']
    assert p['matches']==[True,True] and not p['unique']
    assert p['inline']['index']==2 and p['inline']['state']=='deduction'
    assert all(r['equal'] for r in p['inline']['rows'])
    claim=walkthrough('取y=1，故z=2-y，x=1 是唯一解吗？',[MANY])
    assert claim['issue'] and '唯一解' in claim['reason']
    assert claim['equationTrial']['inline']['state']=='consistent'


def test_longer_chain_never_skips_a_wrong_intermediate_number():
    check=walkthrough('我算 x=1，y=x+1=3=2 对吗',[GIVEN])
    assert check['issue'] and '第 2 个等号' in check['reason']
    assert check['equationTrial']['inline']['rows'][1]['calculation']==r'2=2\ne 3\ne 2'


def test_checks_both_original_and_equality_when_only_one_or_neither_is_true():
    for text,fail,state in [('我算 x=2，y=3-x 对吗？',[True,False],'consistent'),
                            ('我算 x=2，y=x+1=1 对吗？',[True,False],'equality')]:
        data=walkthrough(text,[GIVEN])
        assert data['issue'] and data['equationTrial']['matches']==fail
        assert data['equationTrial']['inline']['state']==state
        assert '第 2 行' in data['reason']


@pytest.mark.parametrize('s',[
    'x=3-y，y=3-x 对吗','我算 x=3-y 对吗','我算 x=y，y=x，x=1 对吗',
    '我算 x=1，y=x+2=3=2=1 对吗','我算 x₁=1,x₂=3-x₁ 对吗',
    '我算 x=1，y=x*z 对吗','我算 x=1，y=x*x+1 对吗',
    '我算 x=1，y=1/0 对吗','我算 x=1，故y=2，必可逆 对吗',
    '若 x=1，故 y=2 对吗','我的解 x=1，y=2 或 y=3-x 对吗',
    '我算 x=1，y=x+1 对吗，帮我改成唯一解','x+2y=5，x-y=-1 对吗',
    'x=1，y=2，故 1=2 对吗','x=1⇒y=1，对吗？所以无解',
])
def test_ambiguous_or_unresolved_input_does_not_receive_a_verdict(s):
    assert walkthrough(s,[GIVEN])=={'kind':'unsupported'}


@pytest.mark.parametrize('attempt,base,where',[(BAD,GIVEN,'第 2 个式子'),(GAP,MANY,'第 2 个式子')])
def test_hints_and_ai_see_only_their_respective_evidence(attempt,base,where):
    hint=free_hint(attempt,[base])
    assert hint['kind']=='hint' and where in str(hint) and '=' not in str(hint)
    data=calculation(attempt,[base]).reference()['方程组代回']
    assert data['回代核对']['state'] in ('equality','deduction') and all(data['逐行成立'])
    for statement in ('你的推导完全正确。','这段回代过程没有问题。','这组值不满足原方程组。'):
        result=review_reply(attempt,[base],statement)
        assert result['correction'] and where in result['correction']
    for statement in ('这组数值正确，但还要核对回代。','你的推导完全正确吗？','如果推导成立，数值也要验证。','你的解法错误。'):
        assert review_reply(attempt,[base],statement)['correction'] is None


def test_no_extra_review_in_simple_verification_or_changed_context():
    assert 'inline' not in walkthrough('x=1,y=2 对吗',[GIVEN])['equationTrial']
    assert walkthrough(BAD,[])=={'kind':'unsupported'}
    assert walkthrough(BAD,[GIVEN,'换题'])=={'kind':'unsupported'}
    assert not walkthrough(GIVEN+'，我先消元得 y=2，再代入得 x=3-y 对吗？',[MANY])['carried']
