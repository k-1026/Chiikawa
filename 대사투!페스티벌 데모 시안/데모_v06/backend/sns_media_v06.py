"""SNS 게시용 파일: 조각으로 받기, 내용 검사·JPEG 변환, 인스타그램이 가져갈 임시 공개 주소, 삭제.
파일 목록은 메모리에만 있고 본문은 임시 폴더의 daesatu_sns 에 둔다(서버가 다시 시작되면 모두 사라진다).
디스크의 파일 이름은 서버가 만든 ID 뿐이다. 공개 주소 이름은 로그에 남기지 않는다."""
import hashlib
import os
import re
import secrets
import stat
import tempfile
import threading
from pathlib import Path

from auth_v06 import Error, now

CHUNK = 3 * 1024 * 1024
VIDEO_MAX = 100 * 1024 * 1024
IMAGE_MAX = 8 * 1024 * 1024
TOTAL_MAX = 300 * 1024 * 1024
PENDING_MAX = 10          # 사용자당 아직 게시에 쓰지 않은 파일 수(캐러셀 최대 10장)
KEEP_SECONDS = 86400        # 어떤 파일이든 만든 뒤 이 시간이 지나면 지운다
IDLE_UNFINISHED = 15 * 60   # 올리다 만 파일: 마지막으로 조각을 받은 뒤
IDLE_FINISHED = 2 * 3600    # 다 올렸지만 게시에 쓰지 않은 파일
PIXEL_MAX = 16_000_000      # 512MB 서버에서 풀 수 있는 크기. 3456×4320 은 통과한다
IMAGE_SIZE = (1080, 1350)
FOLDER = 'daesatu_sns'
OWN_NAME = re.compile(r'[0-9a-f]{32}(?:\.out)?')  # 이 모양의 파일만 지운다
KINDS = {'video': ('video/mp4', '.mp4'), 'image': ('image/jpeg', '.jpg')}

MISSING = '파일을 찾을 수 없어요. 파일을 다시 올려 주세요.'
BAD_VIDEO = 'MP4 영상 파일만 올릴 수 있어요.'
BAD_IMAGE = '이미지는 4:5 비율(권장 1080×1350)의 JPEG 또는 PNG 파일만 올릴 수 있어요.'
OLD_FILE = '서버에 올린 지 오래된 파일이에요. 파일을 다시 올려 주세요.'
BIG_IMAGE = '이미지의 화소 수가 너무 많아요. 1080×1350 크기의 JPEG 또는 PNG 파일로 올려 주세요.'

# 큰 이미지를 여러 개 동시에 풀면 메모리(512MB)가 모자라므로 한 번에 하나만 변환한다.
_IMAGE_LOCK = threading.Lock()


