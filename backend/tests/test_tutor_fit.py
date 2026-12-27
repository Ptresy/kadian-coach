"""Solving Ax=b, fitting b and projecting b are different requests."""
import pytest
import sympy as sp

from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough

DATA = 'A=[1 0;1 1;1 2],b=(1,2,4)'
A = sp.Matrix([[1,0],[1,1],[1,2]])
B = sp.Matrix([1,2,4])


@pytest.mark.parametrize('question, operation', [
    (DATA + '求最小二乘解', 'least_squares'),
    (DATA + '，求 Ax=b 的最小二乘解', 'least_squares'),
    (DATA + '，怎么求最小二乘解？', 'least_squares'),
    ('求 Ax=b 的最小二乘解，' + DATA, 'least_squares'),
    ('已知 ' + DATA + 'ᵀ，求所有最小二乘解', 'least_squares'),
    ('最小二乘解，b=[1 2 4]ᵀ，A=[1 0;1 1;1 2]', 'least_squares'),
    ('A=[1 0;1 1;1 2]，已知b=(1,2,4)，求最小二乘解', 'least_squares'),
    ('求正规方程，' + DATA, 'normal'),
    (DATA + '，求法方程', 'normal'),
    (DATA + '，求AᵀA与Aᵀb', 'normal'),
    (DATA + '，求Ax=b的正规方程', 'normal'),
    (DATA + '，求列空间投影', 'column_projection'),
    (DATA + '，求 b 在 A 的列空间上的正交投影', 'column_projection'),
    (DATA + '，求b到Col(A)的投影', 'column_projection'),
    (DATA + '，求 b 在 C(A) 上的投影向量', 'column_projection'),
    (DATA + '，求最小二乘残差', 'fit_residual'),
    (DATA + '，求残差向量', 'fit_residual'),
    (DATA + '，求b到A的列空间的距离', 'fit_distance'),
    (DATA + '，求最小残差范数', 'fit_distance'),
    (DATA + '，求残差平方和', 'fit_error'),
    (DATA + '，求解Ax=b', 'system'),
    (DATA + '，判断Ax=b是否有解', 'system'),
    (DATA + '，原方程组有解吗', 'system'),
    (DATA, 'fit_data'),
    ('b=[[1],[2],[4]], A=[[1,0],[1,1],[1,2]]', 'fit_data'),
    ('已知矩阵 A=[1 0;1 1;1 2]，向量 b=[1;2;4]', 'fit_data'),
    (r'A=\begin{pmatrix}1&0\\1&1\\1&2\end{pmatrix}，b=\begin{pmatrix}1\\2\\4\end{pmatrix}，求最小二乘解', 'least_squares'),
])
def test_wording_and_column_order(question, operation):
    task = read_task(question)
    assert task and task.operation == operation
    assert task.a == A and task.b == B
    assert not task.carried
    board = walkthrough(question)
    assert board['kind'] == ('fit' if operation == 'fit_data' else 'math')


