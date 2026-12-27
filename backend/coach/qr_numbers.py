"""A bounded grammar for exact entries c√d and c/√d. No expression evaluation."""
from dataclasses import dataclass
import re

import sympy as sp

from .tutor_work import tex

# Convert just the subset of TeX emitted in printed numeric matrices. Keep
# cell boundaries and reject adjacent numbers rather than splicing digits.
_TEX_MATRIX = re.compile(r'\\begin\{([pb]?matrix)\}([^{}]{1,720})\\end\{\1\}')
_TOKEN = r'(?:[0-9]{1,9}(?:\.[0-9]{1,5})?|[0-9]{0,9}√[0-9]{1,9})'
_FRAC = re.compile(
    rf'\\(?:[dt]?frac)\s*(?:\{{\s*([+-]?{_TOKEN})\s*\}}|([0-9]))\s*'
    rf'(?:\{{\s*({_TOKEN})\s*\}}|([0-9]))(?![0-9.])'
)
_ATOM = re.compile(r'([0-9]{1,9}(?:\.[0-9]{1,5})?)|([0-9]{0,9})(?:\*?)√([0-9]{1,9})')
_LITERAL = re.compile(r'\[\s*\[[^][]+\](?:\s*,\s*\[[^][]+\])*\s*\]|\[[^][]+\]')


def _array(match):
    rows = re.split(r'\\\\(?:\[[0-9]{1,2}pt\])?',match[2].strip())
    def cells(row):
        # TeX ignores the space in "- \frac{2}{7}". A space elsewhere
        # must not fuse two entries of a plain text matrix.
        return ','.join(re.sub(r'^([+-])\s+',r'\1',item.strip()) for item in row.split('&'))
    return '[' + ';'.join(cells(row) for row in rows) + ']'


def _fraction(match):
    top, bottom = match[1] or match[2], match[3] or match[4]
    if '√' in bottom and not bottom.startswith('√'):
        bottom = '('+bottom+')'
    return top+'/'+bottom


def normalize(text):
    if len(text)>3200:
        raise ValueError('length')
    text=text.translate(str.maketrans('［］（）＝−－，；×·','[]()=--,;**'))
    text=re.sub(r'\\(?:left|right|bigg?|Bigg?)(?![a-zA-Z])','',text)
    text=re.sub(r'\\(?:[,;:!]|q?quad(?![a-zA-Z]))',' ',text)
    text=re.sub(r'(?<!\\)\\[\[\]()]|\$','',text)
    text=re.sub(r'\*\*([QRAB])\*\*',r'\1',text)
    text=re.sub(r'\\(?:mathbf|boldsymbol)\{([QRAB])\}', r'\1', text)
    text=re.sub(r'(?:sqrt|√)\s*\(\s*(\d{1,9})\s*\)',r'√\1',text)
    text=re.sub(r'\\sqrt\s*\{\s*(\d{1,9})\s*\}',r'√\1',text)
    text=re.sub(r'\\sqrt\s*([0-9])(?![0-9])',r'√\1',text)
    text=re.sub(r'\\[dt]?frac\{([+-]?\d{1,9})\}\{(\d{1,9})\}√(\d{1,9})', r'\1√\3/\2',text)
    text=_FRAC.sub(_fraction,text)
    return _TEX_MATRIX.sub(_array,text)


def _atom(part):
    m=_ATOM.fullmatch(part)
    if not m or part.startswith('*'):
        raise ValueError('unsupported number')
    if m[1]:
        return sp.Rational(m[1])
    return int(m[2] or '1') * sp.sqrt(int(m[3]))


def scalar(value, *, decimal=False):
    value=value.strip()
    if not value or len(value)>40 or ('.' in value and not decimal):
        raise ValueError('number')
    sign=-1 if value[0]=='-' else 1
    if value[0] in '+-':
        value=value[1:]
    top, slash, bottom = value.partition('/')
    x=_atom(top.strip())
    if not slash:
        return sign*x
    bottom=bottom.strip()
    if bottom.startswith('(') and bottom.endswith(')'):
        bottom=bottom[1:-1].strip()
    elif re.search(r'\d.*√',bottom):
        raise ValueError('ambiguous division')
    y=_atom(bottom)
    if y==0:
        raise ValueError('zero denominator')
    return sign*x/y


def matrix(raw, *, decimal=False):
    # Allow a single factor multiplying the entire matrix, e.g. Q=1/√2 [..].
    raw=raw.strip()
    if not 3<=len(raw)<=740:
        raise ValueError('matrix length')
    i=raw.find('[')
    if i<0 or not _LITERAL.fullmatch(raw[i:]):
        raise ValueError('matrix')
    lead=raw[:i].strip()
    scale=scalar(lead.removesuffix('*'),decimal=decimal) if lead else sp.Integer(1)
    data=raw[i+1:-1].strip()
    if data.startswith('[') and data.endswith(']'):
        rows=re.split(r'\]\s*,\s*\[',data[1:-1])
    else:
        rows=re.split(r';[ \t]*\r?\n?|[\r\n]+',data)
    if not 1<=len(rows)<=4:
        raise ValueError('row count')
    values=[]
    for row in rows:
        entries=row.split(',') if ',' in row else row.split()
        if not 1<=len(entries)<=4 or (values and len(values[0])!=len(entries)):
            raise ValueError('column count')
        values.append([scale*scalar(t,decimal=decimal) for t in entries])
    return sp.Matrix(values)


@dataclass(frozen=True)
class Verdict:
    failure: str
    reason: str
    formula: str
    row: int = 0
    column: int = 0


def verify(a, q, r, label='A'):
    if q.rows!=a.rows or q.cols!=r.rows or r.cols!=a.cols or q.cols>q.rows:
        return Verdict('shape',f'原矩阵为 {a.rows}×{a.cols}。Q 的行数和 R 的列数要与它对应，'
                       'Q 的列数要等于 R 的行数，并且不能超过 Q 的行数。',
                       rf'Q:{q.rows}\times {q.cols},\quad R:{r.rows}\times {r.cols}')
    gram=q.T*q
    for i in range(q.cols):
        for j in range(i,q.cols):
            target=int(i==j)
            if gram[i,j]!=target:
                what=(f'Q 第 {i+1} 列的长度平方应为 1。' if i==j else
                      f'Q 第 {i+1}、{j+1} 列的内积应为 0。')
                return Verdict('length' if i==j else 'dot',what,
                               f'q_{i+1}^Tq_{j+1}='+tex(gram[i,j])+r'\ne '+str(target),i+1,j+1)
    for i in range(r.rows):
        for j in range(min(i,r.cols)):
            if r[i,j]!=0:
                return Verdict('lower',f'R 第 {i+1} 行第 {j+1} 列在主对角线下方，必须为 0。',
                               f'R_{{{i+1},{j+1}}}='+tex(r[i,j])+r'\ne 0',i+1,j+1)
    product=q*r
    for i in range(a.rows):
        for j in range(a.cols):
            if product[i,j]!=a[i,j]:
                return Verdict('product',f'QR 第 {i+1} 行第 {j+1} 列与 {label} 不同。'
                               '若给 Q 的某列变号，别忘了给 R 对应的行一起变号。',
                               f'(QR)_{{{i+1},{j+1}}}='+tex(product[i,j])+r'\ne '+tex(a[i,j])+
                               f'={label}_{{{i+1},{j+1}}}',i+1,j+1)
    return Verdict('','Q 各列都是单位向量且两两正交，R 的主对角线下方全为零。乘回去得到了原矩阵。',
                   r'Q^TQ=I_{'+str(q.cols)+r'},\quad QR='+label)
