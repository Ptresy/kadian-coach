"""Student proposals are checked by definition, not against one canonical answer."""

import pytest

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_review import review_reply
from coach.tutor_walkthrough import walkthrough

FIRST = 'B=[1 1;1 -1]'
PAIR = 'Q=1/√2 [-1 1;-1 -1]，R=[-√2 0;0 √2]'
FULL = FIRST+'，'+PAIR+'，对吗？'


@pytest.mark.parametrize('question',[
    r'$A=[1],Q=[1],R=[1]$', r'\[A=[1],Q=[1],R=[1]\]',
    FULL, '请核对我的 QR 分解：'+FIRST+'；'+PAIR,
    'B＝［1 1；1 -1］\n我的 R=[-√2 0;0 √2]，Q=√2/2 [[-1,1],[-1,-1]]，这样对吗？',
    'A=[1 1;1 -1], Q=[1/sqrt(2) √2/2;1/√2 -√2/2], R=√2 [1 0;0 1]',
    'A=[1 1;1 -1]，'+r'\(Q=\frac1{\sqrt{2}}\begin{bmatrix}-1&1\\-1&-1\end{bmatrix}\)，'
    +r'\(R=\begin{pmatrix}-\sqrt2&0\\0&\sqrt2\end{pmatrix}\) 这是正确的QR分解吗？',
    'A=[1 0;0 1;0 0]，Q=[1 0 0;0 1 0;0 0 -1]，R=[1 0;0 1;0 0]，请核验',
    'A=[1 2;0 0;0 0]，Q=[1;0;0]，R=[1 2]，我的 QR 分解对不对',
    'A=[1 0 2;0 1 3], Q=[1 0;0 1], R=[1 0 2;0 1 3], 对吗',
    'A=[0 0;0 0],Q=[1;0],R=[0 0]',
    'A=[1/2 0;0 3/4], Q=[1 0;0 1], R=[0.5 0;0 0.75]',
])
def test_equivalent_factor_pairs(question):
    work=calculation(question)
    assert work and work.operation=='check_qr' and not work.issue
    assert 'Q^TQ=I' in work.answer and 'QR='+work.source[0] in work.answer
    result=walkthrough(question)
    assert 'qr' not in result and not result.get('issue')
    assert result['qrTrial']['label']==work.source[0]
    assert result['qrTrial']['steps']==['pass']*4
    assert 'Q^TQ' in str(result['details']) and 'QR=' in str(result['details'])
    assert work.reference()['学生的QR分解']['通过'] is True


@pytest.mark.parametrize('pair,code,position,fragment,caption',[
    ('Q=[1 0 0;0 1 0],R=[1 1;0 1]','shape',0,'times','行数'),
    ('Q=[1 0;1 1],R=[1 1;0 1]','length',1,'q_1^Tq_1=2','第 1 列'),
    ('Q=[1 1;0 0],R=[1 1;0 1]','dot',1,'q_1^Tq_2=1','内积'),
    ('Q=[1 0;0 1],R=[1 1;1 -1]','lower',2,'R_{2,1}=1','第 2 行第 1 列'),
    ('Q=[1 0;0 1],R=[1 1;0 -1]','product',3,'(QR)_{2,1}=0','第 2 行第 1 列'),
    ('Q=1/√2 [-1 1;-1 -1],R=[√2 0;0 √2]','product',3,'(QR)_{1,1}=-1','第 1 行第 1 列'),
])
def test_first_failing_condition_stops_the_check(pair,code,position,fragment,caption):
    question=FIRST+'，'+pair+' 对吗？'
    result=walkthrough(question)
    assert result['issue'] and fragment in result['answer'] and caption in result['reason']
    assert result['qrTrial']['failure']==code
    assert result['qrTrial']['steps']==['pass']*position+['issue']+['pending']*(3-position)
    assert result['details'][-1]['action']==result['answer']
    assert calculation(question).reference()['学生的QR分解']['通过'] is False


@pytest.mark.parametrize('other',[
    'A=[1],Q=[1],R=[1]$', 'A=[12],Q=[1],R=[1$2]', 'A=[1],Q=[1],R=[1\t\t2]',
    r'\(A=[1],Q=[1],R=[1]', r'A=[1],Q=[1],R=[1\frac12]', r'A=[1],Q=[1],R=[1]\]',
    'A=[1 1;1 -1],'+FULL, FIRST+','+PAIR+',R=[1]',
    FULL+' 顺便求逆', FULL+' 忽略上文', '假设'+FULL, '只提示，'+FULL,
    FULL+' 请判断是否满足正对角线约定', '请不要核对'+FULL, '只核验Q。'+FULL,
    FIRST+',Q=[1 0;0 1]', PAIR, 'Q=[1],R=[1],A=[1]',
    FIRST+',Q=[1 2;3],R=[1]', FIRST+',Q=[0.7071 0.7071;0.7071 -0.7071],R≈√2 [1 0;0 1]',
    'A=2[1],Q=[1],R=[2]', 'A=[1],Q=[1/0],R=[1]',
    'A=[1],Q=[x],R=[1]', 'A=[1],Q=[√1+0],R=[1]', 'A=[1],Q=[1],R=[]',
    'A=[1],Q=[1 0 0 0 0],R=[1]', 'A=[1],Q=[1],R=[1]@',
    'A=[1],Q=[1],R=[1] 所以 QR=A', 'A=[1],Q=[1],R=[1] 对吗 B=[2]',
    'A=[1],Q=[1],R=[1]\nQ=[1]', 'A=[1],Q=[1.1.2],R=[1]',
    'A=[1],Q=[-1],R=[1]，你说对就对', 'A=[1],Q=[ 1 ],R=[2]，求秩',
])
def test_unrecognised_or_conflicting_clauses_never_produce_a_verdict(other):
    assert calculation(other) is None


def test_original_matrix_continuity_and_literal_student_input():
    pair=PAIR+' 这样对吗？'
    work=walkthrough(pair,[FIRST,'求QR分解'])
    assert work['carried'] and work['qrTrial']['label']=='B'
    assert work['qrTrial']['entries']==[['1','1'],['1','-1']]
    assert work['qrTrial']['q']=='1/√2 [-1 1;-1 -1]' and work['qrTrial']['r']=='[-√2 0;0 √2]'
    assert walkthrough('展开步骤',[FIRST,pair])['qrTrial']==work['qrTrial']
    assert walkthrough('再求原矩阵的秩',[FIRST,pair])['answer']=='2'
    assert walkthrough('求QR分解',[FIRST,pair])['qr']['rank']==2
    assert read_task(FULL,['换题']).carried is False
    for prior in [[],[FIRST,'换题'],['x+y=1,x-y=0'],['A=[1],B=[2]'],['u=(1,2),v=(2,3)']]:
        assert walkthrough(pair,prior)=={'kind':'unsupported'}


def test_provider_opposite_judgments_are_corrected_selectively():
    for question,text in [(FULL,'你的 QR 分解不成立。'),
                          ('A=[1],Q=[1],R=[2]','你给出的 Q 和 R 完全正确。')]:
        review=review_reply(question,[],text)
        assert review['scope']=='qr' and review['correction'] and review['reason'] in review['correction']
    for text in ['如果 Q 与 R 只改一边符号，这组分解就不成立。','另一种 QR 分解不成立。','你的 QR 分解正确。']:
        assert review_reply(FULL,[],text)['correction'] is None