@pytest.mark.parametrize('question', [
    DATA + '最小范数解', DATA + '的最小二乘最小范数解', DATA + '的加权最小二乘解',
    DATA + '求投影矩阵', DATA + '求A在b上的投影', DATA + '求b在行空间的投影',
    DATA + '先别求最小二乘解', DATA + '请证明最小二乘解唯一', DATA + '给些提示',
    DATA + '求最小二乘解和行列式', DATA + '若x>0，求最小二乘解',
    DATA + '求所有解再求最小二乘解', DATA + '，c=(1,2)，求正规方程',
    DATA + '求Ax=-b的最小二乘解', DATA + '求b=Ax+1的最小二乘解',
    DATA + '求解Ax=b的稀疏解', DATA + '最小二乘解只有(1,0)吗？',
    DATA + '最小二乘解+5', DATA + '，用 QR 分解求解最小二乘解',
    DATA + '求加权残差平方和', DATA + '最小二乘法拟合二次曲线',
    'A=[1 2;2 3] b=[[1,2]] 求最小二乘解',
    'A=[1 2;2 3] b=[1;2]ᵀ 求正规方程',
    'A=[1 2;2 3] b=(1,2,3) 求最小二乘解',
    'A=[1 2;2 3] B=(1,2) 求最小二乘解',
    'A=[1 2;2 3] b=(1/0,2) 求最小二乘解',
    'A=[1 2;2 3] b=(1,2)ᵀᵀ 求投影',
    'A=[1 2;2 3] b=(1,,2) 求最小二乘解',
    'A=[1 2;2 3] b=(1.2.3,2) 求正规方程',
    'A=[1 2;2 3] b=(10001,2) 求最小二乘解',
    'A=[1 2;2 3] b=(x,2) 求正规方程',
    'A=[1;1;1;1;1] b=(1,2,3,4,5) 求最小二乘解',
    'A=[1;1] 求最小二乘解', '解Ax=b', '求最小二乘解', '那正规方程呢',
])
def test_refuse_ambiguous_or_different_tasks(question):
    assert calculation(question) is None
    assert walkthrough(question) == {'kind':'unsupported'}


def test_followups_keep_the_original_A_and_b_not_the_normal_matrix():
    history = [DATA + '求解 Ax=b']
    assert calculation(history[0]).title == '方程组无解'
    for text, operation in [('那最小二乘解呢？','least_squares'),('正规方程呢','normal'),
                            ('那投影呢','column_projection'),('残差呢','fit_residual')]:
        t = read_task(text, history)
        assert t and t.operation == operation and t.carried and t.a == A and t.b == B
        w = calculation(text, history)
        assert w and w.carried and '上一问' in w.note()['detail']
        assert walkthrough(text, history)['carried']
        history.append(text)
    assert not read_task('距离呢',history[-4:])
    assert not read_task('那投影呢',[DATA,'换个话题'])
    assert not read_task('投影呢',['u=(1,2),v=(1,3),求点积','新的问题'])
    assert not read_task('那正规方程呢',['A=[1 2;2 1],B=[1;2],求AB'])
    assert not read_task('那投影呢',[DATA,'A=[2;1]'])
    assert read_task('再算一遍',history[:2]).operation == 'least_squares'
    assert read_task('原方程组有解吗',history[:2]).operation == 'system'
    assert read_task('求正规方程',['x+y=1,x-y=2']) is None


def test_menu_and_switching_use_only_original_public_data():
    choice = walkthrough(DATA)
    assert choice['kind'] == 'fit' and len(choice['actions']) == 6
    seen = set()
    for name in choice['actions']:
        request = choice['input'] + '，求' + name
        t = read_task(request)
        assert t and t.a == A and t.b == B
        seen.add(t.operation)
        work = walkthrough(request)
        assert work['kind'] == 'math' and work['fit']['input'] == choice['input']
        assert all(len(x['action']) < 520 for x in work['details'])
    assert seen == {'system','normal','least_squares','column_projection','fit_residual','fit_distance'}


def test_full_rank_no_exact_solution_and_orthogonality():
    w = calculation(DATA + '求最小二乘解')
    assert w and '唯一' in w.title and '无精确解' in w.reason
    assert r'\frac{5}{6}' in w.answer and r'\frac{3}{2}' in w.answer
    assert '步骤说明' in w.reference() and 'A' in w.reference()['按此计算']
    p = calculation(DATA + '求列空间投影')
    assert r'\frac{23}{6}' in p.answer and r'\frac{7}{3}' in p.answer
    r = calculation(DATA + '求残差')
    assert r'- \frac{1}{3}' in r.answer and r'\frac{1}{6}' in r.answer
    d = calculation(DATA + '求最小残差范数')
    assert r'\sqrt{6}' in d.answer
    err = calculation(DATA + '求残差平方和')
    assert r'\frac{1}{6}' in err.answer and 'sqrt' not in err.answer
    normal = calculation(DATA + '求正规方程')
    assert '3&3' in normal.answer and '3&5' in normal.answer and '7' in normal.answer and '10' in normal.answer
    assert 'frac' not in normal.answer
    assert not walkthrough(DATA + '求正规方程')['frames']
    detailed = walkthrough(DATA + '求最小二乘解')
    assert detailed['frames'][0]['rows'] == [['3','3','7'],['3','5','10']]
    assert detailed['split'] == 2 and '正规方程' in detailed['frames'][0]['caption']


