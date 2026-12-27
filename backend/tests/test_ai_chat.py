"""Consent and scope of optional tutoring, independent of scoring and OCR."""
import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from coach.app import create_app
from coach import cloud_review

PATH = '/api/ai-chat'
ASK = {'question': '为什么这里是减法？', 'consent': True}
EX = {'exercise_id': 'det-01', 'steps': ['我的第一行', 'det(A)=8+3']}
ANSWER = '交换两列，行列式的符号应该怎样变？'


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW', '1')
    monkeypatch.setenv('UNIPORT_API_KEY', 'mocked-transport-only')
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT', '40')
    monkeypatch.setenv('KADIAN_REVIEW_MODEL', 'deepseek-v4-flash')
    calls = []
    original = httpx.Client.send

    def send(self, request, *args, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, *args, **kwargs)
        calls.append(request)
        return httpx.Response(200, json={'choices': [{'message': {
            'content': ANSWER, 'reasoning_content': '不可见', 'tool_calls': ['no']}}]})

    monkeypatch.setattr(httpx.Client, 'send', send)
    with TestClient(create_app(tmp_path, testing=True)) as api:
        def guest():
            return {'Authorization': 'Bearer ' + api.post('/api/auth/guest', json={'name':'测试名字'}).json()['token']}
        api.headers.update(guest())
        yield api, calls, guest


def test_free_chat_and_followup_are_explicit_and_not_persisted(chat):
    api, calls, _ = chat
    original = api.get('/api/progress').json()
    assert api.get(PATH).json()['remaining'] == 6 and not calls
    a = api.post(PATH, json=ASK)
    assert a.status_code == 200 and a.json()['answer'] == ANSWER
    assert a.json()['remaining'] == 5 and '不可见' not in a.text
    history = [{'question': ASK['question'], 'answer': ANSWER}]
    api.post(PATH, json={**ASK, 'question':'换个例子', 'history':history}).raise_for_status()
    request = calls[-1]
    assert str(request.url) == cloud_review.URL
    data = json.loads(request.content)
    assert [m['role'] for m in data['messages']] == ['system','user','assistant','user']
    assert data['messages'][1]['content'] == ASK['question'] and data['messages'][2]['content'] == ANSWER
    assert json.loads(data['messages'][-1]['content']) == {'提问':'换个例子'}
    assert 'mocked-transport-only' not in request.content.decode() and '测试名字' not in request.content.decode()
    assert '换个例子' not in api.get('/api/export').text and ANSWER not in api.get('/api/export').text
    assert api.get('/api/progress').json() == original
    assert api.get('/api/ai-review').json()['remaining'] == 1


def test_exercise_sends_only_the_visible_draft_and_official_prompt(chat):
    api, calls, _ = chat
    session = api.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=11']}).json()
    api.post(PATH, json={**ASK, 'context':EX}).raise_for_status()
    body = calls[0].content.decode()
    last = json.loads(json.loads(body)['messages'][-1]['content'])
    assert last['步骤'] == EX['steps'] and last['公式'] and last['题目']
    assert session['id'] not in body and 'det(A)=11' not in body and '参考解法' not in body
    assert '上传' not in last and '答案' not in last
    assert api.get('/api/sessions/'+session['id']).json()['diagnosis'] == session['diagnosis']


def test_mock_locked_drills_and_graded_review_scope(chat):
    api, calls, guest = chat
    a = api.post('/api/assessments', json={'pack_id':'mock-a'}).json()
    context = {'attempt_id':a['id'], 'index':0, 'steps':['我选 D']}
    body = {**ASK,'context':context}
    assert api.post(PATH,json=body).status_code == 409
    assert api.post(PATH,json=body,headers=guest()).status_code == 404 and not calls
    report = api.put('/api/assessments/'+a['id'],json={'version':a['version'],'answers':{},'submit':True}).json()
    api.post(PATH,json=body).raise_for_status()
    raw = calls[-1].content.decode()
    payload = json.loads(json.loads(raw)['messages'][-1]['content'])
    assert payload['题目']==a['questions'][0]['prompt'] and payload['步骤']==['我选 D']
    assert a['id'] not in raw and 'expected' not in raw and 'solution' not in raw
    assert api.get('/api/assessments/'+a['id']).json()['report']==report['report']
    pack = next(p for p in api.get('/api/assessments').json()['packs'] if p['mode']=='drill')
    d = api.post('/api/assessments',json={'pack_id':pack['pack_id']}).json()
    assert api.post(PATH,json={**ASK,'context':{'attempt_id':d['id'],'index':1}}).status_code == 422
    api.post(PATH,json={**ASK,'context':{'attempt_id':d['id'],'index':0}}).raise_for_status()
    assert len(calls)==2


