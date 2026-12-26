"""Read named outputs without inferring their order from the expected values."""

from dataclasses import dataclass
import re

from .engine import parse_value

_RANK = r'(?:rank|Rank|R|r|秩)'
_COUNTS = (
    r'正(?:惯性指数|特征值(?:的)?个数|根数)?|n(?:_?\{\+\}|_?\+|₊)',
    r'负(?:惯性指数|特征值(?:的)?个数|根数)?|n(?:_?\{-\}|_?-|₋)',
    r'零(?:特征值(?:的)?个数|根数)?|n(?:_?\{0\}|_?0|₀)',
)
_LABELS = {
    'system_inconsistent': (
        (_RANK + r'\(\s*A\s*\)|系数矩阵(?:的)?秩'),
        (_RANK + r'\(\s*(?:\[\s*A\s*[|,]\s*b\s*\]|A\s*[|,]\s*b)\s*\)|增广矩阵(?:的)?秩'),
    ),
    'leading_minors': (
        r'Δ(?:_?\{1\}|_?1|₁)|一阶顺序主子式',
        r'Δ(?:_?\{2\}|_?2|₂)|二阶顺序主子式',
    ),
    'inertia_semidefinite': _COUNTS,
    'inertia_indefinite': _COUNTS,
}
_NAMES = {
    'system_inconsistent': ('系数矩阵的秩', '增广矩阵的秩'),
    'leading_minors': ('一阶顺序主子式', '二阶顺序主子式'),
    'inertia_semidefinite': ('正特征值个数', '负特征值个数', '零特征值个数'),
    'inertia_indefinite': ('正特征值个数', '负特征值个数', '零特征值个数'),
}
_ONE = {
    'det_rows': r'det\s*(?:\(\s*B\s*\)|B)|\|\s*B\s*\||(?:矩阵\s*)?B\s*的行列式',
    'det_inverse_product': r'det\(\s*A(?:\*\*-1|⁻¹)\s*\*?\s*B\s*\)|\|\s*A(?:\*\*-1|⁻¹)\s*\*?\s*B\s*\|',
    'inner_product': r'u\.T\s*\*?\s*v|u\s*[·⋅]\s*v|\(\s*u\s*,\s*v\s*\)|⟨\s*u\s*,\s*v\s*⟩|<\s*u\s*,\s*v\s*>|内积|点积',
    'quadratic_value': r'Q(?:\(\s*x\s*\))?|x\.T\s*\*?\s*A\s*\*?\s*x|二次型的值',
    'null_dimension': r'维数|解空间(?:的)?维数|零空间(?:的)?维数|自由变量(?:的)?个数|dim\s*(?:[Kk]er|N)\s*(?:\(\s*A\s*\)|A)|nullity\(\s*A\s*\)',
    'basis_dimension': r'维数|列空间(?:的)?维数|dim\s*(?:Col|col)\(\s*A\s*\)|(?:rank|r|R)\(\s*A\s*\)',
    'defective_dimension': r'维数|特征空间(?:的)?维数|几何重数',
}
_FLAG = re.compile(r'(?:矩阵\s*)?A\s*(?:为|是(?!不\s*是))?\s*(正定|非正定|不正定|不是正定)(?:矩阵|的)?')
_HOW = {
    'system_inconsistent': ('只对 A 做消元，数出主元个数。', '把 b 拼到 A 右边，再看最后一列是否增加主元。'),
    'leading_minors': ('只取左上角第一个元素。', '取左上角二阶子矩阵，主对角线乘积减去副对角线乘积。'),
}
_COUNT_HINT = '按代数重数分开数正、负、零特征值。三个数相加应等于矩阵阶数。'


def _prefix(text):
    return text.strip().replace(r'\Delta', 'Δ').replace(r'\mid', '|').replace(r'\vert', '|')


def _label(task, text):
    for i, pattern in enumerate(_LABELS[task]):
        if m := re.match('(?:' + pattern + r')\s*(?:=|为|是|[:：])\s*', text):
            return i, m.end()
    return None


