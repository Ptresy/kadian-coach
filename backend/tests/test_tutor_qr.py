"""Check identities, not one library's choice of signs or a hard-coded basis."""
from random import Random

import pytest
import sympy as sp

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_qr import factor, _entry
from coach.tutor_walkthrough import walkthrough

A='A=[1 0;1 1;1 2]'
B='B=[1 2 0;1 2 1;0 0 1]'


@pytest.mark.parametrize('query,operation', [
    ('求QR分解','qr'),('求 QR 分解','qr'),('求A的qr分解','qr'),
    ('请给出A的紧凑QR分解','qr'),('对A进行 QR 分解','qr'),('求经济型QR分解','qr'),
    ('施密特正交化','orthogonalize'),('对A的列向量做施密特正交化','orthogonalize'),
    ('对其列向量施密特正交化','orthogonalize'),('求正交基','orthogonalize'),
    ('求列空间的一组正交基','orthogonalize'),('Gram-Schmidt正交化','orthogonalize'),
    ('给出列空间的一组标准正交基','orthonormal'),('求单位正交基','orthonormal'),
    ('求标准正交化','orthonormal'),('给出A的规范正交基','orthonormal'),
])
def test_preserve_original_columns_and_answer_only_the_question(query,operation):
    for text,previous in [(A+'，'+query,[]),(query,[A])]:
        result=calculation(text,previous)
        assert result and result.operation==operation and result.carried==bool(previous)
        assert result.source==walkthrough(A)['source']
        assert result.qr['rank']==2 and not result.qr['skipped']
        assert result.qr['columns']==[{'start':0,'direction':1},{'start':2,'direction':2}]
        assert result.reference()['正交化复算']['秩']==2
        assert '步骤说明' in result.reference()
        panel=walkthrough(text,previous)
        assert panel['qr']==result.qr and len(panel['details'])==7
        assert 'w_2=a_2-u_1=(-1,0,1)' in panel['details'][3]['action']
        assert r'\frac{3}{3}=1' in panel['details'][2]['action']
        symbols=[s[0] for s in result.qr['factors']]
        assert symbols=={'qr':['Q','R'],'orthonormal':['Q'],'orthogonalize':['U']}[operation]
        if operation=='qr':
            assert result.qr['factors'][1]==r'R=\begin{pmatrix}\sqrt{3}&\sqrt{3}\\0&\sqrt{2}\end{pmatrix}'


def test_independent_column_after_zero_or_dependent_column_is_not_lost():
    for raw,skip in [(B,[2]), ('[0 1 2 1;0 2 4 0;0 0 0 1]',[1,3]),
                     ('[1 2 3 4;2 4 1 8]',[2,4])]:
        result=walkthrough(raw+'，求QR分解')
        assert result['qr']['rank']==2 and result['qr']['skipped']==skip
        assert '保留所有原列' in result['reason']
        for i,entry in enumerate(result['qr']['columns'],1):
            assert (entry['direction']==0)==(i in skip)
            pos=entry['start']
            assert '第 '+str(i)+' 列' in result['details'][pos]['caption']
        assert '不能除以零' in str(result['details'])
        assert result['details'][-1]['action'].endswith('QR='+result['source'][0])


def test_zero_space_has_an_empty_basis_and_no_unit_vector():
    result=walkthrough('求 [0 0 0;0 0 0] 的 QR 分解')
    assert result['qr']['rank']==0 and not result['qr']['factors']
    assert result['qr']['skipped']==[1,2,3]
    assert '2 行 0 列' in result['reason'] and '0 行 3 列' in result['reason']
    assert r'\varnothing' in result['answer']
    assert len(result['details'])==3 and 'sqrt' not in str(result)


