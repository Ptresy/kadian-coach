"""A proposed solution can be checked without inventing the elimination steps."""

import pytest

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_review import review_reply
from coach.tutor_walkthrough import walkthrough

UNIQUE='x+y=3，2x+3y=8'
MULTIPLE='x+y=3，2x+2y=6'
ASK='我算 x=1，y=2，对吗？'
NUMBERS='x₁+x₂+x₃=3，x₂+x₃=2'


@pytest.mark.parametrize('given,answer',[
    (UNIQUE,ASK),
    (UNIQUE,'x=1，y=2 对不对？'),
    (UNIQUE,'我解得 y=2，x=1，是否正确？'),
    (UNIQUE,'帮我核对一下 (1,2)'),
    (UNIQUE,'验证 (1,2)ᵀ 是否满足方程组'),
    (UNIQUE,'(x,y)=(1,2) 是这个方程组的解吗？'),
    (UNIQUE,'(y,x)=(2,1) 对吗'),
    (UNIQUE,'我的解 x=(1,2) 对吗？'),
    (UNIQUE,'它的解是 (1，2) 吗？'),
    (UNIQUE,'x=(1,2)，代回对吗？'),
    (UNIQUE,'x=1 y=2 是唯一解吗？'),
    (UNIQUE,'我算的唯一解是 (1,2)，对吗？'),
    ('x=3-y，3y=8-2x','请检查 x=1; y=2'),
    ('A=[1 1;2 3]，b=(3,8)','我的解 x=(1,2) 对吗'),
    ('2x+y=2，x-y=-1/2',r'我算得 x=\frac{1}{2}, y=1，对吗'),
    ('x+y+z=6, y+z=5, z=3','(x,y,z)=(1,2,3) 是一组解吗？'),
    ('x₁+x₂=3,x₁-x₂=-1','x_{2}=2,x_1=1，正确吗？'),
])
def test_followup_checks_concrete_coordinates_from_the_question(given, answer):
    data=walkthrough(answer,[given])
    assert data['kind']=='math' and data['carried'] and not data.get('issue')
    evidence=data['equationTrial']
    assert all(evidence['matches']) and evidence['unique'] is True
    assert '唯一解' in data['title'] and len(data['details'])==len(evidence['matches'])
    assert 'x=' in evidence['values'] or 'x_1=' in evidence['values']
    assert 'x=1' in evidence['values'] or 'x_1=1' in evidence['values'] or 'frac' in evidence['values']


@pytest.mark.parametrize('question',[
    UNIQUE+'，'+ASK,
    '解方程组 '+UNIQUE+'\n我的解是 (1,2)，对吗？',
    UNIQUE+'，请检查 y=2，x=1',
    UNIQUE+'；x=1，y=2 对吗？',
    UNIQUE+'\ny=2,x=1 正确吗？',
    UNIQUE+'，(x,y)=(1,2) 对吗？',
    r'\begin{cases}x+y&=3\\2x+3y&=8\end{cases}，我算 (x,y)=(1,2)，是否正确？',
    'A=[1 1;2 3]，b=(3,8)，我的解 x=(1,2) 对吗？',
])
def test_inline_supersedes_history(question):
    data=walkthrough(question,[MULTIPLE,'换题'])
    assert data['title']=='这组值是唯一解' and not data['carried']
    assert data['equationTrial']['matches']==[True,True]


def test_locate_one_wrong_row_and_show_all_rows():
    given=UNIQUE+'，y-x=1'
    answer='x=2，y=1 对吗？'
    bad=walkthrough(answer,[given])
    assert bad['issue'] and '第 2' in bad['title'] and '7' in bad['reason'] and '8' in bad['reason']
    assert bad['equationTrial']['matches']==[True,False,False]
    assert bad['equationTrial']['unique'] is None
    assert len(bad['details'])==3 and r'\ne 8' in bad['details'][1]['action']
    assert '无解' not in bad['reason'] and '唯一' not in bad['reason']
    fixed=walkthrough(ASK,[given,answer])
    assert fixed['equationTrial']['matches']==[True]*3
    assert walkthrough('展开步骤',[given,answer,ASK])['equationTrial']==fixed['equationTrial']


