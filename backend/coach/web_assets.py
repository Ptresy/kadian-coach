"""Representation negotiation for fingerprinted Vite assets only."""

from functools import lru_cache
import gzip
import os
import re
import stat
import zlib

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

_ASSET = re.compile(r'assets/([a-zA-Z0-9_-]+-[a-zA-Z0-9_-]{8})\.(js|css)')
_QUALITY = re.compile(r'\s*q\s*=\s*(0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)\s*')
_MAX = 2 * 1024 * 1024


def _preferences(headers):
    """Return (prefer gzip, allow identity), honoring specific exclusions."""
    scores = {}
    for value in headers.getlist('accept-encoding'):
        for token in value.lower().split(','):
            name, sep, parameter = token.partition(';')
            name = name.strip()
            if name not in ('gzip','*','identity'):
                continue
            score = 1.0
            if sep:
                quality = _QUALITY.fullmatch(parameter)
                score = float(quality[1]) if quality else 0.0
            scores[name] = min(scores.get(name,1.0),score)
    encoded = scores.get('gzip',scores.get('*',0.0))
    identity = scores.get('identity',0.0 if scores.get('*')==0 else 1.0)
    return encoded > 0 and encoded >= scores.get('identity',0.0), identity > 0


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@lru_cache(maxsize=96)
def _matches(original, source_signature, compressed, gzip_signature):
    # Cache just the decision per unchanged pair. Compare incrementally and
    # never hold a whole bundle in the app, even on the first request.
    try:
        with open(original,'rb') as src, gzip.open(compressed,'rb') as encoded:
            left = source_signature[2]
            while left:
                part = src.read(min(left,65536))
                if not part or encoded.read(len(part)) != part:
                    return False
                left -= len(part)
            return not src.read(1) and not encoded.read(1)
    except (EOFError,OSError,zlib.error):
        return False


class WebFiles(StaticFiles):
    def _compressed(self, path, asset):
        try:
            original, src = self.lookup_path(path)
            filename = f'webzip-{asset[1]}-{asset[2]}.gz'
            compressed, info = self.lookup_path(os.path.join('assets',filename))
            if not src or not info or not stat.S_ISREG(src.st_mode) or not stat.S_ISREG(info.st_mode):
                return None
            if 0 < info.st_size < src.st_size <= _MAX and _matches(
                    original, _signature(src), compressed, _signature(info)):
                return compressed, info
        except (OSError,ValueError):
            pass
        return None

    async def get_response(self, path, scope):
        asset = _ASSET.fullmatch(path.replace(os.sep,'/'))
        if not asset or scope['method'] not in ('GET','HEAD'):
            return await super().get_response(path,scope)
        headers = Headers(scope=scope)
        gzip_ok, identity_ok = _preferences(headers)
        # A Range addresses the original bytes. Never switch representations
        # in the middle of a download or mix validators across encodings.
        pair = None
        if gzip_ok and 'range' not in headers:
            pair = await run_in_threadpool(self._compressed,path,asset)
        if pair:
            response = self.file_response(*pair,scope)
            if response.status_code == 200:
                response.headers['Content-Encoding'] = 'gzip'
                media = 'javascript' if asset[2]=='js' else 'css'
                response.headers['Content-Type'] = f'text/{media}; charset=utf-8'
                response.headers['Accept-Ranges'] = 'none'
        else:
            response = await super().get_response(path,scope)
            if not identity_ok:
                return Response(status_code=406,headers={'Vary':'Accept-Encoding','Cache-Control':'no-store'})
        if response.status_code in (200,304):
            response.headers.add_vary_header('Accept-Encoding')
            response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        return response
