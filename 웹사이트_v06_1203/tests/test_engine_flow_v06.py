"""실행 흐름(순서·선행 조건·종료 조건)을 지시문이 아니라 코드가 지키는지 시험. 가짜 모델만 쓴다."""
import io
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for folder in ('ai_v06', 'backend', 'tests'):
    sys.path.insert(0, str(ROOT / folder))
os.environ.setdefault('GEMINI_API_KEY', 'test-only')
os.environ.setdefault('GEMINI_MODEL', 'test-model')
from agent_core import agents, loop, models  # noqa: E402
import attachments_v06  # noqa: E402
import goods_v06 as G  # noqa: E402
import guided_agent_v06 as guided  # noqa: E402
import orchestrator as orch  # noqa: E402
import plan_agent  # noqa: E402
from test_agent_core_v06 import Script, say, use  # noqa: E402


def report(status):
    return '## 보고\n- 상태: %s\n- 답: 내용\n- 못 찾은 것: 없음\n- 근거: x' % status


class Team:
    """오케스트레이터는 정해 둔 호출을 차례로 하고, 서브에이전트는 정해 둔 보고를 돌려준다."""
    def __init__(self, turns, reports):
        self.turns, self.reports = list(turns), reports
        self.ran, self.received = [], []

    def complete(self, system, messages, tools=None, **options):
        who = next((n for n, a in orch.AGENTS.items() if system.startswith(a['prompt'])), None)
        if who:
            self.ran.append(who)
            value = self.reports[who]
            if isinstance(value, Exception):
                raise value
            return value if isinstance(value, dict) else say(value)
        if messages[-1]['role'] == 'tool':
            self.received += [r['content'] for r in messages[-1]['results']]
        if self.turns:
            return use(*[('ask_' + n, {'instruction': '지시 ' + n}) for n in self.turns.pop(0)])
        return say('끝')


def run(team, **kwargs):
    with patch.object(orch, 'MODEL', team):
        return orch.run('질문', **kwargs)


class ResearcherGate(unittest.TestCase):
    def test_researcher_alone_is_not_run(self):
        team = Team([['researcher']], {'researcher': report('완료')})
        out = run(team)
        self.assertEqual(team.ran, [])
        self.assertIn('실행하지 않았습니다', team.received[0])
        self.assertEqual(out['steps'], [])

    def test_researcher_is_not_run_after_a_complete_search(self):
        team = Team([['web_searcher'], ['researcher']], {'web_searcher': report('완료'), 'researcher': report('완료')})
        run(team)
        self.assertEqual(team.ran, ['web_searcher'])

    def test_researcher_runs_after_an_unmet_report_even_in_the_same_turn(self):
        for status in ('못 찾음', '일부 못 찾음', '**못 찾음**'):
            team = Team([['researcher', 'web_searcher']], {'web_searcher': report(status), 'researcher': report('완료')})
            run(team)
            self.assertEqual(team.ran, ['web_searcher', 'researcher'], status)

    def test_researcher_runs_when_the_web_search_itself_failed(self):
        team = Team([['web_searcher'], ['researcher']], {'web_searcher': RuntimeError('연결 실패'), 'researcher': report('완료')})
        run(team)
        self.assertEqual(team.ran, ['web_searcher', 'researcher'])

    def test_gate_does_not_carry_over_to_the_next_request(self):
        run(Team([['web_searcher']], {'web_searcher': report('못 찾음')}))
        team = Team([['researcher']], {'researcher': report('완료')})
        run(team)
        self.assertEqual(team.ran, [])


class SubagentLimit(unittest.TestCase):
    def test_unfinished_subagent_is_reported_as_failure_not_as_a_result(self):
        endless = use(('calculate', {'expression': '1+1'}))
        team = Team([['data_analyst']], {'data_analyst': endless})
        out = run(team)
        self.assertIn('- 상태: 실패', team.received[0])
        self.assertNotIn(loop.LIMIT_REPLY, team.received[0])
        self.assertEqual(out['steps'][0]['status'], '실패')

    def test_empty_reply_is_a_failure(self):
        team = Team([['doc_searcher']], {'doc_searcher': '   '})
        out = run(team)
        self.assertIn('- 상태: 실패', team.received[0])
        self.assertEqual(out['steps'][0]['status'], '실패')

    def test_record_keeps_the_reported_status(self):
        out = run(Team([['doc_searcher']], {'doc_searcher': report('일부 못 찾음')}))
        self.assertEqual(out['steps'][0]['status'], '일부 못 찾음')


