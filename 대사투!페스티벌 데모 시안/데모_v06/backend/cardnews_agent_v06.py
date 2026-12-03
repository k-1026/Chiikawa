"""마케팅 AI: '이미지 에이전트'(image_agent/, king 브랜치에서 가져온 카드뉴스 디자인 스튜디오)로 카드뉴스를 자동으로 만든다.
- 문구 → 디자인 추천안 3개(자동 점검) → 점수 1위 안으로 최종 장들 → 캡션. (agent.py cardnews --auto)
- 글 쓰는 AI: 이 컴퓨터(시뮬레이션, LOCAL_CLAUDE=1)는 내 Claude 구독(claude -p), 배포 서버는 무료 Gemini 키.
- 그림: HTML 을 Chrome/Chromium 으로 1080x1350 PNG 로 찍는다. AI 배경 그림은 끈다(유료이거나 워터마크).
- 결과 폴더는 다 읽은 뒤 지운다. 입력과 결과는 저장하지 않는다."""
import base64
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from auth_v06 import Error

ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = ROOT / 'image_agent'
MAC_CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
TIMEOUT = 1140            # 19분(화면은 20분까지 기다린다). 보통 몇 분 걸린다
MAX_SLIDES = 10
FIELDS = {'topic': ('주제', 100), 'name': ('행사 이름', 100), 'date': ('날짜·시간', 100), 'place': ('장소', 200),
          'price': ('요금', 100), 'join': ('참여 방법', 200), 'extra': ('더 알릴 내용', 500)}
START = re.compile(r'\[pipeline\] 카드뉴스 파이프라인 시작 -> (.+)$', re.M)
STEPS = (('[ig-carousel] 시작', 1), ('장 완료', 2), ('[studio]', 3), ('최종본', 4), ('[pipeline] 완료', 5))
TOTAL_STEPS = 5
BUSY = '다른 카드뉴스를 만드는 중이에요. 끝난 뒤 다시 눌러 주세요.'
FAILED = '카드뉴스를 만들지 못했어요. 잠시 후 다시 눌러 주세요.'
NO_TOPIC = '주제나 행사 이름을 적어 주세요.'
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
    """에이전트에게 줄 요청문. '대사투'가 들어가야 브랜드 팩(색·글꼴·마스코트)이 자동으로 켜진다."""
    lines = ['대사투 페스티벌 인스타그램 카드뉴스(캐러셀, 1080x1350)를 만들어 주세요.']
    for key, (label, _) in FIELDS.items():
        if fields.get(key):
            lines.append('%s: %s' % (label, fields[key]))
    lines.append('적힌 사실만 쓰고, 없는 날짜·숫자·요금은 지어내지 마세요. 외지몽의 말은 표준어로만 씁니다.')
    return '\n'.join(lines)


def local_claude(env=None):
    env = os.environ if env is None else env
    return str(env.get('LOCAL_CLAUDE', '')).strip() == '1'


def agent_env(env=None):
    """에이전트 실행 환경. 유료가 될 수 있는 키는 넘기지 않는다."""
    env = dict(os.environ if env is None else env)
    for key in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'DATABASE_URL', 'SNS_TOKEN_KEY', 'SUPABASE_SERVICE_ROLE_KEY',
                'IG_APP_SECRET', 'GOOGLE_OAUTH_CLIENT_SECRET', 'HF_API_KEY_SECRET', 'CF_API_TOKEN', 'EMAIL_SCRIPT_SECRET'):
        env.pop(key, None)
    if local_claude(env):
        env['LLM_BACKEND'] = 'claude_cli'
        env.setdefault('CLAUDE_MODEL', 'sonnet')
        env['PATH'] = os.path.expanduser('~/.local/bin') + ':' + env.get('PATH', '') + ':/opt/homebrew/bin:/usr/local/bin'
    elif env.get('GEMINI_API_KEY'):
        env['LLM_BACKEND'] = 'gemini'
        # 사이트가 쓰는 모델(GEMINI_MODEL)을 먼저 쓰고, 붐비거나 못 쓰면 에이전트의 무료 모델 목록으로 넘어간다
    else:
        raise Error('카드뉴스 에이전트에 쓸 AI 가 연결돼 있지 않아요. 운영자에게 알려 주세요.', 503)
    env.update(AI_IMAGE_PROVIDER='off', MAX_AI_IMAGES='0', NO_OPEN='1', PYTHONIOENCODING='utf-8')
    if not env.get('CHROME_PATH') and Path(MAC_CHROME).exists():
        env['CHROME_PATH'] = MAC_CHROME
    return env


def _progress(log_text):
    done = 0
    for marker, step in STEPS:
        if marker in log_text:
            done = max(done, step)
    return {'done': done, 'total': TOTAL_STEPS}


def _caption(root):
    """summary.md 의 ig-caption 부분을 게시 문구로 쓴다."""
    summary = root / 'summary.md'
    if not summary.exists():
        return ''
    text = summary.read_text(encoding='utf-8')
    # 캡션 안에도 '## 소제목'이 있을 수 있어, 다음 에이전트 칸('## ig-…')까지를 캡션으로 본다
    m = re.search(r'^## ig-caption[^\n]*\n(.*?)(?=^## ig-|\Z)', text, re.S | re.M)
    if not m:
        return ''
    body = re.sub(r'^폴더: `.*?`\s*$', '', m.group(1), flags=re.M)
    body = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', body).strip()
    # 캡션 에이전트는 설명·점검표와 함께 '복사용 캡션'을 코드 블록에 담는다. 게시에는 그 블록만 쓴다
    block = (re.search(r'복사용 캡션.*?```[a-z]*\n(.*?)```', body, re.S)
             or re.search(r'```[a-z]*\n(.*?)```', body, re.S))
    if block:
        body = block.group(1).strip()
    else:  # 코드 블록이 없으면 점검표('CAPTION READY'·'영수증') 앞까지만
        body = re.split(r'^(?:CAPTION READY|#+\s*영수증|#+\s*린트)', body, maxsplit=1, flags=re.M)[0].strip()
    return body[:2200]


