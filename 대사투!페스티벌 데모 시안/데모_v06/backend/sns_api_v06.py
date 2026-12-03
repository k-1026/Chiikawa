"""SNS HTTP 경로: 상태, 계정 연결·해제, 게시 권한, 파일 조각 받기, 게시 작업, 임시 공개 주소. 서버는 SNS 요청이 처음 올 때 App 을 만든다.
OAuth 콜백은 로그인 쿠키 없이 받는다(쿠키가 SameSite=Strict). 세션을 읽거나 쿠키를 만들지 않고, 일회용 state 가 맞을 때
코드만 담아 둔다. 토큰으로 바꾸는 일은 원래 화면의 [연결 확인]이 최고관리자·CSRF·같은 세션을 거쳐 한다.
토큰·앱 비밀값·코드는 응답·감사 기록·로그에 넣지 않는다."""
import os
import re
import threading
import time
from urllib.parse import urlsplit, parse_qs

import sns_http_v06
from auth_v06 import Error, digest
from sns_connect_v06 import Connect, KEYS, UNKNOWN, NOT_CONFIGURED
from sns_store_v06 import Sns, OFF, BAD_STATE

CALLBACK = '/sns/callback/'
STATE_RE = re.compile(r'[A-Za-z0-9_-]{1,200}')
CODE_MAX = 4096
MEDIA = '/sns/media/'
CHUNK_PATH = re.compile(r'/api/sns/files/([0-9a-f]{32})')
JOB_PATH = re.compile(r'/api/sns/jobs/([A-Za-z0-9_-]{16,64})')
RESOLVE_PATH = re.compile(JOB_PATH.pattern + '/resolve')
RANGE_RE = re.compile(r'bytes=(\d{0,18})-(\d{0,18})')
PIECE = 64 * 1024
BODY_IDLE = 30      # 조각 본문이 이만큼(초) 멈추면 그만 받는다
BODY_TOTAL = 180    # 조각 하나를 받는 전체 시간
SEND_IDLE = 60      # 받는 쪽이 이만큼 멈추면 파일 전송을 그만둔다
SLOW = '파일 조각을 받는 데 너무 오래 걸렸어요. 다시 시도해 주세요.'
CUT = '파일 조각이 중간에 끊겼어요. 다시 시도해 주세요.'

# 요청에서 받은 값은 넣지 않는 고정 화면
PAGE = ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>SNS 계정 연결</title></head><body style="font-family:sans-serif;padding:32px 16px;text-align:center">'
        '<h1 style="font-size:20px">%s</h1><p>%s</p></body></html>')
CONNECTED_PAGE = (PAGE % ('승인을 받았어요', '이 창을 닫고 원래 화면에서 [연결 확인]을 눌러 주세요.')).encode()
FAILED_PAGE = (PAGE % ('연결하지 못했어요', '이 창을 닫고 계정 연결을 처음부터 다시 해 주세요.')).encode()


def _read_body(handler, length):
    """정확히 length 바이트를 읽는다. 덜 오면 받지 않은 것으로 하고, 영원히 기다리지 않는다."""
    handler.body_read = True
    deadline, pieces, left = time.monotonic() + BODY_TOTAL, [], length
    try:
        while left:
            wait = min(BODY_IDLE, deadline - time.monotonic())
            if wait <= 0:
                raise Error(SLOW, 408)
            handler.connection.settimeout(wait)
            piece = handler.rfile.read1(min(PIECE, left))
            if not piece:
                raise Error(CUT)
            pieces.append(piece)
            left -= len(piece)
    except TimeoutError:
        raise Error(SLOW, 408) from None
    return b''.join(pieces)


class _LazyFiles:
    """게시 작업이 파일을 실제로 쓸 때에야 App.files 를 만든다(작업 조회만으로는 만들지 않는다)."""
    def __init__(self, app):
        self._app = app

    def __getattr__(self, name):
        return getattr(self._app.files, name)


def _provider(value):
    if not isinstance(value, str) or value not in KEYS:
        raise Error(UNKNOWN)
    return value


