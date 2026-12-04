"""외부 서비스를 부르지 않는다. 모든 요청은 가짜 opener 가 받는다."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import threading
import unittest
from unittest import mock
from http.client import IncompleteRead
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request

from spike.marketing_video import higgs, run
from spike.marketing_video.analyze import API_URL, ApiError
from spike.marketing_video.higgs import Client, open_no_redirect, payload
from spike.marketing_video.tests.test_analyze import response_with, timeline

KEY_ID = 'hf-id-not-real-111'
SECRET = 'hf-secret-not-real-222'
GEMINI_KEY = 'gemini-not-real-333'
BASE = 'https://api.higgsfield.ai'
MODEL_URL = BASE + '/bytedance/seedance-2.5/reference-to-video'
ESTIMATE_URL = BASE + '/estimate/bytedance/seedance-2.5/reference-to-video'
STATUS_URL = BASE + '/requests/req-1/status'
VIDEO_URL = 'https://cdn.example.invalid/out.mp4'
VID = 'abcdefghijk'
MAPPING = 'Reference image 1 shows Daekimi. Reference image 2 shows Oejimong. Never mix their features.'
ENV = {'HF_API_KEY_ID': f' {KEY_ID}\n', 'HF_API_KEY_SECRET': f'{SECRET} ',
       'GEMINI_API_KEY': f'{GEMINI_KEY}\n', 'GEMINI_MODEL': ' base-model '}


def reply(obj):
    return io.BytesIO(json.dumps(obj).encode())


def http_error(status, body):
    return HTTPError('https://example.invalid', status, 'error', {}, io.BytesIO(body.encode()))


def done(status='completed'):
    result = {'status': status, 'request_id': 'req-1'}
    if status == 'completed':
        result['video'] = {'url': VIDEO_URL}
    if status == 'failed':
        result['error'] = 'boom'
    return result


class FakeService:
    """받은 요청을 기록한다. 대기열에 넣은 것(응답 객체 또는 예외)이 기본 응답보다 먼저다."""

    def __init__(self):
        self.requests = []
        self.queued = {}
        self.uploads = 0
        self.on_submit = None

    def queue(self, url, *items):
        self.queued.setdefault(url, []).extend(items)

    def __call__(self, request, timeout=None):
        url, method = request.full_url, request.get_method()
        self.requests.append(request)
        if url == MODEL_URL and self.on_submit:
            self.on_submit()
        if self.queued.get(url):
            item = self.queued[url].pop(0)
            if isinstance(item, BaseException):
                raise item
            return reply(item) if isinstance(item, dict) else item
        if url == BASE + '/files/generate-upload-url':
            self.uploads += 1
            n = self.uploads
            return reply({'public_url': f'https://files.example.invalid/{n}.png',
                          'upload_url': f'https://upload.example.invalid/{n}?sig=x',
                          'upload_headers': {'Content-Type': 'image/png', 'x-amz-meta-a': 'b'}})
        if method == 'PUT':
            return io.BytesIO(b'')
        if url == ESTIMATE_URL:
            return reply({'usd': '1.18'})
        if url == MODEL_URL:
            return reply({'status': 'queued', 'request_id': 'req-1'})
        if url == STATUS_URL:
            return reply(done())
        if url == VIDEO_URL:
            return io.BytesIO(b'MP4DATA')
        raise AssertionError(f'unexpected {method} {url}')

    def urls(self):
        return [r.full_url for r in self.requests]

    def to(self, url):
        return [r for r in self.requests if r.full_url == url]


def headers(request):
    return {k.lower(): v for k, v in request.header_items()}


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.service = FakeService()
        self.client = Client(KEY_ID, SECRET, opener=self.service)

    def test_payload_has_images_only(self):
        body = payload('p', ['https://a/1.png'], 10)
        self.assertEqual(body, {'prompt': 'p', 'image_urls': ['https://a/1.png'], 'duration': 10,
                                'aspect_ratio': '9:16', 'resolution': '720p', 'generate_audio': False})

    def test_upload_put_has_no_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'a.png'
            image.write_bytes(b'PNGDATA')
            url = self.client.upload_image(image)
        self.assertEqual(url, 'https://files.example.invalid/1.png')
        first, put = self.service.requests
        self.assertEqual(first.get_method(), 'POST')
        self.assertEqual(json.loads(first.data), {'content_type': 'image/png'})
        self.assertEqual(headers(first)['authorization'], f'Key {KEY_ID}:{SECRET}')
        self.assertEqual(put.get_method(), 'PUT')
        self.assertEqual(put.data, b'PNGDATA')
        self.assertEqual(headers(put), {'content-type': 'image/png', 'x-amz-meta-a': 'b'})

    def test_upload_rejects_unknown_type_and_non_https(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / 'a.gif'
            bad.write_bytes(b'x')
            with self.assertRaises(ValueError):
                self.client.upload_image(bad)
            self.assertEqual(self.service.requests, [])
            image = Path(tmp) / 'a.png'
            image.write_bytes(b'x')
            self.service.queue(BASE + '/files/generate-upload-url',
                               {'public_url': 'https://a/1', 'upload_url': 'file:///etc/x',
                                'upload_headers': {}})
            with self.assertRaises(ValueError):
                self.client.upload_image(image)
        self.assertEqual(len(self.service.requests), 1)

    def test_submit_sends_idempotency_key_and_returns_request_id(self):
        body = payload('p', ['https://a/1.png'], 10)
        self.assertEqual(self.client.submit(body, 'idem-1'), 'req-1')
        [request] = self.service.requests
        self.assertEqual((request.full_url, request.get_method()), (MODEL_URL, 'POST'))
        self.assertEqual(headers(request)['idempotency-key'], 'idem-1')
        self.assertEqual(json.loads(request.data), body)

    def test_submit_without_request_id_is_error(self):
        self.service.queue(MODEL_URL, {'status': 'queued'})
        with self.assertRaises(ValueError):
            self.client.submit({}, 'idem-1')

    def test_estimate(self):
        self.assertEqual(self.client.estimate({}), '1.18')
        self.assertEqual(self.service.requests[0].full_url, ESTIMATE_URL)
        for failure in (http_error(404, 'no'), URLError('down'), TimeoutError(),
                        io.BytesIO(b'not json')):
            self.service.queue(ESTIMATE_URL, failure)
            self.assertIsNone(self.client.estimate({}))

    def test_wait_stops_on_each_terminal_status(self):
        for status in ('completed', 'failed', 'nsfw', 'canceled'):
            with self.subTest(status=status):
                self.service.requests.clear()
                self.service.queue(STATUS_URL, {'status': 'queued'}, {'status': 'in_progress'},
                                   *[{'status': 'in_progress'}] * 5, done(status))
                slept = []
                result = self.client.wait('req-1', sleep=slept.append)
                self.assertEqual(result['status'], status)
                self.assertEqual(slept, [2, 3.0, 4.5, 6.75, 10, 10, 10])
                self.assertEqual(len(self.service.requests), 8)
                self.assertTrue(all(r.get_method() == 'GET' for r in self.service.requests))

    def test_wait_retries_transient_errors(self):
        self.service.queue(STATUS_URL, http_error(429, 'slow'), http_error(500, 'x'),
                           http_error(503, 'x'), URLError('down'), TimeoutError(),
                           IncompleteRead(b''), io.BytesIO(b'<html>'), done())
        slept = []
        self.assertEqual(self.client.wait('req-1', sleep=slept.append)['status'], 'completed')
        self.assertEqual(slept, [2, 3.0, 4.5, 6.75, 10, 10, 10])

    def test_wait_raises_on_permanent_error(self):
        for status in (401, 404):
            self.service.queue(STATUS_URL, http_error(status, 'no'))
            slept = []
            with self.assertRaises(ApiError):
                self.client.wait('req-1', sleep=slept.append)
            self.assertEqual(slept, [])

    def test_wait_times_out(self):
        for item in ({'status': 'queued'}, URLError('down')):
            self.service.queued = {STATUS_URL: [item if isinstance(item, Exception)
                                                else dict(item) for _ in range(50)]}
            slept = []
            with self.assertRaises(higgs.WaitTimeout):
                self.client.wait('req-1', sleep=slept.append, timeout=30)
            self.assertGreaterEqual(sum(slept), 30)
            self.assertLess(sum(slept), 41)

    def test_errors_do_not_contain_keys(self):
        # 키가 본문 자르는 경계에 걸려도 조각이 남지 않아야 한다.
        text = f'bad Key {KEY_ID}:{SECRET} ' + 'x' * 1960 + SECRET * 3
        self.service.queue(MODEL_URL, http_error(401, text))
        with self.assertRaises(ApiError) as caught:
            self.client.submit({}, 'idem-1')
        for value in (str(caught.exception), caught.exception.body, repr(caught.exception)):
            self.assertNotIn(SECRET, value)
            self.assertNotIn(KEY_ID, value)
            self.assertNotIn('hf-secret', value)
        self.assertNotIn('Gemini', str(caught.exception))
        self.service.queue(STATUS_URL, {'status': 'failed', 'error': f'echo {SECRET}'})
        self.assertNotIn(SECRET, json.dumps(self.client.wait('req-1', sleep=lambda s: None)))

    # 제출 응답이 이상할 때

    def test_submit_unexpected_reply_carries_redacted_raw(self):
        for raw in (f'{{"id": "x", "echo": "{KEY_ID}:{SECRET}"}}', f'<html>{KEY_ID} {SECRET}',
                    f'["{SECRET}"]', '{"request_id": 7}', '{"request_id": ""}'):
            with self.subTest(raw=raw):
                self.service.queue(MODEL_URL, io.BytesIO(raw.encode()))
                with self.assertRaises(higgs.ResponseError) as caught:
                    self.client.submit({}, 'idem-1')
                expected = raw.replace(SECRET, '[redacted]').replace(KEY_ID, '[redacted]')
                self.assertEqual(caught.exception.raw, expected)

    def test_estimate_reports_why_it_failed(self):
        for failure, expected in (
                (http_error(400, f'bad duration {SECRET}'), ('HTTP 400', 'bad duration')),
                ({'price': 3}, ('usd', 'price')),
                (io.BytesIO(b'not json'), ('JSON',))):
            self.service.queue(ESTIMATE_URL, failure)
            seen = []
            self.assertIsNone(self.client.estimate({}, on_error=seen.append))
            [error] = seen
            for part in expected:
                self.assertIn(part, str(error))
            self.assertNotIn(SECRET, str(error))

    # 상태 확인

    def test_wait_reports_every_reply(self):
        self.service.queue(STATUS_URL, {'status': 'queued'}, URLError('down'),
                           io.BytesIO(b'<html>'), {'state': 'x'}, done())
        seen = []
        self.client.wait('req-1', sleep=lambda s: None, on_reply=seen.append)
        self.assertEqual(seen, [{'status': 'queued'}, {'non_json_body': '<html>'},
                                {'state': 'x'}, done()])

    def test_wait_stops_after_five_replies_without_status(self):
        shapes = [{'state': 'done'}, {'status': None}, {'status': 3}, {'status': ''},
                  io.BytesIO(b'<html>')]
        # 통신 오류는 응답이 아니므로 세지도, 지우지도 않는다.
        self.service.queue(STATUS_URL, *shapes[:2], URLError('down'), http_error(503, 'x'),
                           *shapes[2:])
        with self.assertRaises(higgs.UnknownStatus):
            self.client.wait('req-1', sleep=lambda s: None)
        self.assertEqual(len(self.service.requests), 7)

    def test_wait_status_resets_unknown_count_and_keeps_unknown_values(self):
        four = lambda: [{'state': 'x'} for _ in range(4)]
        self.service.queue(STATUS_URL, *four(), {'status': 'queued'}, *four(),
                           *[{'status': 'brand-new'} for _ in range(8)], done())
        self.assertEqual(self.client.wait('req-1', sleep=lambda s: None)['status'], 'completed')

    def test_bad_key_is_rejected_without_echo(self):
        with self.assertRaises(ValueError) as caught:
            Client(KEY_ID, 'sec\nret')
        self.assertNotIn('sec\n', str(caught.exception))


class NoRedirectTest(unittest.TestCase):
    """로컬 서버만 쓴다."""

    def test_default_opener_does_not_follow_redirects(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                self.send_response(302 if self.path == '/a' else 200)
                if self.path == '/a':
                    self.send_header('Location', '/b')
                self.send_header('Content-Length', '0')
                self.end_headers()

            def do_POST(self):
                self.rfile.read(int(self.headers.get('Content-Length', 0)))
                self.do_GET()

            def log_message(self, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}/a'
        for data in (None, b'{}'):
            with self.assertRaises(HTTPError) as caught:
                open_no_redirect(Request(url, data=data, headers={'Authorization': 'x'}), timeout=5)
            self.assertEqual(caught.exception.code, 302)
            caught.exception.close()
        self.assertEqual(seen, ['/a', '/a'])
        self.assertIs(Client(KEY_ID, SECRET)._opener, open_no_redirect)


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runs = Path(tmp.name) / 'runs'
        self.dir = self.runs / 't1'
        self.images = []
        for name in ('a.png', 'b.png'):
            path = Path(tmp.name) / name
            path.write_bytes(b'PNG')
            self.images.append(str(path))
        self.service = FakeService()
        self.output = ''

    def call(self, *argv, env=ENV):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = run.main([*argv, '--run', 't1'], env=env, opener=self.service,
                            runs_dir=self.runs, sleep=lambda s: None)
        self.output = out.getvalue()
        for key in (KEY_ID, SECRET, GEMINI_KEY):
            self.assertNotIn(key, self.output)
            for path in self.runs.rglob('*'):
                if path.is_file():
                    self.assertNotIn(key.encode(), path.read_bytes(), path.name)
        return code

    def generate(self, *extra, images=True):
        return self.call('generate', *(self.image_args() if images else []), *extra)

    def image_args(self):
        return ['--daekimi', self.images[0], '--oejimong', self.images[1]]

    def prepare(self):
        self.dir.mkdir(parents=True)
        (self.dir / 'timeline.json').write_text(json.dumps(timeline()), encoding='utf-8')
        (self.dir / 'prompt.txt').write_text('PROMPT', encoding='utf-8')

    def saved(self, name='submit.json'):
        return json.loads((self.dir / name).read_text(encoding='utf-8'))

    def submissions(self):
        return self.service.to(MODEL_URL)

    # analyze

    def test_analyze_writes_files_and_model_choice(self):
        link = f'https://youtu.be/{VID}'
        for env, model in ((ENV, 'base-model'), ({**ENV, 'GEMINI_VIDEO_MODEL': ' v-model\n'}, 'v-model'),
                           ({**ENV, 'GEMINI_VIDEO_MODEL': '  '}, 'base-model')):
            self.service.requests.clear()
            self.service.queue(API_URL, response_with(json.dumps(timeline())))
            self.assertEqual(self.call('analyze', link, env=env), 0, self.output)
            [request] = self.service.requests
            body = json.loads(request.data)
            self.assertEqual(body['model'], model)
            self.assertNotIn('processing', body['input'][1])
            self.assertEqual(headers(request)['x-goog-api-key'], GEMINI_KEY)
        self.assertEqual(self.saved('timeline.json'), timeline())
        self.assertIn('steps', self.saved('response.json'))

    def test_analyze_flags(self):
        self.service.queue(API_URL, response_with(json.dumps(timeline())))
        self.assertEqual(self.call('analyze', f'https://youtu.be/{VID}', '--fps', '5', '--clip'), 0)
        processing = json.loads(self.service.requests[0].data)['input'][1]['processing']
        self.assertEqual((processing['fps'], processing['end_offset']), (5, '15s'))

    def test_analyze_parse_error_saves_response_and_drops_stale_files(self):
        self.prepare()
        self.service.queue(API_URL, response_with('not json ' + GEMINI_KEY))
        self.assertEqual(self.call('analyze', f'https://youtu.be/{VID}'), 1)
        self.assertIn('steps', self.saved('response.json'))
        self.assertFalse((self.dir / 'timeline.json').exists())
        self.assertFalse((self.dir / 'prompt.txt').exists())

    def test_analyze_network_errors_are_short(self):
        for failure in (TimeoutError(GEMINI_KEY), URLError(GEMINI_KEY), IncompleteRead(b''),
                        http_error(400, f'bad {GEMINI_KEY}')):
            self.service.queue(API_URL, failure)
            self.assertEqual(self.call('analyze', f'https://youtu.be/{VID}'), 1)
            self.assertNotIn('Traceback', self.output)

    def test_missing_env_names_only(self):
        self.assertEqual(self.call('analyze', f'https://youtu.be/{VID}', env={'HF_API_KEY_ID': KEY_ID}), 2)
        self.assertIn('GEMINI_API_KEY', self.output)
        self.assertIn('GEMINI_MODEL', self.output)
        self.prepare()
        self.assertEqual(self.call('generate', *self.image_args(), '--yes-charge',
                                   env={'HF_API_KEY_ID': KEY_ID, 'HF_API_KEY_SECRET': '  '}), 2)
        self.assertIn('HF_API_KEY_SECRET', self.output)
        self.assertNotIn('HF_API_KEY_ID', self.output)
        self.assertEqual(self.service.requests, [])

    def test_run_name_cannot_escape(self):
        for name in ('..', '../x', 'a/b', '.hidden', ''):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = run.main(['prompt', '--run', name], env=ENV, opener=self.service,
                                runs_dir=self.runs)
            self.assertEqual(code, 2, name)

    def test_prompt_command(self):
        self.dir.mkdir(parents=True)
        self.assertEqual(self.call('prompt'), 1)
        (self.dir / 'timeline.json').write_text(json.dumps(timeline()), encoding='utf-8')
        self.assertEqual(self.call('prompt'), 0, self.output)
        self.assertIn('Daekimi', (self.dir / 'prompt.txt').read_text(encoding='utf-8'))

    # generate

    def test_generate_without_yes_charge_never_submits(self):
        self.prepare()
        self.assertEqual(self.generate(), 0, self.output)
        self.assertEqual(self.submissions(), [])
        self.assertEqual([u for u in self.service.urls() if u.endswith('/reference-to-video')],
                         [ESTIMATE_URL])
        self.assertIn('1.18', self.output)
        self.assertFalse((self.dir / 'submit.json').exists())

    def test_generate_without_estimate_says_cost(self):
        self.prepare()
        self.service.queue(ESTIMATE_URL, http_error(404, 'no'))
        self.assertEqual(self.generate(), 0, self.output)
        self.assertIn('비용', self.output)
        self.assertEqual(self.submissions(), [])

    def test_generate_success(self):
        self.prepare()
        seen = []
        self.service.on_submit = lambda: seen.append(self.saved())
        self.assertEqual(self.generate('--yes-charge'), 0, self.output)
        [request] = self.submissions()
        [before] = seen  # 제출 전에 이미 저장돼 있어야 한다
        self.assertIsNone(before['request_id'])
        self.assertEqual(headers(request)['idempotency-key'], before['idempotency_key'])
        self.assertEqual(json.loads(request.data), before['body'])
        self.assertEqual(before['body'], payload('PROMPT\n\n' + MAPPING, [
            'https://files.example.invalid/1.png', 'https://files.example.invalid/2.png'], 13))
        self.assertEqual(self.saved()['request_id'], 'req-1')
        self.assertEqual(self.saved('status.json')['status'], 'completed')
        self.assertEqual((self.dir / 'result.mp4').read_bytes(), b'MP4DATA')
        [download] = self.service.to(VIDEO_URL)
        self.assertNotIn('authorization', headers(download))
        # 다시 실행해도 요청이 나가지 않는다.
        count = len(self.service.requests)
        self.assertEqual(self.generate('--yes-charge'), 0)
        self.assertEqual(len(self.service.requests), count)

    def test_rerun_with_request_id_does_not_resubmit(self):
        self.prepare()
        (self.dir / 'submit.json').write_text(json.dumps(
            {'idempotency_key': 'k', 'request_id': 'req-1', 'body': {}}))
        (self.dir / 'prompt.txt').unlink()
        self.assertEqual(self.generate('--yes-charge', images=False), 0, self.output)
        self.assertEqual(self.service.urls(), [STATUS_URL, VIDEO_URL])

    def test_request_id_without_yes_charge_makes_no_post(self):
        self.prepare()
        (self.dir / 'submit.json').write_text(json.dumps(
            {'idempotency_key': 'k', 'request_id': 'req-1', 'body': {}}))
        self.assertEqual(self.generate(), 0)
        self.assertEqual(self.service.requests, [])

    def test_retry_reuses_saved_idempotency_key_and_body(self):
        self.prepare()
        self.service.queue(MODEL_URL, TimeoutError())
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertIn('--yes-charge', self.output)
        first = self.saved()
        self.assertIsNone(first['request_id'])
        uploads = self.service.uploads
        # 지시문과 이미지가 바뀌어도 저장한 것을 보낸다.
        (self.dir / 'prompt.txt').write_text('CHANGED')
        (self.dir / 'timeline.json').unlink()
        self.assertEqual(self.generate('--yes-charge'), 0, self.output)
        a, b = self.submissions()
        self.assertEqual(a.data, b.data)
        self.assertEqual(headers(a)['idempotency-key'], headers(b)['idempotency-key'])
        self.assertEqual(self.saved()['idempotency_key'], first['idempotency_key'])
        self.assertEqual(self.saved()['body'], first['body'])
        self.assertEqual(self.service.uploads, uploads)
        self.assertEqual(len(self.service.to(ESTIMATE_URL)), 1)

    def test_pending_submit_without_yes_charge_sends_nothing(self):
        self.prepare()
        self.service.queue(MODEL_URL, URLError('down'))
        self.generate('--yes-charge')
        before = (self.dir / 'submit.json').read_bytes()
        self.service.requests.clear()
        self.assertEqual(self.generate(), 0)
        self.assertEqual(self.service.requests, [])
        self.assertEqual((self.dir / 'submit.json').read_bytes(), before)

    def test_submit_http_error_or_bad_reply_keeps_saved_key(self):
        self.prepare()
        self.service.queue(MODEL_URL, http_error(422, f'mismatch {SECRET}'), {'status': 'queued'},
                           io.BytesIO(b'<html>'))
        keys = set()
        for _ in range(3):
            self.assertEqual(self.generate('--yes-charge'), 1)
            keys.add(self.saved()['idempotency_key'])
            self.assertIsNone(self.saved()['request_id'])
        self.assertEqual(len(keys), 1)
        self.assertEqual(len(self.submissions()), 3)

    def test_corrupt_submit_is_never_overwritten(self):
        self.prepare()
        for content in ('{broken', '[]', '{}', '{"idempotency_key": "k"}',
                        '{"request_id": "", "idempotency_key": "", "body": {}}',
                        '{"request_id": 5, "idempotency_key": "k", "body": {}}'):
            with self.subTest(content=content):
                (self.dir / 'submit.json').write_text(content)
                self.assertEqual(self.generate('--yes-charge'), 1)
                self.assertEqual((self.dir / 'submit.json').read_text(), content)
                self.assertEqual(self.service.requests, [])

    def test_concurrent_submit_does_not_overwrite(self):
        self.prepare()
        other = '{"idempotency_key": "other", "request_id": null, "body": {}}'

        def estimate_then_other_process():
            (self.dir / 'submit.json').write_text(other)
            return reply({'usd': '1'})

        real = self.service.__call__

        def opener(request, timeout=None):
            if request.full_url == ESTIMATE_URL:
                self.service.requests.append(request)
                return estimate_then_other_process()
            return real(request, timeout=timeout)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = run.main(['generate', '--run', 't1', *self.image_args(), '--yes-charge'],
                            env=ENV, opener=opener, runs_dir=self.runs)
        self.assertEqual(code, 1)
        self.assertEqual((self.dir / 'submit.json').read_text(), other)
        self.assertEqual(self.submissions(), [])

    def resume_after(self, url, *failures):
        self.prepare()
        self.service.queue(url, *failures)
        self.assertEqual(self.generate('--yes-charge'), 1, self.output)
        self.assertFalse((self.dir / 'result.mp4').exists())
        self.assertEqual(self.generate('--yes-charge'), 0, self.output)
        self.assertEqual(len(self.submissions()), 1)
        self.assertEqual((self.dir / 'result.mp4').read_bytes(), b'MP4DATA')

    def test_resume_after_status_failure(self):
        self.resume_after(STATUS_URL, http_error(401, 'no'))

    def test_resume_after_wait_timeout(self):
        self.resume_after(STATUS_URL, *[{'status': 'queued'} for _ in range(184)])

    def test_resume_after_download_failure(self):
        for failure in (URLError('down'), IncompleteRead(b'MP4'), http_error(500, 'x'),
                        io.BytesIO(b'')):
            with self.subTest(failure=failure):
                self.service = FakeService()
                shutil.rmtree(self.dir, ignore_errors=True)
                self.resume_after(VIDEO_URL, failure)

    def test_terminal_failure_never_resubmits(self):
        self.prepare()
        for status in ('failed', 'nsfw', 'canceled'):
            self.service.queue(STATUS_URL, done(status))
            self.assertEqual(self.generate('--yes-charge'), 1)
            self.assertIn(status, self.output)
            self.assertEqual(self.saved('status.json')['status'], status)
        self.assertEqual(len(self.submissions()), 1)

    def test_existing_result_without_submit_is_not_overwritten(self):
        self.prepare()
        (self.dir / 'result.mp4').write_bytes(b'OLD')
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertEqual(self.service.requests, [])

    def test_abbreviated_charge_flag_is_rejected(self):
        self.prepare()
        for flag in ('--yes', '--yes-c'):
            self.assertEqual(self.generate(flag), 2)
        self.assertEqual(self.service.requests, [])

    def test_bad_inputs_stop_before_any_request(self):
        self.prepare()
        self.assertEqual(self.generate('--yes-charge', images=False), 1)
        self.assertEqual(self.call('generate', '--daekimi', self.images[0], '--oejimong', 'nope.png',
                                   '--yes-charge'), 1)
        (self.dir / 'prompt.txt').unlink()
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertEqual(self.service.requests, [])

    # 제출 응답을 남긴다

    def test_unexpected_submit_reply_is_saved_and_described(self):
        for raw, keys in ((f'{{"id": "abc", "note": "{SECRET} {KEY_ID}"}}', ('id', 'note')),
                          (f'<html>accepted {SECRET}</html>', ())):
            with self.subTest(raw=raw):
                self.service = FakeService()
                shutil.rmtree(self.dir, ignore_errors=True)
                self.prepare()
                self.service.queue(MODEL_URL, io.BytesIO(raw.encode()))
                self.assertEqual(self.generate('--yes-charge'), 1)
                path = self.dir / 'submit_response.json'
                self.assertEqual(path.read_text(encoding='utf-8'), raw.replace(
                    SECRET, '[redacted]').replace(KEY_ID, '[redacted]'))
                self.assertIn(str(path), self.output)
                self.assertIn('최상위 항목: ' + (', '.join(keys) or '(JSON 객체가 아님)'), self.output)
                self.assertIn('이미 접수', self.output)
                self.assertIsNone(self.saved()['request_id'])

    def test_later_bad_reply_does_not_overwrite_the_first(self):
        self.prepare()
        self.service.queue(MODEL_URL, {'first': 1}, {'second': 2})
        self.generate('--yes-charge')
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertEqual(self.saved('submit_response.json'), {'first': 1})
        self.assertEqual(self.saved('submit_response_2.json'), {'second': 2})
        self.assertIn('submit_response_2.json', self.output)

    def test_unsaved_submit_reply_is_printed(self):
        self.prepare()
        (self.dir / 'submit_response.json').mkdir()  # 'x' 로 열 수 없게 만든다
        self.service.queue(MODEL_URL, {'job': 'JOB-77'})
        real_open = open

        def failing_open(path, *args, **kwargs):
            if Path(path).name.startswith('submit_response'):
                raise PermissionError('no')
            return real_open(path, *args, **kwargs)

        with mock.patch('builtins.open', failing_open):
            self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertIn('JOB-77', self.output)
        self.assertIn('이미 접수', self.output)

    def test_request_id_save_failure_shows_id_and_warns(self):
        self.prepare()
        real = os.replace

        def replace(source, target):
            if Path(target).name == 'submit.json':
                raise OSError('disk full')
            return real(source, target)

        with mock.patch.object(run.os, 'replace', replace):
            self.assertEqual(self.generate('--yes-charge'), 1)
        error_text = self.output.split('request_id 를 submit.json 에 저장하지 못했습니다', 1)
        self.assertEqual(len(error_text), 2, self.output)
        self.assertIn('req-1', error_text[1])
        self.assertIn('그냥 다시 실행하지 마세요', error_text[1])
        self.assertIsNone(self.saved()['request_id'])
        self.assertEqual(len(self.submissions()), 1)

    # 대기 중 상태

    def test_status_is_written_and_printed_as_it_arrives(self):
        self.prepare()
        self.service.queue(STATUS_URL, {'status': 'queued'}, {'status': 'queued'},
                           {'status': 'in_progress', 'note': f'{SECRET} {KEY_ID}'}, done())
        written = []
        out = io.StringIO()

        def sleep(seconds):
            written.append((self.saved('status.json')['status'], out.getvalue()))

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = run.main(['generate', '--run', 't1', *self.image_args(), '--yes-charge'],
                            env=ENV, opener=self.service, runs_dir=self.runs, sleep=sleep)
        self.assertEqual(code, 0, out.getvalue())
        self.assertEqual([status for status, _ in written], ['queued', 'queued', 'in_progress'])
        self.assertIn('상태: queued', written[0][1])
        self.assertIn('상태: in_progress', written[2][1])
        for line in ('상태: queued', '상태: in_progress', '상태: completed'):
            self.assertEqual(out.getvalue().count(line), 1, line)

    def test_unrecognised_status_shape_is_visible_then_stops(self):
        self.prepare()
        self.service.queue(STATUS_URL, *[{'state': 'COMPLETED', 'key': SECRET} for _ in range(5)])
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertEqual(len(self.service.to(STATUS_URL)), 5)
        self.assertEqual(self.output.count('status 항목이 없는 응답입니다 (최상위 항목: key, state)'), 1)
        self.assertIn(str(self.dir / 'status.json'), self.output)
        self.assertIn('이어서 확인', self.output)
        self.assertEqual(self.saved('status.json')['state'], 'COMPLETED')
        self.assertEqual(self.saved()['request_id'], 'req-1')
        self.assertEqual(self.generate('--yes-charge'), 0, self.output)
        self.assertEqual(len(self.submissions()), 1)

    # 거절과 견적 실패

    def test_dry_run_prints_estimate_error(self):
        self.prepare()
        self.service.queue(ESTIMATE_URL, http_error(422, f'duration too long {SECRET}'))
        self.assertEqual(self.generate(), 0, self.output)
        self.assertIn('HTTP 422', self.output)
        self.assertIn('duration too long', self.output)
        self.assertEqual(self.submissions(), [])

    def test_definite_rejection_message(self):
        for status in (400, 401, 403, 422):
            with self.subTest(status=status):
                self.service = FakeService()
                shutil.rmtree(self.dir, ignore_errors=True)
                self.prepare()
                self.service.queue(MODEL_URL, http_error(status, 'nope'))
                self.assertEqual(self.generate('--yes-charge'), 1)
                self.assertIn(f'HTTP {status} 상태로 보면 이번 요청은 접수되지 않았습니다', self.output)
                self.assertNotIn('이미 접수', self.output)
                self.assertNotIn('확인되지 않았습니다', self.output)
                self.assertEqual('Idempotency-Key' in self.output, status == 422)
                self.assertEqual('요청 내역을 확인' in self.output, status == 422)
                self.assertIsNone(self.saved()['request_id'])

    def test_rejected_resend_keeps_earlier_attempt_unconfirmed(self):
        self.prepare()
        self.service.queue(MODEL_URL, TimeoutError(), http_error(403, 'balance'))
        self.generate('--yes-charge')
        before = (self.dir / 'submit.json').read_bytes()
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertIn('이번 요청은 접수되지 않았습니다', self.output)
        self.assertIn('앞선 시도의 결과는 여전히 확인되지 않았습니다', self.output)
        self.assertIn('요청 내역을 확인', self.output)
        self.assertEqual((self.dir / 'submit.json').read_bytes(), before)

    def test_ambiguous_submit_errors_still_warn_about_charge(self):
        for failure in (http_error(409, 'x'), http_error(500, 'x'), http_error(302, ''),
                        URLError('down'), TimeoutError()):
            self.service = FakeService()
            shutil.rmtree(self.dir, ignore_errors=True)
            self.prepare()
            self.service.queue(MODEL_URL, failure)
            self.assertEqual(self.generate('--yes-charge'), 1)
            self.assertIn('이미 접수', self.output)
            self.assertNotIn('접수되지 않았습니다', self.output)

    # 지시문 길이

    def test_prompt_command_prints_length(self):
        self.dir.mkdir(parents=True)
        (self.dir / 'timeline.json').write_text(json.dumps(timeline()), encoding='utf-8')
        self.assertEqual(self.call('prompt'), 0, self.output)
        text = (self.dir / 'prompt.txt').read_text(encoding='utf-8').strip()
        self.assertIn(f'지시문 글자 수: {len(text)}', self.output)

    # 캐릭터 이미지

    def test_images_are_uploaded_by_character_and_mapped_in_prompt(self):
        self.prepare()
        files = []
        for name, data in (('d1.png', b'D1'), ('o1.png', b'O1'), ('o2.png', b'O2')):
            path = self.runs.parent / name
            path.write_bytes(data)
            files.append(str(path))
        # 적는 순서와 상관없이 대키미를 먼저 올린다.
        self.assertEqual(self.call('generate', '--oejimong', files[1], files[2],
                                   '--daekimi', files[0], '--yes-charge'), 0, self.output)
        self.assertEqual([r.data for r in self.service.requests if r.get_method() == 'PUT'],
                         [b'D1', b'O1', b'O2'])
        [request] = self.submissions()
        body = json.loads(request.data)
        self.assertEqual(body['image_urls'], [f'https://files.example.invalid/{n}.png'
                                              for n in (1, 2, 3)])
        self.assertEqual(body['prompt'], 'PROMPT\n\nReference image 1 shows Daekimi. '
                         'Reference images 2, 3 show Oejimong. Never mix their features.')
        self.assertEqual((self.dir / 'prompt.txt').read_text(encoding='utf-8'), 'PROMPT')

    def test_both_characters_need_images(self):
        self.prepare()
        for option in ('--daekimi', '--oejimong'):
            self.assertEqual(self.call('generate', option, self.images[0], '--yes-charge'), 1)
            self.assertIn('--daekimi', self.output)
            self.assertIn('--oejimong', self.output)
        self.assertEqual(self.call('generate', '--images', *self.images), 2)
        self.assertEqual(self.service.requests, [])

    def test_resend_with_image_options_uses_saved_body(self):
        self.prepare()
        self.service.queue(MODEL_URL, TimeoutError())
        self.generate('--yes-charge')
        uploads = self.service.uploads
        self.assertEqual(self.call('generate', '--daekimi', self.images[1], '--yes-charge'), 0,
                         self.output)
        a, b = self.submissions()
        self.assertEqual(a.data, b.data)
        self.assertEqual(self.service.uploads, uploads)
        self.assertIn('저장한 본문', self.output)

    def test_resend_does_not_need_image_options(self):
        self.prepare()
        self.service.queue(MODEL_URL, TimeoutError())
        self.generate('--yes-charge')
        self.assertEqual(self.generate('--yes-charge', images=False), 0, self.output)

    # 앞선 분석 다시 쓰기

    def earlier(self):
        folder = self.runs / 'old'
        folder.mkdir(parents=True)
        (folder / 'timeline.json').write_text(json.dumps(timeline()), encoding='utf-8')
        (folder / 'prompt.txt').write_text('OLD-PROMPT\n', encoding='utf-8')
        (folder / 'submit.json').write_text(json.dumps(
            {'idempotency_key': 'old-key', 'request_id': 'req-old', 'body': {}}))
        (folder / 'result.mp4').write_bytes(b'OLD')
        (folder / 'status.json').write_text('{}')
        return folder

    def names(self):
        return sorted(p.name for p in self.dir.iterdir()) if self.dir.exists() else []

    def test_from_copies_only_analysis_and_prompt(self):
        old = self.earlier()
        self.assertEqual(self.generate('--from', 'old'), 0, self.output)
        self.assertEqual(self.names(), ['prompt.txt', 'timeline.json'])
        for name in self.names():
            self.assertEqual((self.dir / name).read_bytes(), (old / name).read_bytes())
        self.assertEqual(self.submissions(), [])
        # 같은 명령에 --yes-charge 만 붙여도 된다.
        self.assertEqual(self.generate('--from', 'old', '--yes-charge'), 0, self.output)
        [request] = self.submissions()
        self.assertEqual(json.loads(request.data)['prompt'], 'OLD-PROMPT\n\n' + MAPPING)
        self.assertNotEqual(headers(request)['idempotency-key'], 'old-key')

    def test_from_never_overwrites_different_files(self):
        self.earlier()
        for name in ('timeline.json', 'prompt.txt'):
            with self.subTest(name=name):
                shutil.rmtree(self.dir, ignore_errors=True)
                self.dir.mkdir()
                (self.dir / name).write_text('MINE')
                self.assertEqual(self.generate('--from', 'old', '--yes-charge'), 1)
                self.assertEqual((self.dir / name).read_text(), 'MINE')
                self.assertEqual(self.names(), [name])
        self.assertEqual(self.service.requests, [])

    def test_from_needs_both_source_files(self):
        old = self.earlier()
        (old / 'prompt.txt').unlink()
        self.assertEqual(self.generate('--from', 'old', '--yes-charge'), 1)
        self.assertIn('prompt.txt', self.output)
        self.assertEqual(self.generate('--from', 'missing', '--yes-charge'), 1)
        self.assertEqual(self.names(), [])
        self.assertEqual(self.service.requests, [])

    def test_from_name_cannot_escape(self):
        for name in ('..', '../x', 'a/b', '.hidden', ''):
            self.assertEqual(self.generate('--from', name, '--yes-charge'), 2, name)
        self.assertEqual(self.service.requests, [])

    def test_from_is_ignored_when_submit_exists(self):
        self.earlier()
        self.prepare()
        self.service.queue(MODEL_URL, TimeoutError())
        self.generate('--yes-charge')
        self.assertEqual(self.generate('--from', 'old', '--yes-charge', images=False), 0, self.output)
        a, b = self.submissions()
        self.assertEqual(a.data, b.data)
        self.assertEqual((self.dir / 'prompt.txt').read_text(), 'PROMPT')
        self.assertIn('--from', self.output)

    def test_new_run_messages_mention_from(self):
        self.prepare()
        self.service.queue(STATUS_URL, done('failed'))
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertIn('--from t1', self.output)
        (self.dir / 'submit.json').unlink()
        (self.dir / 'result.mp4').write_bytes(b'OLD')
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertIn('--from t1', self.output)

    # 길이

    def test_duration_covers_last_segment_end(self):
        self.prepare()
        data = timeline()
        data['duration_sec'] = 5
        data['segments'][0]['end'] = 11.2
        (self.dir / 'timeline.json').write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual(self.generate('--yes-charge'), 0, self.output)
        self.assertEqual(json.loads(self.submissions()[0].data)['duration'], 12)

    def test_upload_failure_writes_no_submit(self):
        self.prepare()
        self.service.queue(BASE + '/files/generate-upload-url', http_error(403, 'balance'))
        self.assertEqual(self.generate('--yes-charge'), 1)
        self.assertFalse((self.dir / 'submit.json').exists())
        self.assertEqual(self.submissions(), [])


if __name__ == '__main__':
    unittest.main()
