"""A bounded reading of explicitly assigned coordinates and inline back-substitution.

The candidate is built from student numbers only. No missing coordinate is
solved from the exercise. Preview and grading share this reading, but only
grading can use the coefficient matrix, check uniqueness or call _matches.
"""

from dataclasses import dataclass
import re

import sympy as sp

from .tutor_equations import Form, Side


_UNIQUE = re.compile(r'^(?:方程组的?)?唯一解\s*(?:为|是|[:：=])?\s*')
_STEP = re.compile(
    r'^(?:(?:所以|因此|从而|故|于是|∴|则|可得|得到|解得)\s*[,：:]?\s*)?'
    r'(?:(?:先|再)?(?:消元|代入|代回|回代|化简|整理)(?:后|可)?(?:得到|解得|得)\s*[:：]?\s*)?'
)
_SEP = re.compile(r'\s*(?:[,;；、](?!$)|\r?\n)\s*')
_SUB = re.compile(r'([xcv])(?:_\{([1-4])\}|_([1-4]))')
_ALLOWED = ('solution','least-squares','eigenvector','nonzero-null')


def _evaluate(form, point):
    return form.entries[-1] + sum(c*x for c,x in zip(form.entries[:-1],point))


@dataclass(frozen=True)
class BackSubstitution:
    point: sp.ImmutableMatrix
    equalities: tuple[tuple[Form, ...], ...]
    unique: bool
    inferred: tuple[bool, ...] = ()

    def display(self, spec):
        return spec['target'] + '=[' + ','.join(f'[{x}]' for x in self.point) + ']'

    def mismatch(self):
        for i,group in enumerate(self.equalities,1):
            values = [_evaluate(form,self.point) for form in group]
            for j,(left,right) in enumerate(zip(values,values[1:]),1):
                if left != right:
                    return f'按你给出的分量代回，第 {i} 个式子的第 {j} 个等号左边是 {left}，右边是 {right}。请检查这一处。'
        return ''

    def unsupported_deduction(self,spec,picks=()):
        # A feasible point need not follow from an earlier step. A link
        # marked "therefore" cannot silently choose a new free coordinate.
        from .linear_steps import _given
        if not any(self.inferred):
            return 0
        if spec['mode']=='least-squares':
            a=sp.Matrix(spec['matrices']['A'])
            b=sp.Matrix(spec['matrices']['b'])
            a,b=a.T*a,a.T*b
        else:
            a,b=_given(spec)
        given=a.row_join(b)
        if picks:
            given=given.col_join(sp.Matrix([p.row(a.cols) for p in picks]))
        if given.rank()==a.cols:
            return 0
        for i,(group,claim) in enumerate(zip(self.equalities,self.inferred),1):
            rows=[]
            for left,right in zip(group,group[1:]):
                form=[x-y for x,y in zip(left.entries,right.entries)]
                rows.append([*form[:-1],-form[-1]])
            combined=given.col_join(sp.Matrix(rows))
            if claim and combined.rank()>given.rank():
                return i
            given=combined
        return 0

    def verify(self,spec,picks=()):
        from .course_exercises import _matches, _failure_reason
        if conflict := self.mismatch():
            return False, conflict
        if not _matches(spec,self.point):
            if spec['mode']=='solution':
                data=spec['matrices']
                value=sp.Matrix(data['A'])*self.point
                for i,(left,right) in enumerate(zip(value,sp.Matrix(data['b'])),1):
                    if left != right:
                        return False, f'代回原方程组第 {i} 式，左边算得 {left}，右边是 {right}。请检查变量与系数的对应顺序。'
            return False, _failure_reason(spec)
        if self.unique:
            a=sp.Matrix(spec['matrices']['A'])
            if a.rank() < a.cols:
                return False, '这组值满足原方程，但仍有自由变量，不能把这一组解说成唯一解。'
        if pos := self.unsupported_deduction(spec,picks):
            return False, (f'这组值满足题设，但第 {pos} 个式子还需要额外选择，不能从前面的条件直接推出。'
                           '如果只想构造一组解，请用“取”写明自由变量的值。')
        return True, ('已核对所写的各个等号和题设条件。' if self.equalities else '已代回题设。') + (
            '系数矩阵列满秩，解唯一。' if self.unique else '没有逐步核验省略的推导。')


