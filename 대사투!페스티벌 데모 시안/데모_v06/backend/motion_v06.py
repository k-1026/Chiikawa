"""‘동작 따라 하기’ 영상의 작업 순서(내 컴퓨터 전용).
준비(크레딧 안 씀) → 사용자가 확인 → 생성 요청 한 번(크레딧 씀) → 상태 확인.
작업과 파일은 root(.runtime/motion)에만 두고 DB 에 넣지 않는다. 업로드 주소와 도구 응답은 로그에 남기지 않는다."""
import ipaddress
import json
import math
import os
import re
import secrets
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import higgs_mcp_v06 as H
from auth_v06 import Error

LIMITS = {'image': 10 * 1024 * 1024, 'video': 100 * 1024 * 1024}   # 50초 영상이 들어가도록 100MB
TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.mov': 'video/quicktime'}
KINDS = {'image': ('.png', '.jpg'), 'video': ('.mp4', '.mov')}
MAX_SECONDS = 50   # 따라 할 영상 길이(첨부). 모델마다 받는 길이·만드는 길이는 아래 MODELS 의 max_in·max_out
MAX_IMAGES = 10   # 사진은 여러 장(합계 10MB 까지). 두 캐릭터 함께(Genjutsu)는 사진 속 캐릭터를 모두 쓴다
# 고를 수 있는 모델. rates 는 5초당 크레딧(2026-12-02 힉스필드 견적, estimate_video_cost).
# kling = 한 캐릭터(motion_control), genjutsu = 사진 속 캐릭터가 함께 춤춤, seedance = 요청사항(글)도 반영
MODELS = {
    'genjutsu': {'id': 'hf_mult_motion_control', 'rates': {'480p': 16.25, '720p': 35}},
    # 2026-12-03 힉스필드 모델 정보: Genjutsu Lite 는 결과가 15초까지, Seedance 는 4~30초로 만든다, Kling 모션 컨트롤은 참고 영상 30초까지
    'genjutsu_lite': {'id': 'hf_mult_motion_control_flash', 'rates': {'480p': 5, '720p': 10}, 'max_out': 15},
    'kling': {'id': None, 'rates': {'720p': 10, '1080p': 15}, 'one_photo': True, 'max_in': 30},
    'seedance': {'id': 'seedance_2_5', 'rates': {'480p': 18.75, '720p': 42.5}, 'prompt': True, 'max_out': 30},
    'seedance_flash': {'id': 'seedance_2_5_flash', 'rates': {'480p': 12.5, '720p': 30}, 'prompt': True, 'max_out': 30},
}
MODES = {name: spec['rates'] for name, spec in MODELS.items()}
GENJUTSU = MODELS['genjutsu']['id']
MAX_PROMPT = 500
# Seedance 는 길이를 정해 만든다(4~30초). 링크 영상은 길이를 몰라 5초로 만든다
PROMPT_SECONDS = (4, 30, 5)
BASE_PROMPT = ('Recreate the dance from the reference video with the character(s) from the reference image(s) as the dancers. '
               'Follow the same moves, timing and camera. Keep each character exactly as designed in the images. Vertical 9:16.')
SCENES = ('video',)   # 결과가 참고 영상의 세로 9:16 비율을 따르게 배경은 참고 영상으로 고정한다
# 게시물 주소와 그 서비스의 영상 저장소(CDN) 주소
POST_SITES = ('youtube.com', 'youtu.be', 'instagram.com', 'tiktok.com', 'cdninstagram.com', 'fbcdn.net', 'facebook.com',
              'tiktokcdn.com', 'tiktokv.com', 'googlevideo.com', 'twimg.com', 'twitter.com', 'x.com')