def test_distinguish_a_particular_point_from_an_entire_family():
    for given,text in [(MULTIPLE,ASK),(NUMBERS,'取 x₃=0，x₁=1，x₂=2 正确吗？')]:
        one=walkthrough(text,[given])
        assert '一组解' in one['title'] and not one.get('issue')
        assert one['equationTrial']['unique'] is False and '无穷多' in one['reason']
    for claim in ('唯一解','通解','全部解'):
        data=walkthrough('x=1,y=2 是'+claim+'吗？',[MULTIPLE])
        assert data['issue'] and all(data['equationTrial']['matches']) and claim in data['reason']
    assert not walkthrough('x=1,y=2 是唯一解吗？',[UNIQUE]).get('issue')


@pytest.mark.parametrize('question,history',[
    (ASK,[]), (ASK,[UNIQUE,'换题']), (ASK,['A=[1 0;0 2]']), (ASK,['u=(1,2),v=(3,4)']),
    ('x=1，是通解吗',[UNIQUE]), ('x=1,x=2，对吗',[UNIQUE]), ('x=1,z=2 对吗？',[UNIQUE]),
    ('x₁=1,y=2 对吗',[UNIQUE]), ('(y,z)=(1,2)对吗',[UNIQUE]),
    ('x=1/0,y=2 对吗',[UNIQUE]), ('x=1 2,y=2 对吗',[UNIQUE]),
    ('如果x=1,y=2，对吗',[UNIQUE]), ('x=1,y=2，对吗，顺便算秩',[UNIQUE]),
    ('x=t,y=3-t，正确吗',[MULTIPLE]), ('x=1,y=2，只给一点提示',[UNIQUE]),
    ('(1,2,3)对吗',[UNIQUE]), ('(1,2) 是特征向量吗？',[UNIQUE]),
    ('解是(1,2)或(2,1)吗？',[UNIQUE]), ('x=1，y=2，z=3，w=4，正确吗',[UNIQUE]),
    ('x=1,y=2,x=3 对吗',[UNIQUE]), ('(1,2) 对吗',['求 A=[2 1;0 1] 的特征值']),
    ('x=[[1,2]] 对吗',[UNIQUE]), ('x=[1;2]ᵀ 对吗',[UNIQUE]),
    ('x=1,y=2,x=1,y=2 对吗',[]),
    ('x=1,y=2 对吗',['x+y=3，2x+3y=8，另有隐含条件']),
])
def test_no_guess_on_partial_ambiguous_or_different_question(question,history):
    assert walkthrough(question,history)=={'kind':'unsupported'}


def test_regular_equations_and_other_checks_do_not_change():
    assert read_task('x=1,y=2',[UNIQUE]).operation=='system'
    assert read_task('求解 '+UNIQUE).operation=='system'
    assert read_task('x=(1,2) 对吗？',['A=[1 1;2 3]，b=(3,8)']).operation=='check_x'
    assert read_task('x=(1,2) 是 Ax=b 的解吗？',['A=[1 1;2 3]，b=(3,8)']).operation=='check_exact'


def test_review_requires_a_direct_contradiction():
    for sys,q,reply in [
        (UNIQUE,ASK,'你给出的解不成立。'), (MULTIPLE,ASK,'这是唯一解。'),
        (UNIQUE,'x=2,y=1 对吗','你给出的解是正确的。'),
        (UNIQUE,ASK,'该方程组无解。'),
    ]:
        review=review_reply(q,[sys],reply)
        assert review['correction'] and review['reason'] in review['correction']
        work=calculation(q,[sys])
        assert work.reference()['方程组代回']['逐行成立']==work.equation_trial['matches']
    for text in ('你给出的解是正确的。','若第二个方程不成立，就需要重算。','这是不是唯一解？','另一个方程组无解。',
                 '你给出的解不成立吗','方程组无解的判断不对。','原方程组无解时才可以改求最小二乘解。'):
        assert review_reply(ASK,[UNIQUE],text)['correction'] is None
    assert review_reply('x=1,y=2 是通解吗',[MULTIPLE],'你给出的答案不正确。')['correction'] is None
    assert review_reply(ASK,[MULTIPLE],'这是唯一解吗')['correction'] is None
