"""직접 구현한 에이전트 실행 기반 시험. 실제 AI 를 부르지 않는다(가짜 모델·가짜 통신)."""
import io
import json
import os
import sys
import threading
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for folder in ('ai_v06', 'backend', 'tests'):
    sys.path.insert(0, str(ROOT / folder))
from agent_core import agents, loop, models, parallel  # noqa: E402

TOOL_NAMES = {'search_docs', 'web_search', 'query_table', 'calculate', 'check_date'}
SPECS = {n: {'name': n, 'description': n, 'parameters': {'type': 'object', 'properties': {}}} for n in TOOL_NAMES}


def say(text):
    return {'role': 'assistant', 'text': text, 'tool_calls': []}


def use(*calls):
    return {'role': 'assistant', 'text': '', 'tool_calls': [
        {'id': 'call%d' % i, 'name': n, 'args': a} for i, (n, a) in enumerate(calls)]}


class Script:
    """정해 둔 답을 차례로 돌려주고 받은 요청을 기록한다."""
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def complete(self, system, messages, tools=None, **options):
        self.requests.append((system, json.loads(json.dumps(messages, default=str)), [t['name'] for t in tools or []]))
        return self.replies.pop(0)


class Definitions(unittest.TestCase):
    def test_every_agent_has_its_own_instructions_and_tools(self):
        defs = agents.load(ROOT / 'ai_v06' / '정의', known_tools=TOOL_NAMES)
        self.assertEqual(set(defs), {'orchestrator', 'doc_searcher', 'data_analyst', 'web_searcher', 'researcher', 'planner', 'brief', 'narrative_writer',
                                     'reference_analyst', 'carousel_writer', 'goods_recommender', 'concept_translator', 'attachment_reader', 'reviewer'})
        subs = {n: a for n, a in defs.items() if a['kind'] == 'sub'}
        self.assertEqual({n: a['tools'] for n, a in subs.items()},
                         {'doc_searcher': ['search_docs'], 'data_analyst': ['query_table', 'calculate'], 'web_searcher': ['web_search'], 'researcher': ['web_search']})
        self.assertEqual(len({a['prompt'] for a in defs.values()}), len(defs))
        self.assertEqual((subs['web_searcher']['stage'], subs['researcher']['stage']), (1, 2))
        self.assertIn('## 보고', subs['doc_searcher']['prompt'])

    def test_unknown_tool_is_rejected(self):
        with self.assertRaises(ValueError):
            agents.load(ROOT / 'ai_v06' / '정의', known_tools={'search_docs'})

    def test_agent_only_receives_listed_tools_and_a_fresh_conversation(self):
        defs = agents.load(ROOT / 'ai_v06' / '정의', known_tools=TOOL_NAMES)
        funcs = {n: lambda **kw: 'ok' for n in TOOL_NAMES}
        model = Script(say('A'), say('B'))
        agents.run_agent(defs['doc_searcher'], '첫 지시', model, SPECS, funcs)
        agents.run_agent(defs['data_analyst'], '둘째 지시', model, SPECS, funcs)
        self.assertEqual([r[2] for r in model.requests], [['search_docs'], ['query_table', 'calculate']])
        self.assertEqual(model.requests[1][1], [{'role': 'user', 'text': '둘째 지시'}])
        self.assertNotEqual(model.requests[0][0], model.requests[1][0])
        outsider = Script(use(('web_search', {})), say('끝'))
        result = agents.run_agent(defs['doc_searcher'], 'x', outsider, SPECS, funcs)
        self.assertIn('알 수 없는 도구', result['steps'][0]['result'])


class Loop(unittest.TestCase):
    def test_same_stage_runs_at_the_same_time_and_keeps_order(self):
        barrier = threading.Barrier(3, timeout=5)

        def tool(name):
            def run(**kw):
                barrier.wait()  # 셋이 동시에 실행되지 않으면 시간 초과로 실패한다
                return name
            return run
        model = Script(use(('a', {}), ('b', {}), ('c', {})), say('끝'))
        out = loop.run(model, 's', 't', [], {n: tool(n) for n in 'abc'}, parallel=True)
        self.assertEqual([s['result'] for s in out['steps']], ['a', 'b', 'c'])

    def test_later_stage_waits_for_earlier_stage(self):
        events = []

        def tool(name):
            def run(**kw):
                events.append('start ' + name)
                events.append('end ' + name)
                return name
            return run
        model = Script(use(('late', {}), ('first', {})), say('끝'))
        out = loop.run(model, 's', 't', [], {n: tool(n) for n in ['late', 'first']}, stages={'late': 2}, parallel=True)
        self.assertLess(events.index('end first'), events.index('start late'))
        self.assertEqual([s['tool'] for s in out['steps']], ['late', 'first'])

    def test_tool_error_goes_back_to_model_and_step_limit(self):
        def broken(**kw):
            raise ValueError('고장')
        out = loop.run(Script(use(('x', {})), say('복구')), 's', 't', [], {'x': broken})
        self.assertIn('도구 실행 오류', out['steps'][0]['result'])
        self.assertTrue(out['finished'])
        out = loop.run(Script(use(('x', {})), use(('x', {}))), 's', 't', [], {'x': lambda: 'y'}, max_steps=2)
        self.assertFalse(out['finished'])

    def test_one_failure_does_not_stop_others(self):
        results = parallel.run_all([lambda: 1, lambda: 1 / 0, lambda: 3])
        self.assertEqual([r[0] for r in results], [True, False, True])