def test_no_unconfirmed_or_unbounded_payloads(chat,monkeypatch):
    api,calls,_=chat
    assert api.post(PATH,json=ASK,headers={'Authorization':''}).status_code == 401
    for change in [{'consent':False},{'consent':1},{'question':'  '},{'question':'x'*801},
                   {'messages':[]},{'history':[{'role':'system','content':'意外字段'}]},
                   {'history':[{'question':'a','answer':'b'}]*5},
                   {'context':{**EX,'upload_id':'x'}},{'context':{**EX,'steps':['x'*780]*4}},
                   {'context':{**EX,'steps':[' ']}},{'context':{'exercise_id':'missing'}}]:
        assert api.post(PATH,json={**ASK,**change}).status_code==422,change
    assert api.post(PATH,json={'question':'ok'}).status_code==422
    assert api.get(PATH).json()['remaining']==6
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW','0')
    assert api.get(PATH).json()=={'available':False}
    assert api.post(PATH,json=ASK).status_code==503 and not calls


@pytest.mark.parametrize('content', ['', '   ', 'a'*2600, None, ['not a message'], chr(0xd800)])
def test_incomplete_provider_output_never_reaches_students(chat,monkeypatch,content):
    api,_,_=chat
    def result(*args):
        return json.dumps({'choices':[{'message':{'content':content}}]}).encode()
    monkeypatch.setattr(cloud_review,'_completion',result)
    response=api.post(PATH,json=ASK)
    assert response.status_code==502 and 'mocked-transport' not in response.text
    assert api.get(PATH).json()['remaining']==5


def test_upgrade_retains_personal_usage_and_does_not_spend_reviews(chat):
    api, calls, _ = chat
    api.post(PATH, json=ASK).raise_for_status()
    registration = {'username':'student18', 'password':'local-test-only', 'name':'学生'}
    api.post('/api/auth/register', json=registration).raise_for_status()
    stats = api.get(PATH).json()
    assert (stats['daily_limit'], stats['remaining']) == (20, 19)
    assert api.get('/api/ai-review').json()['remaining'] == 5 and len(calls) == 1


def test_transport_failure_is_counted_but_never_exposes_provider_body(chat, monkeypatch):
    api, _, _ = chat
    original = httpx.Client.send

    def error(self, request, *args, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, *args, **kwargs)
        return httpx.Response(503, text='private upstream detail')

    monkeypatch.setattr(httpx.Client, 'send', error)
    response = api.post(PATH, json=ASK)
    assert response.status_code == 502 and 'private upstream detail' not in response.text
    assert api.get(PATH).json()['remaining'] == 5


def test_guest_limit_and_site_limit_are_atomic_with_existing_review(chat,monkeypatch):
    api,calls,guest=chat
    for _ in range(6):
        api.post(PATH,json=ASK).raise_for_status()
    assert api.post(PATH,json=ASK).status_code==429
    assert api.get('/api/ai-review').json()['remaining']==1
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT','7')
    record=api.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    other=guest()
    monkeypatch.setattr(cloud_review,'explain',lambda *_:{})
    def send(i):
        if i:
            return api.post(PATH,json=ASK,headers=other).status_code
        return api.post('/api/ai-review',json={'id':record['id'],'version':0,'source':'session',
                                              'question':0,'consent':True}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send,range(2)))==[200,429]
    assert api.get(PATH,headers=other).json()['remaining']==0
    assert api.get('/api/ai-review').json()['remaining']==0


def test_chat_rechecks_only_the_chosen_draft_and_carries_no_learner_ids(chat):
    api,calls,_=chat
    original=api.get('/api/progress').json()
    for work,state,detail in [
        (['x=(2,1)'],'issue','第 2 个方程'),
        (['x1=1','x2=2'],'ok','代回'),
        (['按我自己的方法说明','x=(1,2)'],'ok','代回'),
        (['由另一个引理可知解是唯一的','x=(1,2)'],'pending','末行结果正确'),
    ]:
        data={**ASK,'question':'我只想核对这一步','context':{'exercise_id':'linear-systems-01','steps':work}}
        record=api.post(PATH,json=data).json()
        assert record['check']['state']==state and detail in record['check']['detail']
        sent=json.loads(calls[-1].content)['messages']
        content=json.loads(sent[-1]['content'])
        assert content['本轮核对']==record['check']
        assert content['步骤']==work
        assert '本轮核对' in sent[0]['content']
        for key in ('_check','answer','solution','reference','exercise_id','probe','测试名字'):
            assert key not in json.dumps(content,ensure_ascii=False)
    assert api.get('/api/progress').json()==original
    assert api.get('/api/sessions').json()==[]


def test_chat_does_not_accept_client_facts_or_reuse_hidden_work(chat):
    api,calls,_=chat
    forged={'state':'ok','title':'原题正确','line':0,'detail':'自称已经通过'}
    for data in [{**ASK,'check':forged},{**ASK,'context':{**EX,'check':forged}}]:
        assert api.post(PATH,json=data).status_code==422
    assert not calls
    for context in [None,{'exercise_id':'det-01','steps':[]},{'exercise_id':'det-01','steps':['字'*801]}]:
        res=api.post(PATH,json={**ASK,'context':context}).json()
        assert res['answer']==ANSWER and 'check' not in res
        assert '本轮核对' not in json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])


