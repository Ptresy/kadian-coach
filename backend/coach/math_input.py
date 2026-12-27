"""Context-sensitive notation for numeric matrices, lists and coordinates.

Only the *question* determines orientation. Do not reshape explicit matrices,
fill in missing components, or guess which number the learner meant to type.
"""
import re

from .variant_reading import FormatIssue, Reading, layout, size_check

_COLUMNS = {'solution', 'least-squares', 'nonzero-null', 'eigenvector'}
_COLUMN_TASKS = {'combination_reconstruct', 'projection_line', 'projection_plane'}
_ROW_TASKS = {'system_inconsistent', 'characteristic_coefficients', 'leading_minors',
              'inertia_semidefinite', 'inertia_indefinite'}
_PAIRS = {'[': ']', '(': ')'}
_NUMBER = re.compile(r'[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:/[0-9]+)?')
_NUMBERED = re.compile(r'([xcvbpλ])(?:_?\{([1-6])\}|_?([1-6]))\s*=\s*(.+)')


def orientation(spec):
    if not spec:
        return ''
    if spec['mode'] in _COLUMNS or spec.get('task') in _COLUMN_TASKS:
        return 'column'
    if spec['mode'] == 'spectrum' or spec.get('task') in _ROW_TASKS:
        return 'row'
    return ''


def _number(part):
    from .engine import parse_value
    if len(part) > 80 or not re.fullmatch(r'[0-9.()+*/ \-]+', part):
        return False
    try:
        return parse_value(part).is_Rational is True
    except (ValueError, TypeError, ArithmeticError, AttributeError):
        return False


def _row(s):
    if ',' in s:
        cells = [v.strip() for v in s.split(',')]
    else:
        cells = s.split()
        # Inside a space-delimited row, a sign must be attached to its entry.
        if len(cells) > 1 and not all(_NUMBER.fullmatch(x) for x in cells):
            return []
    if not 1 <= len(cells) <= 6 or not all(_number(v) for v in cells):
        return []
    return cells


def _matrix(rows):
    return '[' + ','.join('[' + ','.join(row) + ']' for row in rows) + ']'


def compact_matrix(text, direction=''):
    """Translate [a b; c d] and, for vector tasks, (a,b) or (a,b)^T."""
    from .engine import parse_value
    text = text.strip().replace('；', ';').replace('、', ',')
    text = text.replace('\r\n','\n').replace('\r','\n')
    if re.search(r'(?:^|[;\n\t[(]) *\t|\t *(?:$|[;\n\])])', text):
        return None
    transpose = text.endswith('.T')
    if transpose:
        text = text[:-2].rstrip()
        if text.startswith('[[') and text.endswith(']]'):
            try:
                return _matrix([[str(x) for x in row] for row in parse_value(text).T.tolist()])
            except (ValueError, TypeError, ArithmeticError, AttributeError):
                return None
    wrapped = text and text[0] in _PAIRS and text[-1] == _PAIRS[text[0]]
    if wrapped:
        text = text[1:-1].strip()
    elif transpose:
        return None
    if not text or '[' in text or ']' in text:
        return None
    multiline = '\n' in text
    if multiline:
        text = re.sub(r';[ \t]*\n',';',text).replace('\n',';')
    if ';' in text:
        rows = [_row(s) for s in text.split(';')]
        if not (2 <= len(rows) <= 6 and rows[0] and all(len(r)==len(rows[0]) for r in rows)):
            return None
        if multiline and not wrapped and len(rows[0])==1:
            return None
    elif direction and (',' in text or wrapped):
        cells = _row(text)
        if len(cells) < 2:
            return None
        rows = [[v] for v in cells] if direction == 'column' and not transpose else [cells]
    else:
        return None
    if transpose:
        rows = list(zip(*rows))
    return _matrix(rows)


def _component(spec, text):
    match = _NUMBERED.fullmatch(text.strip().replace(r'\lambda', 'λ'))
    if not match:
        return None
    symbol, index, simple, value = match.groups()
    if symbol != ('λ' if spec['mode'] == 'spectrum' else spec['target']) or not _number(value):
        return None
    return int(index or simple), value


