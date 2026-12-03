"""claude -p 에게 힉스필드 MCP 도구 하나를 한 번만 부르게 하는 다리(내 컴퓨터 전용).
순서와 판단은 부른 쪽 코드가 한다. 결과는 Claude 가 쓴 글이 아니라 도구 결과에서 읽는다.
업로드 주소와 도구 응답은 기록에 남기지 않는다."""
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

PREFIX = 'mcp__claude_ai_Higgsfield__'
TOOLS = ('balance', 'media_upload', 'media_confirm', 'media_import_url', 'motion_control', 'generate_video', 'jobs_wait')
# .env 의 키와 ANTHROPIC_* 는 넘기지 않는다. 그래서 Claude 구독 로그인으로 실행된다.
PASS_ENV = ('HOME', 'PATH', 'USER', 'LOGNAME', 'LANG', 'TMPDIR')
GUARD = Path(__file__).resolve().parent / 'higgs_guard_v06.py'


class BridgeError(RuntimeError):
    """sent 가 False 면 도구가 실행되지 않은 것이 확실하다. True 면 실행됐거나 알 수 없다."""

    def __init__(self, message, sent):
        super().__init__(message)
        self.sent = sent


def command(guard_command, model):
    hooks = {'PreToolUse': [{'matcher': '.*', 'hooks': [{'type': 'command', 'command': guard_command}]}]}
    # --allowedTools 를 주지 않는다. 권한은 훅만 줄 수 있다.
    return ['claude', '-p', '--output-format', 'stream-json', '--verbose', '--no-session-persistence', '--tools', '',
            '--setting-sources', '', '--permission-mode', 'manual', '--model', model,
            '--settings', json.dumps({'hooks': hooks})]


def clean_env(env):
    kept = {k: env[k] for k in PASS_ENV if k in env}
    # 기다리게 하지 않으면 MCP 가 붙기 전에 시작해 도구를 찾지 못한다.
    return {**kept, 'MCP_CONNECTION_NONBLOCKING': 'false', 'ENABLE_TOOL_SEARCH': 'false'}


def _value(content):
    if isinstance(content, list):
        content = ''.join(b.get('text', '') for b in content if isinstance(b, dict))
    try:
        return json.loads(content)
    except (TypeError, ValueError):
        return content


def parse_stream(text, tool):
    """(도구를 불렀는지, 오류인지, 값). 결과를 못 받았으면 오류=True, 값=None.
    Claude 가 같은 도구를 여러 번 시도할 수 있다(첫 시도는 훅이 막고 다음 시도가 승인되는 경우). 오류가 아닌 첫 결과를 쓴다.
    훅이 한 번만 허용하므로 성공한 결과는 많아야 하나다."""
    ids, called, failed, value = set(), False, True, None
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        message = event.get('message') if isinstance(event, dict) else None
        blocks = message.get('content') if isinstance(message, dict) else None
        for block in blocks if isinstance(blocks, list) else []:
            if block.get('type') == 'tool_use' and block.get('name') == PREFIX + tool:
                ids.add(block.get('id'))
                called = True
            elif block.get('type') == 'tool_result' and block.get('tool_use_id') in ids and failed:
                if block.get('is_error'):
                    continue
                failed = False
                extra = event.get('tool_use_result')
                structured = extra.get('structuredContent') if isinstance(extra, dict) else None
                value = structured if structured is not None else _value(block.get('content'))
    return called, failed, value


def call(tool, params, timeout=120, runner=subprocess.run):
    if tool not in TOOLS:
        raise BridgeError('허용하지 않은 도구입니다.', False)
    model = os.getenv('LOCAL_MOTION_MODEL', '').strip() or 'haiku'
    with tempfile.TemporaryDirectory() as folder:
        spec = Path(folder) / 'spec.json'
        spec.write_text(json.dumps({'tool': PREFIX + tool, 'input': params}, ensure_ascii=False), encoding='utf-8')
        mark = Path(str(spec) + '.used')
        prompt = 'Call the tool %s exactly once with exactly this JSON input, then reply DONE. Input: %s' % (
            PREFIX + tool, json.dumps(params, ensure_ascii=False))
        try:
            done = runner(command(shlex.join([sys.executable, str(GUARD), str(spec)]), model), input=prompt, cwd=folder,
                          env=clean_env(os.environ), capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            # 훅이 승인 표시를 남기지 않았다면 도구는 실행되지 않았다(시간이 지나 claude 는 이미 끝났다)
            raise BridgeError('Claude 응답 시간이 지났습니다.', mark.exists()) from None
        except OSError:
            raise BridgeError('Claude Code 를 실행하지 못했습니다.', False) from None
        approved = mark.exists()
        called, failed, value = parse_stream(done.stdout, tool)
    if called and not failed:
        if not approved:   # 훅 없이 실행됐다면 안전장치가 깨진 것이다
            raise BridgeError('안전장치를 거치지 않고 실행돼 결과를 쓰지 않습니다.', True)
        return value
    if approved:
        raise BridgeError('도구를 실행했지만 결과를 확인하지 못했습니다.', True)
    raise BridgeError('도구가 실행되지 않았습니다.', False)
