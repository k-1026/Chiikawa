"""SNS 게시용 저장소: 연결 계정(토큰은 암호화), 게시 권한, 연결용 일회용 state, 게시 작업.
SNS_TOKEN_KEY 가 없거나 틀리거나, 표 네 개를 읽을 수 없으면(PostgreSQL 에서 007_sns.sql 실행 전) 기능 전체가 꺼진다.
꺼진 동안에는 읽기는 빈 값을, 게시 권한은 False 를 돌려주고 쓰기는 503 으로 거절해 다른 기능에 영향을 주지 않는다."""
import json
import os
import secrets

from auth_v06 import Error, now, digest

try:
    from cryptography.fernet import Fernet
except ImportError:  # 패키지가 없는 환경에서도 서버의 다른 기능은 떠야 한다
    Fernet = None

TABLES = ('sns_accounts', 'sns_posters', 'sns_states', 'sns_jobs')
ACTIVE = ('uploading', 'processing', 'publishing')
STATES = ACTIVE + ('done', 'failed', 'unknown')
STATE_SECONDS = 600
TITLE_MAX = 100
OFF = 'SNS 게시 기능이 아직 준비되지 않았어요. 최고관리자에게 문의해 주세요.'
BAD_STATE = '연결 요청이 만료됐거나 올바르지 않아요. 계정 연결을 처음부터 다시 해 주세요.'

# PostgreSQL 에서는 어댑터가 이 문장을 건너뛴다. 같은 구조를 supabase/007_sns.sql 로 만든다.
SCHEMA = '''
CREATE TABLE IF NOT EXISTS sns_accounts(provider TEXT PRIMARY KEY,account_id TEXT NOT NULL,name TEXT NOT NULL,secret TEXT NOT NULL,expires_at INTEGER NOT NULL,refreshed_at INTEGER NOT NULL,connected_by INTEGER NOT NULL,connected_at INTEGER NOT NULL,needs_reconnect INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sns_posters(user_id INTEGER PRIMARY KEY,granted_by INTEGER NOT NULL,granted_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sns_states(state TEXT PRIMARY KEY,provider TEXT NOT NULL,user_id INTEGER NOT NULL,session TEXT NOT NULL,code TEXT NOT NULL DEFAULT '',expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sns_jobs(id TEXT PRIMARY KEY,user_id INTEGER NOT NULL,provider TEXT NOT NULL,kind TEXT NOT NULL,account_id TEXT NOT NULL,state TEXT NOT NULL,fingerprint TEXT NOT NULL,remote_id TEXT NOT NULL DEFAULT '',link TEXT NOT NULL DEFAULT '',note TEXT NOT NULL DEFAULT '',instance TEXT NOT NULL,created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL);
'''


def _marks(values):
    return ','.join('?' * len(values))


def _require_free(db, fingerprint):
    busy = ACTIVE + ('unknown',)
    if db.execute('SELECT 1 FROM sns_jobs WHERE fingerprint=? AND state IN (' + _marks(busy) + ')', (fingerprint, *busy)).fetchone():
        raise Error('같은 파일의 게시가 진행 중이거나 결과 확인이 필요해요. 최근 작업과 SNS 계정을 먼저 확인해 주세요.', 409)


