"""SNS HTTP 경로: 상태, 계정 연결·해제, 게시 권한. 서버는 SNS 요청이 처음 올 때 App 을 만든다.
OAuth 콜백은 로그인 쿠키 없이 받는다(쿠키가 SameSite=Strict). 세션을 읽거나 쿠키를 만들지 않고, 일회용 state 가 맞을 때
코드만 담아 둔다. 토큰으로 바꾸는 일은 원래 화면의 [연결 확인]이 최고관리자·CSRF·같은 세션을 거쳐 한다.
토큰·앱 비밀값·코드는 응답·감사 기록·로그에 넣지 않는다."""
import os
import re
from urllib.parse import urlsplit, parse_qs

import sns_http_v06
from auth_v06 import Error, digest
from sns_connect_v06 import Connect, KEYS, UNKNOWN, NOT_CONFIGURED
from sns_store_v06 import Sns, OFF, BAD_STATE

CALLBACK = '/sns/callback/'
STATE_RE = re.compile(r'[A-Za-z0-9_-]{1,200}')
CODE_MAX = 4096

# 요청에서 받은 값은 넣지 않는 고정 화면
PAGE = ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>SNS 계정 연결</title></head><body style="font-family:sans-serif;padding:32px 16px;text-align:center">'
        '<h1 style="font-size:20px">%s</h1><p>%s</p></body></html>')
CONNECTED_PAGE = (PAGE % ('승인을 받았어요', '이 창을 닫고 원래 화면에서 [연결 확인]을 눌러 주세요.')).encode()
FAILED_PAGE = (PAGE % ('연결하지 못했어요', '이 창을 닫고 계정 연결을 처음부터 다시 해 주세요.')).encode()


def _provider(value):
    if not isinstance(value, str) or value not in KEYS:
        raise Error(UNKNOWN)
    return value


class App:
    def __init__(self, store, env=None, http=sns_http_v06.call, origin=lambda: ''):
        """origin 은 서버의 공개 주소를 돌려주는 함수. 비어 있으면 이 컴퓨터의 주소를 쓴다."""
        env = os.environ if env is None else env
        self.store, self.origin = store, origin
        self.sns = Sns(store, env=env)
        self.connect = Connect(self.sns, http=http, env=env)

    # ---- 읽기 ----
    def status(self, user):
        owner = user['role'] == 'owner'
        accounts = {}
        for provider in KEYS:
            account = self.sns.public_account(provider)
            if not owner:
                del account['expires_at']
            accounts[provider] = {'configured': self.connect.configured(provider), **account}
        return {'enabled': self.sns.enabled(), 'can_post': self.sns.can_post(user), 'is_owner': owner, 'accounts': accounts}

    def poster_flags(self, users):
        """관리자 사용자 목록에 게시 권한을 붙인다. 꺼져 있으면 사용자마다 조회하지 않는다."""
        on = self.sns.enabled()
        return [{**u, 'sns_poster': on and self.sns.can_post(u)} for u in users]

    def get(self, handler, path, user, session):
        if path != '/api/sns/status':
            return False
        self.store.require_access(user)
        handler.output(self.status(user))
        return True

    # ---- 바꾸기 (모두 최고관리자만) ----
    def post(self, handler, path, body, user):
        action = {'/api/sns/connect/start': self._start, '/api/sns/connect/finish': self._finish,
                  '/api/sns/disconnect': self._disconnect, '/api/sns/posters': self._posters}.get(path)
        if not action:
            return False
        self.store.require_owner(user)
        handler.output(action(handler, body, user))
        return True

    def _redirect_uri(self, handler, provider):
        return (self.origin() or 'http://localhost:%d' % handler.server.server_port) + CALLBACK + provider

    def _start(self, handler, body, user):
        provider = _provider(body.get('provider'))
        if not self.sns.enabled():
            raise Error(OFF, 503)
        if not self.connect.configured(provider):
            raise Error(NOT_CONFIGURED, 503)
        state = self.sns.create_state(provider, user['id'], digest(handler.raw_session()))
        return {'url': self.connect.authorize_url(provider, state, self._redirect_uri(handler, provider)), 'state': state}

    def _finish(self, handler, body, user):
        state = body.get('state')
        if not self.sns.enabled():
            raise Error(OFF, 503)
        if not isinstance(state, str) or not STATE_RE.fullmatch(state):
            raise Error(BAD_STATE)
        taken = self.sns.take_state(state, user['id'], digest(handler.raw_session()))
        if taken is None:
            return {'pending': True}
        provider, code = taken
        self.connect.finish(provider, code, self._redirect_uri(handler, provider), user['id'])
        self.store.event(user['id'], 'sns_connect', detail=provider)
        return self.status(user)

    def _disconnect(self, handler, body, user):
        provider = _provider(body.get('provider'))
        self.connect.disconnect(provider)
        self.store.event(user['id'], 'sns_disconnect', detail=provider)
        return self.status(user)

    def _posters(self, handler, body, user):
        target, allowed = body.get('user_id'), body.get('allowed')
        self.sns.set_poster(user, target, allowed)
        self.store.event(user['id'], 'sns_poster', target, 'on' if allowed else 'off')
        return {'ok': True}

    # ---- OAuth 콜백 (로그인 없음) ----
    def callback(self, handler, path):
        if not path.startswith(CALLBACK):
            return False
        provider = _provider(path[len(CALLBACK):])
        saved = False
        try:
            query = parse_qs(urlsplit(handler.path).query)
            state, code = query.get('state', [''])[0], query.get('code', [''])[0]
            if 'error' not in query and STATE_RE.fullmatch(state) and len(code) <= CODE_MAX:
                saved = self.sns.put_code(provider, state, code)
        except Exception as e:  # 어떤 실패든 같은 화면. 오류 문구에는 요청 값이 섞일 수 있어 종류만 남긴다
            print('sns callback failed: ' + type(e).__name__, flush=True)
        page = CONNECTED_PAGE if saved else FAILED_PAGE
        handler.headers_base(200, 'text/html; charset=utf-8', len(page))  # 쿠키를 넘기지 않아 Set-Cookie 가 없다
        handler.wfile.write(page)
        return True