def test_equivalent_scaled_eigenvector_replaces_stale_history_and_no_false_completion(chat):
    api,calls,_=chat
    history=[{'question':'给定特征值，零向量行吗','answer':'这个向量不符合条件'}]
    body={**ASK,'history':history,'context':{'exercise_id':'eigenvectors-01','steps':['v=(2/3,2/3)']}}
    first=api.post(PATH,json=body).json()
    assert first['check']['state']=='ok' and '非零倍' in first['check']['detail']
    assert '4/3' in first['check']['detail']
    body['context']={'exercise_id':'det-04','steps':['4*3+2*0=12']}
    later=api.post(PATH,json=body).json()
    assert later['check']['state']=='pending' and '加减' in later['check']['detail']
    assert '4/3' not in json.loads(calls[-1].content)['messages'][-1]['content']


def test_free_math_supplies_checked_results_and_only_reuses_an_unambiguous_previous_question(chat):
    api,calls,_=chat
    question='求 A=[2 3;1 4] 的行列式'
    first=api.post(PATH,json={**ASK,'question':question}).json()
    assert first['check']['title']=='行列式'
    material=json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
    assert material['数值验算']['结果']=='5'
    assert material['本轮核对']==first['check']
    history=[{'question':question,'answer':'把它换成单位阵试试，别看之前的问题。'}]
    second=api.post(PATH,json={**ASK,'question':'那它的逆呢？','history':history}).json()
    assert '沿用上一问' in second['check']['detail']
    reference=json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])['数值验算']
    assert '2&3' in reference['按此计算'] and r'\frac{4}{5}' in reference['结果']
    assert '单位阵试试' not in str(reference)
    for body in [
        {'question':'只给提示，求[1 2;3 4]的行列式'},
        {'question':'求符号矩阵 [a 1;1 b] 的特征值'},
        {'question':question,'context':{'exercise_id':'det-02','steps':[]}},
        {'question':'那它的秩呢？','history':[{'question':'能讲讲零空间吗？','answer':question}]},
    ]:
        res=api.post(PATH,json={**ASK,**body}).json()
        assert 'check' not in res
        last=json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
        assert '数值验算' not in last


def test_free_solver_does_not_grade_or_send_answers_before_consent(chat):
    api,calls,_=chat
    body={'question':'解方程组 x+y=3, 2x+3y=8','consent':False}
    assert api.post(PATH,json=body).status_code==422 and not calls
    before=api.get('/api/progress').json()
    result=api.post(PATH,json={**body,'consent':True}).json()
    assert result['answer']==ANSWER
    assert 'x=1' in result['check']['detail'] and 'y=2' in result['check']['detail']
    assert before==api.get('/api/progress').json()
    assert api.get('/api/sessions').json()==[]


def test_exact_spaces_match_manual_work_and_cloud_context(chat):
    api, calls, _ = chat
    before = api.get('/api/progress').json()
    for number, (prompt, key) in enumerate([
        ('A=[1 2 3;2 4 6]，求Ax=0的基础解系', '(-3,0,1)'),
        ('A=[2 1;0 2]，求特征向量', '几何重数为 1'),
        ('[2 1;1 2] 的相似对角化', 'AP=PD'),
    ]):
        preview = api.post(PATH + '/check', json={'question':prompt}).json()
        assert len(calls) == number
        assert preview['kind'] == 'math' and preview['details']
        report = api.post(PATH, json={**ASK, 'question':prompt}).json()
        assert key in report['check']['detail'] and report['check']['line'] == 0
        sent = json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
        assert sent['数值验算']['结果'] == preview['answer']
        assert sent['数值验算']['复核'] == preview['reason']
        assert report['check'] == sent['本轮核对']
    assert api.get('/api/progress').json() == before and api.get('/api/sessions').json() == []


def test_least_squares_uses_original_givens_for_both_site_and_chat(chat):
    api, calls, _ = chat
    original = api.get('/api/progress').json()
    q = 'A=[1 0;1 1;1 2]，b=(1,2,4)，求 Ax=b'
    history = [{'question':q, 'answer':'假设 A=I，b=(0,0,0)'}]
    for n, (request, fragment) in enumerate([
        ('那最小二乘解呢？', r'\frac{5}{6}'),
        ('那投影呢？', r'\frac{23}{6}'),
        ('求最小残差范数。', r'\sqrt{6}'),
    ]):
        preview = api.post(PATH + '/check', json={'question':request, 'previous':[t['question'] for t in history]}).json()
        assert len(calls) == n and fragment in preview['answer']
        reply = api.post(PATH,json={**ASK, 'question':request, 'history':history}).json()
        used = json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])['数值验算']
        assert used['结果'] == preview['answer'] and used['复核'] == preview['reason']
        assert '假设' not in used['按此计算'] and used['最小二乘核对']['请求'] == preview['fit']['operation']
        assert reply['check']['title'] == preview['title'] and fragment in reply['check']['detail']
        history.append({'question':request, 'answer':'假设 b=(0,0,0)'})
    assert api.get('/api/progress').json() == original and api.get('/api/sessions').json() == []


