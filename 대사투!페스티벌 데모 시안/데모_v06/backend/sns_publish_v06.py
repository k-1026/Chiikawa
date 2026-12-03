"""SNS 게시 작업: 요청 검사, 중복·동시 게시 막기, 백그라운드 전송, 상태 판정. 유튜브 영상, 인스타그램 릴스·캐러셀을 게시한다.
게시되는 요청(마지막 전송)은 작업당 한 번만 보낸다. 결과를 모르면 unknown 으로 두고 다시 보내지 않으며,
done 은 SNS 가 ID 를 돌려줬거나 게시됨을 확인했을 때만이다. 보내기 직전에 게시 권한과 연결 계정을 다시 확인한다.
토큰·업로드 주소·임시 파일 주소·바깥 서비스의 오류 문구는 작업 설명(note), 감사 기록, 로그에 넣지 않는다
(note 는 정해 둔 문구와 숫자 오류 코드뿐이다). 인스타그램 조회 주소에는 토큰이 실리므로 주소도 어디에도 남기지 않는다.

동시에 진행할 수 있는 작업 수는 이 서버 프로세스의 메모리로 센다. 서버가 다시 시작돼 남은 작업은 조회할 때 판정한다."""
import hashlib
import json
import re
import secrets
import threading
import time
from urllib.parse import urlencode

import sns_http_v06
from auth_v06 import Error
from sns_connect_v06 import Reconnect, NOT_CONNECTED
from sns_store_v06 import ACTIVE, STATES, OFF

PUBLIC = ('id', 'provider', 'kind', 'state', 'link', 'note', 'created_at', 'updated_at')
REQUEST_ID = re.compile(r'[A-Za-z0-9_-]{16,64}')
USER_LIMIT, SERVER_LIMIT = 1, 2
STALE_SECONDS = 900

YT_INIT = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'
# 공백·제어 문자가 섞인 주소는 보낼 수 없으므로 미리 거절한다(보내다 실패하면 결과를 모르는 것이 된다).
YT_LOCATION = re.compile(r'https://www\.googleapis\.com/upload/youtube/[!-~]*')
YT_VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{1,64}')
YT_PRIVACY = {'private': '비공개', 'unlisted': '일부 공개', 'public': '공개'}
YT_QUOTA = {'quotaExceeded', 'dailyLimitExceeded', 'uploadLimitExceeded', 'rateLimitExceeded', 'userRateLimitExceeded'}
INIT_TIMEOUT, SEND_TIMEOUT = 60, 120  # 초. 연결이 이만큼 멈추면 그만둔다

IG_HOST = 'https://graph.instagram.com/v27.0'
IG_ID = re.compile(r'[A-Za-z0-9_-]{1,64}')  # 경로와 children 목록에 넣으므로 구분 기호가 없는 것만 받는다
IG_PERMALINK = re.compile(r'https://(?:www\.)?instagram\.com/[A-Za-z0-9_./-]{1,200}')
IG_WAITS = (10, 60, 60, 60, 60, 60)  # 초. 처리 상태를 묻기 전마다 기다리는 시간
IG_CREATE_TIMEOUT, IG_QUERY_TIMEOUT = 60, 30
# 임시 주소가 처리 대기 내내 열려 있어야 한다(대기 두 번과 느린 응답을 넉넉히 잡은 값). 파일은 24시간 뒤 지워진다.
IG_URL_SECONDS = 3600
IG_TAG_LIMITS = (('#', 30), ('@', 20))
IG_LIMIT_CODES = {4, 9, 17, 32, 613}
IG_LIMIT_SUBCODES = {2207042}

BAD_REQUEST_ID = '작업 번호가 올바르지 않아요. 화면을 새로고침해 주세요.'
TAKEN_ID = '이미 사용 중인 작업 번호예요. 화면을 새로고침해 주세요.'
UNCONFIRMED_REQUEST = '게시할 계정을 확인한 뒤 업로드를 눌러 주세요.'
UNSUPPORTED = '아직 게시할 수 없는 종류예요. 유튜브 영상, 인스타그램 릴스와 캐러셀만 올릴 수 있어요.'
CHANGED = '연결 계정이 바뀌었어요. 화면을 새로고침해 계정을 확인해 주세요.'
USER_BUSY = '진행 중인 게시가 있어요. 끝난 뒤에 다시 올려 주세요.'
SERVER_BUSY = '지금 서버에서 게시 중인 작업이 많아요. 잠시 후 다시 시도해 주세요.'
NO_JOB = '게시 작업을 찾을 수 없어요.'
NOT_UNKNOWN = '결과 확인이 필요한 작업만 정리할 수 있어요.'

