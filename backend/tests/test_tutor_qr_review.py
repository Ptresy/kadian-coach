"""QR answer auditing must use identities, not one choice of signs."""
import random

import pytest
import sympy as sp

from coach.qr_numbers import matrix, normalize, scalar, verify
from coach.tutor_math import calculation
from coach.tutor_qr import factor
from coach.tutor_qr_review import factors
from coach.tutor_review import review_reply, reviewed_steps


A='A=[1 1;1 -1]，求 QR 分解'
B='B=[1 2 0;1 2 1;0 0 1]，求 QR 分解'
BASE=sp.Matrix([[1,1],[1,-1]])
VALID='Q=1/√2 [1 1;1 -1]，R=[√2 0;0 √2]。'


@pytest.mark.parametrize('text', [
    '第2列等于第1列，因而没有新方向。',
    '矩阵 B 的第三列需要处理，第二列是第一列。',
    '第 2 列恰好是第 1 列的三倍。',
    '矩阵 B 第 2 列与第 1 列完全相同。',
    '第2列与第1列相同。',
    '第2列不是第1列的2倍。',
    r'\(b_2=b_1\)。', r'$b_{2}=-b_{1}$。', r'\[b_2=\frac{1}{2} b_1\]',
    'b₂=3b₁。','b₂≠2b₁。','b2=b1。后面又写 b2=2b1。',
])
def test_column_dependence_does_not_mean_equality(text):
    response=review_reply('求 QR 分解',[B.split('，')[0]],text)
    assert response['scope']=='qr'
    fix=response['correction']
    assert fix and '第 2 列是第 1 列的 2 倍' in fix and '2b_1' in fix and len(fix)<=2400


@pytest.mark.parametrize('text',[
    '第2列是第1列的两倍。','第2列和第1列线性相关。','第2列不等于第1列。','第2列与第1列不相同。',
    '第1列是第2列的1/2倍。','对于 Q 的第2列等于第1列，这个说法有误。','Q 的第 2 列是第 1 列。',
    '消元后的第 2 列等于第 1 列。','若第2列等于第1列，怎么办？','不要说第2列等于第1列。',
    'b₂=2b₁。','b₂≠b₁。','b₂=b₁+(1,1,0)。','b₂=1/0b₁。','b2=1/00b1。','a2=a1。',
    'a₂=3a₁。','b₂≈b₁。','b₂=b₁/2。','若 b₂=b₁，则有更简单的形式。',
    '第二列是第一列的两倍。','第3列并不等于第2列。','向量 b_3 与 b_2 不垂直。',
])
def test_actual_qualifiers_never_apply_to_a_different_matrix(text):
    assert reviewed_steps(calculation(B).reference(),text) is None


@pytest.mark.parametrize('text',[
    VALID,'Q=1/sqrt(2) [1 1;1 -1],R=[sqrt(2) 0;0 sqrt(2)].',
    'Q=√2/2 [1 -1;1 1]，R=[√2 0;0 -√2]。',
    'Q=1/√2 [-1 1;-1 -1]，R=QᵀA=[-√2 0;0 √2]。',
    'R=[-√2 0;0 -√2]，Q=1/√2 [-1 -1;-1 1]。',
    r'\[Q=\frac{1}{\sqrt{2}}\begin{pmatrix}1&1\\1&-1\end{pmatrix},\quad '
    r'R=\begin{pmatrix}\sqrt{2}&0\\0&\sqrt{2}\end{pmatrix}\]',
    r'\[Q=\begin{bmatrix}\frac1{\sqrt2}&\frac{\sqrt2}{2}\\[2pt]\frac1{\sqrt2}&-\frac1{\sqrt2}\end{bmatrix},'
    r'R=Q^\top A=\begin{bmatrix}\sqrt2&0\\0&\sqrt2\end{bmatrix}\]',
    r'$Q=\frac{1}{2}\sqrt{2} [[1,1],[1,-1]], R=[[√2,0],[0,√2]]$',
])
def test_equivalent_orthonormal_columns_and_paired_sign_changes(text):
    q,r=factors(normalize(text))
    assert q.T*q==sp.eye(2) and q*r==BASE
    assert verify(BASE,q,r).failure==''
    assert not review_reply(A,[],text)['correction']