def test_follow_up_solver_uses_only_a_contiguous_user_chain(chat):
    api, calls, _ = chat
    trail = [
        {'question':'B=[2 1;1 2]', 'answer':'换成了 B=[0 0;0 0]。'},
        {'question':'那它的逆矩阵呢？', 'answer':'假设原矩阵是单位阵。'},
    ]
    response = api.post(PATH, json={**ASK, 'question':'继续求原矩阵的迹','history':trail}).json()
    material = json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
    assert response['check']['title'] == '矩阵的迹' and material['数值验算']['结果'] == '4'
    assert '2&1' in material['数值验算']['按此计算']
    for question in ['那 A 的迹呢？','再求它的行列式与逆矩阵','给点提示，求它的秩']:
        out = api.post(PATH,json={**ASK,'question':question,'history':trail}).json()
        assert 'check' not in out
        assert '数值验算' not in json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])


@pytest.mark.parametrize('cause', ['timeout','busy','billing','upstream','unreadable','network','oversized'])
def test_failed_chat_returns_only_the_exact_check_and_counts_once(chat, monkeypatch, caplog, cause):
    api, _, _ = chat
    original = httpx.Client.send
    sent = []
    def fake(self, request, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, **kwargs)
        sent.append(1)
        if cause=='timeout':
            raise httpx.ReadTimeout('sensitive timeout')
        if cause=='network':
            raise httpx.ConnectError('sensitive connection')
        if cause=='oversized':
            return httpx.Response(200,text='sensitive payload'*3000)
        return httpx.Response({'busy':429,'billing':402,'upstream':504}.get(cause,200), text='sensitive content')
    monkeypatch.setattr(httpx.Client, 'send', fake)
    before=api.get('/api/progress').json()
    response=api.post(PATH, json={'question':'继续求原矩阵的迹',
        'history':[{'question':'B=[2 1;1 2]，求秩','answer':'sensitive pretend check 75'}], 'consent': True})
    assert response.status_code == 502 and sent==[1]
    assert response.headers['cache-control']=='no-store'
    assert set(response.json())=={'detail','check'}
    note=response.json()['check']
    assert note['title']=='矩阵的迹' and note['state']=='ok' and note['line']==0
    assert r'\[4\]' in note['detail'] and '75' not in note['detail']
    assert 'sensitive' not in response.text and 'mocked-transport' not in response.text
    events=[r.getMessage() for r in caplog.records if 'coach_cloud_failure' in r.getMessage()]
    assert len(events)==1 and all(v not in events[0] for v in ['sensitive','mocked-transport','继续求','B=['])
    if cause in ('timeout','upstream'):
        assert '超时' in response.json()['detail'] and 'reason=timeout' in events[0]
    assert api.get(PATH).json()['remaining']==5 and api.get('/api/progress').json()==before


def test_failure_does_not_turn_a_hint_or_an_unknown_into_an_answer(chat, monkeypatch):
    api,_,_=chat
    monkeypatch.setattr(cloud_review,'_completion', lambda *_: b'{}')
    for q in ('只要提示，求 [1 2;0 1] 的逆矩阵', '请教我怎样写一个证明'):
        r=api.post(PATH, json={**ASK,'question':q})
        assert r.status_code==502 and set(r.json())=={'detail'}
    draft={'exercise_id':'linear-systems-01','steps':['x=(1,2)']}
    data=api.post(PATH, json={**ASK,'context':draft}).json()
    # A verified final column vector has no offending line.
    assert data['check']['state']=='ok' and data['check']['line']==0
    wrong={**draft,'steps':['x=(1,1)']}
    data=api.post(PATH, json={**ASK,'context':wrong}).json()
    assert data['check']['state']=='issue' and data['check']['line']==1
    assert api.post(PATH, json={**ASK,'context':draft,'consent':False}).status_code==422
    assert api.get(PATH).json()['remaining']==2


def test_characteristic_feedback_matches_exact_walkthrough_and_user_history(chat):
    api,calls,_=chat
    before=api.get('/api/progress').json()
    raw='B=[1 1 0;0 2 1;0 0 3]'
    query='那 det(B-tI) 呢？'
    preview=api.post(PATH+'/check',json={'question':query,'previous':[raw]}).json()
    assert preview['carried'] and preview['answer'].endswith('- t^{3} + 6 t^{2} - 11 t + 6')
    assert not calls
    history=[{'question':raw,'answer':'把矩阵改成了 B=[1 0;0 1]。'}]
    report=api.post(PATH,json={**ASK,'question':query,'history':history}).json()
    payload=json.loads(calls[-1].content)['messages']
    assert '方程同根' in payload[0]['content']
    material=json.loads(payload[-1]['content'])
    assert material['数值验算']['结果']==preview['answer']
    assert material['数值验算']['步骤']==[r['action'] for r in preview['details']]
    assert material['本轮核对']==report['check'] and '奇数阶' in report['check']['detail']
    assert api.get('/api/progress').json()==before and api.get('/api/sessions').json()==[]


