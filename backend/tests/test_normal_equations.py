"""Recognize verified normal equations without turning a setup into a final answer."""
import pytest
import sympy as sp

from coach.curriculum import get_exercise
from coach.engine import check_answer, diagnose, generate_variant
from coach.math_input import read_variant
from coach.process_coach import explain
from coach.step_analysis import verified_condition
from coach.tutor_feedback import draft_note
from coach.variant_reading import FormatIssue

LS = get_exercise('orthogonality-04')
PLANE = get_exercise('orthogonality-03')
END = 'x=(5/6,3/2)'


@pytest.mark.parametrize('line', [
    'AᵀAx=Aᵀb', 'A^T*A*x=A^T*b', 'Aᵀb = Aᵀ A x',
    '正规方程：AᵀAx=Aᵀb', '正规方程为 AᵀA x̂=Aᵀb',
    r'A^{T} A \hat{x}=A^{T} b', r'A^\top(Ax-b)=0',
    'Aᵀ(b-Ax)=0', '0=Aᵀ(Ax−b)', 'Aᵀ(A*x-b)=(0,0)ᵀ',
    'AᵀAx=(7,10)', '[[3,3],[3,5]]x=Aᵀb',
    '[[3,3],[3,5]]*x=[[7],[10]]','[3 3;3 5]x=(7,10)',
    '（7，10）ᵀ=[3 3;3 5]x', '[3,5;3,3]x=(10,7)',
    r'\begin{pmatrix}3&3\\3&5\end{pmatrix}x=\begin{pmatrix}7\\10\end{pmatrix}',
    '3x₁+3x₂=7', '3x1+5x2=10','3x_1+3x_2=7','7=3x_{1}+3x_{2}',
    '6*x₁+6*x₂=14', '2x₂=3', '6x₁=5', 'x₁+x₂=7/3', '3x₁=7-3x₂',
    '正规方程：3x₁+3x₂=7，3x₁+5x₂=10',
    '3x₁+5x₂=10;3x₁+3x₂=7',
    '3x1+3x2=7\n3x1+5x2=10',
    r'\begin{cases}3x_1+3x_2=7\\3x_1+5x_2=10\end{cases}',
])
def test_setup_is_a_checkpoint_even_for_equivalent_elimination(line):
    only = diagnose(LS,[line])
    assert only['steps'][0]['status'] == 'verified', only['steps'][0]
    assert not only['goal_reached']
    assert '正规方程' in only['steps'][0]['reason']
    assert draft_note(LS,[line])['state'] == 'pending'
    complete = diagnose(LS,[line,END])
    assert complete['status']=='verified' and complete['goal_reached'], complete
    assert not check_answer(LS['_check'],line)


@pytest.mark.parametrize('line', [
    '3x₁+3x₂=8','3x₁−3x₂=7','6x₂=5','3x1+5x2=9,3x1+3x2=7',
    '正规方程：3x1+3x2=7，3x1+5x2=9',
    'AᵀAx=(10,7)', '[[3,3],[3,4]]x=Aᵀb',
    '[3 3;3 5]x=(7,11)', 'Aᵀ(Ax−b)=(0,1)ᵀ',
])
def test_bad_equation_and_good_endpoint_are_reported_independently(line):
    d = explain(LS,diagnose(LS,[line,END]))
    assert d['status']=='needs_revision' and d['first_issue']==0 and not d['goal_reached']
    assert d['final_check']['correct']
    assert '正规方程' in d['coach']['detail'] and '5/6' not in d['coach']['detail']
    note = draft_note(LS,[line,END])
    assert note['state']=='issue' and note['line']==1 and '末行结果正确' in note['detail']


@pytest.mark.parametrize('line', [
    'x₁*x₂=7','x₁/x₂=0','0x₁=0','0x₁=1','3x1+3x2=7=7','3 x 1 + 3 x 2=7',
    '3x₁++3x₂=7','3x₁+3x₃=7','3x₁+3x₂=7，别的条件',
    '[3 3;3 5]x=(7,10,0)','[[3,3],[3,5]]x=[[7,10]]',
    'x=5/6','AᵀAx=Aᵀb=1','Aᵀ(Ax−b)=0=0','Aᵀ(Ax+b)=0',
    'x=(AᵀA)⁻²Aᵀb=(5/6,3/2)','x=(AᵀA)⁻¹Aᵀb+1=(5/6,3/2)',
])
def test_does_not_drop_an_unknown_clause_or_relabel_a_bad_shape(line):
    d = diagnose(LS,[line,END])
    assert d['status']!='verified' and not d['goal_reached'], d