FAILED = ('failed', 'nsfw', 'ip_detected', 'canceled')
INPUT_KEYS = ('params', 'input', 'inputs', 'medias')   # 결과를 찾을 때 보낸 값은 보지 않는다
PRIVATE = ('raw', 'image_media', 'image_medias', 'video_media', 'hf_url', 'link', 'audio_file', 'sound_file', 'sound_tries')
BUSY = ('submitting', 'running')
VIDEO_BRANDS = (b'isom', b'iso2', b'iso4', b'iso5', b'iso6', b'mp41', b'mp42', b'avc1', b'M4V ', b'MSNV', b'dash')
STALE_SECONDS = 3600   # 보낸 지 한 시간이 넘도록 끝나지 않으면 unknown 으로 둔다(힉스필드에서 직접 확인)
FILE_ID = re.compile(r'[0-9a-f]{32}\.(png|jpg|mp4|mov)')

_lock = threading.Lock()
_sending = set()   # 지금 이 서버가 생성 요청을 보내고 있는 (root, uid, 작업 id)


def _file_type(kind, raw):
    if kind == 'image':
        if raw.startswith(b'\x89PNG\r\n\x1a\n'):
            return '.png'
        if raw.startswith(b'\xff\xd8\xff'):
            return '.jpg'
    elif kind == 'video' and raw[4:8] == b'ftyp':
        brand = raw[8:12]
        # 영상 브랜드만 받는다. 같은 ftyp 로 시작하는 HEIC·AVIF 사진, M4A 소리, 카메라 RAW 는 받지 않는다.
        if brand == b'qt  ':
            return '.mov'
        if brand in VIDEO_BRANDS or brand[:3] == b'3gp':
            return '.mp4'
    return None


