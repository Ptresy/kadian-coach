"""Interpret common omissions using the task, never the answer key.

Keep the written line and canonical reading separate so feedback still points to
the actual line. Unknown prose cannot become a numeric answer by dropping words.
"""
from dataclasses import dataclass
import re
from typing import TYPE_CHECKING

from .engine import CalculationLimit, normalize, parse_value
from .written_math import issue, presentation, products

if TYPE_CHECKING:
    from .characteristic import Polynomial
    from .parameter_answers import Family
    from .named_answers import Outputs
    from .back_substitution import BackSubstitution


@dataclass(frozen=True)
class Reading:
    text: str
    target: bool = False
    anchor: bool = False
    component: bool = False
    continuation: bool = False
    row_result: bool = False
    display: str = ''
    family: 'Family | None' = None
    outputs: 'Outputs | None' = None
    repeated_labels: bool = False
    polynomial: 'Polynomial | None' = None
    format_hint: str = ''
    partial_component: bool = False
    substitution: 'BackSubstitution | None' = None


_DIGITS = str.maketrans('０１２３４５６７８９＋－＊／．［］', '0123456789+-*/.[]')
_CONCLUSION = re.compile(r'^(?:∴|⇒|所以|故|因此|从而|由此(?:可得|得到)|可得|得到|可知|于是(?:可得)?)\s*[,，:：]?\s*')
_ANSWER = re.compile(
    r'^(?:(?:最终|最后|计算)?(?:答案|结果|结论)(?:为|是)?|答|解为|可?解得|解(?=\s*[:：])|计算得(?:到)?|求得|得|最后为)'
    r'\s*[:：]?\s*'
)


def clean(text: str, *, spec=None) -> tuple[str, bool]:
    from .orthogonal_answers import keep_product
    value = text.strip().translate(_DIGITS)
    value = keep_product(value, spec)
    # A lowercase transpose marker is accepted only on a stand-alone
    # numeric column answer. A parameter t, t-th power or product is not.
    if (spec and spec.get('mode') in ('solution','least-squares','eigenvector','nonzero-null')
            and re.fullmatch(r'(?:' + re.escape(spec['target']) + r'\s*=\s*)?[（(][0-9,.，+*/ \-]+[）)]\s*\^(?:t|\{t\})',value)):
        value = value[:value.rindex('^')] + '^T'
    value = _CONCLUSION.sub('', value, count=1)
    value, caption = _ANSWER.subn('', value, count=1)
    if value.endswith('。'):
        value = value[:-1].strip()
    value = presentation(value.replace('＝','='))
    return products(normalize(value)), bool(caption)


def _aliases(ex):
    # Only formulas that denote this precise target are interchangeable.
    if ex['kind'] == 'det':
        return {'detA', 'Det(A)', 'DetA', 'D', '行列式', '行列式的值'}
    if ex['kind'] == 'rank':
        return {'r(A)', 'R(A)', 'r', '秩', 'A的秩', '矩阵A的秩', 'Rank(A)'}
    if ex['kind'] == 'course':
        if ex['id'] in ('determinant-properties-01', 'linear-independence-01'):
            return {'det(A)', 'detA', '行列式'}
        if ex['id'] == 'linear-independence-03':
            return {'rank(A)', 'r(A)', 'R(A)', '秩', 'A的秩'}
    return set()


def _operation(value: str) -> str:
    # A row assignment is directional. Do not silently supply a missing multiplier.
    value = re.sub(r'\s+', '', value).replace('→', '->').upper()
    m = re.fullmatch(r'(R[1-6])(?:<-|:=|=)(R[1-6][+-](?:\d+(?:/\d+)?\*?)?R[1-6])', value)
    if m:
        return m[1] + '<-' + m[2]
    m = re.fullmatch(r'(R[1-6][+-](?:\d+(?:/\d+)?\*?)?R[1-6])->(R[1-6])', value)
    return m[2] + '<-' + m[1] if m else ''


