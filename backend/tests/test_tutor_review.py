"""Do not relay contradicted numeric equalities under a site's verified result."""

import pytest
from coach.tutor_math import calculation
from coach.tutor_review import reviewed_steps

SOURCE = 'B=[1 1 0;0 2 1;0 0 3]，求det(B-tI)'
REF = calculation(SOURCE).reference()


@pytest.mark.parametrize(
    'reply,kind',
    [
        (r'$c_1=-$（二阶主子式之和）$=-\big((2+3)+6+6\big)=-11$', '数值等式'),
        (r'$c_0=-\det B=-(1\cdot2\cdot3)=-6$，常数项写成 +6。', '常数项'),
        (r'\(c_{2}=5\)', '2 次项'),
        ('c₁=11', '1 次项'),
        ('$$c_{3}=1$$', '3 次项'),
        ('c₀ = 2+3', '常数项'),
        ('\\[\\boxed{\\det(B-tI)=t^3-6t^2+11t-6}\\]', '行列式展开式'),
        (r'\[|B-tI|=(1-t)(2-t)(4-t)\]', '行列式展开式'),
        (r'另一种方法得到 $\det(B-tI)=\boxed{t^3-6t^2+11t-6}$', '行列式展开式'),
        (r'$c_0＝\boxed{-6}$', '常数项'),
        (r'$c_0=-6$。注意 $\det(tI-B)$ 是相反数。', '常数项'),
        (r'\(\det(\lambda E-B)=-\lambda^3+6\lambda^2-11\lambda+6\)', '行列式展开式'),
        ('结果是 $1+2+3=7$。', '数值等式'),
        ('$$c_{1}=-(2+3+6)=-11=11$$', '数值等式'),
        (r'\[\frac{1}{2}+\frac{1}{2}=2\]', '数值等式'),
    ],
)
def test_only_return_the_sites_complete_calculation_when_contradicted(reply, kind):
    result = reviewed_steps(REF, reply)
    assert result and kind in result and len(result) <= 2400
    assert REF['结果'] in result and all(act in result for act in REF['步骤'])
    assert reviewed_steps(REF, result) is None


@pytest.mark.parametrize(
    'reply',
    [
        r'\[\det(B-tI)=(1-t)(2-t)(3-t)=-t^3+6t^2-11t+6\]',
        r'$\det(tI-B)=t^3-6t^2+11t-6$',
        r'$\det(B-tI)=-(t-1)(t-2)(t-3)=0$',
        r'$c_0=\det B=1\cdot2\cdot3=6$',
        r'$$c_{1}=-\left(2+3+6\right)=-11$$',
        'c₃=-1',
        'c₂=6',
        'c₁=-11',
        'c₀=6',
        r'不要误写成 $c_0=-6$。',
        r'例如 $1+1=3$ 是错的。',
        '不要误写成\n\\[c_0=-6\\]',
        r'先算 $\det(tI-B)$，则 $c_0=-6$，最后整体变号。',
        r'按降幂编号，$c_0=-1$ 对应的是首项。',
        r'$\det(A-tI)=t^3+1$',
        r'$\det(B-tI)=t^999999999999$',
        r'$\det(B-tI)=t/t$',
        '\\(' * 500,
        '#' * 2300,
        r'$c_0=__import__("x")$',
        '下面可以先从上三角矩阵想起。',
    ],
)
def test_correct_illustrative_and_unreadable_clauses_remain_advisory(reply):
    assert reviewed_steps(REF, reply) is None


def test_both_determinants_have_the_same_sign_in_even_dimension():
    ref = calculation('求 [1/2 1;0 2] 的特征多项式').reference()
    assert reviewed_steps(ref, r'$\det(A-tI)=(1/2-t)(2-t)$') is None
    assert reviewed_steps(ref, r'$\det(A-tI)=-(1/2-t)(2-t)$')
    assert reviewed_steps(ref, r'$c_1=-\frac{5}{2}$') is None
    assert reviewed_steps(ref, r'$c_1=\frac{5}{2}$')
    assert reviewed_steps(None, '$2+3=1$') is None
    assert reviewed_steps(calculation('[2 1;1 2] 的秩').reference(), '$2+3=1$') is None
