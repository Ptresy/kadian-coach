"""One short explanation of verified work, without leaking a self-check or changing grades."""
from copy import deepcopy
import json

import pytest

from coach import cloud_review, review_brief, review_format
from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.process_coach import explain
from coach.step_analysis import analyze, prepare, verified_condition

PRIVATE = 'untrusted-marker'
ANSWER = dict(strength='已经核对。', issue='复查条件。', explanation='核对乘积。', next_step='再代回一次。')


def review(monkeypatch, problem, steps, content):
    ex = deepcopy(get_exercise(f'orthogonality-{problem:02d}'))
    d = explain(ex, diagnose(ex, steps))
    assert d['goal_reached']
    ex['_check']['matrices'][PRIVATE] = [[7346726]]
    evidence = verified_condition(ex, d)
    material = prepare({
        **evidence, '题目':ex['prompt'], '公式':ex['latex'],
        '已提交的步骤':steps, '规则核验':[s['status'] for s in d['steps']],
        '过程类型':d['coach']['process'], '过程核对依据':d['coach']['detail'],
    })
    snapshot = deepcopy(material)
    calls = []
    def send(_, payload):
        calls.append(payload)
        return json.dumps({'choices':[{'finish_reason':'stop', 'message':{'content':content}}]})
    monkeypatch.setattr(cloud_review, '_completion', send)
    result = analyze(('x','demo'), material)
    assert len(calls) == 1 and calls[0]['response_format'] == {'type':'json_object'}
    assert snapshot == material and result['analysis']['steps'] == material['原稿']
    assert result['analysis']['basis'] == material['过程核对依据']
    assert result['analysis']['finding'] == 'clear' and result['analysis']['step'] == 0
    assert PRIVATE not in json.dumps([calls,result], ensure_ascii=False)
    system, question = [m['content'] for m in calls[0]['messages']]
    assert 'json' in system and '复算过程由本站提供' in system
    body = json.loads(question)
    assert body['原稿'] == snapshot['原稿']
    assert body['等价性核对'] == snapshot['等价性核对'] and body['已验数值'] == snapshot['已验数值']
    assert body['复算过程'] == [row['value'] for row in d['coach']['walk']['rows']]
    assert '公式' not in body and '过程核对依据' not in body and 'options' not in question
    assert '7346726' not in question and body['核对步号'] == 0 and body['规则结论'] == 'clear'
    assert list(body)[-1] == '返回要求' and all(k in body['返回要求'] for k in review_format.FIELDS)
    assert '不引用原稿编号' in body['返回要求'] and '行号' in body['返回要求']
    return result, body


@pytest.mark.parametrize('problem,steps,names',[
    (1, ['-2'], ['u','v']), (2, ['p=u'], ['u','b']), (3, ['p=a₂-a₁'], ['A','b']),
    (4, ['3x₁+3x₂=7','2x₂=3','x=(AᵀA)⁻¹Aᵀb=(5/6,3/2)'], ['A','b']),
    (4, ['x=(5/6,3/2)'], ['A','b']),
])
def test_only_operands_and_verified_arithmetic_are_relayed(monkeypatch, problem, steps, names):
    result, question = review(monkeypatch, problem, steps, json.dumps(ANSWER))
    assert list(question['题设数据']) == names
    assert result['feedback'] == ANSWER and not result['analysis']['withheld']
    if problem == 4:
        assert question['题设数据']['A'] == [['1','0'],['1','1'],['1','2']]
        assert 'x+h' in question['自查方向']


@pytest.mark.parametrize('prefix,kind', [
    ('\x60\x60\x60json\n', 'malformed_fence'), ('<think></think>', 'markup'),
    ('｛', 'typographic'), ('解释一下', 'prefixed_object'), ('备注\n', 'prefixed_object'),
])
def test_untrusted_preamble_is_rejected_even_when_followed_by_valid_json(monkeypatch, prefix, kind):
    result, _ = review(monkeypatch, 4, ['x=(5/6,3/2)'], prefix+PRIVATE+json.dumps(ANSWER))
    info = result['analysis']
    assert info['withheld'] and info['format_detail'] == 'unexpected_start' and info['format_shape'] == kind
    assert '1/6' in result['feedback']['explanation']


def test_prose_alone_is_not_a_review(monkeypatch):
    result, _ = review(monkeypatch, 1, ['-2'], PRIVATE)
    assert result['analysis']['format_shape'] == 'non_object'


@pytest.mark.parametrize('extra,kind', [
    ({'step':1}, 'different_step'), ({'issue':'第1行已证明'}, 'numbered_prose'),
])
def test_step_conflicts_keep_only_the_category(monkeypatch, extra, kind):
    content = json.dumps({**ANSWER, 'strength':PRIVATE, **extra})
    result, _ = review(monkeypatch, 4, ['3x₁+3x₂=7','2x₂=3','x=(5/6,3/2)'], content)
    info = result['analysis']
    assert info['withheld_reason'] == 'step_reference' and info['reference_issue'] == kind
    assert '1/6' in result['feedback']['explanation']


def test_an_old_verified_attempt_can_still_provide_its_public_problem():
    prompt, request = review_brief.messages({
        '原稿':[], '公式':'u,v', '等价性核对':'已核对', '已验数值':{'uᵀv':'0'},
    }, '仅解释')
    assert 'uᵀv' in prompt and request['公式'] == 'u,v' and '题设数据' not in request
