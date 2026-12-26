"""Shared-network fairness without exercising a live service."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from coach import storage
from coach.app import create_app
from coach.request_budget import Busy, RequestBudget

SOURCE = 'school-network'
ORIGIN = 'https://appassets.androidplatform.net'


def test_verified_reads_share_network_but_not_one_students_allowance():
    limit = RequestBudget(clock=lambda: 0)

    def get(owner):
        receipt = limit.begin(SOURCE, '/api/study-state')
        limit.verified(receipt, owner, 'GET')

    for _ in range(240):
        get('first')
    with pytest.raises(Busy):
        get('first')
    for _ in range(240):
        get('second')
    for _ in range(119):
        get('third')
    with pytest.raises(Busy):
        get('third')
    # A separate network can still send requests. The owner cannot reset
    # an exhausted personal budget by changing networks or signing in again.
    limit.verified(limit.begin('other', '/api/me'), 'third', 'GET')
    with pytest.raises(Busy):
        limit.verified(limit.begin('other', '/api/me'), 'first', 'GET')


def test_writes_public_and_unverified_requests_keep_a_shared_cap():
    limit = RequestBudget(clock=lambda: 0)
    for i in range(80):
        limit.verified(limit.begin(SOURCE, '/api/sessions'), str(i), 'POST')
        limit.begin(SOURCE, '/api/health')
        limit.begin(SOURCE, '/api/me')
    with pytest.raises(Busy):
        limit.begin(SOURCE, '/api/study-state')
    limit.begin(SOURCE, '/api/auth/login')


def test_fixed_capacity_rollover_and_late_lookups():
    clock = [11]
    limit = RequestBudget(clock=lambda: clock[0], capacity=3)
    old = limit.begin(SOURCE, '/api/me')
    for _ in range(20):
        limit.begin(SOURCE, '/api/auth/guest')
    clock[0] += 58.3
    with pytest.raises(Busy) as blocked:
        limit.begin('another', '/api/auth/guest')
    assert blocked.value.seconds == 2
    with pytest.raises(Busy):
        limit.begin(SOURCE, '/api/auth/guest')
    clock[0] = 71
    for _ in range(240):
        limit.begin(SOURCE, '/api/me')
    limit.verified(old, 'alice', 'GET')
    with pytest.raises(Busy):
        limit.begin(SOURCE, '/api/me')
    clock[0] += 61
    limit.begin('another', '/api/auth/guest')
    assert len(limit._windows) == 1


def test_auth_guard_is_atomic_and_guest_requests_are_separate():
    limit = RequestBudget(clock=lambda: 0)

    def try_login(i):
        try:
            limit.begin(SOURCE, '/api/auth/login' if i % 2 else '/api/auth/register')
            return 1
        except Busy:
            return 0

    with ThreadPoolExecutor(max_workers=12) as pool:
        assert sum(pool.map(try_login, range(200))) == 20
    for _ in range(20):
        assert limit.begin(SOURCE, '/api/auth/guest') is None
    with pytest.raises(Busy):
        limit.begin(SOURCE, '/api/auth/guest/')


@pytest.fixture
def local(tmp_path, monkeypatch):
    # Exercise the actual production middleware against an isolated database.
    monkeypatch.setattr(storage, 'configured_database_url', lambda: None)
    monkeypatch.delenv('REDIS_URL', raising=False)
    with TestClient(create_app(data_dir=tmp_path), headers={'Origin': ORIGIN}) as client:
        yield client


def check_limited(response):
    assert response.status_code == 429
    assert 1 <= int(response.headers['retry-after']) <= 60
    assert '操作有点频繁' in response.json()['detail']
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['access-control-allow-origin'] == ORIGIN
    assert 'retry-after' in response.headers['access-control-expose-headers'].lower()


def test_valid_users_keep_separate_verified_allowances(local):
    def guest():
        token = local.post('/api/auth/guest', json={'name': '同学'}).json()['token']
        return {'Authorization': 'Bearer ' + token}

    a, b = guest(), guest()
    for _ in range(240):
        assert local.get('/api/me', headers=a).is_success
    check_limited(local.get('/api/me', headers=a))
    assert local.get('/api/study-state', headers=b).is_success
    assert local.get('/api/health').is_success
    assert local.options('/api/me', headers={'Access-Control-Request-Method': 'GET'}).status_code == 200


def test_invalid_identities_and_forwarded_headers_do_not_grant_more_requests(local):
    for i in range(240):
        assert (
            local.get(
                '/api/me', headers={'Authorization': f'Bearer invalid-{i}', 'X-Forwarded-For': f'192.0.2.{i}'}
            ).status_code
            == 401
        )
    check_limited(local.get('/api/me'))
    check_limited(local.get('/api/health'))
    assert local.post('/api/auth/guest', json={'name': '同学'}).is_success