def _to_jpeg(source, target):
    """source 를 검사해 1080×1350 JPEG 로 target 에 저장한다. 투명한 곳은 흰색."""
    from PIL import Image
    turns = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
             5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
             8: Image.Transpose.ROTATE_90}
    try:
        with _IMAGE_LOCK:  # 저장이 끝날 때까지 잡는다
            image = Image.open(source, formats=['JPEG', 'PNG'])
            try:
                if image.width * image.height > PIXEL_MAX:  # 화소를 푸는 어떤 일(PNG 의 getexif 포함)보다 먼저 확인
                    raise Error(BIG_IMAGE)
                turn = image.getexif().get(0x0112)
                sideways = turn in (5, 6, 7, 8)
                width, height = (image.height, image.width) if sideways else image.size
                if width * 5 != height * 4 or image.mode.startswith('I'):
                    raise Error(BAD_IMAGE)
                want = IMAGE_SIZE[::-1] if sideways else IMAGE_SIZE
                image.draft('RGB', want)  # JPEG 은 풀 때부터 작게
                profile = image.info.get('icc_profile') if image.mode in ('RGB', 'RGBA') else None
                small = _flatten(image, max(1, image.width // (want[0] * 2)))
            finally:
                image.close()  # 잠금 안에서 푼 화소를 버린다. 거절 때도 오류 추적에 남아 다음 변환과 겹치지 않게
            if turn in turns:
                small = small.transpose(turns[turn])
            small.resize(IMAGE_SIZE, Image.Resampling.LANCZOS).save(target, 'JPEG', quality=90, icc_profile=profile)
    except Error:
        raise
    except OSError as e:
        if e.errno is not None:  # 디스크 문제. 파일 내용 탓이 아니다
            raise
        raise Error(BAD_IMAGE) from None
    except Exception:
        raise Error(BAD_IMAGE) from None


def _flatten(image, factor):
    """흰 바탕의 RGB 로 바꾸며 1/factor 로 줄인다. 띠 단위로 처리해 큰 이미지의 사본이 통째로 생기지 않게 한다."""
    from PIL import Image
    image.load()
    clear = image.mode in ('RGBA', 'LA', 'PA', 'RGBa', 'La') or 'transparency' in image.info
    result = Image.new('RGB', (-(-image.width // factor), -(-image.height // factor)), 'white')
    step = factor * 256
    for top in range(0, image.height, step):
        band = image.crop((0, top, image.width, min(top + step, image.height)))
        if clear:
            band = band.convert('RGBA')
            band = Image.alpha_composite(Image.new('RGBA', band.size, 'white'), band)
        band = band.convert('RGB')
        result.paste(band.reduce(factor) if factor > 1 else band, (0, top // factor))
    return result


def _sha256(path):
    value = hashlib.sha256()
    with open(path, 'rb') as f:
        while piece := f.read(1024 * 1024):
            value.update(piece)
    return value.hexdigest()


class Files:
    """root 는 daesatu_sns 폴더를 만들 상위 폴더(기본: 시스템 임시 폴더). 만들 때 그 폴더에 남은 파일을 비운다.
    여러 요청 스레드가 함께 쓴다: 목록은 _lock, 파일 하나의 쓰기·변환은 그 파일의 잠금으로 차례대로 처리한다."""

    def __init__(self, root=None, clock=now):
        self.clock = clock
        self.dir = Path(root or tempfile.gettempdir()) / FOLDER
        self._lock = threading.Lock()
        self._files, self._names = {}, {}
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = os.lstat(self.dir)  # 다른 곳을 가리키는 링크나 남의 폴더는 비우지도 쓰지도 않는다
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
            raise Error('파일을 받을 임시 폴더를 쓸 수 없어요. 운영자에게 문의해 주세요.', 503)
        os.chmod(self.dir, 0o700)
        with os.scandir(self.dir) as entries:
            for entry in entries:
                if OWN_NAME.fullmatch(entry.name) and (entry.is_symlink() or entry.is_file(follow_symlinks=False)):
                    os.unlink(entry.path)

    # ---- 목록 (_lock 을 잡고 부른다) ----
    def _own(self, user_id, file_id):
        record = self._files.get(file_id) if isinstance(file_id, str) else None
        if record is None or record['user_id'] != user_id:
            raise Error(MISSING, 404)
        return record

    def _remove(self, file_id):
        record = self._files.pop(file_id, None)
        if record is None:
            return
        self._names.pop(record['name'], None)
        for path in (self.dir / file_id, self.dir / (file_id + '.out')):
            path.unlink(missing_ok=True)

    def _expired(self, record, at):
        if at - record['created_at'] > KEEP_SECONDS:
            return True
        idle = IDLE_FINISHED if record['ready'] else IDLE_UNFINISHED
        return not record['taken'] and at - record['updated_at'] > idle

    def _sweep(self):
        at = self.clock()
        for file_id in [k for k, v in self._files.items() if self._expired(v, at)]:
            self._remove(file_id)

    # ---- 받기 ----
    def sweep(self):
        """게시에 쓰지 않고 쉬는 파일을 지운다. 24시간 지난 파일은 게시에 쓰는 중이어도 지운다."""
        with self._lock:
            self._sweep()

    def create(self, user_id, kind, size):
        self.sweep()
        if not isinstance(kind, str) or kind not in KINDS:
            raise Error('올릴 파일의 종류를 확인해 주세요.')
        if type(size) is not int or size <= 0:
            raise Error('파일 크기를 확인해 주세요.')
        if size > (VIDEO_MAX if kind == 'video' else IMAGE_MAX):
            raise Error('영상은 100MB 이하만 올릴 수 있어요.' if kind == 'video' else '이미지는 8MB 이하만 올릴 수 있어요.', 413)
        with self._lock:
            if sum(1 for v in self._files.values() if v['user_id'] == user_id and not v['taken']) >= PENDING_MAX:
                raise Error('올려 둔 파일이 너무 많아요. 게시를 마치거나 잠시 후 다시 시도해 주세요.', 429)
            if sum(v['size'] for v in self._files.values()) + size > TOTAL_MAX:
                raise Error('서버에서 처리 중인 파일이 많아요. 잠시 후 다시 시도해 주세요.', 429)
            file_id, at = secrets.token_hex(16), self.clock()
            os.close(os.open(self.dir / file_id, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            self._files[file_id] = {'user_id': user_id, 'kind': kind, 'size': size, 'received': 0, 'ready': False,
                                    'taken': False, 'sha256': '', 'last': None, 'name': '',
                                    'created_at': at, 'updated_at': at, 'lock': threading.Lock()}
        return {'id': file_id, 'chunk': CHUNK}

    def append(self, user_id, file_id, offset, data):
        if type(offset) is not int or offset < 0 or not data:
            raise Error('파일 조각이 올바르지 않아요. 파일을 다시 올려 주세요.')
        if len(data) > CHUNK:
            raise Error('파일 조각이 너무 커요.', 413)
        with self._lock:
            record = self._own(user_id, file_id)
        with record['lock']:
            with self._lock:  # 기다리는 사이에 지워졌을 수 있다
                self._own(user_id, file_id)
            piece = (offset, len(data), hashlib.sha256(data).digest())
            if piece == record['last']:  # 응답을 못 받아 다시 보낸 마지막 조각
                return {'received': record['received'], 'ready': record['ready']}
            if offset != record['received']:
                raise Error('파일 조각의 순서가 맞지 않아요. 지금까지 %d바이트를 받았어요.' % record['received'], 409)
            end = offset + len(data)
            if end > record['size']:
                raise Error('처음에 알려 준 파일 크기를 넘었어요. 파일을 다시 올려 주세요.', 413)
            with self._lock:  # 받기로 한 순간 시각을 새로 적어, 쓰고 검사하는 동안 쉬는 파일로 지워지지 않게 한다
                self._own(user_id, file_id)['updated_at'] = self.clock()
            try:
                with open(self.dir / file_id, 'r+b') as f:  # 없으면 새로 만들지 않는다
                    f.seek(offset)
                    f.write(data)
                    f.truncate()
            except FileNotFoundError:
                raise Error(MISSING, 404) from None
            if end == record['size']:
                self._finish(file_id, record)
            with self._lock:  # 쓰는 사이에 지워졌으면 받았다고 답하지 않는다
                self._own(user_id, file_id).update(received=end, last=piece, updated_at=self.clock())
            return {'received': end, 'ready': record['ready']}

    def _finish(self, file_id, record):
        """다 받은 파일을 내용으로 검사한다. 통과하지 못하면 지운다."""
        path, output = self.dir / file_id, self.dir / (file_id + '.out')
        try:
            if record['kind'] == 'video':
                with open(path, 'rb') as f:
                    if f.read(8)[4:] != b'ftyp':
                        raise Error(BAD_VIDEO)
                sha, size = _sha256(path), record['size']
            else:
                _to_jpeg(path, output)
                sha, size = _sha256(output), output.stat().st_size
            with self._lock:
                if file_id not in self._files:
                    raise Error(MISSING, 404)
                if record['kind'] == 'image':
                    os.chmod(output, 0o600)
                    os.replace(output, path)
                record.update(ready=True, sha256=sha, size=size)
        except BaseException:
            with self._lock:
                gone = file_id not in self._files
                self._remove(file_id)
            output.unlink(missing_ok=True)  # 변환 중에 지워진 파일은 목록에 없어도 결과가 남을 수 있다
            if gone:
                raise Error(MISSING, 404) from None
            raise

    # ---- 게시에 쓰기 ----
    def take(self, user_id, ids, kind):
        """완성된 본인 파일을 ids 순서대로 가져가며 잠근다. 하나라도 안 되면 아무것도 잠그지 않는다."""
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
            raise Error('게시할 파일을 확인해 주세요.')
        with self._lock:
            self._sweep()
            records = [self._own(user_id, i) for i in ids]
            for record in records:
                if record['kind'] != kind:
                    raise Error('게시 종류에 맞는 파일을 골라 주세요.')
                if not record['ready']:
                    raise Error('아직 다 올라가지 않은 파일이 있어요.', 409)
                if record['taken']:
                    raise Error('이미 게시 작업에서 쓰고 있는 파일이에요.', 409)
            for record in records:
                record['taken'] = True
            return [{'id': i, 'path': self.dir / i, 'size': r['size'], 'sha256': r['sha256'], 'mime': KINDS[r['kind']][0]}
                    for i, r in zip(ids, records)]

    def unlock(self, ids):
        """게시에 쓰지 않고 돌려준다. 쉬는 시간은 돌려준 때부터 다시 센다(24시간 한도는 그대로)."""
        with self._lock:
            for file_id in ids:
                record = self._files.get(file_id)
                if record and record['taken']:
                    record.update(taken=False, updated_at=self.clock())

    def delete(self, ids):
        """파일을 지우고 임시 공개 주소도 없앤다."""
        with self._lock:
            for file_id in ids:
                self._remove(file_id)

    # ---- 임시 공개 주소 ----
    def expose(self, file_id, need=0):
        """주소는 파일을 지울 때까지 열려 있고 파일은 늦어도 24시간 뒤에 지워진다.
        남은 시간이 need 초보다 짧으면 주소를 주지 않는다."""
        with self._lock:
            record = self._files.get(file_id)
            if record is None or not record['ready']:
                raise Error(MISSING, 404)
            if need and self.clock() + need > record['created_at'] + KEEP_SECONDS:
                raise Error(OLD_FILE, 409)
            if not record['name']:
                record['name'] = secrets.token_urlsafe(32) + KINDS[record['kind']][1]
                self._names[record['name']] = file_id
            return record['name']

    def resolve(self, name):
        """서버가 만든 이름과 정확히 같을 때만 (경로, 형식). 이름으로 경로를 만들지 않는다."""
        with self._lock:
            self._sweep()
            file_id = self._names.get(name) if isinstance(name, str) else None
            if file_id is None:
                return None
            return self.dir / file_id, KINDS[self._files[file_id]['kind']][0]
