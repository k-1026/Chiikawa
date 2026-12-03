"""의견 보내기: 사용자가 불편·오류·바라는 점을 보내고 처리 상태를 본다. 최고관리자만 상태를 바꾼다."""
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from auth_v06 import Store, Error, password_hash, now
from feedback_v06 import Feedback


class FeedbackStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        self.fb = Feedback(self.store)
        self.a = self.store.provision_manager('김담당', 'manager-pass-123')
        self.b = self.store.provision_manager('이담당', 'manager-pass-456')
        self.owner = self.person('최고', 'owner')

    def tearDown(self):
        self.tmp.cleanup()

    def person(self, name, role):
        with self.store.db() as db:
            uid = db.execute("INSERT INTO users(org_id,employee_id,name,password,role,status,method,contact,verified,consent_at,created_at) VALUES(?,?,?,?,?,'approved','email','',1,?,?)",
                             (role, name, name, password_hash('long-password-123'), role, now(), now())).lastrowid
        return self.store.user(uid)

    def error(self, status, call, *args):
        with self.assertRaises(Error) as c:
            call(*args)
        self.assertEqual(c.exception.status, status)
        return str(c.exception)

    def clear_rates(self):
        with self.store.db() as db:
            db.execute('DELETE FROM rates')

    def audit(self):
        with self.store.db() as db:
            return [dict(r) for r in db.execute('SELECT * FROM audit')]

    def test_send_and_mine_only_own(self):
        self.fb.send(self.a, {'kind': 'inconvenient', 'text': '버튼이 작아요', 'page': 'chat'})
        self.fb.send(self.b, {'kind': 'wish', 'text': '엑셀 내보내기', 'page': 'final'})
        mine = self.fb.mine(self.a)
        self.assertEqual(len(mine), 1)
        self.assertEqual((mine[0]['kind'], mine[0]['text'], mine[0]['page'], mine[0]['status']), ('inconvenient', '버튼이 작아요', 'chat', 'new'))

    def test_rejects_bad_kind_and_empty_or_long_text(self):
        self.error(400, self.fb.send, self.a, {'kind': 'x', 'text': '내용'})
        self.error(400, self.fb.send, self.a, {'kind': 'error', 'text': '   '})
        self.error(400, self.fb.send, self.a, {'kind': 'error', 'text': '가' * 1001})
        self.assertEqual(len(self.fb.send(self.a, {'kind': 'error', 'text': '가' * 1000})['text']), 1000)

    def test_page_is_trimmed(self):
        self.assertEqual(len(self.fb.send(self.a, {'kind': 'wish', 'text': '좋아요', 'page': 'p' * 300})['page']), 120)

    def test_mine_keeps_latest_20(self):
        for i in range(25):
            self.clear_rates()
            self.fb.send(self.a, {'kind': 'wish', 'text': '의견 %d' % i})
        mine = self.fb.mine(self.a)
        self.assertEqual(len(mine), 20)
        self.assertEqual(mine[0]['text'], '의견 24')

    def test_rate_limit_10_per_hour(self):
        for i in range(10):
            self.fb.send(self.a, {'kind': 'wish', 'text': '의견 %d' % i})
        self.error(429, self.fb.send, self.a, {'kind': 'wish', 'text': '하나 더'})

    def test_owner_changes_status_and_it_is_logged(self):
        item = self.fb.send(self.a, {'kind': 'error', 'text': '저장이 안 돼요'})
        self.fb.set_status(self.owner, item['id'], 'seen')
        self.assertEqual(self.fb.mine(self.a)[0]['status'], 'seen')
        log = [e for e in self.audit() if e['action'] == 'feedback_status']
        self.assertEqual((log[0]['actor'], log[0]['target'], log[0]['detail']), (self.owner['id'], item['id'], 'seen'))

    def test_non_owner_cannot_change_status(self):
        item = self.fb.send(self.a, {'kind': 'error', 'text': '저장이 안 돼요'})
        self.error(403, self.fb.set_status, self.b, item['id'], 'done')
        self.assertEqual(self.fb.mine(self.a)[0]['status'], 'new')

    def test_unknown_id_or_status(self):
        item = self.fb.send(self.a, {'kind': 'error', 'text': '저장이 안 돼요'})
        self.error(404, self.fb.set_status, self.owner, 9999, 'seen')
        self.error(400, self.fb.set_status, self.owner, item['id'], 'closed')

    def test_listing_counts_new(self):
        items = [self.fb.send(self.a, {'kind': 'wish', 'text': '의견 %d' % i}) for i in range(3)]
        self.fb.set_status(self.owner, items[0]['id'], 'done')
        data = self.fb.listing(self.owner)
        self.assertEqual(data['new'], 2)
        self.assertEqual(len(data['items']), 3)
        self.assertEqual(data['items'][0]['text'], '의견 2')
        self.assertEqual(data['items'][0]['user_name'], '김담당')
        self.assertIn('org_name', data['items'][0])

    def test_listing_needs_owner(self):
        self.error(403, self.fb.listing, self.a)

    def test_off_when_table_missing(self):
        with self.store.db() as db:
            db.execute('DROP TABLE feedback')
        fresh = Feedback.__new__(Feedback)
        fresh.store, fresh._ready = self.store, False
        self.assertFalse(fresh.enabled())
        self.error(503, fresh.send, self.a, {'kind': 'wish', 'text': '좋아요'})


if __name__ == '__main__':
    unittest.main()