class EndCondition(unittest.TestCase):
    def test_answer_is_sent_back_until_the_condition_is_met(self):
        model = Script(say('성급한 답'), use(('x', {})), say('제대로 된 답'))
        out = loop.run(model, 's', 't', [], {'x': lambda: 'y'},
                       until=lambda steps: None if steps else '먼저 x 를 써라')
        self.assertEqual((out['reply'], out['finished']), ('제대로 된 답', True))
        self.assertEqual(model.requests[1][1][-1], {'role': 'user', 'text': '먼저 x 를 써라'})

    def test_never_meeting_the_condition_does_not_finish(self):
        out = loop.run(Script(say('a'), say('b'), say('c')), 's', 't', max_steps=3, until=lambda steps: '아직')
        self.assertEqual((out['finished'], out['reply']), (False, loop.LIMIT_REPLY))


class PlannerSearchRules(unittest.TestCase):
    def write(self, *replies):
        script, searched = Script(*replies), []
        with patch.object(plan_agent.models, 'default_model', lambda *a, **k: script), \
                patch.dict(plan_agent.TOOL_FUNCS, {'search_docs': lambda query: searched.append(query) or '결과'}):
            out = plan_agent.write_plan([{'role': 'user', 'text': '기획'}])
        return out, script, searched

    def test_draft_without_two_searches_is_sent_back(self):
        out, script, searched = self.write(
            say('{"concept": "검색 없이"}'),
            use(('search_docs', {'query': 'a'}), ('search_docs', {'query': 'b'})),
            say('{"concept": "검색 뒤"}'))
        self.assertEqual((out['concept'], sorted(searched)), ('검색 뒤', ['a', 'b']))
        self.assertIn('search_docs', script.requests[1][1][-1]['text'])

    def test_sixth_search_is_not_executed(self):
        out, script, searched = self.write(
            use(*[('search_docs', {'query': 'q%d' % i}) for i in range(7)]), say('{"concept": "x"}'))
        self.assertEqual(len(searched), 5)
        results = [r['content'] for r in script.requests[1][1][-1]['results']]
        self.assertEqual(sum('실행하지 않았습니다' in r for r in results), 2)
        self.assertEqual(len(out['_searches']), 5)

    def test_planner_that_never_searches_fails(self):
        with self.assertRaises(ValueError):
            self.write(*[say('{"concept": "x"}') for _ in range(8)])


class Once:
    """한 번 묻는 호출을 기록한다."""
    def __init__(self, text):
        self.text, self.calls = text, []

    def complete(self, system, messages, tools=None, **options):
        self.calls.append((system, messages, options))
        return say(self.text)

    def ask(self, prompt, system='', **options):
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']


def instructions(name):
    return agents.prompt(ROOT / 'ai_v06' / '정의', name)