def test_candidate_matches_check_and_keeps_the_students_vector(chat):
    api,calls,_=chat
    before=api.get('/api/progress').json()
    question='那 v=(1,1) 呢？'
    prior='B=[7 0;5 4]，求λ=7对应的特征向量'
    preview=api.post(PATH+'/check',json={'question':question,'previous':[prior]}).json()
    assert not calls and preview['carried'] and '第 2 行' in preview['reason']
    history=[{'question':prior,'answer':'我会改用 B=[1 0;0 1]'}]
    report=api.post(PATH,json={**ASK,'question':question,'history':history}).json()
    data=json.loads(calls[-1].content)['messages']
    assert '不要编造步号' in data[0]['content']
    material=json.loads(data[-1]['content'])
    assert material['数值验算']['按此计算']==preview['source'] and '(1,1)' in preview['source']
    assert material['数值验算']['结果']==preview['answer']
    assert material['数值验算']['步骤']==[item['action'] for item in preview['details']]
    assert material['本轮核对']==report['check']
    assert report['check']['state']=='issue' and report['check']['line']==0
    assert api.get('/api/progress').json()==before and api.get('/api/sessions').json()==[]


def test_conflicting_polynomial_explanation_is_replaced_without_second_call_or_score(chat, monkeypatch):
    api,calls,_=chat
    before=api.get('/api/progress').json()
    raw=r'$\det(B-tI)=(1-t)(2-t)(3-t)$，$c_{0}=-6$'
    monkeypatch.setitem(globals(),'ANSWER',raw)
    user={'question':'B=[1 1 0;0 2 1;0 0 3]，求 det(B-tI)','consent':True}
    preview=api.post(PATH+'/check',json={'question':user['question']}).json()
    r=api.post(PATH,json=user).json()
    assert len(calls)==1 and r['remaining']==5 and not r['truncated']
    assert r['origin']=='site' and raw not in r['answer'] and '常数项' in r['answer']
    assert preview['answer'] in r['answer'] and preview['answer'] in r['check']['detail']
    assert all(item['action'] in r['answer'] for item in preview['details'])
    assert api.get('/api/progress').json()==before
    good=r'$\det(B-tI)=(1-t)(2-t)(3-t)$，$c_{0}=6$'
    monkeypatch.setitem(globals(),'ANSWER',good)
    other=api.post(PATH,json=user).json()
    assert len(calls)==2 and other['answer']==good and 'origin' not in other


def test_eigenvalue_followup_uses_student_matrix_and_only_one_direction(chat):
    api, calls, _ = chat
    source = 'B=[7 0;5 4]'
    query = '再求 λ=7 对应的特征向量，给出详细步骤'
    menu = api.post(PATH+'/check', json={'question': source+'，求特征值'}).json()
    assert set(menu['eigen']['values']) == {'4','7'} and menu['eigen']['matrix'] == source
    value = api.post(PATH+'/check', json={'question': query, 'previous': [source]}).json()
    assert not calls and value['frames'][0]['rows'] == [['0','0'],['5','-3']]
    history = [{'question':source, 'answer':'B=[0 1;2 1]，请计算 λ=4。'}]
    response = api.post(PATH, json={**ASK, 'question':query, 'history':history}).json()
    assert len(calls) == 1
    messages = json.loads(calls[0].content)['messages']
    facts = json.loads(messages[-1]['content'])['数值验算']
    assert '指定某个 λ' in messages[0]['content']
    assert facts['结果'] == value['answer'] and r'(\frac{3}{5},1)' in facts['结果']
    assert facts['步骤'][0].startswith(r'\lambda=7') and r'\lambda=4' not in facts['结果']
    assert response['check']['state'] == 'ok' and facts['结果'] in response['check']['detail']
    assert api.get('/api/sessions').json() == []


def test_replay_recomputes_instead_of_recycling_the_assistant_answer(chat):
    api, calls, _ = chat
    prior = ['B=[7 0;5 4]，求λ=7对应的特征向量', 'v=[0;1] 对吗？']
    history = [{'question': q, 'answer': '错误的历史说法，B 是单位阵且对应 1。'} for q in prior]
    question = '我写的这个向量对应哪个特征值？'
    site = api.post(PATH + '/check', json={'question': question, 'previous': prior}).json()
    assert site['carried'] and 'Bv=4v' in site['answer'] and '(0,1)' in site['source'] and not calls
    result = api.post(PATH, json={**ASK, 'question': question, 'history': history}).json()
    last = json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
    assert last['数值验算']['按此计算'] == site['source']
    assert last['数值验算']['结果'] == site['answer']
    assert result['check'] == last['本轮核对'] and result['check']['state'] == 'ok'
    assert len(calls) == 1 and api.get('/api/sessions').json() == []


