"""Find a few relevant pages in a student's own uploaded PDF for opt-in AI chat.

Keyword overlap is intentional here: it is deterministic, local, and easy to
preview before any text is sent to a cloud model.
"""
import re

MAX_SOURCES = 2
MAX_EXCERPT = 420
_STOP_TERMS = {
    '什么', '怎么', '如何', '请问', '这个', '那个', '可以', '是否', '是不', '不是',
    '一下', '我们', '我的', '你的', '根据', '课件', '资料', '教材', '里面', '中的',
    '关于', '帮我', '解释', '说明', '为什么', '多少', '哪些', '哪一', '一个', '以及',
    '还是', '就是', '等于', '求出', '计算', '这份', '这些', '那些', '有些', '没有',
    '看看', '告诉', '一样', '这样', '那样', '可能', '应该', '怎样', '到底', '一下',
    '里边', '其中', '然后', '所以', '因为', '但是', '如果', '的话', '这一', '那个',
}


def _terms(text: str) -> set[str]:
    text = text.lower()
    terms = set(re.findall(r'[a-z0-9]{2,}', text))
    for run in re.findall(r'[\u4e00-\u9fff]+', text):
        for index in range(len(run) - 1):
            pair = run[index:index + 2]
            if pair not in _STOP_TERMS:
                terms.add(pair)
    return terms


def search(pages: list[dict], question: str, name: str) -> list[dict]:
    """Return up to two page excerpts ranked by shared terms with the question."""
    query = _terms(question or '')
    if not query:
        return []
    ranked = []
    for page in pages or []:
        text = re.sub(r'\s+', ' ', str(page.get('text') or '')).strip()
        number = page.get('page')
        if not text or not isinstance(number, int) or number < 1:
            continue
        lower = text.lower()
        hits = [term for term in query if term in lower]
        if not hits:
            continue
        score = sum(lower.count(term) * len(term) for term in hits)
        ranked.append((score, number, text, lower, hits))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    sources = []
    top_score = ranked[0][0] if ranked else 0
    for score, number, text, lower, hits in ranked[:MAX_SOURCES]:
        if sources and score * 2 < top_score:
            continue
        positions = [lower.find(term) for term in hits if lower.find(term) >= 0]
        position = min(positions) if positions else 0
        start = max(0, position - 90)
        sources.append({'name': name, 'page': number, 'excerpt': text[start:start + MAX_EXCERPT]})
    return sources
