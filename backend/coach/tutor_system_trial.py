"""Validate a student's proposed point against a small linear system."""
import re

import sympy as sp

from .back_substitution import read as read_substitution
from .tutor_inputs import Task, _array, _equations, _scalar, read_task
from .tutor_work import Work, tex


_VAR = r'(?:x[1-4]|[xyzw])'
_CRITERION = r'唯一解|全部解|通解|特解|一组解|一个解|解'
_CHECK = r'(?:对吗|正确吗|是否正确|是对的吗|可以吗|成立吗|对不对)'
_QUESTION = re.compile(
    rf'(?:[,;；]?\s*)(?:(?:代回|这样|这一步|这步)?{_CHECK}|'
    r'(?:是否)?满足(?:这个|原|上面的?)?方程组吗?|'
    rf'(?:是否是|是不是|是否为|是)\s*(?:这个|该|原|上面的?)?(?:方程组)?(?:的)?'
    rf'(?P<claim>{_CRITERION})吗?|吗)\s*$'
)
_INTRO = re.compile(
    r'^(?:那么|那)?(?:请问|请|帮我)?(?P<verify>核对|验算|检验|验证|检查|判断)?(?:一下)?\s*'
    r'(?:我先算出|我先算|我算出来的|我算出的?|我得到的|我解得|我算得|我算的|我算|我的|我写的|我得到|它的|我(?=先|代入|取|令|消元|回代))?\s*'
    rf'(?P<claim>{_CRITERION})?(?:是|为)?\s*[:：]?\s*'
)
_QUERY = re.compile(r'对吗|正确|对的|可以吗|成立吗|对不对|是否|吗|核对|验算|检验|验证|检查|判断')
_JOIN = re.compile(r'[,;；\n]\s*')
_ORDER = re.compile(r'^\(\s*(' + _VAR + r'(?:\s*,\s*'+_VAR+r'){1,3})\s*\)\s*=\s*')
_NAMED = re.compile(rf'^\s*({_VAR})\s*=\s*(.+)$')


def _point(body, names):
    names = tuple(name.replace('_','') for name in names)
    text = re.sub(r'x_\{([1-4])\}|x_([1-4])', lambda m:'x'+(m[1] or m[2]),body)
    explicit = _ORDER.match(text)
    order = names
    if explicit:
        order = tuple(re.split(r'\s*,\s*',explicit[1]))
        if set(order)!=set(names) or len(order)!=len(names):
            return None
        text = text[explicit.end():]
    elif len(names)>1:
        text = re.sub(r'^x\s*=\s*(?=[(\[])','',text)
    if text.startswith(('(','[')):
        transpose = text.endswith('.T')
        if transpose:
            text = text[:-2].strip()
        if not ((text.startswith('(') and text.endswith(')')) or (text.startswith('[') and text.endswith(']'))):
            return None
        column = _array(text)
        if 1 not in column.shape or len(column)!=len(order):
            return None
        if (transpose and column.rows>1) or (not transpose and column.cols>1 and re.match(r'\[\s*\[',text)):
            return None
        mapping = dict(zip(order,column))
        return tuple(mapping[name] for name in names), ()
    if explicit:
        return None
    text = re.sub(rf'(取|令|得|则)\s+(?={_VAR}\s*=)', r'\1', text)
    parts = re.split(rf'[,;；\n]\s*|[ \t]+(?={_VAR}\s*=)',text)
    if len(parts)>len(names):
        return None
    mapping = {}
    for part in parts:
        match = _NAMED.fullmatch(re.sub('^(?:取|令|得|则)\\s*','',part.strip()))
        if not match or match[1] not in names or match[1] in mapping:
            return None
        mapping[match[1]] = _scalar(match[2].strip())
    # Only named coordinates can be partial. A short tuple is ambiguous.
    positions = tuple(i for i,name in enumerate(names) if name in mapping)
    return tuple(mapping[names[i]] for i in positions), (positions if len(positions)<len(names) else ())


def _spec(task):
    return {'mode':'solution', 'target':'x',
            'matrices':{'A':task.a.tolist(),'b':task.b.tolist()}}


