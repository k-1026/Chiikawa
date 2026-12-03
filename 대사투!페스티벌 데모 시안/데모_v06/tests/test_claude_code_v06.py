"""내 컴퓨터의 Claude 구독(Claude Code)으로 글을 쓰는 연결부. 실제 claude 는 부르지 않는다(runner 를 바꿔 끼운다)."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'ai_v06'))
from agent_core import models
from agent_core.loop import run as loop_run
import ai_choice_v06 as AC

SEARCH = {'name': 'search', 'description': '자료를 찾는다', 'parameters': {'type': 'object', 'properties': {'q': {'type': 'string'}}}}


def reply(result='', structured=None, is_error=False):
    out = {'type': 'result', 'is_error': is_error, 'result': result}
    if structured is not None:
        out['structured_output'] = structured
    return json.dumps(out, ensure_ascii=False)


class Runner:
    """claude 대신. 받은 명령·입력·환경을 기록하고 정해 둔 답을 차례로 돌려준다."""

    def __init__(self, *outputs, code=0):
        self.outputs, self.code, self.seen = list(outputs), code, []

    def __call__(self, cmd, **kw):
        system = Path(cmd[cmd.index('--system-prompt-file') + 1]).read_text(encoding='utf-8')
        self.seen.append(dict(cmd=cmd, system=system, **kw))
        return subprocess.CompletedProcess(cmd, self.code, stdout=self.outputs.pop(0), stderr='')


class ClaudeCodeModelTests(unittest.TestCase):
    def model(self, runner):
        return models.ClaudeCodeModel('opus', runner=runner)

    def test_plain_text_uses_subscription_without_keys_or_tools(self):
        runner = Runner(reply('기획 초안입니다.'))
        env = {'HOME': '/h', 'PATH': '/p', 'ANTHROPIC_API_KEY': 'k', 'DATABASE_URL': 'd', 'GEMINI_API_KEY': 'g'}
        with patch.dict(os.environ, env, clear=True):
            answer = self.model(runner).complete('너는 기획자다.', [{'role': 'user', 'text': '축제 기획안을 써 줘'}])
        self.assertEqual((answer['text'], answer['tool_calls']), ('기획 초안입니다.', []))
        seen = runner.seen[0]
        cmd = seen['cmd']
        self.assertEqual(cmd[:2], ['claude', '-p'])
        for flag, value in (('--tools', ''), ('--setting-sources', ''), ('--model', 'opus'), ('--output-format', 'json')):
            self.assertEqual(cmd[cmd.index(flag) + 1], value, flag)
        self.assertIn('--strict-mcp-config', cmd)          # 연결된 MCP(힉스필드 등)를 쓰지 않는다
        self.assertNotIn('--json-schema', cmd)
        self.assertIn('너는 기획자다.', seen['system'])
        self.assertIn('축제 기획안을 써 줘', seen['input'])  # 긴 글은 인자가 아니라 표준 입력으로
        self.assertNotIn('축제 기획안을 써 줘', ' '.join(cmd))
        self.assertEqual(set(seen['env']) & {'ANTHROPIC_API_KEY', 'DATABASE_URL', 'GEMINI_API_KEY'}, set())
        self.assertEqual(seen['env']['ENABLE_CLAUDEAI_MCP_SERVERS'], 'false')
        self.assertGreaterEqual(seen['timeout'], 300)

    def test_tool_calls_come_back_in_the_common_shape(self):
        runner = Runner(reply(structured={'text': '', 'tool_calls': [{'name': 'search', 'args': {'q': '대구 축제'}},
                                                                     {'name': 'rm_rf', 'args': {}}]}))
        answer = self.model(runner).complete('sys', [{'role': 'user', 'text': '조사해 줘'}], tools=[SEARCH])
        self.assertEqual([(c['name'], c['args']) for c in answer['tool_calls']], [('search', {'q': '대구 축제'})])  # 모르는 도구는 버린다
        self.assertTrue(all(c['id'] for c in answer['tool_calls']))
        schema = json.loads(runner.seen[0]['cmd'][runner.seen[0]['cmd'].index('--json-schema') + 1])
        self.assertEqual(schema['properties']['tool_calls']['items']['properties']['name']['enum'], ['search'])
        self.assertIn('search', runner.seen[0]['system'])

    def test_agent_loop_runs_tools_and_finishes(self):
        runner = Runner(reply(structured={'text': '', 'tool_calls': [{'name': 'search', 'args': {'q': '달서'}}]}),
                        reply(structured={'text': '달서구 축제 기획 완료', 'tool_calls': []}))
        out = loop_run(self.model(runner), 'sys', '기획해 줘', [SEARCH], {'search': lambda q: '결과: ' + q})
        self.assertEqual(out['reply'], '달서구 축제 기획 완료')
        self.assertEqual(out['steps'], [{'tool': 'search', 'args': {'q': '달서'}, 'result': '결과: 달서'}])
        self.assertIn('결과: 달서', runner.seen[1]['input'])   # 두 번째 질문에 도구 결과가 들어간다

    def test_schema_answer_is_json_text(self):
        runner = Runner(reply(structured={'title': '별빛 축제'}))
        text = self.model(runner).ask('제목', schema={'type': 'object', 'properties': {'title': {'type': 'string'}}})
        self.assertEqual(json.loads(text), {'title': '별빛 축제'})

    def test_json_mode_strips_code_fence(self):
        runner = Runner(reply('```json\n{"a": 1}\n```'))
        self.assertEqual(json.loads(self.model(runner).ask('x', json_mode=True)), {'a': 1})

    def test_failures_become_model_errors(self):
        for runner in (Runner(reply('limit', is_error=True)), Runner('not json'), Runner(reply('x'), code=1)):
            with self.assertRaises(models.ModelError):
                self.model(runner).complete('s', [{'role': 'user', 'text': 'q'}])

        def timeout(cmd, **kw):
            raise subprocess.TimeoutExpired('claude', 1)

        def missing(cmd, **kw):
            raise FileNotFoundError('claude')
        for runner in (timeout, missing):
            with self.assertRaises(models.ModelError):
                models.ClaudeCodeModel('opus', runner=runner).complete('s', [{'role': 'user', 'text': 'q'}])

    def test_google_search_is_refused(self):
        with self.assertRaises(models.ModelError):
            self.model(Runner()).complete('s', [{'role': 'user', 'text': 'q'}], google_search=True)


class ChoiceTests(unittest.TestCase):
    def test_claude_model_picks_subscription_only_on_my_computer(self):
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': '', 'LOCAL_CLAUDE': '1', 'LOCAL_CLAUDE_MODEL': ''}):
            self.assertIsInstance(models.claude_model(), models.ClaudeCodeModel)
            self.assertTrue(AC.connected('claude'))
            self.assertEqual([o.get('via') for o in AC.options() if o['id'] == 'claude'], ['subscription'])
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': '', 'LOCAL_CLAUDE': ''}):
            with self.assertRaises(models.ModelError):
                models.claude_model()
            self.assertFalse(AC.connected('claude'))
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'k', 'LOCAL_CLAUDE': '1'}):
            self.assertIsInstance(models.claude_model(), models.ClaudeModel)   # API 키가 있으면 키를 쓴다


class Gemini:
    """구글 검색(Gemini) 대신. 불렸는지 기록한다."""

    def __init__(self, fail=False):
        self.fail, self.asked = fail, []

    def web_search(self, query):
        self.asked.append(query)
        if self.fail:
            raise models.ModelError('모델 호출 실패 (HTTP 429)')
        return 'Gemini 답'


class WebSearchTests(unittest.TestCase):
    def test_claude_web_search_allows_only_the_web_search_tool(self):
        runner = Runner(reply('두류역이 가장 가깝습니다.\n\n출처:\n- https://example.test/a'))
        with patch.dict(os.environ, {'HOME': '/h', 'PATH': '/p', 'GEMINI_API_KEY': 'g'}, clear=True):
            answer = models.ClaudeCodeModel('sonnet', runner=runner).web_search('두류공원 가까운 역')
        self.assertEqual(answer, '두류역이 가장 가깝습니다.\n\n출처:\n- https://example.test/a')
        seen = runner.seen[0]
        cmd = seen['cmd']
        for flag in ('--tools', '--allowedTools'):
            self.assertEqual(cmd[cmd.index(flag) + 1], 'WebSearch', flag)   # 파일·명령 도구는 주지 않는다
        self.assertEqual(cmd[cmd.index('--model') + 1], 'sonnet')
        self.assertIn('--strict-mcp-config', cmd)
        self.assertIn('두류공원 가까운 역', seen['input'])
        self.assertIn('출처', seen['system'])
        self.assertNotIn('GEMINI_API_KEY', seen['env'])

    def test_simulation_searches_with_claude_subscription_first(self):
        gemini, runner = Gemini(), Runner(reply('Claude 답'))
        with patch.dict(os.environ, {'LOCAL_CLAUDE': '1', 'LOCAL_CLAUDE_HELPER_MODEL': ''}), \
                patch.object(models, 'gemini_model', lambda: gemini):
            self.assertEqual(models.search_web('대구 8월 기온', runner=runner), 'Claude 답')
        self.assertEqual(gemini.asked, [])
        self.assertEqual(runner.seen[0]['cmd'][runner.seen[0]['cmd'].index('--model') + 1], 'sonnet')

    def test_simulation_falls_back_to_gemini_when_claude_fails(self):
        gemini = Gemini()
        with patch.dict(os.environ, {'LOCAL_CLAUDE': '1'}), patch.object(models, 'gemini_model', lambda: gemini):
            self.assertEqual(models.search_web('q', runner=Runner(reply(is_error=True))), 'Gemini 답')
        self.assertEqual(gemini.asked, ['q'])

    def test_deployed_site_keeps_gemini_search(self):
        gemini, runner = Gemini(), Runner()
        with patch.dict(os.environ, {'LOCAL_CLAUDE': ''}), patch.object(models, 'gemini_model', lambda: gemini):
            self.assertEqual(models.search_web('q', runner=runner), 'Gemini 답')
        self.assertEqual(runner.seen, [])


if __name__ == '__main__':
    unittest.main()