class OneEngine(unittest.TestCase):
    def test_goods_recommendation_uses_shared_model_code_and_its_md(self):
        keys = list(G.NEW_KEYS)[:3]
        model = Once(json.dumps([{'item': k, 'conn': '이유', 'check': '확인'} for k in keys]))
        with patch.object(models, 'default_model', lambda *a, **k: model):
            out = G.recommend_ai('사투리 축제', '대상: 가족')
        self.assertEqual(len(out), 3)
        system, messages, _ = model.calls[0]
        self.assertEqual(system, instructions('goods_recommender'))
        self.assertIn('사투리 축제', messages[0]['text'])

    def test_goods_recommendation_falls_back_when_the_model_fails(self):
        def broken(*a, **k):
            raise models.ModelError('AI 설정이 없습니다')
        with patch.object(models, 'default_model', broken):
            self.assertIsNone(G.recommend_ai('사투리 축제', ''))
            self.assertEqual(G.english_concept('사투리 축제'), '사투리 축제')

    def test_concept_translation_uses_its_md(self):
        model = Once('  dialect festival  ')
        with patch.object(models, 'default_model', lambda *a, **k: model):
            self.assertEqual(G.english_concept('사투리 축제'), 'dialect festival')
        self.assertEqual(model.calls[0][0], instructions('concept_translator'))
        self.assertEqual(model.calls[0][1][0]['text'], '사투리 축제')

    def test_attachment_reading_uses_its_md(self):
        model = Once('읽은 글')
        model.complete = lambda system, messages, tools=None, **o: model.calls.append((system, messages, o)) or dict(say('읽은 글'), finish='STOP')
        with patch.object(models, 'gemini_model', lambda *a, **k: model):
            self.assertEqual(attachments_v06.read_visual(b'x', 'image/png'), ('읽은 글', False))
        self.assertEqual(model.calls[0][0], instructions('attachment_reader'))
        self.assertEqual(model.calls[0][1][0]['files'], [{'mime': 'image/png', 'data': b'x'}])

    def test_request_classifier_rules_live_in_its_md(self):
        model = Once('{"intent": "question", "conditions": {}}')
        defs = agents.load(ROOT / 'ai_v06' / '정의')
        guided.extract_brief(SimpleNamespace(MODEL=model, DEFS=defs), {'conditions': {}, 'messages': []}, '질문이야', '')
        system, messages, _ = model.calls[0]
        self.assertIn('산정 요청은 budget_total', system)
        self.assertNotIn('산정 요청은 budget_total', messages[0]['text'])
        self.assertIn('질문이야', messages[0]['text'])

    def test_workflow_rules_are_read_from_md_files(self):
        folder = ROOT / 'ai_v06' / '지침'
        self.assertEqual(guided.RULES.strip(), (folder / 'guided_rules.md').read_text(encoding='utf-8').strip())
        seen = {}
        orch_stub = SimpleNamespace(run=lambda content, **kw: seen.update(kw))
        attachments_v06.answer_with_files(orch_stub, '내용')
        self.assertEqual(seen['extra_system'].strip(), (folder / 'attachment_mode.md').read_text(encoding='utf-8').strip())
        self.assertEqual(seen['only'], ['doc_searcher', 'data_analyst'])

    def test_only_the_model_module_talks_to_a_model_company(self):
        offenders = []
        for path in [*(ROOT / 'backend').glob('*.py'), *(ROOT / 'ai_v06').glob('*.py'), *(ROOT / 'ai_v06' / 'agent_core').glob('*.py')]:
            text = path.read_text(encoding='utf-8')
            if path.name != 'models.py' and any(m in text for m in ('generativelanguage', 'GeminiModel(', 'chat/completions')):
                offenders.append(path.name)
        self.assertEqual(offenders, [])


def reply(message, finish='stop'):
    return {'choices': [{'message': message, 'finish_reason': finish}]}


class Wire:
    """모델 회사 서버 대신 보낸 요청을 기록하고 정해 둔 답을 돌려준다."""
    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, url, key, body, **kw):
        self.sent.append((url, key, json.loads(json.dumps(body)), kw))
        return self.replies.pop(0)


OTHER = {'MODEL_PROVIDER': 'openai', 'OPENAI_API_KEY': 'k2', 'OPENAI_MODEL': 'm2', 'OPENAI_BASE_URL': 'https://llm.test/v1/',
         'GEMINI_API_KEY': 'g', 'GEMINI_MODEL': 'gm'}