class Sns:
    def __init__(self, store, env=None, clock=now):
        self.store, self.clock = store, clock
        env = os.environ if env is None else env
        try:
            self._fernet = Fernet(str(env.get('SNS_TOKEN_KEY') or '').strip())
        except Exception:  # 키가 없거나 형식이 틀림. 키 값은 어디에도 남기지 않는다
            self._fernet = None
        self._ready = False
        self._titles = None   # sns_jobs.title 칸이 있는지(PostgreSQL 은 009_sns_title.sql 을 실행해야 생긴다)
        if not store.pg:  # PostgreSQL 은 서버 시작 때 이 표를 건드리지 않는다
            with store.db() as db:
                db.executescript(SCHEMA)
                if 'title' not in [r[1] for r in db.execute('PRAGMA table_info(sns_jobs)')]:
                    db.execute("ALTER TABLE sns_jobs ADD COLUMN title TEXT NOT NULL DEFAULT ''")

    # ---- 켜짐 여부 ----
    def enabled(self):
        if self._fernet is None:
            return False
        if not self._ready:
            try:
                with self.store.db() as db:
                    for table in TABLES:
                        db.execute('SELECT 1 FROM ' + table + ' LIMIT 1').fetchone()
            except Exception:  # 성공만 기억한다. SQL 을 실행하면 서버를 다시 켜지 않아도 켜진다
                return False
            self._ready = True
        return True

    def _require_enabled(self):
        if not self.enabled():
            raise Error(OFF, 503)

    def _encrypt(self, text):
        return self._fernet.encrypt(text.encode()).decode()

    def _decrypt(self, text):
        return self._fernet.decrypt(text.encode()).decode()

    # ---- 연결 계정 ----
    def save_account(self, provider, account_id, name, tokens, expires_at, by):
        self._require_enabled()
        secret = self._encrypt(json.dumps(tokens))
        at = self.clock()
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM sns_accounts WHERE provider=?', (provider,))
            db.execute('INSERT INTO sns_accounts(provider,account_id,name,secret,expires_at,refreshed_at,connected_by,connected_at,needs_reconnect) VALUES(?,?,?,?,?,?,?,?,0)',
                       (provider, str(account_id), str(name), secret, int(expires_at), at, by, at))

    def account(self, provider):
        """tokens 는 복호화한 값이므로 화면 응답이나 기록에 그대로 넣지 않는다."""
        if not self.enabled():
            return None
        with self.store.db() as db:
            row = db.execute('SELECT * FROM sns_accounts WHERE provider=?', (provider,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result['needs_reconnect'] = bool(result['needs_reconnect'])
        try:
            result['tokens'] = json.loads(self._decrypt(result['secret']))
        except Exception:  # 키가 바뀌었거나 값이 깨짐
            result['tokens'], result['needs_reconnect'] = {}, True
        return result

    def public_account(self, provider):
        a = self.account(provider)
        if not a:
            return {'connected': False, 'name': '', 'account_id': '', 'needs_reconnect': False, 'expires_at': 0}
        return {'connected': True, **{k: a[k] for k in ('name', 'account_id', 'needs_reconnect', 'expires_at')}}

    def update_tokens(self, provider, tokens, expires_at, expected_secret=None):
        """바꿨으면 True. expected_secret(account()['secret'])을 주면 저장 값이 그대로일 때만 바꿔,
        갱신하는 사이에 다시 연결한 계정을 덮어쓰지 않는다."""
        self._require_enabled()
        secret = self._encrypt(json.dumps(tokens))
        return self._change_account('secret=?,expires_at=?,refreshed_at=?', (secret, int(expires_at), self.clock()), provider, expected_secret)

    def mark_reconnect(self, provider, expected_secret=None):
        """바꿨으면 True. expected_secret 의 뜻은 update_tokens 와 같다."""
        self._require_enabled()
        return self._change_account('needs_reconnect=1', (), provider, expected_secret)

    def _change_account(self, assignments, values, provider, expected_secret):
        where, args = ' WHERE provider=?', [provider]
        if expected_secret is not None:
            where += ' AND secret=?'
            args.append(expected_secret)
        with self.store.db() as db:
            return db.execute('UPDATE sns_accounts SET ' + assignments + where, (*values, *args)).rowcount == 1

    def delete_account(self, provider):
        self._require_enabled()
        with self.store.db() as db:
            db.execute('DELETE FROM sns_accounts WHERE provider=?', (provider,))

    # ---- 게시 권한 ----
    def set_poster(self, owner, user_id, allowed):
        self.store.require_owner(owner)
        self._require_enabled()
        if type(user_id) is not int or type(allowed) is not bool:
            raise Error('게시 권한을 바꿀 사용자와 켜기·끄기를 확인해 주세요.')
        if not self.store.user(user_id):
            raise Error('사용자를 찾을 수 없어요.', 404)
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM sns_posters WHERE user_id=?', (user_id,))
            if allowed:
                db.execute('INSERT INTO sns_posters(user_id,granted_by,granted_at) VALUES(?,?,?)', (user_id, owner['id'], self.clock()))

    def can_post(self, user):
        if not user or not self.enabled():
            return False
        # 게시 도중의 정지·권한 해제를 놓치지 않도록 넘겨받은 값 대신 지금 저장된 사용자를 본다.
        fresh = self.store.user(user['id'])
        if fresh and fresh.get('agency'):
            return False   # 외주업체 계정은 기관 공식 SNS 에 올리지 않는다
        try:
            self.store.require_access(fresh)
        except Error:
            return False
        if fresh['role'] == 'owner':
            return True
        with self.store.db() as db:
            return bool(db.execute('SELECT 1 FROM sns_posters WHERE user_id=?', (fresh['id'],)).fetchone())

    def require_poster(self, user):
        self.store.require_access(user)
        self._require_enabled()
        if not self.can_post(user):
            raise Error('SNS 게시 권한이 필요해요. 최고관리자에게 요청해 주세요.', 403)
        return user

    # ---- 계정 연결용 일회용 state ----
    def create_state(self, provider, user_id, session_digest):
        self._require_enabled()
        state = secrets.token_urlsafe(32)
        with self.store.db() as db:
            db.execute('DELETE FROM sns_states WHERE expires_at<=?', (self.clock(),))
            db.execute("INSERT INTO sns_states(state,provider,user_id,session,code,expires_at) VALUES(?,?,?,?,'',?)",
                       (digest(state), provider, user_id, session_digest, self.clock() + STATE_SECONDS))
        return state

    def put_code(self, provider, state, code):
        """콜백에서 받은 코드를 한 번만 담는다."""
        self._require_enabled()
        if not state or not code:
            return False
        with self.store.db() as db:
            cur = db.execute("UPDATE sns_states SET code=? WHERE state=? AND provider=? AND code='' AND expires_at>?",
                             (self._encrypt(str(code)), digest(str(state)), provider, self.clock()))
            return cur.rowcount == 1

    def take_state(self, state, user_id, session_digest):
        """(provider, code) 를 돌려주고 state 를 지운다. 코드가 아직 없으면 None 이고 state 는 남는다."""
        self._require_enabled()
        key = digest(str(state))
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM sns_states WHERE state=? AND expires_at>?', (key, self.clock())).fetchone()
            if not row or row['user_id'] != user_id or row['session'] != session_digest:
                raise Error(BAD_STATE)
            if not row['code']:
                return None
            db.execute('DELETE FROM sns_states WHERE state=?', (key,))
        try:
            return row['provider'], self._decrypt(row['code'])
        except Exception:
            raise Error(BAD_STATE) from None

    # ---- 게시 작업 ----
    def create_job(self, job_id, user_id, provider, kind, account_id, fingerprint, instance):
        """(작업, 새로 만들었는지). 같은 ID 는 다시 만들지 않고, 같은 내용이 진행 중이거나 결과를 모르면 거절한다."""
        self._require_enabled()
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM sns_jobs WHERE id=?', (job_id,)).fetchone()
            if old:
                if old['user_id'] != user_id:
                    raise Error('이미 사용 중인 작업 번호예요. 화면을 새로고침해 주세요.', 409)
                return dict(old), False
            _require_free(db, fingerprint)
            at = self.clock()
            db.execute('INSERT INTO sns_jobs(id,user_id,provider,kind,account_id,state,fingerprint,instance,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                       (job_id, user_id, provider, kind, account_id, 'uploading', fingerprint, instance, at, at))
            return dict(db.execute('SELECT * FROM sns_jobs WHERE id=?', (job_id,)).fetchone()), True

    def check_free(self, fingerprint):
        """같은 내용이 진행 중이거나 결과를 모르면 409. 작업은 만들지 않는다."""
        self._require_enabled()
        with self.store.db() as db:
            _require_free(db, fingerprint)

    def job(self, job_id):
        if not self.enabled():
            return None
        with self.store.db() as db:
            row = db.execute('SELECT * FROM sns_jobs WHERE id=?', (job_id,)).fetchone()
        return dict(row) if row else None

    def jobs(self, user_id, limit=20):
        """user_id 가 None 이면 모든 사용자의 작업."""
        if not self.enabled():
            return []
        where, args = ('', ()) if user_id is None else (' WHERE user_id=?', (user_id,))
        with self.store.db() as db:
            rows = db.execute('SELECT * FROM sns_jobs' + where + ' ORDER BY created_at DESC,id DESC LIMIT ?', (*args, limit)).fetchall()
        return [dict(r) for r in rows]

    def has_titles(self):
        """제목 칸이 있으면 True. 없으면(SQL 실행 전) 제목 없이 게시·목록이 그대로 동작한다. 있는 것만 기억한다."""
        if not self._titles:
            try:
                with self.store.db() as db:
                    db.execute('SELECT title FROM sns_jobs LIMIT 1').fetchone()
                self._titles = True
            except Exception:
                return False
        return True

    def set_title(self, job_id, title):
        """게시물 제목(목록에 보일 이름)을 적는다. 칸이 없거나 적지 못해도 게시는 막지 않는다."""
        title = ' '.join(str(title or '').split())[:TITLE_MAX]
        if not title or not self.enabled() or not self.has_titles():
            return False
        try:
            with self.store.db() as db:
                return db.execute('UPDATE sns_jobs SET title=? WHERE id=?', (title, job_id)).rowcount == 1
        except Exception as e:
            print('sns title save failed: ' + type(e).__name__, flush=True)
            return False

    def posted(self, user_id, limit=100):
        """올라간(done) 게시물만, 최근 것부터. user_id 가 None 이면 모든 사용자."""
        if not self.enabled():
            return []
        where, args = ' WHERE state=?', ('done',)
        if user_id is not None:
            where, args = where + ' AND user_id=?', args + (user_id,)
        cols = 'id,user_id,provider,kind,link,created_at' + (',title' if self.has_titles() else '')
        with self.store.db() as db:
            rows = db.execute('SELECT ' + cols + ' FROM sns_jobs' + where + ' ORDER BY created_at DESC,id DESC LIMIT ?', (*args, limit)).fetchall()
        return [{'title': '', **dict(r)} for r in rows]

    def move(self, job_id, expect, state, **fields):
        """지금 상태가 expect 중 하나일 때만 바꾼다. 바꿨으면 True."""
        self._require_enabled()
        if state not in STATES or set(fields) - {'remote_id', 'link', 'note'}:  # 열 이름은 SQL 에 그대로 들어간다
            raise ValueError('unsupported job change')
        if not expect:
            return False
        values = {'state': state, 'updated_at': self.clock(), **fields}
        with self.store.db() as db:
            cur = db.execute('UPDATE sns_jobs SET ' + ','.join(k + '=?' for k in values) + ' WHERE id=? AND state IN (' + _marks(expect) + ')',
                             (*values.values(), job_id, *expect))
            return cur.rowcount == 1

    def touch(self, job_id):
        self._require_enabled()
        with self.store.db() as db:
            db.execute('UPDATE sns_jobs SET updated_at=? WHERE id=?', (self.clock(), job_id))
