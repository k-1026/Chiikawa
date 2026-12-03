"""동작 따라 하기 작업 흐름. 힉스필드도 curl 도 부르지 않는다(call·put 을 바꿔 끼운다)."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parents[1] / 'backend'
sys.path.insert(0, str(BACKEND))
import motion_v06 as M
from auth_v06 import Error
from higgs_mcp_v06 import BridgeError

FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'higgs'
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 32
JPG = b'\xff\xd8\xff' + b'0' * 32
MP4 = b'\x00\x00\x00\x18ftypisom' + b'0' * 32
MOV = b'\x00\x00\x00\x14ftypqt  ' + b'0' * 32
HEIC = b'\x00\x00\x00\x18ftypheic' + b'0' * 32
IMG, VID, JOB = 'img-media-1', 'vid-media-2', 'job-3'
OUT = 'https://cdn.example.com/out/result.mp4?sig=1'


def fixture(name):
    return json.loads((FIXTURES / (name + '.json')).read_text(encoding='utf-8'))


def upload(media_id):
    """2026-12-01 에 실제로 받은 media_upload 응답 모양에 ID 만 바꿔 넣는다."""
    value = fixture('media_upload')
    value['uploads'][0]['media_id'] = media_id
    return value


class Fake:
    """higgs_mcp_v06.call 대신. answers 에 도구별 응답(값, 예외, 함수)을 바꿔 넣는다."""

    def __init__(self, **answers):
        self.log = []
        self.answers = answers
        self.lock = threading.Lock()

    @property
    def tools(self):
        return [tool for tool, _ in self.log]

    def params(self, tool):
        return [p for t, p in self.log if t == tool]

    def __call__(self, tool, params, **kw):
        with self.lock:
            self.log.append((tool, params))
        if tool in self.answers:
            answer = self.answers[tool]
        elif tool == 'media_upload':
            answer = upload(IMG if params['content_type'].startswith('image/') else VID)
        elif tool == 'media_confirm':
            answer = fixture('media_confirm')
        elif tool == 'media_import_url':
            answer = {'media_id': VID}
        elif tool == 'balance':
            answer = fixture('balance')
        elif tool == 'motion_control':
            answer = {'results': [{'id': JOB, 'status': 'queued'}]}
        else:
            answer = {'jobs': [{'index': 0, 'job_id': JOB, 'status': 'in_progress'}]}
        if isinstance(answer, BaseException):
            raise answer
        return answer(params) if callable(answer) else answer


class Runner:
    """subprocess.run 대신. curl 은 -o 파일에 영상을 쓰고, swift(소리 붙이기)는 결과 파일을 쓴다."""

    def __init__(self, swift=0, curl=0):
        self.log, self.swift, self.curl = [], swift, curl

    def __call__(self, args, **kw):
        self.log.append(args)
        if args[0] == 'curl':
            code = self.curl
            if code == 0:
                Path(args[args.index('-o') + 1]).write_bytes(b'downloaded:' + args[-1].encode())
        else:
            code = self.swift
            if code == 0:
                Path(args[-1]).write_bytes(b'merged:' + Path(args[-2]).name.encode())
        return subprocess.CompletedProcess(args, code, '', '')

    @property
    def urls(self):
        return [a[-1] for a in self.log if a[0] == 'curl']


def must_not_be_called(params):
    raise AssertionError('부르면 안 된다')


class Puts:
    def __init__(self):
        self.sent = []

    def __call__(self, url, path, content_type):
        self.sent.append((url, Path(path).read_bytes(), content_type))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'motion'
        self.image = M.save_file(self.root, 1, 'image', PNG)
        self.video = M.save_file(self.root, 1, 'video', MP4)
        self.body = {'image_id': self.image, 'video_id': self.video, 'seconds': 6, 'width': 1080, 'height': 1920, 'consent': True}
        self.call, self.put = Fake(), Puts()

    def ready(self):
        return M.prepare(self.root, 1, self.body, self.call, self.put)

    def confirm(self, job, call=None, **changes):
        body = dict({'id': job['id'], 'resolution': '720p', 'scene': 'video'}, **changes)
        return M.confirm(self.root, 1, body, call or self.call)

    def stored(self, uid=1):
        return json.loads((self.root / str(uid) / 'jobs.json').read_text(encoding='utf-8'))

    def refused(self, status, run, *args):
        with self.assertRaises(Error) as ctx:
            run(*args)
        self.assertEqual(ctx.exception.status, status, str(ctx.exception))


class FileTests(Base):
    def test_accepts_four_formats_with_private_permission(self):
        for kind, raw, ext in (('image', PNG, '.png'), ('image', JPG, '.jpg'), ('video', MP4, '.mp4'), ('video', MOV, '.mov')):
            file_id = M.save_file(self.root, 1, kind, raw)
            path = self.root / '1' / file_id
            self.assertEqual((path.suffix, path.read_bytes(), path.stat().st_mode & 0o777), (ext, raw, 0o600))

    def test_rejects_bad_files(self):
        m4a = b'\x00\x00\x00\x18ftypM4A ' + b'0' * 32
        for kind, raw in (('image', b'not a png'), ('video', PNG), ('video', b''), ('image', MP4), ('video', HEIC), ('audio', MP4), ('video', m4a)):
            with self.assertRaises(Error, msg=(kind, raw[:12])):
                M.save_file(self.root, 1, kind, raw)

    def test_rejects_too_big_files(self):
        for kind, head, limit in (('image', PNG, 10), ('video', MP4, 100)):
            with self.assertRaises(Error):
                M.save_file(self.root, 1, kind, head + b'0' * (limit * 1024 * 1024))

    def test_links(self):
        good = 'https://cdn.example.com/a/dance.MP4?x=1'
        self.assertEqual(M.check_link(good), good)
        for bad in ('http://cdn.example.com/a.mp4', 'https://youtube.com/shorts/abc', 'https://youtu.be/a.mp4',
                    'https://www.instagram.com/reel/x/', 'https://www.tiktok.com/@a/video/1', 'https://localhost/a.mp4',
                    'https://127.0.0.1/a.mp4', 'https://10.0.0.1/a.mp4', 'https://[::1]/a.mp4', 'https://user@cdn.example.com/a.mp4',
                    'https://cdn.example.com/page?file=a.mp4', 'https://cdn.example.com/a b.mp4', '', None,
                    'https://scontent.cdninstagram.com/v/a.mp4', 'https://video.fbcdn.net/a.mp4', 'https://v16.tiktokcdn.com/a.mp4',
                    'https://r1.googlevideo.com/a.mp4'):
            with self.assertRaises(Error, msg=bad):
                M.check_link(bad)

    def test_estimate(self):
        self.assertEqual((M.estimate(5, 'kling', '720p'), M.estimate(15, 'kling', '720p'), M.estimate(6, 'kling', '1080p'),
                          M.estimate(5, 'genjutsu', '480p'), M.estimate(6, 'genjutsu', '480p'), M.estimate(5, 'genjutsu', '720p'),
                          M.estimate(None, 'genjutsu', '480p')),
                         (10, 30, 18, 17, 20, 35, None))

    def test_estimate_caps_by_output_length(self):
        # 50초 영상: Genjutsu Lite 는 15초만, Seedance 는 30초만 만들어 그만큼만 든다
        self.assertEqual((M.estimate(50, 'genjutsu_lite', '480p'), M.estimate(50, 'seedance', '480p'), M.estimate(50, 'genjutsu', '480p')),
                         (15, 113, 163))


class PutTests(unittest.TestCase):
    URL = 'https://upload.example.com/f?X-Amz-Signature=abc&x=1'

    def runner(self, code='200', exit_code=0):
        self.seen = {}

        def run(cmd, **kw):
            self.seen.update(cmd=cmd, **kw)
            return subprocess.CompletedProcess(cmd, exit_code, stdout=code, stderr=self.URL)
        return run

    def test_put_uses_curl_and_keeps_url_out_of_arguments(self):
        M.http_put(self.URL, Path('/tmp/a.png'), 'image/png', runner=self.runner())
        cmd = self.seen['cmd']
        self.assertEqual(cmd[:2], ['curl', '-q'])   # -q: 개인 curl 설정 파일을 읽지 않는다
        self.assertNotIn('upload.example.com', ' '.join(cmd))
        self.assertEqual(self.seen['input'], 'url = "%s"\n' % self.URL)
        self.assertIn('Content-Type: image/png', cmd)
        self.assertIn('@/tmp/a.png', cmd)
        self.assertNotIn('-L', cmd)
        self.assertNotIn('-A', cmd)

    def test_put_failure_never_shows_the_url(self):
        for runner in (self.runner('403'), self.runner('000', 28)):
            with self.assertRaises(Error) as ctx:
                M.http_put(self.URL, Path('/tmp/a.png'), 'image/png', runner=runner)
            self.assertNotIn('upload.example.com', str(ctx.exception))

    def test_put_refuses_unsafe_address_without_running(self):
        def must_not_run(cmd, **kw):
            raise AssertionError('curl 을 부르면 안 된다')
        for bad in ('http://upload.example.com/f', 'file:///etc/passwd', 'https://a.example.com/f"\noutput = "/tmp/x', 'https://a.example.com/a b', None):
            with self.assertRaises(Error, msg=bad):
                M.http_put(bad, Path('/tmp/a.png'), 'image/png', runner=must_not_run)


class PrepareTests(Base):
    def test_prepare_needs_consent_and_never_generates(self):
        for consent in (False, 'true', 1, None):
            self.refused(400, M.prepare, self.root, 1, dict(self.body, consent=consent), self.call, self.put)
        self.assertEqual((self.call.tools, self.put.sent), ([], []))
        job = self.ready()
        self.assertEqual(job['state'], 'ready')
        self.assertNotIn('motion_control', self.call.tools)

    def test_prepare_uploads_with_exact_inputs(self):
        job = self.ready()
        self.assertEqual(self.call.tools, ['media_upload', 'media_confirm', 'media_upload', 'media_confirm', 'balance'])
        first, second = self.call.params('media_upload')
        self.assertEqual((first['content_type'], second['content_type']), ('image/png', 'video/mp4'))
        self.assertEqual(sorted(first), ['content_type', 'filename'])
        self.assertEqual(self.call.params('media_confirm'), [{'type': 'image', 'media_id': IMG}, {'type': 'video', 'media_id': VID}])
        self.assertEqual(self.call.params('balance'), [{}])
        address = fixture('media_upload')['uploads'][0]['upload_url']
        self.assertEqual(self.put.sent, [(address, PNG, 'image/png'), (address, MP4, 'video/mp4')])
        self.assertEqual((job['balance'], job['seconds'], job['estimate']), (0, 6, {'kling': {'720p': 12, '1080p': 18},
                                                                                   'genjutsu': {'480p': 20, '720p': 42},
                                                                                   'genjutsu_lite': {'480p': 6, '720p': 12},
                                                                                   'seedance': {'480p': 23, '720p': 51},
                                                                                   'seedance_flash': {'480p': 15, '720p': 36}}))
        self.assertFalse({'raw', 'image_media', 'video_media'} & set(job))
        self.assertEqual((self.stored()[0]['image_media'], self.stored()[0]['video_media']), (IMG, VID))

    def test_link_is_imported_not_downloaded(self):
        body = {'image_id': self.image, 'link': 'https://cdn.example.com/a.mp4', 'seconds': None, 'width': 720, 'height': 1280, 'consent': True}
        job = M.prepare(self.root, 1, body, self.call, self.put)
        self.assertEqual(self.call.params('media_import_url'), [{'url': 'https://cdn.example.com/a.mp4', 'type': 'video'}])
        self.assertEqual(len(self.put.sent), 1)
        self.assertEqual((job['seconds'], job['estimate']), (None, {m: {r: None for r in rates} for m, rates in M.MODES.items()}))

    def test_bad_requests_are_refused_before_any_upload(self):
        link = 'https://cdn.example.com/a.mp4'
        for changes in ({'seconds': 50.5}, {'seconds': None}, {'seconds': 0}, {'seconds': float('nan')}, {'seconds': True},
                        {'seconds': '6'}, {'link': link}, {'video_id': None}, {'video_id': self.image},
                        {'image_id': self.video}, {'video_id': None, 'link': 'http://cdn.example.com/a.mp4'}):
            with self.assertRaises(Error, msg=changes):
                M.prepare(self.root, 1, dict(self.body, **changes), self.call, self.put)
        self.assertEqual((self.call.tools, self.put.sent), ([], []))

    def test_crop_box_is_centered_9_16(self):
        self.assertEqual(M.crop_box(1280, 720), (438, 0, 404, 720))   # 가운데 세로 영역
        self.assertEqual(M.crop_box(1920, 1080), (657, 0, 606, 1080))
        self.assertEqual(M.crop_box(1080, 1350), (161, 0, 758, 1350))   # 4:5 는 좌우를 자른다
        self.assertEqual(M.crop_box(1080, 1920), (0, 0, 1080, 1920))   # 이미 9:16 이면 그대로
        for w, h in ((1280, 720), (1920, 1080), (1080, 1350), (720, 1280), (3840, 2160)):
            x, y, cw, ch = M.crop_box(w, h)
            self.assertTrue(abs(cw / ch - 9 / 16) <= 0.01, (w, h, cw, ch))
            self.assertTrue(0 <= x and x + cw <= w and 0 <= y and y + ch <= h, (w, h))

    def test_landscape_video_is_cropped_before_upload(self):
        seen = {}
        def fake_crop(cmd, **kw):
            seen['cmd'] = cmd
            Path(cmd[3]).write_bytes(MP4 + b'cropped')
            return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')
        with patch.object(M.subprocess, 'run', side_effect=fake_crop):
            job = M.prepare(self.root, 1, dict(self.body, width=1280, height=720), self.call, self.put)
        self.assertEqual(seen['cmd'][4:8], ['438', '0', '404', '720'])
        self.assertEqual(self.put.sent[1][1], MP4 + b'cropped')   # 올라간 것은 잘린 파일이다
        self.assertEqual(job['state'], 'ready')
        self.assertEqual(self.call.params('media_upload')[1]['content_type'], 'video/mp4')

    def test_crop_failure_refuses_before_upload(self):
        with patch.object(M.subprocess, 'run', return_value=subprocess.CompletedProcess([], 5, stdout='', stderr='')):
            with self.assertRaises(Error) as ctx:
                M.prepare(self.root, 1, dict(self.body, width=1280, height=720), self.call, self.put)
        self.assertIn('9:16', str(ctx.exception))
        self.assertEqual((self.call.tools, self.put.sent), ([], []))

    def test_missing_or_bad_size_is_refused_before_upload(self):
        for changes in ({'width': None, 'height': None}, {'width': '1080', 'height': '1920'}, {'width': 0, 'height': 0}, {'width': True, 'height': 2}):
            with self.assertRaises(Error, msg=changes) as ctx:
                M.prepare(self.root, 1, dict(self.body, **changes), self.call, self.put)
            self.assertIn('화면 크기', str(ctx.exception))
        self.assertEqual((self.call.tools, self.put.sent), ([], []))
        self.assertEqual(self.ready()['state'], 'ready')

    def test_link_must_already_be_vertical(self):
        body = {'image_id': self.image, 'link': 'https://cdn.example.com/a.mp4', 'width': 1280, 'height': 720, 'consent': True}
        with self.assertRaises(Error) as ctx:
            M.prepare(self.root, 1, body, self.call, self.put)
        self.assertIn('링크', str(ctx.exception))
        self.assertEqual((self.call.tools, self.put.sent), ([], []))

    def test_other_users_file_is_not_usable(self):
        for body in (self.body, dict(self.body, image_id='../1/' + self.image)):
            self.refused(404, M.prepare, self.root, 2, body, self.call, self.put)
        self.assertEqual(self.call.tools, [])

    def test_failed_upload_leaves_no_job(self):
        for answers in ({'media_upload': BridgeError('x', False)}, {'media_upload': '업로드할 수 없습니다'}, {'balance': BridgeError('x', True)}):
            self.refused(503, M.prepare, self.root, 1, self.body, Fake(**answers), self.put)
        self.assertEqual(M.listing(self.root, 1), [])


class ManyPhotoTests(Base):
    def many(self, count=2):
        ids = [self.image] + [M.save_file(self.root, 1, 'image', PNG) for _ in range(count - 1)]
        body = dict(self.body, image_ids=ids)
        del body['image_id']
        return M.prepare(self.root, 1, body, self.call, self.put)

    def test_several_photos_are_uploaded_together(self):
        job = self.many(2)
        self.assertEqual(self.call.tools.count('media_upload'), 3)
        self.assertEqual((job['images'], len(self.stored()[0]['image_medias'])), (2, 2))
        self.assertNotIn('image_medias', job)

    def test_photos_over_10mb_in_total_are_refused_before_upload(self):
        big = [M.save_file(self.root, 1, 'image', PNG + b'0' * (6 * 1024 * 1024)) for _ in range(2)]
        body = dict(self.body, image_ids=big)
        del body['image_id']
        self.refused(413, M.prepare, self.root, 1, body, self.call, self.put)
        self.assertEqual(self.call.tools, [])

    def test_bad_photo_lists_are_refused(self):
        for ids in ([], [self.image] * 2, [self.image] * 11, self.image, [None]):
            body = dict(self.body, image_ids=ids)
            del body['image_id']
            with self.assertRaises(Error, msg=ids):
                M.prepare(self.root, 1, body, self.call, self.put)
        self.assertEqual(self.call.tools, [])

    def test_genjutsu_sends_every_photo(self):
        job = self.many(3)
        call = Fake(generate_video={'jobs': [{'job_id': JOB}]})
        self.confirm(job, call, model='genjutsu', resolution='480p')
        medias = call.params('generate_video')[0]['params']['medias']
        self.assertEqual([m['role'] for m in medias], ['image_references'] * 3 + ['video_references'])

    def test_one_character_mode_needs_one_photo(self):
        job = self.many(2)
        self.refused(400, self.confirm, job)
        self.assertNotIn('motion_control', self.call.tools)
        self.assertEqual(self.stored()[0]['state'], 'ready')

    def test_long_video_accepted_but_kling_refused_over_30s(self):
        self.body['seconds'] = 50
        job = self.ready()
        self.refused(400, lambda: self.confirm(job, model='kling'))
        self.assertNotIn('motion_control', self.call.tools)
        call = Fake(generate_video={'jobs': [{'job_id': JOB}]})
        self.confirm(job, call, model='genjutsu', resolution='480p')
        self.assertIn('generate_video', call.tools)


class ConfirmTests(Base):
    def test_confirm_saves_submitting_before_calling(self):
        job = self.ready()
        seen = {}

        def generate(params):
            seen['state'] = self.stored()[0]['state']
            return {'results': [{'id': JOB}]}
        call = Fake(motion_control=generate)
        done = self.confirm(job, call)
        self.assertEqual(seen['state'], 'submitting')
        self.assertEqual(call.log, [('motion_control', {'params': {'image_id': IMG, 'motion_video_id': VID,
                                                                  'resolution': '720p', 'scene_control': 'video'}})])
        self.assertEqual((done['state'], done['request_id'], done['resolution'], done['scene']), ('running', JOB, '720p', 'video'))

    def test_genjutsu_moves_both_characters_with_one_request(self):
        job = self.ready()
        call = Fake(generate_video={'jobs': [{'job_id': JOB, 'status': 'queued'}]})
        done = self.confirm(job, call, model='genjutsu', resolution='480p')
        self.assertEqual(call.log, [('generate_video', {'params': {
            'model': 'hf_mult_motion_control', 'resolution': '480p',
            'medias': [{'role': 'image_references', 'value': IMG}, {'role': 'video_references', 'value': VID}]}})])
        self.assertEqual((done['state'], done['request_id'], done['model'], done['resolution']), ('running', JOB, 'genjutsu', '480p'))

    def test_model_must_match_its_resolutions(self):
        job = self.ready()
        for changes in ({'model': 'genjutsu', 'resolution': '1080p'}, {'model': 'kling', 'resolution': '480p'},
                        {'model': 'sora'}, {'model': None}):
            with self.assertRaises(Error, msg=changes):
                self.confirm(job, **changes)
        self.assertEqual(self.call.tools.count('generate_video') + self.call.tools.count('motion_control'), 0)

    def test_job_id_field_is_also_understood(self):
        job = self.ready()
        done = self.confirm(job, Fake(motion_control={'data': {'job_id': 'abc'}}))
        self.assertEqual((done['state'], done['request_id']), ('running', 'abc'))

    def test_bad_options_send_nothing(self):
        job = self.ready()
        for changes in ({'resolution': '4k'}, {'scene': 'sky'}, {'scene': 'image'}, {'resolution': None}):
            with self.assertRaises(Error, msg=changes):
                self.confirm(job, **changes)
        self.assertNotIn('motion_control', self.call.tools)
        self.assertEqual(self.stored()[0]['state'], 'ready')

    def test_two_confirms_send_once(self):
        job = self.ready()
        entered, release = threading.Event(), threading.Event()

        def generate(params):
            entered.set()
            release.wait(5)
            return {'results': [{'id': JOB}]}
        call = Fake(motion_control=generate)
        first = threading.Thread(target=self.confirm, args=(job, call))
        first.start()
        self.assertTrue(entered.wait(5))
        try:
            self.refused(409, self.confirm, job, call)
            # 보내는 중인 작업은 목록을 봐도 unknown 으로 바뀌지 않고, 지울 수도 없다
            self.assertEqual(M.listing(self.root, 1)[0]['state'], 'submitting')
            self.refused(409, M.delete, self.root, 1, {'id': job['id']})
        finally:
            release.set()
            first.join(5)
        self.assertEqual(call.tools, ['motion_control'])
        self.assertEqual(self.stored()[0]['state'], 'running')

    def test_running_job_blocks_another_generation(self):
        first, second = self.ready(), self.ready()
        self.confirm(first)
        self.refused(409, self.confirm, second)
        self.assertEqual(self.call.tools.count('motion_control'), 1)

    def test_running_job_of_another_user_blocks_too(self):
        # 크레딧은 힉스필드 계정 하나에서 나간다.
        self.confirm(self.ready())
        body = {'image_id': M.save_file(self.root, 2, 'image', PNG), 'link': 'https://cdn.example.com/a.mp4', 'width': 720, 'height': 1280, 'consent': True}
        other = M.prepare(self.root, 2, body, self.call, self.put)
        self.refused(409, M.confirm, self.root, 2, {'id': other['id'], 'resolution': '720p', 'scene': 'video'}, self.call)
        self.assertEqual(self.call.tools.count('motion_control'), 1)

    def test_timeout_becomes_unknown_and_is_never_resent(self):
        job = self.ready()
        call = Fake(motion_control=BridgeError('시간 초과', True))
        self.assertEqual(self.confirm(job, call)['state'], 'unknown')
        self.refused(409, self.confirm, job, call)
        self.assertEqual(call.tools, ['motion_control'])

    def test_unexpected_error_becomes_unknown(self):
        job = self.ready()
        self.assertEqual(self.confirm(job, Fake(motion_control=ValueError('boom')))['state'], 'unknown')
        self.assertEqual(self.stored()[0]['state'], 'unknown')

    def test_refused_before_sending_returns_to_ready(self):
        job = self.ready()
        self.refused(503, self.confirm, job, Fake(motion_control=BridgeError('막힘', False)))
        self.assertEqual(self.stored()[0]['state'], 'ready')
        self.assertEqual(self.confirm(job)['state'], 'running')

    def test_result_without_job_id_is_unknown_and_keeps_raw(self):
        job = self.ready()
        done = self.confirm(job, Fake(motion_control='크레딧이 부족합니다'))
        self.assertEqual(done['state'], 'unknown')
        self.assertNotIn('raw', done)
        self.assertEqual(self.stored()[0]['raw'], '크레딧이 부족합니다')

    def test_leftover_submitting_after_restart_becomes_unknown(self):
        job = self.ready()
        jobs = self.stored()
        jobs[0]['state'] = 'submitting'
        (self.root / '1' / 'jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
        self.assertEqual(M.listing(self.root, 1)[0]['state'], 'unknown')
        self.assertEqual(self.stored()[0]['state'], 'unknown')
        self.refused(409, self.confirm, job)
        self.assertNotIn('motion_control', self.call.tools)

    def test_broken_job_file_is_not_overwritten(self):
        job = self.ready()
        path = self.root / '1' / 'jobs.json'
        path.write_text('{broken', encoding='utf-8')
        self.refused(500, self.confirm, job)
        self.refused(500, M.prepare, self.root, 1, self.body, self.call, self.put)
        self.assertEqual(path.read_text(encoding='utf-8'), '{broken')
        self.assertNotIn('motion_control', self.call.tools)


class RefreshTests(Base):
    def running(self):
        return self.confirm(self.ready())

    def refresh(self, job, answer, runner=None):
        call = Fake(jobs_wait=answer)
        self.runner = runner or Runner()
        return M.refresh(self.root, 1, {'id': job['id']}, call, self.runner), call

    def done_answer(self):
        return {'jobs': [{'job_id': JOB, 'status': 'completed', 'results': {'raw': {'url': OUT}}}]}

    def test_refresh_completed_stores_https_video_url(self):
        job = self.running()
        waiting, call = self.refresh(job, {'jobs': [{'job_id': JOB, 'status': 'completed', 'url': 'http://cdn.example.com/a.mp4'}]})
        # http 주소만 있는 완성은 결과로 쓰지 않고 unknown 으로 둔다(힉스필드에서 직접 확인)
        self.assertEqual((waiting['state'], waiting['video_url']), ('unknown', None))
        self.assertEqual(call.log, [('jobs_wait', {'jobs': [{'index': 0, 'job_id': JOB}], 'timeout_seconds': 0})])
        job = self.confirm(self.ready())
        done, _ = self.refresh(job, {'jobs': [{'job_id': JOB, 'status': 'completed',
                                              'params': {'motion': 'https://cdn.example.com/my-input.mp4'},
                                              'results': {'raw': {'url': OUT}}}]})
        self.assertEqual((done['state'], done['sound']), ('completed', 'original'))
        self.assertEqual(self.runner.urls, [OUT])   # 결과 영상만 내려받는다(첨부 원본은 이미 있다)

    def test_original_sound_is_added_before_completed(self):
        done, _ = self.refresh(self.running(), self.done_answer())
        name = done['video_url'].rsplit('/', 1)[1]
        self.assertEqual(done['video_url'], '/api/motion/video/' + name)
        merged = self.root / '1' / name
        self.assertEqual(merged.read_bytes(), b'merged:' + self.video.encode())   # 소리는 첨부한 원본 영상에서
        self.assertEqual(merged.stat().st_mode & 0o777, 0o600)
        swift = [a for a in self.runner.log if a[0] == 'swift'][0]
        self.assertEqual((Path(swift[1]).name, Path(swift[3]).name), ('add_audio.swift', self.video))
        for key in ('hf_url', 'link', 'audio_file', 'sound_file', 'sound_tries'):
            self.assertNotIn(key, done)
        self.assertEqual(M.sound_file(self.root, 1, name), merged)
        leftovers = sorted(p.name for p in (self.root / '1').glob('*.mp4'))
        self.assertEqual(leftovers, sorted([self.video, name]))   # 내려받은 소리 없는 영상은 지운다

    def test_source_without_sound_keeps_the_plain_video(self):
        done, _ = self.refresh(self.running(), self.done_answer(), Runner(swift=M.NO_SOUND))
        self.assertEqual((done['state'], done['sound']), ('completed', 'none'))
        name = done['video_url'].rsplit('/', 1)[1]
        self.assertEqual((self.root / '1' / name).read_bytes(), b'downloaded:' + OUT.encode())

    def test_merge_failure_retries_then_shows_video_without_sound(self):
        job = self.running()
        first, _ = self.refresh(job, self.done_answer(), Runner(swift=5))
        self.assertEqual((first['state'], first.get('sounding')), ('running', True))
        call = Fake(jobs_wait=must_not_be_called)
        second = M.refresh(self.root, 1, {'id': job['id']}, call, Runner(curl=22))
        self.assertEqual(second['state'], 'running')
        third = M.refresh(self.root, 1, {'id': job['id']}, call, Runner(swift=5))
        self.assertEqual((third['state'], third['video_url'], third['sound']), ('completed', OUT, 'failed'))
        self.assertEqual(call.log, [])   # 완성 뒤에는 힉스필드에 다시 묻지 않는다

    def test_link_job_takes_sound_from_the_link(self):
        link = 'https://www.youtube.com/shorts/abcdefghijk'
        with patch.object(M, 'check_link', return_value=link):
            job = M.prepare(self.root, 1, {'image_id': self.image, 'link': link, 'width': 1080, 'height': 1920, 'consent': True}, self.call, self.put)
        done, _ = self.refresh(self.confirm(job), self.done_answer())
        self.assertEqual(self.runner.urls, [OUT, link])
        self.assertEqual(done['sound'], 'original')
        self.assertEqual(len(list((self.root / '1').glob('*.mp4'))), 2)   # 원본 첨부 + 결과(링크 영상 임시 파일은 지운다)

    def test_old_completed_job_gets_sound_on_next_refresh(self):
        job = self.running()
        jobs = self.stored()
        jobs[0].update(state='completed', video_url=OUT)
        for key in ('audio_file', 'link'):
            jobs[0].pop(key)
        (self.root / '1' / 'jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
        listed = M.listing(self.root, 1)[0]
        self.assertEqual((listed['state'], listed['video_url'], listed['sounding']), ('running', None, True))
        done = M.refresh(self.root, 1, {'id': job['id']}, Fake(jobs_wait=must_not_be_called), Runner())
        self.assertEqual(done['sound'], 'original')
        self.assertEqual(M.listing(self.root, 1)[0]['state'], 'completed')   # 한 번만 옮긴다

    def test_delete_removes_the_merged_video(self):
        done, _ = self.refresh(self.running(), self.done_answer())
        merged = self.root / '1' / done['video_url'].rsplit('/', 1)[1]
        M.delete(self.root, 1, {'id': done['id']})
        self.assertFalse(merged.exists())

    def test_sound_file_rejects_other_names(self):
        for name in ('../jobs.json', 'jobs.json', 'a' * 32 + '.png', None):
            with self.assertRaises(Error):
                M.sound_file(self.root, 1, name)

    def test_input_video_address_is_not_taken_as_result(self):
        done, _ = self.refresh(self.running(), {'jobs': [{'job_id': JOB, 'status': 'completed',
                                                         'params': {'motion': 'https://cdn.example.com/my-input.mp4'}}]})
        self.assertEqual((done['state'], done['video_url']), ('unknown', None))

    def test_status_of_another_job_is_ignored(self):
        done, _ = self.refresh(self.running(), {'jobs': [{'job_id': 'other', 'status': 'completed', 'url': OUT}]})
        self.assertEqual((done['state'], done['video_url']), ('running', None))

    def test_failure_states(self):
        for status in ('failed', 'nsfw', 'ip_detected', 'canceled'):
            job = self.running()
            done, _ = self.refresh(job, {'jobs': [{'job_id': JOB, 'status': status}]})
            self.assertEqual(done['state'], 'failed', status)
            self.assertEqual(done['fail'], status)

    def test_failure_reason_is_kept_for_the_screen(self):
        done, _ = self.refresh(self.running(), {'jobs': [{'job_id': JOB, 'status': 'ip_detected', 'error': '저작권 제한으로 인해 거부되었어요.'}]})
        self.assertEqual((done['state'], done['fail'], done['reason']), ('failed', 'ip_detected', '저작권 제한으로 인해 거부되었어요.'))
        done, _ = self.refresh(self.running(), {'jobs': [{'job_id': JOB, 'status': 'failed', 'error': 'see https://x.example/log'}]})
        self.assertEqual(done['reason'], '')   # 주소가 섞인 안내는 보여 주지 않는다

    def test_old_failed_job_reads_reason_from_saved_answer(self):
        job = self.running()
        jobs = M._jobs(self.root, 1)
        jobs[0].update(state='failed', raw={'jobs': [{'job_id': JOB, 'status': 'ip_detected', 'error': '저작권 제한으로 인해 거부되었어요.'}]})
        M._save(self.root, 1, jobs)
        seen = M.listing(self.root, 1)[0]
        self.assertEqual((seen['fail'], seen['reason']), ('ip_detected', '저작권 제한으로 인해 거부되었어요.'))
        self.assertNotIn('raw', seen)

    def test_refresh_error_keeps_running(self):
        job = self.running()
        self.refused(503, M.refresh, self.root, 1, {'id': job['id']}, Fake(jobs_wait=BridgeError('x', True)))
        self.assertEqual(self.stored()[0]['state'], 'running')

    def test_refresh_does_not_ask_about_finished_or_waiting_jobs(self):
        job = self.ready()
        same, call = self.refresh(job, {})
        self.assertEqual((same['state'], call.tools), ('ready', []))

    def test_completed_without_result_address_is_not_stuck(self):
        # 완성이라는데 결과 주소를 못 찾으면 unknown 으로 둔다. running 에 머물면 새 생성과 삭제가 영원히 막힌다.
        job = self.running()
        done, _ = self.refresh(job, {'jobs': [{'job_id': JOB, 'status': 'completed', 'url': 'https://cdn.example.com/out.webm'}]})
        self.assertEqual(done['state'], 'unknown')
        self.assertEqual(M.delete(self.root, 1, {'id': job['id']}), [])

    def test_running_too_long_becomes_unknown(self):
        job = self.running()
        jobs = self.stored()
        jobs[0]['sent_at'] -= M.STALE_SECONDS + 1
        (self.root / '1' / 'jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
        done, _ = self.refresh(job, {'jobs': []})
        self.assertEqual(done['state'], 'unknown')
        self.confirm(self.ready())   # 다른 영상을 다시 만들 수 있다

    def test_delete_refuses_active_job(self):
        job = self.running()
        self.refused(409, M.delete, self.root, 1, {'id': job['id']})
        self.refresh(job, {'jobs': [{'job_id': JOB, 'status': 'failed'}]})
        self.assertEqual(M.delete(self.root, 1, {'id': job['id']}), [])

    def test_listing_is_newest_first_and_private_per_user(self):
        first, second = self.ready(), self.ready()
        self.assertEqual([j['id'] for j in M.listing(self.root, 1)], [second['id'], first['id']])
        self.assertEqual(M.listing(self.root, 2), [])
        self.refused(404, M.delete, self.root, 2, {'id': first['id']})


if __name__ == '__main__':
    unittest.main()


class ModelChoiceTests(Base):
    """모델 고르기와 요청사항. 요청사항은 Seedance 만 쓴다."""

    def test_every_model_has_an_estimate(self):
        self.assertEqual((M.estimate(5, 'genjutsu_lite', '480p'), M.estimate(5, 'genjutsu_lite', '720p'),
                          M.estimate(5, 'seedance', '480p'), M.estimate(6, 'seedance', '720p'),
                          M.estimate(5, 'seedance_flash', '480p'), M.estimate(2, 'seedance_flash', '480p')),
                         (5, 10, 19, 51, 13, 10))   # Seedance 는 4초보다 짧게 만들지 않는다
        self.assertEqual(set(self.ready()['estimate']), set(M.MODELS))

    def test_genjutsu_lite_uses_the_flash_model(self):
        job = self.ready()
        call = Fake(generate_video={'jobs': [{'job_id': JOB}]})
        self.confirm(job, call, model='genjutsu_lite', resolution='720p')
        self.assertEqual(call.log, [('generate_video', {'params': {
            'model': 'hf_mult_motion_control_flash', 'resolution': '720p',
            'medias': [{'role': 'image_references', 'value': IMG}, {'role': 'video_references', 'value': VID}]}})])

    def test_seedance_sends_the_request_text(self):
        job = self.ready()
        call = Fake(generate_video={'jobs': [{'job_id': JOB}]})
        done = self.confirm(job, call, model='seedance', resolution='480p', prompt='  배경을 밤으로 해 주세요  ')
        params = call.params('generate_video')[0]['params']
        self.assertEqual({k: v for k, v in params.items() if k != 'prompt'}, {
            'model': 'seedance_2_5', 'mode': 'omni_reference', 'resolution': '480p', 'duration': 6, 'aspect_ratio': '9:16',
            'generate_audio': False,
            'medias': [{'role': 'image_references', 'value': IMG}, {'role': 'video_references', 'value': VID}]})
        self.assertTrue(params['prompt'].endswith('배경을 밤으로 해 주세요'))
        self.assertEqual((done['model'], done['prompt'], done['state']), ('seedance', '배경을 밤으로 해 주세요', 'running'))

    def test_seedance_flash_without_request_still_has_a_prompt(self):
        job = self.ready()
        call = Fake(generate_video={'jobs': [{'job_id': JOB}]})
        done = self.confirm(job, call, model='seedance_flash', resolution='720p')
        params = call.params('generate_video')[0]['params']
        self.assertEqual((params['model'], params['resolution']), ('seedance_2_5_flash', '720p'))
        self.assertTrue(params['prompt'])
        self.assertIsNone(done['prompt'])

    def test_link_video_is_made_5_seconds_long(self):
        self.body = {'image_id': self.image, 'link': 'https://cdn.example.com/dance.mp4', 'width': 1080, 'height': 1920, 'consent': True}
        job = self.ready()
        call = Fake(generate_video={'jobs': [{'job_id': JOB}]})
        self.confirm(job, call, model='seedance', resolution='480p')
        self.assertEqual(call.params('generate_video')[0]['params']['duration'], 5)

    def test_models_without_request_support_ignore_it(self):
        job = self.ready()
        done = self.confirm(job, model='kling', resolution='720p', prompt='밤 배경')
        self.assertEqual(self.call.params('motion_control')[0], {'params': {'image_id': IMG, 'motion_video_id': VID,
                                                                           'resolution': '720p', 'scene_control': 'video'}})
        self.assertIsNone(done['prompt'])

    def test_bad_request_text_sends_nothing(self):
        job = self.ready()
        for prompt in ('가' * (M.MAX_PROMPT + 1), 12, ['밤']):
            with self.assertRaises(Error, msg=prompt):
                self.confirm(job, model='seedance', resolution='480p', prompt=prompt)
        self.assertNotIn('generate_video', self.call.tools)
        self.assertEqual(self.stored()[0]['state'], 'ready')


class MakeTests(Base):
    """한 번 눌러 올리기와 생성 요청을 이어서 한다."""
    def test_one_click_uploads_then_generates_once(self):
        call = Fake(motion_control={'results': [{'id': JOB}]})
        job = M.make(self.root, 1, dict(self.body, model='kling', resolution='720p'), call, self.put)
        self.assertEqual(call.tools, ['media_upload', 'media_confirm', 'media_upload', 'media_confirm', 'balance', 'motion_control'])
        self.assertEqual((job['state'], job['model'], job['resolution']), ('running', 'kling', '720p'))
        self.assertEqual(len(self.stored()), 1)

    def test_a_bad_choice_uploads_nothing(self):
        for bad in [{'model': 'nope', 'resolution': '720p'}, {'model': 'kling', 'resolution': '480p'}, {'model': 'genjutsu'}]:
            self.refused(400, M.make, self.root, 1, dict(self.body, **bad), self.call, self.put)
        self.assertEqual((self.call.tools, self.put.sent), ([], []))

    def test_one_character_mode_with_two_photos_uploads_nothing(self):
        other = M.save_file(self.root, 1, 'image', PNG)
        body = dict(self.body, image_ids=[self.image, other], model='kling', resolution='720p')
        body.pop('image_id')
        self.refused(400, M.make, self.root, 1, body, self.call, self.put)
        self.assertEqual(self.put.sent, [])

