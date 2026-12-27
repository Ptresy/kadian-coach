"""Decode one complete cloud response, keep no rejected message in the result."""
import json

import pytest

from coach import cloud_review
from coach.step_analysis import analyze


FEEDBACK = {
    'strength': '写出了投影向量。', 'issue': '核对垂直条件。', 'next_step': '代回检查。',
    'explanation': '残差与列空间正交。',
}
BODY = json.dumps(FEEDBACK, ensure_ascii=False)
PRIVATE = '不要回传的云端片段'
MATERIAL = {
    '等价性核对':'已检验。', '规则结论':'clear', '核对步号':0,
    '原稿':[{'number':1,'text':'p=u','state':'verified'}],
    '已验数值':{'p':['1','2'], 'b−p':['2','-1'], 'uᵀ(b−p)':'0'},
}


def raw(content, reason='stop'):
    return json.dumps({'choices':[{'finish_reason':reason, 'message':{'content':content}}]})


def reply(monkeypatch, answer):
    calls = []

    def respond(settings, payload):
        calls.append(payload)
        return answer

    monkeypatch.setattr(cloud_review, '_completion', respond)
    output = analyze(('x', 'demo'), MATERIAL)
    assert len(calls) == 1
    info = output['analysis']
    assert info['finding'] == 'clear' and info['step'] == 0
    assert PRIVATE not in json.dumps(output, ensure_ascii=False)
    return output


@pytest.mark.parametrize('text', [
    BODY, '  ' + BODY + '\n', '\ufeff' + BODY,
    '\x60\x60\x60JSON\n' + BODY + '\n\x60\x60\x60',
    '\x60\x60\x60\n' + BODY + '\n\x60\x60\x60',
    '\x60\x60\x60json\n' + BODY + '\n\x60\x60\x60',
    '\x60\x60\x60json' + BODY + '\x60\x60\x60',
])
def test_delimiters_around_one_object_are_unambiguous(monkeypatch, text):
    output = reply(monkeypatch, raw(text))
    assert output['feedback'] == FEEDBACK
    assert not output['analysis']['withheld'] and 'format_issue' not in output['analysis']
    assert cloud_review._decode(raw(text)) == FEEDBACK


@pytest.mark.parametrize('answer, code', [
    ('not-json', 'envelope'), ('{}', 'envelope'), ('{"choices":[]}', 'envelope'),
    (raw(None), 'no_content'), (raw('   '), 'no_content'), (raw([]), 'no_content'),
    (raw(BODY, 'length'), 'truncated'), (raw(BODY, 'content_filter'), 'interrupted'),
    (raw('['+BODY+']'), 'not_object'),
    (raw(BODY + BODY), 'multiple'), (raw(BODY+' '+PRIVATE), 'multiple'),
    (raw('{"issue":"'+ PRIVATE +'",'+BODY[1:]), 'duplicate_key'),
    (raw('{"note":{"x":0,"x":1},'+BODY[1:]), 'duplicate_key'),
    (raw('{"n":NaN,'+BODY[1:]), 'invalid_json'),
    (raw(r'{"x":"\(' + PRIVATE + r'\)",'+ BODY[1:]), 'invalid_escape'),
    (raw('{"x":'), 'invalid_json'),
    (raw('\x60\x60\x60json\n'+BODY), 'invalid_json'),
    (raw(BODY+'\n\x60\x60\x60'), 'multiple'), (raw(PRIVATE+BODY), 'invalid_json'),
    (raw(json.dumps({'next_step':PRIVATE})), 'missing_field'),
    (raw(json.dumps({**FEEDBACK, 'issue':None})), 'field_type'),
    (raw(json.dumps({**FEEDBACK, 'issue':' '})), 'empty_field'),
    (raw(json.dumps({**FEEDBACK, 'issue':PRIVATE*150})), 'field_length'),
    (raw(json.dumps({**FEEDBACK, 'issue':'\ud800'})), 'invalid_unicode'),
    (raw(json.dumps({**FEEDBACK, 'issue':'\frac{1}{2}'})), 'invalid_escape'),
    (raw(json.dumps({**FEEDBACK, 'finding':'good'})), 'finding'),
    (raw(json.dumps({**FEEDBACK, 'step':True})), 'step'),
])
def test_malformed_content_never_used_even_with_an_apparently_good_fragment(monkeypatch, answer, code):
    output = reply(monkeypatch, answer)
    info = output['analysis']
    assert info['withheld'] and info['withheld_reason'] == 'invalid_format'
    assert info['format_issue'] == code
    assert output['feedback']['strength'] == MATERIAL['等价性核对']
    assert '已隐藏' in output['feedback']['issue']
    if code not in ('finding','step'):
        with pytest.raises(ValueError):
            cloud_review._decode(answer)


@pytest.mark.parametrize('content', [
    '<strong>格式</strong>', '请点击 HTTPS://invalid.example/', '建议8分', '完成度 80％',
    '第 2 步正确，给 2 分。', '5 分，总分 10 分', '得分为满分。', '本题零分。',
])
def test_ordinary_explanations_must_not_carry_a_grade_or_link(content):
    with pytest.raises(ValueError):
        cloud_review._decode(raw(json.dumps({**FEEDBACK,'issue':content})))


@pytest.mark.parametrize('content', ['第2分量', '1 分之 1', '1 和 2 分别代入', 'A 的第2行'])
def test_ordinary_mathematical_language_is_allowed(content):
    assert cloud_review._decode(raw(json.dumps({**FEEDBACK,'issue':content})))['issue'] == content


@pytest.mark.parametrize('content,detail', [
    (PRIVATE+' '+BODY,'unexpected_start'),
    ('{"strength":"'+PRIVATE+'",','incomplete'),
    ('{"strength":"'+PRIVATE,'incomplete'),
    ('{"strength":"'+PRIVATE+'" "issue":"x"}','delimiter'),
    ('{"strength"："'+PRIVATE+'"}','delimiter'),
    ('{strength:"'+PRIVATE+'"}','property'),
    ('{"strength":'+PRIVATE+'}','value'),
])
def test_bad_json_has_a_fixed_non_text_diagnostic(monkeypatch, content, detail):
    output = reply(monkeypatch, raw(content))
    info = output['analysis']
    assert info['withheld'] and info['format_issue'] == 'invalid_json' and info['format_detail'] == detail
    assert PRIVATE not in json.dumps(info, ensure_ascii=False)