def _numeric(value: str, limits: list[str]) -> bool:
    try:
        parse_value(value)
    except CalculationLimit as error:
        # A bare calculation has no '=' to reach the equality evaluator.
        # Retain this reason on the reading instead of re-running the parser.
        limits.append(str(error))
        return False
    except (ValueError, TypeError, ArithmeticError):
        return False
    return True


def read_steps(ex, steps):
    """Infer a label only at an answer position or a recognizable expansion."""
    from .course_exercises import SAMPLE_PREFIX
    from .math_input import collect_components, collect_rows, expand_notation
    from .process_coach import _expansion
    from .parameter_answers import parse_family, collect_family
    from .named_answers import collect_outputs
    from .characteristic import read as read_polynomial
    from .result_phrases import read_exercise
    from .orthogonal_answers import dot_expansion
    from .variant_reading import FormatIssue
    from .component_groups import Components
    from .back_substitution import read as read_substitution

    kind = ex['kind']
    goal = normalize(ex['goal'])
    aliases = _aliases(ex)
    spec = ex.get('_check')
    cleaned = [clean(s.removeprefix(SAMPLE_PREFIX) if kind == 'course' else s, spec=spec) for s in steps]
    lines, invalid = [], {}
    for i, (text, _) in enumerate(cleaned):
        try:
            lines.append(read_exercise(ex, text, final=i == len(steps)-1))
        except FormatIssue as error:
            invalid[i] = str(error)
            lines.append(text)
    grouped = collect_components(spec, lines) or collect_rows(ex, lines)
    families = collect_family(spec,lines)
    labels = collect_outputs(spec, lines)
    result = []
    for i, raw in enumerate(steps):
        original = raw.removeprefix(SAMPLE_PREFIX) if kind == 'course' else raw
        value, caption = lines[i], cleaned[i][1]
        if i in invalid:
            result.append(Reading(value, format_hint=invalid[i]))
            continue
        if assignment := read_substitution(spec, value):
            view = assignment.display(spec)
            result.append(Reading(view, target=True, display=view, substitution=assignment))
            continue
        if spec and spec.get('task') == 'characteristic_coefficients':
            carried = value.startswith('=')
            if not carried or not i or result[-1].target:
                poly = read_polynomial(spec, value.removeprefix('=').strip())
                if poly:
                    result.append(Reading(poly.expression, target=True, display=poly.expression,
                                          continuation=bool(carried and i), polynomial=poly))
                    continue
        if i in labels:
            outputs = labels[i]
            if outputs is None:
                result.append(Reading(value, repeated_labels=True))
                continue
            view = outputs.expression(spec)
            result.append(Reading(view or value, target=bool(view), display=view, outputs=outputs))
            continue
        if i in families and families[i] is None:
            result.append(Reading(value, anchor=True, component=True))
            continue
        if spec and (family := families.get(i) or parse_family(spec, value)):
            view = family.reading(spec)
            result.append(Reading(view, target=True, display=family.display(spec), family=family))
            continue
        if i and result[-1].family and value.startswith('='):
            # A representative value is not the entire parameterized expression.
            result.append(Reading(value))
            continue
        if i in grouped and grouped[i] is None:
            result.append(Reading(value, anchor=True, component=True))
            continue
        group = grouped.get(i)
        if isinstance(group, Components):
            if group.hint:
                result.append(Reading(value, format_hint=group.hint, partial_component=group.partial))
                continue
            value = group.expression
        else:
            value = group or expand_notation(spec, value)
        if kind == 'assumption':
            value = {'不一定': '不一定可逆', '不能': '不能推出可逆', '能': 'A一定可逆',
                     '不能推出': '不能推出可逆', '无法确定': '不能推出可逆'}.get(value, value)
            result.append(Reading(value, display=value if value != normalize(original) else ''))
            continue
        if kind == 'row' and (operation := _operation(value)):
            result.append(Reading(operation, display=operation if operation != normalize(original) else ''))
            continue

        value = re.sub(r'^(行列式(?:的值)?|(?:矩阵)?A的秩|秩)\s*(?:为|是|[:：])\s*', r'\1=', value)
        sides = [part.strip() for part in value.split('=')]
        continued = i+1 < len(steps) and lines[i+1].startswith('=')
        terminal = i+1 == len(steps)
        # A bare target followed by a continuation names the quantity. It
        # supplies no numeric evidence of its own.
        if len(sides) == 1 and continued and sides[0].replace(' ', '') in aliases | {goal}:
            result.append(Reading(goal, target=True, anchor=True))
            continue
        limits = []
        if len(sides) > 1:
            # d=det(A) and det(A)=det(A) are valid intermediate equalities.
            # Only reinterpret an alias paired with a computed value.
            for j in (0, -1):
                if (sides[j].replace(' ', '') in aliases
                        and any(_numeric(x, limits) for x in sides)):
                    sides[j] = goal
                    break
        direct = False
        continuation = False
        if len(sides) == 1 and (terminal or continued or caption) and _numeric(value, limits):
            sides = [goal, value]
            direct = True
        elif len(sides) > 1 and not sides[0] and (not i or result[-1].target):
            sides[0] = goal
            direct = True
            continuation = i > 0
        elif (1 < len(sides) <= 5 and (terminal or continued or caption)
                and (caption or (kind == 'det' and _expansion(sides[0], ex['matrices']['A']))
                     or dot_expansion(spec, sides[0]))
                and all(_numeric(part, limits) for part in sides)):
            sides.insert(0, goal)
            direct = True
        target = len(sides) > 1 and goal in (sides[0].replace(' ', ''), sides[-1].replace(' ', ''))
        if (kind == 'product' and target and len(ex['matrices']['A']) == 1
                and len(ex['matrices']['B'][0]) == 1):
            # A single entry can stand for the product only for (1,n) x (n,1).
            for j, part in enumerate(sides):
                try:
                    if parse_value(part).is_number:
                        sides[j] = '[[' + part + ']]'
                except (ValueError, TypeError, ArithmeticError, AttributeError):
                    continue
        row_result = (kind == 'row' and target and len(sides)==2 and (terminal or caption)
                      and _numeric(sides[1] if sides[0]==goal else sides[0], limits))
        if limits:
            result.append(Reading(value, format_hint=limits[0]))
            continue
        canonical = '='.join(sides)
        display = canonical if direct or canonical != '='.join(p.strip() for p in normalize(original).split('=')) else ''
        result.append(Reading(canonical, target=target, continuation=continuation,
                              row_result=row_result, display=display))
    return result


