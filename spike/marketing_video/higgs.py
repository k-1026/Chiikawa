"""힉스필드 Seedance 2.5 reference-to-video 호출 (설계 4.4, 5).

submit() 은 비용이 드는 요청이다. 이 모듈은 스스로 다시 제출하지 않는다.
"""
from __future__ import annotations

import json
import os
import re
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from spike.marketing_video.analyze import ApiError

BASE_URL = 'https://api.higgsfield.ai'
MODEL_PATH = '/bytedance/seedance-2.5/reference-to-video'
TIMEOUT_SEC = 60
TRANSFER_TIMEOUT_SEC = 300
ERROR_BODY_LIMIT = 2000
UNKNOWN_STATUS_LIMIT = 5
TERMINAL_STATUSES = ('completed', 'failed', 'nsfw', 'canceled')
TRANSIENT_HTTP = (429, 500, 502, 503, 504)
FIRST_DELAY_SEC = 2
DELAY_FACTOR = 1.5
MAX_DELAY_SEC = 10
CONTENT_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 따라가지 않으면 urllib 이 3xx 를 HTTPError 로 올린다


# API 키를 싣는 요청에 쓴다. 키가 다른 주소로 따라가지 않는다.
open_no_redirect = build_opener(_NoRedirect).open


class HiggsError(ApiError):
    """힉스필드(또는 업로드 주소)가 HTTP 오류를 돌려줬다."""

    def __init__(self, status: int, body: str):
        Exception.__init__(self, f'Higgsfield API HTTP {status}: {body}')
        self.status = status
        self.body = body


class ResponseError(ValueError):
    """응답이 기대한 형식이 아니다. raw 에는 받은 글이 있다 (키는 지워져 있다)."""

    def __init__(self, message: str, raw: str = ''):
        super().__init__(message)
        self.raw = raw


class UnknownStatus(ResponseError):
    """status 항목이 없는 상태 응답이 이어졌다."""


def status_of(reply: dict) -> str | None:
    value = reply.get('status')
    return value if isinstance(value, str) and value else None


class WaitTimeout(TimeoutError):
    """정해진 시간 안에 작업이 끝나지 않았다."""


def payload(prompt: str, image_urls: list[str], duration: int) -> dict:
    return {
        'prompt': prompt,
        'image_urls': list(image_urls),
        'duration': duration,
        'aspect_ratio': '9:16',
        'resolution': '720p',
        'generate_audio': False,
    }


def content_type(path: Path) -> str:
    found = CONTENT_TYPES.get(Path(path).suffix.lower())
    if found is None:
        raise ValueError(f'지원하는 이미지 형식이 아닙니다 (png, jpg, webp): {Path(path).name}')
    return found


def _require_https(url, name: str) -> str:
    if not isinstance(url, str) or not url.startswith('https://'):
        raise ResponseError(f'{name} 가 https 주소가 아닙니다')
    return url


def download(url: str, path: Path, opener=urlopen) -> None:
    """생성 결과를 받는다. 인증 헤더를 보내지 않는다. 다 받은 뒤에만 path 가 생긴다."""
    request = Request(_require_https(url, 'video.url'), method='GET')
    with opener(request, timeout=TRANSFER_TIMEOUT_SEC) as reply:
        data = reply.read()  # 길이를 주지 않아야 덜 받은 응답이 IncompleteRead 가 된다
    if not data:
        raise ResponseError('받은 결과 파일이 비어 있습니다')
    part = path.with_name(path.name + '.part')
    part.write_bytes(data)
    os.replace(part, path)


