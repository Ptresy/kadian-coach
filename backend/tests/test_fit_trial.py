"""Check a student's specific point without changing the problem or silently solving a different one."""
from random import Random

import pytest
import sympy as sp

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough

DATA = 'A=[1 0;1 1;1 2],b=(1,2,4)'
X = '(5/6,3/2)'
P = '(5/6,7/3,23/6)'
R = '(1/6,-1/3,1/6)'
OTHER = '(-1/6,1/3,-1/6)'


@pytest.mark.parametrize('prompt,op', [
    ('x='+X+'是最小二乘解吗？','check_fit'),
    ('我的 x='+X+' 对吗','check_x'),
    ('检查 x='+X, 'check_x'),
    ('验算最小二乘解 x='+X, 'check_fit'),
    ('x̂='+X+'ᵀ 对不对？','check_fit'),
    (r'\hat{x}=\begin{bmatrix}\frac{5}{6}\\\frac{3}{2}\end{bmatrix}是否正确？','check_fit'),
    ('我算出最小二乘解是'+X+'，对吗？','check_fit'),
    ('最小二乘解是'+X+'吗？','check_fit'),
    ('判断 '+X+' 是否为最小二乘解','check_fit'),
    ('x = [5/6;3/2] 是 Ax=b 的最小二乘解吗','check_fit'),
    ('p='+P+'是投影吗？','check_projection'),
    ('投影向量p='+P+'对吗','check_projection'),
    ('p='+P+' 是 b 在 A 的列空间上的正交投影吗？','check_projection'),
    ('我算的投影是'+P+'，对不对','check_projection'),
    ('检验投影 p = '+P,'check_projection'),
    ('r='+R+'是最小二乘残差吗？','check_residual'),
    ('我算的残差 r=b-Ax='+R+' 对吗？','check_residual'),
    ('r=b−p='+R+'，对不对？','check_residual'),
    ('残差r=Ax-b='+OTHER+'对吗','check_residual'),
    ('残差向量是'+R+'吗？','check_residual'),
    ('验算我的残差 r = '+R,'check_residual'),
])
def test_direct_and_contiguous_follow_up(prompt, op):
    for question, history in [(DATA+'，'+prompt, []), (prompt+'，'+DATA, []),
                              (prompt, [DATA+'，求最小二乘解','那投影呢？'])]:
        work = calculation(question, history)
        assert work and work.operation == op and not work.issue, (question, work)
        assert work.carried == bool(history)
        assert work.reference()['最小二乘核对']['请求'] == op
        board = walkthrough(question, history)
        assert board['kind']=='math' and len(board['details']) >= 2
        assert board['fit']['input'] == DATA.replace('],b', ']，b')
        assert not board['frames'] and board['split']==0


@pytest.mark.parametrize('text', [
    '最小二乘解只有(1,0)吗？','请证明x=(1,2)是唯一最小二乘解','不要判断x=(1,2)对吗',
    'x=(1,2)是加权最小二乘解吗','x=(1,2)是最小范数解吗','x=(1,2)是非负最小二乘解吗',
    '若x=(1,2)对吗','x=(1,2)对吗，顺便算秩','x=(1,2)或(2,1)是最小二乘解吗',
    'p=(1,2,4)是x的投影吗','p=(1,2,4)是残差吗','r=(1,2,4)是投影吗',
    'r=(1,2,4)是方程的解吗','p=(1,2,4)是行空间投影吗','r=(1,2,4)是别的点的残差吗',
    'x=(1,2,3)是最小二乘解吗','p=(1,2)是投影吗','r=(1,2)是残差吗',
    'x=[[5/6,3/2]]对吗','x=[5/6;3/2]ᵀ对吗','x=[1 2;3 4]对吗','x=(1,,2)对吗',
    'x=(1/0,1)对吗','x=(1/2t,3/2)对吗','x=(10001,3/2)对吗','x=(1,2','x=()对吗',
    'c=(1,2)对吗', 'x=(5/6,3/2)', '我的答案是(5/6,3/2)对吗', 'x=(5/6,3/2)ᵀᵀ对吗',
    'p=(1,2,4),x=(5/6,3/2)对吗', 'x=(1,2)是最小二乘解吗，b=(1,2,4)',
])
def test_unrecognized_goals_and_extra_conditions_never_get_a_verdict(text):
    assert not calculation(DATA+'，'+text)
    assert not calculation(text, [DATA+'，求最小二乘解'])


def test_exact_and_least_squares_are_different_questions():
    work = calculation(DATA+'，我的x='+X+'对吗？')
    assert '不是精确解' in work.title and '最小二乘' in work.title and not work.issue
    wrong = calculation(DATA+'，最小二乘解是(1,0)吗？')
    assert wrong.issue and '第 1 列' in wrong.reason
    assert '5/6' not in wrong.reason and r'\frac{5}{6}' not in wrong.answer
    actual = calculation('A=[1 0;1 1;1 2],b=(1,2,3)，x=(1,1)对吗')
    assert '精确解' in actual.title and '最小二乘' in actual.title and not actual.issue


@pytest.mark.parametrize('phrase', [
    'x='+X+'是精确解吗？', 'x='+X+'是原方程组的解吗？', '原方程的精确解是'+X+'吗',
    '判断x='+X+'是否为Ax=b的解', X+'是否满足 Ax=b？', 'x='+X+'满足Ax=b吗？',
])
def test_explicit_exact_question_does_not_accept_a_fitted_point(phrase):
    for q, past in [(DATA+'，'+phrase, []), (phrase, [DATA+'求最小二乘解'])]:
        work = calculation(q,past)
        assert work and work.operation == 'check_exact' and work.issue
        assert '第 1 行' in work.reason and '最小二乘条件' in work.reason
        assert r'\ne' in work.answer
        assert walkthrough(q,past)['vector']['fit']=='check_exact'
    other=calculation('A=[1 0;1 1;1 2],b=(1,2,4)，x=(1,1)是原方程的解吗')
    assert other.issue and '第 3 行' in other.reason
    assert not calculation('A=[1 0;1 1;1 2],b=(1,2,3)，x=(1,1)是原方程的解吗').issue


