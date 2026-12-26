"""Keep vector-level claims distinct from membership in the spectrum."""

import random

import pytest
import sympy as sp

from coach.tutor_math import calculation
from coach.tutor_review import reviewed_steps

MATRIX = 'B=[7 0;5 4]，'
VECTOR = MATRIX + 'v=(0,1) 是B的特征向量吗？'
REF = calculation(VECTOR).reference()


@pytest.mark.parametrize('text', [
    r'它不是 \(\lambda=7\) 对应的特征向量。若解 \((B-7I)v=0\)，会得到 \(v=(0,0)^T\)，即 \(\lambda=7\) 不是该矩阵的特征值。',
    r'因此，\(\lambda=7\) 不是 \(B\) 的特征值。',
    '7不是该矩阵的特征值。',
    r'**7** 并非矩阵 B 的特征值。',
    r'即 $\lambda=7$ 不属于原矩阵的特征值。',
    '矩阵 B 没有特征值 7。',
    r'解 $(B-7I)x=0$ 只有零解。',
    r'$(B-7E)\xi=0$ 仅有零解。',
])
def test_denied_value_produces_a_nonzero_witness_not_a_second_model_request(text):
    fixed = reviewed_steps(REF, text)
    assert fixed and '7 是 B 的特征值' in fixed and 'w=(3,5)' in fixed
    assert 'Bw=7w' in fixed and 'Bv=(0,4)' in fixed
    assert 'Bv=4v' in fixed and '向量' in fixed and len(fixed) <= 2400
    assert reviewed_steps(REF, fixed) is None


@pytest.mark.parametrize('text', [
    '它不是 λ=7 对应的特征向量。', '向量 v 并不对应 7，但 7 是 B 的特征值。',
    '矩阵 B 的特征值有 7 和 4。', '这个向量对应的特征值是 4。', 'Bv=4v',
    '7不是A的特征值。', '7 不是另一个矩阵的特征值。', '7 不是 B 的特征值吗？',
    '不能推断，7不是该矩阵的特征值。', '常见错误，7不是这个矩阵的特征值。',
    '如果 7 不是这个矩阵的特征值，就没有非零解。', '这不意味着 7 不是 B 的特征值。',
    '假设，7不是该矩阵的特征值。', '“7不是B的特征值”这个说法是错的。',
    '上次我说，7 不是 B 的特征值。现在来更正。', '例如，7不是B的特征值。',
    '不是说，7不是B的特征值。', r'$\lambda=7$ 对应的不是这个向量。',
    '2*2 是 B 的特征值。', 'Bv=av', 'x 对应的特征值为 7。', 'Bv=4v, Av=7v。',
    '取 v=(3,5)，Bv=7v。', '当 v=(3,5)，v 对应的特征值是 7。',
    '7/0 是 B 的特征值。', 'λ=2/3/4 是 B 的特征值。', 'x_1=7不是特征值。',
    '考虑矩阵C，7不是该矩阵的特征值。', 'C=B-I，7不是该矩阵的特征值。',
    '反设：\n7不是B的特征值。', '取 w=(3,5)，这个向量对应7。',
    r'2\frac{1}{2} 是B的特征值。', '3.5*2 是 B 的特征值。',
])
def test_true_unrelated_ambiguous_and_quoted_sentences_are_not_rewritten(text):
    assert reviewed_steps(REF, text) is None


@pytest.mark.parametrize('text', [
    '这个向量对应的特征值为 7。', r'$Bv=7v$', 'v 对应特征值 7。',
    '所给向量不对应4。', '因此，该向量对应的特征值不是4。',
])
def test_a_genuine_eigenvalue_can_still_be_wrong_for_this_vector(text):
    corrected = reviewed_steps(REF, text)
    assert corrected and '倍数关系' in corrected and 'Bv=4v' in corrected
    assert '7 不是' not in corrected


def test_zero_and_nondirection_are_not_eigenvectors():
    zero = calculation(MATRIX + 'v=(0,0) 是B的特征向量吗？').reference()
    assert reviewed_steps(zero, 'Bv=7v') is None
    assert '非零' in reviewed_steps(zero, '这个向量对应7。')
    bad = calculation(MATRIX + 'λ=7，v=(1,1) 对吗？').reference()
    assert '第 2 行' in reviewed_steps(bad, 'Bv=7v')
    assert '第 2 行' in reviewed_steps(bad, 'v 对应的特征值是 7。')
    assert reviewed_steps(bad, 'v不对应7。') is None


def test_nonmember_and_shifted_fractional_values():
    ref = calculation('A=[-1/2 1;0 2]，求特征值').reference()
    assert '不是 A 的特征值' in reviewed_steps(ref, '1 是 A 的特征值。')
    assert 'w=(1,0)' in reviewed_steps(ref, r'$-\frac{1}{2}$ 不是 A 的特征值。')
    assert 'w=(1,0)' in reviewed_steps(ref, r'$(A+1/2 I)v=0$ 只有零解。')
    assert reviewed_steps(ref, '解 (A-1I)x=0 只有零解。') is None
    assert reviewed_steps(ref, 'Av=2v') is None
    assert reviewed_steps(ref, 'v对应1。') is None


def test_membership_in_general_small_matrices_is_not_inferred_from_diagonal():
    rng = random.Random(728)
    for _ in range(45):
        n = rng.randrange(1, 5)
        a = sp.Matrix(n, n, lambda i,j: rng.randrange(-5, 6))
        value = rng.randrange(-4, 5)
        if rng.randrange(2):
            a[:, 0] = sp.Matrix([value] + [0] * (n - 1))
        source = 'A=[' + ';'.join(' '.join(str(x) for x in row) for row in a.tolist()) + ']'
        ref = calculation(source + '，求λ=' + str(value) + '对应的特征向量').reference()
        is_member = a.charpoly().eval(value) == 0
        for truth, link in ((True,'是'),(False,'不是')):
            result = reviewed_steps(ref, f'{value}{link}A的特征值。')
            assert bool(result) == (truth != is_member), (a, value, link)
            if result:
                assert reviewed_steps(ref, result) is None