def row_matrix(ex):
    import sympy as sp
    a = sp.Matrix(ex['matrices']['A'])
    a[1, :] = a[1, :] + ex['factor'] * a[0, :]
    return a


def _chain_difference(left, right, position):
    """Locate a broken link using only the expressions the student wrote."""
    import sympy as sp
    from .engine import equal
    intro = f'原稿第 {position} 个等号'
    if isinstance(left, sp.MatrixBase) and isinstance(right, sp.MatrixBase):
        if left.shape != right.shape:
            return intro + f'两边的矩阵大小不同，左边是 {left.rows}×{left.cols}，右边是 {right.rows}×{right.cols}。'
        row, col = next((i, j) for i in range(left.rows) for j in range(left.cols)
                        if not equal(left[i, j], right[i, j]))
        intro += f'两边的第 {row+1} 行第 {col+1} 列不一致。'
        left, right = left[row, col], right[row, col]
    elif isinstance(left, sp.MatrixBase) or isinstance(right, sp.MatrixBase):
        return intro + '一边是数，另一边是矩阵。请确认是否写错了运算或括号。'
    if max(len(str(left)), len(str(right))) > 32:
        return intro + '左右的计算结果不同。请先分别计算这两项。'
    return intro + f'左边算得 {left}，右边算得 {right}。'


