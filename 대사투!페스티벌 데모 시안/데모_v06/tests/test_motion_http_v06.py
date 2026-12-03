"""동작 따라 하기 API 의 접근 조건과 연결. 임시 SQLite 를 쓰고, 힉스필드를 부르는 함수는 모두 바꿔 끼운다."""
import base64
import http.cookiejar
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import server_v06 as server
import motion_v06 as M
from auth_v06 import Error, Store, now, totp

ROUTES = ('file', 'list', 'prepare', 'confirm', 'refresh', 'delete')
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 32


def must_not_run(*args, **kw):
    raise AssertionError('부르면 안 된다')


class AllowedTests(unittest.TestCase):
    def test_motion_allowed(self):
        on = {'LOCAL_MOTION': '1'}
        for host, ip in (('localhost:8002', '127.0.0.1'), ('127.0.0.1:8002', '127.0.0.1'), ('localhost:8002', '::1')):
            self.assertTrue(server.motion_allowed(on, host, 8002, ip, False), (host, ip))
        for env, host, ip, public in (({}, 'localhost:8002', '127.0.0.1', False), ({'LOCAL_MOTION': '0'}, 'localhost:8002', '127.0.0.1', False),
                                      (on, 'x.vercel.app', '127.0.0.1', False), (on, 'localhost:9999', '127.0.0.1', False),
                                      (on, None, '127.0.0.1', False), (on, 'localhost:8002', '10.0.0.5', False),
                                      (on, 'localhost:8002', '', False), (on, 'localhost:8002', '127.0.0.1', True)):
            self.assertFalse(server.motion_allowed(env, host, 8002, ip, public), (env, host, ip, public))

    def test_settings_survive_copy_mistakes(self):
        with patch.dict(os.environ, {'LOCAL_MOTION': ' "1" ', 'LOCAL_MOTION_MODEL': 'LOCAL_MOTION_MODEL=haiku'}):
            server.clean_env()
            self.assertEqual((os.environ['LOCAL_MOTION'], os.environ['LOCAL_MOTION_MODEL']), ('1', 'haiku'))


