"""Decode one optional tutoring reply without returning private provider metadata."""
import json
import re

LIMIT = 2400


class InvalidReply(ValueError):
    """Log only a fixed category and a size, never generated text or user input."""

    def __init__(self, reason, length=0):
        super().__init__(reason)
        self.reason = reason
        self.length = length


def _content(data):
    if isinstance(data, str):
        return data
    # Some OpenAI-compatible gateways send an array of tagged output chunks.
    # Never fall back to reasoning, refusal text, tool calls or unknown parts.
    if not isinstance(data, list) or not 1 <= len(data) <= 64:
        raise InvalidReply('non_text')
    chunks = []
    for item in data:
        if (not isinstance(item, dict) or item.get('type') not in ('text','output_text')
                or not isinstance(item.get('text'),str)):
            raise InvalidReply('unknown_part')
        chunks.append(item['text'])
    return ''.join(chunks)


_MARKS = re.compile(
    r'(?<!\\)(?:\\[()[\]]|\${1,2}|\*{2}|\x60{1,3}|\\(?:begin|end)\{[A-Za-z*]+\})|'
    r'[。！？!?]|(?<![0-9])\.(?=\s|$)'
)
_CLOSE = {r'\(':r'\)',r'\[':r'\]','$':'$','$$':'$$','**':'**'}


_LINE_END = re.compile(r'[ \t]*(?:\r?\n|$)')


def complete_prefix(text, end):
    """Only stop after a complete sentence or a closed block on its own line."""
    end = min(end,len(text))
    stack = []
    last = 0
    for m in _MARKS.finditer(text):
        if m.end()>end:
            break
        mark=m[0]
        if stack and mark==stack[-1]:
            stack.pop()
            if (not stack and mark in (r'\]','$$') and _LINE_END.match(text,m.end())):
                last=m.end()
        elif stack and stack[-1].startswith('\x60'):
            continue
        elif mark.startswith('\x60'):
            stack.append(mark)
        elif mark.startswith(r'\begin'):
            stack.append(mark.replace('begin','end',1))
        elif mark in _CLOSE:
            stack.append(_CLOSE[mark])
        elif mark.startswith('\\'):
            # Stray closing delimiters after a completed step are unsafe.
            break
        elif not stack:
            last=m.end()
    return text[:last].strip()


def decode(raw):
    try:
        envelope=json.loads(raw.removeprefix('\ufeff') if isinstance(raw,str) else raw)
    except (ValueError,TypeError,RecursionError):
        raise InvalidReply('invalid_json') from None
    if (not isinstance(envelope,dict) or not isinstance(envelope.get('choices'),list)
            or not envelope['choices'] or not isinstance(envelope['choices'][0],dict)):
        raise InvalidReply('no_choice')
    choice=envelope['choices'][0]
    message=choice.get('message')
    if not isinstance(message,dict) or message.get('role','assistant')!='assistant':
        raise InvalidReply('no_message')
    reason=choice.get('finish_reason')
    if reason not in (None,'stop','length') or message.get('refusal'):
        raise InvalidReply('not_answer')
    if message.get('content') is None:
        raise InvalidReply('missing_text')
    text=_content(message['content']).strip()
    if not text:
        raise InvalidReply('empty_limit' if reason=='length' else 'empty')
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]',text):
        raise InvalidReply('invalid_text',len(text))
    if re.search(r'<\s*/?\s*(?:think|analysis|reasoning)(?:\s|>)',text,re.I):
        raise InvalidReply('private_output',len(text))
    # Sync and local storage count UTF-16 code units. Do not split a surrogate pair.
    units=0
    stop=len(text)
    for i,ch in enumerate(text):
        units+=2 if ord(ch)>0xffff else 1
        if units>LIMIT:
            stop=i
            break
    if reason!='length' and stop==len(text):
        return text,False
    answer=complete_prefix(text,stop)
    if not answer:
        raise InvalidReply('no_complete_step',len(text))
    return answer,True