def _assemble(spec, parts):
    if not parts or not all(parts):
        return None
    count = len(spec['matrices']['A']) if spec['mode'] == 'spectrum' else len(spec['matrices']['A'][0])
    coords = dict(parts)
    if len(parts) != count or sorted(coords) != list(range(1, count+1)):
        return None
    vals = [coords[i] for i in range(1,count+1)]
    return spec['target'] + '=' + _matrix([vals] if spec['mode'] == 'spectrum' else [[v] for v in vals])


def _coordinates(spec, text):
    """Allow x, y, z in that order only for exercises asking for a solution x."""
    if not spec or spec['mode'] not in ('solution', 'least-squares') or spec['target'] != 'x':
        return None
    count = len(spec['matrices']['A'][0])
    if not 2 <= count <= 4:
        return None
    names = 'xyzw'[:count]
    left, sep, right = text.partition('=')
    if not sep:
        return None
    symbol = re.sub(r'\s+', '', left)
    if symbol.startswith('(') and symbol.endswith(')'):
        coords = symbol[1:-1].split(',')
        numbered = [f'x{i+1}' for i in range(count)]
        if coords not in (list(names), numbered):
            return None
        vector = compact_matrix(right.strip(), 'column')
        return 'x=' + vector if vector else None
    return None


def collect_rows(ex, lines):
    """Join the final contiguous rows without changing indices or inferring a missing row."""
    from .engine import normalize
    spec = ex.get('_check')
    if len(lines)<2:
        return {}
    goal=normalize(ex['goal'])
    allow_table = ex['kind'] in ('row', 'product') or (spec and (
        spec['mode'] in ('basis','diagonalizer') or
        spec.get('task') in ('quadratic_matrix2','quadratic_matrix3','quadratic_congruence')
    ))
    if not allow_table:
        return {}
    for start in range(max(0,len(lines)-6),len(lines)-1):
        raw = '\n'.join(lines[start:])
        if len(raw)>800:
            continue
        if '=' in raw:
            name, raw = raw.split('=',1)
            if '\n' in name or name.replace(' ','')!=goal or '=' in raw or not raw.split('\n',1)[0].strip():
                continue
        # For unbracketed rows, do not combine multiple independent scalar steps.
        matrix=compact_matrix(raw)
        if matrix:
            return {**dict.fromkeys(range(start,len(lines)-1)),len(lines)-1:goal+'='+matrix}
    return {}


def collect_components(spec, lines):
    """Only join a complete contiguous run of explicitly numbered entries."""
    from .vector_notation import collect_notation
    if notation := collect_notation(spec, lines):
        return notation
    grouped = {}
    if not spec or spec['mode'] not in _COLUMNS | {'spectrum'}:
        return grouped
    if spec['mode'] in _COLUMNS:
        from .component_groups import collect
        return collect(spec, lines)
    parts = []
    for end, text in enumerate([*lines, '']):
        entry = _component(spec, text)
        if entry:
            parts.append(entry)
            continue
        if len(parts) >= 2 and (merged := _assemble(spec, parts)):
            grouped.update(dict.fromkeys(range(end-len(parts), end-1)))
            grouped[end-1] = merged
        parts.clear()
    return grouped


