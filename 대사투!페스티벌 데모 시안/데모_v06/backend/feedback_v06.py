"""의견 보내기: 사용자가 쓰다가 불편한 점·오류·바라는 점을 보내고, 최고관리자가 확인함·반영함으로 상태를 바꾼다.
보낸 사람은 자기 의견과 상태만 본다. feedback 표를 읽을 수 없으면(PostgreSQL 에서 008_feedback.sql 실행 전)
이 기능만 503 으로 꺼지고 다른 기능은 그대로 둔다."""
from auth_v06 import Error, now

KINDS = ('inconvenient', 'error', 'wish')
STATUSES = ('new', 'seen', 'done')
MAX_TEXT, MAX_PAGE, MINE = 1000, 120, 20
OFF = '의견 보내기는 아직 준비 중이에요.'
COLUMNS = 'id,kind,text,page,status,created_at,updated_at'

# PostgreSQL 에서는 어댑터가 이 문장을 건너뛴다. 같은 구조를 supabase/008_feedback.sql 로 만든다.
SCHEMA = '''
CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,org_id TEXT NOT NULL,kind TEXT NOT NULL,text TEXT NOT NULL,page TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'new',created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS feedback_user ON feedback(user_id,id);
'''


class Feedback:
    def __init__(self, store):
        self.store, self._ready = store, False
        if not store.pg:  # PostgreSQL 은 서버 시작 때 표를 건드리지 않는다
            with store.db() as db:
                db.executescript(SCHEMA)

    def enabled(self):
        if not self._ready:
            try:
                with self.store.db() as db:
                    db.execute('SELECT 1 FROM feedback LIMIT 1').fetchone()
            except Exception:  # 성공만 기억한다. SQL 을 실행하면 서버를 다시 켜지 않아도 켜진다
                return False
            self._ready = True
        return True

    def _require_enabled(self):
        if not self.enabled():
            raise Error(OFF, 503)

    def send(self, u, b):
        self.store.require_access(u)
        self._require_enabled()
        kind, text = b.get('kind'), str(b.get('text') or '').strip()
        if kind not in KINDS:
            raise Error('의견 종류를 골라 주세요.')
        if not text:
            raise Error('내용을 적어 주세요.')
        if len(text) > MAX_TEXT:
            raise Error('내용은 %d자까지 쓸 수 있어요.' % MAX_TEXT)
        page = str(b.get('page') or '')[:MAX_PAGE]
        self.store.limit('feedback:' + str(u['id']), 10, 3600)
        at = now()
        with self.store.db() as db:
            fid = db.execute("INSERT INTO feedback(user_id,org_id,kind,text,page,status,created_at,updated_at) VALUES(?,?,?,?,?,'new',?,?) RETURNING id",
                             (u['id'], u['org_id'], kind, text, page, at, at)).fetchone()[0]
        return {'id': fid, 'kind': kind, 'text': text, 'page': page, 'status': 'new', 'created_at': at, 'updated_at': at}

    def mine(self, u):
        self.store.require_access(u)
        self._require_enabled()
        with self.store.db() as db:
            return [dict(r) for r in db.execute('SELECT ' + COLUMNS + ' FROM feedback WHERE user_id=? ORDER BY id DESC LIMIT ?', (u['id'], MINE))]

    def listing(self, owner):
        self.store.require_owner(owner)
        self._require_enabled()
        with self.store.db() as db:
            items = [dict(r) for r in db.execute('SELECT f.id,f.kind,f.text,f.page,f.status,f.created_at,f.updated_at,u.name AS user_name,o.name AS org_name '
                                                 'FROM feedback f LEFT JOIN users u ON u.id=f.user_id LEFT JOIN orgs o ON o.id=f.org_id ORDER BY f.id DESC LIMIT 500')]
            new = db.execute("SELECT count(*) FROM feedback WHERE status='new'").fetchone()[0]
        return {'items': items, 'new': new}

    def set_status(self, owner, fid, status):
        self.store.require_owner(owner)
        self._require_enabled()
        if status not in STATUSES:
            raise Error('상태를 확인해 주세요.')
        with self.store.db() as db:
            if db.execute('UPDATE feedback SET status=?,updated_at=? WHERE id=?', (status, now(), int(fid))).rowcount != 1:
                raise Error('의견을 찾지 못했어요.', 404)
        self.store.event(owner['id'], 'feedback_status', int(fid), status)