def _finals(root):
    """점수 1위 안의 최종 장들(PNG 경로, 순서대로)."""
    import json
    board = root / 'design_board.txt'
    if not board.exists():
        return []
    design_root = Path(board.read_text(encoding='utf-8').strip()).parent
    state_path = design_root / 'state.json'
    if not state_path.exists():
        return []
    state = json.loads(state_path.read_text(encoding='utf-8'))
    finals = state.get('finals') or {}
    pngs = next(iter(finals.values()), []) if finals else []
    out = []
    for rel in pngs[:MAX_SLIDES]:
        path = (design_root / rel).resolve()
        if path.is_file() and design_root.resolve() in path.parents:
            out.append(path)
    return out


def trendy_on(env=None):
    """시뮬레이션(내 Claude 구독)에서는 트렌디 카드뉴스(Claude 기획 + GPT 그림)로 만든다. LOCAL_TRENDY=0 이면 예전 이미지 에이전트."""
    env = os.environ if env is None else env
    return local_claude(env) and str(env.get('LOCAL_TRENDY', '1')).strip() != '0'


def _trendy(fields, report, owner=None):
    import cardnews_trendy_v06 as T
    if str(ROOT / 'ai_v06') not in sys.path:
        sys.path.append(str(ROOT / 'ai_v06'))
    from agent_core import models
    painter = models.codex_image if os.environ.get('LOCAL_GPT') == '1' else None
    try:
        out = T.create(fields, models.claude_model(), painter=painter, report=report, owner=owner)
    except models.ModelError as e:
        raise Error(str(e), 502) from None
    return {'slides': out['slides'], 'caption': out['caption'], 'via': 'claude', 'art': out['art'], **({'edit': out['edit']} if out.get('edit') else {})}


def create(body, runner=None, report=None, env=None, owner=None):
    """{'slides': [{'name','data'(base64 PNG)}], 'caption': str, 'via': 'claude'|'gemini'}"""
    fields = clean_input(body)
    if runner is None and trendy_on(env):
        return _trendy(fields, report, owner)
    run_env = agent_env(env)
    if not (AGENT_DIR / 'agent.py').exists():
        raise Error('카드뉴스 에이전트 파일이 없어요. 운영자에게 알려 주세요.', 503)
    if not _LOCK.acquire(blocking=False):
        raise Error(BUSY, 429)
    root = None
    try:
        cmd = [sys.executable, '-u', 'agent.py', 'cardnews', request_text(fields), '--auto']
        log_text = (runner or _run)(cmd, run_env, report)
        m = START.search(log_text)
        if not m:
            print('cardnews agent did not start:\n' + log_text[-1500:], flush=True)
            raise Error(FAILED, 502)
        root = Path(m.group(1).strip())
        if AGENT_DIR.resolve() not in root.resolve().parents:
            raise Error(FAILED, 502)
        pngs = _finals(root)
        if not pngs:
            print('cardnews agent made no slides:\n' + log_text[-1500:], flush=True)   # 원인 확인용(에이전트 로그에는 키가 없다)
            raise Error(FAILED, 502)
        slides = [{'name': 'daesatu-cardnews-%02d.png' % (i + 1), 'data': base64.b64encode(p.read_bytes()).decode()}
                  for i, p in enumerate(pngs)]
        caption = _caption(root)
        if not caption and (root / 'summary.md').exists():
            print('cardnews agent caption missing:\n' + (root / 'summary.md').read_text(encoding='utf-8')[-1200:], flush=True)
        return {'slides': slides, 'caption': caption, 'via': 'claude' if run_env['LLM_BACKEND'] == 'claude_cli' else 'gemini'}
    finally:
        if root is not None and AGENT_DIR.resolve() in root.resolve().parents:
            shutil.rmtree(root, ignore_errors=True)
        _LOCK.release()


def _run(cmd, env, report=None, progress=None):
    """에이전트를 실행하고 출력(로그)을 돌려준다. 진행 단계는 report 로 알린다(progress: 로그 → 단계, 포스터도 함께 씀)."""
    lines = []
    try:
        proc = subprocess.Popen(cmd, cwd=str(AGENT_DIR), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding='utf-8', errors='replace')
    except OSError:
        raise Error(FAILED, 502) from None
    timer = threading.Timer(TIMEOUT, proc.kill)
    timer.start()
    try:
        for line in proc.stdout:
            lines.append(line)
            if report:
                report((progress or _progress)(''.join(lines)))
        proc.wait()
    finally:
        timer.cancel()
    text = ''.join(lines)
    print('cardnews agent exit %s, %d lines' % (proc.returncode, len(lines)), flush=True)
    if proc.returncode != 0:
        print('cardnews agent tail:\n' + ''.join(lines[-8:])[-1500:], flush=True)   # 원인 확인용(에이전트 로그에는 키가 없다)
        raise Error(FAILED, 502)
    return text