REVOKED = 'SNS 게시 권한이 없어져 게시하지 않았어요.'
SETTLED = '작업 상태가 바뀌어 게시하지 않았어요. 최근 작업을 확인해 주세요.'
FILE_GONE = '서버에 올린 파일이 사라졌어요. 파일을 다시 올려 주세요.'
FAILED = '게시를 시작하지 못했어요. 잠시 후 다시 시도해 주세요.'
UNCONFIRMED = '게시 결과를 확인하지 못했어요. SNS 계정에서 올라갔는지 먼저 확인해 주세요.'
RESTARTED = '서버가 다시 시작됐어요. 파일을 다시 올려 주세요.'
INTERRUPTED = '게시 중에 서버가 다시 시작됐어요. SNS 계정에서 올라갔는지 먼저 확인해 주세요.'
NOT_POSTED = '담당자가 올라가지 않았음을 확인했어요.'
YT_TEMPORARY = '유튜브에 잠시 연결하지 못했어요. 잠시 후 다시 시도해 주세요.'
YT_LIMIT = '유튜브 업로드 한도를 넘었어요. 한도가 다시 열린 뒤(보통 다음 날) 올려 주세요.'
YT_AUTH = '유튜브가 계정 인증을 거절했어요. 최고관리자에게 계정 다시 연결을 요청해 주세요.'
YT_REJECTED = '유튜브가 업로드를 거절했어요. (오류 %d) 영상과 입력 내용을 확인해 주세요.'
YT_BAD_LOCATION = '유튜브가 올바른 업로드 주소를 주지 않아 게시하지 않았어요. 잠시 후 다시 시도해 주세요.'
YT_INCOMPLETE = '영상을 끝까지 보내지 못했어요. 파일을 다시 올려 주세요.'
IG_NO_ORIGIN = '인스타그램 업로드는 공개 주소가 있는 서버에서만 할 수 있어요.'
IG_TEMPORARY = '인스타그램에 잠시 연결하지 못했어요. 잠시 후 다시 시도해 주세요.'
IG_LIMIT = '인스타그램 게시 한도를 넘었어요. 한도가 다시 열린 뒤 올려 주세요.'
IG_BAD_AUTH = '인스타그램이 계정 인증을 거절했어요. 최고관리자에게 계정 다시 연결을 요청해 주세요.'
IG_REJECTED = '인스타그램이 게시를 거절했어요. 파일과 게시 문구를 확인해 주세요.'
IG_BAD_VIDEO = ('인스타그램이 영상을 처리하지 못했어요. MP4/MOV 파일, H.264/HEVC, 23~60fps, 가로 1920 이하, '
                '3초~15분인지 확인한 뒤 다시 올려 주세요.')
IG_BAD_IMAGES = '인스타그램이 이미지를 처리하지 못했어요. 이미지를 확인한 뒤 다시 올려 주세요.'
IG_EXPIRED = '인스타그램의 게시 준비가 만료됐어요. 파일을 다시 올려 주세요.'
IG_TIMEOUT = '인스타그램의 파일 처리가 끝나지 않아 게시하지 않았어요. 잠시 후 파일을 다시 올려 주세요.'
IG_DONE = '인스타그램에 올라갔어요.'
IG_DONE_NO_LINK = '인스타그램에 올라갔어요. 게시물은 인스타그램 계정에서 확인해 주세요.'


def fingerprint(provider, account_id, hashes):
    """같은 계정에 같은 내용을 두 번 올리지 않도록 비교하는 값. 파일 순서도 내용의 일부다."""
    return hashlib.sha256(json.dumps([provider, account_id, *hashes]).encode()).hexdigest()


def post_title(fields):
    """올린 게시물 목록에 보일 이름: 유튜브는 제목, 인스타그램은 문구의 첫 줄(해시태그만 있는 줄은 건너뜀)."""
    if fields.get('title'):
        return fields['title']
    for line in str(fields.get('caption') or '').splitlines():
        line = ' '.join(line.split())
        if line and not re.fullmatch(r'([#@]\S+\s*)+', line):
            return line[:60] + ('…' if len(line) > 60 else '')
    return ''


