"""Read and solve exactly the requested eigenspace, including follow-up questions."""

import pytest
import sympy as sp

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough


@pytest.mark.parametrize(
    'q',
    [
        '求 [1 2;2 1] 对应于 λ=3 的特征向量',
        '矩阵 A=[1 2;2 1]，求 A 对应特征值 λ=3 的任意非零特征向量',
        'A=[1 2;2 1]，只求 λ=3 对应的特征向量',
        '当λ=3时，求矩阵[1 2;2 1]的特征空间的一组基',
        r'B=\begin{pmatrix}1&2\\2&1\end{pmatrix}，求B属于特征根3的特征向量',
        '求[1 2;2 1]的特征向量，属于λ=3',
        'A=[1 2;2 1]，求λ=3的几何重数',
        'A=[1 2;2 1]，求特征值为3时对应的特征空间维数',
    ],
)
def test_specific_value_is_not_discarded_for_a_second_eigenvalue(q):
    task = read_task(q)
    assert task.operation == 'eigenspace' and task.eigenvalue == 3
    result = walkthrough(q)
    assert result['title'] == '指定特征值的特征空间'
    assert r'\lambda=3' in result['answer'] and '(1,1)' in result['answer'] and '(-1,1)' not in result['answer']
    assert result['frames'][0]['rows'] == [['-2', '2'], ['2', '-2']]
    assert result['frames'][-1]['rows'] == [['1', '-1'], ['0', '0']]
    assert '(3,3)' in result['details'][-1]['action']
    assert r'\left(t - 3\right)^{1}q(t)' in result['details'][2]['action']
    assert r'q(3)&=4\ne 0' in result['details'][2]['action']
    assert '几何重数为 1' in result['reason']


def test_menu_is_exact_deduplicated_and_round_trips_noninteger_and_zero_values():
    matrix = 'B=[0 2 0;0 -1/2 0;0 0 -1/2]'
    values = walkthrough(matrix + '，求特征值')['eigen']
    assert values['matrix'] == matrix
    assert sorted(values['values']) == ['-1/2', '0']
    targeted = matrix + '，求λ=-1/2对应的特征向量'
    v = walkthrough(targeted)
    assert '代数重数为 2，几何重数为 2' in v['reason']
    assert '(-4,1,0)' in v['answer'] and '(0,0,1)' in v['answer']
    assert v['details'][-1]['action'].startswith('B')
    assert v['details'][-2]['action'].startswith('B')
    reply = walkthrough('那 λ=0 呢？', [targeted])
    assert reply['carried'] and '(1,0,0)' in reply['answer']
    assert walkthrough(r'再求 \lambda=-\frac{1}{2} 的特征向量', [matrix])['answer'] == v['answer']
    for notation in ('λ₁', 'λ_1', 'lambda', r'\lambda_{1}'):
        assert walkthrough(notation + ' = - 1 / 2 对应的特征向量', [matrix])['answer'] == v['answer']
    assert walkthrough('那它的秩呢', [targeted])['answer'] == '2'
    assert 'eigen' not in walkthrough('[0 1;1 1]求特征值')


def test_non_eigenvalue_does_not_become_a_zero_eigenvector():
    miss = walkthrough('求A=[7 0;5 4]，λ=5的特征向量')
    assert miss['title'] == '指定值不是特征值' and '零向量不能作特征向量' in miss['reason']
    assert miss['frames'][-1]['rows'] == [['1', '0'], ['0', '1']]
    assert r'=-2\ne 0' in miss['details'][-1]['action']
    assert 'v_' not in miss['answer']


def test_defective_and_unknown_other_roots_do_not_block_a_targeted_question():
    defective = walkthrough('[2 1;0 2]，求λ=2的特征向量')
    assert '代数重数为 2，几何重数为 1' in defective['reason']
    source = 'A=[0 1 0 0;0 0 1 0;2 0 0 0;0 0 0 4]'
    assert calculation(source + '，求所有特征值') is None
    result = calculation(source + '，求λ=4的特征空间的基')
    assert '(0,0,0,1)' in result.answer and r'\lambda=4' in result.answer
    assert result.reference()['步骤'][0].startswith(r'\lambda=4')
    assert '几何重数为 4' in calculation('求[0 0 0 0;0 0 0 0;0 0 0 0;0 0 0 0]的特征值0对应的特征向量').reason


@pytest.mark.parametrize(
    'part',
    [
        'λ=3和λ=-1的特征向量',
        'λ=3对应的特征向量，且x1=5',
        '求B对应λ=3的特征空间',
        '求λ=3时的单位特征向量',
        '求λ=3的特征向量并证明正交',
        '求λ=1 2的特征向量',
        '求λ=1,2的特征空间',
        '求λ=3/0的特征空间',
        '求λ=1+2的特征向量',
        '求λ=0.5.5的特征向量',
        '求λ=100000的特征向量',
        '只需提示λ=3的特征向量',
        '求λ=i的特征向量',
        '求λ=3对应的特征向量，不要答案',
        '求λ=3对应的特征向量和标准正交基',
        '求特征值为3的特征向量，v=[1,1]',
    ],
)
def test_an_extra_requirement_or_invalid_number_is_not_silently_removed(part):
    source = 'A=[1 2;2 1]'
    assert calculation(source + '，' + part) is None
    assert calculation(part, [source]) is None


def test_no_accidental_inheritance_from_different_subjects():
    q = 'λ=2对应的特征向量'
    for prior in ([], ['A=[2 1;0 2]', '今天学什么'], ['A=[2 1;0 2],B=[2 0;0 2]'], ['A=[1 2 3;1 2 3]']):
        assert calculation(q, prior) is None
    assert calculation('那λ=2呢？', ['A=[2 1;0 2]求秩']) is None
    assert read_task('B=[1/2 0;0 0],求特征根0.5的特征空间').eigenvalue == sp.Rational(1, 2)
