"""Opt-in document excerpts for AI chat: deterministic, owner-scoped and previewable."""
import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

from coach import cloud_review
from coach.app import create_app
from coach.document_retrieval import search

PATH = '/api/ai-chat'
ANSWER = '根据课程资料，方阵可逆的前提要核对行列式是否非零。'


def lesson_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=300)
    page = writer.add_blank_page(width=400, height=300)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                             NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    content = DecodedStreamObject()
    content.set_data(b'BT /F1 12 Tf 20 250 Td (A square matrix is invertible if and only if its determinant is nonzero.) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(content)
    raw = io.BytesIO()
    writer.write(raw)
    return raw.getvalue()


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW', '1')
    monkeypatch.setenv('UNIPORT_API_KEY', 'mocked-transport-only')
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT', '40')
    monkeypatch.setenv('KADIAN_REVIEW_MODEL', 'deepseek-v4-flash')
    calls = []
    original = httpx.Client.send

    def send(self, request, *args, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, *args, **kwargs)
        calls.append(request)
        return httpx.Response(200, json={'choices': [{'message': {'content': ANSWER}}]})

    monkeypatch.setattr(httpx.Client, 'send', send)
    with TestClient(create_app(tmp_path, testing=True)) as api:
        def guest(name='测试同学'):
            return {'Authorization': 'Bearer ' + api.post('/api/auth/guest', json={'name': name}).json()['token']}
        api.headers.update(guest())
        yield api, calls, guest


def test_search_ranks_relevant_page_and_limits_excerpt():
    pages = [
        {'page': 1, 'text': 'Introduction to vectors and matrices.'},
        {'page': 2, 'text': '矩阵可逆的充要条件是行列式不等于零。矩阵可逆时才有逆矩阵。'},
        {'page': 3, 'text': '特征值与特征向量的定义。'},
    ]
    sources = search(pages, '根据我的课件，矩阵可逆的充要条件是什么？', '线性代数讲义.pdf')
    assert len(sources) == 1
    assert sources[0]['name'] == '线性代数讲义.pdf'
    assert sources[0]['page'] == 2
    assert '矩阵可逆' in sources[0]['excerpt']
    assert len(sources[0]['excerpt']) <= 420
    assert search(pages, '这个课件里有什么？', 'x.pdf') == []


def test_preview_and_chat_send_owned_document_excerpts(chat):
    api, calls, guest = chat
    uploaded = api.post('/api/documents', files={
        'file': ('lesson.pdf', lesson_pdf(), 'application/pdf')}).json()
    assert uploaded['pages'] == 2
    question = 'When is a matrix invertible according to my lesson?'
    preview = api.post(PATH + '/document-preview', json={'question': question, 'document_id': uploaded['id']})
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body['document'] == {'id': uploaded['id'], 'name': 'lesson.pdf'}
    assert body['sources'] and body['sources'][0]['page'] == 2
    assert 'invertible' in body['sources'][0]['excerpt']

    answer = api.post(PATH, json={'question': question, 'document_id': uploaded['id'], 'consent': True})
    assert answer.status_code == 200, answer.text
    assert answer.json()['sources'] == body['sources']
    material = json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
    assert material['课程资料'] == [
        {'文件名': 'lesson.pdf', '页码': 2, '摘录': body['sources'][0]['excerpt']}]
    assert api.get(PATH).json()['remaining'] == 5

    other = guest('乙')
    assert api.post(PATH + '/document-preview', headers=other, json={
        'question': question, 'document_id': uploaded['id']}).status_code == 404
    assert api.post(PATH, headers=other, json={
        'question': question, 'document_id': uploaded['id'], 'consent': True}).status_code == 404
    assert len(calls) == 1


def test_no_match_and_bad_document_do_not_leak_training_text(chat):
    api, calls, guest = chat
    uploaded = api.post('/api/documents', files={
        'file': ('lesson.pdf', lesson_pdf(), 'application/pdf')}).json()
    answer = api.post(PATH, json={
        'question': 'zzqqxxyywwvv', 'document_id': uploaded['id'], 'consent': True})
    assert answer.status_code == 200 and answer.json()['sources'] == []
    material = json.loads(json.loads(calls[-1].content)['messages'][-1]['content'])
    assert '课程资料' not in material
    before = len(calls)
    missing = api.post(PATH, json={
        'question': 'when is a matrix invertible?', 'document_id': '0' * 32, 'consent': True})
    assert missing.status_code == 404 and len(calls) == before
    assert api.get(PATH).json()['remaining'] == 5