def _public(job):
    return {k: job[k] for k in PUBLIC}


def _text(value, message, limit, measure=len):
    """UTF-8 로 보낼 수 있고 < > 가 없는 글. 길이는 measure 로 잰다."""
    if not isinstance(value, str) or '<' in value or '>' in value:
        raise Error(message)
    try:
        value.encode()
    except UnicodeError:
        raise Error(message) from None
    if measure(value) > limit:
        raise Error(message)
    return value


def _youtube_fields(body):
    wrong_title = '제목은 1~100자로, < > 기호 없이 입력해 주세요.'
    title = _text(body.get('title'), wrong_title, 100).strip()
    if not title:
        raise Error(wrong_title)
    description = _text(body.get('description', ''), '설명은 < > 기호 없이 5000바이트(한글 약 1,600자) 이하로 입력해 주세요.',
                        5000, lambda v: len(v.encode()))
    privacy = body.get('privacy')
    if not isinstance(privacy, str) or privacy not in YT_PRIVACY:
        raise Error('공개 범위를 골라 주세요.')
    if type(body.get('kids')) is not bool:
        raise Error('아동용 영상인지 골라 주세요.')
    if type(body.get('ai')) is not bool:
        raise Error('AI 사용 표시를 확인해 주세요.')
    return {'title': title, 'description': description, 'privacy': privacy, 'kids': body['kids'], 'ai': body['ai']}


class _Stop(Exception):
    """게시 요청을 보내기 전에 그만둔다. kind 는 감사 기록에 남기는 오류 분류."""
    def __init__(self, kind, note):
        super().__init__(kind)
        self.kind, self.note = kind, note


class _Task:
    def __init__(self, job, user, flow, fields, files):
        self.job, self.user, self.flow, self.fields, self.files = job, user, flow, fields, files
        self.relayed = []  # 임시 저장소에 올린 이름(게시가 끝나면 지운다)
        self.publishing = False  # True 가 된 뒤의 실패는 게시됐을 수 있다


def _result(state, kind='', note='', **columns):
    """작업의 마지막 상태. (state, 오류 분류, 저장할 열)"""
    return state, kind, {'note': note, **columns}


def _youtube_rejection(response):
    if 400 <= response.status < 500:
        error = response.json().get('error')
        errors = error.get('errors') if isinstance(error, dict) else None
        for item in errors if isinstance(errors, list) else ():
            reason = item.get('reason') if isinstance(item, dict) else None
            if isinstance(reason, str) and reason in YT_QUOTA:
                return 'quota', YT_LIMIT
        if response.status == 429:
            return 'quota', YT_LIMIT
        if response.status == 401:
            return 'auth', YT_AUTH
        return 'rejected', YT_REJECTED % response.status
    return 'temporary', YT_TEMPORARY


def _youtube_posted(response):
    """영상 ID 를 돌려받았으면 done 결과, 아니면 None."""
    if response is None or response.status not in (200, 201):
        return None
    body = response.json()
    video = body.get('id')
    if not isinstance(video, str) or not YT_VIDEO_ID.fullmatch(video):
        return None
    status = body.get('status')
    privacy = status.get('privacyStatus') if isinstance(status, dict) else None
    label = YT_PRIVACY.get(privacy) if isinstance(privacy, str) else None
    note = '유튜브에 올라갔어요. ' + ('실제 공개 범위: ' + label if label else '실제 공개 범위는 유튜브에서 확인해 주세요.')
    return _result('done', note=note, remote_id=video, link='https://youtu.be/' + video)


def _instagram_caption(body):
    wrong = '게시 문구는 2200자 이하로 입력해 주세요.'
    caption = body.get('caption', '')
    if not isinstance(caption, str) or len(caption) > 2200:
        raise Error(wrong)
    try:
        caption.encode()
    except UnicodeError:
        raise Error(wrong) from None
    for mark, limit in IG_TAG_LIMITS:
        if len(re.findall(mark + r'(?=\w)', caption)) > limit:
            raise Error('게시 문구의 해시태그(#)는 30개, 계정 태그(@)는 20개까지 넣을 수 있어요.')
    if type(body.get('ai')) is not bool:
        raise Error('AI 사용 표시를 확인해 주세요.')
    return {'caption': caption, 'ai': body['ai']}