class Fixes(unittest.TestCase):
    def test_last_turn_removes_tools_so_an_answer_comes_back(self):
        model = Script(use(('x', {})), use(('x', {})), say('모은 결과로 답'))
        out = loop.run(model, '지침', 't', [SPECS['search_docs']], {'x': lambda: 'y'}, max_steps=3)
        self.assertEqual((out['reply'], out['finished']), ('모은 결과로 답', True))
        self.assertEqual([bool(r[2]) for r in model.requests], [True, True, False])
        self.assertIn('도구를 더 쓸 수 없다', model.requests[2][0])

    def test_retries_stop_at_total_time_budget(self):
        now, calls = [0.0], []

        def opener(request, timeout):
            calls.append(timeout)
            now[0] += 70                       # 한 번에 70초씩 걸리는 서버
            raise urllib.error.HTTPError('u', 503, 'e', {}, io.BytesIO(b''))
        with self.assertRaises(models.ModelError):
            models.post('https://x.test', 'k', {}, sleep=lambda s: now.__setitem__(0, now[0] + s), opener=opener, clock=lambda: now[0])
        self.assertEqual(len(calls), 2)
        self.assertLessEqual(max(calls), 90)
        self.assertLess(calls[1], 90)          # 남은 시간만큼만 기다린다

    def test_calculate_and_date_tools(self):
        from agent_core.basic_tools import calculate, check_date
        self.assertTrue(calculate('200,000,000 + 150,000,000').endswith('= 350,000,000'))
        self.assertTrue(calculate('50000 × 20 * 3').endswith('= 3,000,000'))
        for bad in ["__import__('os').system('ls')", '9**9**9', 'a+1', '', '1/0', '10000000000*10000000000']:
            self.assertNotIn(' = ', calculate(bad), bad)
        self.assertIn('금요일', check_date('2027-08-20'))
        self.assertIn('3일', check_date('2027-08-20', '2027-08-22'))
        self.assertIn('YYYY-MM-DD', check_date('2027-02-30'))

    def test_new_draft_reports_auto_check_count(self):
        from types import SimpleNamespace
        import guided_agent_v06 as guided
        from test_conditions_v06 import COMPLETE
        draft = {'budget_items': [{'item': '무대', 'basis': '', 'amount': '1억 원'}, {'item': '합계', 'basis': '', 'amount': '2억 원'}]}
        w = {'conditions': dict(COMPLETE), 'goods': [], 'messages': [], 'plan': None}
        with patch.object(guided, 'extract_brief', return_value={'intent': 'plan', 'conditions': {}}), \
                patch.object(guided, 'research_answer', return_value={'reply': '답', 'steps': []}):
            out = guided.run_guided(None, SimpleNamespace(write_plan=lambda *a: draft), w, '기획해 줘', '', [])
        self.assertRegex(out['next_action']['description'], r'확인이 필요한 항목이 \d+건')


class PlanWriter(unittest.TestCase):
    def test_plan_writer_gets_the_tools_listed_in_its_md(self):
        os.environ.setdefault('GEMINI_API_KEY', 'test-only')
        os.environ.setdefault('GEMINI_MODEL', 'test-model')
        import plan_agent
        script = Script(use(('calculate', {'expression': '1+2'}), ('search_docs', {'query': 'a'}), ('search_docs', {'query': 'b'})),
                        say('{"concept": "x"}'))
        with patch.object(plan_agent.models, 'default_model', lambda *a: script), \
                patch.dict(plan_agent.TOOL_FUNCS, {'search_docs': lambda query: '결과'}):
            out = plan_agent.write_plan([{'role': 'user', 'text': '기획'}])
        self.assertEqual(script.requests[0][2], ['search_docs', 'calculate', 'check_date'])
        self.assertIn('= 3', script.requests[1][1][-1]['results'][0]['content'])
        self.assertEqual(out['concept'], 'x')


