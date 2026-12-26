"""A manual site-side calculation does not contact a provider or submit a draft."""

import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach import cloud_review
from coach.tutor_math import calculation
from coach.tutor_walkthrough import walkthrough

URL = '/api/ai-chat/check'


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW', '0')

    def forbidden(*args, **kwargs):
        pytest.fail('a site calculation must never reserve quota or contact a provider')

    monkeypatch.setattr(cloud_review, '_completion', forbidden)
    monkeypatch.setattr(cloud_review, '_reserve', forbidden)
    with TestClient(create_app(tmp_path, testing=True)) as client:
        token = client.post('/api/auth/guest', json={}).json()['token']
        assert client.post(URL, json={'question': '求 [1 2;3 4] 的秩'}).status_code == 401
        client.headers['Authorization'] = 'Bearer ' + token
        yield client


def test_site_check_works_without_ai_and_is_not_saved_as_a_turn_or_grade(site):
    c = site
    before = c.get('/api/progress').json()
    quota = c.get('/api/ai-chat').json()
    reply = c.post(URL, json={'question': '求 [1 2;3 4] 的逆矩阵'}).json()
    assert reply['kind'] == 'math' and reply['title'] == '逆矩阵' and reply['frames']
    assert 'begin{pmatrix}' in reply['answer']
    assert c.get('/api/ai-chat').json() == quota
    assert c.get('/api/progress').json() == before
    assert c.get('/api/sessions').json() == []


def test_draft_checks_respect_scope_and_handle_omissions(site):
    for steps, state in [(['5'], 'ok'), (['det(A)=3'], 'issue'), (['不确定'], 'pending')]:
        body = {'context': {'exercise_id': 'det-01', 'steps': steps}}
        reply = site.post(URL, json=body).json()
        assert reply['kind'] == 'draft' and reply['check']['state'] == state
        assert 'answer' not in reply and 'expected' not in str(reply)
    assert site.get('/api/sessions').json() == []


@pytest.mark.parametrize(
    'body',
    [
        {},
        {'question': ' '},
        {'question': 'x' * 801},
        {'previous': 'x'},
        {'question': 'q', 'history': []},
        {'question': 'q', 'consent': True},
        {'context': {'exercise_id': 'det-01', 'steps': []}},
        {'context': {'exercise_id': 'det-01', 'steps': ['a']}, 'question': 'q'},
        {'context': {'exercise_id': 'det-01', 'steps': ['a']}, 'previous': 'q'},
        {'context': {'exercise_id': 'no-such-exercise', 'steps': ['1']}},
        {'context': {'exercise_id': 'det-01', 'steps': ['b' * 801]}},
        {'context': {'exercise_id': 'det-01', 'steps': ['b' * 760] * 4}},
        {'context': {'attempt_id': '0' * 32, 'index': 1, 'steps': ['A']}},
    ],
)
def test_reject_mixed_requests_private_papers_and_invalid_bounds(site, body):
    assert site.post(URL, json=body).status_code == 422


def test_prior_question_must_be_supplied_and_resolved_before_it_can_be_used(site):
    q = '那它的逆呢'
    assert site.post(URL, json={'question': q}).json()['kind'] == 'unsupported'
    result = site.post(URL, json={'question': q, 'previous': '求 A=[1 2;0 1] 的秩'}).json()
    assert result['kind'] == 'math' and result['carried'] and '-2' in result['answer']


@pytest.mark.parametrize(
    'question',
    [
        '只提示，求 [1 2;3 4] 的逆矩阵',
        '不要直接给答案，求 [1 2;3 4] 的行列式',
        '求 [1 2;3] 的秩',
        '求 [a 2;3 4] 的逆',
        '解 x*y=1, x+y=3',
        '求 [1 2;3 4] 的逆和秩',
        '猜一下我在想什么',
    ],
)
def test_no_accidental_answer_to_unsupported_or_hint_only_requests(question):
    assert walkthrough(question) == {'kind': 'unsupported'}


@pytest.mark.parametrize(
    'question,shape,split,expected',
    [
        ('求 [1 2;3 4] 的逆矩阵', (2, 4), 2, [['1', '0', '-2', '1'], ['0', '1', '3/2', '-1/2']]),
        ('求 [0 2;1 3] 的秩', (2, 2), 0, [['1', '0'], ['0', '1']]),
        ('求 [1 2 3;2 4 6] 的行最简形', (2, 3), 0, [['1', '2', '3'], ['0', '0', '0']]),
        ('x+y=3, 2x+3y=8', (2, 3), 2, [['1', '0', '1'], ['0', '1', '2']]),
        ('x+y=3, 2x+2y=5', (2, 3), 2, [['1', '1', '3'], ['0', '0', '-1']]),
        ('x+y=3, 2x+2y=6', (2, 3), 2, [['1', '1', '3'], ['0', '0', '0']]),
    ],
)
def test_replay_starts_at_the_actual_input_and_changes_only_declared_rows(question, shape, split, expected):
    result = walkthrough(question)
    assert result['answer'] == calculation(question).answer
    frames = result['frames']
    assert 1 < len(frames) <= 21 and frames[0]['changed'] == [] and result['split'] == split
    assert frames[-1]['rows'] == expected
    for frame in frames:
        assert len(frame['rows']) == shape[0] and all(len(row) == shape[1] for row in frame['rows'])
    for old, new in zip(frames, frames[1:]):
        assert new['caption'] and new['action']
        assert [i for i, (a, b) in enumerate(zip(old['rows'], new['rows'])) if a != b] == sorted(new['changed'])


@pytest.mark.parametrize(
    'question,n',
    [
        ('求 [1 2;3 4] 的行列式', 2),
        ('求 [1 2 3;0 4 5;6 7 8] 的行列式', 3),
        ('计算 [1 2;3 4] × [2;1]', 2),
        ('A=[1 2;0 1]，B=[2 0;1 3]，求 BA', 4),
        ('A=[1 2;3 4] 求迹', 1),
        ('求 [1 0;0 2] 的特征值', 1),
    ],
)
def test_other_operations_explain_each_cofactor_or_entry(question, n):
    result = walkthrough(question)
    assert result['kind'] == 'math' and result['answer'] == calculation(question).answer
    assert len(result['details']) == n
    for item in result['details']:
        assert item['caption'] and item['action']
