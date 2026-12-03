"""인스타그램이 영상·이미지를 가져갈 임시 공개 주소를 Supabase Storage 로 만든다.

인스타그램은 파일을 직접 받지 않고 우리가 알려 준 주소에서 가져간다. 내 컴퓨터(localhost)에서 켠 시연 사이트는
밖에서 들어올 수 없으므로, 파일을 비공개 저장소 sns-temp 에 잠깐 올리고 정해진 시간만 열리는 서명 주소를 준다.
게시가 끝나면(성공·실패 모두) 지운다. SUPABASE_URL 과 SUPABASE_SERVICE_ROLE_KEY 가 있을 때만 쓴다.
키와 서명 주소는 기록하지 않고 오류 문구에도 넣지 않는다."""
import json
import secrets

from auth_v06 import Error
import sns_http_v06

BUCKET = 'sns-temp'
EXT = {'video/mp4': '.mp4', 'image/jpeg': '.jpg'}
FAILED = '인스타그램이 가져갈 임시 주소를 만들지 못했어요. 잠시 뒤 다시 시도해 주세요.'


class Relay:
    def __init__(self, base, key, http=sns_http_v06.call, bucket=BUCKET):
        self.base, self.key, self.http, self.bucket = base.strip().rstrip('/'), key.strip(), http, bucket

    @classmethod
    def from_env(cls, env, http=sns_http_v06.call):
        base = (env.get('SUPABASE_URL') or '').strip().rstrip('/')
        key = (env.get('SUPABASE_SERVICE_ROLE_KEY') or '').strip()
        if not key or not base.startswith('https://'):
            return None
        return cls(base, key, http)

    def _headers(self, kind='application/json', **extra):
        return {'Authorization': 'Bearer ' + self.key, 'apikey': self.key, 'Content-Type': kind, **extra}

    def _call(self, method, path, headers, data, timeout=30):
        try:
            return self.http(method, self.base + '/storage/v1' + path, headers=headers, data=data, timeout=timeout)
        except sns_http_v06.NetError:
            return None

    def _upload(self, name, data, kind):
        return self._call('POST', '/object/%s/%s' % (self.bucket, name),
                          self._headers(kind, **{'x-upsert': 'false', 'Cache-Control': 'no-store'}), data, timeout=300)

    def _make_bucket(self):
        # 크기 제한은 프로젝트 요금제 기본값을 따른다. 요금제보다 큰 값(예: 100MB)을 주면 Supabase 가 저장소 만들기를 거절한다(413)
        body = {'id': self.bucket, 'name': self.bucket, 'public': False}
        self._call('POST', '/bucket', self._headers(), json.dumps(body).encode())

    def put(self, path, kind, seconds):
        """파일을 올리고 (서명 주소, 저장 이름)을 돌려준다. 실패하면 올린 것을 지우고 Error."""
        name = secrets.token_urlsafe(24) + EXT.get(kind, '')
        data = path.read_bytes()
        got = self._upload(name, data, kind)
        if got is not None and got.status in (400, 404) and b'not found' in (got.body or b'').lower():
            self._make_bucket()  # 처음 한 번: 비공개 저장소를 만든다
            got = self._upload(name, data, kind)
        if got is None or got.status not in (200, 201):
            raise Error(FAILED, 502)
        signed = self._call('POST', '/object/sign/%s/%s' % (self.bucket, name), self._headers(),
                            json.dumps({'expiresIn': int(seconds)}).encode())
        link = signed.json().get('signedURL') or signed.json().get('signedUrl') if signed is not None and signed.status == 200 else ''
        if not isinstance(link, str) or not link.startswith('/'):
            self.delete([name])
            raise Error(FAILED, 502)
        return self.base + '/storage/v1' + link, name

    def delete(self, names):
        """올린 파일을 지운다. 실패해도 멈추지 않는다(종류만 기록)."""
        if not names:
            return
        try:
            got = self.http('DELETE', '%s/storage/v1/object/%s' % (self.base, self.bucket), headers=self._headers(),
                            data=json.dumps({'prefixes': list(names)}).encode(), timeout=30)
            if got.status not in (200, 204):
                print('sns relay cleanup failed: status %d' % got.status, flush=True)
        except Exception as e:
            print('sns relay cleanup failed: ' + type(e).__name__, flush=True)
