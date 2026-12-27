"""Read real Euclidean coordinates, never an arbitrary scalar expression."""
from dataclasses import replace
import re

from .tutor_candidate import _column
from .tutor_inputs import Task, _ARRAY, _plain, read_task

PROJECTIONS = frozenset({'projection', 'component', 'projection_length'})
GEOMETRY = PROJECTIONS | {'vectors', 'inner', 'norm', 'unit', 'orthogonal', 'angle', 'cosine', 'distance'}
_NAMES = 'uvwxyzabcαβγξη'
_COORDS = re.compile(
    r'(?:(?P<label>[' + _NAMES + r'])\s*=\s*)?'
    r'(?P<coords>' + _ARRAY.pattern + r'|\([-+.,;/0-9\s]+\))(?P<transpose>\s*\.T)?'
)
_WORD = re.compile(r'向量|夹角|角度|余弦|cos|内积|数量积|点积|点乘|正交|垂直|投影|距离|长度|单位化|范数|模|[‖·⊥⟨<]|cdot|langle|Vert|\|\||反过来|交换方向')
_JOIN = r'(?:和|与|及|、|[,;；])'
_START = re.compile(
    r'^(?:那么|那)?(?:再|继续)?(?:请问|请|帮我)?(?:如何计算|怎么计算|计算一下|计算|求一下|求出|如何求|怎么求|求|算一下|把|将)?'
)
_SINGLE = {'长度': 'norm', '模': 'norm', '模长': 'norm', '范数': 'norm', '2范数': 'norm',
           '欧氏范数': 'norm', '单位化': 'unit', '单位向量': 'unit', '同方向单位向量': 'unit'}
_DOUBLE = {'内积': 'inner', '点积': 'inner', '数量积': 'inner', '夹角': 'angle', '夹角余弦': 'cosine',
           '角度': 'angle', '夹角余弦值': 'cosine', '余弦值': 'cosine',
           '余弦': 'cosine', 'cosθ': 'cosine', '距离': 'distance', '欧氏距离': 'distance',
           '正交': 'orthogonal', '垂直': 'orthogonal'}


def actions(task, capacity):
    names = task.names
    choices = []
    if len(names) == 2:
        x, y = names
        choices.extend(['内积', '是否正交', '夹角余弦', '夹角', '距离',
                        f'{x}在{y}上的投影', f'{y}在{x}上的投影'])
    for name in names:
        choices.extend([name + '的长度', name + '的单位向量'])
    return [item for item in choices if len(item) + 2 <= capacity]


def operands(task):
    return tuple(zip(task.names, (task.a, task.b)))


def vector_input(task):
    return '，'.join(name + '=(' + ','.join(map(str, v)) + ')' for name, v in operands(task))


def _goal(text, base):
    """Consume the entire operation. Projection has no default direction."""
    text = _START.sub('', text.strip(',;；:：'))
    text = re.sub(r'(?:怎么算|怎么求|(?:是|为)?多少度?|呢)$', '', text)
    text = text.replace('的', '').replace('之间', '')
    if base.carried and text in ('反过来', '交换方向') and base.operation in PROJECTIONS:
        return replace(base, reverse=not base.reverse)
    text = re.sub(r'^判断', '', text) if text.endswith(('正交', '垂直', '正交吗', '垂直吗')) else text
    if text.endswith(('正交', '垂直', '正交吗', '垂直吗')):
        text = re.sub(r'(?:是否|是不是)', '', text, count=1).removesuffix('吗')
        text = re.sub(r'相互|互相', '', text, count=1)
    for i, name in enumerate(base.names):
        norm = '‖' + name + '‖'
        if text in (norm, norm + '_2', norm + '_{2}'):
            return replace(base, operation='norm', reverse=bool(i))
        for goal, op in _SINGLE.items():
            if text in (name + goal, goal + name) or (base.b is None and text in (goal, '它' + goal, '这个' + goal)):
                return replace(base, operation=op, reverse=bool(i))
    if base.b is None:
        return None
    text = text.removeprefix('它们')
    if text in _DOUBLE:
        return replace(base, operation=_DOUBLE[text], reverse=False)
    for reverse in (False, True):
        x, y = base.names[::-1] if reverse else base.names
        if text == x + '·' + y or text in ('⟨' + x + ',' + y + '⟩', '<' + x + ',' + y + '>'):
            return replace(base, operation='inner', reverse=False)
        if text == x + '⊥' + y + '吗' or text == x + '⊥' + y:
            return replace(base, operation='orthogonal', reverse=False)
        direct = x + r'(?:在|向|到|往)' + y + r'(?:上|方向上?)?'
        if re.fullmatch(direct + r'(?:正交)?(?:向量投影|投影(?:向量)?)', text) or re.fullmatch(
            x + '(?:正交)?投影到' + y + '上?', text
        ):
            return replace(base, operation='projection', reverse=reverse)
        if re.fullmatch(direct + r'(?:正交)?投影(?:向量)?(?:长度|模长|模|长)', text):
            return replace(base, operation='projection_length', reverse=reverse)
        if re.fullmatch(direct + r'(?:数量|标量|有向)投影(?:值)?', text):
            return replace(base, operation='component', reverse=reverse)
        pair = x + _JOIN + y
        for goal, op in _DOUBLE.items():
            if re.fullmatch(pair + goal + '|' + goal + pair, text):
                return replace(base, operation=op, reverse=False)
    return None