@pytest.mark.parametrize('text,failure,detail',[
    ('Q=[1 1;1 -1],R=[1 0;0 1]。','length','长度平方'),
    ('Q=1/√2 [1 1;1 1],R=[√2 0;0 √2]。','dot','内积'),
    ('Q=[1 0;0 1],R=[1 1;1 -1]。','lower','主对角线下方'),
    ('Q=1/√2 [-1 1;-1 -1],R=[√2 0;0 √2]。','product','第 1 行第 1 列'),
    ('Q=1/√2 [1 1;1 -1],R=[√2 1;0 √2]。','product','第 1 行第 2 列'),
    ('Q=[1;0],R=[1 1;0 1]。','shape','行数'),
    (r'\(Q=1/\sqrt2[1,1;1,-1],R=Q^{\mathsf T}A=[\sqrt2,0;0,1]\)','product','第 1 行第 2 列'),
])
def test_recheck_all_three_qr_conditions_and_the_first_conflicting_cell(text,failure,detail):
    q,r=factors(normalize(text))
    report=verify(BASE,q,r)
    assert report.failure==failure
    result=review_reply(A,[],text)
    assert detail in result['correction'] and result['answer'] in result['correction']


@pytest.mark.parametrize('text',[
    'Q=1/√2 [1 1;1 -1]', 'R=[1 0;0 1]。', 'Q=[1 1;1 -1],R=[1 0;0 1]+H。',
    'Q=[1 1;1 -1],R=[1 0;0 1]ᵀ。', 'Q=[1 1;1 -1],R=[1 0;0 1]/2。',
    'Q=[0.71 0.71;0.71 -0.71], R=[1.41 0;0 1.41]。','假设 Q=[1 1;1 -1],R=[1 0;0 1]。',
    'Q=[1 1;1 -1],R=[1 0;0 1]，这是错的。','Q=[1/0 1;1 -1],R=[1 0;0 1]。',
    'Q=[1**2 1;1 -1],R=[1 0;0 1]。','Q=[1 0;0 1]。另一个例子 R=[1 0;1 1]。',
    'Q=[1 1;1 -1],Q=[1 0;0 1],R=[1 0;1 1]。','Q=1/2√2 [1 1;1 -1],R=[1 0;1 1]。',
    'Q=['+'9'*2100+'],R=[1]。'
])
def test_do_not_read_a_partial_formula_or_rounding_as_an_exact_factorization(text):
    assert factors(normalize(text)) is None
    assert not review_reply(A,[],text)['correction']


def test_full_orthogonal_completion_is_allowed_for_a_tall_matrix():
    a=sp.Matrix([[1,2],[0,3],[0,0]])
    assert not verify(a,sp.eye(3),a).failure
    assert not verify(a,sp.eye(3)[:,:2],a[:2,:]).failure
    assert not verify(sp.zeros(2,2),sp.eye(2),sp.zeros(2,2)).failure


def test_the_site_can_read_its_own_factors_and_pinpoint_perturbed_entries():
    rng=random.Random(1431)
    for j in range(50):
        m,n=rng.randint(1,4),rng.randint(1,4)
        a=sp.Matrix(m,n,lambda i,j:sp.Rational(rng.randint(-3,3),rng.randint(1,3)))
        if not any(a):
            continue
        f=factor(a)
        result='Q='+f.normalized()+',R='+f.upper()
        q,r=factors(normalize(result))
        assert not verify(a,q,r).failure
        q[:,0]=-q[:,0]
        r[0,:]=-r[0,:]
        assert not verify(a,q,r).failure
        r[0,-1]+=1
        failure=verify(a,q,r)
        assert failure.failure=='product' and failure.column==n


@pytest.mark.parametrize('raw',['1**3','-','√9999999999','1/2√3','1 2','3+-2','1/0','1/√0','√-3','*√4','1/(3+1)','', '0.123456','2**√3'])
def test_reject_unknown_cells_without_expression_evaluation(raw):
    with pytest.raises(ValueError):
        scalar(raw,decimal=True)
    with pytest.raises(ValueError):
        matrix('['+raw+',1;2,3]',decimal=True)
