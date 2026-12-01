"""화면에서 고른 AI. 비었거나 free 면 지금까지처럼 무료 API(Gemini)를 쓴다.
Claude·GPT 는 유료라 최고관리자와 허용한 계정만, 계정당 24시간에 정해진 횟수만 쓴다.
횟수는 사용자의 작업 하나를 한 번으로 센다. 금액 상한은 각 API 사이트에서 따로 정해야 한다."""
import os
import sys

from ai_review_v06 import AI_DIR, Choice
from auth_v06 import Error, now

PAID = {'claude': ('Claude', 'ANTHROPIC_API_KEY', 'claude_model'), 'gpt': ('GPT', 'OPENAI_API_KEY', 'gpt_model')}
DEFAULT_LIMIT = 10
DAY = 86400
LIMIT_REPLY = '오늘 쓸 수 있는 유료 AI 횟수를 모두 썼어요. 무료 API 를 고르면 계속할 수 있어요.'


def parse(value):
    """화면이 보낸 선택 → 유료 모델 목록(첫 번째가 작성, 두 번째가 검토). 무료면 빈 목록."""
    if value is None or value == [] or value == ['free']:
        return []
    if (not isinstance(value, list) or len(value) > len(PAID) or any(not isinstance(v, str) or v not in PAID for v in value)
            or len(set(value)) != len(value)):
        raise Error('AI 선택이 올바르지 않습니다. 무료 API 하나를 고르거나 Claude·GPT 를 골라 주세요.')
    return list(value)


def connected(model_id):
    return bool(os.getenv(PAID[model_id][1], '').strip())


def options():
    return [{'id': k, 'label': v[0], 'connected': connected(k)} for k, v in PAID.items()]


def daily_limit():
    raw = os.getenv('PAID_AI_DAILY_LIMIT', '').strip()
    return int(raw) if raw.isdigit() else DEFAULT_LIMIT


def allowed(store, u):
    return u['role'] == 'owner' or u['id'] in store.paid_users()


def _key(u):
    return 'paid:%d' % u['id']


def remaining(store, u):
    with store.db() as db:
        used = db.execute('SELECT count(*) FROM rates WHERE key=? AND created_at>?', (_key(u), now() - DAY)).fetchone()[0]
    return max(0, daily_limit() - used)


def check(store, u, ids):
    if not allowed(store, u):
        raise Error('유료 AI 는 최고관리자가 허용한 계정만 쓸 수 있어요. 무료 API 를 골라 주세요.', 403)
    missing = [PAID[i][0] for i in ids if not connected(i)]
    if missing:
        raise Error('%s 는 아직 연결되지 않았어요. 무료 API 를 골라 주세요.' % ', '.join(missing))
    if remaining(store, u) <= 0:
        raise Error(LIMIT_REPLY, 429)


def start(store, u, body):
    """모델을 부르기 직전에 한 번 부른다. 무료면 None, 유료면 횟수를 한 번 쓰고 Choice 를 돌려준다."""
    ids = parse(body.get('ai'))
    if not ids:
        return None
    check(store, u, ids)
    if str(AI_DIR) not in sys.path:
        sys.path.append(str(AI_DIR))
    from agent_core import models
    built = [(getattr(models, PAID[i][2])(), PAID[i][0]) for i in ids]
    try:
        store.limit(_key(u), daily_limit(), DAY)
    except Error:
        raise Error(LIMIT_REPLY, 429) from None
    return Choice(*built[0], *(built[1] if len(built) > 1 else ()))