def _read(question, previous):
    if not isinstance(question, str) or len(question) > 800:
        return None
    if not (_WORD.search(question) or re.search('[' + _NAMES + r']\s*[=＝]\s*[(（\[]', question)):
        return None
    # Permit yes/no wording only when the whole requested relation is orthogonality.
    # The matrix parser normally turns a dot between brackets into '*'.
    # Only an explicit dot means inner product here. Never reinterpret ×.
    text = _plain(re.sub(r'\\cdot(?![A-Za-z])|·', '点乘', question), numeric_tuple=True,
                  orthogonal='正交' in question or '垂直' in question)
    if not text:
        return None
    for control, value in (('alpha','α'), ('beta','β'), ('gamma','γ'), ('xi','ξ'), ('eta','η'),
                           ('theta','θ'), ('cos','cos'), ('cdot','·'), ('perp','⊥'), ('langle','⟨'), ('rangle','⟩')):
        text = re.sub(r'\\' + control + '(?![a-zA-Z])', value, text)
    text = re.sub(r'\\[lr]?Vert|\|\|', '‖', text)
    text = text.replace('点乘', '·')
    text = re.sub(r'\\vec\s*\{([' + _NAMES + r'])\}|\\vec\s+([' + _NAMES + '])', lambda m: m[1] or m[2], text)
    values, labels = [], []

    def collect(match):
        if len(values) >= 2:
            raise ValueError
        col = _column(match['coords'], match['transpose'])
        if not 2 <= col.rows <= 4 or (values and col.shape != values[0].shape):
            raise ValueError
        labels.append(match['label'])
        values.append(col)
        return '@' if len(values) == 1 else '~'

    marker = _COORDS.sub(collect, text)
    marker = re.sub(r'@\s+~', '@,~', marker)
    marker = re.sub(r'\s+', '', marker).rstrip('。？！?!')
    marker = re.sub(r'(?:这两[个条]|两个|这[个条]|该)?向量(?=[@~' + _NAMES + r'])', '', marker)
    marker = re.sub(r'(?:这两[个条]|两个|这[个条]|该)向量', '', marker)
    marker = re.sub(r'。(?=,?求|请|判断|计算)', ',', marker)
    if not values:
        if not previous or len(marker) > 38 or re.search(r'[=()\[\]]', marker):
            return None
        prior = read_task(previous[-1], previous[-4:-1])
        if prior and prior.operation in GEOMETRY:
            return _goal(marker, replace(prior, carried=True))
        return None
    if (any(labels) and not all(labels)) or (all(labels) and len(set(labels)) != len(labels)):
        return None
    names = tuple(labels) if all(labels) else ('u', 'v')[:len(values)]
    base = Task('vectors', values[0], values[1] if len(values) == 2 else None, names)
    marker = re.sub('^(?:已知|给定|设)[:：]?', '', marker)
    if marker.endswith(('正交', '垂直', '正交吗', '垂直吗')):
        marker = re.sub('^(?:请)?判断', '', marker)
    data = r'@(?:' + _JOIN + r')?~' if len(values) == 2 else '@'
    match = re.search(data, marker)
    if match:
        before = marker[:match.start()].rstrip(',;；:：')
        after = marker[match.end():].lstrip(',;；:：')
        if not before and not after and (any(labels) or '向量' in question):
            return base
        if not before or not after or (not _START.sub('', before) and after):
            if result := _goal(after or before, base):
                # When the student did not name the operands, don't infer which
                # direction an unattached 'u' or 'v' represents.
                if any(labels) or not re.search('[uv]', after or before):
                    return result
    expr = marker.replace('@', names[0]).replace('~', names[-1])
    return _goal(expr, base)


def read_vectors(question, previous):
    # An ordinary matrix or system can have the same delimiters as a vector.
    # Keep the existing parser available when the grammar above doesn't apply.
    try:
        return _read(question, previous)
    except (ValueError, TypeError, ArithmeticError):
        return None
