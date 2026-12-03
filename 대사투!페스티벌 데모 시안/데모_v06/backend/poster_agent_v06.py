"""마케팅 AI: '이미지 에이전트'(image_agent/, king 브랜치)의 포스터 디자인 스튜디오로 홍보 포스터 한 장을 만든다.
- agent.py design poster --auto: 레퍼런스 → 추천안 3개(자동 점검) → 점수 1위 안으로 최종 한 장.
- 글 쓰는 AI: 내 컴퓨터(시뮬레이션, LOCAL_CLAUDE=1)는 내 Claude 구독, 배포 서버는 무료 Gemini 키.
- 그림(아트 판): 추가 비용이 들지 않게 한다.
    배포 서버 = ART_MODE=off (AI 그림 없이 코드로 그린 배경 + 원본 캐릭터)
    내 컴퓨터 = LOCAL_GPT=1 이면 ART_MODE=gpt (내 ChatGPT 구독으로 아트 판), 아니면 off
  유료 나노 바나나와 워터마크 무료 그림은 이미지 에이전트 안의 스위치가 막는다(image_agent/core/render.py art_mode).
- 결과 폴더는 다 읽은 뒤 지운다. 입력과 결과는 저장하지 않는다."""
import base64
import json
import re
import shutil
import sys
import threading
from pathlib import Path

from auth_v06 import Error
import cardnews_agent_v06 as CA

AGENT_DIR = CA.AGENT_DIR
FIELDS = {'topic': ('알리고 싶은 내용', 100), 'name': ('행사 이름', 100), 'date': ('날짜·시간', 100),
          'place': ('장소', 200), 'extra': ('더 알릴 내용', 300)}
START = re.compile(r'\[studio\] 시작 → (.+?)(?: \(브랜드 팩:.*\))?$', re.M)
STEPS = (('[studio] 시작', 1), ('[studio] 레퍼런스', 2), ('안 완료', 3), ('[studio] 추천 보드', 4), ('[studio] 최종본', 5))
TOTAL_STEPS = 5
GPT_IMAGES = 6            # 내 컴퓨터에서 GPT 로 그릴 수 있는 그림 수(시안 3안 아트 판 + 여유)
BUSY = '다른 포스터를 만드는 중이에요. 끝난 뒤 다시 눌러 주세요.'
FAILED = '포스터를 만들지 못했어요. 잠시 후 다시 눌러 주세요.'
NO_TOPIC = '알리고 싶은 내용이나 행사 이름을 적어 주세요.'
_LOCK = threading.Lock()


def clean_input(body):
    out = {}
    for key, (label, limit) in FIELDS.items():
        value = body.get(key, '')
        if not isinstance(value, str):
            raise Error(label + ' 칸을 다시 적어 주세요.')
        value = ' '.join(value.split())
        if len(value) > limit:
            raise Error('%s 칸은 %d자까지 적을 수 있어요.' % (label, limit))
        out[key] = value
    if not (out['topic'] or out['name']):
        raise Error(NO_TOPIC)
    return out


def request_text(fields):
    """에이전트에게 줄 요청문. '대사투'가 들어가야 브랜드 팩(색·글꼴·로고·마스코트)이 켜진다."""
    lines = ['대사투 페스티벌 홍보 포스터 한 장을 만들어 주세요. 대키미·외지몽 마스코트가 나옵니다.']
    for key, (label, _) in FIELDS.items():
        if fields.get(key):
            lines.append('%s: %s' % (label, fields[key]))
    lines.append('적힌 사실만 쓰고, 없는 날짜·숫자·요금은 지어내지 마세요. 외지몽의 말은 표준어로만 씁니다.')
    return '\n'.join(lines)


def agent_env(env=None):
    """카드뉴스와 같은 실행 환경(유료가 될 수 있는 키는 빼고, 글은 내 구독 또는 무료 Gemini)에 그림 스위치를 더한다."""
    out = CA.agent_env(env)
    gpt = CA.local_claude(out) and str(out.get('LOCAL_GPT', '')).strip() == '1'
    out['ART_MODE'] = 'gpt' if gpt else 'off'
    out['MAX_AI_IMAGES'] = str(GPT_IMAGES) if gpt else '0'
    out['AI_IMAGE_PROVIDER'] = 'off'   # 배경 사진(make_background)은 쓰지 않는다. 아트 판만 스위치를 따른다
    return out


def _progress(log_text):
    done = 0
    for marker, step in STEPS:
        if marker in log_text:
            done = max(done, step)
    return {'done': done, 'total': TOTAL_STEPS}


def _final(root):
    """점수 1위 안의 최종 포스터 한 장(PNG 경로)."""
    state_path = root / 'state.json'
    if not state_path.exists():
        return None
    finals = json.loads(state_path.read_text(encoding='utf-8')).get('finals') or {}
    for pngs in finals.values():
        for rel in pngs:
            path = (root / rel).resolve()
            if path.is_file() and root.resolve() in path.parents:
                return path
    return None


def create(body, runner=None, report=None, env=None):
    """{'poster': {'name', 'data'(base64 PNG)}, 'via': 'claude'|'gemini', 'art': 'gpt'|'off'}"""
    fields = clean_input(body)
    run_env = agent_env(env)
    if not (AGENT_DIR / 'agent.py').exists():
        raise Error('포스터 에이전트 파일이 없어요. 운영자에게 알려 주세요.', 503)
    if not _LOCK.acquire(blocking=False):
        raise Error(BUSY, 429)
    root = None
    try:
        cmd = [sys.executable, '-u', 'agent.py', 'design', 'poster', request_text(fields), '--auto']
        log_text = (runner or _run)(cmd, run_env, report)
        m = START.search(log_text)
        if m:
            root = Path(m.group(1).strip())
            if AGENT_DIR.resolve() not in root.resolve().parents:
                root = None
        png = _final(root) if root else None
        if not png:
            print('poster agent made no picture:\n' + log_text[-1500:], flush=True)   # 원인 확인용(에이전트 로그에는 키가 없다)
            raise Error(FAILED, 502)
        return {'poster': {'name': 'daesatu-poster.png', 'data': base64.b64encode(png.read_bytes()).decode()},
                'via': 'claude' if run_env['LLM_BACKEND'] == 'claude_cli' else 'gemini', 'art': run_env['ART_MODE']}
    finally:
        if root is not None and AGENT_DIR.resolve() in root.resolve().parents:
            shutil.rmtree(root, ignore_errors=True)
        _LOCK.release()


def _run(cmd, env, report=None):
    """에이전트를 실행하고 출력(로그)을 돌려준다. 진행 단계는 report 로 알린다(카드뉴스와 같은 방식)."""
    return CA._run(cmd, env, report, _progress)
