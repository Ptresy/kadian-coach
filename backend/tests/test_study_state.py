"""The phone refresh should match the individual public views with one authentication."""

import secrets
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from coach.app import create_app
from coach.storage import Document, LearningSession, now


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        yield c


def guest(client):
    start = client.post('/api/auth/guest', json={'name': '同学'}).json()
    return {'Authorization': 'Bearer ' + start['token']}, start['user']['id']


def compared(client, headers):
    def read(path):
        response = client.get('/api/' + path, headers=headers)
        assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
        return response.json()

    result = read('study-state')
    assert result == {key: read(key) for key in ('progress', 'sessions', 'variants', 'documents')}
    for item in result['sessions']:
        assert not set(item).intersection({'steps', 'hints', 'events', 'appeals', 'revisions'})
    for item in result['variants']:
        assert not set(item).intersection({'answer', 'submissions'})
    for item in result['documents']:
        assert set(item) == {'id', 'name', 'pages', 'created_at'}
    return result


def test_authenticated_refresh_matches_each_view_after_mutations(client):
    assert client.get('/api/study-state').status_code == 401
    a, owner = guest(client)
    b, _ = guest(client)
    empty = compared(client, a)
    assert not empty['progress']['sessions']
    s = client.post(
        '/api/sessions', headers=a, json={'exercise_id': 'det-01', 'input_mode': 'text', 'steps': ['det(A)=11']}
    ).json()
    path = '/api/sessions/' + s['id']
    assert client.post(path + '/hints', headers=a, json={'level': 1}).is_success
    before = compared(client, a)
    assert before['progress']['hint_count'] == 1
    assert client.post(
        path + '/revise', headers=a, json={'steps': ['det(A)=5'], 'expected_revision': 0}
    ).is_success
    v = client.post(path + '/variant', headers=a, json={}).json()
    assert client.post('/api/variants/' + v['id'] + '/answer', headers=a, json={'answer': '9999'}).is_success
    sample = client.post(
        '/api/sessions',
        headers=a,
        json={'exercise_id': 'det-01', 'input_mode': 'sample', 'steps': ['det(A)=5']},
    ).json()
    assert client.post('/api/sessions/' + sample['id'] + '/variant', headers=a, json={}).is_success
    with client.app.state.db() as db:
        db.add(Document(owner_id=owner, name='例题.pdf', path='unused', pages=['private text']))
        db.commit()
    study = compared(client, a)
    assert study['progress']['independent_attempted'] == study['progress']['sessions'] == 1
    assert study['progress']['corrected'] == 1
    assert len(study['sessions']) == 2
    assert sorted(v['teaching_example'] for v in study['variants']) == [False, True]
    assert study['documents'][0]['pages'] == 1
    assert compared(client, b) == empty
    user = {'username': 'reader', 'password': secrets.token_urlsafe(18)}
    assert client.post('/api/auth/register', headers=a, json=user).is_success
    token = client.post('/api/auth/login', json=user).json()['token']
    other_device = {'Authorization': 'Bearer ' + token}
    assert compared(client, other_device) == study
    assert client.delete(path, headers=other_device).is_success
    cleared = compared(client, a)
    assert len(cleared['sessions']) == len(cleared['variants']) == 1
    assert cleared['progress'] == empty['progress']


def test_progress_includes_old_attempts_beyond_the_history_window_without_n_plus_one(client):
    h, owner = guest(client)
    first = client.post(
        '/api/sessions', headers=h, json={'exercise_id': 'det-01', 'input_mode': 'text', 'steps': ['5']}
    ).json()
    assert client.post('/api/sessions/' + first['id'] + '/variant', headers=h, json={}).is_success
    when = now()
    with client.app.state.db() as db:
        engine = db.get_bind()
        for i in range(222):
            # Identical timestamps exercise the deterministic ordering as well.
            db.add(
                LearningSession(
                    id=f'{i:032d}',
                    owner_id=owner,
                    exercise_id='det-01',
                    steps=['5'],
                    input_mode='sample' if i % 2 else 'text',
                    diagnosis=first['diagnosis'],
                    created_at=when,
                    updated_at=when + timedelta(seconds=i // 4),
                )
            )
        db.commit()
    selects = []

    def track(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith('SELECT'):
            selects.append(statement)

    event.listen(engine, 'before_cursor_execute', track)
    try:
        response = client.get('/api/study-state', headers=h)
    finally:
        event.remove(engine, 'before_cursor_execute', track)
    assert response.is_success
    assert len(selects) == 5  # token, user, sessions, variants and documents
    full = compared(client, h)
    assert response.json() == full
    assert len(full['sessions']) == 200 and full['progress']['sessions'] == 112
    assert first['id'] not in [row['id'] for row in full['sessions']]
    assert full['variants'][0]['session_id'] == first['id']