def _compare_result(ex, reading, original):
    """Check the endpoint and any written links without borrowing earlier steps."""
    from .course_exercises import _matches
    from .engine import equal
    import sympy as sp
    if reading.family:
        ok, _ = reading.family.verify(ex['_check'])
        return bool(ok), ''
    if reading.substitution:
        ok, _ = reading.substitution.verify(ex['_check'])
        return bool(ok), ''
    parts = reading.text.split('=')
    if not 2 <= len(parts) <= 6:
        return None, ''
    goal = normalize(ex['goal'])
    reverse = parts[-1].replace(' ', '') == goal
    if reverse:
        parts.reverse()
    if parts[0].replace(' ', '') != goal:
        return None, ''
    try:
        # Every other term must be a self-contained value. Never skip an
        # unsupported expression just because the last token looks plausible.
        spec = ex.get('_check')
        if spec and spec.get('task') in ('inner_product', 'projection_line', 'projection_plane', 'least_squares'):
            from .orthogonal_answers import checkpoint_value
            # Keep the endpoint numeric. Only earlier, explicitly written links
            # may refer to original vectors and matrices in this same question.
            endpoint = parse_value(parts[-1])
            givens = {name: sp.Matrix(rows) for name, rows in ex['matrices'].items()}
            written = [checkpoint_value(spec, term, givens) for term in parts[1:-1]] + [endpoint]
        else:
            written = [parse_value(term) for term in parts[1:]]
        value = written[-1]
        if ex['kind'] == 'course':
            ok = _matches(ex['_check'], value)
        elif ex['kind'] == 'row':
            ok = equal(row_matrix(ex), value)
        else:
            ctx = {k: sp.Matrix(v) for k, v in ex['matrices'].items()}
            ok = equal(parse_value(goal, ctx), value)
        if reverse:
            written.reverse()
        # A caption or implicit target adds an equality only in the canonical
        # reading. Number the signs actually visible in the student's work.
        signs = len(re.findall(r'(?<![!！<>＜＞=＝])[=＝](?![>＞=＝])', original))
        start = 1 if reverse else max(1, signs - len(written) + 2)
        for pos, (left, right) in enumerate(zip(written, written[1:]), start):
            if not equal(left, right):
                detail = _chain_difference(left, right, pos)
                endpoint = '开头' if reverse else '最后'
                verdict = '单独符合题意，但整行连等式不成立。' if ok else '也不符合题意。'
                return bool(ok), (detail + endpoint + '的结果' + verdict, pos if pos <= signs else None)
        return bool(ok), ''
    except (ValueError, ArithmeticError, TypeError, AttributeError, sp.matrices.exceptions.MatrixError):
        return None, ''


def compare_last(ex, diagnosis, readings):
    """Report a final value independently. Never clear a failed or unknown step."""
    first = diagnosis['first_issue']
    for i, (step, reading) in enumerate(zip(diagnosis['steps'], readings)):
        if step['status'] == 'uncertain' and step['channel'] == 'unverified':
            if hint := reading.format_hint or issue(reading.text):
                step['reason'] = hint
                step['format_issue'] = True
        if first is None or not reading.target:
            continue
        independent = i == len(readings) - 1 and first < i
        if not independent and not (step['status'] == 'incorrect' and reading.text.count('=') >= 2):
            continue
        ok, conflict = _compare_result(ex, reading, step['text'])
        if conflict:
            # Do not turn an internally contradictory line green even when its
            # endpoint in isolation happens to satisfy the task.
            detail, position = conflict
            step.update(reason=detail, chain_issue=True)
            if position is not None:
                step['chain_position'] = position
        elif independent and ok is not None:
            diagnosis['final_check'] = {'index': i, 'correct': ok}
    return diagnosis
