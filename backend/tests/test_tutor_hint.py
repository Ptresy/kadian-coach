"""Hints point at one operation and never serialize a reference answer."""

from collections import Counter
import json
import re

import pytest

from coach.curriculum import EXERCISES, get_exercise
from coach.tutor_hint import exercise_hint, free_hint

SYS='x+y=3，2x+3y=8'
FAMILY='x+y=3，2x+2y=6'


def check_shape(out):
    assert set(out)=={'kind','title','action','prompt','line'}
    assert out['kind']=='hint' and 0<=out['line']<=30
    assert 1<=len(out['title'])<=32 and 6<=len(out['action'])<=100 and out['prompt'].endswith('？')
    view=json.dumps(out,ensure_ascii=False)
    assert not re.search(r'(?:[xyz]|解|结果)\s*[=＝]\s*-?\d|正确答案|答案是|\\begin|_check|sample_steps|\\frac',view)


@pytest.mark.parametrize('exercise',EXERCISES,ids=lambda ex:ex['id'])
def test_every_exercise_can_be_started_and_a_failed_draft_located(exercise):
    start=exercise_hint(exercise,[])
    check_shape(start)
    assert start['line']==0
    draft=exercise['sample_steps']
    out=exercise_hint(exercise,draft)
    check_shape(out)
    assert 0<out['line']<=len(draft)
    for steps in [['尚未列出等式'],draft[:1]]:
        check_shape(exercise_hint(exercise,steps))


def test_related_course_tasks_get_distinct_nudges_and_ignore_answer_key():
    items=[get_exercise('determinant-properties-0'+str(i)) for i in range(1,5)]
    titles=Counter()
    for ex in items:
        before=exercise_hint(ex,[])
        titles[before['title']]+=1
        ex['_check']['value']='DO_NOT_SERIALIZE'
        ex['sample_steps']=['DO_NOT_SERIALIZE']
        assert exercise_hint(ex,[])==before
    assert len(titles)==4
    assert '交换' in exercise_hint(items[1],[])['action']
    assert '每一行' in exercise_hint(items[2],[])['action']


@pytest.mark.parametrize('ex,draft,tag,line',[
    ('det-01',['1=1','1=2','5'],'回看',2),
    ('det-01',['det(A)=5'],'自检',0),
    ('det-01',['我还在想'],'写法',1),
    ('linear-systems-02',['取 x_3=0'],'取值',0),
    ('linear-systems-01',['x+y=3'],'等式',0),
])
def test_do_not_claim_an_omission_is_an_error_or_disclose_the_last_line(ex,draft,tag,line):
    out=exercise_hint(get_exercise(ex),draft)
    check_shape(out)
    assert tag in out['title'] and out['line']==line
    assert '末行' not in str(out) and '结果正确' not in str(out)


@pytest.mark.parametrize('q,previous,fragment',[
    ('求 [0 0;0 0] 的秩',[],'非零行'),
    ('求 [1 2;3 4] 的零空间',[],'有没有'),
    ('A=[1 2;3 4]，B=[1 2 3]，求AB',[],'维度'),
    (SYS,[],'消一个未知数'),
    ('只给我提示，'+SYS,[],'消一个未知数'),
    ('我算 x=1 对吗？',[SYS],'第 1 式'),
    ('我算 y=1，这步对吗？',[SYS],'第 1、2 式'),
    ('x=1，y=2 是唯一解吗？',[FAMILY],'范围'),
    ('x=2，y=1 对吗？',[SYS],'第 2 式'),
    ('x=1 对吗？',['x+y=1，x+y=2'],'先不代入'),
    ('x=2 可以吗？',[FAMILY],'沿用'),
    (SYS+'，我算 x=1 对吗？',[],'沿用'),
    ('求 [1 2;3 4] 的行列式',[],'对角线'),
    ('求 [1 2;3 4] 的逆矩阵，只给下一步',[],'单位矩阵'),
    ('B=[1 1;1 -1]，求 QR 分解',[],'投影'),
    ('展开步骤',['B=[1 1;1 -1]，求 QR 分解'],'投影'),
    ('A=[1 1;2 3]，b=(3,8)，求Ax=b',[],'消一个未知数'),
    ('A=[1 0;1 1;1 2]，b=(1,2,4)，求最小二乘解',[],'残差'),
    ('B=[7 0;5 4],λ=7,v=(3,5) 对吗',[],'候选'),
    ('求 [1 1 0;0 2 1;0 0 3] 的特征多项式',[],'约定'),
    ('求 [2 1;1 2] 的相似对角化',[],'特征向量'),
    ('u=(3,2)，v=(1,−1)，求u在v上的投影',[],'垂直'),
])
def test_hint_uses_only_explicit_student_data(q,previous,fragment):
    h=free_hint(q,previous)
    check_shape(h)
    assert fragment in str(h) and h['line']==0


@pytest.mark.parametrize('q,trail',[
    ('x=1 对吗？',[]), ('x=1 对吗？',[SYS,'改讲极限']),
    ('学生隐私内容',[]), ('求 [1 2;3 4] 的逆矩阵，再告诉我答案',[]),
    ('A=[1 2;3 4]',[]), ('只给提示，先假设 x=1',['x=1,y=1']),
])
def test_no_invented_work(q,trail):
    assert free_hint(q,trail)=={'kind':'unsupported'}


def test_avoid_nonexistent_pivot_and_keep_arithmetic_local():
    assert '找第一个主元' not in str(exercise_hint(get_exercise('rank-02'),[]))
    assert '复算等号' in exercise_hint(get_exercise('det-01'), ['1=2'])['action']
    assert '连接' in exercise_hint(get_exercise('det-01'), ['det(A)=2*4+3*1'])['action']