def expand_notation(spec, text, *, explain_format=False):
    """Return a reading, never a correctness decision."""
    from .vector_notation import multiplicities, vectors
    from .named_answers import expanded_output
    if output := expanded_output(spec,text):
        return output
    if spec and spec['mode'] in ('basis', 'diagonalizer'):
        if grouped := vectors(spec, text):
            return grouped
    if spec and spec['mode'] == 'spectrum':
        from .spectrum_notation import read
        if listed := read(spec, text):
            return listed.expression or text
        if repeated := multiplicities(spec, text):
            return repeated
    if spec and spec['mode'] in _COLUMNS:
        from .component_groups import read
        if group := read(spec, text):
            if group.hint and explain_format:
                raise FormatIssue(group.hint)
            return group.expression or text
    direction = orientation(spec)
    if coordinates := _coordinates(spec, text):
        return coordinates
    if spec and spec['mode'] == 'spectrum':
        text = text.replace(r'\lambda', 'λ')
        if text.count('=') >= 2:
            parts = re.split(r'[,、;；]\s*|\s+(?=[xcvbpλ]_?\{?[1-6]\}?\s*=)', text)
            linked = _assemble(spec, [_component(spec, p) for p in parts])
            if linked:
                return linked
        text = re.sub(r'^(?:特征值(?:为|是|[:：=])|λ\s*=)\s*', spec['target']+'=', text)
    if direction or ';' in text or '；' in text or '\n' in text or text.endswith('.T'):
        sides = text.split('=')
        return '='.join(compact_matrix(part, direction) or part.strip() for part in sides)
    return text


def variant_expression(payload, submitted):
    """Validate the final-answer format before an independent attempt is spent."""
    return read_variant(payload, submitted).expression


