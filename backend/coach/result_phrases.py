"""Read brief Chinese result labels using only the question's task and shape.

All output still goes through the normal parsers and independent maths checks.
Never split off an unknown claim, use a reference answer or supply a missing cell.
"""

import re


_EQUAL = r'(?:=|为|是|等于|[:：])'
_DET_A = r'(?:矩阵\s*)?A\s*的行列式(?:的值)?|行列式(?:的值)?|det\s*A|det\(\s*A\s*\)|D'
_RANK = r'(?:它|矩阵|(?:矩阵\s*)?A)\s*的秩|秩(?:\(\s*A\s*\))?|(?:[rR]ank|[rR])\s*(?:\(\s*A\s*\)|A)'
_PRODUCT = r'(?:矩阵\s*)?A\s*[*·⋅]?\s*B|(?:矩阵)?乘积'
_COMPONENT = r'(?:[xyzw]|[xcvbp](?:_?\{[1-6]\}|_?[1-6]))'
_COLUMN_MODES = {'solution', 'least-squares', 'eigenvector', 'nonzero-null'}
_COLUMN_LABELS = {
    'projection_line': r'(?:正交)?投影(?:向量)?',
    'projection_plane': r'(?:正交)?投影(?:向量)?',
    'combination_reconstruct': r'线性组合(?:结果)?',
}


def _label(text, pattern, goal):
    match = re.match(r'^(?:' + pattern + r')\s*' + _EQUAL + r'\s*(?!=)', text)
    return goal + '=' + text[match.end():] if match else text


def _column(text, spec):
    target = spec['target']
    mode = spec['mode']
    if mode in ('solution', 'least-squares') and target == 'x':
        if mode == 'solution':
            point = re.fullmatch(
                r'(?:方程组的?)?(?:一组|一个)?特解\s*(?:为|是|:|：|=)?\s*(?:x\s*=\s*)?'
                r'([\[(][0-9.,;；+*/ \t\r\n()\[\]\-]+[\])](?:\.T)?)', text
            )
            if point:
                return 'x=' + point[1]
        text = _label(text, r'(?:方程组(?:的)?)?解向量|方程组的解', target)
    elif mode in ('eigenvector', 'nonzero-null'):
        text = re.sub(r'^(?:可取|取)\s*', '', text)
        if mode == 'eigenvector':
            text = _label(text, r'(?:一个)?特征向量', target)
    elif name := _COLUMN_LABELS.get(spec.get('task')):
        text = _label(text, name, target)
    # Keep every assignment. Completeness, order, repeated labels and the
    # actual coordinate names are checked by the existing coordinate reader.
    text = re.sub(r'(?<=[0-9)])\s*[,、;；]?\s*且\s*(?=' + _COMPONENT + r'\s*' + _EQUAL + ')', ',', text)
    text = re.sub(r'(^|[,、;；])\s*(' + _COMPONENT + r')\s*(?:为|是|等于|[:：])\s*', r'\1\2=', text)
    if re.fullmatch(r'(?:' + re.escape(target) + r'\s*=\s*)?\([0-9 +,./-]+\)\s*T', text):
        text = text[:-1].rstrip() + '.T'
    return text


def read_label(text, *, kind='course', spec=None, final=True, single_entry=False):
    """Map an entire result clause to the requested quantity, never its value."""
    task = spec.get('task') if spec else None
    mode = spec.get('mode') if spec else None
    if final and re.search(r'[0-9)\]][,;；]$', text):
        # A single trailing punctuation mark is common after a phone IME.
        # Never turn a partial list, row, or repeated separator into an answer.
        if kind in ('det', 'rank') or (kind in ('product', 'row') and text.endswith(('],', '];', ']；'))):
            text = text[:-1].rstrip()
    if kind == 'det':
        return _label(text, _DET_A, 'det(A)')
    if kind == 'rank':
        return _label(text, _RANK, 'rank(A)')
    if kind == 'row':
        text = re.sub(r'^变换后\s*(?=A\s*=)', '', text)
        return _label(text, r'变换后(?:的)?矩阵', 'A')
    if kind == 'product':
        text = _label(text, _PRODUCT, 'A*B')
        if single_entry:
            # A single pair of brackets is valid only for an actual 1×1 result.
            text = re.sub(r'(^|=)\s*\[([0-9 +*/.()-]+)\]\s*(?=$|=)', r'\1[[\2]]', text)
        return text
    if not spec or not spec.get('target'):
        return text
    from .orthogonal_answers import read_result
    text = read_result(spec, text, final=final)
    if task in ('det_sparse', 'independence_det'):
        text = _label(text, _DET_A, spec['target'])
    elif task == 'independence_rank':
        text = _label(text, _RANK, spec['target'])
    if mode == 'spectrum':
        text = re.sub(r'^特征根', '特征值', text)
        text = re.sub(r'^(?:λ|\\lambda)\s*(?:为|是|等于|[:：])\s*', 'λ=', text)
    if mode in _COLUMN_MODES or task in _COLUMN_LABELS:
        text = _column(text, spec)
    return _label(text, re.escape(spec['target']), spec['target'])


def read_exercise(exercise, text, *, spec=None, final=True):
    kind = exercise['kind']
    single = (kind == 'product' and len(exercise['matrices']['A']) == 1
              and len(exercise['matrices']['B'][0]) == 1)
    return read_label(text, kind=kind, spec=spec or exercise.get('_check'), final=final, single_entry=single)
