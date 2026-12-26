"""Student-style brief answers, checkable numeric chains and ambiguous counterexamples."""

import pytest

from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import variant_expression
from coach.tutor_feedback import draft_note

_POSITIVE = {'det-01': ['所以|A|=5，', '|A|为5', '矩阵A的行列式为5', 'detA等于5', 'det A = 5', '行列式为5', '行列式的值为5', '答案：5；',
            '解得 5', '计算结果为5', '最终结果是5。', 'D=5', 'det(A)：5', '得 5', '结论：5', '所以答案是：5', '⇒5',
            '∴ |A| = 5', '故结果为5', '由此可得5', '于是可得 |A|=5', '答：5', 'A的行列式等于5', '行列式=2(4)-3(1)=5',
            'det(A) = 5，', '|A|=5;'],
 'rank-01': ['秩为1', '它的秩是1', 'A的秩等于1', 'rank A = 1', 'r(A)=1', '矩阵的秩为1', 'R(A)为1', 'r(A)：1',
             'rank(A)是1', '秩(A)=1'],
 'product-01': ['AB为[4,6;1,3]', '乘积为[4 6;1 3]', '矩阵AB是[4 6;1 3]', 'A×B=[4 6;1 3]', 'A·B=[4 6;1 3]',
                '计算结果为[4 6;1 3]', 'AB = [4 6;1 3]，'],
 'product-06': ['[7]', 'AB=[7]', '[[7]]', '(7)', 'AB等于7', '乘积是7', '答案7'],
 'row-01': ['变换后 A=[1 2;0 1]', '变换后的矩阵为[1 2;0 1]', '所以A=[1 2;0 1]', '得到[1 2;0 1]'],
 'linear-systems-01': ['解得x=1,y=2', '解得x₁=1，x₂=2', '可解得(1,2)ᵀ', '解为(1,2)', '解向量是(1,2)', '解：x=1,y=2',
                       'x=1且y=2', 'x₁=1，且x₂=2', 'x1为1,x2为2', '因此x1=1，x2=2。',
                       '由此得到 x=(1,2)^T', '方程组的解是(1,2)', 'x=(1,2)T', 'x等于(1,2)'],
 'homogeneous-systems-04': ['维数为2', '解空间维数为2', 'dim ker(A)=2', 'dimKerA=2', '零空间的维数是2', '自由变量个数为2'],
 'basis-dimension-04': ['维数为3', '维数=3', '列空间维数是3', 'r(A)=3', 'rank(A)=3'],
 'orthogonality-01': ['内积为-2', '点积等于-2', 'uᵀv=-2', 'u·v=-2', '(u,v)=-2', '<u,v>=-2'],
 'orthogonality-02': ['投影为(1,2)', '正交投影是(1,2)', 'p=（1，2）'],
 'determinant-properties-02': ['det(B)=-18', '|B|=-18', 'B的行列式为-18'],
 'determinant-properties-03': ['det(2A)=-96', '|2A|=-96', 'det(2*A)=-96'],
 'determinant-properties-04': ['det(A⁻¹B)=1/2', '|A^-1B|=1/2', '\\det(A^{-1}B)=1/2'],
 'eigenvalues-01': ['特征值为1，3', '特征值是1和3', '特征值为1、3', 'λ为1,3', '特征值分别是1和3', '特征值：1，3', 'λ=1和3',
                    '特征根为1和3'],
 'eigenvectors-01': ['v为(1,1)', '特征向量为(1,1)', '取v=(1,1)', '可取(1,1)', '取v=(1,1)ᵀ', '一个特征向量是(1,1)'],
 'diagonalization-04': ['维数为1', '几何重数为1', '特征空间的维数是1'],
 'quadratic-form-04': ['Q(x)=2', '二次型的值为2', 'xᵀAx=2', 'Q=2'],
 'positive-definite-04': ['不是正定矩阵', '非正定', '不正定', 'A不是正定矩阵', 'A不正定', '矩阵A非正定', 'p=0', '否']}

