"""Coordinates in a student's question must keep their order, label and direction."""
import pytest
import sympy as sp

from coach.cloud_chat import ChatRequest, _material
from coach.tutor_inputs import read_task
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough
from coach.tutor_work import tex


PAIR = 'u=(1,2)，v=(3,4)'
DATA = 'a=(3,-1,2), b=(-1,0,1)'


@pytest.mark.parametrize('prompt,op', [
    (r'求(1,2)\cdot(3,4)', 'inner'),
    (r'\langle (1,2),(3,4) \rangle', 'inner'),
    ('(1,2) (3,4)的内积', 'inner'),
    ('请判断u=(1,2)，v=(3,4)，是否正交', 'orthogonal'),
    ('u=(1,2)，v=(3,4)，判断它们是否互相正交', 'orthogonal'),
    ('u=(1,2),v=(2,3)，求u与v夹角的余弦值', 'cosine'),
    ('(1,2)与(3,4)夹角为多少度', 'angle'),
    ('求角度 (1,0)和(-1,1)', 'angle'),
    ('(1,2)，(2,3)，求夹角', 'angle'),
    ('已知u=(1,2),v=(3,4)。求u在v上的投影', 'projection'),
    ('求(1,2)在(1,0)上的向量投影', 'projection'),
    ('求(1,2)在(3,4)上的投影长度', 'projection_length'),
    ('a=(1,0)  b=(3,2) 求a在b的数量投影', 'component'),
    ('(1,2)与(3,4)的内积', 'inner'),
    ('求(1,2)和(3,4)的点积', 'inner'),
    ('请计算（1，−2）·（−3，4）', 'inner'),
    ('求向量u=(1,2)与v=(3,4)的数量积', 'inner'),
    ('u=[1;2],v=[3;4] 求 u·v', 'inner'),
    (r'\alpha=(1,\frac{2}{3})^T,\beta=(1,2)^\top,求\alpha\cdot\beta', 'inner'),
    ('求向量（−3，4）的长度', 'norm'),
    ('u=(3,4)，求‖u‖', 'norm'),
    ('a=(3,-4)的2范数', 'norm'),
    ('把(1,−2,1)单位化', 'unit'),
    ('向量x=(1,2,3)的单位向量', 'unit'),
    ('(1/3,2/3)与(1,0)的夹角余弦', 'cosine'),
    ('已知u=(1,2), v=(3,4), 求cosθ', 'cosine'),
    ('求(1,0)与(-1,1)的夹角', 'angle'),
    ('求两个向量(1,2)和(3,4)之间的距离', 'distance'),
    ('请判断 (1,2) 和 (-2,1) 是否正交？', 'orthogonal'),
    ('向量a=(1,2),b=(−2,1)，a与b垂直吗', 'orthogonal'),
    ('u=(1,2)，v=(2,-1)，判断u是否与v正交', 'orthogonal'),
    ('求向量(3,2)在(1,0)上的正交投影', 'projection'),
    ('(3,2)投影到(1,0)上', 'projection'),
    ('x=(1,2),y=(1,0)，求x到y的投影', 'projection'),
    ('求u在v上的投影，u=(1,2)，v=(-1,0)', 'projection'),
    ('u=(1,2)，v=(1,0)，求u在v上的投影向量', 'projection'),
])
def test_read_complete_question(prompt, op):
    work = calculation(prompt)
    assert work and work.operation == op
    assert work.details and work.steps
    assert work.steps == tuple(expr for _, expr in work.details)
    assert work.reference()['步骤说明'] == [caption for caption, _ in work.details]
    assert work.note()['state'] == 'ok'
    assert walkthrough(prompt)['answer'] == work.answer