def _instagram_rejection(response):
    """(오류 분류, 안내). Meta 의 오류 문구는 옮기지 않고 숫자 코드만 덧붙인다."""
    error = response.json().get('error')
    error = error if isinstance(error, dict) else {}
    code, subcode = (v if type(v) is int and 0 <= v < 10 ** 12 else None
                     for v in (error.get('code'), error.get('error_subcode')))
    if not 400 <= response.status < 500:
        kind, note = 'temporary', IG_TEMPORARY
    elif response.status == 429 or code in IG_LIMIT_CODES or subcode in IG_LIMIT_SUBCODES:
        kind, note = 'quota', IG_LIMIT
    elif response.status == 401 or code == 190:
        kind, note = 'auth', IG_BAD_AUTH
    else:
        kind, note = 'rejected', IG_REJECTED
    if code is not None:
        note += ' (오류 %s)' % '/'.join(str(v) for v in (code, subcode) if v is not None)
    return kind, note


def _instagram_id(response):
    """200 응답이 돌려준 컨테이너·게시물 ID. 없거나 이상하면 None."""
    if response is None or response.status != 200:
        return None
    value = response.json().get('id')
    return value if isinstance(value, str) and IG_ID.fullmatch(value) else None


def _daemon(function):
    threading.Thread(target=function, daemon=True).start()