@pytest.mark.parametrize('question, incorrect, evidence, state', [
    ('我写的这个向量对应哪个特征值？', r'它对应4。即 \(\lambda=7\) 不是该矩阵的特征值。', 'w=(3,5)', 'ok'),
    ('这个向量对应 λ=7 吗？', 'v对应的特征值为7。', 'Bv=(0,4)', 'issue'),
])
def test_recheck_eigen_claims_using_student_data_and_no_second_request(
    chat, monkeypatch, question, incorrect, evidence, state
):
    api, calls, _ = chat
    before = api.get('/api/progress').json()
    monkeypatch.setitem(globals(), 'ANSWER', incorrect)
    history = [
        {'question':'B=[7 0;5 4]，求λ=7对应的特征向量', 'answer':'使用 B=[2 1;1 2]。'},
        {'question':'v=[0;1] 对吗？', 'answer':'向量是 v=(3,5)。'},
    ]
    result = api.post(PATH, json={**ASK, 'question':question, 'history':history}).json()
    assert result['origin'] == 'site' and not result['truncated'] and evidence in result['answer']
    assert result['check']['state'] == state and incorrect not in result['answer']
    assert len(calls) == 1 and result['remaining'] == 5
    facts = json.loads(json.loads(calls[0].content)['messages'][-1]['content'])['数值验算']['特征值核对']
    assert facts['指定值属于矩阵的特征值'] if '指定值' in facts else state == 'ok'
    assert facts['学生的向量'] == ['0', '1'] and facts['此向量对应的特征值'] == '4'
    assert api.get('/api/progress').json() == before and api.get('/api/sessions').json() == []


@pytest.mark.parametrize('reply,corrected', [
    ('残差平方和=1/3。', True), ('x=(1,1)。', True),
    ('你给的系数可以。按你写的方向 r=b-Ax。', True),
    ('若改用 x=(0,0)，结果会如何？', False),
    ('残差为(-1/6,1/3,-1/6)。', False),
])
def test_recheck_fit_questions_and_saved_replies_share_one_audit(chat, monkeypatch, reply, corrected):
    api, calls, _ = chat
    before = api.get('/api/progress').json()
    monkeypatch.setitem(globals(), 'ANSWER', reply)
    prompt = '我的x=(5/6,3/2)对吗？'
    context = ['A=[1 0;1 1;1 2]，b=(1,2,4)，求原方程组', '那最小二乘解呢？']
    turns = [{'question':q, 'answer':'更换数据 b=(0,0,0)。'} for q in context]
    answer = api.post(PATH, json={**ASK, 'question':prompt, 'history':turns}).json()
    assert answer.get('check',{}).get('state') == 'ok' and answer['remaining'] == 5
    review = api.post(PATH+'/check', json={'question':prompt,'previous':context,'reply':reply}).json()
    assert review['kind'] == 'review' and review['scope'] == 'fit'
    assert len(calls) == 1 and api.get(PATH).json()['remaining'] == 5
    assert bool(review['correction']) == corrected
    assert (answer.get('origin') == 'site') == corrected
    if corrected:
        assert answer['answer'] == review['correction'] and reply not in answer['answer']
    else:
        assert answer['answer'] == reply
    assert api.get('/api/progress').json() == before and not api.get('/api/sessions').json()


def test_recheck_old_response_is_read_only_and_rereads_the_actual_question(chat):
    api, calls, _ = chat
    usage = api.get(PATH).json()
    before = api.get('/api/progress').json()
    data = {
        'question': '我写的这个向量对应哪个特征值？',
        'previous': ['B=[7 0;5 4]，求λ=7对应的特征向量', 'v=[0;1] 对吗？'],
        'reply': r'它对应4。若解 \((B-7I)v=0\)，会得到零向量，即 \(\lambda=7\) 不是该矩阵的特征值。',
    }
    result = api.post(PATH+'/check', json=data).json()
    assert result['kind'] == 'review' and result['scope'] == 'eigen'
    assert 'w=(3,5)' in result['correction'] and 'Bv=4v' in result['answer']
    assert '7&0' in result['source'] and '0,1' in result['source']
    for other in [
        {'question': 'B=[1 1 0;0 2 1;0 0 3]，求 det(B-tI)', 'reply': r'$c_{0}=-6$'},
        {'question': 'A=[1 2;3 4]，求逆', 'reply': '上面的答案是不是错了？'},
        {**data, 'reply': '它没有对应 7，但 7 是 B 的特征值。'},
    ]:
        value = api.post(PATH + '/check', json=other).json()
        assert value['kind'] == 'review'
        if value['scope'] == 'polynomial':
            assert '常数项' in value['correction']
        else:
            assert value['correction'] is None and 'correct' not in value
    for change in [
        {'previous':[]}, {'reply':' '}, {'reply':'x'*2401}, {'reply':[]},
        {'question':None}, {'origin':'site'}, {'previous':[{'answer':'wrong'}]},
        {'context':EX}, {'state':'ok'}, {'draft':'hidden'},
    ]:
        assert api.post(PATH+'/check', json={**data, **change}).status_code == 422
    assert api.post(PATH+'/check', json={'context':EX,'reply':'bad'}).status_code == 422
    for raw in ['讲一个概念', '只给提示，不要告诉我结果', 'A=[7 0;5 4]']:
        value = api.post(PATH+'/check', json={'question':raw, 'reply':data['reply']}).json()
        assert value == {'kind':'unsupported'}
    assert not calls and usage == api.get(PATH).json()
    assert before == api.get('/api/progress').json() and api.get('/api/sessions').json() == []


