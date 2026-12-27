"""Check annotated final answers with the same rules as guided practice."""
from fractions import Fraction

import pytest
import sympy as sp
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import read_variant
from coach.storage import Variant

XS='linear-systems-02'
VC='homogeneous-systems-01'
CS='linear-combination-03'
EV='eigenvectors-01'


def original(code):
    return {'exercise_id':code, 'answer':get_exercise(code)['_check']}


@pytest.mark.parametrize('code,entry,choice,display',[
    (XS,'取x₃=0，x=(1,2,0)','x₃=0','x=[[1],[2],[0]]'),
    (XS,'x3=0，x=(1,2,0)','x₃=0','x=[[1],[2],[0]]'),
    (XS,'令自由变量 x_{3}=1/2，代回得 x=(1,3/2,1/2)','x₃=1/2','x=[[1],[3/2],[1/2]]'),
    (XS,'取 x₃=0\nx=(1,2,0)','x₃=0','x=[[1],[2],[0]]'),
    (XS,'取 z=1，x=1，y=1','z=1','x=[[1],[1],[1]]'),
    (XS,'取x₃=0，x₂=2，x₁=1','x₃=0','x=[[1],[2],[0]]'),
    (XS,'取x₃=0，得一组特解 x=(1,2,0)','x₃=0','x=[[1],[2],[0]]'),
    (XS,'取x₃=0，特解为(1,2,0)ᵀ','x₃=0','x=[[1],[2],[0]]'),
    (XS,'(1,2,0)，其中 x₃=0','x₃=0','x=[[1],[2],[0]]'),
    (XS,'x=(1,1,1)，其中 x₃=1','x₃=1','x=[[1],[1],[1]]'),
    (XS,'x=(1,2,0)ᵀ，取 x₃=0','x₃=0','x=[[1],[2],[0]]'),
    (XS,'x₃=0, (1,2,0)ᵀ','x₃=0','x=[[1],[2],[0]]'),
    (CS,'取 c3=1；c=(1,1,1)','c₃=1','c=[[1],[1],[1]]'),
    (VC,'令 v₂=1，v=(-2,1)','v₂=1','v=[[-2],[1]]'),
    (EV,'取 v₂=-1，得特征向量为(-1,-1)','v₂=-1','v=[[-1],[-1]]'),
    (EV,'v=(3,3)，其中 v₁=3','v₁=3','v=[[3],[3]]'),
])
def test_independent_and_worked_readings_agree(code,entry,choice,display):
    payload=original(code)
    data=read_variant(payload,entry)
    assert data.display==display and choice in data.layout
    assert data.expression==entry
    assert check_answer(payload['answer'],data.expression)
    graded=diagnose(get_exercise(code),[entry])
    assert graded['goal_reached'] and graded['steps'][0]['text']==entry


@pytest.mark.parametrize('entry',[
    '取x₃=0，x=(1,3,0)', '任取x1=1，x=(1,2,0)', '取x₁=0，x=(0,2,0)',
    '取自由变量x₁=1，x=(1,1,1)', 'x=(1,2,0)，其中任取x₁=1',
])
def test_preview_never_solves_or_silently_drops_an_incorrect_claim(monkeypatch,entry):
    original_spec=original(XS)
    with monkeypatch.context() as ctx:
        ctx.setattr('coach.solution_picks._given',lambda *_: pytest.fail('solved before submission'))
        ctx.setattr('coach.course_exercises._matches',lambda *_: pytest.fail('graded before submission'))
        answer=read_variant(original_spec,entry)
        assert set(answer.preview())=={'reading','layout'}
        assert '正确' not in answer.display and '错误' not in answer.display
        if '任取' in entry or '自由' in entry:
            assert '自由' in answer.layout
    assert not check_answer(original_spec['answer'],answer.expression)
    assert not diagnose(get_exercise(XS),[entry])['goal_reached']


