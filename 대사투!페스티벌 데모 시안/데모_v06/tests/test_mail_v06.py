"""인증 메일 발송 시험. 실제 메일은 보내지 않는다. 가짜 Apps Script 서버를 이 컴퓨터에 띄워 302 흐름까지 확인한다."""
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, build_opener, ProxyHandler

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import mail_v06
from auth_v06 import Store, Error

URL = 'https://script.google.com/macros/s/AKfy_test-123/exec'
ENV = {'EMAIL_SCRIPT_URL': URL, 'EMAIL_SCRIPT_SECRET': 's' * 32}


def reply(data):
    def opener(request, timeout):
        opener.sent = (request.full_url, request.get_method(), json.loads(request.data))
        return io.BytesIO(json.dumps(data).encode())
    return opener


class Mail(unittest.TestCase):
    def test_only_apps_script_address_and_long_secret_are_accepted(self):
        self.assertTrue(mail_v06.script_configured(ENV))
        for bad in ['http://script.google.com/macros/s/a/exec', 'https://evil.example/macros/s/a/exec',
                    'https://script.google.com.evil.example/macros/s/a/exec', URL + '?x=1', '']:
            self.assertFalse(mail_v06.script_configured(dict(ENV, EMAIL_SCRIPT_URL=bad)), bad)
        self.assertFalse(mail_v06.script_configured(dict(ENV, EMAIL_SCRIPT_SECRET='short')))

    def test_sends_only_address_and_code(self):
        opener = reply({'ok': True})
        mail_v06.send_code('a@korea.kr', '123456', opener=opener, env=ENV)
        self.assertEqual(opener.sent, (URL, 'POST', {'secret': 's' * 32, 'to': 'a@korea.kr', 'code': '123456'}))

    def test_rejection_and_connection_errors_hide_private_values(self):
        def broken(request, timeout):
            raise OSError('a@korea.kr 123456 ' + 's' * 32)
        for opener in [reply({'ok': False, 'error': 'denied'}), reply({'ok': False, 'error': 'a@korea.kr 123456'}), reply([1]), broken]:
            with self.assertRaises(mail_v06.MailError) as e:
                mail_v06.send_code('a@korea.kr', '123456', opener=opener, env=ENV)
            for private in ['a@korea.kr', '123456', 's' * 32, URL]:
                self.assertNotIn(private, str(e.exception))

    def test_redirect_is_followed_with_get_and_secret_is_not_resent(self):
        seen = []

        class Fake(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                seen.append(('POST', self.path, self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(302); self.send_header('Location', '/echo'); self.end_headers()
            def do_GET(self):
                seen.append(('GET', self.path, self.rfile.read(int(self.headers.get('Content-Length') or 0))))
                out = b'{"ok": true}'
                self.send_response(200); self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)
        srv = ThreadingHTTPServer(('127.0.0.1', 0), Fake)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        local = build_opener(ProxyHandler({}))

        def opener(request, timeout):  # 구글 주소 대신 가짜 서버로 보낸다
            return local.open(Request('http://127.0.0.1:%d/exec' % srv.server_port, data=request.data, method='POST', headers=dict(request.header_items())), timeout=timeout)
        mail_v06.send_code('a@korea.kr', '123456', opener=opener, env=ENV)
        self.assertEqual([(m, p) for m, p, _ in seen], [('POST', '/exec'), ('GET', '/echo')])
        self.assertEqual(seen[1][2], b'')


class SignupFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, ENV); self.env.start(); self.addCleanup(self.env.stop)
        for key in ['SMTP_HOST', 'SMTP_FROM']:
            os.environ.pop(key, None)
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        with self.store.db() as db:
            db.execute("UPDATE orgs SET domains='[\"korea.kr\"]' WHERE id='daegu'")
        self.user = self.store.register({'org_id': 'daegu', 'employee_id': 'E100', 'name': '김담당', 'method': 'email',
                                         'contact': 'kim@korea.kr', 'password': 'long-password-123', 'consent': True})

    def test_code_sent_through_script_verifies_the_account(self):
        self.assertTrue(self.store.status()['providers']['email'])
        got = {}
        with patch.object(mail_v06, 'send_code', lambda to, code: got.update(to=to, code=code)):
            self.assertTrue(self.store.send_code(self.user)['sent'])
        self.assertEqual(got['to'], 'kim@korea.kr')
        self.assertRegex(got['code'], r'^\d{6}$')
        self.assertTrue(self.store.verify(self.user, got['code'])['verified'])

    def test_failed_send_can_be_retried_at_once(self):
        def fail(to, code):
            raise mail_v06.MailError('x')
        with patch.object(mail_v06, 'send_code', fail), self.assertRaises(Error) as e:
            self.store.send_code(self.user)
        self.assertEqual(e.exception.status, 503)
        with self.store.db() as db:
            detail = db.execute("SELECT detail FROM audit WHERE action='verification_delivery_failed'").fetchone()[0]
        self.assertEqual(detail, 'x')
        with patch.object(mail_v06, 'send_code', lambda *a: None):
            self.assertTrue(self.store.send_code(self.user)['sent'])

    def make_owner(self):
        with self.store.db() as db:
            db.execute("UPDATE users SET role='owner',verified=1,status='approved' WHERE id=?", (self.user['id'],))
        return self.store.user(self.user['id'])

    def test_owner_can_send_a_test_mail_without_creating_an_account(self):
        owner = self.make_owner()
        got = {}
        with patch.object(mail_v06, 'send_code', lambda to, code: got.update(to=to, code=code)):
            result = self.store.mail_test(owner, ' Me+test@Gmail.com ')
        self.assertEqual(got['to'], 'me+test@gmail.com')
        self.assertEqual(result, {'sent': True, 'code': got['code']})
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM users').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT count(*) FROM challenges').fetchone()[0], 0)
            rows = [tuple(r) for r in db.execute("SELECT action,detail FROM audit WHERE action LIKE 'mail_test%'")]
        self.assertEqual(rows, [('mail_test_sent', '')])

    def test_test_mail_is_refused_for_non_owner_and_bad_address(self):
        calls = []
        with patch.object(mail_v06, 'send_code', lambda *a: calls.append(a)):
            with self.assertRaises(Error):
                self.store.mail_test(self.user, 'me@gmail.com')
            owner = self.make_owner()
            for bad in ['', 'me', 'a b@gmail.com', 'a@gmail.com,b@gmail.com', None]:
                with self.assertRaises(Error, msg=bad):
                    self.store.mail_test(owner, bad)
        self.assertEqual(calls, [])

    def test_test_mail_shows_safe_reason_and_is_limited(self):
        owner = self.make_owner()

        def fail(to, code):
            raise mail_v06.MailError('메일 발송이 거절됐습니다 (denied)')
        with patch.object(mail_v06, 'send_code', fail):
            for _ in range(5):
                with self.assertRaises(Error) as e:
                    self.store.mail_test(owner, 'me@gmail.com')
                self.assertIn('denied', str(e.exception))
                self.assertEqual(e.exception.status, 502)
            with self.assertRaises(Error) as e:
                self.store.mail_test(owner, 'me@gmail.com')
        self.assertEqual(e.exception.status, 429)

    def join(self, org, eid, contact):
        return self.store.register({'org_id': org, 'employee_id': eid, 'name': '박시험', 'method': 'email',
                                    'contact': contact, 'password': 'long-password-123', 'consent': True})

    def set_test_domains(self, domains):
        with self.store.db() as db:
            db.execute('UPDATE orgs SET domains=? WHERE id=?', (json.dumps(domains), '_mailtest'))

    def test_saved_test_domain_allows_signup_to_any_org_until_cleared(self):
        self.assertEqual(self.store.test_domains(), [])
        for org in ['daegu', 'dgfca']:
            with self.assertRaises(Error):
                self.join(org, 'T1', 'me@gmail.com')
        self.set_test_domains(['gmail.com'])
        self.assertEqual(self.store.test_domains(), ['gmail.com'])
        for org in ['daegu', 'dgfca']:      # 도메인이 있는 기관과 비어 있는 기관 모두
            user = self.join(org, 'T1', 'me@gmail.com')
            self.assertEqual((user['status'], user['verified']), ('pending', 0))
        self.join('daegu', 'T2', 'lee@korea.kr')      # 원래 기관 도메인은 그대로
        with self.assertRaises(Error):
            self.join('daegu', 'T3', 'me@naver.com')
        self.set_test_domains([])
        with self.assertRaises(Error):
            self.join('daegu', 'T4', 'me@gmail.com')

    def test_test_domain_signup_is_marked_in_audit_and_row_is_hidden(self):
        self.set_test_domains(['gmail.com'])
        status = self.store.status()
        self.assertNotIn('_mailtest', [o['id'] for o in status['orgs']])
        self.assertNotIn('gmail.com', json.dumps(status))
        self.join('daegu', 'T5', 'me@gmail.com')
        with self.store.db() as db:
            detail = db.execute("SELECT detail FROM audit WHERE action='registration' ORDER BY id DESC LIMIT 1").fetchone()[0]
        self.assertIn('테스트 도메인', detail)
        with self.assertRaises(Error):
            self.join('_mailtest', 'T6', 'me@gmail.com')


if __name__ == '__main__':
    unittest.main()