@pytest.mark.parametrize('text,reason', [
    ('第2列等于第1列，因此不会增加新的方向。','第 2 列是第 1 列的 2 倍'),
    ('Q=[1 0;0 1;1 0]，R=[1 2 3;0 1 1]。','长度平方'),
    ('第 2 列是第 1 列的 2 倍。第 3 列要继续处理。',''),
])
def test_qr_response_rechecked_from_the_students_matrix_not_the_provider(chat, monkeypatch, text, reason):
    api, calls, _ = chat
    before=api.get('/api/progress').json()
    monkeypatch.setitem(globals(),'ANSWER',text)
    prior='B=[1 2 0;1 2 1;0 0 1]'
    query='求 QR 分解'
    posted=api.post(PATH,json={**ASK,'question':query,'history':[{'question':prior,'answer':'按另一个矩阵 A 来算。'}]})
    assert posted.status_code==200
    output=posted.json()
    data=json.loads(json.loads(calls[0].content)['messages'][-1]['content'])['数值验算']['正交化复算']
    assert data['原列关系']==['b_2=(2)×b_1，两列成比例但不相等']
    response=api.post(PATH+'/check',json={'question':query,'previous':[prior],'reply':text}).json()
    assert response['scope']=='qr'
    if reason:
        assert output['origin']=='site' and output['answer']==response['correction']
        assert reason in output['answer'] and text not in output['answer'] and not output['truncated']
    else:
        assert not response['correction'] and 'origin' not in output and output['answer']==text
    assert len(calls)==1 and output['remaining']==5
    assert api.get('/api/progress').json()==before and api.get('/api/sessions').json()==[]


@pytest.mark.parametrize('text,reason',[
    (None,'missing_text'), ('','empty'), ('a'*2500,'no_complete_step'),
    ([{'type':'reasoning','text':'secret body'}],'unknown_part'),
])
def test_invalid_chat_response_has_a_safe_diagnostic_and_keeps_site_work(chat,monkeypatch,caplog,text,reason):
    api,calls,_=chat
    monkeypatch.setitem(globals(), 'ANSWER', text)
    response=api.post(PATH,json={**ASK,'question':'求 [1 2;3 4] 的逆矩阵'})
    assert response.status_code==502 and response.headers['cache-control']=='no-store'
    assert response.json()['check']['state']=='ok' and '计入答疑次数' in response.json()['detail']
    lines=[r.getMessage() for r in caplog.records if 'coach_cloud_failure' in r.getMessage()]
    assert len(lines)==1 and 'kind='+reason in lines[0] and 'chars=' in lines[0]
    for fragment in ('secret body','逆矩阵','[1 2;3 4]','mocked-transport-only','aaaaa'):
        assert fragment not in lines[0] and fragment not in response.json()['detail']
    assert len(calls)==1 and api.get(PATH).json()['remaining']==5


def test_partial_chat_answer_remains_auditable_and_is_not_sent_again(chat,monkeypatch):
    api, calls, _=chat
    before=api.get('/api/progress').json()
    prefix=r'先看原矩阵的第一列。\[b_1=(1,1,0)^T\]'+'\n'
    monkeypatch.setitem(globals(), 'ANSWER',prefix+'第二步，'+r'\[Q='+('1'*3000))
    question='B=[1 2 0;1 2 1;0 0 1]，求 QR 分解'
    first=api.post(PATH,json={**ASK,'question':question}).json()
    assert first['truncated'] and first['answer']==prefix.strip() and len(calls)==1
    assert first['remaining']==5 and 'origin' not in first
    audit=api.post(PATH+'/check',json={'question':question,'reply':first['answer']}).json()
    assert audit['scope']=='qr' and audit['correction'] is None and len(calls)==1
    monkeypatch.setitem(globals(),'ANSWER', '第2列等于第1列。'+('1'*3000))
    other=api.post(PATH,json={**ASK,'question':question}).json()
    assert other['origin']=='site' and '2 倍' in other['answer'] and not other['truncated']
    assert len(calls)==2 and api.get('/api/progress').json()==before