def _candidate(original, text, *, carried):
    head = _INTRO.match(text)
    rest = text[head.end():]
    tail = _QUESTION.search(rest)
    if not tail and not head['verify']:
        return None
    if tail and tail[0].strip(' ,;；')=='吗' and not head['claim']:
        return None
    if tail and head['claim'] and tail['claim'] and head['claim']!=tail['claim']:
        return None
    claim = head['claim'] or (tail and tail['claim']) or '解'
    body = (rest[:tail.start()] if tail else rest).rstrip()
    # The question must use the same coordinate convention as the original
    # system. Never transfer a candidate from a differently named problem.
    normalized = re.sub(r'x_\{([1-4])\}|x_([1-4])',lambda m:'x'+(m[1] or m[2]),body)
    if (set(re.findall(_VAR,normalized)) == {n.replace('_','') for n in original.names}
            and (work := read_substitution(_spec(original),normalized)) and not work.unique):
        return Task('check_system',original.a,original.b,original.names,carried=carried,
                    trial=tuple(work.point),system_claim=claim,substitution=work)
    point = _point(body,original.names)
    if not point:
        return None
    values, positions = point
    if positions:
        if head['claim'] or (tail and tail['claim']) or original.a.rows<2:
            return None
        return Task('partial_system',original.a,original.b,original.names,carried=carried,
                    trial=values,positions=positions)
    return Task('check_system',original.a,original.b,original.names,carried=carried,
                trial=values,system_claim=claim)


def read_system_trial(text, previous):
    if not text or len(text)>800 or not _QUERY.search(text):
        return None
    text = text.rstrip('。?？!！').strip()
    # The original must itself be complete. Prefer explicitly introduced
    # trials; never silently take another bare equation as a student's answer.
    boundaries = list(_JOIN.finditer(text))
    if len(boundaries)>32:
        return None
    for match in boundaries:
        prefix, rest = text[:match.start()].strip(), text[match.end():].strip()
        introduced = re.match(r'请|帮我|我|它|解|取|令|核对|验算|检验|验证|检查|判断|\(',rest)
        separated = match[0][0] in ';；\n' and re.match(rf'{_VAR}\s*=',rest)
        if not 2<=prefix.count('=')<=4 or not (introduced or separated):
            continue
        try:
            if re.search(r'A\s*=',prefix):
                from .tutor_fit_inputs import read_fit
                original = read_fit(prefix,())
                if not original or original.operation!='fit_data':
                    continue
            else:
                original = _equations(prefix)
            if original and (proposal:=_candidate(original,rest,carried=False)):
                return proposal
        except (ValueError, ArithmeticError):
            continue
    if not previous:
        return None
    prior = read_task(previous[-1],previous[-4:-1])
    if prior and prior.operation in ('system','check_system','partial_system','fit_data'):
        return _candidate(prior,text,carried=True)
    return None


def _term(n):
    return '('+tex(n)+')' if n<0 else tex(n)


def _inline_summary(task, fits):
    draft = task.substitution
    rows = []
    variables = [sp.Symbol(s) for s in task.names]
    for group in draft.equalities:
        expressions = [sum(coef*x for coef,x in zip(term.entries,variables))+term.entries[-1]
                       for term in group]
        values = [sum(coef*x for coef,x in zip(term.entries,draft.point))+term.entries[-1]
                  for term in group]
        result = tex(values[0])
        for a,b in zip(values,values[1:]):
            result += ('=' if a==b else r'\ne ') + tex(b)
        rows.append({'formula':'='.join(map(tex,expressions)), 'calculation':result,
                     'equal':len(set(values))==1})
    if message := draft.mismatch():
        return {'state':'equality','rows':rows}, message
    if fits and (i := draft.unsupported_deduction(_spec(task))):
        return {'state':'deduction','rows':rows,'index':i}, (
            f'第 {i} 个式子还需另选条件，不能从前面直接推出。请写清楚哪个量是自己选的。')
    return {'state':'consistent','rows':rows}, '你写出的等号逐个代入都成立。'