_NEGATIVE = {'det-01': ['所以|A|=5，6', '|A|为5;5', '行列式为5成立吗', '行列式为5？？', 'det(A)==5', '|A|≈5', 'det(B)=5', '行列式为5=6',
            '不是正确答案5', '约等于5', '答案不是5', '所以答案不是5', '左边错了=5', '5分', '5 (正确)', '5;;', '5,,', '5 、',
            'D=2 5', '得分5', '得5分', '(5)T', '求得5或6', '解：5=0=5', '答案等于5不成立', '答案为-5', 'detA+detB=5'],
 'rank-01': ['rank(B)=1', 'R(B)为1', '|A|=1', 'rk(A)=1或2', 'rank(A)==1', '矩阵A的秩小于1', 'r(A)不等于1',
             '矩阵A的秩不为1', '矩阵A的秩是1还是2', 'r(A)=1,2', 'A=1'],
 'product-01': ['BA=[4 6;1 3]', 'A+B=[4 6;1 3]', 'A.B=[4 6;1 3]', 'B·A=[4 6;1 3]', '乘积为[4 6;1 3;]',
                '乘积为[4 6;1]', '乘积为[4 6;1 3],,', 'A×B=[4,6,1,3]', 'AB=4', 'AB=7',
                'AB=[4 6;1 3],BA=AB'],
 'product-06': ['[7,]', '[[7],]', '7,', '[7 0]', '[[7,8]]', 'BA=[7]', 'AB=[7]T', 'AB=[6]', '[7;]',
                '[7，]', 'A=[7]', '7，8', 'A^TB=7', '7分'],
 'row-01': ['A=[1 2;0 2]', '变换后的矩阵为[1 2;0]', 'B=[1 2;0 1]', '变换后A=[1 2;0 1]，原矩阵错误'],
 'linear-systems-01': ['x=1且x=2', '解得x=1', '解为x=1,y=1', 'x1=1,x3=2', 'x=1且y=2,z=0', 'x=1且y=2且x=1',
                       '可解得(1,2,)', 'x=(1,2)T+0', 'x=1且y=2，x=1', 'x=1,y=2,,', 'x1=1,,x2=2',
                       'x1=1，x2=2，', 'x=1,y=2,',
                       '解得x1=1，x2=2，x2=2', '1,2,', '解得x=(1,2)又不是解', 'x1=2，且x2=1', '特解为(1,2,3)',
                       'x=1且y=2=2', '方程组的解是(1,2),无解', '解得x=1且y等于-2', '解得x=1,y=2,且', 'x1=1,x2=2是错的',
                       '不是解(1,2)'],
 'determinant-properties-02': ['|A|=-18', '|A|为-18', '|B|=18', '|B|=-18不对', 'B=-18', 'det(A)=-18'],
 'determinant-properties-03': ['det(B)=-96', '|A|=-96', '|A|的值为-96', '|-2A|=-96', '|3A|=-96'],
 'orthogonality-01': ['u·u=-2', '<v,v>=-2', 'u×v=-2', '内积不等于-2', '内积为-2，故正交', '点积小于-2'],
 'orthogonality-02': ['投影为1,2,3', '投影不是(1,2)', 'p=(1,2,3)', '投影长度为(1,2)'],
 'eigenvalues-01': ['λ=1，3，', 'λ1,λ2=1,', '特征根为1和1', 'λ=1和3和7', '特征根为1和3吗', 'λ=1和3=1', 'λ1=1,λ1=3',
                    'A的特征值不为1,3', 'λ=1且3', 'λ=1或3或3', '{3,1}，'],
 'eigenvectors-01': ['取v=0', '可取(0,0)', '特征向量为(2,1)', '特征向量不是(1,1)', '取v=(1,1)或(1,2)', '取v=(1,1)，λ=1',
                     '取v=(1,1)，v=(0,0)', '取零向量'],
 'positive-definite-04': ['是', 'A是不是正定', '不是非正定', 'A非正定吗', '否吗', '否，故为负定', '负定', '半正定', '不定',
                          '非正定，特征值都正', '否，p=1'],
 'diagonalization-04': ['代数重数为1', '几何重数为3', 'dim E2=1', '几何重数不是1'],
 'quadratic-form-04': ['Q(y)=2', 'Q=-2', 'Q(0)=2', 'x^TAy=2']}

# Exact targets below are fixtures, never passed to the phrase reader.
_STANDALONE = {
    'det-01': '5', 'product-01': '[[4,6],[1,3]]', 'product-06': '[[7]]',
    'row-01': '[[1,2],[0,1]]', 'rank-01': '1',
}


def _variant(key, ex):
    return {'exercise_id': key, 'answer': ex.get('_check') or _STANDALONE[key]}


