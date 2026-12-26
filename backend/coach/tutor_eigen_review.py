"""Review explicit claims about an eigenvalue or a supplied vector.

A failed vector check says nothing about other vectors. Use only rational data
from the current site calculation. Never evaluate expressions from model text.
"""

import math
import re

import sympy as sp

from .tutor_work import tex


def eigen_facts(task):
    a = task.a
    facts = {'矩阵名': task.label, '原矩阵': [[str(x) for x in row] for row in a.tolist()]}
    if a.is_upper or a.is_lower:
        facts['三角矩阵的全部特征值（含重数）'] = [str(x) for x in a.diagonal()]
    if task.eigenvalue is not None:
        facts['指定值'] = str(task.eigenvalue)
        facts['指定值属于矩阵的特征值'] = (a - task.eigenvalue * sp.eye(a.rows)).det() == 0
    if task.operation == 'candidate':
        v = task.b
        product = a * v
        pivot = next((i for i, x in enumerate(v) if x), None)
        value = product[pivot] / v[pivot] if pivot is not None else None
        facts['向量名'] = task.names[0]
        facts['学生的向量'] = [str(x) for x in v]
        facts['原矩阵乘此向量'] = [str(x) for x in product]
        facts['此向量对应的特征值'] = str(value) if value is not None and product == value * v else None
    return facts


# Whole clauses, not mathematical expressions extracted from arbitrary prose.
_UNSIGNED = r'(?:[0-9]{1,8}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})(?:/[0-9]{1,8})?'
_NUMBER = r'[+-]?' + _UNSIGNED
_VALUE = r'(?:λ=)?(?P<value>' + _NUMBER + ')'
_MATRIX = r'(?:(?:原|该|这个|此|给定的|这个原)?矩阵)?(?:[A-Z])?'
_LINK = r'(?P<link>并不是|并非|不是|确实是|也是|是|不属于|属于|不为|为)'
_ASSERT = re.compile(_VALUE + _LINK + r'(?P<owner>' + _MATRIX + r')的?(?:一个)?特征值(?:之一)?')
_REVERSED = re.compile(
    r'(?P<owner>' + _MATRIX + r')(?P<link>没有|不存在|有|存在)(?:一个)?特征值(?:为|是)?' + _VALUE
)
_SYSTEM = re.compile(
    r'(?:解|求解)?\((?P<owner>[AB])(?P<shift>[+-]' + _UNSIGNED
    + r')[IE]\)(?P<symbol>[vxξ])=0(?:的解)?(?:只有零解|仅有零解|只有平凡解|只有零向量解)'
)
_VECTOR = re.compile(
    r'(?P<subject>这个向量|该向量|此向量|所给向量|给定向量|你给出的向量|向量[vxξ]|[vxξ])'
    r'(?P<link>不?对应于?|对应的特征值(?:是|为|不是|等于))(?:特征值)?' + _VALUE
)
_MULTIPLE = re.compile(r'(?P<owner>[AB])(?P<symbol>[vxξ])=(?P<value>' + _NUMBER + r')(?P=symbol)')
_SKIP = re.compile(
    r'误写|误区|错误|不对(?!应)|[“”「」『』"<>]|举例|比如|反例|例如|另一|其他矩阵|假设|如果|'
    r'若(?!解\()|若解[^，,]*只有|只要|只需|当且仅当|前提|若非|假如|否则|即使|可能|之前|先前|前面|上(?:一)?[问次]|'
    r'你(?:说|写|认为|问)|据说|不是说|不要|不能|不代表|不意味|未必|不说明|不应|并非说|[？?]|是否|能否|或是|还是|假定|反设|不等于说|不可能|并不能'
)
_NEGATIVE = {'并不是', '并非', '不是', '不属于', '不为', '没有', '不存在'}


def _plain(text):
    text = re.sub(r'(?<![0-9.])\\(?:[dt]?frac)\{([+-]?[0-9]{1,8})\}\{([0-9]{1,8})\}', r'\1/\2', text)
    text = re.sub(r'\\(?:left|right|boldsymbol|mathbf|boxed)\{([ABvx0ξ])\}', r'\1', text)
    text = re.sub(r'\\(?:left|right|[,;!()\[\]])|[$\u00a0 \t\r]', '', text)
    text = re.sub(r'\*\*([^*\n]+)\*\*', r'\1', text)
    return text.replace(r'\lambda', 'λ').replace(r'\xi', 'ξ').replace('＝', '=').replace('−', '-')


def _rational(value):
    # The bounded decimal and optional denominator are matched first.
    numerator, _, denominator = value.partition('/')
    if denominator and not int(denominator):
        return None
    return sp.Rational(numerator) / int(denominator or 1)


