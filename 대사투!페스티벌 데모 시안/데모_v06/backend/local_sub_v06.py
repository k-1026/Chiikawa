"""내 컴퓨터 전용 구독 연결. API 키 대신 이 컴퓨터에 로그인해 둔 claude·codex 명령을 쓴다.

LOCAL_SUBSCRIPTION=1 이고 서버가 이 컴퓨터에만 열릴 때만 켜진다. 배포 서버에서는 켜지지 않는다.
Claude 는 축제 기획 글, GPT(Codex)는 굿즈 시안 배경 이미지를 맡는다. 나머지는 기존 API 가 한다.
실패해도 다시 시도하지 않고 다른 AI 로 바꾸지 않는다. 설계: docs/superpowers/specs/2026-12-01-local-subscription-design.md
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from pathlib import Path

_AI = str(Path(__file__).resolve().parent.parent / 'ai_v06')
if _AI not in sys.path:
    sys.path.append(_AI)
from agent_core import models  # noqa: E402

LOOPBACK = ('127.0.0.1', 'localhost')
DEPLOY_SIGNS = ('RENDER', 'PUBLIC_ORIGIN', 'PUBLIC_WEB_ORIGINS')
FORWARD_HEADERS = ('forwarded', 'x-forwarded-', 'x-real-ip', 'cf-', 'x-vercel-')
COMMANDS = {'claude': 'claude', 'gpt': 'codex'}
# ChatGPT 앱에 함께 들어 있는 Codex. 터미널 명령(PATH)으로 설치하지 않았을 때 쓴다.
CODEX_APP_PATHS = ('/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex',)
# 명령에 넘기는 환경변수. 서버의 키·DB 주소는 넘기지 않는다(구독 로그인 대신 API 키로 과금되는 것도 막는다).
KEEP_ENV = ('HOME', 'PATH', 'USER', 'LOGNAME', 'SHELL', 'TERM', 'LANG', 'LC_ALL', 'LC_CTYPE', 'TMPDIR',
            'XDG_CONFIG_HOME', 'CLAUDE_CONFIG_DIR', 'CODEX_HOME', 'HTTPS_PROXY', 'HTTP_PROXY', 'NO_PROXY')
TIMEOUT = 900
IMAGE_TIMEOUT = 300
_GATE = threading.BoundedSemaphore(2)   # 한 번에 띄우는 claude 수
_on = False

PROTOCOL = """

