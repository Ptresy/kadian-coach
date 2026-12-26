"""Short forms must recover the requested value without inventing missing reasoning."""
import pytest

from coach.curriculum import get_exercise
from coach.engine import diagnose, merge_semantic
from coach.process_coach import explain


def review(key, *work):
    exercise = get_exercise(key)
    checked = explain(exercise, diagnose(exercise, list(work)))
    assert [s['text'] for s in checked['steps']] == list(work)
    assert [s['index'] for s in checked['steps']] == list(range(len(work)))
    return checked


@pytest.mark.parametrize('key,work,process', [
    ('det-01', ['5'], 'result_only'),
    ('det-01', ['=5'], 'result_only'),
    ('det-01', ['答案：5。'], 'result_only'),
    ('det-01', ['所以，|A|＝５'], 'result_only'),
    ('det-01', [r'$\boxed{\frac{10}{2}}$'], 'result_only'),
    ('det-01', ['∴ det A = 5'], 'result_only'),
    ('det-01', ['8−3=5'], 'supported'),
    ('det-01', ['2×4−3×1'], 'supported'),
    ('det-01', ['2×4−3×1', '=8−3', '=5'], 'supported'),
    ('det-01', ['|A|=2×4-3×1', '=5'], 'supported'),
    ('det-01', ['det(A)', '=8-3=5'], 'supported'),
    ('det-01', ['先沿第一行展开', '5'], 'result_only'),
    ('det-04', ['4×3+2×0=12'], 'coincidence'),
    ('product-01', ['[[4,6],[1,3]]'], 'result_only'),
    ('product-01', ['所以 AB＝[[4,6],[1,3]]。'], 'result_only'),
    ('product-06', ['7'], 'result_only'),
    ('product-06', ['AB = 7'], 'result_only'),
    ('product-06', ['[[7]]'], 'result_only'),
    ('rank-01', ['r(A)=1'], 'result_only'),
    ('rank-01', ['秩为1'], 'result_only'),
    ('rank-01', ['１'], 'result_only'),
    ('inverse-01', ['不能'], 'result_only'),
    ('inverse-01', ['不一定'], 'result_only'),
    ('row-01', ['[[1,2],[0,1]]'], 'result_only'),
    ('row-01', ['A=[[1,2],[0,1]]'], 'result_only'),
    ('row-01', ['R2-2R1→R2', '[[1,2],[0,1]]'], 'supported'),
    ('row-01', ['r₂=r₂−2r₁', '[[1,2],[0,1]]'], 'supported'),
    ('row-05', ['R2←R2-2R1', '[[1,2,3],[0,1,2]]'], 'supported'),
    ('determinant-properties-01', ['det(A)=8'], 'result_only'),
    ('determinant-properties-01', ['8'], 'result_only'),
    ('determinant-properties-04', ['所以 d=1/2', '=0.5'], 'result_only'),
    ('linear-systems-01', ['[[1],[2]]'], 'result_only'),
    ('linear-systems-01', ['解为 [[1],[2]]'], 'result_only'),
    ('linear-systems-02', ['x=[[1],[2],[0]]', '=[[1],[4/2],[0]]'], 'result_only'),
    ('eigenvalues-01', ['[[3,1]]'], 'result_only'),
])
def test_supported_concise_submissions(key, work, process):
    result = review(key, *work)
    assert result['goal_reached'] and result['status'] == 'verified', result
    assert result['coach']['process'] == process
    assert result['first_issue'] is None


@pytest.mark.parametrize('key,work,where,kind', [
    ('det-01',['6'],0,'unclassified'),
    ('det-01',['2*4+3*1=11'],0,'sign'),
    ('det-01',['8−3=6'],0,'arithmetic'),
    ('det-01',['det(A)=8-3','=4'],1,'arithmetic'),
    ('det-01',['2*4-3*1','=8-2','=5'],1,'arithmetic'),
    ('row-01',['[[1,2],[0,2]]'],0,'unclassified'),
    ('row-01',['R2=R2+2R1','[[1,2],[0,1]]'],0,'row'),
    ('product-01',['[[4,5],[1,3]]'],0,'cell'),
    ('rank-01',['秩为2'],0,'unclassified'),
    ('eigenvectors-01',['[[0],[0]]'],0,'zero_vector'),
    ('linear-systems-01',['[[2],[1]]'],0,'unclassified'),
    ('determinant-properties-04',['d=1/2','=0.6'],1,'unclassified'),
])
def test_skips_do_not_bypass_a_known_error(key, work, where, kind):
    result = review(key, *work)
    assert result['status'] == 'needs_revision' and not result['goal_reached'], result
    assert result['first_issue'] == where and result['coach']['kind'] == kind
    assert all(s['status']=='dependent' for s in result['steps'][where+1:])


