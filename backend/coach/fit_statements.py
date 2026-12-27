"""Tell a negative mathematical statement apart from a negative verdict.

For an already verified least-squares point p=Ax, Ax=b has a solution
exactly when b-p vanishes. For projection alone we only know p and b-p.
Recognize whole clauses, never arbitrary substrings of a student's answer.
"""
import re

_OPEN = (
    r'(?<![^。；;！!,，:：\n])'
    r'(?:(?:所以|因此|但(?:是)?|虽然|不过|尽管|然而|而|同时|仍|此时|即|也就是说|这里|'
    r'这(?:说明|表明|意味着)|可见|因为|故|实际上|事实上|本题中?|由此可见|从而)){0,3}'
)
_END = r'(?=$|[。；;！!,，:：\n]|[.](?!\d))'
_HYPOTHETICAL = re.compile(
    r'若|如果|假设|是否|是不是|有可能|未必|不一定|可能|不必|不要求|无须|无需|不需要|不能|'
    r'并不意味着|并不代表|否则|即使|反例|例如|比如|误以为|不要|假如|只有|除非|当|'
    r'尝试|改变|换成|改为|另一|其他|新的|错在|误写|错误|试问|请问|假定|假使|设想|[？?]'
)
_OP = r'(?:不等于|不为|不是|并非|≠|=|为|是|等于)'
_EQ = r'(?:Ax=b|b=Ax)'
_ORIGINAL = rf'(?:原方程组?(?:{_EQ})?|方程组?{_EQ}|{_EQ})'
_SUBJECT = r'(?:(?:你(?:写出|给出|求出|算出)?的|这组|这个|该|所得|当前|此)?(?:系数(?:向量)?x?|最小二乘解x?|解向量x?|解x|x))?'
_ZERO = r'(?:0|零(?:向量)?)'
_NORM = r'(?:残差(?:向量)?r?|r|残差(?:的)?(?:范数|长度)|‖r‖(?:₂|_2)?)'
_RESIDUAL = (
    rf'(?:{_NORM}(?:{_OP}{_ZERO}|(?:是|为)?非零(?:向量)?)|'
    rf'p{_OP}b|b{_OP}p)'
)
_EXACT = (
    rf'(?:Ax{_OP}b|b{_OP}Ax|{_ORIGINAL}(?:不?成立|(?:仍然?)?(?:有|无|没有|不存在|存在)(?:精确|准确)?解)|'
    rf'{_SUBJECT}(?:并)?(?:不满足|未满足|满足){_ORIGINAL}|'
    rf'{_SUBJECT}(?:是|不是|并非)(?:原方程组?的?)?(?:精确|准确)解)'
)
_CLAUSE = re.compile(_OPEN + rf'(?:(?P<residual>{_RESIDUAL})|(?P<exact>{_EXACT}))' + _END)
_NEGATIVE = re.compile(r'不等于|不为|不是|并非|≠|非零|不成立|无|没有|不存在|不满足|未满足')


def grounded(text, zero, *, least_squares):
    """Mask a checked fact for subsequent wording checks, or return None on a mismatch."""
    parts = re.split(r'([。；;！!\n])', text)
    for i in range(0,len(parts),2):
        sentence = parts[i]
        if _HYPOTHETICAL.search(sentence):
            continue
        spans = []
        for match in _CLAUSE.finditer(sentence):
            claim = match['residual']
            if claim is None:
                if not least_squares:
                    continue
                claim = match['exact']
            if bool(_NEGATIVE.search(claim)) == zero:
                return None
            spans.append(match.span())
        for start,end in reversed(spans):
            sentence = sentence[:start] + '已核对' + sentence[end:]
        parts[i] = sentence
    return ''.join(parts)
