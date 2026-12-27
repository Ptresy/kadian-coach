"""A withheld explanation must be traceable without exposing any discarded prose."""
import json

import pytest

from coach import cloud_review
from coach.curriculum import get_exercise
from coach.engine import diagnose
from coach.process_coach import explain
from coach.step_analysis import analyze, prepare, verified_condition

PRIVATE = '来自模型的不可见占位串'
BASE = dict(strength='满足题设。', issue='注意检验条件。', explanation='可用内积检验。', next_step='再核对一次。')


def sample(n):
    ex = get_exercise(f'orthogonality-{n:02d}')
    steps = [{1: 's=-2', 2: 'p=u', 3: 'p=a₂-a₁'}[n]]
    d = explain(ex, diagnose(ex, steps))
    return prepare({
        '已提交的步骤': steps, '规则核验': ['verified'], '过程类型': d['coach']['process'],
        **verified_condition(ex, d),
    })


def review(monkeypatch, n, patch=None, *, body=None):
    calls = []
    lesson = sample(n)
    if body is None:
        body = json.dumps({**BASE, 'strength': PRIVATE, **(patch or {})})

    def complete(settings, payload):
        calls.append(payload)
        return json.dumps({'choices': [{'message': {'content': body}}]})

    monkeypatch.setattr(cloud_review, '_completion', complete)
    result = analyze(('url', 'model'), lesson)
    report = result['analysis']
    assert report['step'] == 0 and report['finding'] == 'clear'
    assert report['equivalence'] == lesson['等价性核对']
    assert len(calls) == 1
    return result, calls[0]['messages'][0]['content']


@pytest.mark.parametrize('patch, code', [
    ({'explanation': '残差为零。'}, 'numeric_conflict'),
    ({'issue': 'Aᵀ(b−p)=(1,0)ᵀ。'}, 'numeric_conflict'),
    ({'issue': '投影结果有误。'}, 'verdict_conflict'),
    ({'issue': '应改用标准答案，投影不成立。'}, 'verdict_conflict'),
    ({'issue': '第 1 步已补全。'}, 'step_reference'),
    ({'issue': '第1行对应的步骤有误。'}, 'step_reference'),
    ({'next_step': '这道题 5 分。'}, 'score_claim'),
    ({'strength': '给这题10分中的8分。'}, 'score_claim'),
    ({'issue': '正确概率 90％。'}, 'score_claim'),
    ({'issue': '<div>第 1 行</div>'}, 'unsafe_format'),
    ({'issue': '<u,v href="x">内积</u,v>'}, 'unsafe_format'),
    ({'issue': '请见 HTTPS://invalid.example/'}, 'unsafe_format'),
    ({'issue': '请见 https://invalid.example/'}, 'unsafe_format'),
    ({'finding': 'error', 'step': 1}, 'verdict_conflict'),
    ({'finding': 'uncertain', 'step': 1}, 'verdict_conflict'),
    ({'step': True}, 'invalid_format'),
    ({'step': 7}, 'invalid_format'),
    ({'step': 1}, 'step_reference'),
    ({'explanation': ''}, 'invalid_format'),
    ({'strength': None}, 'invalid_format'),
])
def test_only_fixed_categories_and_local_values_survive(monkeypatch, patch, code):
    result, _ = review(monkeypatch, 3, patch)
    assert result['analysis']['withheld'] is True
    assert result['analysis']['withheld_reason'] == code
    assert '已隐藏' in result['feedback']['issue']
    assert '残差' in result['feedback']['explanation']
    output = json.dumps(result, ensure_ascii=False)
    assert PRIVATE not in output
    for value in patch.values():
        if isinstance(value, str) and len(value) > 5:
            assert value not in output


@pytest.mark.parametrize('body', [
    None, '[]', '[{}]', '{}{}', '{"strength":', '123', 'bad json', '{"step":false}',
])
def test_broken_structure_never_supplies_a_reason(monkeypatch, body):
    result, _ = review(monkeypatch, 2, body=body if body is not None else PRIVATE)
    assert result['analysis']['withheld_reason'] == 'invalid_format'
    assert PRIVATE not in json.dumps(result, ensure_ascii=False)


@pytest.mark.parametrize('n, text', [
    (1, '第 2 分量对应的乘积是 -1。'), (1, '将 -1 和 -2 分别加上去。'),
    (1, '<u, v>=-2。'), (1, '⟨v,u⟩=-2。'),
    (1, 'uᵀv 不等于零，因此两向量不正交。'), (1, '按对应分量求和，结果是负二。'),
    (2, 'b−p=(2,-1)ᵀ，uᵀ(b−p)=0。'), (2, '先把 1 分之 1 化成 1。'),
    (3, '第 3 分量来自两个列向量的差。'), (3, '矩阵 A 的第 1 行可直接代入。'),
    (3, 'A 的第2行与系数列相乘。'), (3, 'Aᵀ(b−p)=(0,0)ᵀ，残差不为零。'),
])
def test_precise_mathematical_language_is_not_a_grade_or_step(monkeypatch, n, text):
    result, instruction = review(monkeypatch, n, {'explanation': text})
    assert not result['analysis']['withheld']
    assert 'withheld_reason' not in result['analysis']
    assert result['feedback']['explanation'] == text
    assert '已验数值' in instruction
    if n == 3:
        assert 'Aᵀ(b−p)' in instruction and 'b−p' in instruction
