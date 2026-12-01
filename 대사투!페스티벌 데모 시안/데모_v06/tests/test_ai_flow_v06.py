"""고른 모델이 그 요청 안에서만 쓰이는지 시험. 실제 AI 를 부르지 않는다."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ('ai_v06', 'backend', 'tests'):
    sys.path.insert(0, str(ROOT / folder))

import carousel_v06 as C  # noqa: E402
from agent_core import models  # noqa: E402


class Fake:
    """정해 둔 글을 차례로 돌려주는 가짜 모델. 예외를 넣으면 그 차례에 던진다."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def _next(self, system, prompt, options):
        self.calls.append({'system': system, 'prompt': prompt, 'options': options})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def ask(self, prompt, system='', **options):
        return self._next(system, prompt, options)

    def complete(self, system, messages, tools=None, **options):
        text = self._next(system, messages[-1].get('text', ''), {**options, 'tools': tools})
        return {'role': 'assistant', 'text': text, 'tool_calls': []}


SLIDES = {'slides': [{'headline': '제목%d' % i, 'body': '글'} for i in range(6)],
          'caption': {'text': '게시 글', 'hashtags': []}, 'alt': '설명'}


class CarouselTest(unittest.TestCase):
    def test_chosen_model_writes(self):
        writer = Fake(json.dumps(SLIDES))
        out = C.create({'topic': '축제 알림'}, model=writer)
        self.assertEqual(out['caption']['text'], '게시 글')
        self.assertIn('schema', writer.calls[0]['options'])

    def test_free_path_unchanged(self):
        out = C.create({'topic': '축제 알림'}, write=lambda system, prompt: json.dumps(SLIDES))
        self.assertEqual(len(out['slides']), 6)


class OrchestratorTest(unittest.TestCase):
    def test_chosen_model_runs_orchestrator_and_subagents(self):
        import orchestrator as orch
        report = '## 보고\n- 상태: 완료\n- 답: 1'

        class Team:
            def __init__(self):
                self.systems = []

            def complete(self, system, messages, tools=None, **options):
                self.systems.append(system)
                if tools and any(t['name'] == 'ask_doc_searcher' for t in tools):
                    if len(messages) == 1:
                        return {'role': 'assistant', 'text': '', 'tool_calls': [
                            {'id': 'c1', 'name': 'ask_doc_searcher', 'args': {'instruction': '찾아'}}]}
                    return {'role': 'assistant', 'text': '최종', 'tool_calls': []}
                return {'role': 'assistant', 'text': report, 'tool_calls': []}

        chosen = Team()
        with mock.patch.object(orch, 'MODEL', mock.Mock(complete=mock.Mock(side_effect=AssertionError('기본 모델을 부름')))):
            out = orch.run('질문', model=chosen)
        self.assertEqual(out['reply'], '최종')
        self.assertEqual(out['steps'][0]['status'], '완료')
        self.assertEqual(len(chosen.systems), 3)

    def test_planner_uses_chosen_model(self):
        import plan_agent
        from agent_core import loop
        draft = json.dumps({'festival_name': '처음', 'concept': '유지'})
        writer = Fake()
        with mock.patch.object(loop, 'run', return_value={'reply': draft, 'steps': [], 'finished': True}) as ran, \
                mock.patch.object(models, 'default_model', side_effect=AssertionError('기본 모델을 부름')):
            fields = plan_agent.write_plan([{'role': 'user', 'text': '축제'}], '선택-표식', model=writer)
        self.assertIs(ran.call_args.args[0], writer)
        self.assertEqual((fields['festival_name'], writer.calls), ('처음', []))
        self.assertIn('_searches', fields)

    def test_guided_flow_passes_model_everywhere(self):
        import guided_agent_v06 as G
        from test_conditions_v06 import COMPLETE
        writer = Fake(json.dumps({'intent': 'plan', 'conditions': {}}))
        seen = {}

        class Orch:
            DEFS = {'brief': {'prompt': 'p'}}
            MODEL = None

            def run(self, content, **kw):
                seen['run'] = kw
                return {'reply': '답', 'steps': []}

        class Planner:
            def write_plan(self, transcript, selections, **kw):
                seen['plan'] = kw
                return {'festival_name': '이름'}

        w = {'conditions': dict(COMPLETE), 'messages': [], 'goods': [], 'plan': None}
        G.run_guided(Orch(), Planner(), w, '기획해 줘', '', [], model=writer)
        self.assertIs(seen['run']['model'], writer)
        self.assertIs(seen['plan']['model'], writer)
        self.assertEqual(len(writer.calls), 1)   # 조건 추출도 고른 모델

    def test_attachment_mode_passes_model(self):
        from attachments_v06 import answer_with_files
        orch = mock.Mock()
        answer_with_files(orch, '내용', model='M')
        self.assertEqual(orch.run.call_args.kwargs['model'], 'M')
        answer_with_files(orch, '내용')
        self.assertNotIn('model', orch.run.call_args.kwargs)


class NarrativeTest(unittest.TestCase):
    def test_chosen_model_writes_chapters(self):
        import narrative_v06 as N
        key = N.NARRATIVE_CHAPTERS[0][0]
        long = '가' * (N.GUIDE[key][1] + 10)
        writer = Fake(json.dumps({key: long}))
        self.assertEqual(N.write({}, {}, [], [key], model=writer)[key], long)
        self.assertEqual(len(writer.calls), 1)
        self.assertTrue(writer.calls[0]['options']['json_mode'])


if __name__ == '__main__':
    unittest.main()