@pytest.mark.parametrize('entry', [
    r'x=(\frac56,\frac32)^\top 是最小二乘解吗？', r'\hat x=(5/6,3/2) 对吗？',
    'x=[5/6,3/2]^T是最小二乘解吗？', 'x=（５／６，３／２）ᵀ是最小二乘解吗？',
])
def test_phone_and_typeset_forms(entry):
    assert not calculation(DATA+'，'+entry).issue


def test_trial_vector_fields_match_the_request_and_have_no_prefilled_solution():
    raw = walkthrough(DATA)
    assert len(raw['source'])==2 and 'answer' not in raw
    for goal, symbol, length in [('最小二乘解','x',2), ('投影','p',3), ('残差','r',3)]:
        v = walkthrough(DATA+'求'+goal)['vector']
        assert v['order']==length and v['entries']==[] and v['symbol']==symbol
        assert v['matrix']==raw['input']
    wrong=walkthrough(DATA+'，r=Ax-b='+R+'对吗？')
    assert wrong['vector']['direction']==-1
    assert wrong['vector']['entries']==['1/6','-1/3','1/6']
    assert '你写的方向' in wrong['details'][0]['caption']
    assert len(wrong['details'])>=4


def test_compare_candidate_checks_to_independent_augmented_ranks_and_normal_equations():
    rng = Random(1424)
    for _ in range(45):
        m,n = rng.randint(1,4),rng.randint(1,4)
        draw = lambda: rng.randint(-2,2)
        a = sp.Matrix(m,n,[draw() for _ in range(m*n)])
        b = sp.Matrix([draw() for _ in range(m)])
        x = sp.Matrix([draw() for _ in range(n)])
        v = sp.Matrix([draw() for _ in range(m)])
        data = 'A='+str(a.tolist())+',b='+str(b.tolist())+'，'
        for text, valid in (
            ('x='+str(x.tolist())+'是原方程的解吗',a*x==b),
            ('x='+str(x.tolist())+'是最小二乘解吗',a.T*a*x==a.T*b),
            ('p='+str(v.tolist())+'是投影吗',a.row_join(v).rank()==a.rank() and a.T*v==a.T*b),
            ('r=b-Ax='+str(v.tolist())+'对吗',a.row_join(b-v).rank()==a.rank() and not any(a.T*v)),
        ):
            answer = calculation(data+text)
            assert answer and answer.issue != valid, (data,text,valid)


def test_membership_and_orthogonality_are_both_necessary():
    outside = calculation(DATA+'，p=(1,2,4)是投影吗？')
    assert outside.issue and '不在' in outside.reason and '列空间' in outside.reason
    inside = calculation(DATA+'，p=(1,2,3)是投影吗？')
    assert inside.issue and '第 1 列' in inside.reason
    mistaken = calculation(DATA+'，r=(0,0,0)是残差吗？')
    assert mistaken.issue and '列空间' in mistaken.reason
    other = calculation(DATA+'，r='+OTHER+'是残差吗？')
    assert '反向' in other.title and 'Ax−b' in other.reason and not other.issue
    specified = calculation(DATA+'，r=b-Ax='+OTHER+'是残差吗？')
    assert specified.issue and '方向' in specified.reason
    explicit = calculation(DATA+'，r=Ax-b='+R+'对吗？')
    assert explicit.issue and '方向' in explicit.reason


@pytest.mark.parametrize('a,b,x', [
    ('[1 2;2 4]', '(1,0)', '(1/5,0)'),
    ('[1 2;2 4]', '(1,0)', '(-9/5,1)'),
    ('[0 0;0 0]', '(1,2)', '(2,3)'),
    ('[1 2 3;0 1 0]', '(3,1)', '(-2,1,1)'),
])
def test_rank_deficient_coefficients_are_not_required_to_be_minimum_norm(a,b,x):
    w = calculation('A='+a+',b='+b+',x='+x+'是最小二乘解吗？')
    assert w and not w.issue and '不唯一' in w.reason


def test_chain_uses_only_original_data_and_forgets_old_trial_on_new_goal():
    history = [DATA+'求最小二乘解', '那x=[1;2]呢？']
    assert calculation(history[-1], history[:-1]).issue
    corrected = '我的x='+X+'对吗？'
    assert not calculation(corrected,history).issue
    prior = history+[corrected]
    assert calculation('再算一遍',prior).operation=='check_x'
    assert read_task('那投影呢',prior).trial == ()
    assert calculation('投影呢',prior).operation=='column_projection'
    assert not calculation(corrected,prior+['换话题'])
    assert not calculation(corrected,['A=[1 0;0 1]'])
    # An ordinary system now accepts a point, without borrowing the fit
    # target, A or b. An explicit least-squares trial still needs the pair.
    system = ['x+y=1,x-y=0']
    checked = calculation(corrected,system)
    assert checked.operation=='check_system' and checked.issue
    assert checked.equation_trial['matches']==[False,False]
    assert not calculation('我的最小二乘解x='+X+'对吗？',system)
    assert not calculation(corrected,[DATA,'A=[0 0;0 0]'])
    assert not calculation(corrected,['A=[1 2;2 4],B=[1;0],求AB'])
    assert not calculation(corrected,history*3+['换一道题'])