@pytest.mark.parametrize('expr', [
    '(AᵀA)⁻¹Aᵀb', '(AᵀA)^(-1)Aᵀb', '(AᵀA)^{-1}Aᵀb', '(AᵀA)^-1*Aᵀ*b',
    r'(A^\top A)^{-1}(A^\top b)', '(A.T*A)**(-1)*(A.T*b)',
])
@pytest.mark.parametrize('ex, target, prefix, result', [(LS,'x','','(5/6,3/2)'),(PLANE,'p','A','(0,1,1)')])
def test_full_column_rank_formula_is_an_alias_only_with_explicit_numbers(expr, ex, target, prefix, result):
    text = target+'='+prefix+expr
    assert not diagnose(ex,[text])['goal_reached']
    assert diagnose(ex,[text+'='+result])['goal_reached']
    variant = {'exercise_id':ex['id'], 'answer':ex['_check']}
    with pytest.raises(FormatIssue, match='数值向量'):
        read_variant(variant,text)
    preview = read_variant(variant,text+'='+result)
    assert check_answer(ex['_check'],preview.expression)
    assert 'correct' not in preview.preview()
    bad = '(0,0)' if ex is LS else '(1,1,1)'
    wrong = read_variant(variant,text+'='+bad)
    assert not check_answer(ex['_check'],wrong.expression)
    d = diagnose(ex,[text+'='+bad+'='+result])
    assert not d['goal_reached'] and d['steps'][0]['chain_issue']
    with pytest.raises((ValueError,FormatIssue)):
        read_variant(variant,text+'='+bad+'='+result)


def test_component_answers_still_work_and_equations_cannot_replace_a_basis_or_projection():
    for lines in [['x₁=5/6','x₂=3/2'],['x1=5/6,x2=3/2'],['x2=3/2','x1=5/6']]:
        assert diagnose(LS,lines)['goal_reached']
    assert not diagnose(PLANE,['3x₁+3x₂=7'])['goal_reached']
    assert not diagnose(get_exercise('orthogonality-01'),['AᵀAx=Aᵀb'])['goal_reached']


def test_specific_column_or_orthogonality_hint_and_full_residual_after_success():
    for line, clue in [('3x₁+5x₂=9','第 2 列'), ('Aᵀ(b-Ax)=(0,1)ᵀ', '第 2 项非零')]:
        d = diagnose(LS, [line, END])
        assert clue in explain(LS,d)['coach']['detail']
        assert not verified_condition(LS, d)
    d = diagnose(LS, [END])
    facts = verified_condition(LS,d)
    assert facts['已验数值'] == {
        'x':['5/6','3/2'], 'p':['5/6','7/3','23/6'], 'b−p':['1/6','-1/3','1/6'], 'Aᵀ(b−p)':['0','0']
    }
    assert 'Aᵀ(b−Ax)=(0,0)ᵀ' in explain(LS,d)['coach']['detail']
    assert 'b−Ax=(1/6,-1/3,1/6)ᵀ' in draft_note(LS,[END])['detail']
    assert draft_note(LS,['3x₁+5x₂=10'])['state']=='pending'
    assert '继续求解' in draft_note(LS,['3x₁+5x₂=10'])['title']


def test_generated_questions_are_checked_against_their_own_normal_matrix():
    for seed in range(30):
        instance = generate_variant(LS['id'],seed)
        spec = instance['answer']
        ex = {**LS, '_check':spec, 'matrices':spec['matrices']}
        a,b = (sp.Matrix(spec['matrices'][name]) for name in ('A','b'))
        gram,rhs = a.T*a,a.T*b
        sol = gram.inv()*rhs
        answer = 'x='+str(sol.tolist())
        eq = str(gram.tolist())+'x='
        assert diagnose(ex,[eq+str(rhs.tolist()),answer])['goal_reached']
        rhs[0] += 1
        assert not diagnose(ex,[eq+str(rhs.tolist()),answer])['goal_reached']
