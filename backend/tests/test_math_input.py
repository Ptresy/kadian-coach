"""Translate familiar notation without using the numerical key to guess intent."""
import pytest

from coach.curriculum import get_exercise
from coach.course_exercises import check_course_answer
from coach.engine import diagnose, parse_value


@pytest.mark.parametrize('key,text,reading', [
    ('linear-systems-01', 'x = (1, 2)ᵀ', 'x=[[1],[2]]'),
    ('linear-systems-01', 'x = [[1,2]]^T', 'x=[[1],[2]]'),
    ('linear-systems-01', r'x=\begin{bmatrix}1&2\end{bmatrix}^T', 'x=[[1],[2]]'),
    ('linear-systems-01', r'x=\left(1,2\right)^{\top}', 'x=[[1],[2]]'),
    ('linear-systems-01', '(1，2)', 'x=[[1],[2]]'),
    ('linear-systems-01', '1，2', 'x=[[1],[2]]'),
    ('linear-systems-01', 'x=[1;2]', 'x=[[1],[2]]'),
    ('linear-systems-01', 'x₁=1，x₂=2', 'x=[[1],[2]]'),
    ('linear-systems-01', 'x_2=2;x_{1}=1', 'x=[[1],[2]]'),
    ('linear-systems-01', 'x1=1 x2=2', 'x=[[1],[2]]'),
    ('linear-systems-01', '解为 x1=1、x2=2。', 'x=[[1],[2]]'),
    ('linear-systems-02', 'x=(1,1/3,5/3)^T', 'x=[[1],[1/3],[5/3]]'),
    ('eigenvectors-01', 'v=(2,2)^T', 'v=[[2],[2]]'),
    ('eigenvectors-01', '（−１，−１）', 'v=[[-1],[-1]]'),
    ('eigenvectors-01', 'v = [2/3,2/3]', 'v=[[2/3],[2/3]]'),
    ('eigenvalues-01', 'λ=3,1', 'L=[[3,1]]'),
    ('eigenvalues-01', 'λ₁=3, λ₂=1', 'L=[[3,1]]'),
    ('eigenvalues-01', r'\lambda_{2}=1,\lambda_{1}=3', 'L=[[3,1]]'),
    ('eigenvalues-01', '特征值为1、3', 'L=[[1,3]]'),
    ('eigenvalues-01', '1，3', 'L=[[1,3]]'),
    ('eigenvalues-04', 'c=(1,-9,26,-24)', 'c=[[1,-9,26,-24]]'),
    ('positive-definite-02', '(1,0,1)', 'n=[[1,0,1]]'),
    ('linear-systems-03', 'r=(1,2)', 'r=[[1,2]]'),
    ('orthogonality-02', 'p=[1,2]', 'p=[[1],[2]]'),
    ('quadratic-form-01', 'S=[2 3;3 4]', 'S=[[2,3],[3,4]]'),
    ('quadratic-form-01', 'S=(2,3; 3,4)', 'S=[[2,3],[3,4]]'),
    ('product-01', 'AB＝［4 6；1 3］', 'A*B=[[4,6],[1,3]]'),
    ('row-01', 'A=[1,2;0,1]', 'A=[[1,2],[0,1]]'),
])
def test_forms_are_read_consistently(key, text, reading):
    exercise = get_exercise(key)
    result = diagnose(exercise, [text])
    assert result['goal_reached'], (text, result)
    assert result['steps'][0]['text'] == text
    assert result['steps'][0].get('interpreted_as') == reading
    if exercise['kind'] == 'course':
        assert check_course_answer(exercise['_check'], text)


@pytest.mark.parametrize('key,text', [
    ('linear-systems-01', 'x=[[1,2]]'),
    ('linear-systems-01', 'x1=2,x2=1'),
    ('linear-systems-01', 'x=(2,1)'),
    ('linear-systems-01', 'x1=1,x1=2'),
    ('linear-systems-01', 'x1=1,x3=2'),
    ('linear-systems-01', 'x1=1,x2=2,x3=0'),
    ('linear-systems-01', 'y1=1,y2=2'),
    ('linear-systems-01', 'x=(1,2))'),
    ('linear-systems-01', 'x=[1,2)'),
    ('linear-systems-01', 'x=(1,2)^2'),
    ('linear-systems-01', 'x=(1,2)≈'),
    ('linear-systems-01', 'x=(1,2)或(2,1)'),
    ('linear-systems-01', 'x=1, 2,'),
    ('linear-systems-01', 'x=1,,2'),
    ('linear-systems-01', 'x=(1,2,3)'),
    ('linear-systems-01', 'x=[1;2]^T'),
    ('eigenvectors-01', '(0,0)^T'),
    ('eigenvalues-01', 'λ1=1,λ1=3'),
    ('eigenvalues-01', 'λ=1,1,3'),
    ('eigenvalues-01', 'λ=3'),
    ('eigenvalues-01', 'v=(1,3)'),
    ('eigenvalues-04', 'c=(1,-9,26,-24)^T'),
    ('product-01', 'BA=[4,6;1,3]'),
    ('product-01', '[4 6;1 3;]'),
    ('product-01', '[4 6;1 3] = [4 6;1 3]'),
    ('product-01', '[4 6,1 3]'),
    ('product-01', '[4 6;1]'),
    ('product-01', '[4;6;1;3]'),
    ('product-01', '[4;6;1;3]^T'),
    ('product-01', r'\begin{vmatrix}4&6\\1&3\end{vmatrix}'),
    ('product-01', r'\begin{pmatrix}4&6\\1&3\end{bmatrix}'),
    ('rank-01', '₁'), ('det-01', '1₀/2'), ('det-01', '(1,5)'),
])
def test_do_not_fix_bad_math_by_inference(key, text):
    exercise = get_exercise(key)
    assert not diagnose(exercise, [text])['goal_reached']
    if exercise['kind'] == 'course':
        assert not check_course_answer(exercise['_check'], text)