def _resolve(expressions,names):
    """Only substitute explicitly defined values. Stop on cycles."""
    known={}
    while len(known)<len(names):
        before=len(known)
        for name,form in expressions.items():
            if name in known or any(c and k not in known for k,c in zip(names,form.entries)):
                continue
            value=_evaluate(form,[known.get(k,0) for k in names])
            if abs(value.p)>10000 or value.q>10000:
                return None
            known[name]=value
        if len(known)==before:
            return None
    return sp.ImmutableMatrix([known[n] for n in names])


def _read(spec,text,n):
    from .engine import parse_value
    from .math_input import compact_matrix

    target=spec['target']
    unique=bool(_UNIQUE.match(text))
    if unique:
        if spec['mode']!='solution':
            return None
        text=_UNIQUE.sub('',text,count=1)
        vector=re.sub('^'+target+r'\s*=\s*','',text,count=1)
        if vector.startswith(('(','[')) and '=' not in vector:
            literal=compact_matrix(vector,'column')
            if not literal:
                return None
            point=parse_value(literal)
            if not isinstance(point,sp.MatrixBase) or point.shape!=(n,1):
                return None
            return BackSubstitution(sp.ImmutableMatrix(point),(),True)

    if text.count('=') < 2 or text.count('=') > 14:
        return None
    text=_SUB.sub(lambda m:m[1]+(m[2] or m[3]),text)
    if re.search(target+r'[1-4]',text):
        if re.search('[a-zA-Z]',re.sub(target+r'[1-4]','',text)):
            return None
        names=tuple(f'x{i+1}' for i in range(n))
        text=text.replace(target,'x')
    elif target=='x' and re.search('[yzw]',text):
        names=tuple('xyzw'[:n])
    else:
        return None
    if re.search(r'/\s*[\d.]+\s*[xyzw]',text):
        return None
    text=re.sub(r'=>|⇒|⟹',',所以',text)
    parts=_SEP.split(text)
    if not 1<=len(parts)<=8:
        return None
    groups=[]
    expressions={}
    extended=unique
    inferred=[]
    claiming=False
    for block in parts:
        raw=_STEP.sub('',block.strip(),count=1)
        if raw!=block.strip():
            claiming=True
        selected=re.fullmatch(r'(?:先|再|那)?(?:取|令|选取)\s*((?:[xyzw]|x[1-4])\s*=\s*[0-9.()+*/ \-]+)',raw)
        if selected and spec['mode']!='least-squares':
            claiming=False
            raw=selected[1]
        inferred.append(claiming)
        terms=[side.strip() for side in raw.split('=')]
        if not 2<=len(terms)<=4 or not all(terms):
            return None
        group=tuple(Side(t,names).read() for t in terms)
        groups.append(group)
        # Never let an extra number, a failed equality, or an unrelated
        # second assignment disappear when assembling the final vector.
        if len(group)>2 and not any(f.variable for f in group[1:-1]):
            return None
        extended |= raw!=block.strip() or len(group)>2 or group[-1].variable
        if terms[0] not in names:
            if not group[0].variable or len(group)!=2:
                return None
            extended=True
            continue
        for name in terms[:-1]:
            if name not in names:
                break
            if name in expressions:
                return None
            expressions[name]=group[-1]
    if not extended or len(expressions)!=n:
        return None
    point=_resolve(expressions,names)
    if point is None:
        return None
    return BackSubstitution(point,tuple(groups),unique,tuple(inferred))


def read(spec,text):
    if (not spec or spec.get('mode') not in _ALLOWED or spec.get('target') not in ('x','c','v')
            or not 1<=len(text)<=500):
        return None
    n=len(spec['matrices']['A'][0])
    if not 2<=n<=4:
        return None
    try:
        return _read(spec,text.strip(),n)
    except (ArithmeticError,ValueError,TypeError,AttributeError):
        return None
