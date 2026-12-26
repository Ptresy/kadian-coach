"""The history service never invokes an AI provider."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from coach.app import create_app
from coach.chat_history import PATH
from coach.storage import ChatShelf, CloudChat, now


def chat(n=1, **fields):
    return {'id': f'{n:032x}', 'mode': 'free', 'draft': '矩阵乘法', 'turns': [], **fields}


def bearer(response):
    return {'Authorization': 'Bearer ' + response.json()['token']}


@pytest.fixture
def account(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW', '0')
    with TestClient(create_app(tmp_path, testing=True)) as client:
        login = dict(username='two_screens', password='local-fixture')
        client.headers.update(bearer(client.post('/api/auth/guest', json={})))
        assert client.get(PATH).status_code == 403
        user = client.post('/api/auth/register', json=login).json()
        other = bearer(client.post('/api/auth/login', json=login))

        def put(rev, op='sync', headers=None, owner=user['id'], **fields):
            return client.put(PATH, json=dict(owner=owner, revision=rev, op=op, **fields), headers=headers)

        yield client, put, user['id'], other


def test_consent_replay_and_two_sessions(account):
    api, put, owner, other = account
    assert api.get(PATH).json() == dict(enabled=False, revision=0, epoch=0, entries=[])
    assert put(0, save=[chat()]).status_code == 409
    assert put(0, 'enable').json()['enabled']
    assert put(0, 'enable').status_code == 409
    topic = dict(key='snapshot', title='题目', prompt='求值', latex='', parts=[],
                 steps=['x=1'], ref={'exercise_id': 'det-01'})
    row = chat(mode='steps', topic=topic, turns=[dict(question='为何', answer='按定义', truncated=False)])
    assert put(1, save=[row]).json()['revision'] == 2
    history = api.get(PATH, headers=other)
    assert history.headers['cache-control'] == 'no-store'
    assert history.json()['entries'][0]['chat'] == row
    assert 'chat' not in api.get(PATH + '?since=2').json()['entries'][0]
    assert api.get('/api/export').json()['chat_history'][0]['topic'] == topic
    assert put(1, remove=[row['id']], headers=other).status_code == 409
    assert put(2, remove=[row['id']], headers=other).json()['entries'] == []
    assert put(2, save=[row]).status_code == 409
    assert put(3, save=[chat()]).status_code == 200
    assert put(4, 'clear').json() == dict(enabled=True, revision=5, epoch=2, entries=[])
    assert put(5, save=[row]).status_code == 200
    assert put(6, 'disable').json() == dict(enabled=False, revision=7, epoch=3, entries=[])
    assert put(7, save=[row]).status_code == 409
    assert not api.get('/api/export').json()['chat_history']
    assert put(7, 'enable').json()['epoch'] == 4


def test_isolation_and_deletion(account):
    api, put, owner, other = account
    put(0, 'enable')
    put(1, save=[chat()])
    second = bearer(api.post('/api/auth/guest', json={}))
    uid = api.post('/api/auth/register', json=dict(username='second', password='local-tests'), headers=second).json()['id']
    assert put(2, 'disable', headers=second).status_code == 403
    assert api.get(PATH, headers=second).json()['entries'] == []
    assert put(0, 'enable', headers=second, owner=uid).status_code == 200
    assert put(1, headers=second, owner=uid, save=[chat(draft='乙')]).status_code == 200
    assert api.get(PATH).json()['entries'][0]['chat'] == chat()
    assert api.request('DELETE', '/api/account', json=dict(account_id=owner)).status_code == 200
    assert api.get(PATH, headers=other).status_code == 401
    with api.app.state.db() as db:
        assert not db.get(ChatShelf, owner) and not db.get(CloudChat, (owner, chat()['id']))
    assert api.get(PATH, headers=second).json()['entries'][0]['chat']['draft'] == '乙'


def test_retention_and_cap(account):
    api, put, owner, _ = account
    put(0, 'enable')
    put(1, save=[chat(i) for i in range(30)])
    rows = put(2, save=[chat(30)]).json()['entries']
    assert len(rows) == 30 and chat(0)['id'] not in {r['id'] for r in rows}
    with api.app.state.db() as db:
        for row in db.scalars(select(CloudChat)):
            row.updated_at = now() - timedelta(days=31)
        db.commit()
    assert not api.get(PATH + '?since=3').json()['entries']
    assert not api.get('/api/export').json()['chat_history']
    api.app.state.cleanup()
    with api.app.state.db() as db:
        assert not db.scalar(select(CloudChat))


def test_atomic_edit(account):
    api, put, _, _ = account
    put(0, 'enable')
    with ThreadPoolExecutor(2) as pool:
        statuses = list(pool.map(lambda n: put(1, save=[chat(n)]).status_code, (1, 2)))
    assert sorted(statuses) == [200, 409]
    assert len(api.get(PATH).json()['entries']) == 1


def test_reject_non_history_fields(account):
    api, put, _, _ = account
    put(0, 'enable')
    for invalid in ([chat(upload_id='x')], [chat(approved=True)], [chat(draft='a'*801)],
                    [chat(id='invalid')], [chat(mode='problem')], [chat(), chat()],
                    [chat(turns=[dict(question='x', answer='a', raw='photo')])],
                    [chat(topic=dict(key='snapshot', title='', prompt='', latex='', parts=[],
                                     ref={'exercise_id': 'det-01'}, steps=['x']))]):
        assert put(1, save=invalid).status_code == 422
    assert put(1, 'clear', save=[chat()]).status_code == 422
    assert api.get(PATH).json()['revision'] == 1


def test_archived_check_round_trips_without_changing_an_answer_or_grade(account):
    api, put, _, other = account
    before=api.get('/api/progress').json()
    assert put(0, 'enable').json()['enabled']
    topic=dict(key='snapshot',title='解方程组',prompt='求值',latex='',parts=[],steps=['x=(2,1)'],
               ref={'exercise_id':'linear-systems-01'})
    check=dict(state='issue',line=1,title='代回检查',detail='第 2 个方程不符合。')
    turn=dict(question='哪里错了',answer='先检查第二式。',truncated=False,check=check)
    row=chat(mode='steps',topic=topic,turns=[turn])
    assert put(1,save=[row]).status_code==200
    assert api.get(PATH,headers=other).json()['entries'][0]['chat']==row
    assert api.get('/api/progress').json()==before
    for bad in [{'line':-1},{'line':31},{'state':'score'},{'title':''},{'detail':'长'*381},{'raw':'隐藏'}]:
        wrong={**row,'turns':[{**turn,'check':{**check,**bad}}]}
        assert put(2,save=[wrong]).status_code==422
    assert put(2,save=[chat(turns=[turn])]).status_code==422
    assert api.get(PATH).json()['entries'][0]['chat']==row


def test_free_numeric_calculation_restores_separately_from_ai_prose(account):
    api, put, _, other = account
    assert put(0,'enable').json()['enabled']
    item=chat(turns=[dict(question='求行列式',answer='先看两个乘积。',truncated=False,
                          check=dict(state='ok',line=0,title='行列式',detail=r'\[5\]交叉相减。'))])
    assert put(1,save=[item]).status_code==200
    assert api.get(PATH,headers=other).json()['entries'][0]['chat']==item


def test_recalculation_label_reaches_another_device_only_with_a_valid_site_check(account):
    api, put, _, other = account
    assert put(0,'enable').json()['enabled']
    check=dict(state='ok',line=0,title='特征方程',detail=r'\[p(t)=t-3\]')
    turn=dict(question='求 [3] 的特征方程',answer='重新计算。',origin='site',truncated=False,check=check)
    item=chat(turns=[turn])
    assert put(1,save=[item]).status_code==200
    assert api.get(PATH,headers=other).json()['entries'][0]['chat']==item
    for change in [dict(check=None),dict(origin='score'),dict(truncated=True),dict(check={**check,'line':2})]:
        assert put(2,save=[chat(turns=[{**turn,**change}])]).status_code==422


def test_free_vector_mismatch_can_sync_and_keep_its_source(account):
    api, put, _, other = account
    before = api.get('/api/progress').json()
    assert put(0, 'enable').json()['enabled']
    check = dict(state='issue', line=0, title='特征值不对应', detail='第 2 行不相等。')
    turn = dict(question='v=(0,1) 对吗？', answer='核对第 2 行。', truncated=False, check=check)
    item = chat(turns=[turn, {**turn, 'origin':'site'}])
    assert put(1, save=[item]).status_code == 200
    assert api.get(PATH, headers=other).json()['entries'][0]['chat'] == item
    for invalid in [{**check, 'line':1}, {**check, 'state':'pending'}]:
        assert put(2, save=[chat(turns=[{**turn, 'check':invalid}])]).status_code == 422
    assert api.get('/api/progress').json() == before
