"""One complete review per request. Only fixed error codes may reach the API."""
import json
import re

FIELDS = ('strength', 'issue', 'next_step', 'explanation')
_FENCE = re.compile(r'\x60{3}(?:json)?\s*(.*?)\s*\x60{3}', re.S | re.I)
_SCORE = re.compile(r'\d\s*(?:分(?!之|量|别)|[%％])|(?:得分为?|评分为?|判为|本题)(?:满|零)分')


class InvalidReview(ValueError):
    def __init__(self, code, detail=None, *, shape=None):
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.shape = shape


def _prefix_shape(text):
    # Only a fixed label may cross the request boundary, even on malformed
    # content. Never strip a preamble and reuse whatever JSON might follow.
    if text.startswith(('{', '[')):
        return None
    if text.startswith('\x60\x60\x60'):
        return 'malformed_fence'
    if text.startswith('<'):
        return 'markup'
    if text[:1] in ('｛', '【', '「', '“'):
        return 'typographic'
    if '{' in text:
        return 'prefixed_object'
    return 'non_object'


def _syntax_category(error):
    # Return only a closed category. Never log or quote a completion.
    if not error.doc.startswith(('{', '[')):
        return 'unexpected_start'
    if error.pos >= len(error.doc.rstrip()) or error.msg.startswith('Unterminated string'):
        return 'incomplete'
    if error.msg.startswith('Expecting property name'):
        return 'property'
    if 'delimiter' in error.msg:
        return 'delimiter'
    return 'value'


def _unique(pairs):
    data = {}
    for name, value in pairs:
        if name in data:
            raise InvalidReview('duplicate_key')
        data[name] = value
    return data


def _constant(_):
    raise InvalidReview('invalid_json')


def response(raw):
    # Do not salvage a first completion, a partial object or a repeated key.
    try:
        choices = json.loads(raw, object_pairs_hook=_unique, parse_constant=_constant)['choices']
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            raise InvalidReview('envelope')
        choice = choices[0]
        finish = choice.get('finish_reason')
        if finish not in (None, 'stop'):
            raise InvalidReview('truncated' if finish == 'length' else 'interrupted')
        content = choice['message'].get('content')
    except (KeyError, AttributeError, TypeError, json.JSONDecodeError, UnicodeError, RecursionError):
        raise InvalidReview('envelope') from None
    if not isinstance(content, str) or not content.strip():
        raise InvalidReview('no_content')
    content = content.strip().removeprefix('\ufeff').strip()
    if fence := _FENCE.fullmatch(content):
        content = fence[1]
    try:
        data = json.loads(content, object_pairs_hook=_unique, parse_constant=_constant)
    except json.JSONDecodeError as exc:
        if exc.msg.startswith('Invalid \\') or 'control character' in exc.msg:
            raise InvalidReview('invalid_escape') from None
        if exc.msg == 'Extra data':
            raise InvalidReview('multiple') from None
        raise InvalidReview('invalid_json', _syntax_category(exc), shape=_prefix_shape(content)) from None
    except (UnicodeError, RecursionError, OverflowError):
        raise InvalidReview('invalid_json') from None
    if not isinstance(data, dict):
        raise InvalidReview('not_object')
    return data


def feedback(data):
    # Don't surface tool calls, thought traces or any extra provider fields.
    result = {}
    for field in FIELDS:
        if field not in data:
            raise InvalidReview('missing_field')
        text = data[field]
        if not isinstance(text, str):
            raise InvalidReview('field_type')
        if not text.strip():
            raise InvalidReview('empty_field')
        if len(text.strip()) > 600:
            raise InvalidReview('field_length')
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', text):
            raise InvalidReview('invalid_escape')
        try:
            text.encode('utf-8')
        except UnicodeError:
            raise InvalidReview('invalid_unicode') from None
        result[field] = text.strip()
    return result


def unsafe(text, *, inner_product=False):
    # The narrow mathematical form <u,v> cannot contain HTML attributes.
    markup = re.sub(r'<\s*[uv]\s*[,，]\s*[uv]\s*>', '', text) if inner_product else text
    if re.search(r'https?://|<[^>]+>', markup, re.I):
        return 'unsafe_format'
    if _SCORE.search(text):
        return 'score_claim'
    return None


def explain_issue(code):
    if code in ('no_content', 'truncated', 'interrupted'):
        return 'AI 没有返回完整的讲解'
    if code in ('missing_field', 'field_type', 'empty_field', 'field_length'):
        return 'AI 回复的讲解段落缺失或不符合要求'
    if code in ('multiple', 'duplicate_key'):
        return 'AI 返回了重复字段或多份内容，无法确认唯一讲解'
    if code in ('step', 'finding'):
        return 'AI 标注的步骤或结论格式无法核对'
    if code in ('invalid_unicode', 'invalid_escape'):
        return 'AI 返回的文字或公式含有无法准确读取的字符'
    return 'AI 回复的格式无法核对'
