"""Regression for a correct minimizer accompanied by a wrong Aᵀb."""
import json
from fractions import Fraction
from random import Random

import pytest

from coach import cloud_review
from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.normal_review import Normal
from coach.process_coach import explain
from coach.step_analysis import analyze, prepare, verified_condition
from coach.tutor_math import calculation
from coach.tutor_review import review_reply, reviewed_steps

QUESTION = 'A=[1 0;1 1;1 2]，b=(1,2,4)'
MODEL_CASE = ('A=[[1,0],[1,1],[1,2]]，AᵀA=[[3,3],[3,5]]，Aᵀb=(7,12)ᵀ；'
              '解得 x=(5/6,3/2)ᵀ。投影 p=Ax=(5/6,7/3,23/6)ᵀ，残差 r=b−p=(1/6,−1/3,1/6)ᵀ。')
PROOF = Normal.build([[1,0],[1,1],[1,2]],[1,2,4])


@pytest.mark.parametrize('text,name,detail', [
    (MODEL_CASE,'Aᵀb','0×1 + 1×2 + 2×4 = 10'),
    ('Aᵀb=(7,12)ᵀ','Aᵀb','第 2 项'),
    ('Aᵀ b = [7;12]。','Aᵀb','(7,10)ᵀ'),
    ('A^Tb=[[7],[12]]','Aᵀb','(7,10)ᵀ'),
    ('A.T*b=（7，12）ᵀ','Aᵀb','(7,10)ᵀ'),
    (r'\(A^{\top}b=\begin{pmatrix}7\\[2pt]12\end{pmatrix}\)','Aᵀb','(7,10)ᵀ'),
    (r'$A^{\mathsf{T}}b=\begin{bmatrix}7\\12\end{bmatrix}$','Aᵀb','第 2 项'),
    (r'$A^\top b=\begin{bmatrix}7\\\frac{35}{3}\end{bmatrix}$','Aᵀb','第 2 项'),
    (r'\[A^{\mathrm{T}}b=(8,10)^{T}\]','Aᵀb','第 1 项'),
    ('AᵀA=[[3,3],[3,4]]','AᵀA','第 2 行第 2 列'),
    (r'\[A^\top A=\begin{pmatrix}3&3\\3&9\end{pmatrix}\]','AᵀA','第 2 行第 2 列'),
    ('AᵀA=[3 1;3 5]。','AᵀA','第 1 行第 2 列'),
    ('Aᵀb=(7,10,0)ᵀ','Aᵀb','形状'),
    ('a₂ᵀb=12。','Aᵀb','第 2 项'),
    ('a_1·b=8。','Aᵀb','第 1 项'),
    (r'$a_{2}^Ta_{2}=4$','AᵀA','第 2 行第 2 列'),
    ('a₁ᵀa₂=2。','AᵀA','第 1 行第 2 列'),
    ('A=[[1,0],[1,1],[2,2]]。','A','第 3 行第 1 列'),
    ('b=(1,2,5)','b','第 3 个分量'),
])
def test_wrong_literals_pinpoint_the_first_cell_in_course_and_free_chat(text, name, detail):
    bad=PROOF.mismatch(text)
    assert bad and bad[0]==name and detail in bad[1], (text,bad)
    for action in ('求最小二乘解','求正规方程','我的x=(5/6,3/2)对吗'):
        result=review_reply(action,[QUESTION],text)
        assert result['scope']==('normal' if '正规' in action else 'fit')
        fix=result['correction']
        assert fix and detail in fix and result['answer'] in fix and len(fix)<=2400


