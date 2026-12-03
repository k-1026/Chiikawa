"""마케팅 AI: 트렌드 영상 링크 → 동작 분석(Gemini) → 대키미·외지몽 영상 생성(Higgsfield).
- 원본 영상·음원은 내려받지 않고 생성 서비스에도 보내지 않는다. Gemini 에 공개 주소만 보낸다.
- prepare(분석·견적, 비용 없음) → confirm(비용 발생) → status 를 화면이 물어본다. 백그라운드 작업은 없다.
- confirm 은 제출 전에 'submitting' 과 Idempotency-Key 를 저장한다. 결과를 모르면 같은 키·같은 내용만 다시 보낸다.
- 작업은 작업 자료(workspace)의 'marketing' 칸에 남는다. 이 칸은 여기서만 쓴다."""
import functools
import json
import os
import re
import secrets
import threading
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import higgs_v06 as H
import video_prompt_v06 as V
from auth_v06 import Error, now

CHARACTERS = ('daekimi', 'oejimong', 'both')
KOREAN = {'daekimi': '대키미', 'oejimong': '외지몽'}
DEFAULT_NAME = '대사투! 페스티벌'
JOBS_MAX = 10
RUNNING = ('queued', 'in_progress')
ENDED = ('completed', 'failed', 'nsfw', 'ip_detected', 'canceled')   # ip_detected: 저작권 제한으로 거부
REASON_MAX = 160
# Higgsfield 가 접수하지 않았다고 볼 수 있는 상태 코드와 안내
REFUSED = {400: '영상 서비스가 요청 형식을 받지 않았어요. 운영자에게 알려 주세요.', 401: '영상 서비스 키가 올바르지 않아요. 운영자에게 알려 주세요.',
           403: '영상 서비스의 잔액이 부족해요. 운영자에게 알려 주세요.', 422: '영상 서비스가 요청 내용을 받지 않았어요. 운영자에게 알려 주세요.',
           423: '영상 모델이 잠시 막혀 있어요. 나중에 다시 눌러 주세요.', 429: '영상 서비스가 붐벼요. 잠시 후 다시 눌러 주세요.'}
RESEND_SECONDS = 86400   # 같은 키가 얼마나 유효한지 문서에 없어, 하루가 지나면 다시 보내지 않는다
# Vercel 이 120초에 요청을 끊으므로 분석을 그보다 훨씬 짧게 잡는다(뒤에 이미지 올리기와 견적이 있다).
WATCH_BUDGET = 70
NOT_CONNECTED = '영상 생성 연결 전이에요. 운영자가 Higgsfield 키를 서버에 넣으면 쓸 수 있어요.'
_sending, _sending_guard = set(), threading.Lock()
_ID = re.compile(r'[A-Za-z0-9_-]{11}')


def instructions(name):
    text = (Path(__file__).resolve().parent.parent / 'ai_v06' / '정의' / (name + '.md')).read_text(encoding='utf-8')
    return text.split('\n---\n', 1)[1].strip()


def video_id(link):
    text = link.strip() if isinstance(link, str) else ''
    if text and '://' not in text:
        text = 'https://' + text
    parts = urlsplit(text) if len(text) < 500 else urlsplit('')
    found, path = '', parts.path.rstrip('/')
    if parts.scheme in ('http', 'https'):
        if parts.netloc == 'youtu.be':
            found = path[1:]
        elif parts.netloc in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
            if path == '/watch':
                found = parse_qs(parts.query).get('v', [''])[0]
            elif path.startswith('/shorts/'):
                found = path[len('/shorts/'):]
    if not _ID.fullmatch(found):
        raise Error('YouTube 영상 링크를 붙여 넣어 주세요. 예: https://youtube.com/shorts/…')
    return found


def limit_value(name, default):
    value = os.getenv(name, '')
    return int(value) if value.isdigit() else default


def fail_reason(reply):
    """영상 서비스가 알려 준 실패 이유(글자만, 짧게). 주소가 섞인 글은 보여 주지 않는다."""
    for key in ('error', 'message', 'reason', 'detail'):
        value = reply.get(key) if isinstance(reply, dict) else None
        if isinstance(value, dict):
            value = value.get('message')
        if isinstance(value, str):
            text = ' '.join(value.split())[:REASON_MAX]
            if text and '://' not in text:
                return text
    return ''


