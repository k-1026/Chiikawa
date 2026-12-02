"""인스타그램이 파일을 가져갈 임시 주소를 Supabase Storage 로 만드는 부분. 실제 Supabase 는 부르지 않는다."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sns_publish_v06 as P
import sns_relay_v06 as R
from auth_v06 import Error
from sns_fakes import FakeHttp, reply, NetError
import test_sns_publish_v06 as T

BASE = 'https://proj.supabase.co'
KEY = 'service-role-secret'
SIGNED = '/object/sign/sns-temp/NAME?token=abc'


def raw(status, text):
    from sns_http_v06 import Resp
    return Resp(status, {}, text.encode())


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / 'f1'
        self.file.write_bytes(b'video-bytes')
        self.http = FakeHttp()
        self.relay = R.Relay(BASE + '/', KEY, self.http)

    def tearDown(self):
        self.dir.cleanup()

    def test_upload_then_signed_address(self):
        self.http.replies = [reply(200, {'Key': 'sns-temp/x'}), reply(200, {'signedURL': SIGNED})]
        url, name = self.relay.put(self.file, 'video/mp4', 3600)
        up, sign = self.http.calls
        self.assertRegex(name, r'^[A-Za-z0-9_-]{32}\.mp4$')
        self.assertEqual((up.method, up.url, up.data), ('POST', BASE + '/storage/v1/object/sns-temp/' + name, b'video-bytes'))
        self.assertEqual(up.headers, {'Authorization': 'Bearer ' + KEY, 'apikey': KEY, 'Content-Type': 'video/mp4',
                                      'x-upsert': 'false', 'Cache-Control': 'no-store'})
        self.assertEqual((sign.method, sign.url), ('POST', BASE + '/storage/v1/object/sign/sns-temp/' + name))
        self.assertEqual(json.loads(sign.data), {'expiresIn': 3600})
        self.assertEqual(sign.headers['Content-Type'], 'application/json')
        self.assertEqual(url, BASE + '/storage/v1' + SIGNED)

    def test_image_name_and_type(self):
        self.http.replies = [reply(200, {}), reply(200, {'signedURL': SIGNED})]
        _url, name = self.relay.put(self.file, 'image/jpeg', 60)
        self.assertTrue(name.endswith('.jpg'))
        self.assertEqual(self.http.calls[0].headers['Content-Type'], 'image/jpeg')

    def test_missing_bucket_is_made_private_once(self):
        self.http.replies = [raw(400, '{"statusCode":"404","error":"Bucket not found","message":"Bucket not found"}'),
                             reply(200, {'name': 'sns-temp'}), reply(200, {}), reply(200, {'signedURL': SIGNED})]
        self.relay.put(self.file, 'video/mp4', 3600)
        first, make, again, _sign = self.http.calls
        self.assertEqual((make.method, make.url), ('POST', BASE + '/storage/v1/bucket'))
        # 크기 제한은 정하지 않는다: Supabase 무료 요금제(파일당 50MB)보다 큰 값을 주면 저장소 만들기 자체가 거절된다(413)
        self.assertEqual(json.loads(make.data), {'id': 'sns-temp', 'name': 'sns-temp', 'public': False})
        self.assertEqual(first.url, again.url)

    def test_upload_failure_stops_before_signing(self):
        for bad in (reply(500, {}), raw(403, 'denied'), NetError('x')):
            with self.subTest(bad=bad):
                self.http.replies, self.http.calls[:] = [bad], []
                with self.assertRaises(Error) as caught:
                    self.relay.put(self.file, 'video/mp4', 3600)
                self.assertEqual(caught.exception.status, 502)
                self.assertNotIn(KEY, str(caught.exception))
                self.assertEqual(len(self.http.calls), 1)

    def test_sign_failure_deletes_the_upload(self):
        self.http.replies = [reply(200, {}), reply(500, {}), reply(200, [])]
        with self.assertRaises(Error):
            self.relay.put(self.file, 'video/mp4', 3600)
        _up, _sign, gone = self.http.calls
        name = _up.url.rsplit('/', 1)[1]
        self.assertEqual((gone.method, gone.url, json.loads(gone.data)),
                         ('DELETE', BASE + '/storage/v1/object/sns-temp', {'prefixes': [name]}))

    def test_delete_never_raises_and_logs_only_the_kind(self):
        self.http.replies = [NetError('secret-url')]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.relay.delete(['a.mp4'])
        self.assertIn('NetError', out.getvalue())
        self.assertNotIn('secret', out.getvalue())
        self.relay.delete([])  # 지울 것이 없으면 부르지 않는다
        self.assertEqual(len(self.http.calls), 1)

    def test_from_env(self):
        self.assertIsNone(R.Relay.from_env({}, self.http))
        self.assertIsNone(R.Relay.from_env({'SUPABASE_URL': BASE}, self.http))
        self.assertIsNone(R.Relay.from_env({'SUPABASE_URL': 'http://plain.example', 'SUPABASE_SERVICE_ROLE_KEY': KEY}, self.http))
        relay = R.Relay.from_env({'SUPABASE_URL': ' ' + BASE + '/ ', 'SUPABASE_SERVICE_ROLE_KEY': ' ' + KEY + ' '}, self.http)
        self.assertEqual((relay.base, relay.key), (BASE, KEY))


class RelayPublishTests(T.InstagramBase):
    """서버에 공개 주소가 없어도(내 컴퓨터) 임시 저장소 주소로 릴스를 올리고, 끝나면 지운다."""
    def relayed(self):
        return P.Publisher(self.sns, self.connect, self.files, self.http, origin=lambda: '', sleep=self.sleep,
                           spawn=lambda f: f(), relay=R.Relay(BASE, KEY, self.http))

    def test_reel_without_public_origin(self):
        pub = self.relayed()
        self.http.replies = [reply(200, {}), reply(200, {'signedURL': SIGNED}), T.made('C1'), T.status('FINISHED'),
                             T.made('MEDIA1'), T.permalink(), reply(200, [])]
        job = pub.submit(self.manager, self.ig([self.upload()]))
        self.ended(job, 'done', pub)
        up, _sign, create = self.http.calls[:3]
        self.assertEqual(json.loads(create.data)['video_url'], BASE + '/storage/v1' + SIGNED)
        gone = self.http.calls[-1]
        self.assertEqual((gone.method, json.loads(gone.data)), ('DELETE', {'prefixes': [up.url.rsplit('/', 1)[1]]}))

    def test_relay_failure_fails_the_job_and_cleans_up(self):
        pub = self.relayed()
        self.http.replies = [reply(500, {})]
        job = pub.submit(self.manager, self.ig([self.upload()]))
        self.ended(job, 'failed', pub)
        self.assertEqual(self.published(), [])

    def test_carousel_removes_every_relay_file(self):
        pub = self.relayed()
        a, b = self.picture(10), self.picture(20)
        self.http.replies = [reply(200, {}), reply(200, {'signedURL': SIGNED}), reply(200, {}), reply(200, {'signedURL': SIGNED}),
                             T.made('K1'), T.made('K2'), T.status('FINISHED'), T.status('FINISHED'), T.made('P1'),
                             T.status('FINISHED'), T.made('MEDIA1'), T.permalink(), reply(200, [])]
        job = pub.submit(self.manager, self.ig([a, b], kind='carousel'))
        self.ended(job, 'done', pub)
        uploads = [c.url.rsplit('/', 1)[1] for c in self.http.calls if c.method == 'POST' and '/storage/v1/object/sns-temp/' in c.url]
        self.assertEqual(json.loads(self.http.calls[-1].data), {'prefixes': uploads})


if __name__ == '__main__':
    unittest.main()
