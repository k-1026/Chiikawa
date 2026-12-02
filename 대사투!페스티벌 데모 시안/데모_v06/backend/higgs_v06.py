"""힉스필드 Seedance 2.5 reference-to-video 호출 (공식 문서 2026-11-30 확인).
submit() 은 비용이 드는 요청이다. 이 파일은 스스로 다시 제출하지 않는다. 오류에는 키와 응답 본문을 담지 않는다."""
import json
import math
import os
import re
import urllib.error
from pathlib import Path
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

BASE = 'https://api.higgsfield.ai'
# 고를 수 있는 모델: (주소, 화질별 1초당 달러). 원본 영상 없이 캐릭터 사진만 쓰는 값이다(2026-12-03 open.higgsfield.ai 공식 요금).
# 두 모델은 같은 요청 칸(prompt, image_urls, duration, resolution, aspect_ratio, generate_audio)을 받는다.
MODELS = {
    'seedance_2_5': ('/bytedance/seedance-2.5/reference-to-video', {'480p': 0.1177, '720p': 0.2647, '1080p': 0.6518}),
    'seedance_2_0': ('/bytedance/seedance-2.0/reference-to-video', {'480p': 0.0804, '720p': 0.1735, '1080p': 0.4293}),
}
DEFAULT_MODEL, DEFAULT_RESOLUTION = 'seedance_2_5', '720p'
MODEL = MODELS[DEFAULT_MODEL][0]
CONTENT_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None   # 키가 다른 주소로 따라가지 않게 한다


class HiggsError(RuntimeError):
    """status 는 HTTP 상태(연결 실패·이상한 응답은 None)."""

    def __init__(self, status=None):
        super().__init__('Higgsfield 요청 실패' + (' (HTTP %d)' % status if status else ''))
        self.status = status


def payload(prompt, image_urls, seconds, resolution=DEFAULT_RESOLUTION):
    return {'prompt': prompt, 'image_urls': list(image_urls), 'duration': seconds,
            'aspect_ratio': '9:16', 'resolution': resolution, 'generate_audio': False}


def price(model, resolution, seconds):
    """예상 달러(센트 올림) 글자."""
    cents = math.ceil(round(MODELS[model][1][resolution] * seconds * 100, 6))
    return '%d.%02d' % divmod(cents, 100)


def prices(seconds):
    return {m: {r: price(m, r, seconds) for r in rates} for m, (_path, rates) in MODELS.items()}


def https(value):
    if not isinstance(value, str) or not value.startswith('https://'):
        raise HiggsError()
    return value


class Client:
    def __init__(self, key_id, secret, opener=None, uploader=urlopen):
        self._auth = 'Key %s:%s' % (key_id, secret)
        self._open = opener or build_opener(_NoRedirect).open
        self._upload = uploader

    def _send(self, opener, request, timeout):
        try:
            with opener(request, timeout=timeout) as reply:
                return reply.read(2000000)
        except urllib.error.HTTPError as e:
            raise HiggsError(e.code) from None
        except Exception:
            raise HiggsError() from None

    def _call(self, method, path, body=None, extra=None, timeout=20):
        headers = {'Authorization': self._auth, **(extra or {})}
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body).encode()
        raw = self._send(self._open, Request(BASE + path, data=data, headers=headers, method=method), timeout)
        try:
            value = json.loads(raw.decode('utf-8'))
        except ValueError:
            raise HiggsError() from None
        if not isinstance(value, dict):
            raise HiggsError()
        return value

    def upload_image(self, path):
        path = Path(path)
        kind = CONTENT_TYPES[path.suffix.lower()]
        ticket = self._call('POST', '/files/generate-upload-url', {'content_type': kind}, timeout=10)
        upload_url, public_url = https(ticket.get('upload_url')), https(ticket.get('public_url'))
        headers = dict(ticket.get('upload_headers') or {})
        if not any(k.lower() == 'content-type' for k in headers):
            headers['Content-Type'] = kind
        # 올리는 주소에는 키를 보내지 않는다
        self._send(self._upload, Request(upload_url, data=path.read_bytes(), headers=headers, method='PUT'), 20)
        return public_url

    def estimate(self, body, model=DEFAULT_MODEL):
        """예상 비용(USD 글자). 이 모델에서 되는지 확인되지 않아 실패하면 None."""
        try:
            usd = str(self._call('POST', '/estimate' + MODELS[model][0], body, timeout=10).get('usd') or '')
        except HiggsError:
            return None
        return usd if re.fullmatch(r'\d{1,6}(\.\d{1,6})?', usd) else None

    def submit(self, body, idempotency_key, model=DEFAULT_MODEL):
        """비용이 드는 요청."""
        value = self._call('POST', MODELS[model][0], body, {'Idempotency-Key': idempotency_key}, timeout=60)
        request_id = value.get('request_id')
        if not isinstance(request_id, str) or not request_id:
            raise HiggsError()
        return request_id

    def status(self, request_id):
        return self._call('GET', '/requests/%s/status' % quote(request_id, safe=''))


def from_env(env=None):
    """키가 없거나 헤더에 못 넣는 값이면 None."""
    env = os.environ if env is None else env
    values = [(env.get(k) or '').strip() for k in ('HF_API_KEY_ID', 'HF_API_KEY_SECRET')]
    if not all(re.fullmatch(r'[!-~]+', v) for v in values):
        return None
    return Client(*values)
