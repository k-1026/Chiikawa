"""SNS 게시 작업: 요청 검사, 중복·동시 게시 막기, 백그라운드 전송, 상태 판정. 지금은 유튜브 영상만 게시한다.
게시되는 요청(마지막 전송)은 작업당 한 번만 보낸다. 결과를 모르면 unknown 으로 두고 다시 보내지 않으며,
done 은 SNS 가 ID 를 돌려줬을 때만이다. 보내기 직전에 게시 권한과 연결 계정을 다시 확인한다.
토큰·업로드 주소·바깥 서비스의 오류 문구는 작업 설명(note), 감사 기록, 로그에 넣지 않는다(note 는 정해 둔 문구뿐이다).

동시에 진행할 수 있는 작업 수는 이 서버 프로세스의 메모리로 센다. 서버가 다시 시작돼 남은 작업은 조회할 때 판정한다."""
import hashlib
import json
import re
import secrets
import threading
import time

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

BAD_REQUEST_ID = '작업 번호가 올바르지 않아요. 화면을 새로고침해 주세요.'
TAKEN_ID = '이미 사용 중인 작업 번호예요. 화면을 새로고침해 주세요.'
UNCONFIRMED_REQUEST = '게시할 계정을 확인한 뒤 업로드를 눌러 주세요.'
UNSUPPORTED = '아직 게시할 수 없는 종류예요. 지금은 유튜브 영상만 올릴 수 있어요.'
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


def fingerprint(provider, account_id, hashes):
    """같은 계정에 같은 내용을 두 번 올리지 않도록 비교하는 값. 파일 순서도 내용의 일부다."""
    return hashlib.sha256(json.dumps([provider, account_id, *hashes]).encode()).hexdigest()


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


def _daemon(function):
    threading.Thread(target=function, daemon=True).start()


class Publisher:
    def __init__(self, sns, connect, files, http, origin, sleep=time.sleep, spawn=_daemon, instance=None):
        self.sns, self.connect, self.files, self.http, self.origin = sns, connect, files, http, origin
        self.sleep, self.spawn = sleep, spawn
        self.instance = instance or secrets.token_hex(8)
        self._lock = threading.Lock()  # 같은 요청 확인부터 자리 잡기·작업 만들기까지 한 번에 하나
        self._running = {}             # 이 프로세스에서 진행 중인 작업 ID -> 사용자 ID
        self._unsaved = {}             # 저장소에 적지 못한 결과. 작업을 조회할 때 다시 적는다
        # (SNS, 종류) -> (파일 종류, 파일 수 범위, 입력 검사, 게시 흐름). 새 SNS 는 여기에 더한다.
        self._flows = {('youtube', 'video'): ('video', range(1, 2), _youtube_fields, self._youtube)}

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
            self._running.pop(task.job['id'], None)
            raise
        self._close(task, result)

    def _close(self, task, result):
        """파일을 지우고 결과를 적은 뒤 자리를 비운다."""
        try:
            try:
                self.files.delete([f['id'] for f in task.files])
            except Exception as e:  # 남은 파일은 24시간 뒤에 지워진다
                print('sns publish cleanup failed: ' + type(e).__name__, flush=True)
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
