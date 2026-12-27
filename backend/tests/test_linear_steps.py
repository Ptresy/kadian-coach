"""Give credit for checked equations without fabricating omitted reasoning."""
import pytest
import sympy as sp

from coach.curriculum import get_exercise
from coach.engine import diagnose, generate_variant
from coach.process_coach import explain
from coach.step_analysis import prepare, verified_condition
from coach.tutor_feedback import draft_note

UNIQUE = 'linear-systems-01'
FREE = 'linear-systems-02'
LS = 'orthogonality-04'
V = 'eigenvectors-01'
END = 'x=(1,2)'
FIT = 'x=(5/6,3/2)'


def check(qid, *steps):
    ex = get_exercise(qid)
    return explain(ex, diagnose(ex, list(steps)))


@pytest.mark.parametrize('qid,steps,rank', [
    (UNIQUE, ['x₁+x₂=3','2x₁+3x₂=8','(1,2)'], 2),
    (UNIQUE, ['x₁=3-x₂','2x₁+3x₂=8',END], 2),
    (UNIQUE, ['x₁+x₂=3','x₂=2',END], 2),
    (UNIQUE, ['x₁+x₂=3','消元得 x₂=2',END], 2),
    (UNIQUE, ['x₁+x₂=3','消元后得：x₂=2',END], 2),
    (UNIQUE, ['x₁+x₂=3','化简得 x₂=2',END], 2),
    (UNIQUE, ['Ax=b','[1 1;0 1]x=(3,2)',END], 2),
    (UNIQUE, ['x+y=3','2x+3y=8',END], 2),
    (UNIQUE, ['x+y=3','y=2',END], 2),
    (UNIQUE, ['x1+x2=3; x2=2',END], 2),
    (UNIQUE, ['3=x_{1}+x_{2}', '4x_2=8',END], 2),
    (UNIQUE, [r'\begin{cases}x_1+x_2=3\\2x_1+3x_2=8\end{cases}',END], 2),
    (UNIQUE, ['x₁+x₂=3','2x₁+3x₂=8','x₁=1','x₂=2'], 2),
    (FREE, ['x1+x2+x3=3','x2+x3=2','x=(1,0,2)'], 2),
    (FREE, ['x+y+z=3','y+z=2','x=(1,1,1)'], 2),
    ('linear-systems-04',['x₁+x₂=3','x₂=1','x=(2,1)'], 2),
    ('linear-combination-01',['Ac=b','c₁+c₂=1','2c₂=-2','c=(2,-1)'], 2),
    ('linear-combination-02',['c₁+c₂=0','c₂+c₃=1','c₁+c₃=3','c=(1,-1,2)'], 3),
    ('linear-combination-03',['c1+c3=2','c2+c3=2','c=(1,1,1)'], 2),
    ('homogeneous-systems-01',['Av=0','v₁+2v₂=0','v=(-2,1)'], 1),
    ('homogeneous-systems-02',['v₁=-v₃','v₂=v₃','v=(-1,1,1)'], 2),
    ('linear-independence-02',['c₁+c₃=0','c₂+c₃=0','c=(-1,-1,1)'], 2),
    (V, ['Av=2v','v₁=v₂','v=(1,1)'], 1),
    (V, ['2*v=A*v','-v_1+v_2=0','v=(-2,-2)'], 1),
    ('eigenvectors-02',['Av=3v','v₁=v₂','v=(-1,-1)'], 1),
    (LS, ['3x₁+3x₂=7','2x₂=3',FIT], 2),
    (LS, ['3x₁+3x₂=7','x₂=3/2',FIT], 2),
    (LS, ['3x₁+3x₂=7','整理得：x₂=3/2',FIT], 2),
    (LS, ['x₁=7/3-x₂','2x₂=3',FIT], 2),
    (LS, ['3x+3y=7','2y=3',FIT], 2),
    (LS, ['AᵀAx=Aᵀb','[3 3;3 5]x=(7,10)',FIT],2),
])
def test_accept_elimination_and_measure_the_independent_evidence(qid, steps, rank):
    d = check(qid, *steps)
    assert d['goal_reached'] and not d.get('first_issue'), d['steps']
    feedback = d['coach']
    assert feedback['process']=='supported' and feedback['label']=='关键方程和结果都已核对'
    eq = feedback['equations']
    assert eq['independent']==eq['needed']==rank and eq['lines'] and not eq['repeated']
    assert [s['text'] for s in d['steps']] == steps
    assert all(d['steps'][i-1]['status']=='verified' for i in eq['lines'])
    ex = get_exercise(qid)
    note = draft_note(ex, steps)
    assert note['state']=='ok' and '独立方程' in note['detail']
    prepared = prepare({'已提交的步骤':steps, '规则核验':[s['status'] for s in d['steps']],
                        '过程类型':feedback['process'], **verified_condition(ex,d)})
    assert prepared['规则结论']=='clear' and prepared['核对步号']==0