@pytest.mark.parametrize('prompt', [
    '(1,2)，(1,3)，求u在v上的投影', '(1,2)，(1,3)，求投影长度',
    '求(1,2)*(3,4)', '求(1,2)×(3,4)', '求(1,2)与(2,1)投影长度',
    '求(1,2,3)和(1,2)的夹角', '求(1,2)的投影', PAIR + '，求投影',
    PAIR + '，求u和v的投影', PAIR + '，求u在w上的投影', PAIR + '，求u在u上的投影',
    PAIR + '，求长度', PAIR + '，求u的1范数', PAIR + '，求u的无穷范数',
    PAIR + '，求u与u的夹角', PAIR + '，求u的内积', 'u=[1,2;3,4]，求范数',
    '求[1 2;3 4]与[0 1;4 5]的内积', 'A=[3 4]，求长度', 'u=(1,2)，u=(3,4)，求点积',
    '求(1/0,0)的单位向量', '求(1,2,3,4,5)的模', '求(1,,2)的长度',
    '求(10001,0)的模', '求(1e2,2)的模', '求(1−2,3)的模', '求(1+2,3)的模',
    '求(1,2)和(3,4)的复内积', '求(1,2)和(3,4)在加权内积下的夹角',
    PAIR + '，已知u·v=7，求内积', PAIR + '，求点积和夹角', '求(1,2)×(3,4)',
    '证明(1,2)与(-2,1)正交', PAIR + '，是否不正交', '判断(1,2)和(1,2)是否线性相关',
    '只要提示，' + PAIR + '，求内积', '不要求结果，' + PAIR + '求夹角',
    PAIR + '，求v到u上的投影矩阵', '求(1,2)在(3,4)张成的平面上的投影',
    'u=(3,4)，求‖u‖²', 'u=(3,4)，求-‖u‖', 'u=(3,4)，求-2u的模',
    '(3,4,5)', '求(2)的模', '求(-2,3的长度', '求(3,4)和(1,2)的夹角的补角',
    r'求(2\frac{1}{2},1)的模', 'u=(1,2)，v=(3,4)，w=(5,6)，求内积',
    '求(1,2)的长度' + ' ' * 800,
])
def test_no_partial_or_ambiguous_task(prompt):
    assert calculation(prompt) is None
    assert walkthrough(prompt)['kind'] == 'unsupported'


def test_source_and_answers_are_exact():
    item = calculation(r'\alpha=(1/2,2),\beta=(2,-1/4)，求点积')
    assert item.answer == r'\alpha\cdot\beta=\frac{1}{2}'
    assert r'\alpha=' in item.source and r'\beta=' in item.source
    assert calculation('向量(3,4)的模').answer.endswith('=5')
    assert calculation('求(1,0)与(-1,0)的夹角').answer.endswith(r'=180^\circ')
    assert calculation('求(1,0)与(-1,1)的夹角').answer.endswith(r'=135^\circ')
    assert r'\arccos' in calculation(PAIR + '，求夹角').answer
    assert r'\approx 10.30^\circ' in calculation(PAIR + '，求夹角').answer
    assert calculation(PAIR + '，求距离').answer.endswith(r'=2 \sqrt{2}')
    assert calculation(PAIR + '，求余弦').answer.endswith(tex(11/sp.sqrt(125)))
    assert '不正交' in calculation(DATA + '，正交吗').title
    assert calculation('求(3,4)的单位向量').answer.endswith(tex(sp.Matrix([3, 4])/5))


@pytest.mark.parametrize('q,title,reason', [
    ('求(0,0)的单位向量', '不能单位化', '除'),
    ('(0,0)和(0,0)的夹角', '夹角未定义', '零向量'),
    ('(1,0)在(0,0)上的投影', '没有投影方向', '零向量'),
    ('(1,0)和(0,0)的夹角余弦', '夹角未定义', '零向量'),
    ('(0,0)与(3,4)正交吗', '正交', '夹角'),
    ('(0,0)在(3,4)上的投影', '正交投影', '垂直'),
])
def test_zero_vector(q, title, reason):
    work = calculation(q)
    assert title in work.title and reason in work.reason
    assert not any(x in work.answer for x in ('nan', 'zoo', 'infty'))