def _claims(text, facts):
    clean = _plain(text)
    label = facts['矩阵名']
    symbol = facts.get('向量名')
    # Reusing a symbol for a different vector makes references ambiguous.
    rebound = symbol and re.search(r'(?<![A-Za-z])' + symbol + r'=(?!0(?:[，。,\n]|$))', clean)
    # A line break after an assumption or quote does not end its scope.
    clean = re.sub(r'([，,：:])\n+', r'\1', clean)
    for sentence in re.findall(r'[^。！!?？；;\n]+[。！!?？；;\n]?', clean):
        if _SKIP.search(sentence):
            continue
        # A new assignment or a different named matrix can change the subject
        # of "this matrix" or "this vector" in the following clause.
        shifted_focus = re.search(r'(?:矩阵(?!' + label + r')[A-Z]|[A-Z]=|(?:考虑|换成|取)[A-Z][+-])', sentence)
        other_vector = re.search(r'(?<![a-zA-Z])[uwxyvξ]=', sentence)
        sentence = sentence.rstrip('。！!；;\n.')
        for part in re.split(r'[，,：:]', sentence):
            clause = re.sub(r'^(?:因此|故|所以|从而|可知|则|即|因而|结论是|说明|也就是说|这说明|但|而)', '', part)
            m = _ASSERT.fullmatch(clause) or _REVERSED.fullmatch(clause)
            if m:
                owner = m['owner']
                if owner.endswith(label) or (not shifted_focus and (not owner or owner.endswith('矩阵'))):
                    yield 'matrix', _rational(m['value']), m['link'] not in _NEGATIVE
                continue
            m = _SYSTEM.fullmatch(clause)
            if m and m['owner'] == label:
                shift = _rational(m['shift'])
                if shift is not None:
                    yield 'matrix', -shift, False
                continue
            if not symbol or rebound:
                continue
            if m := _VECTOR.fullmatch(clause):
                if other_vector and not m['subject'].endswith(symbol):
                    continue
                if m['subject'][-1] in 'vxξ' and not m['subject'].endswith(symbol):
                    continue
                yield 'vector', _rational(m['value']), '不' not in m['link']
            elif (m := _MULTIPLE.fullmatch(clause)) and m['owner'] == label and m['symbol'] == symbol:
                yield 'multiple', _rational(m['value']), True


def _witness(shifted, a, value, name):
    # Show a nonzero counterexample to a "zero solution only" claim.
    v = shifted.nullspace()[0]
    v *= math.lcm(*(int(x.q) for x in v))
    v /= math.gcd(*(abs(int(x)) for x in v))
    if next(x for x in v if x) < 0:
        v = -v
    if a * v != value * v or not any(v):
        raise ValueError('invalid eigenvector witness')
    vector = '(' + ','.join(tex(x) for x in v) + r')^{\mathsf T}'
    return '例如取下面的非零向量，把它代回原矩阵。\n' + (
        r'\[w=' + vector + r',\quad ' + name + 'w=' + tex(value) + r'w\]'
    )


def review_eigen(reference, text):
    facts = reference['特征值核对']
    a = sp.Matrix([[sp.Rational(x) for x in row] for row in facts['原矩阵']])
    name = facts['矩阵名']
    tested = {}
    for kind, value, stated in _claims(text, facts):
        if value is None:
            continue
        if kind == 'matrix':
            if value not in tested:
                if len(tested) >= 12:
                    continue
                shifted = a - value * sp.eye(a.rows)
                tested[value] = shifted.det()
            det = tested[value]
            if stated == (det == 0):
                continue
            actual = '是' if det == 0 else '不是'
            head = f'云端讲解误判了矩阵的特征值。{value} {actual} {name} 的特征值。'
            audit = r'\[\lambda=' + tex(value) + r',\quad \det(' + name + r'-\lambda I)=' + tex(det) + r'\]'
            proof = (_witness(a - value * sp.eye(a.rows), a, value, name) if det == 0
                     else '行列式非零，对应的齐次方程只有零解。')
            evidence = [audit, proof]
            if '学生的向量' in facts:
                evidence.append('矩阵是否有这个特征值，与给定向量是否对应它，要分开判断。')
        else:
            if kind == 'multiple':
                v = sp.Matrix([sp.Rational(x) for x in facts['学生的向量']])
                truth = a * v == value * v
            else:
                truth = facts['此向量对应的特征值'] == str(value)
            if truth == stated:
                continue
            head = '云端讲解中给定向量的倍数关系与原题不符。'
            evidence = []
        if '学生的向量' in facts:
            evidence.extend(['代回你给出的向量。', r'\[' + reference['步骤'][0] + r'\]'])
        result = '\n\n'.join([head, *evidence, reference['复核'], r'\[' + reference['结果'] + r'\]'])
        if len(result) > 2400:
            return head + '\n\n' + reference['复核'] + '\n\\[' + reference['结果'] + r'\]'
        return result
    return None