@pytest.mark.parametrize('qid,steps,lines', [
    (UNIQUE,['x₁+x₂=3','2x₁+2x₂=6',END], [1]),
    (UNIQUE,['x+y=3','3=x+y',END], [1]),
    (LS,['AᵀAx=Aᵀb','3x₁+3x₂=7','6x1+6x2=14',FIT], [2]),
    (LS,['3x₁+3x₂=7','x₂=3/2','x₁=5/6'], [1]),
    (FREE,['x2+x3=2','x=(1,1,1)'], [1]),
])
def test_partial_setup_does_not_receive_unwritten_credit(qid, steps, lines):
    d = check(qid, *steps)
    assert d['goal_reached'] and d['coach']['process']=='result_only'
    info=d['coach']['equations']
    assert info['lines']==lines and info['independent']==1 and info['needed']==2
    if len(steps)>2 and 'x₂=3/2' not in steps:
        assert info['repeated']==[len(steps)-1]
    assert '部分方程' in d['coach']['label']


@pytest.mark.parametrize('qid,entry,last', [
    (UNIQUE, 'x₁+x₂=4', END), (UNIQUE,'x₂=3',END), (UNIQUE,'x-y=1',END),
    (UNIQUE,'x1+x2=3;x2=1',END), (UNIQUE,'[1 1;0 1]x=(3,1)',END),
    ('linear-combination-01','c₁+c₂=0','c=(2,-1)'),
    ('homogeneous-systems-01','v₁+3v₂=0','v=(-2,1)'),
    (V,'v₁=-v₂','v=(1,1)'), (V,'Av=3v','v=(1,1)'),
    (LS, '3x₁+5x₂=9', FIT), (LS,'x₂=1/2', FIT),
    (UNIQUE,'消元得 x₂=3', END), (LS,'化简后得 x₂=1/2', FIT),
])
def test_wrong_equation_cannot_be_rescued_by_a_correct_vector(qid, entry, last):
    d = check(qid, entry, last)
    assert d['status']=='needs_revision' and d['first_issue']==0 and not d['goal_reached'], d
    assert d['final_check']['correct'] and 'equations' not in d['coach']
    note = draft_note(get_exercise(qid),[entry,last])
    assert note['state']=='issue' and note['line']==1 and '末行结果正确' in note['detail']


@pytest.mark.parametrize('qid,entry', [
    (UNIQUE,'x₁=1'),(LS,'x₂=3/2'),(V,'v₁=1'),(FREE,'x₃=2'),
    ('linear-combination-01','c₂=-1'),
])
def test_partial_component_by_itself_still_requests_missing_numbers(qid,entry):
    d = check(qid,entry)
    assert d['status']=='uncertain' and not d['goal_reached']
    assert '还缺' in d['steps'][0]['reason'] and 'equations' not in d['coach']


@pytest.mark.parametrize('qid,entry,last', [
    (UNIQUE,'Ax=b',END), (V,'Av=2v','v=(1,1)'),
    (LS,'AᵀAx=Aᵀb', FIT), (LS,'Aᵀ(b−Ax)=0', FIT),
    (LS,'AᵀAx=(7,10)',FIT), (LS,'[3 3;3 5]x=Aᵀb',FIT),
])
def test_a_definition_does_not_count_as_numeric_work(qid,entry,last):
    only = check(qid,entry)
    assert not only['goal_reached'] and only['status']=='in_progress'
    d=check(qid,entry,last)
    assert d['goal_reached'] and d['coach']['process']=='result_only' and 'equations' not in d['coach']


@pytest.mark.parametrize('entry', [
    'x₁*x₂=2', 'x₁=1/x₂','x1+x₃=3','x₁+x₂=3;','x+y=3,其他',
    'x1+y=3','x + x₂=3','c₁+c₂=3','x1+x2=3=3','0x₁=0','0x₂=1',
    'x₁=1;x₁=1','x1=1 0','1/2x₁+x₂=5/2','[1 1;0 1]x=[[3,2]]',
    'x_1=1/0','3 x 1=3','x₁+x₂≈3','x₁+x₂≤3','x1+__foo__=2',
])
def test_do_not_discard_dimensions_mixed_notation_or_trailing_claims(entry):
    d = check(UNIQUE,entry,END)
    assert not d['goal_reached'] and d['coach']['process']!='supported', d


def test_a_possible_special_choice_is_not_an_equivalent_system():
    d = check(FREE,'x₁+x₂=3','x=(1,2,0)')
    assert d['status']=='uncertain' and 'equations' not in d['coach']
    d = check('homogeneous-systems-01','v₁+2v₂=0','v=(0,0)')
    assert d['status']=='needs_revision' and not d['goal_reached']


def test_an_exercise_variant_uses_its_own_equations_and_rank():
    for qid in (UNIQUE,FREE,'linear-combination-01',LS):
        ex = get_exercise(qid)
        for seed in range(7):
            spec = generate_variant(qid,seed)['answer']
            if spec['mode'] not in ('solution','least-squares'):
                continue
            e = {**ex,'_check':spec,'matrices':spec['matrices']}
            a,b = (sp.Matrix(spec['matrices'][k]) for k in ('A','b'))
            if qid==LS:
                a,b = a.T*a,a.T*b
            x, symbols = a.gauss_jordan_solve(b)
            x = x.subs(dict.fromkeys(symbols,0))
            target=spec['target']
            final=target+'='+str(x.tolist())
            left=str(a.tolist())+target+'='
            d=explain(e,diagnose(e,[left+str(b.tolist()), final]))
            assert d['goal_reached'] and d['coach']['equations']['independent']==a.rank(), d
            b[0]+=1
            assert not diagnose(e,[left+str(b.tolist()), final])['goal_reached']