@pytest.mark.parametrize('key,work', [
    ('det-01', ['5=5']), ('det-01', ['1+4=5']), ('det-01',['2+2=4']),
    ('det-01', ['det(A)']), ('det-01', ['|A|=det(A)']),
    ('det-01', ['rank(A)=5']), ('det-01', ['5 # 6']), ('det-01', ['5或6']),
    ('det-01', ['答案不是5']), ('det-01', ['5？']), ('det-01', ['x=5']),
    ('det-01', ['5=']), ('det-01', ['=']), ('det-01', ['5==5']),
    ('det-01', ['5=6=5']), ('det-01', ['5,6']), ('det-01', ['约等于5']),
    ('det-01', ['1+1=2','=5']), ('det-01', ['错误未处理','5']),
    ('det-01', ['det(A)=8-3', '=6','=5']), ('det-01', ['5','7']),
    ('row-01',['A=[[1,2],[2,5]]']), ('row-01',['R2 ← R2 − 2R1']),
    ('row-01',['[[1,2],[2,5]]']), ('row-01',['R1 ← R1 − 2R2','[[1,2],[0,1]]']),
    ('inverse-01',['不可逆']), ('inverse-01',['A肯定不可逆']),
    ('rank-01',['det(A)=1']), ('determinant-properties-01', ['d=det(A)']),
    ('determinant-properties-02',['det(A)=-18']),
    ('linear-systems-01',['x=x']), ('linear-systems-01',['[[1,2]]']),
    ('product-01',['BA=[[4,6],[1,3]]']),
    ('product-06',['BA=7']), ('product-06',['8']), ('product-01',['4']),
])
def test_no_completion_from_unsupported_or_contradictory_work(key, work):
    result = review(key, *work)
    assert not result['goal_reached'] and result['status'] != 'verified', result


def test_unlinked_scratch_does_not_count_as_an_expansion():
    result = review('det-01', '2*4+3*1=11', 'det(A)=5')
    assert result['coach']['process']=='gap'
    assert review('det-01', '3+2=5', '5')['coach']['process']=='gap'


def test_unverified_work_has_independent_final_feedback():
    for line in ['det(A)=11','由我的定理必然成立']:
        result=review('det-01', line, '5')
        assert not result['goal_reached'] and result['first_issue']==0
        assert result['final_check']=={'index':1,'correct':True}
        assert result['steps'][1]['interpreted_as']=='det(A)=5'
        assert result['steps'][0]['status'] in ('incorrect','uncertain')
    wrong=review('det-01','det(A)=11','7')
    assert wrong['final_check']=={'index':1,'correct':False}
    assert 'final_check' not in review('det-01','det(A)=11','随便写5')
    assert 'final_check' not in review('det-01','det(A)=11','9=5')


def test_model_disagreement_never_promotes_short_input():
    d = diagnose(get_exercise('det-01'),['5'])
    assert d['steps'][0]['interpreted_as']=='det(A)=5'
    conflict=merge_semantic(d,{'steps':[{'index':0,'status':'incorrect'}]})
    assert conflict['status']=='uncertain' and not conflict['goal_reached']


@pytest.mark.parametrize('key,work', [
    ('eigenvectors-01', ['v=[[1],[1]]', '=[[2],[2]]']),
    ('linear-systems-02', ['x=[[1],[0],[2]]', '=[[1],[1],[1]]']),
    ('eigenvalues-01', ['[[1,3]]', '=[[3,1]]']),
])
def test_continuing_an_equality_requires_the_same_value(key, work):
    assert review(key, work[0])['goal_reached']
    assert review(key, work[1])['goal_reached']
    result = review(key, *work)
    assert result['first_issue'] == 1 and result['status'] == 'needs_revision'
    assert '等号' in result['steps'][1]['reason']


def test_decisive_yes_is_a_claim_not_a_format_issue():
    assert review('inverse-01', '能')['status'] == 'needs_revision'


def test_verified_final_alone_does_not_bypass_revision(tmp_path):
    from fastapi.testclient import TestClient
    from coach.app import create_app

    with TestClient(create_app(data_dir=tmp_path, testing=True)) as client:
        guest = client.post('/api/auth/guest', json={'name': '练习'}).json()
        client.headers['Authorization'] = 'Bearer ' + guest['token']
        steps = ['det(A)=11', '5']
        run = client.post('/api/sessions', json={'exercise_id': 'det-01', 'steps': steps}).json()
        base = '/api/sessions/' + run['id']
        assert run['diagnosis']['final_check'] == {'index': 1, 'correct': True}
        assert client.post(base + '/variant', json={}).status_code == 409
        revised = client.post(base + '/revise', json={'steps': ['5'], 'expected_revision': 0}).json()
        assert revised['diagnosis']['coach']['process'] == 'result_only'
        assert revised['diagnosis']['steps'][0]['interpreted_as'] == 'det(A)=5'
        assert 'final_check' not in revised['diagnosis']
        assert client.get(base).json()['revisions'][0]['steps'] == steps
        assert client.post(base + '/variant', json={}).status_code == 200