class ModelSwap(unittest.TestCase):
    def model(self, wire):
        with patch.dict(os.environ, OTHER):
            return models.default_model(wire)

    def test_provider_setting_picks_the_model_and_gemini_stays_the_default(self):
        with patch.dict(os.environ, OTHER):
            self.assertIsInstance(models.default_model(), models.OpenAICompatibleModel)
            self.assertIsInstance(models.gemini_model(), models.GeminiModel)
            os.environ['MODEL_PROVIDER'] = ''
            self.assertIsInstance(models.default_model(), models.GeminiModel)
            os.environ['MODEL_PROVIDER'] = 'unknown'
            with self.assertRaises(models.ModelError):
                models.default_model()
            os.environ.update(MODEL_PROVIDER='openai', OPENAI_MODEL='')
            with self.assertRaises(models.ModelError):
                models.default_model()

    def test_same_agent_loop_runs_tools_with_the_other_model(self):
        asked = {'role': 'assistant', 'content': None, 'tool_calls': [
            {'id': 'a1', 'type': 'function', 'function': {'name': 'calculate', 'arguments': '{"expression": "1+2"}'}}]}
        wire = Wire(reply(asked, 'tool_calls'), reply({'role': 'assistant', 'content': '답 3'}))
        spec = {'name': 'calculate', 'description': '계산', 'parameters': {'type': 'object'}}
        out = loop.run(self.model(wire), '지침', '질문', [spec], {'calculate': lambda expression: expression + '=3'})
        self.assertEqual((out['reply'], out['finished']), ('답 3', True))
        url, key, body, kw = wire.sent[0]
        self.assertEqual((url, key, body['model']), ('https://llm.test/v1/chat/completions', 'k2', 'm2'))
        self.assertEqual(kw['headers'], {'Authorization': 'Bearer k2'})
        self.assertEqual(body['messages'], [{'role': 'system', 'content': '지침'}, {'role': 'user', 'content': '질문'}])
        self.assertEqual(body['tools'], [{'type': 'function', 'function': spec}])
        second = wire.sent[1][2]['messages']
        self.assertEqual(second[2], asked)
        self.assertEqual(second[3], {'role': 'tool', 'tool_call_id': 'a1', 'content': '1+2=3'})

    def test_json_options_images_and_cut_off_answers(self):
        wire = Wire(reply({'role': 'assistant', 'content': '{}'}, 'length'))
        out = self.model(wire).complete('s', [{'role': 'user', 'text': 't', 'files': [{'mime': 'image/png', 'data': b'x'}]}],
                                        schema={'type': 'object'}, max_tokens=7, temperature=0.4)
        body = wire.sent[0][2]
        self.assertEqual((body['response_format'], body['max_tokens'], body['temperature']), ({'type': 'json_object'}, 7, 0.4))
        self.assertIn('"type": "object"', body['messages'][0]['content'])
        self.assertEqual(body['messages'][1]['content'][1]['image_url']['url'], 'data:image/png;base64,eA==')
        self.assertEqual(out['finish'], 'MAX_TOKENS')

    def test_features_it_cannot_do_fail_clearly_instead_of_being_dropped(self):
        model = self.model(Wire())
        for message, options in [({'role': 'user', 'text': 't', 'videos': ['u']}, {}),
                                 ({'role': 'user', 'text': 't', 'files': [{'mime': 'application/pdf', 'data': b'x'}]}, {}),
                                 ({'role': 'user', 'text': 't'}, {'google_search': True})]:
            with self.assertRaises(models.ModelError):
                model.complete('', [message], **options)

    def test_empty_or_broken_answers(self):
        with self.assertRaises(models.ModelError):
            self.model(Wire({'choices': []})).complete('', [{'role': 'user', 'text': 't'}])
        broken = {'role': 'assistant', 'content': '', 'tool_calls': [{'id': 'z', 'function': {'name': 'x', 'arguments': '{깨짐'}}]}
        out = self.model(Wire(reply(broken))).complete('', [{'role': 'user', 'text': 't'}])
        self.assertEqual(out['tool_calls'], [{'id': 'z', 'name': 'x', 'args': {}}])

    def test_request_headers_can_be_set_and_key_stays_out_of_errors(self):
        seen = []

        def opener(request, timeout):
            seen.append(dict(request.header_items()))
            return io.BytesIO(b'{}')
        models.post('https://x.test', 'secret', {}, opener=opener, headers={'Authorization': 'Bearer secret'})
        models.post('https://x.test', 'secret', {}, opener=opener)
        self.assertEqual(seen[0]['Authorization'], 'Bearer secret')
        self.assertNotIn('X-goog-api-key', seen[0])
        self.assertEqual(seen[1]['X-goog-api-key'], 'secret')


if __name__ == '__main__':
    unittest.main()
