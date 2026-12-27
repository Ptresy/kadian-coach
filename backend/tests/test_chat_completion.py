"""Bounded provider responses and continuation. No completion retries."""
import json

import pytest

from coach.chat_completion import decode, InvalidReply


def response(content, finish='stop', **extra):
    return json.dumps({'choices':[{'message':{'role':'assistant', 'content':content,
                       'reasoning_content':'not public',**extra},'finish_reason':finish}]})


@pytest.mark.parametrize('content,expected',[
    ('按第一行展开。','按第一行展开。'),
    ([{'type':'text','text':'从方程'},{'type':'output_text','text':'组开始。'}],'从方程组开始。'),
    ([{'type':'text','text':r'\[x='},{'type':'text','text':r'1/2\]'}],r'\[x=1/2\]'),
    ('  '+('a'*2400)+'  ','a'*2400),
    ('😀'*1200,'😀'*1200),
])
def test_only_explicit_text_is_shown(content,expected):
    message=response(content)
    for raw in (message, '\ufeff'+message, message.encode()):
        assert decode(raw)==(expected,False)


@pytest.mark.parametrize('done,tail', [
    ('先算行列式。','接下来设'),
    ('先看这两列。',r'\[Q=\begin{pmatrix}1&2\\[3pt] \text{还未结束。}'),
    ('第一步。',r'再看 \(3.14 \text{这是一个近似值。}'),
    ('第二步。',r'$$\begin{aligned}Ax&=b\\ \text{不是句号。}'),
    ('核对符号！',r'$x=\text{不能停在这里。}'),
    ('再看这个等式。',r'**还没写完。'),
    ('算第一行。',r'\begin{pmatrix}\text{尚未结束。}'),
    ('投影是什么？','\n'+chr(96)*3+'latex\n未写完。'),
    ('内积是 '+r'\(u^Tv\)。','所以'),
    (r'\[A=\begin{bmatrix}1&2\\[1pt]3&4\end{bmatrix}\]','\n下一步'),
    ('第一步。\n$$r=b-Ax$$','\n第二步'),
    ('等式已经成立。','\n'+r'\[Ax=b\]+C'),
    ('说明到这里。','\n'+r'最后写成 \frac{1'),
    ('问题已经拆开。','\n'+r'\] 不应跳过。'),
])
def test_never_cut_at_a_sentence_inside_a_formula_or_unfinished_step(done,tail):
    for finish,suffix in [('length',''),('stop','x'*2500)]:
        assert decode(response(done+tail+suffix,finish))==(done,True)


def test_exact_utf16_limit_applies_across_emoji_and_formula_delimiters():
    source=('😀'*1195)+'成立。'
    clipped,flag=decode(response(source+r'\[x=3\]。'))
    assert flag and clipped==source
    assert len(clipped.encode('utf-16-le'))//2 <= 2400
    assert decode(response('推导到这里。','length'))==('推导到这里。',True)


@pytest.mark.parametrize('raw,kind', [
    (b'bad json','invalid_json'),('[]','no_choice'),('{"choices":[{}]}','no_message'),
    (response(None),'missing_text'),(response(''),'empty'),(response('  ','length'),'empty_limit'),
    (response(['content']),'unknown_part'),(response({'text':'ignore'}),'non_text'),
    (response([{'type':'reasoning','text':'private'}]),'unknown_part'),
    (response([{'type':'text','text':'public'},{'type':'tool','text':'ignore'}]),'unknown_part'),
    (response('discard','content_filter'),'not_answer'),(response('discard',refusal='stop'),'not_answer'),
    (response('discard',role='system'),'no_message'),(response('discard','tool_calls'),'not_answer'),
    (response('bad'+chr(0xd800)),'invalid_text'),(response('bad\u0000'),'invalid_text'),
    (response('<think>hidden</think>'),'private_output'),(response('<analysis>hidden'),'private_output'),
    (response('x'*2500),'no_complete_step'),(response(r'\[Ax=\text{尚未完成。}','length'),'no_complete_step'),
])
def test_no_raw_data_or_metadata_in_exceptions(raw,kind):
    with pytest.raises(InvalidReply) as info:
        decode(raw)
    assert info.value.reason==str(info.value)==kind
    assert isinstance(info.value.length,int)
