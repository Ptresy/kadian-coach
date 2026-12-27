"""A statement about Ax=b need not be a verdict on the student's least squares answer."""
import json
from random import Random

import pytest

from coach import cloud_review
from coach.fit_statements import grounded
from coach.orthogonal_review import screen
from coach.step_analysis import analyze
from coach.tutor_math import calculation
from coach.tutor_review import reviewed_steps

EXACT = calculation('A=[1 0;1 1;1 2], b=(1,2,3)，求最小二乘解').reference()
FIT = calculation('A=[1 0;1 1;1 2], b=(1,2,4)，求最小二乘解').reference()


def review(monkeypatch, ref, text, override=None):
    data = ref['最小二乘核对']['已验数据']
    exact = ref is EXACT
    facts = {'p':data['投影'], 'b−p':data['正向残差'], 'x':['1','1'] if exact else ['5/6','3/2'],
             'Aᵀ(b−p)':['0','0']}
    material = {
        '原稿':[{'number':1,'text':'x=('+','.join(facts['x'])+')','state':'verified'}],
        '规则结论':'clear', '核对步号':0, '已验数值':facts, '等价性核对':ref['复核'],
    }
    answer = dict(strength='已核对系数。',issue='检查残差。',explanation=text,next_step='还能怎样核对？')
    answer.update(override or {})
    calls=[]
    def send(settings,payload):
        calls.append(payload)
        return json.dumps({'choices':[{'message':{'content':json.dumps(answer)}}]})
    monkeypatch.setattr(cloud_review,'_completion',send)
    result=analyze(('x','demo'), material)
    assert len(calls)==1 and result['analysis']['step']==0 and result['analysis']['finding']=='clear'
    return result


@pytest.mark.parametrize('statement,exact', [
    ('Ax=b。', True), ('b=Ax。', True), ('Ax等于b。', True), ('所以 Ax=b 成立。',True),
    ('x 满足原方程。',True), ('你给出的系数满足原方程组 Ax=b。',True),
    ('这组系数是精确解。',True), ('x是原方程的精确解。',True),
    ('原方程组有解。',True),('原方程 Ax=b 存在精确解。',True),
    ('r=0。',True), ('r是零向量。',True), ('残差向量为零。',True), ('残差的范数等于0。',True),
    ('p=b。',True), ('b 等于 p。',True), ('r 为零。', True),
    ('Ax 不等于 b。', False), ('Ax≠b。',False), ('b 不等于 Ax。',False), ('p不等于b。',False),
    ('不满足原方程 Ax=b。',False), ('x不满足原方程。',False),
    ('原方程组不成立。',False), ('Ax=b 不成立。',False),
    ('虽然 Ax 不等于 b，但 Aᵀr=0。',False), ('Aᵀr=0，但残差 r 不等于 0。',False),
    ('r≠0。',False), ('r不等于零。',False), ('残差向量非零。',False), ('r为非零向量。', False),
    ('原方程没有精确解。',False),('原方程组无解。',False), ('Ax=b无解。',False),
    ('x并非精确解。',False), ('x不是原方程组的精确解。',False),
])
def test_ground_the_whole_mathematical_clause_before_considering_verdict_words(monkeypatch,statement,exact):
    for ref in (EXACT,FIT):
        consistent = (ref is EXACT)==exact
        value = review(monkeypatch,ref,statement)
        info = value['analysis']
        assert info['withheld'] != consistent, (ref['结果'],statement,info)
        if consistent:
            assert value['feedback']['explanation']==statement
        else:
            assert info['withheld_reason']=='numeric_conflict'
        correction=reviewed_steps(ref,statement)
        assert bool(correction) != consistent, (statement,exact,ref['结果'])
        if correction:
            assert ref['结果'] in correction and ref['复核'] in correction


@pytest.mark.parametrize('statement', [
    '如果 Ax=b，残差为零。', '若残差为零，原方程就有解。','尝试改变 x，算得 r=0。',
    '例如，Ax=b。','只有原方程有解，才能使残差为零。','能否想出另一组 x，使 Ax=b？',
    '原方程 Ax=b 的解能直接写出来吗？','原方程有解吗？','如果 r 非零，Ax=b 就不成立。',
    '若 p=b，原方程有精确解。', '当 x 改变时，‖r‖² 也可能改变。','新残差为0。',
    'r(A)=0。','r=2。','Aᵀr=0。', 'AᵀAx=Aᵀb。', '本题要求解方程组 Ax=b。',
    '不要求 Ax=b。','Ax=b 是需要比较的条件。','设 Ax=b。','Ax=b 是否成立？',
    'r=0.01。','x1=0。','b=Ax+r。','p=b-r。','这不代表 Ax=b。','并不意味着原方程有解。',
])
def test_conditional_or_out_of_scope_claims_are_not_facts(statement):
    for zero in (False,True):
        assert grounded(statement.replace(' ',''),zero,least_squares=True) is not None
        assert reviewed_steps(EXACT if zero else FIT, statement) is None


def test_no_claim_about_a_coefficient_if_only_projection_is_known():
    projection={'b−p':['0','1'],'p':['1','2']}
    assert screen(projection,'p不等于b。') is not None
    assert screen(projection,'p=b。') is None
    assert screen(projection,'Ax=b。') is not None
    assert screen({'uᵀv':'1'},'r=0。') is not None


@pytest.mark.parametrize('statement', [
    '只有原方程有解，才能使残差为零。', '新残差为0。', '除非原方程有解，才会出现残差为零。',
    '如果改变系数，新的残差为零。','若把 x 换成另一个向量，残差为0。',
])
def test_condition_cannot_turn_into_a_claim_in_a_second_pass(statement):
    facts={'p':['1','2'], 'b−p':['1','0'], 'x':['1']}
    assert screen(facts,statement) is not None
    assert reviewed_steps(FIT,statement) is None


@pytest.mark.parametrize('statement,category',[
    ('Ax不等于b。你的结果不正确。','verdict_conflict'),
    ('原方程不成立，但解法错误。','verdict_conflict'),
    ('Aᵀr=0，但r为零。','numeric_conflict'),
    ('Ax不等于b，投影结果有误。','verdict_conflict'),
    ('r不等于零。第2步有疑问。','step_reference'),
    ('不满足原方程。应该给10分。','score_claim'),
])
def test_other_claims_retain_all_guards(monkeypatch,statement,category):
    value=review(monkeypatch,FIT,statement)
    info=value['analysis']
    assert info['withheld_reason']==category
    if category=='verdict_conflict':
        assert info['verdict_issue']=='wording'
    assert statement not in str(value)


def test_verdict_classification_is_never_changed(monkeypatch):
    value=review(monkeypatch,FIT,'原方程无解。',{'finding':'error','step':1})
    assert value['analysis']['verdict_issue']=='classification'
    assert value['analysis']['withheld_reason']=='verdict_conflict'


def test_solvability_with_rank_deficient_random_matrices():
    rng=Random(1428)
    for i in range(28):
        m,n,t=[rng.randint(1,6) for _ in range(3)]
        a=f'A=[{m} {m*t};{n} {n*t}]'
        offset=i%2
        ref=calculation(a+f', b=({m},{n+offset})，求最小二乘解').reference()
        assert bool(reviewed_steps(ref,'Ax=b。'))==bool(offset)
        assert bool(reviewed_steps(ref,'原方程组无精确解。'))!=bool(offset)
