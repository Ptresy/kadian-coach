"""The UI must not infer any missing values or reveal basis cardinality."""
import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.curriculum import list_exercises
from coach.engine import generate_variant, get_exercise
from coach.answer_grid import grid_shape
from coach.math_input import read_variant
from coach.variant_reading import expected_shape


def test_every_grid_matches_the_generated_task_and_round_trips_without_labels():
    grids = basis = 0
    for q in list_exercises():
        key = q['id']
        shape = grid_shape(key)
        if not shape:
            assert q['kind'] in ('det','rank','assumption') or get_exercise(key)['_check']['mode']=='exact'
            continue
        grids += 1
        r, c = shape
        assert 1 <= r <= 4 and (c is None or 1 <= c <= 4)
        if c is None:
            basis += 1
            assert get_exercise(key)['_check']['mode']=='basis'
        for seed in (3,17,65):
            payload = generate_variant(key,seed)
            spec = payload['answer'] if isinstance(payload['answer'], dict) else None
            if spec and spec['mode']=='spectrum':
                assert shape == (1, len(spec['matrices']['A']))
            else:
                assert expected_shape(q,spec) == shape
            for width in ([c] if c else range(1,r+1)):
                text = str([[i + j * 2 for j in range(width)] for i in range(r)])
                reading = read_variant(payload,text)
                assert reading.layout == f'{r} 行 × {width} 列'
    assert (grids,basis) == (47,5)
    assert grid_shape('no-such-exercise') is None


@pytest.mark.parametrize('key, answer, shape', [
    ('det-01', '5', None),
    ('product-01', '[[4,6],[1,3]]', [2,2]),
    ('linear-systems-01', '1,2', [2,1]),
    ('eigenvalues-01', '1,3', [1,2]),
    ('basis-dimension-01', '[[1,0],[0,1],[1,1]]',[3,None]),
])
def test_only_public_dimensions_are_returned_on_issue_and_resume(tmp_path, key, answer, shape):
    with TestClient(create_app(tmp_path, testing=True)) as c:
        c.headers.update({'Authorization':'Bearer '+c.post('/api/auth/guest',json={'name':'测试'}).json()['token']})
        run=c.post('/api/sessions',json={'exercise_id':key,'steps':[answer]}).json()
        assert run['diagnosis']['goal_reached']
        fresh=c.post('/api/sessions/'+run['id']+'/variant',json={}).json()
        resumed=c.get('/api/variants').json()[0]
        assert fresh==resumed
        assert 'answer' not in fresh and '_check' not in fresh
        assert fresh.get('grid_shape')==shape and fresh['attempts']==0
        assert ('grid_shape' in fresh)==bool(shape)


def test_a_well_formed_grid_cannot_replace_the_column_space_check():
    from coach.engine import check_answer
    spec = get_exercise('basis-dimension-01')['_check']
    assert not check_answer(spec, '[[1,1],[0,1],[1,1]]')
    assert check_answer(spec, '[[1,1],[0,1],[1,2]]')
