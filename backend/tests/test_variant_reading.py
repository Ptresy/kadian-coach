"""A reading preview is not a grade, a hint or a stored submission."""

import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.engine import generate_variant
from coach.math_input import FormatIssue, read_variant, variant_expression
from coach.storage import Variant


def read(key, text):
    return read_variant(generate_variant(key, 104), text)


@pytest.mark.parametrize('key, text, reading, layout', [
    ('det-01', '行列式为 6−3 = 3', 'det(A)=3', '一个数'),
    ('rank-01', '秩为5', 'rank(A)=5', '一个数'),
    ('product-06', 'AB=4', 'A*B=[[4]]', '1 行 × 1 列'),
    ('product-01', 'AB=[4 3;2 1]', 'A*B=[[4,3],[2,1]]', '2 行 × 2 列'),
    ('inverse-01', '否', '不能', '能否求逆'),
    ('linear-systems-01', '解得 y=3,x=2', 'x=[[2],[3]]', '2 行 × 1 列'),
    ('eigenvectors-01', 'v=t(1,2),t≠0', 'v=t*[[1],[2]],t≠0', '参数表示'),
    ('positive-definite-01', 'Δ2=9,Δ1=7', 'm=[[7,9]]', '1 行 × 2 列'),
    ('eigenvalues-04', 't^3-5t+7', 'c=[[1,0,-5,7]]', '降幂系数'),
])
def test_preview_shows_the_student_input_in_the_grading_order(key, text, reading, layout):
    result = read(key, text)
    assert result.preview() == {'layout':layout,'reading':reading}
    assert result.expression == variant_expression(generate_variant(key, 104), text)


@pytest.mark.parametrize('key, text, hint', [
    ('det-01', '[[5]]', '只需一个数'),
    ('linear-systems-01', 'x=2', '2 行 × 1 列'),
    ('linear-systems-01', '[[2,1]]', '1 行 × 2 列'),
    ('linear-systems-02', '2,1', '3 行 × 1 列'),
    ('eigenvectors-01', '1,2,3', '2 行 × 1 列'),
    ('homogeneous-systems-03', '[[1],[2]]', '4 个分量'),
    ('diagonalization-01', '[[1],[2]]', '2 行 × 2 列'),
    ('orthogonality-03', '(1,2)', '3 行 × 1 列'),
    ('orthogonality-04', '(1,2,3)', '2 行 × 1 列'),
    ('linear-combination-04', '(2,1)', '3 行 × 1 列'),
    ('linear-systems-03', '[[2],[1]]', '1 行 × 2 列'),
    ('positive-definite-02', '1,2', '1 行 × 3 列'),
    ('quadratic-form-02', '[[1,0],[0,1]]', '3 行 × 3 列'),
    ('product-01', '[[1,0],[1,2],[0,0]]', '2 行 × 2 列'),
    ('product-06', '[[2,3]]', '1 行 × 1 列'),
])
def test_shape_issues_are_concrete_and_consistent(key, text, hint):
    payload = generate_variant(key, 104)
    for parser in (read_variant, variant_expression):
        with pytest.raises(FormatIssue, match=hint):
            parser(payload, text)


def test_never_compute_or_reveal_a_basis_width_in_preview():
    with pytest.raises(FormatIssue, match='花括号'):
        read('basis-dimension-01', 'v1=(0,0,0)')
    for source, label in [('{v1=(0,0,0)}', '3 行 × 1 列'), ('v1=(1,2,3),v2=(1,2,3)', '3 行 × 2 列')]:
        value = read('basis-dimension-01', source)
        assert value.layout == label
        assert '秩' not in str(value.preview())


def test_preview_round_trip_and_ownership_without_grading(tmp_path, monkeypatch):
    with TestClient(create_app(tmp_path, testing=True)) as api:
        def guest():
            return {'Authorization':'Bearer ' + api.post('/api/auth/guest', json={'name':'核对'}).json()['token']}
        owner, other = guest(), guest()
        api.headers.update(owner)
        s = api.post('/api/sessions', json={'exercise_id':'linear-systems-01','steps':['1,2']}).json()
        v = api.post('/api/sessions/' + s['id'] + '/variant', json={}).json()
        url = '/api/variants/' + v['id']
        before = api.get('/api/variants').json()
        progress = api.get('/api/progress').json()
        # A preview must not use the checker, even on an answer which happens to be correct.
        with monkeypatch.context() as ctx:
            ctx.setattr('coach.app.check_answer', lambda *args: pytest.fail('called grade on preview'))
            assert api.post(url+'/preview', headers=other, json={'answer':'1,2'}).status_code == 404
            for sample in ['1,2', 'x=9,y=9', '(-1/2,0)ᵀ']:
                res = api.post(url+'/preview', json={'answer':sample})
                assert res.status_code == 200 and res.headers['cache-control'] == 'no-store'
                assert set(res.json()) == {'reading','layout'}
            bad = {'answer':'[[1,2]]'}
            for path in ('/preview','/answer'):
                res = api.post(url+path, json=bad)
                assert res.status_code == 422 and '不计作答' in res.json()['detail']
            assert api.get('/api/variants').json() == before
            assert api.get('/api/progress').json() == progress
            with api.app.state.db() as db:
                saved = db.get(Variant, v['id'])
                assert not saved.submissions and saved.attempts == 0 and saved.first_correct is None
        # Right shape, wrong value still counts on explicit submission.
        first = api.post(url+'/answer', json={'answer':'0,0'}).json()
        assert first['attempts'] == 1 and not first['first_correct']
        api.post(url+'/preview', json={'answer':'1,2'}).raise_for_status()
        after = api.get('/api/variants').json()[0]
        assert after['attempts'] == 1 and after['first_correct'] is False