@pytest.mark.parametrize('text', [
    MODEL_CASE.replace('7,12','7,10'), 'Aᵀb=(7,10)。','Aᵀb=[7;10]。','AᵀA=[3 3;3 5]',
    'Aᵀb=(14/2,30/3)ᵀ',r'$A^{T}A=\begin{bmatrix}3&3\\3&5\end{bmatrix}$',
    r'$A^\top b=(\frac{21}{3},\frac{30}{3})^\top$',
    'a₁ᵀb=7，a₂ᵀb=10。','a₂ᵀa₂=5。','a₂ᵀb=0×1+1×2+2×4=10。',
    '如果 Aᵀb=(7,12)ᵀ，解还一样吗？','不要误写成 Aᵀb=(7,12)ᵀ。',
    'Aᵀb=(7,12)ᵀ，这个等式是错的。','不是 Aᵀb=(7,12)。','这个候选 Aᵀb=(7,12)ᵀ，有误。',
    '若换成 b=(0,0,0)，则 Aᵀb=(0,0)。', 'Aᵀb=(7,12)ᵀ−(0,2)ᵀ。',
    'Aᵀb≈(7,12)ᵀ。','Aᵀb=(7,12)/2。','Aᵀb=(7,10,)。','Aᵀb=(1/0,2)。',
    'Aᵀb=(1+2+4,2+8)ᵀ。','Aᵀb=(7,1 2)ᵀ。','AᵀA=[[3],[3,5]]。',
    'xᵀA=(1,2)','BA=(1,2)','Aᵀb=foo(1)','a₃ᵀb=7','a₁ᵀa₄=8',
    'Aᵀb=('+('9'*2320)+',0)','Aᵀb=('*360,
])
def test_valid_hypothetical_or_ambiguous_expressions_remain_unchanged(text):
    assert PROOF.mismatch(text) is None
    assert reviewed_steps(calculation(QUESTION+'，求最小二乘解').reference(),text) is None


@pytest.mark.parametrize('correct', [False,True])
def test_locked_explanation_compares_both_normal_equation_operands(monkeypatch,correct):
    ex=get_exercise('orthogonality-04')
    steps=['3x₁+3x₂=7','2x₂=3','x=(AᵀA)⁻¹Aᵀb=(5/6,3/2)']
    d=explain(ex,diagnose(ex,steps))
    lesson=prepare({**verified_condition(ex,d),'题目':ex['prompt'],'公式':ex['latex'],
                    '已提交的步骤':steps,'规则核验':['verified']*3,'过程类型':d['coach']['process']})
    text=MODEL_CASE.replace('7,12','7,10') if correct else MODEL_CASE
    calls=[]
    def complete(settings,payload):
        calls.append(payload)
        answer=dict(strength='核对系数。',issue='检查正规方程。',explanation=text,next_step='还能怎样代回？')
        return json.dumps({'choices':[{'message':{'content':json.dumps(answer)}}]})
    monkeypatch.setattr(cloud_review, '_completion',complete)
    result=analyze(('x','test'),lesson)
    assert len(calls)==1
    request=json.loads(calls[0]['messages'][-1]['content'])
    assert request['正规方程复算']==PROOF.facts()
    info=result['analysis']
    assert info['finding']=='clear' and info['step']==0 and info['withheld']!=correct
    if correct:
        assert result['feedback']['explanation']==text
    else:
        assert info['operand']=='Aᵀb' and info['withheld_reason']=='numeric_conflict'
        assert '0×1 + 1×2 + 2×4 = 10' in result['feedback']['explanation']
        assert '7,12' not in json.dumps(result,ensure_ascii=False)


def test_one_column_design_matrix_is_not_flattened_into_a_row():
    model = Normal.build([[1],[2],[3]], [4,5,6])
    assert model.mismatch(r'A=\begin{bmatrix}1\\2\\3\end{bmatrix}，Aᵀb=(32)') is None
    assert '第 2 行第 1 列' in model.mismatch(r'A=\begin{pmatrix}1\\3\\3\end{pmatrix}')[1]
    assert '第 1 项' in model.mismatch('如果 Aᵀb=(32)。实算 Aᵀb=[31]。')[1]


def test_each_public_data_set_has_its_own_gram_matrix_and_rhs():
    rng=Random(1429)
    for _ in range(80):
        m,n=rng.randint(2,4),rng.randint(2,4)
        a=[[Fraction(rng.randint(-5,5),rng.randint(1,5)) for _ in range(n)] for _ in range(m)]
        b=[Fraction(rng.randint(-5,5),rng.randint(1,5)) for _ in range(m)]
        expected=[sum(a[k][i]*b[k] for k in range(m)) for i in range(n)]
        normal=Normal.build(a,b)
        assert list(normal.rhs)==expected
        q='Aᵀb=('+','.join(map(str,expected))+')ᵀ'
        assert normal.mismatch(q) is None
        j=rng.randrange(n)
        expected[j]+=1
        assert f'第 {j+1} 项' in normal.mismatch('Aᵀb=('+','.join(map(str,expected))+')ᵀ')[1]
        gram=[[sum(a[k][i]*a[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
        def write():
            return 'AᵀA=['+';'.join(','.join(map(str,row)) for row in gram)+']'
        assert normal.mismatch(write()) is None
        i=rng.randrange(n)
        gram[i][j]+=1
        assert f'第 {i+1} 行第 {j+1} 列' in normal.mismatch(write())[1]