def stored(workspace):
    value = workspace.get('marketing')
    jobs = value.get('jobs') if isinstance(value, dict) else None
    return {'jobs': [j for j in jobs if isinstance(j, dict)][:JOBS_MAX] if isinstance(jobs, list) else []}


def keep(old, new):
    """작업 자료를 새로 만들 때(새 기획·버전 열기) 마케팅 결과를 이어 붙인다."""
    if old.get('marketing'):
        new['marketing'] = old['marketing']
    return new


def _write(store, user, lock, change):
    # 외부 서비스를 부르는 동안에는 잠그지 않고, 읽고 쓰는 순간에만 잠근다.
    with lock:
        store.require_access(store.user(user['id']))
        w = store.workspace(user['id'])
        marketing = stored(w)
        change(marketing)
        w['marketing'] = marketing
        return store.save_workspace(user['id'], w, own_marketing=True)['marketing']


def _find(marketing, job_id):
    job = next((j for j in marketing['jobs'] if j.get('id') == job_id), None)
    if not job:
        raise Error('영상 작업을 찾지 못했어요.', 404)
    return job


def _update(store, user, lock, job_id, **changes):
    return _write(store, user, lock, lambda m: _find(m, job_id).update(changes))


def _studio(studio):
    studio = studio or H.from_env()
    if not studio:
        raise Error(NOT_CONNECTED, 503)
    return studio


def _watch(system, prompt, url):
    import sys
    folder = str(Path(__file__).resolve().parent.parent / 'ai_v06')
    if folder not in sys.path:
        sys.path.append(folder)
    from agent_core import models
    model = models.gemini_model(transport=functools.partial(models.post, tries=2, budget=WATCH_BUDGET))
    if os.getenv('GEMINI_VIDEO_MODEL'):
        model.model = os.getenv('GEMINI_VIDEO_MODEL')
    return model.complete(system, [{'role': 'user', 'text': prompt, 'videos': [url]}], timeout=WATCH_BUDGET,
                          temperature=0.2, schema=V.SCHEMA, max_tokens=16000)['text']


def analyse(video, call):
    text = call(instructions('reference_analyst'), '이 영상의 동작 시간표를 만들어 줘.', 'https://www.youtube.com/watch?v=' + video)
    return V.check(json.loads(text, strict=False))


def prepare(store, user, body, lock, watch=None, studio=None):
    """영상을 분석하고 캐릭터 자료를 올린 뒤 견적을 낸다. 돈이 드는 생성 요청은 보내지 않는다."""
    video = video_id(body.get('link'))
    character = body.get('character')
    if character not in CHARACTERS:
        raise Error('등장할 캐릭터를 골라 주세요.')
    studio = _studio(studio)
    current = stored(store.workspace(user['id']))['jobs']
    if len(current) >= JOBS_MAX and not any(j.get('state') not in RUNNING + ('submitting', 'completed') for j in current):
        raise Error('영상은 %d개까지 남겨요. 내 마케팅 결과물에서 지운 뒤 만들어 주세요.' % JOBS_MAX, 409)
    timeline, prompt = _plan(store, user, video, character, watch)
    seconds = V.clip_duration(timeline)
    try:
        urls = [studio.upload_image(path) for path in V.images(character)]
    except H.HiggsError as e:
        store.event(user['id'], 'ai_error', detail='marketing_upload %s' % e.status)
        raise Error(REFUSED.get(e.status, '캐릭터 자료를 영상 서비스에 올리지 못했어요. 잠시 후 다시 눌러 주세요.') + ' 비용은 들지 않았어요.', 503)
    request = H.payload(prompt, urls, seconds)
    plan = store.workspace(user['id']).get('plan') or {}
    job = {'id': secrets.token_hex(8), 'at': now(), 'state': 'ready', 'video_id': video, 'character': character,
           'festival_name': str(plan.get('festival_name') or '').strip()[:80] or DEFAULT_NAME, 'seconds': seconds,
           'where': where(body),
           'may_differ': timeline['difficulty'] == 'may_differ', 'usd': studio.estimate(request), 'body': request,
           'model': H.DEFAULT_MODEL, 'resolution': H.DEFAULT_RESOLUTION, 'prices': H.prices(seconds),
           'key': str(uuid.uuid4()), 'sent_at': None, 'request_id': None, 'video_url': None, 'expires_at': None}

    def add(m):
        m['jobs'].insert(0, job)
        while len(m['jobs']) > JOBS_MAX:   # 확인하지 않았거나 실패한 오래된 것부터 비운다
            old = next((j for j in reversed(m['jobs'][1:]) if j.get('state') not in RUNNING + ('submitting', 'completed')), None)
            if not old:
                raise Error('영상은 %d개까지 남겨요. 내 마케팅 결과물에서 지운 뒤 만들어 주세요.' % JOBS_MAX, 409)
            m['jobs'].remove(old)
    marketing = _write(store, user, lock, add)
    store.event(user['id'], 'marketing_prepare', detail=character)
    return {'id': job['id'], 'marketing': marketing}