def test_large_rational_elimination_retains_every_frame_and_a_short_checked_reference():
    data = 'A=[-5 3/2 2 -7;-6 -6 6 0;3 -5 1 1/3;1 -3 -5/3 3],b=(1/2,-6,-4,-6)'
    work = calculation(data+'求最小二乘解')
    assert work and '唯一' in work.title and sum(map(len,work.steps)) <= 1300
    board = walkthrough(data+'求最小二乘解')
    assert len(board['frames']) > 12 and len(work.steps) < len(board['frames'])
    assert sp.Matrix([[sp.Rational(x) for x in row[:-1]] for row in board['frames'][-1]['rows']]) == sp.eye(4)
    assert 'frac' in work.answer and '满足原方程' in work.reason


@pytest.mark.parametrize('data, parameters, exact', [
    ('A=[1 2;2 4], b=(1,0)', 1, False),
    ('A=[1 2;2 4], b=(1,2)', 1, True),
    ('A=[0 0;0 0], b=(2,-1)', 2, False),
    ('A=[0 0;0 0], b=(0,0)', 2, True),
    ('A=[1 2 3 4], b=(1)', 3, True),
    ('A=[1;2;3;4], b=(2,4,6,8)', 0, True),
    ('A=[1/2 0;0 -1/3],b=(1/3,2/5)', 0, True),
])
def test_dependent_or_rectangular_systems(data, parameters, exact):
    result = calculation(data + '求最小二乘解')
    assert result and result.answer.count('t_') >= parameters
    assert ('无穷多' in result.title) == bool(parameters)
    assert ('无精确解' in result.reason) != exact
    if parameters:
        assert '唯一' in result.reason and '任意实数' in result.reason
    for name in ('列空间投影','残差','最小残差范数'):
        w = calculation(data + '求' + name)
        assert 't_' not in w.answer
        assert len(w.note()['detail']) <= 360
    if exact:
        assert calculation(data + '求残差').answer.count('0') >= read_task(data).a.rows


def test_projection_agrees_with_independent_gram_schmidt_for_all_supported_shapes():
    from fractions import Fraction
    from random import Random

    from coach.tutor_work import tex

    rng = Random(1420)

    def dot(x, y):
        return sum((i*j for i, j in zip(x, y)), Fraction(0))

    def remove(x, direction):
        scale = dot(x, direction) / dot(direction, direction)
        return [i-scale*j for i, j in zip(x, direction)]

    def value():
        return Fraction(rng.randint(-4, 4), rng.randint(1, 3))

    for rows in range(1, 5):
        for columns in range(1, 5):
            matrix = [[value() for _ in range(columns)] for _ in range(rows)]
            vector = [value() for _ in range(rows)]
            for dependent in (False, True):
                if dependent:
                    for row in matrix:
                        row[-1] = 2 * row[0] if columns > 1 else Fraction(0)
                basis = []
                residual = vector
                for direction in zip(*matrix):
                    for u in basis:
                        direction = remove(direction, u)
                    if any(direction):
                        basis.append(direction)
                        residual = remove(residual, direction)
                projection = sp.Matrix([x-y for x, y in zip(vector, residual)])
                data = 'A=[' + ';'.join(' '.join(map(str,row)) for row in matrix) + '],b=(' + ','.join(map(str,vector)) + ')'
                assert calculation(data + '求列空间投影').answer == 'p=' + tex(projection)
                answer = calculation(data + '求最小二乘解')
                assert ('无穷多' in answer.title) == (len(basis) < columns)
                assert ('无精确解' in answer.reason) == any(residual)
