"""A correct endpoint can never repair an earlier line or a broken chain."""

import pytest

from coach.engine import diagnose, get_exercise
from coach.process_coach import explain
from coach.tutor_feedback import draft_note


def review(key, *steps):
    ex = get_exercise(key)
    return explain(ex, diagnose(ex, list(steps)))


@pytest.mark.parametrize('key,line,n', [
    ('det-01', '行列式为 8-3=4', 1),
    ('det-01', 'det(A)＝8-3＝4', 2),
    ('det-01', '5=8-4=det(A)', 1),
    ('det-01', '8-3=4', 1),
    ('orthogonality-01', 's=uᵀv=2=−2', 3),
    ('orthogonality-01', 'u·v=2=−2!=0', 2),
    ('orthogonality-02', 'p=2u=(1,2)', 2),
    ('linear-systems-01', 'x=(1,1)=(1,2)', 2),
])
def test_equality_ordinal_refers_to_the_original_entry(key, line, n):
    d = review(key, line)
    assert d['steps'][0]['chain_position'] == n
    assert f'原稿第 {n} 个等号' in d['steps'][0]['reason']
    assert d['steps'][0]['text'] == line
    assert d['status'] == 'needs_revision'


def test_no_caret_target_for_correct_steps_or_unparseable_text():
    for line in ['det(A)=8-3=5', 'det(A)=未知=5', '5', '1=2', 'det(A)=5']:
        step = review('det-01', line)['steps'][0]
        assert 'chain_position' not in step


@pytest.mark.parametrize('key, line, correct', [
    ('det-01', 'det(A) = 8-3 = 5', True),
    ('det-01', '5=2*4-3*1=det(A)', True),
    ('det-01', '8-3=5', True),
    ('det-01', '行列式为2×4−3×1=8-3=5。', True),
    ('det-01', '行列式为2×4+3×1=8+3=11。', False),
    ('linear-systems-01', 'x=(1,2)=(2/2,4/2)', True),
    ('linear-systems-01', 'x=(1,2/3)=(1,4/6)', False),
    ('product-01', 'AB=[[4,6],[1,3]]=[[4,2*3],[1,3]]', True),
    ('product-06', 'AB=3+4=7', True),
])
@pytest.mark.parametrize('prior', ['1=2', '由另一个引理可知解是唯一的'])
def test_verified_numeric_endpoint_after_prior_issue(key, line, correct, prior):
    d = review(key, prior, line)
    assert not d['goal_reached'] and d['first_issue']==0
    assert d['final_check']=={'index':1,'correct':correct}
    note = draft_note(get_exercise(key), [prior,line])
    assert note['line']==1 and note['state'] in ('issue','pending')
    assert ('末行结果正确' if correct else '末行结果也不符') in note['detail']


@pytest.mark.parametrize('line, match, correct', [
    ('det(A)=8−4=5', '第 2 个等号', True),
    ('5=8-4=det(A)', '第 1 个等号', True),
    ('det(A)=2*4-3*1=8−3=6', '第 3 个等号', False),
    ('det(A)=2*4+3*1=5', '加号', True),
    ('det(A)=8-3=4=5', '第 2 个等号', True),
    ('8-3=4', '第 1 个等号', False),
    ('行列式为 8-3=4', '第 1 个等号', False),
    ('答案是 8-3＝5＝4', '第 2 个等号', False),
    ('det(A)＝8-3＝4', '第 2 个等号', False),
])
def test_pinpoint_disagreement_even_if_last_number_happens_to_be_right(line, match, correct):
    d = review('det-01', line)
    assert d['first_issue']==0 and not d['goal_reached']
    assert d['steps'][0]['status']=='incorrect' and 'final_check' not in d
    detail = d['coach']['detail']
    assert match in detail
    assert ('单独符合' if correct else '也不符合') in detail
    note = draft_note(get_exercise('det-01'),[line])
    assert note['state']=='issue' and note['detail']==detail


def test_matrix_conflicts_point_to_a_specific_entry_even_for_a_dependent_row():
    text='x=(1,1)=(1,2)'
    for prefix in [[],['1=2']]:
        d = review('linear-systems-01',*prefix,text)
        assert 'final_check' not in d and d['first_issue']==0
        line = d['steps'][-1]
        assert line['status']==('dependent' if prefix else 'incorrect')
        for part in ['第 2 个等号','第 2 行第 1 列','单独符合']:
            assert part in line['reason']
            assert part in draft_note(get_exercise('linear-systems-01'),prefix+[text])['detail']


def test_two_distinct_valid_solutions_are_not_equal():
    from coach.process_coach import contextual_hint
    d=review('linear-systems-02','x=(1,0,2)=(1,1,1)')
    assert d['status']=='needs_revision'
    assert '第 2 行第 1 列' in d['coach']['detail'] and '单独符合' in d['coach']['detail']
    for level in range(1,4):
        hint = contextual_hint(d['coach'], level, '', [])
        assert '等' in hint and '减法' not in hint


@pytest.mark.parametrize('line', [
    '1+4=5', '3+2=5=5', 'x=5=5', 'det(A)=某个式子=5', 'det(A)==5',
    'det(A)=1/0=5', 'det(A)=5=5=5=5=5=5', 'det(A)=det(A)=5',
    'det(A)=5=6=5', 'det(A)=8-3=5？', '5=det(A)=5',
])
def test_no_independent_success_for_ambiguous_incomplete_or_unrelated_chains(line):
    d=review('det-01','1=2',line)
    assert not d['goal_reached'] and 'final_check' not in d
    assert d['first_issue']==0 and d['steps'][1]['status']=='dependent'


def test_correct_chain_needs_no_extra_status_and_revision_can_resolve_it():
    for line in ['det(A)=2*4−3=5','5=8-3=det(A)']:
        d=review('det-01',line)
        assert d['goal_reached'] and 'final_check' not in d and 'chain_issue' not in d['steps'][0]