def where(job):
    """쇼츠(유튜브)·릴스(인스타그램) 중 어디에 쓸 영상인가. 예전 작업은 쇼츠."""
    return 'reels' if isinstance(job, dict) and job.get('where') == 'reels' else 'shorts'


def board(name):
    """내려받을 수 있는 캐릭터 자료. 정해진 두 파일만 준다."""
    return next((V.images(key)[0] for key in V.NAMES if name == key + '.png'), None)


def prepare_free(store, user, body, watch=None):
    """드리미나에서 직접 만들 재료(지시문·길이·캐릭터 자료)를 준비한다. 영상 서비스를 부르지 않고 저장하지 않는다."""
    video = video_id(body.get('link'))
    character = body.get('character')
    if character not in CHARACTERS:
        raise Error('등장할 캐릭터를 골라 주세요.')
    timeline, prompt = _plan(store, user, video, character, watch)
    store.event(user['id'], 'marketing_free', detail=character)
    return {'prompt': prompt, 'seconds': V.clip_duration(timeline), 'ratio': '9:16', 'may_differ': timeline['difficulty'] == 'may_differ',
            'images': [{'name': KOREAN[key], 'url': '/api/marketing/board/%s.png' % key} for key in V.picked(character)]}


def _plan(store, user, video, character, watch):
    try:
        timeline = analyse(video, watch or _watch)
        return timeline, V.build(timeline, character)
    except Exception as e:
        store.event(user['id'], 'ai_error', detail='marketing_watch ' + type(e).__name__)
        reason = ('사람이 나와 움직이는 영상을 골라 주세요.' if str(e) in ('no performer', 'no segments')
                  else 'AI가 이 영상을 분석하지 못했어요. 공개 영상인지 확인하고, 안 되면 다른 영상을 골라 주세요.')
        raise Error(reason + ' 비용은 들지 않았어요.', 503)


