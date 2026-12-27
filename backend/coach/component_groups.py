"""Group explicit numeric coordinates without inventing, dropping or grading any of them."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Components:
    expression: str = ''
    hint: str = ''
    partial: bool = False


_KEY = r'(?:[xyzw]|[xcvbp](?:_?\{[1-6]\}|_?[1-6]))'
_PART = re.compile(r'(' + _KEY + r')\s*=\s*([^=]+)')
_SEPARATORS = r'[,;；、]\s*|\s+(?=' + _KEY + r'\s*=)'


def read(spec, text):
    """Read only complete assignments. Free parameters and expressions use other parsers."""
    from .math_input import _assemble, _COLUMNS, _number
    from .short_steps import clean
    from .result_phrases import read_label

    if not spec or spec['mode'] not in _COLUMNS or len(text) > 800 or '=' not in text:
        return None
    target = spec['target']
    named = target == 'x' and spec['mode'] in ('solution','least-squares')
    n = len(spec['matrices']['A'][0])
    if not 2 <= n <= 6:
        return None
    raw = text.strip()
    for left, right in (('{','}'), ('｛','｝'), (r'\{',r'\}')):
        if raw.startswith(left) and raw.endswith(right):
            raw = raw[len(left):-len(right)].strip()
            break
    lines = raw.splitlines()
    if not 1 <= len(lines) <= 6 or any(not line.strip() for line in lines):
        return None
    parts = []
    for i, line in enumerate(lines):
        if len(lines) > 1:
            line = read_label(clean(line)[0],spec=spec)
        line = line.strip()
        if i < len(lines)-1:
            # One punctuation mark just before a line break is a single
            # separator. A second one or a trailing empty field remains invalid.
            line = re.sub(r'[,;；、]$', '', line)
        for entry in re.split(_SEPARATORS, line):
            term = _PART.fullmatch(entry.strip())
            if not term or not _number(term[2].strip()):
                return None
            symbol = term[1]
            if len(symbol) == 1:
                if not named:
                    return None
            elif symbol[0] != target:
                return None
            parts.append((symbol, term[2].strip()))
    letters = [len(s)==1 for s, _ in parts]
    if any(letters) and not all(letters):
        return Components(hint='同一组分量不能混用 x、y 和带下标的编号。请统一写法。')
    plain = all(letters)
    if plain and n > 4:
        return None
    labels = list('xyzw'[:n]) if plain else [f'{target}{j+1}' for j in range(n)]
    coords = {}
    for key, value in parts:
        label = key if plain else re.sub(r'[_{}]','',key)
        if label in coords:
            note = '同一变量重复填写' if plain else '同一个下标写了多次'
            return Components(hint=f'{note}。请只写一次 {label}，再核对其他分量。')
        if label not in labels:
            note = '变量' if plain else '分量编号'
            return Components(hint=f'请检查{note} {label}。本题应按 ' + '、'.join(labels) + ' 填写。')
        coords[label] = value
    if missing := [key for key in labels if key not in coords]:
        return Components(hint=f'本题需要 {n} 行 × 1 列，还缺 ' + '、'.join(missing) + '。可以另起一行补齐分量。',
                          partial=len(parts) == 1)
    return Components(expression=_assemble(spec, [(i+1, coords[key]) for i, key in enumerate(labels)]))


def collect(spec, lines):
    """Preserve the original line numbers. Two full answers stay separate."""
    grouped = {}
    start = 0
    while start < len(lines):
        if not re.match(r'^(?:\{|｛|\\\{)?\s*' + _KEY + r'\s*=', lines[start]):
            start += 1
            continue
        single = read(spec, lines[start])
        if single and single.expression:
            grouped[start] = single
            start += 1
            continue
        for end in range(min(len(lines), start+6), start, -1):
            group = single if end == start+1 else read(spec,'\n'.join(lines[start:end]))
            if group:
                grouped.update(dict.fromkeys(range(start,end-1)))
                grouped[end-1] = group
                start = end
                break
        else:
            start += 1
    return grouped