def save_file(root, uid, kind, raw):
    ext = _file_type(kind, raw)
    if not ext:
        raise Error('사진은 PNG·JPG, 영상은 MP4·MOV 파일만 넣을 수 있어요.')
    if len(raw) > LIMITS[kind]:
        raise Error('파일이 너무 커요. 사진은 10MB, 영상은 50MB 까지예요.', 413)
    folder = Path(root) / str(int(uid))
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    file_id = secrets.token_hex(16) + ext
    with os.fdopen(os.open(folder / file_id, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as out:
        out.write(raw)
    return file_id


def _file(root, uid, kind, file_id):
    if isinstance(file_id, str) and FILE_ID.fullmatch(file_id):
        path = Path(root) / str(int(uid)) / file_id
        if path.suffix in KINDS[kind] and path.is_file():
            return path
    raise Error('첨부한 파일을 찾지 못했어요. 다시 첨부해 주세요.', 404)


def check_link(url):
    bad = Error('영상 파일을 바로 가리키는 https 주소(.mp4, .mov)만 넣을 수 있어요. '
                'YouTube·인스타·틱톡 게시물 주소는 안 돼요. 허락받은 영상을 파일로 첨부해 주세요.')
    if not isinstance(url, str) or len(url) > 2000 or not url.isprintable() or any(c.isspace() for c in url):
        raise bad
    try:
        parts = urlsplit(url)
        host = (parts.hostname or '').rstrip('.')
    except ValueError:
        raise bad from None
    if parts.scheme != 'https' or '@' in parts.netloc or '.' not in host or host.endswith(('.local', '.localhost')):
        raise bad
    if any(host == site or host.endswith('.' + site) for site in POST_SITES):
        raise bad
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise bad   # 숫자 주소는 받지 않는다
    if not parts.path.lower().endswith(('.mp4', '.mov')):
        raise bad
    return url


def vertical(width, height):
    """쇼츠·릴스용 세로 9:16 인가. 크기는 화면(브라우저)이 읽어 보낸 값이다."""
    return (type(width) is int and type(height) is int and width > 0 and height > 0
            and abs(width / height - 9 / 16) <= 0.01)


CROP_SCRIPT = Path(__file__).resolve().parent / 'crop_vertical.swift'


def crop_box(width, height):
    """9:16 으로 가운데를 자를 영역 (x, y, 너비, 높이). 가로 영상은 좌우를, 세로로 긴 영상은 위아래를 자른다. 짝수 픽셀."""
    if width / height > 9 / 16:
        cw, ch = height * 9 / 16, height
    else:
        cw, ch = width, width * 16 / 9
    cw, ch = int(cw) // 2 * 2, int(ch) // 2 * 2
    return (width - cw) // 2, (height - ch) // 2, cw, ch


AUDIO_SCRIPT = Path(__file__).resolve().parent / 'add_audio.swift'
SOUND_TRIES = 3          # 소리 붙이기를 이만큼 실패하면 소리 없는 결과라도 보여 준다
DOWNLOAD_MAX = 300 * 1024 * 1024
NO_SOUND = 6             # add_audio.swift: 원본에 소리가 없음


def _download(url, dst, runner=subprocess.run):
    """힉스필드가 준 결과(또는 링크 영상)를 내려받는다. 앞단(Cloudflare) 때문에 curl 을 쓴다."""
    done = runner(['curl', '-sSfL', '--proto', '=https', '--max-time', '180', '--max-filesize', str(DOWNLOAD_MAX),
                   '-o', str(dst), url], capture_output=True, text=True, timeout=200)
    if done.returncode != 0 or not Path(dst).is_file() or Path(dst).stat().st_size == 0:
        raise RuntimeError('download failed')
    os.chmod(dst, 0o600)


def _sound_source(folder, job, runner):
    """소리를 가져올 원본 영상. 첨부한 파일, 링크 영상, 그 기록이 없는 예전 작업은 작업 직전에 올린 영상."""
    name = job.get('audio_file')
    if isinstance(name, str) and FILE_ID.fullmatch(name) and (folder / name).is_file():
        return folder / name, None
    if job.get('link'):
        temp = folder / (secrets.token_hex(16) + '.mp4')
        _download(job['link'], temp, runner)
        return temp, temp
    at = job.get('at') or 0
    before = [p for p in folder.glob('*.mp4') if FILE_ID.fullmatch(p.name) and p.stat().st_mtime <= at + 5
              and p.name != job.get('sound_file')]
    if before:
        return max(before, key=lambda p: p.stat().st_mtime), None
    raise RuntimeError('no source')


def add_sound(root, uid, job, runner=subprocess.run):
    """만든 영상을 내려받아 원본 영상의 소리를 붙인다. (파일 이름, 원본에 소리가 있었는지)를 돌려준다.
    원본에 소리가 없으면 내려받은 영상 그대로 둔다. 실패하면 RuntimeError."""
    folder = Path(root) / str(int(uid))
    plain = folder / (secrets.token_hex(16) + '.mp4')
    out = folder / (secrets.token_hex(16) + '.mp4')
    _download(job['hf_url'], plain, runner)
    source, temp = None, None
    try:
        source, temp = _sound_source(folder, job, runner)
        done = runner(['swift', str(AUDIO_SCRIPT), str(plain), str(source), str(out)], capture_output=True, text=True, timeout=300)
        if done.returncode == NO_SOUND:
            os.replace(plain, out)
            os.chmod(out, 0o600)
            return out.name, False
        if done.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
            raise RuntimeError('merge failed')
        os.chmod(out, 0o600)
        return out.name, True
    finally:
        for leftover in (plain, temp):
            if leftover and Path(leftover).exists():
                Path(leftover).unlink()


def sound_file(root, uid, name):
    """화면이 보여 주는 소리 붙인 영상 파일."""
    if isinstance(name, str) and FILE_ID.fullmatch(name) and name.endswith('.mp4'):
        path = Path(root) / str(int(uid)) / name
        if path.is_file():
            return path
    raise Error('영상을 찾지 못했어요.', 404)


def crop_vertical(src, dst, width, height, runner=None):
    """가운데를 잘라 9:16 영상 dst 를 만든다(macOS AVFoundation, 추가 설치 없음)."""
    x, y, cw, ch = crop_box(width, height)
    try:
        done = (runner or subprocess.run)(['swift', str(CROP_SCRIPT), str(src), str(dst), str(x), str(y), str(cw), str(ch)],
                      capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        raise Error('영상을 9:16 으로 자르지 못했어요. 세로 영상 파일로 다시 넣어 주세요.', 500) from None
    if done.returncode != 0 or not Path(dst).is_file() or Path(dst).stat().st_size == 0:
        raise Error('영상을 9:16 으로 자르지 못했어요. 세로 영상 파일로 다시 넣어 주세요.', 500)
    os.chmod(dst, 0o600)
    return dst


def _duration(seconds):
    low, high, unknown = PROMPT_SECONDS
    return unknown if seconds is None else max(low, min(high, math.ceil(seconds)))


def estimate(seconds, model, resolution):
    if seconds is None:
        return None
    if MODELS[model].get('prompt'):
        seconds = _duration(seconds)   # 만드는 길이만큼 든다
    elif MODELS[model].get('max_out'):
        seconds = min(seconds, MODELS[model]['max_out'])
    return math.ceil(seconds * MODES[model][resolution] / 5)


def clean_prompt(text):
    """요청사항. 비었으면 None. 글이 아니거나 너무 길면 거절한다."""
    if text is None:
        return None
    if not isinstance(text, str):
        raise Error('요청사항은 글로 적어 주세요.')
    text = ' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())
    if len(text) > MAX_PROMPT:
        raise Error('요청사항은 %d자까지 적을 수 있어요.' % MAX_PROMPT)
    return text or None


def _generate(model, resolution, medias, job, prompt):
    spec = MODELS[model]
    refs = [*({'role': 'image_references', 'value': m} for m in medias), {'role': 'video_references', 'value': job['video_media']}]
    if not spec.get('prompt'):
        return {'params': {'model': spec['id'], 'resolution': resolution, 'medias': refs}}
    text = BASE_PROMPT + (' Extra request from the user: ' + prompt if prompt else '')
    return {'params': {'model': spec['id'], 'mode': 'omni_reference', 'resolution': resolution,
                       'duration': _duration(job.get('seconds')), 'aspect_ratio': '9:16', 'generate_audio': False,
                       'prompt': text, 'medias': refs}}


def http_put(url, path, content_type, runner=subprocess.run):
    """힉스필드가 준 업로드 주소로 파일을 보낸다.
    파이썬 urllib 의 전송은 앞단(Cloudflare)에서 403 으로 거부돼, 힉스필드 안내대로 curl 을 쓴다(2026-12-01 확인)."""
    if not isinstance(url, str) or not url.startswith('https://') or not url.isprintable() or any(c in ' "\\' for c in url):
        raise Error('업로드 주소가 올바르지 않아요.', 502)
    # 주소에는 임시 서명이 있어 프로세스 목록에 남지 않게 표준 입력(-K -)으로 넘긴다.
    command = ['curl', '-q', '-sS', '--proto', '=https', '-X', 'PUT', '-H', 'Content-Type: ' + content_type,
               '--data-binary', '@' + str(path), '-o', os.devnull, '-w', '%{http_code}', '--max-time', '180', '-K', '-']
    try:
        done = runner(command, input='url = "%s"\n' % url, capture_output=True, text=True, timeout=200)
    except (OSError, subprocess.TimeoutExpired):
        raise Error('파일을 힉스필드로 보내지 못했어요.', 502) from None
    if done.returncode != 0 or done.stdout.strip() not in ('200', '201', '204'):
        status = done.stdout.strip()[:3]
        raise Error('파일을 힉스필드로 보내지 못했어요. (HTTP %s)' % (status if status.isdigit() else '?'), 502)


def _dicts(value, skip=()):
    if isinstance(value, dict):
        yield value
        value = [v for k, v in value.items() if k not in skip]
    if isinstance(value, list):
        for item in value:
            yield from _dicts(item, skip)


def _text(value):
    return value if isinstance(value, str) and value else None


def _ask(call, tool, params):
    """크레딧을 쓰지 않는 도구 호출. 실패해도 다시 눌러도 된다."""
    try:
        return call(tool, params)
    except H.BridgeError as error:
        raise Error('힉스필드에 연결하지 못했어요. ' + str(error), 503) from None


def _upload(path, kind, call, put):
    content_type = TYPES[path.suffix]
    answer = _ask(call, 'media_upload', {'filename': path.name, 'content_type': content_type})
    for item in _dicts(answer):
        media = _text(item.get('media_id')) or _text(item.get('id'))
        if media and _text(item.get('upload_url')):
            put(item['upload_url'], path, content_type)
            _ask(call, 'media_confirm', {'type': kind, 'media_id': media})
            return media
    raise Error('힉스필드가 업로드 주소를 주지 않았어요. 요금제나 계정 상태를 확인해 주세요.', 503)


def _import_link(url, call):
    answer = _ask(call, 'media_import_url', {'url': url, 'type': 'video'})
    for item in _dicts(answer):
        if _text(item.get('media_id')):
            return item['media_id']
    raise Error('힉스필드가 그 주소의 영상을 가져오지 못했어요. 파일로 첨부해 주세요.', 503)


def _path(root, uid):
    return Path(root) / str(int(uid)) / 'jobs.json'


def _load(root, uid):
    try:
        text = _path(root, uid).read_text(encoding='utf-8')
    except FileNotFoundError:
        return []
    try:
        jobs = json.loads(text)
        if isinstance(jobs, list):
            return jobs
    except ValueError:
        pass
    # 빈 목록으로 덮어쓰면 보낸 기록이 사라져 두 번 생성할 수 있다.
    raise Error('작업 기록 파일을 읽지 못했어요. 힉스필드 생성 내역을 확인해 주세요.', 500)


def _save(root, uid, jobs):
    path = _path(root, uid)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = path.with_name('jobs.json.tmp')
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as out:
        json.dump(jobs, out, ensure_ascii=False)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp, path)


def _jobs(root, uid):
    """_lock 안에서 부른다. 보내는 중이 아닌데 submitting 이면(서버가 꺼졌던 것) unknown 으로 바꾼다."""
    jobs = _load(root, uid)
    stale = [j for j in jobs if j['state'] == 'submitting' and (str(root), int(uid), j['id']) not in _sending]
    for job in stale:
        job['state'] = 'unknown'
    if stale:
        _save(root, uid, jobs)
    return jobs


def _find(jobs, body):
    for job in jobs:
        if job['id'] == body.get('id'):
            return job
    raise Error('작업을 찾지 못했어요.', 404)


def fail_reason(item):
    """힉스필드가 알려 준 실패 이유(글자만, 짧게). 주소가 섞인 글은 보여 주지 않는다."""
    for key in ('error', 'message', 'reason'):
        value = item.get(key)
        if isinstance(value, dict):
            value = value.get('message')
        if isinstance(value, str):
            text = ' '.join(value.split())[:160]
            if text and '://' not in text:
                return text
    return ''


def _past_failure(job):
    """이유를 저장하기 전에 실패한 작업: 그때 받은 힉스필드 응답(raw)에서 상태와 이유를 다시 읽는다."""
    request_id = job.get('request_id')
    for item in _dicts(job.get('raw'), INPUT_KEYS):
        status = _text(item.get('status'))
        if status and status.lower() in FAILED and request_id in (item.get('job_id'), item.get('id')):
            return {'fail': status.lower(), 'reason': fail_reason(item)}
    return {}


def _public(job):
    out = {k: v for k, v in job.items() if k not in PRIVATE}
    if out.get('state') == 'running' and job.get('hf_url'):
        out['sounding'] = True   # 영상은 완성, 원본 소리를 붙이는 중
    if out.get('state') == 'failed' and 'fail' not in out:
        out.update(_past_failure(job))
    return out


def listing(root, uid):
    with _lock:
        jobs = _jobs(root, uid)
        # 소리 붙이기 전에 완성된 예전 작업: 다시 running 으로 두면 화면이 refresh 를 불러 원본 소리를 붙인다.
        old = [j for j in jobs if j['state'] == 'completed' and not j.get('sound') and (j.get('video_url') or '').startswith('https://')]
        for job in old:
            job.update(state='running', hf_url=job['video_url'], video_url=None)
        if old:
            _save(root, uid, jobs)
        return [_public(j) for j in reversed(jobs)]


def prepare(root, uid, body, call=H.call, put=http_put):
    """파일을 힉스필드에 올리고 잔액을 확인한다. 생성은 하지 않는다."""
    if body.get('consent') is not True:
        raise Error('직접 찍었거나 허락받은 영상이고, 파일이 힉스필드로 전송된다는 데 동의해 주세요.')
    ids = body['image_ids'] if 'image_ids' in body else [body.get('image_id')]
    if not isinstance(ids, list) or not 0 < len(ids) <= MAX_IMAGES or len(set(map(str, ids))) != len(ids):
        raise Error('마스코트 사진을 1~%d장 넣어 주세요. 같은 사진은 한 번만 넣어요.' % MAX_IMAGES)
    images = [_file(root, uid, 'image', i) for i in ids]
    if sum(i.stat().st_size for i in images) > LIMITS['image']:
        raise Error('사진은 모두 합쳐 10MB 까지 넣을 수 있어요.', 413)
    video_id, link = body.get('video_id'), body.get('link')
    if bool(video_id) == bool(link):
        raise Error('따라 할 영상을 파일이나 링크 중 하나로 넣어 주세요.')
    video = seconds = None
    width, height = body.get('width'), body.get('height')
    if video_id:
        video = _file(root, uid, 'video', video_id)
        if not (type(width) is int and type(height) is int and width > 0 and height > 0):
            raise Error('영상의 화면 크기를 읽지 못했어요. 다른 MP4 파일로 다시 넣어 주세요.')
        seconds = body.get('seconds')
        if type(seconds) not in (int, float) or not 0 < seconds < math.inf:
            raise Error('영상 길이를 확인하지 못했어요. 다른 MP4 파일로 다시 첨부해 주세요.')
        if seconds > MAX_SECONDS:
            raise Error('영상은 %d초까지 넣을 수 있어요.' % MAX_SECONDS)
    else:
        link = check_link(link)
        if not vertical(width, height):
            raise Error('링크 영상은 가운데를 자를 수 없어요. 세로 9:16 영상 링크만 넣거나, 영상 파일로 첨부해 주세요.')
    with _lock:
        _load(root, uid)   # 기록을 못 읽는 상태면 파일을 보내기 전에 멈춘다
    audio_file = video.name if video else None   # 완성 뒤 이 원본의 소리를 붙인다(자르기 전 파일)
    if video and not vertical(width, height):
        # 가로 영상은 가운데를 잘라 9:16 으로 만든 뒤 올린다(원본 파일은 그대로 둔다)
        cropped = video.with_name(secrets.token_hex(16) + '.mp4')
        video = Path(crop_vertical(video, cropped, width, height))
    image_medias = [_upload(i, 'image', call, put) for i in images]
    video_media = _upload(video, 'video', call, put) if video else _import_link(link, call)
    balance = _ask(call, 'balance', {})
    credits = balance.get('credits') if isinstance(balance, dict) else None
    job = {'id': secrets.token_hex(8), 'state': 'ready', 'at': int(time.time()), 'seconds': seconds,
           'image_media': image_medias[0], 'image_medias': image_medias, 'images': len(image_medias), 'video_media': video_media,
           'balance': credits if type(credits) in (int, float) else None, 'resolution': None, 'scene': None,
           'estimate': {m: {r: estimate(seconds, m, r) for r in rates} for m, rates in MODES.items()}, 'request_id': None, 'video_url': None, 'raw': None,
           'audio_file': audio_file, 'link': None if video else link}
    with _lock:
        _save(root, uid, _jobs(root, uid) + [job])
    return _public(job)


def _request_id(answer):
    for item in _dicts(answer, INPUT_KEYS):
        if _text(item.get('job_id')):
            return item['job_id']
    results = answer.get('results') if isinstance(answer, dict) else None
    if isinstance(results, list) and results and isinstance(results[0], dict):
        return _text(results[0].get('id'))
    return None


def confirm(root, uid, body, call=H.call):
    """생성 요청을 한 번 보낸다. 보냈는지 알 수 없으면 unknown 으로 두고 다시는 보내지 않는다."""
    model, resolution, scene = body.get('model', 'kling'), body.get('resolution'), body.get('scene')
    if not isinstance(model, str) or resolution not in tuple(MODES.get(model, ())) or scene not in SCENES:
        raise Error('방식과 화질을 다시 골라 주세요. 배경은 참고 영상(세로 9:16)만 쓸 수 있어요.')
    prompt = clean_prompt(body.get('prompt'))
    if not MODELS[model].get('prompt'):
        prompt = None   # 요청사항을 받지 않는 모델(화면에서도 알려 준다)
    with _lock:
        jobs = _jobs(root, uid)
        job = _find(jobs, body)
        if job['state'] != 'ready':
            raise Error('이미 보낸 작업이에요. 다시 보내지 않아요. 힉스필드 생성 내역을 확인해 주세요.', 409)
        medias = job.get('image_medias') or [job['image_media']]
        if MODELS[model].get('one_photo') and len(medias) != 1:
            raise Error('한 캐릭터 방식은 사진 1장만 쓸 수 있어요. 두 캐릭터 함께를 골라 주세요.')
        cap = MODELS[model].get('max_in')
        if cap and (job.get('seconds') or 0) > cap:
            raise Error('한 캐릭터(Kling) 방식은 따라 할 영상이 %d초까지예요. 다른 방식을 골라 주세요.' % cap)
        # 크레딧은 힉스필드 계정 하나에서 나가므로 모든 사용자의 작업을 본다.
        users = [int(p.parent.name) for p in Path(root).glob('*/jobs.json') if p.parent.name.isdigit()]
        if any(other['state'] in BUSY for user in users for other in _jobs(root, user)):
            raise Error('만들고 있는 영상이 있어요. 끝난 뒤에 눌러 주세요.', 409)
        job.update(state='submitting', model=model, resolution=resolution, scene=scene, prompt=prompt, sent_at=int(time.time()))
        _save(root, uid, jobs)   # 부르기 전에 남긴다
        key = (str(root), int(uid), job['id'])
        _sending.add(key)
    changes = {'state': 'unknown'}
    refused = None
    try:
        try:
            if MODELS[model]['id']:
                answer = call('generate_video', _generate(model, resolution, medias, job, prompt))
            else:
                answer = call('motion_control', {'params': {'image_id': job['image_media'], 'motion_video_id': job['video_media'],
                                                            'resolution': resolution, 'scene_control': scene}})
        except H.BridgeError as error:
            if not error.sent:
                changes, refused = {'state': 'ready'}, str(error)
        except Exception:
            pass   # 무슨 일이 있었는지 모르므로 unknown
        else:
            request_id = _request_id(answer)
            changes = {'state': 'running' if request_id else 'unknown', 'request_id': request_id, 'raw': answer}
    finally:
        with _lock:
            try:
                jobs = _load(root, uid)
                job = _find(jobs, body)
                job.update(changes)
                _save(root, uid, jobs)
            finally:
                _sending.discard(key)
    if refused:
        raise Error('생성 요청을 보내지 못했어요. 크레딧은 쓰지 않았어요. ' + refused, 503)
    return _public(job)


def make(root, uid, body, call=H.call, put=http_put):
    """한 번 눌러 파일을 올리고 바로 생성 요청을 보낸다. 모델·화질은 미리 골라 온다.
    고른 값이 틀리면 아무것도 올리지 않는다. 생성 요청이 거절되면 올린 작업은 'ready' 로 남는다."""
    model, resolution = body.get('model', 'genjutsu'), body.get('resolution')
    if not isinstance(model, str) or resolution not in tuple(MODES.get(model, ())):
        raise Error('생성 모델과 화질을 다시 골라 주세요.')
    ids = body['image_ids'] if 'image_ids' in body else [body.get('image_id')]
    if MODELS[model].get('one_photo') and isinstance(ids, list) and len(ids) != 1:
        raise Error('한 캐릭터 방식은 사진 1장만 쓸 수 있어요. 두 캐릭터 함께를 골라 주세요.')
    clean_prompt(body.get('prompt'))
    job = prepare(root, uid, body, call, put)
    return confirm(root, uid, {'id': job['id'], 'model': model, 'resolution': resolution, 'scene': 'video',
                               'prompt': body.get('prompt')}, call)


def _result_url(item):
    for found in _dicts(item, INPUT_KEYS):
        for value in found.values():
            if isinstance(value, str) and value.startswith('https://') and urlsplit(value).path.lower().endswith('.mp4'):
                return value
    return None


_sounding = set()   # 지금 소리를 붙이고 있는 작업(창 두 개가 동시에 불러도 한 번만 붙인다)


def _finish_sound(root, uid, body, job, runner):
    """힉스필드에서 완성된 영상(hf_url)에 원본 소리를 붙이고 completed 로 바꾼다.
    실패하면 running 에 두어 화면이 15초 뒤 다시 부르게 하고, SOUND_TRIES 번 실패하면 소리 없는 결과로 마친다."""
    key = (int(uid), job['id'])
    with _lock:
        if key in _sounding:
            return _public(job)
        _sounding.add(key)
    try:
        name, had_sound = add_sound(root, uid, job, runner)
        changes = {'state': 'completed', 'sound_file': name, 'video_url': '/api/motion/video/' + name,
                   'sound': 'original' if had_sound else 'none'}
    except Exception:
        tries = int(job.get('sound_tries') or 0) + 1
        changes = {'sound_tries': tries}
        if tries >= SOUND_TRIES:
            changes.update(state='completed', video_url=job['hf_url'], sound='failed')
    finally:
        with _lock:
            _sounding.discard(key)
    with _lock:
        jobs = _jobs(root, uid)
        job = _find(jobs, body)
        if job['state'] == 'running':
            job.update(changes)
            _save(root, uid, jobs)
    return _public(job)


def refresh(root, uid, body, call=H.call, runner=subprocess.run):
    with _lock:
        job = _find(_jobs(root, uid), body)
    if job['state'] != 'running':
        return _public(job)
    if job.get('hf_url'):
        return _finish_sound(root, uid, body, job, runner)   # 이미 완성됨: 소리만 붙인다
    request_id = job['request_id']
    answer = _ask(call, 'jobs_wait', {'jobs': [{'index': 0, 'job_id': request_id}], 'timeout_seconds': 0})
    changes = {'raw': answer}
    for item in _dicts(answer, INPUT_KEYS):
        status = _text(item.get('status'))
        if not status or request_id not in (item.get('job_id'), item.get('id')):
            continue
        url = _result_url(item)
        if status.lower() == 'completed':
            # 완성인데 결과 주소를 못 찾으면 running 에 두지 않는다(새 생성·삭제가 막힌다). 힉스필드에서 직접 확인하게 한다.
            # 바로 completed 로 두지 않고, 원본 소리를 붙인 뒤에 completed 로 바꾼다(소리 없는 영상을 보여 주지 않게).
            changes.update(hf_url=url) if url else changes.update(state='unknown')
        elif status.lower() in FAILED:
            changes.update(state='failed', fail=status.lower(), reason=fail_reason(item))
        break
    if 'state' not in changes and 'hf_url' not in changes and time.time() - job.get('sent_at', time.time()) > STALE_SECONDS:
        changes['state'] = 'unknown'
    with _lock:
        jobs = _jobs(root, uid)
        job = _find(jobs, body)
        if job['state'] == 'running':
            job.update(changes)
            _save(root, uid, jobs)
    if job['state'] == 'running' and job.get('hf_url'):
        return _finish_sound(root, uid, body, job, runner)
    return _public(job)


def delete(root, uid, body):
    with _lock:
        jobs = _jobs(root, uid)
        job = _find(jobs, body)
        if job['state'] in BUSY:
            raise Error('만들고 있는 작업은 지울 수 없어요.', 409)
        jobs.remove(job)
        _save(root, uid, jobs)
        name = job.get('sound_file')
        if isinstance(name, str) and FILE_ID.fullmatch(name):
            (Path(root) / str(int(uid)) / name).unlink(missing_ok=True)
        return [_public(j) for j in reversed(jobs)]
