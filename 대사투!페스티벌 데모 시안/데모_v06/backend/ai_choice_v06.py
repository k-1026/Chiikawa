"""화면에서 고른 AI. 선택은 세 가지(Claude+GPT, GPT+API, Claude+API)이고, 고르지 않으면 기존 API 만 쓴다.
Claude 는 축제 기획(대화·기획안 초안·설명 글), GPT 는 마케팅 문구와 굿즈 시안 이미지를 맡는다. 맡는 AI 를 고르지 않은 일은 기존 API 가 한다.
Claude·GPT 는 유료라 최고관리자와 허용한 계정만, 계정당 24시간에 정해진 횟수만 쓴다.
단 시뮬레이션(이 컴퓨터에 로그인된 내 구독·계정으로 쓸 때)은 기관 비용이 없어 횟수를 세지 않는다.
횟수는 사용자의 작업 하나를 한 번으로 센다. 금액 상한은 각 API 사이트에서 따로 정해야 한다.
유료 AI 가 실패해도 기존 API 로 몰래 바꾸지 않는다."""
import os
import sys
from pathlib import Path

import local_sub_v06 as L
from auth_v06 import Error, now

AI_DIR = Path(__file__).resolve().parent.parent / 'ai_v06'
PAID = {'claude': ('Claude', 'ANTHROPIC_API_KEY', 'claude_model'), 'gpt': ('GPT', 'OPENAI_API_KEY', 'gpt_model')}
# 화면 요청마다 그 일을 맡는 유료 AI. 여기에 없는 요청은 언제나 기존 API 를 쓴다.
AREA = {'/api/chat': 'claude', '/api/chat/edit': 'claude', '/api/plan': 'claude', '/api/plan/narrative': 'claude',
        '/api/marketing/carousel': 'gpt', '/api/goods/design': 'gpt'}
DEFAULT_LIMIT = 10
DAY = 86400
LIMIT_REPLY = '오늘 쓸 수 있는 유료 AI 횟수를 모두 썼어요. 선택을 해제하면 무료 API 로 계속할 수 있어요.'


def parse(value):
    """화면이 보낸 선택 → 고른 유료 모델 목록. 고르지 않았으면 빈 목록."""
    if value is None or value == [] or value == ['free']:
        return []
    if (not isinstance(value, list) or len(value) > len(PAID) or any(not isinstance(v, str) or v not in PAID for v in value)
            or len(set(value)) != len(value)):
        raise Error('AI 선택이 올바르지 않습니다. 화면에서 다시 골라 주세요.')
    return list(value)


def for_route(ids, path):
    """이 요청에 쓸 유료 모델. 기존 API 를 쓰면 None."""
    if L.on() and path == '/api/marketing/carousel':
        return None   # 내 컴퓨터의 GPT(Codex)는 이미지에만 쓴다
    model_id = AREA.get(path) if AREA.get(path) in ids else None
    if model_id == 'gpt' and path != '/api/goods/design' and subscription('gpt'):
        return None   # 내 ChatGPT 계정은 굿즈 시안 그림에만 쓴다(캐러셀 문구는 무료 API)
    return model_id


LOCAL_SWITCH = {'claude': 'LOCAL_CLAUDE', 'gpt': 'LOCAL_GPT'}


def subscription(model_id):
    """API 키 없이 내 컴퓨터에 로그인된 계정으로 쓰는가(시뮬레이션 전용).
    Claude 는 Claude 구독(LOCAL_CLAUDE=1), GPT 는 ChatGPT 계정의 Codex(LOCAL_GPT=1, 굿즈 시안 그림만).
    LOCAL_SUBSCRIPTION=1 방식(local_sub_v06)과는 따로 켜진다."""
    return not os.getenv(PAID[model_id][1], '').strip() and os.getenv(LOCAL_SWITCH[model_id]) == '1'


def connected(model_id):
    if L.on():
        return L.ready(model_id)
    return bool(os.getenv(PAID[model_id][1], '').strip()) or subscription(model_id)


def options():
    return [{'id': k, 'label': v[0], 'connected': connected(k), **({'via': 'subscription'} if subscription(k) else {})}
            for k, v in PAID.items()]


def unlimited(model_id):
    """횟수 제한이 없는가. 시뮬레이션에서 내 구독·계정으로 쓸 때만(배포 사이트는 API 키라 언제나 센다)."""
    return L.on() or subscription(model_id)


def daily_limit():
    raw = os.getenv('PAID_AI_DAILY_LIMIT', '').strip()
    return int(raw) if raw.isdigit() else DEFAULT_LIMIT


def allowed(store, u):
    if L.on():
        return True   # 이 컴퓨터에서만 열리는 서버
    return u['role'] == 'owner' or u['id'] in store.paid_users()


def _key(u):
    return 'paid:%d' % u['id']


def remaining(store, u):
    with store.db() as db:
        used = db.execute('SELECT count(*) FROM rates WHERE key=? AND created_at>?', (_key(u), now() - DAY)).fetchone()[0]
    return max(0, daily_limit() - used)


def check(store, u, model_id):
    if not allowed(store, u):
        raise Error('유료 AI 는 최고관리자가 허용한 계정만 쓸 수 있어요. 선택을 해제해 주세요.', 403)
    if not connected(model_id):
        raise Error('%s 는 아직 연결되지 않았어요. 다른 구성을 골라 주세요.' % PAID[model_id][0])
    if not unlimited(model_id) and remaining(store, u) <= 0:
        raise Error(LIMIT_REPLY, 429)


def consume(store, u, model_id):
    """유료 횟수를 한 번 쓴다. 내 구독·계정(시뮬레이션)은 세지 않는다."""
    if unlimited(model_id):
        return
    try:
        store.limit(_key(u), daily_limit(), DAY)
    except Error:
        raise Error(LIMIT_REPLY, 429) from None


def start(store, u, body, path):
    """글을 쓰는 모델을 부르기 직전에 한 번 부른다. 기존 API 면 None, 유료면 횟수를 한 번 쓰고 그 모델을 돌려준다."""
    model_id = for_route(parse(body.get('ai')), path)
    if not model_id:
        return None
    check(store, u, model_id)
    if L.on():
        model = L.claude_model()   # 글을 맡는 구독 AI 는 Claude 뿐이다
        consume(store, u, model_id)
        return model
    if str(AI_DIR) not in sys.path:
        sys.path.append(str(AI_DIR))
    from agent_core import models
    model = getattr(models, PAID[model_id][2])()
    consume(store, u, model_id)
    return model
