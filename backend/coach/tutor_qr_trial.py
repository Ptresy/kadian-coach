"""Verify a student's two QR factors without requiring their derivation."""

import re

from .qr_numbers import _LITERAL, matrix, normalize, verify
from .tutor_inputs import Task, _array, read_task
from .tutor_work import Work, tex


_DECLARATION = re.compile(r'([ABQR])\s*=\s*([^\[\]\n=,;。]{0,42})(' + _LITERAL.pattern + ')')
_COMMAND = r'(?:请|请帮我|帮我)?(?:核对|核验|检查|验算|检验|验证|看一下)(?:一下)?'
_SUBJECT = r'(?:(?:我的|我写的|这组|这个|这样的)?(?:QR(?:分解)?|分解|结果|答案))'
_ASK = r'(?:是否正确|正确吗|是否成立|成立吗|对不对|对吗|可以吗|行吗|有问题吗)'
_PREFIX = re.compile(rf'(?:(?:{_COMMAND}(?:{_SUBJECT})?|已知|给定|{_SUBJECT}))?')
_SUFFIX = re.compile(rf'(?:(?:这样|{_SUBJECT})?{_ASK}|这是正确的QR分解吗|{_COMMAND}(?:{_SUBJECT})?)?')
_SOURCES = {'given','qr','qr_q','qr_r','orthonormal','orthogonalize','check_qr'}
_TITLES = {
    'shape':'先核对矩阵的行列数', 'length':'先检查 Q 的列长', 'dot':'先检查 Q 的列内积',
    'lower':'先检查 R 的下三角部分', 'product':'乘积没有还原原矩阵',
}


def _unfence(question):
    # Never join neighbouring digits by stripping unmatched TeX delimiters.
    if re.search(r'(?:[0-9.]\s*\\[dt]?frac|[0-9.]\${1,2}[0-9.]|\t[ \t]*\t)',question):
        raise ValueError('ambiguous number or missing cell')
    value=re.sub(
        r'\\\((.+?)\\\)|\\\[(.+?)\\\]|\$\$([^$]+?)\$\$|\$([^$\n]+)\$',
        lambda m:' '+next(item for item in m.groups() if item)+' ',question,flags=re.S,
    )
    if '$' in value or re.search(r'(?<!\\)\\[\[\]()]',value):
        raise ValueError('mismatched formula delimiters')
    return value


def read_trial(question, previous):
    """Only the student's previous original matrix may supply a missing A or B."""
    if len(question)>800 or '@' in question:
        return None
    clean=normalize(_unfence(question))
    inputs={}

    def take(match):
        name=match[1]
        if name in inputs or (name in 'AB' and match[2].strip()):
            raise ValueError('duplicate or scaled source')
        inputs[name]=(match[2]+match[3]).strip()
        return '@'

    shell=_DECLARATION.sub(take,clean)
    if tuple(inputs) not in (
        ('A','Q','R'), ('A','R','Q'), ('B','Q','R'), ('B','R','Q'), ('Q','R'), ('R','Q')
    ):
        return None
    pieces=re.sub(r'\s+', '', shell).strip('。?!？！').split('@')
    parts=[part.strip(',;:：、') for part in pieces]
    if (not _PREFIX.fullmatch(parts[0]) or not _SUFFIX.fullmatch(parts[-1])
            or any(item not in ('','和','与','我的','我写的','我的QR分解') for item in parts[1:-1])):
        return None
    carried=len(inputs)==2
    if carried:
        if not previous:
            return None
        prior=read_task(previous[-1],previous[-4:-1])
        if not prior or prior.operation not in _SOURCES:
            return None
        label,a=prior.label,prior.a
    else:
        label=next(iter(inputs))
        a=_array(inputs[label])
    return Task('check_qr',a,label=label,carried=carried,qr_submission=(inputs['Q'],inputs['R']))


def check_trial(task):
    q0,r0=task.qr_submission
    q,r=matrix(q0,decimal=True),matrix(r0,decimal=True)
    report=verify(task.a,q,r,task.label)
    code=report.failure
    position={'shape':0,'length':1,'dot':1,'lower':2,'product':3,'':4}[code]
    stages=['pass']*position+(['issue']+['pending']*(3-position) if code else [])
    details=[]
    reason=report.reason
    if position:
        details.append(('行列数匹配，可以相乘。',rf'Q:{q.rows}\times {q.cols},\quad R:{r.rows}\times {r.cols}'))
    if position>1:
        details.append(('每列长度为 1，不同列内积为 0。',rf'Q^TQ=I_{q.cols}'))
    if position>2:
        details.append(('主对角线下方全为 0。',r'r_{ij}=0\quad(i>j)'))
    if not code:
        reason+='这里不要求 R 的对角元都为正。'
    elif code in ('length','dot','product') and '.' in q0+r0:
        reason+='小数按写出的值精确核对。若做过四舍五入，请换成根式或分数再试。'
    details.append((report.reason if code else '乘回去，还原了原矩阵。',report.formula))
    return Work('check_qr',_TITLES.get(code,'这组 QR 分解成立'),task.label+'='+tex(task.a),
                report.formula,reason,tuple(item[1] for item in details),
                details=tuple(details),issue=bool(code),
                qr_trial={'failure':code,'steps':stages,'q':q0,'r':r0,
                          'label':task.label,'entries':[[str(x) for x in row] for row in task.a.tolist()]})


_VERDICT = re.compile(
    r'^(?:结论[:：]?)?(?:你(?:给出|写|算|做|提交)?的|这组|这个)?(?:QR分解|分解|Q和R|Q、R|答案|结果)'
    r'(?:是|都|完全|确实|是完全|都是|都完全)?(不正确|不成立|有误|错误|错了|不对|错|正确|成立|对)'
    r'(?:的|了)?(?:[,，。!！]|$)'
)


def review_trial(reference, reply):
    """Only replace an explicit, contradictory verdict about the student's pair."""
    passed=reference['学生的QR分解']['通过']
    for phrase in re.split(r'[。！!\n]',reply):
        if re.search(r'[?？]|假设|如果|若|前提|除非|举例',phrase):
            continue
        verdict=_VERDICT.match(re.sub(r'[\s*$\\()`]','',phrase))
        if verdict and (verdict[1] in ('对','正确','成立'))!=passed:
            return ('云端结论与本站代回的结果不同。按你写的 Q 和 R 核对，'+reference['项目']+'。\n\n'
                    +r'\['+reference['结果']+r'\]'+reference['复核'])
    return None