class Client:
    def __init__(self, base):
        self.base, self.csrf = base, ''
        self.opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, path, body=None, extra=None):
        headers = {'Origin': self.base}
        if body is not None:
            headers.update({'Content-Type': 'application/json', 'X-CSRF-Token': self.csrf})
        headers.update(extra or {})
        request = Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
        try:
            with self.opener.open(request) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def cookie(self):
        return '; '.join(c.name + '=' + c.value for h in self.opener.handlers if isinstance(h, HTTPCookieProcessor) for c in h.cookiejar)


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.previous = server.STORE
        server.STORE = Store(Path(cls.tmp.name) / 'db.sqlite3')
        cls.srv = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        cls.srv.daemon_threads = True
        base = 'http://127.0.0.1:' + str(cls.srv.server_port)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.anonymous, cls.manager, cls.owner = Client(base), Client(base), Client(base)
        for client in (cls.anonymous, cls.manager, cls.owner):
            client.csrf = client.call('/api/me')[1]['csrf']
        user = server.STORE.provision_manager('시험담당', 'Manual-private-2026!')
        status, data = cls.manager.call('/api/login', {'employee_id': user['name'], 'password': 'Manual-private-2026!'})
        assert status == 200, data
        cls.manager.csrf = data['csrf']
        admin = server.STORE.provision_local_owner('시험관리자', 'Local-12345')
        server.STORE.confirm_owner(admin, totp(admin['totp_secret']))   # 인증 앱 등록을 마친 상태로 만든다
        status, data = cls.owner.call('/api/login', {'org_id': '', 'employee_id': '시험관리자', 'password': 'Local-12345'})
        assert status == 200, data
        cls.owner.csrf = data['csrf']
        status, data = cls.owner.call('/api/owner/login-confirm', {'code': totp(admin['totp_secret'], now() + 30)})
        assert status == 200, data
        cls.owner.csrf, cls.owner_id = data['csrf'], data['user']['id']

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        server.STORE = cls.previous

    def setUp(self):
        self.root = server.STORE.path.parent / 'motion'
        self.switch('1')
        # 어떤 테스트도 실제 claude·curl 을 부르지 않는다.
        for name in ('prepare', 'confirm', 'refresh'):
            patcher = patch.object(M, name, side_effect=must_not_run)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

    def switch(self, value):
        patcher = patch.dict(os.environ, {'LOCAL_MOTION': value})
        patcher.start()
        self.addCleanup(patcher.stop)

    def assert_all_404(self, client, extra=None):
        with patch.object(M, 'save_file', side_effect=must_not_run), patch.object(M, 'listing', side_effect=must_not_run), \
                patch.object(M, 'delete', side_effect=must_not_run):
            for route in ROUTES:
                self.assertEqual(client.call('/api/motion/' + route, {}, extra)[0], 404, route)

    def test_routes_are_404_when_off(self):
        self.switch('')
        self.assert_all_404(self.owner)

    def test_routes_are_404_for_other_accounts(self):
        self.assert_all_404(self.anonymous)
        self.assert_all_404(self.manager)

    def test_routes_are_404_through_a_tunnel_or_proxy(self):
        # 터널이 Host 를 localhost 로 바꿔 넘겨도, 중계 표시가 있으면 내 컴퓨터 접속으로 보지 않는다.
        for header in ('X-Forwarded-For', 'X-Forwarded-Host', 'Forwarded', 'CF-Connecting-IP'):
            self.assert_all_404(self.owner, {header: '203.0.113.9'})

    def test_unknown_motion_route_is_404(self):
        self.assertEqual(self.owner.call('/api/motion/other', {})[0], 404)
        self.assertEqual(self.owner.call('/api/motion/__init__', {})[0], 404)

    def test_owner_still_needs_csrf_and_same_origin(self):
        self.assertEqual(self.owner.call('/api/motion/list', {}, {'X-CSRF-Token': 'x'})[0], 403)
        self.assertEqual(self.owner.call('/api/motion/list', {}, {'Origin': 'https://evil.example'})[0], 403)

    def head_only(self, client, route, length):
        """본문은 보내지 않고 크기만 알린다. 답이 오면 서버가 본문을 읽지 않고 거절한 것이다."""
        port = self.srv.server_port
        head = ('POST /api/motion/%s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Type: application/json\r\nContent-Length: %d\r\n'
                'X-CSRF-Token: %s\r\nCookie: %s\r\nConnection: close\r\n\r\n') % (route, port, length, client.csrf, client.cookie())
        with socket.create_connection(('127.0.0.1', port), timeout=5) as connection:
            connection.sendall(head.encode())
            return int(connection.recv(200).split()[1])

    def test_big_body_is_rejected_before_reading(self):
        with patch.object(M, 'save_file', side_effect=must_not_run) as save:
            for client in (self.anonymous, self.manager):
                self.assertEqual(self.head_only(client, 'file', 60 * 1024 * 1024), 404)
            self.assertEqual(self.head_only(self.owner, 'file', 141 * 1024 * 1024), 413)
            self.assertEqual(self.head_only(self.owner, 'prepare', 1300000), 413)
        save.assert_not_called()

    def test_owner_uploads_a_file_bigger_than_the_usual_limit(self):
        raw = PNG + b'0' * (2 * 1024 * 1024)
        status, data = self.owner.call('/api/motion/file', {'kind': 'image', 'data': base64.b64encode(raw).decode()})
        self.assertEqual(status, 200, data)
        self.assertEqual((self.root / str(self.owner_id) / data['file_id']).read_bytes(), raw)

    def test_bad_file_data_is_400(self):
        for body in ({'kind': 'image'}, {'kind': 'image', 'data': 'not base64!!'}, {'kind': 'image', 'data': 5},
                     {'kind': 'audio', 'data': base64.b64encode(PNG).decode()}, {'kind': ['image'], 'data': ''}):
            self.assertEqual(self.owner.call('/api/motion/file', body)[0], 400, body)

    def test_each_route_passes_my_folder_and_id(self):
        job = {'id': 'a', 'state': 'ready'}
        for name in ('prepare', 'confirm', 'refresh'):
            mock = getattr(self, name)
            mock.side_effect, mock.return_value = None, job
            status, data = self.owner.call('/api/motion/' + name, {'id': 'a'})
            self.assertEqual((status, data), (200, {'job': job}), name)
            mock.assert_called_once_with(self.root, self.owner_id, {'id': 'a'})
        with patch.object(M, 'listing', return_value=[job]) as listing:
            self.assertEqual(self.owner.call('/api/motion/list', {}), (200, {'jobs': [job]}))
        listing.assert_called_once_with(self.root, self.owner_id)
        with patch.object(M, 'delete', return_value=[]) as delete:
            self.assertEqual(self.owner.call('/api/motion/delete', {'id': 'a'}), (200, {'jobs': []}))
        delete.assert_called_once_with(self.root, self.owner_id, {'id': 'a'})

    def test_job_error_reaches_the_screen_with_its_status(self):
        self.confirm.side_effect = Error('이미 보낸 작업이에요.', 409)
        self.assertEqual(self.owner.call('/api/motion/confirm', {'id': 'a'}), (409, {'error': '이미 보낸 작업이에요.'}))

    def get_raw(self, client, path, extra=None):
        request = Request(client.base + path, headers=dict({'Origin': client.base}, **(extra or {})))
        try:
            with client.opener.open(request) as response:
                return response.status, response.read(), response.headers
        except HTTPError as error:
            try:
                return error.code, error.read(), error.headers
            finally:
                error.close()

    def test_merged_video_is_served_only_to_the_local_owner(self):
        name = 'ab' * 16 + '.mp4'
        folder = self.root / str(self.owner_id)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b'0123456789')
        path = '/api/motion/video/' + name
        status, raw, headers = self.get_raw(self.owner, path)
        self.assertEqual((status, raw, headers['Content-Type']), (200, b'0123456789', 'video/mp4'))
        status, raw, headers = self.get_raw(self.owner, path, {'Range': 'bytes=2-4'})
        self.assertEqual((status, raw, headers['Content-Range']), (206, b'234', 'bytes 2-4/10'))
        for client, extra in ((self.anonymous, None), (self.manager, None), (self.owner, {'X-Forwarded-For': '203.0.113.9'})):
            self.assertIn(self.get_raw(client, path, extra)[0], (401, 403, 404))
        for bad in ('/api/motion/video/' + 'cd' * 16 + '.mp4', '/api/motion/video/..%2Fjobs.json', '/api/motion/video/jobs.json'):
            self.assertEqual(self.get_raw(self.owner, bad)[0], 404, bad)
        self.switch('')
        self.assertEqual(self.get_raw(self.owner, path)[0], 404)

    def test_status_flag(self):
        self.assertIs(self.owner.call('/api/status')[1]['features']['local_motion'], True)
        self.assertIs(self.owner.call('/api/status', extra={'X-Forwarded-For': '203.0.113.9'})[1]['features']['local_motion'], False)
        self.switch('')
        self.assertIs(self.owner.call('/api/status')[1]['features']['local_motion'], False)


if __name__ == '__main__':
    unittest.main()