class App:
    def __init__(self, store, env=None, http=sns_http_v06.call, origin=lambda: '', files=None):
        """origin 은 서버의 공개 주소를 돌려주는 함수. 비어 있으면 이 컴퓨터의 주소를 쓴다."""
        env = os.environ if env is None else env
        self.store, self.origin, self.http, self.env = store, origin, http, env
        self.sns = Sns(store, env=env)
        self.connect = Connect(self.sns, http=http, env=env)
        self._files, self._files_lock = files, threading.Lock()
        self._publisher, self._publisher_lock = None, threading.Lock()

    @property
    def files(self):
        """처음 파일을 받을 때 만든다(만들면서 임시 폴더를 비우므로, 다른 SNS 요청에서는 만들지 않는다)."""
        with self._files_lock:
            if self._files is None:
                import sns_media_v06
                self._files = sns_media_v06.Files()
            return self._files

    @property
    def publisher(self):
        """진행 중인 작업 수를 이 객체가 세므로 App 마다 하나만 만든다."""
        with self._publisher_lock:
            if self._publisher is None:
                import sns_publish_v06
                import sns_relay_v06
                self._publisher = sns_publish_v06.Publisher(self.sns, self.connect, _LazyFiles(self), self.http, self.origin,
                                                             relay=sns_relay_v06.Relay.from_env(self.env, self.http))
            return self._publisher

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
        job = JOB_PATH.fullmatch(path)
        if path not in ('/api/sns/status', '/api/sns/jobs', '/api/sns/posted') and not job:
            return False
        self.store.require_access(user)
        if job:
            handler.output({'job': self.publisher.status(user, job[1])})
        elif path == '/api/sns/posted':
            handler.output({'posts': self.publisher.posted(user), 'titles': self.sns.has_titles()})
        elif path == '/api/sns/jobs':
            handler.output({'jobs': self.publisher.recent(user)})
        else:
            handler.output(self.status(user))
        return True

    # ---- 바꾸기 (파일·게시는 게시 권한, 결과 정리는 본인 작업, 나머지는 모두 최고관리자만) ----
    def post(self, handler, path, body, user):
        if path == '/api/sns/files':
            handler.output(self._create_file(body, user))
            return True
        if path == '/api/sns/publish':
            handler.output({'job': self.publisher.submit(user, body)})
            return True
        resolve = RESOLVE_PATH.fullmatch(path)
        if resolve:
            if body.get('not_posted') is not True:
                raise Error('SNS 에 올라가지 않았는지 확인한 뒤 눌러 주세요.')
            handler.output({'job': self.publisher.resolve(user, resolve[1])})
            return True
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

    # ---- 파일 ----
    def _create_file(self, body, user):
        self.sns.require_poster(user)
        self.store.limit('snsfile:%d' % user['id'], 40, 3600)
        return self.files.create(user['id'], body.get('kind'), body.get('size'))

    def chunk(self, handler, path, user):
        """조각 하나. 서버가 Host·Origin·CSRF 를 확인한 뒤 부른다. 권한과 길이까지 확인하고 나서 본문을 읽는다."""
        self.sns.require_poster(user)
        match = CHUNK_PATH.fullmatch(path)
        if not match:
            raise Error('요청한 기능을 찾을 수 없습니다.', 404)
        if handler.headers.get('Content-Type', '').split(';')[0] != 'application/octet-stream':
            raise Error('파일 조각 형식의 요청이 필요합니다.', 415)
        length = handler.headers.get('Content-Length', '')
        if not re.fullmatch(r'[0-9]+', length) or not length.strip('0'):
            raise Error('잘못된 요청입니다.')
        from sns_media_v06 import CHUNK
        if len(length) > 12 or int(length) > CHUNK:
            raise Error('파일 조각이 너무 커요.', 413)
        offset = parse_qs(urlsplit(handler.path).query).get('offset', [''])[0]
        if not re.fullmatch(r'[0-9]{1,12}', offset):
            raise Error('파일 조각의 위치를 확인해 주세요.')
        data = _read_body(handler, int(length))
        handler.output(self.files.append(user['id'], match[1], int(offset), data))

    # ---- 임시 공개 주소 (로그인 없음: 인스타그램이 파일을 가져간다) ----
    def media(self, handler, path, head=False):
        """주소를 아는 쪽에만 파일 하나를 조각 단위로 보낸다. 주소는 로그에 남기지 않는다."""
        found = self._files.resolve(path[len(MEDIA):]) if self._files and path.startswith(MEDIA) else None
        if not found:
            raise Error('찾을 수 없습니다.', 404)
        try:
            source = open(found[0], 'rb')
        except OSError:
            raise Error('찾을 수 없습니다.', 404) from None
        with source:
            size = os.fstat(source.fileno()).st_size
            code, start, end, content_range = 200, 0, size - 1, None
            asked = handler.headers.get('Range')
            if asked:
                match = RANGE_RE.fullmatch(asked)
                a, b = match.groups() if match else ('', '')
                if a:
                    start, end = int(a), min(int(b), size - 1) if b else size - 1
                elif b:
                    start = max(0, size - int(b))
                if not (a or b) or start >= size or end < start:
                    raise Error('파일 구간 요청이 올바르지 않습니다.', 416)
                code, content_range = 206, 'bytes %d-%d/%d' % (start, end, size)
            left = end - start + 1
            handler.connection.settimeout(SEND_IDLE)
            handler.headers_base(code, found[1], left, content_range=content_range, ranges=True)
            if head:
                return True
            source.seek(start)
            try:
                while left:
                    piece = source.read(min(PIECE, left))
                    if not piece:
                        break
                    handler.wfile.write(piece)
                    left -= len(piece)
            except OSError:  # 받는 쪽이 끊었다. 이미 응답을 보내는 중이라 오류 응답을 덧붙이지 않는다
                pass
        return True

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