def verify_system(task):
    a, b = task.a, task.b
    candidate = sp.Matrix(task.trial)
    lhs = a*candidate
    matches = [bool(left==right) for left,right in zip(lhs,b)]
    details = []
    for i, ok in enumerate(matches):
        terms = '+'.join(_term(c)+r'\cdot '+_term(x) for c,x in zip(a.row(i),candidate) if c) or '0'
        formula = terms+'='+tex(lhs[i])
        if not ok:
            formula += r'\ne '+tex(b[i])
        caption = f'第 {i+1} 式移项合并后，左边算得 {lhs[i]}，右边是 {b[i]}。' + ('相等。' if ok else '不相等。')
        details.append((caption,formula))
    values = r',\quad '.join(name+'='+tex(value) for name,value in zip(task.names,candidate))
    source = 'A='+tex(a)+r',\quad b='+tex(b)+r',\quad ('+','.join(task.names)+')'
    unique = None
    claim = task.system_claim
    if not all(matches):
        i = matches.index(False)
        title = f'先检查第 {i+1} 个方程'
        reason = f'整理成 Ax=b 后，第 {i+1} 行左边算得 {lhs[i]}，右边是 {b[i]}。这组值不满足原方程组。'
        answer = rf'(Ax)_{{{i+1}}}='+tex(lhs[i])+r'\ne '+tex(b[i])+rf'=b_{{{i+1}}}'
        issue = True
    else:
        rank = a.rank()
        unique = rank==a.cols
        issue = not unique and claim in ('唯一解','通解','全部解')
        title = '这组值是唯一解' if unique else ('满足方程，另有其他解' if issue else '这是一组解')
        reason = f'{a.rows} 个方程逐行代回都成立。'
        if unique:
            reason += '系数矩阵每列都有主元，解唯一。'
        else:
            reason += f'还有 {a.cols-rank} 个自由变量，方程组有无穷多解。'
            reason += f'这组值不能写成{claim}。' if issue else '这里核对的是一组特解。'
        answer = r'Ax=b,\quad \operatorname{rank}(A)='+str(rank)
    evidence = {'values':values,'matches':matches,'unique':unique,'claim':claim}
    if task.substitution:
        inline, message = _inline_summary(task,all(matches))
        evidence['inline'] = inline
        if inline['state']!='consistent':
            issue = True
            if all(matches):
                title = '数值满足原题，回代有误' if inline['state']=='equality' else '数值满足原题，推论缺条件'
            else:
                title = '回代和原方程都要检查'
        reason = message + reason
    return Work('check_system',title,source,answer,reason,tuple(f for _,f in details),
                issue=issue,details=tuple(details),
                equation_trial=evidence)


def review_system(reference, reply):
    evidence = reference['方程组代回']
    passed = all(evidence['逐行成立'])
    unique = evidence['唯一']
    for sentence in re.split(r'[。\n！!]',reply):
        if re.search('若|如果|假设|举例|除非|前提|假如|是否|吗|[?？]',sentence):
            continue
        part = re.sub(r'[\s*$`]','',sentence)
        # A claim about the point is distinct from a claim about uniqueness.
        # Only intercept an unambiguous, complete verdict.
        statement = re.split(r'[,，:：;；]',part,1)[0].rstrip('.')
        subject = r'(?:你(?:给出|算出|写)?的|这组)(?:解|数值|结果|值|答案)(?:是)?'
        valid = r'(?:完全)?(?:正确|成立|满足(?:原方程组|所有方程))的?'
        invalid = r'(?:不成立|错误|不正确|不满足(?:原方程组|所有方程)|错了)的?'
        unique_assertion = r'(?:这就?是|(?:该|原|这个)?方程组有|你给出的是)唯一解'
        infinite_assertion = r'(?:(?:该|原|这个)?方程组有|这是)无穷多解|这不是唯一解'
        inline = evidence.get('回代核对',{})
        bad_step = inline.get('state') in ('equality','deduction')
        correct_claim = (not bad_step) and (unique or evidence['核对目标'] not in ('唯一解','通解','全部解'))
        if passed:
            conflict = (re.fullmatch(r'(?:原|该|这个)?方程组(?:是)?无解',statement)
                        or re.fullmatch(infinite_assertion if unique else unique_assertion,statement)
                        or (correct_claim and re.fullmatch(subject+invalid,statement)))
        else:
            conflict = re.fullmatch(subject+valid,statement)
        if passed and re.fullmatch(r'(?:这组|你给出的)(?:数值|值)不满足(?:原方程组|所有方程)',statement):
            conflict = True
        if bad_step:
            conflict = conflict or re.fullmatch(
                r'(?:你(?:给出|写|列出)?的|这段|这次|以上|上述|整个)?(?:推导|解题过程|回代(?:过程)?|解法|推理|每一步|所有步骤|步骤和答案)'
                r'(?:也|都|是|全部|完全|均){0,3}(?:成立|正确|没有问题|没有错误|没问题|没错)的?',statement)
        if conflict:
            return ('云端结论与逐行代回的结果不同。'+reference['项目']+'。\n\n'
                    +r'\['+evidence['代入值']+r'\]'+'\n'+reference['复核']+'\n'
                    +r'\['+reference['结果']+r'\]')
    return None