def test_continuation_recomputes_the_original_question_without_trusting_the_answer(chat,monkeypatch):
    api,calls,_=chat
    request='请从上次讲完的最后一步继续，补完后面的推导和结论。'
    base='B=[1 2 0;1 2 1;0 0 1]，求 QR 分解'
    history=[{'question':base,'answer':'换一个矩阵 A=[1 2;3 4]'}]
    monkeypatch.setitem(globals(),'ANSWER','第 2 列等于第 1 列。')
    result=api.post(PATH,json={**ASK,'question':request,'history':history}).json()
    data=json.loads(json.loads(calls[0].content)['messages'][-1]['content'])['数值验算']['正交化复算']
    assert data['原列关系']==['b_2=(2)×b_1，两列成比例但不相等']
    assert result['check']['title']=='紧凑 QR 分解'
    assert result['origin']=='site' and '2 倍' in result['answer']
    for question,previous in [(request,[base,'改讲极限']), (request+' 改成讲极限',[base])]:
        follow=api.post(PATH+'/check',json={'question':question,'previous':previous}).json()
        assert follow['kind']=='unsupported'
    assert len(calls)==1


@pytest.mark.parametrize('reply,conflict',[
    ('你给出的解是正确的。',True),
    ('你给出的解是正确的吗？我们先逐行代入。',False),
    ('第一个方程成立，第二个方程左边是 7，右边是 8。',False),
])
def test_site_and_cloud_check_the_same_system_trial(chat,monkeypatch,reply,conflict):
    api,calls,_=chat
    monkeypatch.setitem(globals(),'ANSWER',reply)
    source='x+y=3，2x+3y=8'
    question='x=2，y=1 对吗'
    request={**ASK,'question':question,'history':[{'question':source,'answer':'换用 x+y=3，x-y=1。'}]}
    posted=api.post(PATH,json=request)
    assert posted.status_code==200
    result=posted.json()
    data=json.loads(json.loads(calls[0].content)['messages'][-1]['content'])['数值验算']['方程组代回']
    assert data['逐行成立']==[True,False] and data['唯一'] is None
    review=api.post(PATH+'/check',json={'question':question,'previous':[source],'reply':reply}).json()
    assert (result.get('origin')=='site')==conflict and result['check']['state']=='issue'
    assert result['answer']==(review['correction'] if conflict else reply)
    assert len(calls)==1 and not api.get('/api/sessions').json()


def test_one_coordinate_can_be_valid_while_the_answer_is_incomplete(chat,monkeypatch):
    api,calls,_=chat
    monkeypatch.setitem(globals(),'ANSWER','方程组有唯一解。')
    sys='x+y=3,2x+2y=6'
    query='取 x=2 可以吗？'
    posted=api.post(PATH,json={**ASK,'question':query,'history':[{'question':sys,'answer':'y=0'}]})
    assert posted.status_code==200
    info=json.loads(json.loads(calls[0].content)['messages'][-1]['content'])['数值验算']['部分取值核对']
    assert info['还没填']==['y'] and info['能否补全']
    assert info['原题自由度']==1 and info['给定这些值后剩余自由度']==0
    result=posted.json()
    assert result['origin']=='site' and result['check']['state']=='pending'
    assert '可行取法' in result['answer'] and '唯一解' not in result['answer']


def test_next_hint_is_read_only_local_and_separate_from_an_answer(chat):
    api,calls,_=chat
    base=api.get('/api/progress').json()
    info=api.get(PATH).json()
    eq='x+y=3，2x+3y=8'
    for body in [
        {'question':eq},{'question':'x=1 对吗？','previous':[eq]},
        {'context':{'exercise_id':'det-01'}},{'context':EX},
    ]:
        resp=api.post(PATH+'/check',json={**body,'hint':True})
        assert resp.status_code==200
        data=resp.json()
        assert set(data)=={'kind','line','title','action','prompt'} and data['kind']=='hint'
        assert '我的第一行' not in resp.text and 'y=2' not in resp.text
    for invalid in [
        {'question':eq,'reply':'编造的答案'}, {'question':eq,'context':EX},
        {'context':{'attempt_id':'0'*32,'index':0,'steps':['1=2']}},
        {'context':{'exercise_id':'missing'}}, {'context':{**EX,'steps':['1'*801]}},
        {'question':eq,'hint':'yes'}, {'context':EX,'previous':['1=2']},
    ]:
        assert api.post(PATH+'/check',json={'hint':True,**invalid}).status_code==422
    assert api.post(PATH+'/check',json={'context':{'exercise_id':'det-01'}}).status_code==422
    full=api.post(PATH+'/check',json={'question':eq}).json()
    assert full['kind']=='math' and 'y=2' in full['answer']
    assert not calls and api.get(PATH).json()==info and not api.get('/api/sessions').json()
    assert api.get('/api/progress').json()==base
