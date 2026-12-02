"""Claude 심부름 다리와 훅. 실제 claude 는 부르지 않는다(runner 를 바꿔 끼운다)."""
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / 'backend'
sys.path.insert(0, str(BACKEND))
import higgs_guard_v06 as G
import higgs_mcp_v06 as M

P = 'mcp__claude_ai_Higgsfield__'
GUARD = str(BACKEND / 'higgs_guard_v06.py')


def lines(*events):
    return '\n'.join(json.dumps(e) for e in events) + '\n'


def use(name):
    return {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': 't1', 'name': name, 'input': {}}]}}


def result(content, is_error=None, structured=None):
    event = {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 't1', 'content': content, 'is_error': is_error}]}}
    if structured is not None:
        event['tool_use_result'] = {'structuredContent': structured}
    return event


FINAL = {'type': 'result', 'is_error': False, 'result': '크레딧 999'}
OK_STREAM = lines(use(P + 'balance'), result('{"credits":0}'), FINAL)
NO_TOOL_USE_STREAM = lines(FINAL)
TOOL_USE_WITHOUT_RESULT_STREAM = lines(use(P + 'balance'))
DENIED_STREAM = lines(use(P + 'balance'), result('permission not granted', True), FINAL)


def use_id(name, call_id):
    return {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': call_id, 'name': name, 'input': {}}]}}


def result_id(call_id, content, is_error=None):
    return {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': call_id, 'content': content, 'is_error': is_error}]}}


# 첫 시도는 입력이 달라 훅이 막고, 두 번째 시도가 승인돼 실행된 경우(검토에서 지적, 2026-12-01)
RETRY_STREAM = lines(use_id(P + 'balance', 'a'), result_id('a', 'denied', True), use_id(P + 'balance', 'b'), result_id('b', '{"credits":7}'), FINAL)


def fake(stream, allowed=True, seen=None):
    """claude 대신. allowed 면 진짜 훅처럼 표시 파일을 남긴다."""
    def run(cmd, **kw):
        if seen is not None:
            seen.update(cmd=cmd, **kw)
        if allowed:
            (Path(kw['cwd']) / 'spec.json.used').write_text('')
        return subprocess.CompletedProcess(cmd, 0, stdout=stream, stderr='')
    return run


def raises(error):
    def run(cmd, **kw):
        raise error
    return run


def must_not_run(cmd, **kw):
    raise AssertionError('claude 를 부르면 안 된다')


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mark = Path(self.tmp.name) / 'mark'

    def test_guard_allows_exact_call_once(self):
        spec = {'tool': P + 'balance', 'input': {}}
        ev = {'tool_name': P + 'balance', 'tool_input': {}}
        self.assertTrue(G.decide(spec, ev, self.mark)[0])
        self.assertFalse(G.decide(spec, ev, self.mark)[0])

    def test_guard_denies_other_tool_or_changed_input(self):
        spec = {'tool': P + 'motion_control', 'input': {'params': {'resolution': '720p'}}}
        for ev in ({'tool_name': P + 'balance', 'tool_input': {}},
                   {'tool_name': spec['tool'], 'tool_input': {'params': {'resolution': '1080p'}}}):
            self.assertFalse(G.decide(spec, ev, self.mark)[0])
        self.assertFalse(self.mark.exists())

    def test_guard_ignores_only_the_intent_note(self):
        # 힉스필드 도구에는 부르는 이유를 적는 user_intent 칸이 있고 Claude 가 스스로 채운다(2026-12-01 실제 확인).
        spec = {'tool': P + 'motion_control', 'input': {'params': {'resolution': '720p'}}}
        noted = {'tool_name': spec['tool'], 'tool_input': {'params': {'resolution': '720p'}, 'user_intent': 'make a video'}}
        for bad in (dict(noted['tool_input'], count=4),
                    {'params': {'resolution': '720p', 'user_intent': 'x'}},
                    dict(noted['tool_input'], user_intent={'resolution': '1080p'})):
            self.assertFalse(G.decide(spec, {'tool_name': spec['tool'], 'tool_input': bad}, self.mark)[0], bad)
        self.assertTrue(G.decide(spec, noted, self.mark)[0])

    def test_guard_script_answers_allow_then_deny(self):
        spec = Path(self.tmp.name) / 'spec.json'
        spec.write_text(json.dumps({'tool': P + 'balance', 'input': {}}))
        event = json.dumps({'tool_name': P + 'balance', 'tool_input': {}})
        answers = []
        for _ in range(2):
            r = subprocess.run([sys.executable, GUARD, str(spec)], input=event, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)['hookSpecificOutput']
            self.assertEqual(out['hookEventName'], 'PreToolUse')
            answers.append(out['permissionDecision'])
        self.assertEqual(answers, ['allow', 'deny'])

    def test_guard_script_exits_2_on_broken_spec(self):
        r = subprocess.run([sys.executable, GUARD, '/no/such/file'], input='{}', capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class BridgeTests(unittest.TestCase):
    def error(self, runner):
        with self.assertRaises(M.BridgeError) as ctx:
            M.call('balance', {}, runner=runner)
        return ctx.exception

    def test_command_grants_no_tool_by_itself(self):
        cmd = M.command('x', 'haiku')
        self.assertNotIn('--allowedTools', cmd)
        self.assertEqual(cmd[cmd.index('--tools') + 1], '')
        self.assertEqual(cmd[cmd.index('--setting-sources') + 1], '')
        self.assertEqual(cmd[cmd.index('--permission-mode') + 1], 'manual')
        hook = json.loads(cmd[cmd.index('--settings') + 1])['hooks']['PreToolUse'][0]
        self.assertEqual((hook['matcher'], hook['hooks'][0]['command']), ('.*', 'x'))

    def test_env_drops_secrets(self):
        env = M.clean_env({'HOME': '/h', 'PATH': '/p', 'ANTHROPIC_API_KEY': 'k', 'DATABASE_URL': 'd', 'GEMINI_API_KEY': 'g'})
        self.assertEqual(env, {'HOME': '/h', 'PATH': '/p', 'MCP_CONNECTION_NONBLOCKING': 'false', 'ENABLE_TOOL_SEARCH': 'false'})

    def test_call_runs_in_empty_dir_with_input_on_stdin(self):
        seen = {}
        M.call('balance', {}, runner=fake(OK_STREAM, seen=seen))
        self.assertIn(P + 'balance', seen['input'])
        self.assertNotIn('ANTHROPIC_API_KEY', seen['env'])
        guard = shlex.split(json.loads(seen['cmd'][seen['cmd'].index('--settings') + 1])['hooks']['PreToolUse'][0]['hooks'][0]['command'])
        self.assertEqual(guard, [sys.executable, GUARD, str(Path(seen['cwd']) / 'spec.json')])

    def test_result_is_read_from_tool_result_not_model_text(self):
        self.assertEqual(M.call('balance', {}, runner=fake(OK_STREAM)), {'credits': 0})

    def test_structured_content_wins_over_text(self):
        stream = lines(use(P + 'balance'), result('사람이 읽는 글', structured={'credits': 5}), FINAL)
        self.assertEqual(M.call('balance', {}, runner=fake(stream)), {'credits': 5})

    def test_not_sent_only_when_tool_never_ran(self):
        self.assertFalse(self.error(fake(NO_TOOL_USE_STREAM, allowed=False)).sent)
        self.assertFalse(self.error(fake(DENIED_STREAM, allowed=False)).sent)
        self.assertTrue(self.error(fake(DENIED_STREAM, allowed=True)).sent)
        self.assertTrue(self.error(fake(TOOL_USE_WITHOUT_RESULT_STREAM)).sent)
        self.assertFalse(self.error(raises(subprocess.TimeoutExpired('claude', 1))).sent)   # 승인 표시가 없으면 실행되지 않았다
        self.assertFalse(self.error(raises(FileNotFoundError('claude'))).sent)

    def test_timeout_after_approval_counts_as_sent(self):
        def run(cmd, **kw):
            (Path(kw['cwd']) / 'spec.json.used').write_text('')
            raise subprocess.TimeoutExpired('claude', 1)
        self.assertTrue(self.error(run).sent)

    def test_approved_retry_after_denied_first_try_is_read(self):
        self.assertEqual(M.call('balance', {}, runner=fake(RETRY_STREAM)), {'credits': 7})

    def test_success_without_guard_approval_is_not_trusted(self):
        error = self.error(fake(OK_STREAM, allowed=False))
        self.assertTrue(error.sent)

    def test_unknown_tool_is_refused_without_running(self):
        with self.assertRaises(M.BridgeError) as ctx:
            M.call('generate_image', {}, runner=must_not_run)
        self.assertFalse(ctx.exception.sent)

    def test_generate_video_is_allowed_for_genjutsu(self):
        self.assertIn('generate_video', M.TOOLS)


if __name__ == '__main__':
    unittest.main()