class Publisher:
    def __init__(self, sns, connect, files, http, origin, sleep=time.sleep, spawn=_daemon, instance=None, relay=None):
        self.sns, self.connect, self.files, self.http, self.origin = sns, connect, files, http, origin
        self.relay = relay  # 있으면 인스타그램용 임시 주소를 Supabase Storage 로 만든다(내 컴퓨터에서도 게시 가능)
        self.sleep, self.spawn = sleep, spawn
        self.instance = instance or secrets.token_hex(8)
        self._lock = threading.Lock()  # 같은 요청 확인부터 자리 잡기·작업 만들기까지 한 번에 하나
        self._running = {}             # 이 프로세스에서 진행 중인 작업 ID -> 사용자 ID
        self._unsaved = {}             # 저장소에 적지 못한 결과. 작업을 조회할 때 다시 적는다
        # (SNS, 종류) -> (파일 종류, 파일 수 범위, 입력 검사, 게시 흐름). 새 SNS 는 여기에 더한다.
        self._flows = {('youtube', 'video'): ('video', range(1, 2), _youtube_fields, self._youtube),
                       ('instagram', 'reel'): ('video', range(1, 2), self._instagram_fields, self._reel),
                       ('instagram', 'carousel'): ('image', range(2, 11), self._instagram_fields, self._carousel)}

    # ---- 요청 ----
    def submit(self, user, body):
        self.sns.require_poster(user)
        request_id = body.get('request_id')
        if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
            raise Error(BAD_REQUEST_ID)
        with self._lock:
            old = self.sns.job(request_id)
            task = None if old else self._reserve(user, request_id, body)
        if old:
            if old['user_id'] != user['id']:
                raise Error(TAKEN_ID, 409)
            return _public(self._settle(old))
        if isinstance(task, dict):  # 만드는 사이에 같은 번호의 작업이 이미 생겼다
            return _public(task)
        try:
            self.spawn(lambda: self._run(task))
        except Exception as e:
            print('sns publish start failed: ' + type(e).__name__, flush=True)
            self._close(task, _result('failed', 'internal', FAILED))
        return _public(self.sns.job(request_id) or task.job)

    def _reserve(self, user, request_id, body):
        """_lock 을 잡고 부른다. 검사를 통과하면 파일을 잠그고 작업을 만든 뒤 자리를 잡는다.
        어디서 실패하든 파일 잠금은 풀고 자리는 잡지 않는다."""
        if body.get('confirmed') is not True:
            raise Error(UNCONFIRMED_REQUEST)
        provider, kind = body.get('provider'), body.get('kind')
        spec = self._flows.get((provider, kind)) if isinstance(provider, str) and isinstance(kind, str) else None
        if not spec:
            raise Error(UNSUPPORTED)
        file_kind, count, check, flow = spec
        account = self.sns.public_account(provider)
        if not account['connected']:
            raise Error(NOT_CONNECTED, 409)
        account_id = account['account_id']
        if body.get('account_id') != account_id:
            raise Error(CHANGED, 409)
        fields = check(body)
        ids = body.get('file_ids')
        if not isinstance(ids, list) or len(ids) not in count:
            raise Error('게시할 파일을 확인해 주세요.')
        files = self.files.take(user['id'], ids, file_kind)
        try:
            mark = fingerprint(provider, account_id, [f['sha256'] for f in files])
            mine = sum(1 for owner in self._running.values() if owner == user['id'])
            if mine >= USER_LIMIT or len(self._running) >= SERVER_LIMIT:
                self.sns.check_free(mark)  # 같은 파일이면 '잠시 후'가 아니라 중복이라고 알린다
                raise Error(USER_BUSY if mine >= USER_LIMIT else SERVER_BUSY, 429)
            self._unsaved.pop(request_id, None)  # 이 번호로 앞서 만들지 못한 시도의 기록은 새 작업에 적지 않는다
            try:
                job, created = self.sns.create_job(request_id, user['id'], provider, kind, account_id, mark, self.instance)
            except Error:
                raise
            except Exception:  # 저장은 됐는데 응답만 못 받았을 수 있다. 실행하지 않을 작업을 남기지 않는다
                self._record({'id': request_id, 'user_id': user['id'], 'provider': provider, 'kind': kind},
                             _result('failed', 'internal', FAILED), only_instance=True)
                raise
        except BaseException:
            self.files.unlock(ids)
            raise
        if not created:
            self.files.unlock(ids)
            return job
        self._running[request_id] = user['id']
        self.sns.set_title(request_id, post_title(fields))
        self._audit(user['id'], 'sns_publish_request', None, provider + '/' + kind)
        return _Task(job, user, flow, fields, files)

    # ---- 작업 ----
    def _run(self, task):
        try:
            result = task.flow(task)
        except _Stop as stop:
            result = _result('failed', stop.kind, stop.note)
        except Exception as e:
            known = isinstance(e, Error)  # 우리가 만든 안내 문구라 그대로 보여 줄 수 있다
            if not known:  # 오류 문구에는 주소·토큰이 섞일 수 있어 종류만 남긴다
                print('sns publish failed: ' + type(e).__name__, flush=True)
            category = 'reconnect' if isinstance(e, Reconnect) else 'connect' if known else 'internal'
            if task.publishing:
                result = _result('unknown', category, UNCONFIRMED)
            else:
                result = _result('failed', category, str(e) if known else FAILED)
        except BaseException:
            self._delete_files(task)
            self._running.pop(task.job['id'], None)
            raise
        self._close(task, result)

    def _delete_files(self, task):
        """파일과 임시 공개 주소를 없앤다. 하나가 실패해도 나머지는 지운다."""
        if self.relay and task.relayed:
            self.relay.delete(task.relayed)
            task.relayed = []
        for item in task.files:
            try:
                self.files.delete([item['id']])
            except Exception as e:  # 남은 파일은 24시간 뒤에 지워진다
                print('sns publish cleanup failed: ' + type(e).__name__, flush=True)

    def _close(self, task, result):
        """파일을 지우고 결과를 적은 뒤 자리를 비운다."""
        try:
            self._delete_files(task)
            self._record(task.job, result)
        finally:
            with self._lock:
                self._running.pop(task.job['id'], None)

    def _record(self, job, result, only_instance=False):
        state, category, columns = result
        # SNS 가 ID 를 돌려준 게시는 다른 서버가 중단으로 판정했더라도 done 으로 적는다.
        expect = tuple(s for s in STATES if s != 'done') if state == 'done' else ACTIVE
        try:
            if only_instance:
                saved = self.sns.job(job['id'])
                if not saved or saved['instance'] != self.instance or saved['user_id'] != job['user_id']:
                    return
            moved = self.sns.move(job['id'], expect, state, **columns)
        except Exception as e:
            print('sns publish record failed: ' + type(e).__name__, flush=True)
            self._unsaved[job['id']] = (job, result, only_instance)
            return
        self._unsaved.pop(job['id'], None)
        if moved:
            self._audit_state(job, state, category)

    def _audit(self, actor, action, target, detail):
        try:
            self.sns.store.event(actor, action, target, detail)
        except Exception as e:  # 기록 실패가 게시 결과를 바꾸지 않는다
            print('sns publish audit failed: ' + type(e).__name__, flush=True)

    def _audit_state(self, job, state, category, actor=None):
        detail = job['provider'] + '/' + job['kind'] + (' ' + category if category else '')
        self._audit(actor or job['user_id'], 'sns_publish_' + state, job['user_id'] if actor else None, detail)

    # ---- 보내기 직전 확인 (모든 SNS 흐름이 쓴다) ----
    def _authorize(self, task):
        """작업을 만든 계정과 지금 게시 권한을 확인하고 그 계정의 토큰을 돌려준다.
        계정 ID 와 토큰은 한 번에 읽은 짝이어야 하므로 access() 만 쓴다."""
        account_id, token = self.connect.access(task.job['provider'])
        if account_id != task.job['account_id']:
            raise _Stop('account', CHANGED)
        if not self.sns.can_post(task.user):
            raise _Stop('permission', REVOKED)
        return token

    def _start_publishing(self, task, current):
        """게시되는 요청을 보내기 직전에 부른다. 돌려준 토큰으로 바로 보낸다."""
        token = self._authorize(task)
        if not self.sns.move(task.job['id'], (current,), 'publishing'):
            raise _Stop('interrupted', SETTLED)
        task.publishing = True
        return token

    # ---- 유튜브 ----
    def _youtube(self, task):
        item, fields = task.files[0], task.fields
        try:  # 먼저 열어 두면 24시간 제한으로 파일이 지워져도 보내던 내용은 그대로다
            source = open(item['path'], 'rb')
        except OSError:
            raise _Stop('file', FILE_GONE) from None
        with source:
            token = self._authorize(task)
            meta = {'snippet': {'title': fields['title'], 'description': fields['description'], 'categoryId': '22'},
                    'status': {'privacyStatus': fields['privacy'], 'selfDeclaredMadeForKids': fields['kids'],
                               'containsSyntheticMedia': fields['ai']}}
            try:
                response = self.http('POST', YT_INIT, headers={
                    'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json; charset=UTF-8',
                    'X-Upload-Content-Length': str(item['size']), 'X-Upload-Content-Type': item['mime']},
                    data=json.dumps(meta).encode(), timeout=INIT_TIMEOUT)
            except sns_http_v06.NetError:  # 영상은 아직 보내지 않았다
                raise _Stop('temporary', YT_TEMPORARY) from None
            if response.status not in (200, 201):
                raise _Stop(*_youtube_rejection(response))
            location = response.headers.get('location', '')
            if not YT_LOCATION.fullmatch(location):
                raise _Stop('location', YT_BAD_LOCATION)
            token = self._start_publishing(task, 'uploading')
            response = self._try_put(location, {'Authorization': 'Bearer ' + token, 'Content-Length': str(item['size']),
                                                'Content-Type': item['mime']}, source)
        done = _youtube_posted(response)
        if done:
            return done
        if response is not None and 400 <= response.status < 500:
            return _result('failed', *_youtube_rejection(response))
        # 결과를 모른다. 영상은 다시 보내지 않고 업로드 세션의 상태만 묻는다.
        response = self._try_put(location, {'Authorization': 'Bearer ' + token, 'Content-Length': '0',
                                            'Content-Range': 'bytes */%d' % item['size']}, b'')
        done = _youtube_posted(response)
        if done:
            return done
        if response is not None and response.status == 308:  # 덜 받았다. 이 세션은 이어 보내지 않는다
            return _result('failed', 'incomplete', YT_INCOMPLETE)
        return _result('unknown', 'unconfirmed', UNCONFIRMED)

    def _try_put(self, url, headers, data):
        try:
            return self.http('PUT', url, headers=headers, data=data, timeout=SEND_TIMEOUT)
        except sns_http_v06.NetError:
            return None

    # ---- 인스타그램 ----
    def _instagram_fields(self, body):
        origin = self.origin()  # 인스타그램이 파일을 가져갈 주소. 임시 저장소도 없고 이것도 비어 있으면 게시할 수 없다
        if not origin and not self.relay:
            raise Error(IG_NO_ORIGIN, 503)
        return {**_instagram_caption(body), 'origin': origin}

    def _media_urls(self, task):
        """파일마다 임시 공개 주소. 곧 지워질 파일이 하나라도 있으면 아무것도 보내기 전에 그만둔다.
        주소는 인스타그램에 보내는 요청에만 담는다. 임시 저장소가 있으면 거기에 올린 주소를 쓴다."""
        names = [self.files.expose(f['id'], need=IG_URL_SECONDS) for f in task.files]
        if not self.relay:
            return [task.fields['origin'] + '/sns/media/' + name for name in names]
        urls = []
        for name in names:
            path, kind = self.files.resolve(name)
            url, stored = self.relay.put(path, kind, IG_URL_SECONDS)
            task.relayed.append(stored)
            urls.append(url)
        return urls

    def _reel(self, task):
        url, = self._media_urls(task)
        container = self._create_container(task, {'media_type': 'REELS', 'video_url': url,
                                                  'caption': task.fields['caption'], 'is_ai_generated': task.fields['ai']})
        self._advance(task, 'uploading', container)
        self._wait_finished(task, [container], IG_BAD_VIDEO)
        return self._publish_container(task, container)

    def _carousel(self, task):
        children = [self._create_container(task, {'image_url': url, 'is_carousel_item': True})
                    for url in self._media_urls(task)]
        self._advance(task, 'uploading')
        self._wait_finished(task, children, IG_BAD_IMAGES)
        parent = self._create_container(task, {'media_type': 'CAROUSEL', 'children': ','.join(children),
                                               'caption': task.fields['caption'], 'is_ai_generated': task.fields['ai']})
        self._advance(task, 'processing', parent)
        self._wait_finished(task, [parent], IG_BAD_IMAGES)
        return self._publish_container(task, parent)

    def _advance(self, task, current, container=None):
        """처리 대기 상태로 바꾼다. 다른 곳에서 이미 정리한 작업이면 그만둔다."""
        columns = {} if container is None else {'remote_id': container}
        if not self.sns.move(task.job['id'], (current,), 'processing', **columns):
            raise _Stop('interrupted', SETTLED)

    def _ig_host(self):
        """연결 방식(인스타그램 로그인 / 통합 로그인)에 맞는 Graph API 주소."""
        graph = getattr(self.connect, 'instagram_graph', None)
        return graph() if callable(graph) else IG_HOST

    def _instagram_post(self, task, token, edge, body, timeout):
        """응답을 못 받으면 None."""
        try:
            return self.http('POST', '%s/%s/%s' % (self._ig_host(), task.job['account_id'], edge), headers={
                'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
                data=json.dumps(body).encode(), timeout=timeout)
        except sns_http_v06.NetError:
            return None

    def _instagram_get(self, node, field, token):
        """응답을 못 받으면 None. 주소에 토큰이 실린다."""
        try:
            return self.http('GET', '%s/%s?%s' % (self._ig_host(), node, urlencode({'fields': field, 'access_token': token})),
                             timeout=IG_QUERY_TIMEOUT)
        except sns_http_v06.NetError:
            return None

    def _create_container(self, task, body):
        """게시 전 단계라 실패하면 아무것도 게시되지 않는다."""
        token = self._authorize(task)
        self.sns.touch(task.job['id'])
        response = self._instagram_post(task, token, 'media', body, IG_CREATE_TIMEOUT)
        container = _instagram_id(response)
        if container:
            return container
        if response is None:
            raise _Stop('temporary', IG_TEMPORARY)
        raise _Stop(*_instagram_rejection(response))

    def _wait_finished(self, task, containers, error_note):
        """모든 컨테이너가 FINISHED 가 될 때까지 기다린다. 기다릴 때마다 작업 시각을 새로 적어,
        진행 중인 작업이 중단으로 판정되지 않게 한다."""
        token = self._authorize(task)
        pending = list(containers)
        for seconds in IG_WAITS:
            self.sleep(seconds)
            self.sns.touch(task.job['id'])
            for container in list(pending):
                response = self._instagram_get(container, 'status_code', token)
                if response is None or response.status >= 500:  # 다음 차례에 다시 묻는다
                    continue
                if 400 <= response.status:
                    raise _Stop(*_instagram_rejection(response))
                code = response.json().get('status_code') if response.status == 200 else None
                if code == 'FINISHED':
                    pending.remove(container)
                elif code == 'ERROR':
                    raise _Stop('media', error_note)
                elif code == 'EXPIRED':
                    raise _Stop('expired', IG_EXPIRED)
            if not pending:
                return
        raise _Stop('timeout', IG_TIMEOUT)

    def _publish_container(self, task, container):
        """media_publish 는 작업당 여기서 한 번만 보낸다. 결과를 모르면 컨테이너 상태만 묻는다."""
        token = self._start_publishing(task, 'processing')
        response = self._instagram_post(task, token, 'media_publish', {'creation_id': container}, SEND_TIMEOUT)
        media = _instagram_id(response)
        if media:
            link = self._permalink(media, token)
            return _result('done', note=IG_DONE if link else IG_DONE_NO_LINK, remote_id=media, link=link)
        if response is not None and 400 <= response.status < 500:
            return _result('failed', *_instagram_rejection(response))
        response = self._instagram_get(container, 'status_code', token)
        if response is not None and response.status == 200 and response.json().get('status_code') == 'PUBLISHED':
            return _result('done', note=IG_DONE_NO_LINK)
        return _result('unknown', 'unconfirmed', UNCONFIRMED)

    def _permalink(self, media, token):
        """게시는 이미 끝났다. 링크를 못 얻어도 결과는 바꾸지 않고 비워 둔다."""
        try:
            response = self._instagram_get(media, 'permalink', token)
            link = response.json().get('permalink') if response is not None and response.status == 200 else None
        except Exception as e:
            print('sns permalink failed: ' + type(e).__name__, flush=True)
            return ''
        return link if isinstance(link, str) and IG_PERMALINK.fullmatch(link) else ''

    # ---- 조회·정리 ----
    def _settle(self, job):
        """적지 못한 결과를 다시 적고, 다시 시작하기 전 서버가 남긴 작업을 판정한다."""
        pending = self._unsaved.get(job['id'])
        if pending:
            self._record(*pending)
            job = self.sns.job(job['id']) or job
        if (job['state'] in ACTIVE and job['instance'] != self.instance
                and self.sns.clock() - job['updated_at'] > STALE_SECONDS):
            state, note = ('failed', RESTARTED) if job['state'] == 'uploading' else ('unknown', INTERRUPTED)
            if self.sns.move(job['id'], (job['state'],), state, note=note):
                self._audit_state(job, state, 'interrupted')
            job = self.sns.job(job['id']) or job
        return job

    def _find(self, user, job_id):
        """본인 작업(최고관리자는 모든 작업). 남의 작업은 없는 것과 같게 답한다."""
        job = self.sns.job(job_id)
        if not job or (job['user_id'] != user['id'] and user['role'] != 'owner'):
            raise Error(NO_JOB, 404)
        return self._settle(job)

    def status(self, user, job_id):
        self.sns.store.require_access(user)
        return _public(self._find(user, job_id))

    def recent(self, user):
        self.sns.store.require_access(user)
        jobs = self.sns.jobs(None if user['role'] == 'owner' else user['id'])
        return [_public(self._settle(job)) for job in jobs]

    def posted(self, user):
        """올라간 게시물 목록. 최고관리자는 모든 사람의 것을, 나머지는 본인 것만 본다."""
        self.sns.store.require_access(user)
        owner = user['role'] == 'owner'
        rows = self.sns.posted(None if owner else user['id'])
        names = {}
        out = []
        for r in rows:
            item = {k: r[k] for k in ('id', 'provider', 'kind', 'title', 'created_at')}
            item['link'] = r['link'] if isinstance(r['link'], str) and r['link'].startswith('https://') else ''
            if owner:
                if r['user_id'] not in names:
                    u = self.sns.store.user(r['user_id'])
                    names[r['user_id']] = u['name'] if u else '이전 담당자'
                item['by'] = names[r['user_id']]
            out.append(item)
        return out

    def resolve(self, user, job_id):
        """담당자가 SNS 에서 올라가지 않았음을 확인했다. 그 뒤에는 같은 파일을 새로 올릴 수 있다."""
        self.sns.store.require_access(user)
        if not self.sns.enabled():
            raise Error(OFF, 503)
        job = self._find(user, job_id)
        if job['state'] != 'unknown' or not self.sns.move(job_id, ('unknown',), 'failed', note=NOT_POSTED):
            raise Error(NOT_UNKNOWN, 409)
        self._audit_state(job, 'failed', 'not_posted', actor=user['id'])
        return _public(self.sns.job(job_id))