def confirm(store, user, body, lock, studio=None):
    """비용이 드는 생성 요청."""
    studio = _studio(studio)
    job_id = body.get('id')
    model, resolution = body.get('model', H.DEFAULT_MODEL), body.get('resolution', H.DEFAULT_RESOLUTION)
    if not isinstance(model, str) or model not in H.MODELS or resolution not in H.MODELS[model][1]:
        raise Error('생성 모델과 화질을 다시 골라 주세요.')
    taken = {}

    def take(m):
        job = _find(m, job_id)
        if job['state'] == 'submitting':
            if now() - job['sent_at'] > RESEND_SECONDS:
                raise Error('보낸 지 하루가 지나 다시 보내지 않아요. Higgsfield 요청 내역을 확인한 뒤 이 작업을 지워 주세요.', 409)
            taken['again'] = True
        elif job['state'] == 'ready':
            # 쇼츠와 릴스는 따로 돈다. 같은 곳(쇼츠끼리, 릴스끼리)만 한 번에 하나다.
            if any(j is not job and where(j) == where(job) and (j['state'] in RUNNING or j['state'] == 'submitting' and now() - j['sent_at'] <= RESEND_SECONDS) for j in m['jobs']):
                raise Error('이곳에서 만들고 있는 영상이 있어요. 끝난 뒤에 눌러 주세요.', 409)
            store.limit('video:%d' % user['id'], limit_value('VIDEO_USER_DAILY', 3), 86400)
            store.limit('video:all', limit_value('VIDEO_ALL_DAILY', 10), 86400)
            # 고른 모델·화질은 처음 보낼 때 정해 남긴다. 결과를 모를 때 다시 보내면 같은 내용이 간다.
            job['body'] = dict(job['body'], resolution=resolution)
            job.update(state='submitting', sent_at=now(), model=model, resolution=resolution,
                       usd=H.price(model, resolution, job['seconds']))
        else:
            raise Error('이미 보낸 작업이에요.', 409)
        taken['job'] = dict(job)

    with _sending_guard:
        if job_id in _sending:
            raise Error('보내는 중이에요. 잠시 기다려 주세요.', 409)
        _sending.add(job_id)
    try:
        _write(store, user, lock, take)
        job = taken['job']
        try:
            request_id = studio.submit(job['body'], job['key'], job.get('model') or H.DEFAULT_MODEL)
        except H.HiggsError as e:
            store.event(user['id'], 'ai_error', detail='marketing_submit %s' % e.status)
            if e.status in REFUSED and not taken.get('again'):
                _update(store, user, lock, job_id, state='ready', sent_at=None)
                raise Error(REFUSED[e.status], 503)
            raise Error('접수됐는지 확인하지 못했어요. ‘다시 확인’을 누르면 같은 요청을 다시 보내 두 번 결제되지 않게 확인해요.', 503)
        marketing = _update(store, user, lock, job_id, state='queued', request_id=request_id)
    finally:
        with _sending_guard:
            _sending.discard(job_id)
    store.event(user['id'], 'marketing_generate', detail='model=%s %s seconds=%d usd=%s' % (
        job.get('model'), job['body'].get('resolution'), job['seconds'], job['usd']))
    return {'id': job_id, 'marketing': marketing}


def make(store, user, body, lock, watch=None, studio=None):
    """한 번 눌러 분석부터 생성 요청까지 보낸다. 모델·화질은 미리 골라 오고, 비용 확인 단계는 없다.
    생성 요청이 거절되면 분석한 작업은 'ready' 로 남아, 다시 분석하지 않고 만들기만 다시 누를 수 있다."""
    model, resolution = body.get('model', H.DEFAULT_MODEL), body.get('resolution', H.DEFAULT_RESOLUTION)
    if not isinstance(model, str) or model not in H.MODELS or resolution not in H.MODELS[model][1]:
        raise Error('생성 모델과 화질을 다시 골라 주세요.')   # 분석(AI 사용) 전에 멈춘다
    studio = _studio(studio)
    made = prepare(store, user, body, lock, watch=watch, studio=studio)
    return confirm(store, user, {'id': made['id'], 'model': model, 'resolution': resolution}, lock, studio=studio)


def status(store, user, body, lock, studio=None):
    job = _find(stored(store.workspace(user['id'])), body.get('id'))
    if job['state'] not in RUNNING:
        return {'id': job['id'], 'marketing': stored(store.workspace(user['id']))}
    try:
        reply = _studio(studio).status(job['request_id'])
    except H.HiggsError:
        raise Error('영상 상태를 확인하지 못했어요. 잠시 후 다시 확인할게요.', 503)
    state = reply.get('status')
    changes = {}
    if state == 'completed':
        try:
            url = H.https((reply.get('video') or {}).get('url'))
            expires = reply.get('expires_at')
            changes = {'state': 'completed', 'video_url': url, 'expires_at': expires if isinstance(expires, str) else None}
        except (H.HiggsError, AttributeError):
            pass
    elif state in ENDED + RUNNING:
        changes = {'state': state}
        if state in ENDED:
            changes['reason'] = fail_reason(reply)
    marketing = _update(store, user, lock, job['id'], **changes) if changes else stored(store.workspace(user['id']))
    return {'id': job['id'], 'marketing': marketing}


def delete(store, user, body, lock):
    def change(m):
        job = _find(m, body.get('id'))
        with _sending_guard:
            busy = job['id'] in _sending
        if busy or job['state'] in RUNNING:
            raise Error('만들고 있는 영상은 끝난 뒤에 지울 수 있어요.', 409)
        m['jobs'].remove(job)
    marketing = _write(store, user, lock, change)
    store.event(user['id'], 'marketing_delete')
    return {'marketing': marketing}
