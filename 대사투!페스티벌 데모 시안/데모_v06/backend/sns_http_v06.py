"""SNS 연결·게시에서 바깥 서비스를 부르는 하나뿐인 통로. 시험에서는 이 함수를 가짜로 바꿔 끼운다.
토큰이 실린 요청이 다른 주소로 가지 않도록 자동 이동을 따르지 않는다. 주소에 토큰·비밀값이 담기기도 하므로
주소는 기록하지 않고 오류 문구에도 넣지 않는다."""
import json
import urllib.error
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NetError(Exception):
    """응답을 받지 못함. 요청이 상대에게 닿았는지는 알 수 없다."""


class Resp:
    def __init__(self, status, headers, body):
        self.status, self.headers, self.body = status, headers, body

    def json(self):
        try:
            value = json.loads(self.body)
        except (ValueError, RecursionError):
            return {}
        return value if isinstance(value, dict) else {}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # urllib 은 3xx 를 HTTPError 로 올린다


_OPENER = build_opener(_NoRedirect)


def _resp(status, headers, body):
    return Resp(status, {k.lower(): v for k, v in headers.items()}, body)


def call(method, url, headers=None, data=None, timeout=30):
    """3xx·4xx·5xx 도 Resp 로 돌려준다. data 는 bytes 또는 파일 객체(파일은 Content-Length 를 headers 에 넣는다)."""
    try:
        request = Request(url, data=data, headers=dict(headers or {}), method=method)
        try:
            with _OPENER.open(request, timeout=timeout) as response:
                return _resp(response.status, response.headers, response.read())
        except urllib.error.HTTPError as error:
            with error:
                return _resp(error.code, error.headers, error.read())
    except Exception:  # urllib 의 오류 문구에는 주소가 들어갈 수 있어 이어 붙이지 않는다
        raise NetError('외부 서비스의 응답을 받지 못했어요.') from None