def read_variant(payload, submitted):
    """One parser for a read-only preview and an explicit submission."""
    from .short_steps import clean, _aliases
    from .result_phrases import read_exercise
    from .written_math import incomplete_list
    from .curriculum import get_exercise
    from .engine import CalculationLimit, equal, normalize, parse_value
    from .parameter_answers import parse_family
    ex = get_exercise(payload['exercise_id'])
    if ex['kind'] == 'assumption':
        text = re.sub(r'[\s。.!！]', '', submitted)
        text = {'是': '能', '否': '不能', 'A可逆': '可逆', 'A不可逆': '不可逆'}.get(text, text)
        if text not in {'不能', '不可逆', '不能求逆', '不能求逆矩阵', '不可逆矩阵',
                        '能', '可以', '可逆', '能求逆'}:
            raise FormatIssue('请填“能”或“不能”。')
        return Reading(text, text, '能否求逆')
    goal = normalize(ex['goal'])
    variant = payload.get('answer')
    spec = variant if isinstance(variant, dict) else ex.get('_check')
    raw, _ = clean(submitted, spec=spec)
    raw = read_exercise(ex, raw, spec=spec)
    if hint := incomplete_list(raw):
        raise FormatIssue(hint)
    if isinstance(variant, dict):
        from .solution_picks import picked_vector
        if proposal := picked_vector(spec, submitted):
            choice, point, display = proposal
            size_check(ex, spec, point)
            # Keep the full claim until submission. In particular “任取”
            # must not become a valid answer merely by dropping that word.
            label = '声明自由取值 ' if choice.free else '取值 '
            return Reading(submitted, display, label + choice.label() + ' · ' + layout(point.shape))
        from .back_substitution import read as read_substitution
        if assignment := read_substitution(spec, raw):
            if conflict := assignment.mismatch():
                raise FormatIssue(conflict)
            size_check(ex, spec, assignment.point)
            label = '声明唯一解' if assignment.unique else '按分量回代'
            # Grade every original clause on submission, including uniqueness.
            return Reading(submitted, assignment.display(spec), label + ' · ' + layout(assignment.point.shape))
        # Keep all coefficients and restrictions for the actual generated
        # instance. A single representative cannot replace the submission.
        if family := parse_family(spec, raw):
            value = family.offset if spec['mode'] == 'solution' else family.directions
            size_check(ex, spec, value)
            name = '按通解读取' if family.claims_general else '参数表示'
            return Reading(submitted, family.display(spec), name)
    if spec and spec.get('task') == 'characteristic_coefficients':
        from .characteristic import read, hint as polynomial_hint
        if poly := read(spec, raw.removeprefix('=').strip()):
            return Reading(poly.expression.split('=', 1)[1], poly.expression, '降幂系数')
        if hint := polynomial_hint(spec, raw):
            raise FormatIssue(hint)
    if spec and spec['mode'] == 'spectrum':
        from .spectrum_notation import read as spectrum_read
        if (listed := spectrum_read(spec, raw)) and listed.issue:
            raise FormatIssue(listed.issue)
    text = expand_notation(spec, raw, explain_format=True)
    if text == raw:
        from .named_answers import output_hint
        from .parameter_answers import family_hint
        if hint := output_hint(spec, raw) or family_hint(spec, raw):
            raise FormatIssue(hint)
    if spec and spec['mode'] in ('basis','diagonalizer'):
        from .vector_notation import notation_hint
        if hint := notation_hint(spec, text):
            raise FormatIssue(hint)
    if spec and spec['mode'] in _COLUMNS | {'spectrum'}:
        indices = re.findall(r'(?:[xcvbpλ])_?\{?([1-6])\}?\s*=', text)
        if len(indices) != len(set(indices)):
            raise FormatIssue('同一个下标写了多次。每个分量只写一次，编号从 1 开始。')
        if indices:
            raise FormatIssue('请检查分量编号是否连续，从 1 开始，每项之间用逗号隔开。')
    text = re.sub(r'^(行列式(?:的值)?|(?:矩阵)?A的秩|秩)\s*(?:为|是|[:：])\s*', r'\1=', text)
    entries = [p.strip() for p in text.split('=')]
    if len(entries) <= 2 and spec and spec.get('task') in ('least_squares', 'projection_plane'):
        from .normal_equations import fit_formula
        if fit_formula(entries[-1]) == spec['task'] and (len(entries) == 1 or entries[0] == goal):
            raise FormatIssue('已读到公式。请在等号后补上算出的数值向量，或直接填结果。')
    if len(entries) >= 3:
        from .normal_equations import result_links
        entries = result_links(spec, entries)
    # Only a named target may start a chain. Validate *every* adjacent
    # equality using student numbers before grading the terminal expression.
    if 3 <= len(entries) <= 5 and entries[0].replace(' ', '') in _aliases(ex) | {goal}:
        try:
            values = [parse_value(item) for item in entries[1:]]
        except CalculationLimit as exc:
            raise FormatIssue(str(exc)) from exc
        except ValueError as exc:
            raise FormatIssue('连等式每一步都要写完整，也可只填最后的数值或矩阵。') from exc
        for position, (left, right) in enumerate(zip(values, values[1:]), 1):
            if not equal(left, right):
                raise FormatIssue(f'连等式中第 {position}、{position+1} 个计算结果不相等。请核对后再提交。')
        entries = [entries[0], entries[-1]]
    if len(entries) == 2:
        symbols = _aliases(ex) | {goal}
        if entries[1].replace(' ', '') in symbols:
            entries.reverse()
        if entries[0] and entries[0].replace(' ', '') not in symbols:
            raise FormatIssue('等号左边的量和题目不符。可以省掉名称，直接填结果。')
        entries.pop(0)
    if len(entries) != 1 or not entries[0]:
        raise FormatIssue('请填一个完整的最终结果，不需要写推导。')
    try:
        value = parse_value(entries[0])
    except CalculationLimit as exc:
        raise FormatIssue(str(exc)) from exc
    except ValueError as exc:
        from .written_math import issue
        if hint := issue(entries[0]):
            raise FormatIssue(hint) from exc
        raise
    if spec and spec['mode'] == 'spectrum':
        from .spectrum_notation import count_note
        n = len(spec['matrices']['A'])
        if not hasattr(value, 'shape'):
            raise FormatIssue(count_note(n, 1))
        if 1 not in value.shape:
            raise FormatIssue(f'请按代数重数列出 {n} 个特征值，写成一行或一列。')
        if len(value) != n:
            raise FormatIssue(count_note(n, len(value)))
    if (ex['kind'] == 'product' and len(ex['matrices']['A']) == 1
            and len(ex['matrices']['B'][0]) == 1 and getattr(value, 'is_number', False)):
        expression = '[[' + entries[0] + ']]'
        return Reading(expression, goal + '=' + expression, layout((1, 1)))
    size_check(ex, spec, value)
    return Reading(entries[0], goal + '=' + entries[0], layout(getattr(value, 'shape', ())))
