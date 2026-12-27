"""Recompute explicit normal-equation literals from the original public A,b."""
from dataclasses import dataclass
from fractions import Fraction
import re

from .fit_literals import _Q, clean


_HEAD = re.compile(
    r'(?<![a-zA-Z0-9_+*/·ᵀ=^-])(?P<name>Aᵀ[*·]?[Ab]|[Ab]|'
    r'a_?([1-4])(?:ᵀ|·)(?:b|a_?([1-4])))'
    r'(?:=|为|是|等于|[:：])'
)
_ENTRY = re.compile(_Q)
_END = re.compile(r'$|[。；;，,！!:：、\n]|[.](?![0-9])')
_OTHER = re.compile(
    r'若|如果|假设|例如|举例|比如|另一个|新的|更换|换成|换为|变成|假如|改用|改为|试试|假定|设想|当|'
    r'是否|反例|错误|误写|错在|不应|不能|不要|假使|原稿|之前|你写|你算|你给|而不是|[？?]|近似|约为|'
    r'误以为|错的|算错|不正确|不成立|不对|有误|并非|否定|误区|并不是|不一定|未必|不是说|排除|'
    r'不是[Aab]|不可能|候选|你的猜测|暂取|尝试|考虑另|改成|另取|换一|原本|误算'
)
_CLAUSE = re.compile(r'[^。！!；]+')
_EQ_MATRIX = re.compile(r'\\begin\{([pb]?matrix)\}([^{}]{1,650})\\end\{\1\}')
_SUB = str.maketrans('₁₂₃₄', '1234')


def _array(m):
    rows = re.split(r'\\\\(?:\[[0-9]{1,2}pt\])?',m[2].replace('\n',''))
    return '['+';'.join(s.replace('&',',') for s in rows)+']'


def _assertions(s):
    # Scan each sentence once. Keep offsets into s so a semicolon inside a
    # literal matrix does not truncate its remaining rows.
    for part in _CLAUSE.finditer(s):
        if not _OTHER.search(part[0]):
            yield from _HEAD.finditer(s, part.start(), part.end())


def _literal(s, pos, vector):
    """Read one complete explicit matrix, stopping on unknown trailing arithmetic."""
    tail = s[pos:pos+700]
    if not tail or tail[0] not in '[(':
        return None
    nested = tail.startswith('[[')
    stop = ']]' if nested else (']' if tail[0]=='[' else ')')
    end = tail.find(stop)
    if end < 0:
        return None
    end += len(stop)
    data = tail[len(stop):end-len(stop)]
    transposed = tail.startswith('ᵀ',end)
    if not _END.match(s, pos+end+int(transposed)):
        return None
    rows = data.split('],[') if nested else re.split(r'[;；]', data)
    if not 1 <= len(rows) <= 4:
        return None
    values = []
    for row in rows:
        cells = row.split(',') if ',' in row else row.split(' ')
        if not 1 <= len(cells) <= 4 or any(not _ENTRY.fullmatch(v) for v in cells):
            return None
        if values and len(values[0])!=len(cells):
            return None
        values.append(tuple(Fraction(v) for v in cells))
    if transposed or (vector and not nested and len(values)==1):
        values = list(zip(*values))
    return tuple(values)


def _product(column, vector):
    return sum(x*y for x,y in zip(column,vector))


def _explain(column, vector):
    def term(t):
        return str(t) if t>=0 else '('+str(t)+')'
    return ' + '.join(term(x)+'×'+term(y) for x,y in zip(column,vector))+' = '+str(_product(column,vector))


def _show(v):
    return '('+','.join(map(str,v))+')ᵀ'


@dataclass(frozen=True)
class Normal:
    a: tuple
    b: tuple
    columns: tuple
    gram: tuple
    rhs: tuple

    @classmethod
    def build(cls,a,b):
        matrix = tuple(tuple(Fraction(str(x)) for x in row) for row in a)
        vector = tuple(Fraction(str(x)) for x in b)
        if not matrix or len(matrix)!=len(vector) or not matrix[0] or any(len(row)!=len(matrix[0]) for row in matrix):
            raise ValueError('shape')
        columns = tuple(zip(*matrix))
        gram = tuple(tuple(_product(i,j) for j in columns) for i in columns)
        rhs = tuple(_product(i,vector) for i in columns)
        return cls(matrix,vector,columns,gram,rhs)

    @classmethod
    def given(cls, material):
        givens = material.get('题设数据',{})
        if not ('A' in givens and 'b' in givens):
            return None
        return cls.build(givens['A'], [row[0] for row in givens['b']])

    def facts(self):
        return {
            'AᵀA': [[str(x) for x in row] for row in self.gram],
            'Aᵀb': _show(self.rhs),
            '按列与b做内积': [_explain(c,self.b) for c in self.columns],
        }

    def _reason(self, name, i, j):
        if name=='Aᵀb':
            return (name, f'Aᵀb 第 {i+1} 项取 A 第 {i+1} 列和 b 的内积，'
                    f'{_explain(self.columns[i],self.b)}。因此 Aᵀb={_show(self.rhs)}。')
        if name=='AᵀA':
            return (name, f'AᵀA 第 {i+1} 行第 {j+1} 列取 A 的第 {i+1}、{j+1} 列的内积，'
                    f'{_explain(self.columns[i],self.columns[j])}。')
        if name=='A':
            return (name, f'请沿用题设矩阵 A，第 {i+1} 行第 {j+1} 列是 {self.a[i][j]}。')
        return (name, f'请沿用题设右端 b={_show(self.b)}，第 {i+1} 个分量是 {self.b[i]}。')

    def mismatch(self,text):
        s = _EQ_MATRIX.sub(_array,clean(text, keep_columns=True))
        s = re.sub(r'a_?\{([1-4])\}', r'a_\1', s.translate(_SUB))
        s = s.replace(r'\cdot','·')
        for m in _assertions(s):
            name = m['name'].replace('*','')
            if name.startswith('a'):
                i = int(m[2])-1
                j = int(m[3])-1 if m[3] else None
                if i>=len(self.columns) or (j is not None and j>=len(self.columns)):
                    continue
                num=_ENTRY.match(s,m.end())
                if not num or not _END.match(s,num.end()):
                    continue
                try:
                    value=Fraction(num[0])
                except ZeroDivisionError:
                    continue
                if j is None and value!=self.rhs[i]:
                    return self._reason('Aᵀb',i,0)
                if j is not None and value!=self.gram[i][j]:
                    return self._reason('AᵀA',i,j)
                continue
            name = name.replace('·','')
            vector = name in ('b','Aᵀb')
            expected = {'A':self.a,'b':tuple(zip(self.b)), 'AᵀA':self.gram,'Aᵀb':tuple(zip(self.rhs))}[name]
            try:
                claimed = _literal(s,m.end(),vector)
            except (ValueError,ZeroDivisionError):
                continue
            if not claimed or claimed==expected:
                continue
            if len(claimed)!=len(expected) or len(claimed[0])!=len(expected[0]):
                return name, f'按题设，{name} 的形状应为 {len(expected)} 行 × {len(expected[0])} 列。'
            for i,row in enumerate(claimed):
                for j,value in enumerate(row):
                    if value!=expected[i][j]:
                        return self._reason(name,i,j)
        return None
