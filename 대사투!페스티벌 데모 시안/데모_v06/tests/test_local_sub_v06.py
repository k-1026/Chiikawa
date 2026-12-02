"""내 컴퓨터 전용 구독 연결 시험. 실제 claude·codex 는 실행하지 않는다."""
import base64
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'ai_v06'))
import ai_choice_v06 as AC
import local_sub_v06 as L
from agent_core import models

ON = {'LOCAL_SUBSCRIPTION': '1'}


class Run:
    """subprocess.run 대신. 받은 인자를 남기고 정해 둔 출력을 돌려준다."""

    def __init__(self, out=None, make=None, error=None):
        self.out, self.make, self.error, self.calls = out, make, error, []

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.error:
            raise self.error
        if self.make:
            (Path(kw['cwd']) / self.make).write_bytes(b'PNGDATA')
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps(self.out or {}), stderr='')


class Switch(unittest.TestCase):
    def tearDown(self):
        L.turn_off()

    def test_off_by_default_and_never_on_a_deployed_server(self):
        self.assertFalse(L.wanted({}))
        L.start('127.0.0.1', {})
        self.assertFalse(L.on())
        for extra in ({'RENDER': 'true'}, {'PUBLIC_ORIGIN': 'https://x.example'}, {'PUBLIC_WEB_ORIGINS': 'https://x.example'}):
            with self.assertRaises(SystemExit, msg=extra):
                L.start('127.0.0.1', {**ON, **extra})
            self.assertFalse(L.on())
        for host in ('0.0.0.0', '192.168.0.5', '::'):
            with self.assertRaises(SystemExit, msg=host):
                L.start(host, ON)

    def test_on_only_for_loopback(self):
        L.start('127.0.0.1', ON)
        self.assertTrue(L.on())

    def test_forwarded_requests_are_refused(self):
        self.assertFalse(L.forwarded({'Host': 'localhost:8010'}))
        for name in ('X-Forwarded-For', 'Cf-Connecting-Ip', 'X-Forwarded-Host', 'Forwarded'):
            self.assertTrue(L.forwarded({name: '1.2.3.4'}), name)


class Claude(unittest.TestCase):
    def model(self, out, **kw):
        run = Run(out, **kw)
        return L.ClaudeCLIModel('sonnet', run=run), run

    def test_plain_answer_runs_with_everything_switched_off(self):
        model, run = self.model({'is_error': False, 'result': '답'})
        secrets = {'ANTHROPIC_API_KEY': 'a', 'GEMINI_API_KEY': 'g', 'DATABASE_URL': 'd', 'CLAUDECODE': '1'}
        with mock.patch.dict('os.environ', secrets):
            self.assertEqual(model.ask('질문-표식', system='역할'), '답')
        args, kw = run.calls[0]
        for flag, value in (('--tools', ''), ('--setting-sources', ''), ('--model', 'sonnet'), ('--system-prompt', '역할'), ('--output-format', 'json')):
            self.assertEqual(args[args.index(flag) + 1], value, flag)
        for flag in ('-p', '--strict-mcp-config', '--disable-slash-commands', '--no-session-persistence'):
            self.assertIn(flag, args)
        self.assertIn('질문-표식', kw['input'])
        self.assertNotIn('질문-표식', ' '.join(args))
        self.assertFalse(set(secrets) & set(kw['env']))
        self.assertNotEqual(Path(kw['cwd']).resolve(), ROOT)

    def test_tool_calls_come_back_in_our_shape_and_results_are_sent(self):
        model, run = self.model({'is_error': False, 'structured_output': {'text': '', 'tool_calls': [{'name': 'search_docs', 'args': {'query': '장소'}}]}})
        spec = [{'name': 'search_docs', 'description': '검색', 'parameters': {'type': 'object'}}]
        history = [{'role': 'user', 'text': '시작'}, {'role': 'assistant', 'text': '', 'tool_calls': [{'id': 'x', 'name': 'search_docs', 'args': {}}]},
                   {'role': 'tool', 'results': [{'id': 'x', 'name': 'search_docs', 'content': '결과-표식'}]}]
        out = model.complete('역할', history, spec)
        self.assertEqual(out['role'], 'assistant')
        self.assertEqual([(c['name'], c['args']) for c in out['tool_calls']], [('search_docs', {'query': '장소'})])
        args, kw = run.calls[0]
        self.assertIn('--json-schema', args)
        self.assertIn('search_docs', args[args.index('--system-prompt') + 1])
        self.assertIn('결과-표식', kw['input'])

    def test_last_turn_forbids_tools(self):
        model, run = self.model({'is_error': False, 'result': '끝'})
        out = model.complete('역할', [{'role': 'user', 'text': 'q'}], [{'name': 't', 'description': '', 'parameters': {}}], final=True)
        self.assertEqual((out['text'], out['tool_calls']), ('끝', []))
        self.assertNotIn('--json-schema', run.calls[0][0])

    def test_schema_answer_is_returned_as_json_text(self):
        model, _ = self.model({'is_error': False, 'structured_output': {'intent': 'plan'}})
        self.assertEqual(json.loads(model.ask('q', schema={'type': 'object'})), {'intent': 'plan'})

    def test_failure_is_not_retried_and_hides_output(self):
        for kw in ({'error': subprocess.TimeoutExpired('claude', 1)}, {'error': OSError('x')}):
            model, run = self.model(None, **kw)
            with self.assertRaises(models.ModelError):
                model.ask('비밀-표식')
            self.assertEqual(len(run.calls), 1)
        model, run = self.model({'is_error': True, 'result': '비밀-표식'})
        with self.assertRaises(models.ModelError) as caught:
            model.ask('q')
        self.assertNotIn('비밀-표식', str(caught.exception))
        self.assertEqual(len(run.calls), 1)

    def test_files_are_left_to_the_free_api(self):
        model, run = self.model({})
        with self.assertRaises(models.ModelError):
            model.complete('', [{'role': 'user', 'text': 'q', 'files': [{'mime': 'a', 'data': b''}]}])
        self.assertEqual(run.calls, [])


