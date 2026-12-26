"""Tutor matrix choices and short, strictly bounded user-question chains."""

import pytest
from fastapi.testclient import TestClient

from coach import cloud_review
from coach.app import create_app
from coach.tutor_math import calculation, read_task
from coach.tutor_walkthrough import walkthrough

SQUARE = 'B=[2 1;1 2]'
QUERY = '那它的行列式呢？'
URL = '/api/ai-chat/check'


@pytest.mark.parametrize(
    'raw,shape',
    [
        ('[2 1;1 2]', (2, 2)),
        ('矩阵 B=[2 1;1 2]', (2, 2)),
        ('已知矩阵 A=[[2,1],[1,2]]。', (2, 2)),
        ('给定 A=［１ ２ ３；４ ５ ６］', (2, 3)),
        ('A=[1/2 0 2\n0 1 3]', (2, 3)),
        ('[0;1;2]', (3, 1)),
        ('(1 0;0 1)', (2, 2)),
        (r'\(\begin{bmatrix}1&2\\3&4\end{bmatrix}\)', (2, 2)),
        (r'$$\left[\begin{matrix}2&1\\1&2\end{matrix}\right]$$', (2, 2)),
        (r'\begin{pmatrix}\frac{1}{2}&1\\1&\frac{1}{2}\end{pmatrix}', (2, 2)),
    ],
)
def test_matrix_without_goal_is_shown_without_an_answer(raw, shape):
    given = walkthrough(raw)
    assert given['kind'] == 'matrix' and (given['rows'], given['columns']) == shape
    assert 'answer' not in given and calculation(raw) is None
    assert given['label'] == read_task(raw).label
    assert given['entries'] == [[str(cell) for cell in row] for row in read_task(raw).a.tolist()]
    assert '秩' in given['actions'] and '零空间' in given['actions']
    assert ('逆矩阵' in given['actions']) == (shape[0] == shape[1])
    assert ('行列式' in given['actions']) == (shape[0] == shape[1])
    for item in given['actions']:
        q = raw + '，求' + item
        assert read_task(q).a == read_task(raw).a
        result = walkthrough(q)
        assert result['kind'] == 'math' and result['source'] == given['source'], (item, result)


@pytest.mark.parametrize(
    'raw',
    [
        '给个提示，[1 2;3 4]',
        '求秩 [2 1;0]',
        '[1 2;3 4] 的逆还是行列式',
        'A=[1 2;3 4]，B=[2 3;4 5]',
        '[1 2;3 4] + [1 2;3 4] 的逆',
        'a=[1 2;3 4]',
        '[x 2;3 4]',
        '若 [2 1;1 2] 是正定的',
        'A=[1;2]x=1',
        '[1,2;3,4] 还差一个条件',
        '[1 2;3 4] 为奇异矩阵',
    ],
)
def test_never_convert_unparsed_conditions_or_malformed_entries_to_a_menu(raw):
    assert walkthrough(raw) == {'kind': 'unsupported'}


def test_three_followups_keep_one_original_and_label():
    trail = [SQUARE, '那它的秩呢？', '继续求原矩阵的特征值', '再求 B 的逆']
    result = walkthrough(QUERY, trail)
    assert result['kind'] == 'math' and result['carried']
    assert result['answer'] == '3' and result['source'].startswith('B=')
    work = calculation('那 B 的迹呢', trail)
    assert work.answer == '4' and work.source in work.note()['detail']
    assert calculation('那 A 的迹呢', trail) is None
    assert calculation('B 的逆的迹呢', trail) is None
    assert calculation('那它的迹呢', trail + ['继续求秩']) is None
    assert calculation('那它的迹呢', ['[4 3;1 2]', '那它的秩呢', SQUARE]).answer == '4'
    assert calculation('那它的秩呢', ['B=[1 2;2 4]，求逆矩阵']).answer == '1'


@pytest.mark.parametrize(
    'breakpoint',
    [
        '再解释一下',
        '给我举个例子',
        '什么是线性空间',
        '如果它有逆',
        '换道题',
        '给个提示，求它的逆',
        'A=[a 1;1 b] 的逆',
        '求 [1 2;1] 的迹',
        'x+y=3，x-y=1',
        'A=[1 2;3 4]，B=[2 0;0 2]，求 AB',
        'A=[1 0;0 1]，再求A的逆与秩',
    ],
)
def test_stop_at_topic_changes_and_ambiguous_references(breakpoint):
    assert calculation(QUERY, [SQUARE, breakpoint]) is None
    assert walkthrough(QUERY, [SQUARE, breakpoint]) == {'kind': 'unsupported'}


def test_scoped_site_requests_accept_old_and_bounded_new_history_without_charging(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('menu or site check contacted provider')

    monkeypatch.setattr(cloud_review, '_completion', forbidden)
    monkeypatch.setattr(cloud_review, '_reserve', forbidden)
    with TestClient(create_app(tmp_path, testing=True)) as site:
        site.headers['Authorization'] = 'Bearer ' + site.post('/api/auth/guest', json={}).json()['token']
        before = site.get('/api/progress').json()
        quota = site.get('/api/ai-chat').json()
        assert site.post(URL, json={'question': SQUARE}).json()['kind'] == 'matrix'
        for older in [SQUARE, [SQUARE], [SQUARE, '那它的秩呢？', '那 B 的特征值呢？']]:
            r = site.post(URL, json={'question': QUERY, 'previous': older})
            assert r.status_code == 200 and r.json()['answer'] == '3'
        for invalid in [[], [SQUARE] * 5, [SQUARE, ' '], [SQUARE, 'x' * 801], [{'answer': SQUARE}]]:
            assert site.post(URL, json={'question': QUERY, 'previous': invalid}).status_code == 422
        assert (
            site.post(
                URL, json={'context': {'exercise_id': 'det-01', 'steps': ['5']}, 'previous': [SQUARE]}
            ).status_code
            == 422
        )
        assert site.get('/api/progress').json() == before and site.get('/api/ai-chat').json() == quota