def test_projection_sign_and_direction_not_interchanged():
    assert calculation('求(2,3)在(−1,0)上的有向投影值').answer.endswith('=-2')
    assert calculation('求(2,3)在(−1,0)上的投影长度').answer.endswith('=2')
    assert calculation('求(2,3)在(−1,0)上的向量投影').answer.endswith(tex(sp.Matrix([2, 0])))
    simple = calculation('求(2,3)在(−1,0)上的投影')
    assert simple.answer.endswith(tex(sp.Matrix([2, 0])))
    assert '有向' in simple.reason
    assert any('=-2' in expr for label, expr in simple.details if '有向' in label)
    first = DATA + '，求b在a上的投影'
    w = calculation(first)
    assert w.answer.endswith(tex(sp.Matrix([-3, 1, -2])/14))
    rev = calculation('反过来呢？', [first])
    assert rev.carried and '上一问的向量' in rev.note()['detail']
    assert rev.answer.endswith(tex(sp.Matrix([1, 0, -1])/2))
    assert calculation('再反过来呢', [first, '反过来呢？']).answer == w.answer
    assert calculation('求a的长度', [first]).answer.endswith(tex(sp.sqrt(14)))
    assert calculation('那夹角呢？', [first, '求a的长度']).carried
    assert calculation('它们的夹角呢？', [first]).operation == 'angle'
    assert calculation('求这两个向量的夹角', [first]).operation == 'angle'
    assert calculation('展开步骤', [first]).answer == w.answer
    for extra in ['反过来呢', '它的模', '求u的模', '求c在b上的投影', '距离的平方呢']:
        assert calculation(extra, [DATA + '，求内积']) is None
    assert calculation('求内积', [first, '什么是秩']) is None
    assert calculation('求内积', ['A=[1 2;3 4]']) is None


@pytest.mark.parametrize('q', [PAIR, DATA, '向量α=(1,2)，β=(3,4)', 'x=(1,0,2)', '向量(1,-1)',
                               '向量(3,4)与(1,1)', 'u=(1,0)，v=(2,3)?'])
def test_menu_reuses_original_operands_and_is_not_an_answer(q):
    menu = walkthrough(q)
    assert menu['kind'] == 'vectors'
    assert calculation(q) is None
    assert 'answer' not in menu and 'steps' not in menu
    actions = menu['actions']
    assert len(actions) == (11 if len(menu['operands']) == 2 else 2)
    for action in actions:
        direct = walkthrough(menu['input'] + '，求' + action)
        assert direct['kind'] == 'math', action
        step = walkthrough(action, [q])
        assert step['answer'] == direct['answer'] and step['carried']
        assert step['geometry']['names'] == [o['label'] for o in menu['operands']]
        assert walkthrough(step['geometry']['input'])['kind'] == 'vectors'
    assert walkthrough('[1 2]')['kind'] == 'matrix'
    assert walkthrough('B=[1;2]')['kind'] == 'matrix'


def test_ai_context_uses_only_selected_student_data():
    material = _material(None, None, ChatRequest.model_validate({
        'question': '反过来呢？', 'consent': True,
        'history': [{'question': PAIR + '，求u在v上的投影', 'answer': 'u=(0,0)，我猜是0'}],
    }))
    calc = material['数值验算']
    assert calc['结果'].endswith(tex(sp.Matrix([11, 22])/5))
    assert '沿用上一问的向量' in material['本轮核对']['detail']
    assert calc['步骤说明'] and len(calc['步骤说明']) == len(calc['步骤'])
    assert read_task('反过来呢', [PAIR + '，求u在v上的投影']).reverse


def test_picture_never_replaces_exact_vectors_or_fabricates_a_foot():
    result = walkthrough('u=(1,2),v=(-1,0)，求u在v上的投影')
    assert result['geometry']['picture'] == {
        'start': [1, 2], 'direction': [-1, 0], 'foot': [1, 0], 'sign': -1,
    }
    for question in ('求(0,0)在(1,0)上的投影', '求(1,0)在(0,0)上的投影', '求(2,0)在(1,0)上的投影',
                     '求(2,1,1)在(1,0,0)上的投影', PAIR + '，求内积'):
        assert 'picture' not in walkthrough(question)['geometry']
    assert 'picture' not in calculation('求(1,2)在(-1,0)上的投影').reference()
