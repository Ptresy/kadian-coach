"""Compare explicit QR claims with the original matrix, not a preferred sign."""
import re
import sympy as sp

from .qr_numbers import _LITERAL, matrix, normalize, verify
from .tutor_work import tex

_INDEX = r'[一二三四1234]'
_NUMBER = r'(?:[+\-]?[0-9]{1,6}(?:/[0-9]{1,6})?|[一二两三四五六七八九十])'
_END = r'(?=$|[,;。！？、:：!\n]|\.(?!\d))'
_EXAMPLE = re.compile(
    r'假如|假设|例如|比如|如果|若|试想|设想|假定|换成|改成|误以为|不能|不应|不要|误写|错误|错的|'
    r'有误|算错|你写|你算|你给|原稿|初稿|猜测|反例|不成立|并非|不一定|对比|不正确|不对|'
    r'举例|近似|约等于|保留.{0,6}位|约为|不是说|另一道|[?？]'
)
_OTHER = re.compile(r'[QURVPCD]|投影后|消元|换列|变换后|交换后|转置后|化简后|消去|剩下的|变换所得')
_COLUMNS = re.compile(
    rf'第(?P<i>{_INDEX})列(?:向量)?(?:恰好|刚好|正好)?(?P<op>等于|是|为|=|不等于|≠|不是)'
    rf'第(?P<j>{_INDEX})列(?:向量)?(?:的?(?P<scale>{_NUMBER})倍)?'+_END
)
_EQUAL = re.compile(rf'第(?P<i>{_INDEX})列(?:与|和)第(?P<j>{_INDEX})列(?:完全)?相同'+_END)
_SYMBOL = re.compile(
    r'(?<![A-Za-z0-9_*/+=^.-])(?P<name>[ab])_?(?P<i>[1-4])(?P<op>=|≠)'
    r'(?P<scale>[+-]?(?:[0-9]{1,6}(?:/[0-9]{1,6})?)?)'
    r'(?P=name)_?(?P<j>[1-4])'+_END
)
_DECL = re.compile(r'(?<![a-zA-Z0-9_+*/=^-])([QR])\s*=\s*([^\[\]\n=,;。]{0,42})('+_LITERAL.pattern+r')')
_JOIN = re.compile(r'[\s,;、。]*(?:以及|且|和|与|并且|其中|而|令|且有)?\s*')
_DIGITS = str.maketrans('一二两三四五六七八九₁₂₃₄','12234567891234')


def _plain(value):
    s=value.translate(_DIGITS)
    s=re.sub(r'([ab])_\{([1-4])\}', r'\1_\2', s)
    s=re.sub(r'(?<![0-9])[ \t]+|[ \t]+(?![0-9])','',s)
    return s.replace(r'\neq','≠')


def _relation(a,label,name,i,j):
    lhs,rhs=a[:,i],a[:,j]
    x,y=f'{name}_{i+1}',f'{name}_{j+1}'
    if any(rhs):
        k=next(k for k,v in enumerate(rhs) if v)
        ratio=lhs[k]/rhs[k]
        if lhs==ratio*rhs:
            suffix=('' if ratio==1 else '-' if ratio==-1 else tex(ratio))
            note=('两列相等。' if ratio==1 else
                  f'第 {i+1} 列是第 {j+1} 列的 {ratio} 倍。')
            return note, x+'='+tex(lhs)+'='+suffix+y
    return (f'请对照原矩阵 {label} 的第 {i+1} 列和第 {j+1} 列逐行比较。',
            x+'='+tex(lhs)+r',\quad '+y+'='+tex(rhs))


def column_error(a,label,text):
    name=label.lower()
    for sentence in re.split(r'[。!！;]',text):
        if _EXAMPLE.search(sentence):
            continue
        plain=_plain(sentence)
        for pattern in (_COLUMNS,_EQUAL,_SYMBOL):
            for m in pattern.finditer(plain):
                fields=m.groupdict()
                if fields.get('name'):
                    if fields['name']!=name:
                        continue
                else:
                    prefix=plain[:m.start()]
                    if _OTHER.search(prefix) or ('B' if label=='A' else 'A') in prefix:
                        continue
                i,j=int(m['i'])-1,int(m['j'])-1
                if i>=a.cols or j>=a.cols or i==j:
                    continue
                factor=fields.get('scale') or '1'
                factor={'-':'-1','+':'1','十':'10'}.get(factor,factor)
                if re.search(r'/0+$',factor) or not re.fullmatch(r'[+-]?[0-9]{1,6}(?:/[0-9]{1,6})?',factor):
                    continue
                ratio=sp.Rational(factor)
                if not ratio.is_finite:
                    continue
                different=fields.get('op') in ('≠','不是','不等于')
                if bool(a[:,i]==ratio*a[:,j])==different:
                    return _relation(a,label,name,i,j)
    return None


def factors(text,label='A'):
    """Only compare two consecutive numeric declarations from the same result."""
    if _EXAMPLE.search(text):
        return None
    text=re.sub(r'\\(?:begin|end)\{(?:gathered|aligned)\}', '',text)
    text=re.sub(r'\\\\(?:\[[0-9]{1,2}pt\])?', '\n', text)
    text=re.sub(r'(?<![A-Za-z0-9_])R\s*=\s*Q(?:ᵀ|\.T|\^(?:T|\\top|\{(?:T|\\top|\\mathsf\s*T)\}))\s*'
                + label + r'\s*=\s*','R=',text)
    text=re.sub(r'(?<=[QR])\s*&=', '=', text)
    matches=list(_DECL.finditer(text))
    if len(matches)!=2 or matches[0][1]==matches[1][1]:
        return None
    first,last=matches
    if not _JOIN.fullmatch(text[first.end():last.start()]):
        return None
    if not re.match(r'[ \t]*(?:$|[。,;:：！!\n]|\.(?!\d))',text[last.end():]):
        return None
    try:
        data={m[1]:matrix(m[2]+m[3]) for m in matches}
        return data['Q'],data['R']
    except (ValueError, ArithmeticError, TypeError, IndexError):
        return None


def review_qr(reference, text):
    info=reference['正交化复算']
    if not info.get('原矩阵') or not isinstance(text,str) or not 1<=len(text)<=2400:
        return None
    label=info['矩阵名']
    a=sp.Matrix([[sp.Rational(x) for x in row] for row in info['原矩阵']])
    value=normalize(text)
    mismatch=column_error(a,label,value)
    if not mismatch and info['请求'].startswith('qr') and (pair:=factors(value,label)):
        report=verify(a,*pair,label)
        if report.failure:
            mismatch=(report.reason,report.formula)
    if not mismatch:
        return None
    why,formula=mismatch
    return ('云端讲解与原矩阵不一致。'+why+
            '\n\\['+formula+r'\]'+'\n\n按原矩阵重新验算，'+reference['复核']+'\n\\['+reference['结果']+r'\]')
