"""오래 걸리는 요청을 뒤에서 처리한다. 사이트 연결(Vercel)은 120초가 지나면 끊기 때문이다.
작업 기록은 서버 메모리에만 있어, 서버가 다시 시작되면 사라진다."""
import secrets
import sys
import threading
import time
import traceback

from auth_v06 import Error

KEEP_SECONDS = 3600
GONE = '작업을 찾지 못했어요. 서버가 다시 시작됐을 수 있어요. 화면을 새로고침해 결과가 저장됐는지 확인해 주세요.'
FAILED = '처리 중 오류가 발생했습니다. 다시 시도해 주세요.'


_current = threading.local()


def report(progress):
    """뒤에서 도는 작업 안에서 부르면, 끝나기 전에도 화면이 진행 상황(progress)을 볼 수 있다. 작업 밖에서는 아무 일도 하지 않는다."""
    owner = getattr(_current, 'job', None)
    if owner:
        jobs, job = owner
        with jobs._lock:
            if job['ended'] is None:
                job['out'] = {'state': 'running', 'progress': progress}


class Jobs:
    def __init__(self, clock=time.time):
        self._clock, self._lock, self._jobs = clock, threading.Lock(), {}

    def start(self, uid, work, kind='ai'):
        """work() 를 뒤에서 돌리고 작업 번호를 돌려준다. 한 사람은 종류(kind)마다 한 번에 하나만 돌린다.
        그래서 유튜브 영상을 만드는 동안 인스타그램을 만들 수 있지만, 같은 것을 두 번 눌러 두 번 만들지는 않는다."""
        job_id = secrets.token_urlsafe(18)
        with self._lock:
            old = self._clock() - KEEP_SECONDS
            for key in [k for k, j in self._jobs.items() if j['ended'] is not None and j['ended'] < old]:
                del self._jobs[key]
            if any(j['uid'] == uid and j.get('kind', 'ai') == kind and j['ended'] is None for j in self._jobs.values()):
                raise Error('이미 처리 중인 AI 작업이 있어요. 끝난 뒤 다시 시도해 주세요.', 409)
            job = self._jobs[job_id] = {'uid': uid, 'kind': kind, 'ended': None, 'out': {'state': 'running'}}

        def run():
            _current.job = (self, job)
            try:
                out = {'state': 'done', 'result': work()}
            except Error as e:
                out = {'state': 'error', 'error': str(e), 'status': getattr(e, 'status', 500)}
            except BaseException:
                traceback.print_exc(file=sys.stderr)   # 원인은 서버 기록에만 남긴다
                out = {'state': 'error', 'error': FAILED, 'status': 500}
            with self._lock:
                job['out'], job['ended'] = out, self._clock()

        threading.Thread(target=run, daemon=True).start()
        return job_id

    def get(self, uid, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job['uid'] != uid:
                raise Error(GONE, 404)
            return dict(job['out'])
