"""A compressed bundle is interchangeable with its source, never with API content."""
import gzip

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import Mount

from coach import app
from coach.web_assets import WebFiles

ASSET = 'index-KpHF0_-7'
JS = f'/assets/{ASSET}.js'
RAW = ('document.title = "卡点教练";\n' * 160).encode()
ZIP = gzip.compress(RAW,mtime=0)


def dist(path):
    target = path/'frontend/dist'
    assets = target/'assets'
    assets.mkdir(parents=True)
    (target/'index.html').write_bytes(b'<h1>Test</h1>')
    for kind in ('js','css'):
        (assets/f'{ASSET}.{kind}').write_bytes(RAW)
        (assets/f'webzip-{ASSET}-{kind}.gz').write_bytes(ZIP)
    return target


@pytest.fixture
def ui(tmp_path):
    server = Starlette(routes=[Mount('/',app=WebFiles(directory=dist(tmp_path),html=True))])
    with TestClient(server) as client:
        yield client,tmp_path/'frontend/dist/assets'


@pytest.mark.parametrize('preference,compress', [
    ('gzip',True), ('br, GZip ; Q = 1.0',True), ('br, gzip;q=0.6',True),
    ('identity, gzip',True), ('identity;q=0.9, gzip;q=0.2',False),
    ('gzip;q=0.001,identity;q=0',True), ('*',True), ('*;q=0,gzip;q=1',True),
    ('gzip;q=0,*',False), ('*;q=0, identity;q=0.5',False), ('gzip;q=0.000',False),
    ('gzip;q=2',False), ('gzip;q=0.0001,*',False), ('zstd,br',False),
    ('nogzip',False), ('identity',False), ('',False),
])
def test_encoding_preference_and_validators(ui,preference,compress):
    c,_ = ui
    opts = {'accept-encoding':preference}
    response = c.get(JS,headers=opts)
    assert response.status_code==200 and response.content==RAW
    h = response.headers
    assert h.get('content-encoding')==('gzip' if compress else None)
    assert 'javascript' in h['content-type'] and int(h['content-length'])==len(ZIP if compress else RAW)
    assert h['vary']=='Accept-Encoding' and 'immutable' in h['cache-control']
    head = c.head(JS,headers=opts)
    assert not head.content and head.status_code==200
    for key in ('content-encoding','etag','content-length','content-type','vary','cache-control'):
        assert head.headers.get(key)==h.get(key)
    cached = c.get(JS,headers={**opts,'if-none-match':h['etag']})
    assert cached.status_code==304 and not cached.content
    assert cached.headers['etag']==h['etag'] and cached.headers['vary']=='Accept-Encoding'
    assert 'immutable' in cached.headers['cache-control']
    other = c.get(JS,headers={'accept-encoding':'identity' if compress else 'gzip','if-none-match':h['etag']})
    assert other.status_code==200 and other.content==RAW and other.headers['etag']!=h['etag']


def test_wire_bytes_ranges_and_prohibited_encodings(ui):
    c,_ = ui
    with c.stream('GET',JS,headers={'accept-encoding':'gzip'}) as response:
        assert b''.join(response.iter_raw())==ZIP
    response = c.get(JS,headers={'accept-encoding':'gzip','Range':'bytes=10-19'})
    assert response.status_code==206 and response.content==RAW[10:20]
    assert 'content-encoding' not in response.headers
    assert response.headers['content-range']==f'bytes 10-19/{len(RAW)}'
    assert c.get(JS,headers={'accept-encoding':'*;q=0'}).status_code==406
    assert c.get(JS,headers=[('Accept-Encoding','*'),('Accept-Encoding','gzip;q=0')]).content==RAW
    assert c.post(JS).status_code==405
    assert c.get(JS.replace('index-','missing-')).status_code==404
    c.headers.pop('accept-encoding',None)
    assert not c.get(JS).headers.get('content-encoding')


@pytest.mark.parametrize('problem',['stale','bad','truncated','extra','crc','smaller','missing','source','link'])
def test_never_serve_wrong_bytes_when_either_file_changes(ui,problem):
    c,folder = ui
    source = folder/f'{ASSET}.js'
    sidecar = folder/f'webzip-{ASSET}-js.gz'
    opts = {'accept-encoding':'gzip'}
    assert c.get(JS,headers=opts).headers['content-encoding']=='gzip'
    if problem=='source':
        source.unlink()
        assert c.get(JS,headers=opts).status_code==404
        return
    if problem=='missing':
        sidecar.unlink()
    elif problem=='link':
        # The sidecar must be resolved under the same static root as the script.
        sidecar.unlink()
        target = folder.parent.parent/'outside.gz'
        target.write_bytes(ZIP)
        try:
            sidecar.symlink_to(target)
        except OSError:
            # Windows without symlink privileges still exercises a missing file.
            assert not sidecar.exists()
    elif problem=='stale':
        source.write_bytes(b'!'+RAW[1:])
    else:
        sidecar.write_bytes({'bad':b'bad', 'truncated':ZIP[:-4], 'extra':gzip.compress(RAW+b'x'),
                             'crc':ZIP[:-1]+b'X', 'smaller':gzip.compress(RAW[:12])}[problem])
    response = c.get(JS,headers=opts)
    assert response.status_code==200 and response.content==source.read_bytes()
    assert 'content-encoding' not in response.headers and 'Accept-Encoding' in response.headers['vary']
    assert c.get(JS,headers={'accept-encoding':'gzip,identity;q=0'}).status_code==406


def test_only_vite_bundles_not_html_api_or_personal_data(tmp_path,monkeypatch):
    web = dist(tmp_path)
    monkeypatch.setattr(app,'ROOT',tmp_path)
    (web/'assets/plain.js').write_bytes(RAW)
    (web/'assets/webzip-plain-js.gz').write_bytes(ZIP)
    opts = {'Accept-Encoding':'gzip','Origin':'https://appassets.androidplatform.net'}
    with TestClient(app.create_app(tmp_path/'data',testing=True)) as c:
        sheet = c.get(JS.removesuffix('js')+'css',headers=opts)
        assert sheet.headers['content-encoding']=='gzip' and sheet.content==RAW
        assert sheet.headers['content-type'].startswith('text/css')
        assert {'origin','accept-encoding'} <= set(sheet.headers['vary'].lower().replace(' ','').split(','))
        for path,cache in [('/','no-cache'),('/index.html','no-cache'),('/assets/plain.js',None),
                           ('/api/health','no-store'),('/api/exercises','no-store')]:
            result = c.get(path,headers=opts)
            assert result.status_code==200 and 'content-encoding' not in result.headers
            assert result.headers.get('cache-control')==cache
        guest = c.post('/api/auth/guest',json={},headers=opts)
        assert guest.is_success and guest.headers['cache-control']=='no-store'
        assert 'content-encoding' not in guest.headers