@pytest.mark.parametrize('key, examples', _POSITIVE.items())
def test_written_results_are_consistent_in_practice_and_independent_checks(key, examples):
    ex = get_exercise(key)
    payload = _variant(key, ex)
    for text in examples:
        result = diagnose(ex, [text])
        assert result['status'] == 'verified' and result['goal_reached'], (text, result)
        assert result['steps'][0]['text'] == text
        assert check_answer(payload['answer'], variant_expression(payload, text)), text


@pytest.mark.parametrize('key, examples', _NEGATIVE.items())
def test_mixed_claims_bad_labels_and_incomplete_rows_are_never_silently_fixed(key, examples):
    ex = get_exercise(key)
    payload = _variant(key, ex)
    for text in examples:
        assert diagnose(ex, [text])['status'] != 'verified', text
        try:
            expression = variant_expression(payload, text)
        except ValueError:
            continue
        assert not check_answer(payload['answer'], expression), text


def test_extra_separator_gets_a_specific_repair_without_inventing_a_coordinate():
    ex = get_exercise('linear-systems-01')
    for text in ['x=1,y=2,', 'x₁=1，x₂=2，']:
        result = diagnose(ex, [text])
        assert not result['goal_reached'] and '补齐分量' in result['steps'][0]['reason']
        with pytest.raises(ValueError, match='补齐分量'):
            variant_expression(_variant(ex['id'], ex), text)


def test_keep_earlier_error_and_show_verified_result_separately():
    ex = get_exercise('linear-systems-01')
    steps = ['1=2', '解得 x=1，y=2']
    result = diagnose(ex, steps)
    assert result['first_issue'] == 0 and not result['goal_reached']
    assert result['final_check'] == {'index': 1, 'correct': True}
    assert result['steps'][1]['interpreted_as'] == 'x=[[1],[2]]'
    assert draft_note(ex, steps)['line'] == 1
    assert draft_note(ex, steps[-1:])['state'] == 'ok'
    assert diagnose(ex, ['x₁为1', 'x₂等于2'])['status'] == 'verified'


def test_named_chains_are_checked_before_counting_a_variant_attempt(tmp_path):
    from fastapi.testclient import TestClient
    from coach.app import create_app
    from coach.storage import Variant

    with TestClient(create_app(data_dir=tmp_path, testing=True)) as api:
        guest = api.post('/api/auth/guest', json={'name':'检验'}).json()
        api.headers['Authorization'] = 'Bearer ' + guest['token']
        session = api.post('/api/sessions', json={'exercise_id':'det-01','steps':['矩阵 A 的行列式为 5']}).json()
        variant = api.post('/api/sessions/' + session['id'] + '/variant', json={}).json()
        url = '/api/variants/' + variant['id'] + '/answer'
        for invalid in ('|A|=2+1=2', 'detA=1=2=1', '秩=1=1', 'det(A)==2', '1+4=5'):
            response = api.post(url, json={'answer':invalid})
            assert response.status_code == 422 and '不计作答' in response.json()['detail']
        with api.app.state.db() as db:
            item = db.get(Variant, variant['id'])
            assert item.attempts == 0 and item.first_correct is None and not item.submissions
            expected = item.payload['answer']
        submitted = f'行列式等于 {expected}+0 = {expected}。'
        result = api.post(url, json={'answer':submitted}).json()
        assert result['correct'] and result['first_correct'] and result['attempts'] == 1
        assert api.get('/api/export').json()['variants'][0]['submissions'][0]['response'] == submitted


def test_a_consistent_but_incorrect_numerical_chain_remains_an_incorrect_answer():
    ex = get_exercise('det-01')
    data = _variant(ex['id'], ex)
    assert not check_answer('5', variant_expression(data, 'det A=7+1=8'))


@pytest.mark.parametrize('seed', [4, 73, 178, 811, 3277])
def test_new_instance_values_and_parameters_are_used(seed):
    for key, label in [('product-06', 'AB'), ('determinant-properties-02', 'det(B)'), ('rank-01', '秩')]:
        data = generate_variant(key, seed)
        expected = data['answer']
        value = expected['value'] if isinstance(expected, dict) else expected
        if key == 'product-06':
            value = value[1:-1]
        assert check_answer(expected, variant_expression(data, label + '等于' + value))
    data = generate_variant('determinant-properties-03', seed)
    spec = data['answer']
    scale = spec['parameters']['scale']
    valid = f"|{scale}A|={spec['value']}"
    assert check_answer(spec, variant_expression(data, valid))
    with pytest.raises(ValueError):
        variant_expression(data, f"|{scale+1}A|={spec['value']}")