def named_items(spec, text):
    """Read a single line or a list without discarding unmatched clauses."""
    from .math_input import _number

    task = spec.get('task') if spec else None
    if task not in _LABELS or not 1 <= len(text) <= 800:
        return None
    text = _prefix(text)
    text = re.sub(r'[,;；、][ \t]*\r?\n', ',', text)
    items = []
    while text:
        label = _label(task, text)
        if not label or len(items) >= len(_LABELS[task]):
            return None
        idx, consumed = label
        text = text[consumed:]
        if not text:
            return None
        split = None
        for sep in re.finditer(r'[,;；、]\s*|\s+', text):
            if sep[0][0] in ',;；、' or _label(task, text[sep.end() :]):
                split = sep
                break
        if split:
            body, text = text[: split.start()].strip(), text[split.end() :].strip()
            if not text:
                return None
        else:
            body, text = text.strip(), ''
        if not _number(body):
            return None
        items.append((idx, str(parse_value(body))))
    return items or None


@dataclass(frozen=True)
class Outputs:
    items: tuple
    previous: tuple

    def expression(self, spec):
        all_items = self.previous + self.items
        size = len(_LABELS[spec['task']])
        values = dict(all_items)
        if len(values) != size or len(all_items) != size:
            return ''
        return spec['target'] + '=[[' + ','.join(values[i] for i in range(size)) + ']]'

    def verify(self, spec):
        task = spec['task']
        wanted = parse_value(spec['value'])
        for i, raw in self.items:
            if parse_value(raw) != wanted[0, i]:
                hint = _HOW[task][i] if task in _HOW else _COUNT_HINT
                return False, _NAMES[task][i] + '需要再核对。' + hint
        if self.expression(spec):
            return True, '按题目顺序核对了' + '、'.join(_NAMES[task]) + '。'
        seen = dict(self.previous + self.items)
        missing = [name for i, name in enumerate(_NAMES[task]) if i not in seen]
        return True, '已核对本行。还需填写' + '、'.join(missing) + '。'


def collect_outputs(spec, lines):
    task = spec.get('task') if spec else None
    if task not in _LABELS:
        return {}
    out = {}
    links = []
    for end, text in enumerate([*lines, '']):
        items = named_items(spec, text)
        if items:
            links.append(items)
            continue
        flat = [idx for item in links for idx, _ in item]
        if len(flat) != len(set(flat)):
            out.update(dict.fromkeys(range(end - len(links), end)))
        else:
            before = ()
            for i, item in enumerate(links):
                out[end - len(links) + i] = Outputs(tuple(item), before)
                before += tuple(item)
        links = []
    return out


def _scalar(spec, text):
    from .math_input import _number

    task = spec.get('task')
    if task == 'positive_flag':
        raw = text.strip()
        if re.search('是不是|是否|能否|可否|吗', raw):
            return ''
        m = _FLAG.fullmatch(raw)
        value = m[1] if m else raw
        if value in ('正定', '正定矩阵', '是'):
            return spec['target'] + '=1'
        if value in ('不正定', '非正定', '非正定矩阵', '不是正定', '不是正定的', '不是正定矩阵', '否'):
            return spec['target'] + '=0'
    pattern = _ONE.get(task)
    params = spec.get('parameters') or {}
    if task == 'det_scale' and 'scale' in params:
        arg = re.escape(str(params['scale'])) + r'\s*\*?\s*A'
        pattern = rf'det\(\s*{arg}\s*\)|\|\s*{arg}\s*\|'
    if task == 'defective_dimension' and 'eigenvalue' in params:
        value = str(params['eigenvalue'])
        n = re.escape(value)
        sub = re.escape(value.translate(str.maketrans('0123456789-', '₀₁₂₃₄₅₆₇₈₉₋')))
        pattern += rf'|dim\s*E(?:_\{{{n}\}}|_?{n}|{sub})'
    if pattern:
        m = re.fullmatch('(?:' + pattern + r')\s*(?:=|为|是|等于|[:：])\s*(.+)', text.strip())
        if m and _number(m[1]):
            return spec['target'] + '=' + m[1]
    return ''


def expanded_output(spec, text):
    if not spec:
        return ''
    if items := named_items(spec, text):
        return Outputs(tuple(items), ()).expression(spec)
    return _scalar(spec, text)


def output_hint(spec, text):
    task = spec.get('task') if spec else None
    if task not in _LABELS or not _label(task, _prefix(text)):
        return ''
    return '请分别标明' + '、'.join(_NAMES[task]) + '。每项写一次，不重复或遗漏。'