class Connection(unittest.TestCase):
    def test_request_shape_and_reply_parsing(self):
        raw = {'role': 'model', 'parts': [{'functionCall': {'name': 'search_docs', 'args': {'query': 'q'}, 'id': 'abc'}, 'thoughtSignature': 'sig'}]}
        sent = []

        def transport(url, key, body, **kw):
            sent.append(body)
            return {'candidates': [{'content': raw, 'finishReason': 'STOP'}]} if len(sent) == 1 else {'candidates': [{'content': {'parts': [{'text': '답'}]}}]}
        out = loop.run(models.GeminiModel('k', 'm', transport), '지침', '질문', [SPECS['search_docs']], {'search_docs': lambda query: '결과'})
        self.assertEqual(out['reply'], '답')
        self.assertEqual(sent[1]['contents'][1], raw)  # 서명 등 원본 그대로
        self.assertEqual(sent[1]['contents'][2]['parts'][0]['functionResponse'], {'name': 'search_docs', 'response': {'result': '결과'}, 'id': 'abc'})
        self.assertEqual(sent[0]['tools'][0]['functionDeclarations'][0]['name'], 'search_docs')
        body = models.to_gemini('s', [{'role': 'user', 'text': 't', 'files': [{'mime': 'image/png', 'data': b'x'}]}], schema={'type': 'object'}, max_tokens=5)
        self.assertEqual(body['contents'][0]['parts'][0]['inlineData']['mimeType'], 'image/png')
        self.assertEqual(body['generationConfig']['responseMimeType'], 'application/json')

    def _error(self, code, text=''):
        return urllib.error.HTTPError('u', code, 'e', {}, io.BytesIO(text.encode()))

    def test_retries_busy_server_but_not_daily_limit_or_bad_key(self):
        for failures, expected_calls, ok in [([self._error(503), self._error(429)], 3, True),
                                             ([self._error(429, 'GenerateRequestsPerDay')], 1, False),
                                             ([self._error(400)], 1, False)]:
            calls, queue = [], list(failures)

            def opener(request, timeout):
                calls.append(request)
                if queue:
                    raise queue.pop(0)
                return io.BytesIO(b'{"ok": 1}')
            if ok:
                self.assertEqual(models.post('https://x.test', 'secret', {}, sleep=lambda s: None, opener=opener), {'ok': 1})
            else:
                with self.assertRaises(models.ModelError) as e:
                    models.post('https://x.test', 'secret', {}, sleep=lambda s: None, opener=opener)
                self.assertNotIn('secret', str(e.exception))
            self.assertEqual(len(calls), expected_calls)

    def test_embedding_is_normalized(self):
        out = models.embed(['a'], 'RETRIEVAL_QUERY', 'k', 'm', 2, transport=lambda url, key, body: {'embeddings': [{'values': [3, 4]}]})
        self.assertEqual(out, [[0.6, 0.8]])


class SiteAgents(unittest.TestCase):
    """사이트가 쓰는 오케스트레이터·설명 글을 가짜 모델로 처음부터 끝까지."""
    def load_orchestrator(self):
        os.environ.setdefault('GEMINI_API_KEY', 'test-only')
        os.environ.setdefault('GEMINI_MODEL', 'test-model')
        import orchestrator
        return orchestrator

    def test_subagents_run_together_with_separate_conversations(self):
        orch = self.load_orchestrator()
        barrier, seen, lock = threading.Barrier(2, timeout=5), [], threading.Lock()

        class Fake:
            def complete(self, system, messages, tools=None, **options):
                names = [t['name'] for t in tools or []]
                if 'ask_doc_searcher' in names:
                    if len(messages) == 1:
                        return use(('ask_doc_searcher', {'instruction': '문서 지시'}), ('ask_data_analyst', {'instruction': '표 지시'}))
                    return say('종합: ' + ' / '.join(r['content'] for r in messages[-1]['results']))
                with lock:
                    seen.append((names, messages[0]['text'], len(messages)))
                barrier.wait()
                return say('보고 ' + messages[0]['text'])
        with patch.object(orch, 'MODEL', Fake()):
            out = orch.run('질문')
        self.assertEqual(out['reply'], '종합: 보고 문서 지시 / 보고 표 지시')
        self.assertEqual(sorted(seen), [(['query_table', 'calculate'], '표 지시', 1), (['search_docs'], '문서 지시', 1)])
        self.assertEqual({s['agent'] for s in out['steps']}, {'doc_searcher', 'data_analyst'})

    def test_attachment_mode_cannot_call_web_agents(self):
        orch = self.load_orchestrator()
        model = Script(say('끝'))
        with patch.object(orch, 'MODEL', model):
            orch.run('질문', only=['doc_searcher', 'data_analyst'])
        self.assertEqual(model.requests[0][2], ['ask_data_analyst', 'ask_doc_searcher'])

    def test_narrative_groups_are_written_at_the_same_time_and_partial_failure_keeps_rest(self):
        import narrative_v06 as N
        from test_submission_v06 import full_fields
        barrier = threading.Barrier(2, timeout=5)

        def fake(prompt, system):
            barrier.wait()
            keys = [k for k in ['overview', 'programs'] if '- %s (' % k in prompt]
            return json.dumps({k: '가' * 5000 for k in keys})
        out = N.write(full_fields(), {}, [], ['overview', 'programs'], call=fake)
        self.assertEqual(set(out), {'overview', 'programs'})

        def half(prompt, system):
            if '- programs (' in prompt:
                raise RuntimeError('실패')
            return json.dumps({'overview': '가' * 5000})
        self.assertEqual(set(N.write(full_fields(), {}, [], ['overview', 'programs'], call=half)), {'overview'})


if __name__ == '__main__':
    unittest.main()