def test_projection_coefficients_use_the_actual_norm_squared_and_keep_signs():
    f=factor(sp.Matrix([[2,-2],[2,0],[0,2]]))
    assert f.u==sp.Matrix([[1,-1],[1,1],[0,2]])
    assert f.squares==(2,6)
    assert f.products==sp.Matrix([[4,-2],[0,6]])
    guide=walkthrough('[2 -2;2 0;0 2]，施密特正交化')
    assert 'w_2=a_2+u_1' in str(guide['details'])
    assert _entry(sp.Rational(-3,2),sp.Integer(7))==r'-\frac{3}{2\sqrt{7}}'
    assert _entry(sp.Rational(-3,2),sp.Integer(4))==r'- \frac{3}{4}'


def test_r_after_qr_is_a_matrix_not_the_rank():
    prev=[B,'求 QR 分解']
    qr=walkthrough(prev[-1],prev[:-1])
    for q,k in [('求Q',0),('R 呢？',1),('请给出 R 矩阵',1),('Q 怎么算？',0)]:
        answer=walkthrough(q,prev)
        assert answer['qr']['factors']==[qr['qr']['factors'][k]]
        assert answer['source'].startswith('B=') and answer['carried']
    assert walkthrough('求 R',prev+['求 Q'])['qr']['factors']==[qr['qr']['factors'][1]]
    assert read_task('再求原矩阵的秩',prev).operation=='rank'
    assert calculation('那么它的正交基呢',prev).operation=='orthogonalize'
    assert calculation('求 QR 分解',[A,'求B的逆']) is None
    assert calculation('求 QR 分解',[A,'换个话题']) is None
    assert calculation('求R') is None


@pytest.mark.parametrize('bad',[
    A+'，求行向量正交化',A+'，求正交对角化',A+'，求 A 的 QR 分解并求特征值',
    A+'，求逆和正交基',A+'，只需提示 QR 分解',A+'，证明正交化',
    A+'，求B的标准正交基',A+'，用另一种内积正交化',A+'，求完整QR分解',
    '求[1 0;1]的 QR 分解','求[0 1/0;0 1]的QR分解','求[1 a;0 1]的 QR 分解',
    '求[1 2 3 4 5]的QR分解','求[1 2;2 3]和[2 3;1 1]的 QR 分解',
    '假设A=[1 2;0 1]，求施密特正交化','[1 2;0 1] 的 QR 分解，Q=[1 0;0 1] 对吗',
])
def test_malformed_or_different_tasks_are_not_silently_rewritten(bad):
    assert walkthrough(bad)['kind']=='unsupported'


@pytest.mark.parametrize('rows',range(1,5))
@pytest.mark.parametrize('cols',range(1,5))
def test_rank_projection_and_reconstruction_against_exact_rational_inputs(rows,cols):
    r=Random(1000*rows+cols)
    for k in range(8):
        a=sp.Matrix(rows,cols,lambda i,j:sp.Rational(r.randint(-6,6),r.randint(1,7)))
        if k%3==0 and cols>1:
            a[:,1]=a[:,0]*(k-3)
        if k%4==0:
            a[:,0]=sp.zeros(rows,1)
        f=factor(a)
        rank=a.rank()
        assert tuple(a.rref()[1])==f.pivots and f.u.shape==(rows,rank)
        diag=sp.diag(*f.squares)
        assert f.u.T*f.u==diag and f.products==f.u.T*a
        if rank:
            inv=sp.diag(*(1/sp.sqrt(v) for v in f.squares))
            q,upper=f.u*inv,inv*f.products
            assert q.T*q==sp.eye(rank)
            assert q*upper==a and upper.shape==(rank,cols)
            assert all(upper[i,j]==0 for i in range(rank) for j in range(i))
        for j,v in enumerate(f.residuals):
            if j not in f.pivots:
                assert v==sp.zeros(rows,1)
            else:
                assert a[:,:j].T*v==sp.zeros(j,1)
                assert v.dot(f.u[:,f.pivots.index(j)])>0


def test_wider_answer_uses_explicit_scales_in_the_chat_note():
    work=calculation('求 [1 2 3;4 5 6;7 8 10] 的 QR 分解')
    assert work and len(work.note()['detail'])<=360
    assert 'D=' in work.answer and 'R=Q^TA' in work.answer
    assert len(work.qr['factors'])==2 and all('pmatrix' in m for m in work.qr['factors'])
