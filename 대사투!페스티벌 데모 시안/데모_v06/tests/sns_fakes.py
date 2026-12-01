"""SNS 시험용 가짜 HTTP. 실제 Google·Meta 는 부르지 않는다."""
import json
from collections import namedtuple

from sns_http_v06 import Resp, NetError

Call = namedtuple('Call', 'method url headers data timeout')


def reply(status=200, body=None, headers=None):
    return Resp(status, dict(headers or {}), b'' if body is None else json.dumps(body).encode())


class FakeHttp:
    """부를 때마다 calls 에 남기고 다음 reply 를 돌려준다. NetError 는 던진다.
    함수를 넣으면 호출 시점에 실행한다(응답을 기다리는 사이에 일어나는 일을 흉내 낸다)."""
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, method, url, headers=None, data=None, timeout=30):
        self.calls.append(Call(method, url, dict(headers or {}), data, timeout))
        if not self.replies:
            raise AssertionError('unexpected call number %d' % len(self.calls))
        value = self.replies.pop(0)
        if callable(value) and not isinstance(value, (Resp, Exception)):
            value = value()
        if isinstance(value, Exception):
            raise value
        return value