def test_no_implicit_vector_or_unsafe_subscripts_in_generic_scalar_parser():
    for text in ['1,2','[1,2]','3₂','₁','4#5','1_0']:
        with pytest.raises(ValueError):
            parse_value(text)


def test_shorthand_still_reports_previous_mistakes_and_maintains_equalities():
    ex=get_exercise('linear-systems-02')
    chain=diagnose(ex,['x=(1,2,0)', '=(1,1,1)'])
    assert chain['first_issue']==1 and chain['status']=='needs_revision'
    correct=diagnose(ex,['x=(1,1,1)', '=(1,1,1)ᵀ'])
    assert correct['goal_reached']
    mixed=diagnose(ex,['1=2','x₃=1, x₂=1, x₁=1'])
    assert mixed['first_issue']==0 and mixed['final_check']['correct']


@pytest.mark.parametrize('key,steps,ok', [
    ('linear-systems-01', ['x1=1', 'x₂=2'],True),
    ('linear-systems-01', ['x_2=2', 'x_{1}=1'],True),
    ('linear-systems-01', ['x1=1', 'x1=2'],False),
    ('linear-systems-01', ['x1=1'],False),
    ('linear-systems-01', ['x1=1', '没问题', 'x2=2'],False),
    ('linear-systems-01', ['x1=1', 'x2=4'],False),
    ('linear-systems-02', ['x1=1', 'x2=1', 'x3=1'], True),
    ('eigenvalues-01', ['λ₁=1',r'\lambda_2=3'],True),
    ('eigenvalues-01', ['λ₁=1', 'λ₂=3', 'λ₃=3'],False),
])
def test_collect_contiguous_numbered_components(key,steps,ok):
    result=diagnose(get_exercise(key),steps)
    assert result['goal_reached'] is ok, result
    assert [s['text'] for s in result['steps']]==steps
    if ok:
        assert result['steps'][-1]['interpreted_as'].endswith(']]')
        assert all(s['status']=='narration' for s in result['steps'][:-1])


def test_format_retry_does_not_charge_first_attempt_or_overwrite_history(tmp_path):
    from fastapi.testclient import TestClient
    from coach.app import create_app
    from coach.storage import Variant

    with TestClient(create_app(data_dir=tmp_path, testing=True)) as api:
        guest=api.post('/api/auth/guest',json={'name':'验证'}).json()
        api.headers['Authorization']='Bearer '+guest['token']
        s=api.post('/api/sessions',json={'exercise_id':'det-01','steps':['5']}).json()
        v=api.post('/api/sessions/'+s['id']+'/variant',json={}).json()
        path='/api/variants/'+v['id']+'/answer'
        for bad in ['det(A)=', '1/0', 'a number?', 'rank(A)=5', '  ', '5=5']:
            resp=api.post(path,json={'answer':bad})
            assert resp.status_code==422 and '不计' in resp.json()['detail'], resp.text
        state=api.get('/api/variants').json()[0]
        assert state['first_correct'] is None and state['attempts']==0
        with api.app.state.db() as db:
            item=db.get(Variant,v['id'])
            assert not item.submissions
            expected=item.payload['answer']
        submitted='所以 |A|＝'+expected+'。'
        good=api.post(path,json={'answer':submitted}).json()
        assert good['first_correct'] and good['correct'] and good['attempts']==1
        assert submitted in str(api.get('/api/export').json()['variants'][0]['submissions'])


@pytest.mark.parametrize('source,form', [
    ('det-01','答案：|A|＝{}。'), ('det-03','det A={}'), ('rank-01','r(A)={}'),
    ('rank-01','秩为{}'), ('row-01','A={}'), ('product-01','AB={}'),
    ('inverse-01','{}'), ('product-06','{}'),
])
def test_generated_numeric_work_compares_against_variant_not_source(source, form):
    from coach.engine import check_answer, generate_variant
    from coach.math_input import variant_expression
    for seed in range(15):
        payload=generate_variant(source,seed)
        answer=payload['answer']
        value=answer[2:-2] if source=='product-06' else answer
        expression=variant_expression(payload,form.format(value))
        assert check_answer(answer,expression)


@pytest.mark.parametrize('text,description', [
    ('x₁=1,x₁=2', '同一个下标'),
    ('x2=1,x3=2', '分量编号'),
    ('v=(1,2)', '等号左边'),
    ('x=', '完整'),
])
def test_specific_retry_advice(text, description):
    from coach.engine import generate_variant
    from coach.math_input import FormatIssue, variant_expression
    with pytest.raises(FormatIssue,match=description):
        variant_expression(generate_variant('linear-systems-01', 2),text)