@pytest.mark.parametrize('code,entry',[
    (XS,'取x3=2，x=(1,2,0)'),(XS,'x=(1,1,1)，其中x₃=0'),(XS,'取x3=0'),
    (XS,'取x3=0，x=(1,2,0)，x₃=1'),(XS,'取x3=0，x=(1,2,0)，错误'),
    (XS,'取x3=0，特征向量为(1,2,0)'),(XS,'取x3=0，通解为(1,2,0)'),
    (XS,'取x3=0，x=(1,2,0) 或 x=(1,1,1)'),(XS,'取x3=0，x=(1,2,0)+1'),
    (XS,'取x3=0，c=(1,2,0)'),(XS,'取x₃=0，x=(1,2,0)，其中x₃=0'),
    (XS,'取x₃=0，x₁=1，x₁=2'),(XS,'取x₃=1/0，x=(1,2,0)'),
    (XS,'令x₃=t，x=(1,2,0)'),(XS,'x=(1,2,0)，其中x3=0，而且x1=1'),
    (EV,'取 v₁=1，特解为(1,1)'),(CS,'取x3=1，c=(1,1,1)'),
])
def test_malformed_or_contradictory_entries_cannot_pass(code,entry):
    payload=original(code)
    with pytest.raises(ValueError):
        read_variant(payload,entry)
    assert not check_answer(payload['answer'],entry)
    assert not diagnose(get_exercise(code),[entry])['goal_reached']


@pytest.mark.parametrize('entry',[
    '特解=(1,2,0)','一组特解是 (1,1,1)ᵀ','方程组的特解 x=(1,2,0)','解得一个特解为 x=(1,2,0)',
])
def test_explicit_particular_solution_needs_no_redundant_derivation(entry):
    payload=original(XS)
    read=read_variant(payload,entry)
    assert check_answer(payload['answer'],read.expression)
    assert check_answer(payload['answer'],entry)
    assert diagnose(get_exercise(XS),[entry])['goal_reached']
    assert not check_answer(original(EV)['answer'],entry)


def test_same_preview_structure_for_zero_nonzero_and_forced_values():
    for key,entry,ok in [
        (VC,'取 v₂=0，v=(0,0)',False), (EV,'取 v₂=0，v=(0,0)',False),
        ('linear-systems-01','取x₁=1，x=(1,2)',True),
        ('linear-systems-01','取自由变量x₁=1，x=(1,2)',False),
    ]:
        payload=original(key)
        read=read_variant(payload,entry)
        assert read.display and check_answer(payload['answer'],read.expression)==ok


def test_randomized_particular_choices_use_actual_variant_equations():
    for key in (XS,CS):
        for seed in range(24):
            payload=generate_variant(key,seed)
            spec=payload['answer']
            a,b=(sp.Matrix(spec['matrices'][name]) for name in ('A','b'))
            free=Fraction(seed-10,3)
            x=(a[:,:-1].inv()*(b-a[:,-1]*free)).col_join(sp.Matrix([free]))
            for mistake in (0,1):
                x[0]+=mistake
                target=spec['target']
                entry=f'取{target}₃={free}，{target}=('+','.join(map(str,x))+')'
                read=read_variant(payload,entry)
                assert check_answer(spec,read.expression)==(not mistake)


def test_preview_conflict_is_not_an_attempt_and_consistent_errors_are_graded(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as api:
        api.headers['Authorization']='Bearer '+api.post('/api/auth/guest',json={'name':'试写'}).json()['token']
        lesson=api.post('/api/sessions',json={'exercise_id':XS,'steps':['取x₃=0，x=(1,2,0)']}).json()
        v=api.post('/api/sessions/'+lesson['id']+'/variant',json={}).json()
        uri='/api/variants/'+v['id']
        with api.app.state.db() as db:
            spec=db.get(Variant,v['id']).payload['answer']
        a,b=(sp.Matrix(spec['matrices'][k]) for k in ('A','b'))
        x=(a[:,:-1].inv()*b).col_join(sp.Matrix([0]))
        correct='取x₃=0，x=('+','.join(map(str,x))+')'
        conflict=correct.replace('x₃=0','x₃=1')
        x[0]+=1
        wrong='取x₃=0，x=('+','.join(map(str,x))+')'
        before=api.get('/api/progress').json()
        for suffix in ('/preview','/answer'):
            res=api.post(uri+suffix,json={'answer':conflict})
            assert res.status_code==422 and '第 3 个分量' in res.json()['detail'] and '不计作答' in res.json()['detail']
        for answer in (correct,wrong):
            res=api.post(uri+'/preview',json={'answer':answer})
            assert res.status_code==200 and 'x₃=0' in res.json()['layout']
        assert api.get('/api/progress').json()==before
        with api.app.state.db() as db:
            assert db.get(Variant,v['id']).attempts==0
        miss=api.post(uri+'/answer',json={'answer':wrong}).json()
        assert not miss['correct'] and miss['attempts']==1
        fixed=api.post(uri+'/answer',json={'answer':correct}).json()
        assert fixed['correct'] and not fixed['first_correct'] and fixed['attempts']==2
        with api.app.state.db() as db:
            assert [row['response'] for row in db.get(Variant,v['id']).submissions]==[wrong,correct]