class Client:
    def __init__(self, key_id: str, key_secret: str, opener=open_no_redirect):
        # 헤더에 못 넣는 값이면 http.client 가 오류 글에 값을 그대로 담으므로 먼저 막는다.
        if not all(re.fullmatch(r'[!-~]+', value) for value in (key_id, key_secret)):
            raise ValueError('힉스필드 API 키가 비었거나 공백·줄바꿈 등 쓸 수 없는 문자가 있습니다')
        self._key_id = key_id
        self._secret = key_secret
        self._opener = opener

    def redact(self, text: str) -> str:
        return text.replace(self._secret, '[redacted]').replace(self._key_id, '[redacted]')

    def _open(self, request: Request, timeout: int) -> bytes:
        try:
            with self._opener(request, timeout=timeout) as reply:
                return reply.read()
        except HTTPError as error:
            try:
                body = error.read().decode('utf-8', errors='replace')
            except (OSError, HTTPException):
                body = ''
            error.close()
            # 자르기 전에 지워야 경계에 걸린 키 조각이 남지 않는다.
            raise HiggsError(error.code, self.redact(body)[:ERROR_BODY_LIMIT]) from None

    def _call(self, method: str, path: str, body: dict | None = None,
              extra_headers: dict | None = None) -> dict:
        return self._reply(method, path, body, extra_headers)[0]

    def _reply(self, method: str, path: str, body: dict | None = None,
               extra_headers: dict | None = None) -> tuple[dict, str]:
        """JSON 객체와, 기록에 남겨도 되는 받은 글(키를 모두 지운 것)을 돌려준다."""
        headers = {'Authorization': f'Key {self._key_id}:{self._secret}', **(extra_headers or {})}
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body).encode()
        request = Request(BASE_URL + path, data=data, headers=headers, method=method)
        # 성공 응답은 secret 만 지운다. key_id 까지 지우면 받은 주소가 망가질 수 있다.
        text = self._open(request, TIMEOUT_SEC).decode('utf-8', errors='replace')
        raw = self.redact(text)
        try:
            result = json.loads(text.replace(self._secret, '[redacted]'))
        except ValueError:
            result = None
        if not isinstance(result, dict):
            raise ResponseError('Higgsfield 응답이 JSON 객체가 아닙니다', raw)
        return result, raw

    def upload_image(self, path: Path) -> str:
        kind = content_type(path)
        data = Path(path).read_bytes()
        ticket = self._call('POST', '/files/generate-upload-url', {'content_type': kind})
        upload_url = _require_https(ticket.get('upload_url'), 'upload_url')
        public_url = _require_https(ticket.get('public_url'), 'public_url')
        upload_headers = ticket.get('upload_headers') or {}
        if not isinstance(upload_headers, dict):
            raise ResponseError('upload_headers 가 객체가 아닙니다')
        headers = dict(upload_headers)
        if not any(name.lower() == 'content-type' for name in headers):
            headers['Content-Type'] = kind  # 없으면 urllib 이 폼 형식을 붙인다
        # 인증 헤더를 넣지 않는다.
        self._open(Request(upload_url, data=data, headers=headers, method='PUT'), TRANSFER_TIMEOUT_SEC)
        return public_url

    def estimate(self, body: dict, on_error=None) -> str | None:
        """예상 비용(usd). 확인할 수 없으면 on_error 에 이유를 넘기고 None.

        이 모델에서 되는지는 확인되지 않았다.
        """
        try:
            result, raw = self._reply('POST', '/estimate' + MODEL_PATH, body)
            usd = result.get('usd')
            if usd is None:
                raise ResponseError(f'견적 응답에 usd 가 없습니다: {raw[:ERROR_BODY_LIMIT]}', raw)
        except (ApiError, OSError, HTTPException, ValueError) as error:
            if on_error:
                on_error(error)
            return None
        return str(usd)

    def submit(self, body: dict, idempotency_key: str) -> str:
        """비용이 드는 요청이다. 실패해도 여기서 다시 보내지 않는다."""
        result, raw = self._reply('POST', MODEL_PATH, body, {'Idempotency-Key': idempotency_key})
        request_id = result.get('request_id')
        if not isinstance(request_id, str) or not request_id:
            raise ResponseError('제출 응답에 request_id 가 없습니다', raw)
        return request_id

    def wait(self, request_id: str, sleep=time.sleep, timeout: float = 1800,
             on_reply=None) -> dict:
        """끝날 때까지 상태를 묻는다. 일시적인 오류는 같은 간격 규칙으로 다시 묻는다.

        받은 응답은 on_reply 에 바로 넘긴다 (JSON 객체가 아니면 {'non_json_body': 받은 글}).
        status 항목이 없는 응답이 이어지면 UnknownStatus. 통신 오류는 세지 않는다.
        """
        path = f"/requests/{quote(request_id, safe='')}/status"
        started = time.monotonic()
        slept = 0.0
        delay = FIRST_DELAY_SEC
        unknown = 0
        while True:
            result = None
            try:
                result = self._call('GET', path)
            except HiggsError as error:
                if error.status not in TRANSIENT_HTTP:
                    raise
            except ResponseError as error:
                result = {'non_json_body': error.raw}
            except (OSError, HTTPException):
                pass
            if result is not None:
                if on_reply:  # try 밖: 저장 실패를 일시적인 통신 오류로 삼키지 않는다
                    on_reply(result)
                status = status_of(result)
                if status in TERMINAL_STATUSES:
                    return result
                unknown = 0 if status else unknown + 1
                if unknown >= UNKNOWN_STATUS_LIMIT:
                    raise UnknownStatus(f'status 항목이 없는 응답이 {unknown}번 이어졌습니다')
            remaining = timeout - max(slept, time.monotonic() - started)
            if remaining <= 0:
                raise WaitTimeout(f'{timeout}초 안에 끝나지 않았습니다')
            pause = min(delay, remaining)
            sleep(pause)
            slept += pause
            delay = min(delay * DELAY_FACTOR, MAX_DELAY_SEC)