class Codex(unittest.TestCase):
    def test_finds_the_codex_inside_the_chatgpt_app(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            inside = Path(folder) / 'codex'
            inside.write_text('#!/bin/sh\n')
            with mock.patch.object(L.shutil, 'which', lambda name: None), mock.patch.object(L, 'CODEX_APP_PATHS', (str(inside),)):
                self.assertIsNone(L.command_path('gpt'))   # 실행 권한이 없으면 쓰지 않는다
                inside.chmod(0o755)
                self.assertEqual(L.command_path('gpt'), str(inside))
                self.assertTrue(L.ready('gpt'))
                self.assertIsNone(L.command_path('claude'))
                run = Run(make='out.png')
                L.codex_image('p', run=run)
                self.assertEqual(run.calls[0][0][0], str(inside))

    def test_command_in_path_comes_first(self):
        with mock.patch.object(L.shutil, 'which', lambda name: '/usr/local/bin/' + name):
            self.assertEqual(L.command_path('gpt'), '/usr/local/bin/codex')

    def test_image_is_read_back_as_base64(self):
        run = Run(make='out.png')
        with mock.patch.dict('os.environ', {'OPENAI_API_KEY': 'k', 'GEMINI_API_KEY': 'g'}):
            self.assertEqual(base64.b64decode(L.codex_image('배경-표식', run=run)), b'PNGDATA')
        args, kw = run.calls[0]
        self.assertEqual(args[1:4], ['exec', '-s', 'workspace-write'])
        self.assertIn('배경-표식', args[-1])
        self.assertFalse({'OPENAI_API_KEY', 'GEMINI_API_KEY'} & set(kw['env']))

    def test_no_image_is_an_error(self):
        import goods_v06 as G
        with self.assertRaises(G.GoodsError):
            L.codex_image('p', run=Run())


class Choice(unittest.TestCase):
    def setUp(self):
        L.start('127.0.0.1', ON)
        self.addCleanup(L.turn_off)

    def test_options_follow_installed_tools_not_api_keys(self):
        with mock.patch.object(L, 'ready', lambda i: i == 'claude'), mock.patch.dict('os.environ', {'OPENAI_API_KEY': 'k'}):
            self.assertEqual([(o['id'], o['connected']) for o in AC.options()], [('claude', True), ('gpt', False)])

    def test_local_user_may_use_it_and_carousel_stays_free(self):
        self.assertTrue(AC.allowed(None, {'role': 'manager', 'id': 1}))
        self.assertIsNone(AC.for_route(['gpt'], '/api/marketing/carousel'))
        self.assertEqual(AC.for_route(['gpt'], '/api/goods/design'), 'gpt')
        self.assertEqual(AC.for_route(['claude'], '/api/chat'), 'claude')

    def test_claude_choice_gives_the_subscription_model(self):
        store = mock.Mock()
        store.paid_users.return_value = set()
        with mock.patch.object(L, 'ready', lambda i: True), mock.patch.object(AC, 'remaining', lambda *a: 5):
            model = AC.start(store, {'role': 'manager', 'id': 1}, {'ai': ['claude']}, '/api/chat')
        self.assertIsInstance(model, L.ClaudeCLIModel)


class Wiring(unittest.TestCase):
    def tearDown(self):
        L.turn_off()

    def test_local_mode_shares_accounts_and_plans_with_the_deployed_site(self):
        env = {**ON, 'DATABASE_URL': 'postgres://x'}
        L.start('127.0.0.1', env)
        self.assertEqual(L.database_url(env), 'postgres://x')

    def test_separate_data_keeps_everything_in_the_local_file(self):
        env = {**ON, 'DATABASE_URL': 'postgres://x', 'LOCAL_SEPARATE_DATA': '1'}
        L.start('127.0.0.1', env)
        self.assertIsNone(L.database_url(env))

    def test_document_search_opens_its_own_connection_only_when_data_is_separate(self):
        made = []
        fake = mock.Mock(PgStore=lambda *a, **k: made.append(a) or mock.Mock())
        base = {'DATABASE_URL': 'postgres://x', 'LOCAL_SEPARATE_DATA': ''}
        with mock.patch.dict(sys.modules, {'pg_store_v06': fake}):
            with mock.patch.dict('os.environ', base):
                L.start('127.0.0.1', ON)
                self.assertIsNone(L.knowledge_store())   # 서버 저장소의 연결을 그대로 쓴다
            self.assertEqual(made, [])
            with mock.patch.dict('os.environ', {**base, 'LOCAL_SEPARATE_DATA': '1'}):
                self.assertIsNotNone(L.knowledge_store())
        self.assertEqual(len(made), 1)

    def test_startup_notice_says_where_changes_go(self):
        url = {'DATABASE_URL': 'postgres://secret-address'}
        L.start('127.0.0.1', ON)
        shared = L.data_notice({**ON, **url})
        self.assertIn('버셀에도 반영', shared)
        self.assertNotIn('secret-address', shared)
        self.assertIn('DATABASE_URL 이 비어', L.data_notice(ON))
        self.assertIn('버셀과 따로', L.data_notice({**ON, **url, 'LOCAL_SEPARATE_DATA': '1'}))

    def test_server_refuses_forwarded_requests_only_in_local_mode(self):
        import server_v06 as S
        handler = S.Handler.__new__(S.Handler)
        handler.server = mock.Mock(server_port=8010)
        handler.headers = {'Host': 'localhost:8010', 'X-Forwarded-For': '1.2.3.4'}
        handler.host_ok()
        L.start('127.0.0.1', ON)
        with self.assertRaises(S.Error) as caught:
            handler.host_ok()
        self.assertEqual(caught.exception.status, 403)


class LocalAccount(unittest.TestCase):
    def test_makes_a_login_in_the_local_file_only(self):
        import tempfile
        sys.path.insert(0, str(ROOT / 'tools'))
        import local_account
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict('os.environ', {'DATABASE_URL': 'postgres://never'}):
            path = Path(folder) / 'accounts.sqlite3'
            store = local_account.make(path, '발표담당', 'Local-only-2026!')
            self.assertIsNone(store.pg)
            with store.db() as db:
                row = db.execute("SELECT role,status FROM users WHERE employee_id='발표담당'").fetchone()
            self.assertEqual((row['role'], row['status']), ('manager', 'approved'))


class DeployedUnchanged(unittest.TestCase):
    def test_without_local_mode_api_keys_decide(self):
        with mock.patch.dict('os.environ', {'ANTHROPIC_API_KEY': '', 'OPENAI_API_KEY': 'k'}):
            self.assertEqual([o['connected'] for o in AC.options()], [False, True])
        self.assertEqual(AC.for_route(['gpt'], '/api/marketing/carousel'), 'gpt')


if __name__ == '__main__':
    unittest.main()