[도구 사용 규칙]
너는 도구를 직접 실행할 수 없다. 아래 목록의 도구를 쓰려면 tool_calls 에 이름(name)과 입력(args)을 담아 답한다.
그러면 실행한 결과가 다음 입력으로 온다. 함께 실행해도 되는 도구는 한 번에 여러 개 담는다.
최종 답을 쓸 때는 tool_calls 를 빈 목록으로 두고 text 에 답 전체를 쓴다.
[도구 목록]
"""
TOOL_SCHEMA = {'type': 'object', 'required': ['text', 'tool_calls'], 'additionalProperties': False, 'properties': {
    'text': {'type': 'string'},
    'tool_calls': {'type': 'array', 'items': {'type': 'object', 'required': ['name', 'args'], 'additionalProperties': False,
                                              'properties': {'name': {'type': 'string'}, 'args': {'type': 'object'}}}}}}
FAIL = '이 컴퓨터의 Claude Code 에서 답을 받지 못했습니다. 로그인 상태와 사용 한도를 확인해 주세요.'


def wanted(env=None):
    return (os.environ if env is None else env).get('LOCAL_SUBSCRIPTION', '').strip() == '1'


def on():
    return _on


def turn_off():
    global _on
    _on = False


def start(host, env=None, public=False):
    """서버를 띄울 때 한 번 부른다. 켜 달라고 했는데 배포·외부 공개 설정이 있으면 서버를 시작하지 않는다."""
    global _on
    env = os.environ if env is None else env
    _on = False
    if not wanted(env):
        return False
    signs = [name for name in DEPLOY_SIGNS if env.get(name, '').strip()]
    if public:
        signs.append('공개 주소 설정(.runtime/public_origin.json)')
    if host not in LOOPBACK:
        signs.append('--host ' + str(host))
    if signs:
        raise SystemExit('LOCAL_SUBSCRIPTION 은 이 컴퓨터에서만 쓸 수 있어요. 다음 설정을 빼 주세요: ' + ', '.join(signs))
    _on = True
    return True


def forwarded(headers):
    """터널·중계 서버를 거쳐 온 요청인가."""
    return any(str(name).lower().startswith(FORWARD_HEADERS) for name in headers.keys())


def separate(env=None):
    """구독 연결 중에 계정·작업 자료를 배포 사이트와 따로 두기로 했는가."""
    return on() and (os.environ if env is None else env).get('LOCAL_SEPARATE_DATA', '').strip() == '1'


def database_url(env=None):
    """계정·작업 자료를 둘 DB 주소. 구독 연결 중에도 배포 사이트와 같은 DB 를 쓴다(LOCAL_SEPARATE_DATA=1 이면 이 컴퓨터의 파일)."""
    if separate(env):
        return None
    return (os.environ if env is None else env).get('DATABASE_URL') or None


def data_notice(env=None):
    """구독 연결로 켤 때 보여 주는 한 줄. DB 주소는 넣지 않는다."""
    if separate(env):
        return '자료: 이 컴퓨터에만 저장해요(버셀과 따로).'
    if database_url(env):
        return '자료: 버셀 사이트와 같은 계정·기획안이에요. 여기서 고치거나 지우면 버셀에도 반영돼요. 연습은 시연 전용 계정으로 해 주세요.'
    return '자료: DATABASE_URL 이 비어 있어 이 컴퓨터에만 저장해요(버셀과 따로).'


def knowledge_store():
    """자료를 따로 둘 때 지침 문서 검색에만 쓰는 DB 연결(읽기만 한다). 같은 DB 를 쓰거나 주소가 없으면 None."""
    url = os.getenv('DATABASE_URL')
    if not separate() or not url:
        return None
    from pg_store_v06 import PgStore
    pg = PgStore(url, 'daesatu', max_size=2)

    class Knowledge:
        def __init__(self):
            self.pg = pg
            self.db = pg.db

    return Knowledge()


def command_path(model_id):
    """이 컴퓨터에서 실행할 명령의 위치. 없으면 None."""
    found = shutil.which(COMMANDS[model_id])
    if found or model_id != 'gpt':
        return found
    return next((path for path in CODEX_APP_PATHS if os.path.isfile(path) and os.access(path, os.X_OK)), None)


def ready(model_id):
    """명령이 설치되어 있는가(로그인 여부는 실제로 부를 때 알 수 있다)."""
    return bool(command_path(model_id))


def _env():
    return {k: v for k, v in os.environ.items() if k in KEEP_ENV}


def _transcript(messages):
    if len(messages) == 1 and messages[0]['role'] == 'user':
        return messages[0]['text']
    out = []
    for m in messages:
        if m['role'] == 'user':
            out.append('[사용자]\n' + m['text'])
        elif m['role'] == 'assistant':
            calls = [{'name': c['name'], 'args': c['args']} for c in m.get('tool_calls') or []]
            out.append('[너의 이전 답]\n' + (m.get('text') or '') +
                       ('\n도구 호출: ' + json.dumps(calls, ensure_ascii=False) if calls else ''))
        else:
            out += ['[도구 결과: %s]\n%s' % (r['name'], r['content']) for r in m['results']]
    return '\n\n'.join(out)


class ClaudeCLIModel:
    """`claude -p` 를 글만 쓰는 모델로 쓴다. 도구·MCP·설정·슬래시 명령을 모두 끄고 빈 폴더에서 실행한다."""
    fixed_prefix = True

    def __init__(self, model, command='claude', run=subprocess.run):
        self.model, self.command, self._run = model, command, run

    def complete(self, system, messages, tools=None, timeout=90, temperature=None, json_mode=False, schema=None,
                 max_tokens=None, google_search=False, final=False):
        if google_search:
            raise models.ModelError('Claude 연결부는 구글 검색을 지원하지 않습니다')
        if any(m.get('files') or m.get('videos') for m in messages):
            raise models.ModelError('이 컴퓨터의 Claude 연결은 첨부 파일과 영상을 읽지 않습니다')
        use_tools = bool(tools) and not final
        wanted_schema = None
        if use_tools:
            specs = [{k: t[k] for k in ('name', 'description', 'parameters')} for t in tools]
            system = system + PROTOCOL + json.dumps(specs, ensure_ascii=False)
            wanted_schema = TOOL_SCHEMA
        elif schema:
            wanted_schema = models.plain_schema(schema)
        elif json_mode:
            system = (system + '\n\n' if system else '') + models.JSON_ONLY
        args = [self.command, '-p', '--model', self.model, '--tools', '', '--strict-mcp-config',
                '--setting-sources', '', '--disable-slash-commands', '--no-session-persistence',
                '--output-format', 'json', '--system-prompt', system or '요청에 답한다.']
        if wanted_schema:
            args += ['--json-schema', json.dumps(wanted_schema, ensure_ascii=False)]
        data = self._call(args, _transcript(messages))
        structured = data.get('structured_output')
        calls, text = [], data.get('result') or ''
        if wanted_schema:
            if not isinstance(structured, dict):
                raise models.ModelError(FAIL)
            if use_tools:
                text = str(structured.get('text') or '')
                calls = [{'id': 'cli-' + uuid.uuid4().hex[:12], 'name': str(c.get('name')),
                          'args': c['args'] if isinstance(c.get('args'), dict) else {}}
                         for c in structured.get('tool_calls') or [] if isinstance(c, dict)]
            else:
                text = json.dumps(structured, ensure_ascii=False)
        if not text and not calls:
            raise models.ModelError(FAIL)
        return {'role': 'assistant', 'text': text, 'tool_calls': calls, 'finish': '', 'sources': []}

    def _call(self, args, prompt):
        with _GATE, tempfile.TemporaryDirectory(prefix='daesatu-claude-') as folder:
            try:
                done = self._run(args, input=prompt, capture_output=True, text=True, encoding='utf-8',
                                 cwd=folder, env=_env(), timeout=TIMEOUT)
                data = json.loads(done.stdout)
            except (OSError, ValueError, subprocess.SubprocessError):
                raise models.ModelError(FAIL) from None
        if done.returncode or not isinstance(data, dict) or data.get('is_error'):
            raise models.ModelError(FAIL)
        return data

    def ask(self, prompt, system='', **options):
        """대화 없이 한 번 묻고 글만 받는다."""
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']


def claude_model():
    return ClaudeCLIModel(os.getenv('ANTHROPIC_MODEL') or 'claude-opus-5-5')


def codex_image(prompt, command=None, run=subprocess.run):
    """Codex 의 그림 도구로 한 장을 만들어 base64 로 돌려준다. 실패하면 GoodsError."""
    from goods_v06 import GoodsError
    ask = ('Use your built-in image generation tool to create exactly one square image and save it as out.png '
           'in the current directory. Do not do anything else. Image prompt: ' + prompt)
    with tempfile.TemporaryDirectory(prefix='daesatu-codex-') as folder:
        args = [command or command_path('gpt') or 'codex', 'exec', '-s', 'workspace-write', '--skip-git-repo-check', '-C', folder]
        if os.getenv('CODEX_IMAGE_MODEL'):
            args += ['-m', os.getenv('CODEX_IMAGE_MODEL')]
        reason = ''
        try:
            done = run(args + [ask], cwd=folder, env=_env(), stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, timeout=IMAGE_TIMEOUT)
            reason = 'exit %s' % done.returncode
        except (OSError, subprocess.SubprocessError) as e:
            reason = type(e).__name__
        picture = Path(folder) / 'out.png'
        if reason == 'exit 0' and picture.is_file() and not picture.is_symlink():
            return base64.b64encode(picture.read_bytes()).decode()
    error = GoodsError('이 컴퓨터의 Codex 로 시안 이미지를 만들지 못했습니다. Codex 로그인과 사용 한도를 확인하거나, 선택을 해제해 무료 이미지로 만들어 주세요.')
    error.detail = 'Codex ' + reason
    raise error
