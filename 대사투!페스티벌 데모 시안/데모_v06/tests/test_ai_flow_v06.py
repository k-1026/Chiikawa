"""고른 모델이 요청 안에서만 쓰이는지, 작성→검토→고치기가 지켜지는지 시험. 실제 AI 를 부르지 않는다."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ('ai_v06', 'backend', 'tests'):
    sys.path.insert(0, str(ROOT / folder))

import ai_review_v06 as R  # noqa: E402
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


def polish(choice, parse=json.loads):
    return choice.polish('{"a": "처음"}', {'a': '처음'}, '자료-표식', '작성지침', parse, max_tokens=99)


class PolishTest(unittest.TestCase):
    def test_one_model_means_no_review(self):
        writer = Fake()
        choice = R.Choice(writer, 'Claude')
        self.assertEqual(polish(choice), {'a': '처음'})
        self.assertEqual((writer.calls, choice.notes), ([], []))

    def test_review_then_one_revision(self):
        writer, reviewer = Fake('{"a": "고침"}'), Fake('- 날짜가 자료와 다릅니다')
        choice = R.Choice(writer, 'Claude', reviewer, 'GPT')
        self.assertEqual(polish(choice), {'a': '고침'})
        self.assertEqual((len(writer.calls), len(reviewer.calls)), (1, 1))
        self.assertIn('자료-표식', reviewer.calls[0]['prompt'])
        self.assertIn('처음', reviewer.calls[0]['prompt'])
        revise = writer.calls[0]
        self.assertIn('날짜가 자료와 다릅니다', revise['prompt'])
        self.assertIn('자료-표식', revise['prompt'])
        self.assertTrue(revise['system'].startswith('작성지침'))
        self.assertEqual(revise['options'], {'max_tokens': 99})
        self.assertEqual(choice.notes, ['Claude 작성 → GPT 검토를 반영했어요.'])

    def test_nothing_to_fix_keeps_first_result(self):
        writer = Fake()
        choice = R.Choice(writer, 'GPT', Fake('수정 없음'), 'Claude')
        self.assertEqual(polish(choice), {'a': '처음'})
        self.assertEqual(writer.calls, [])
        self.assertEqual(choice.notes, ['GPT 작성 → Claude 검토: 고칠 점이 없었어요.'])

    def test_failure_keeps_first_result_and_says_so(self):
        cases = [(Fake(), Fake(models.ModelError('x'))),          # 검토 실패
                 (Fake(models.ModelError('x')), Fake('- 고쳐')),    # 고치기 실패
                 (Fake('JSON 아님'), Fake('- 고쳐')),               # 고친 글을 못 읽음
                 (Fake(), Fake('  '))]                             # 빈 검토
        for writer, reviewer in cases:
            choice = R.Choice(writer, 'Claude', reviewer, 'GPT')
            self.assertEqual(polish(choice), {'a': '처음'})
            self.assertEqual(choice.notes, ['GPT 검토를 마치지 못했어요. 아래는 Claude가 처음 쓴 결과예요.'])

    def test_same_note_is_not_repeated(self):
        choice = R.Choice(Fake(), 'Claude', Fake('수정 없음', '수정 없음'), 'GPT')
        polish(choice)
        polish(choice)
        self.assertEqual(len(choice.notes), 1)


SLIDES = {'slides': [{'headline': '제목%d' % i, 'body': '글'} for i in range(6)],
          'caption': {'text': '게시 글', 'hashtags': []}, 'alt': '설명'}


class CarouselTest(unittest.TestCase):
    def test_paid_writer_and_reviewer(self):
        revised = dict(SLIDES, caption={'text': '고친 게시 글', 'hashtags': []})
        writer = Fake(json.dumps(SLIDES), json.dumps(revised))
        choice = R.Choice(writer, 'Claude', Fake('- 게시 글을 고쳐요'), 'GPT')
        out = C.create({'topic': '축제 알림'}, choice=choice)
        self.assertEqual(out['caption']['text'], '고친 게시 글')
        self.assertIn('schema', writer.calls[0]['options'])
        self.assertIn('schema', writer.calls[1]['options'])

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

    def test_planner_uses_chosen_model_and_reviews_the_draft(self):
        import plan_agent
        from agent_core import loop
        draft = json.dumps({'festival_name': '처음', 'concept': '유지'})
        writer = Fake(json.dumps({'festival_name': '고침'}))
        choice = R.Choice(writer, 'Claude', Fake('- 이름을 고쳐요'), 'GPT')
        with mock.patch.object(loop, 'run', return_value={'reply': draft, 'steps': [], 'finished': True}) as ran, \
                mock.patch.object(models, 'default_model', side_effect=AssertionError('기본 모델을 부름')):
            fields = plan_agent.write_plan([{'role': 'user', 'text': '축제'}], '선택-표식', choice=choice)
        self.assertIs(ran.call_args.args[0], writer)
        self.assertEqual((fields['festival_name'], fields['concept']), ('고침', '유지'))
        self.assertIn('_searches', fields)
        self.assertIn('선택-표식', writer.calls[0]['prompt'])

    def test_guided_flow_passes_choice_everywhere(self):
        import guided_agent_v06 as G
        from test_conditions_v06 import COMPLETE
        writer = Fake(json.dumps({'intent': 'plan', 'conditions': {}}))
        choice = R.Choice(writer, 'Claude')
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
        G.run_guided(Orch(), Planner(), w, '기획해 줘', '', [], choice=choice)
        self.assertIs(seen['run']['model'], writer)
        self.assertIs(seen['plan']['choice'], choice)
        self.assertEqual(len(writer.calls), 1)   # 조건 추출도 고른 모델

    def test_attachment_mode_passes_model(self):
        from attachments_v06 import answer_with_files
        orch = mock.Mock()
        answer_with_files(orch, '내용', model='M')
        self.assertEqual(orch.run.call_args.kwargs['model'], 'M')
        answer_with_files(orch, '내용')
        self.assertNotIn('model', orch.run.call_args.kwargs)


class NarrativeTest(unittest.TestCase):
    def setUp(self):
        import narrative_v06 as N
        self.N = N
        self.keys = [N.NARRATIVE_CHAPTERS[0][0]]
        self.long = '가' * (N.GUIDE[self.keys[0]][1] + 10)

    def write(self, choice):
        return self.N.write({}, {}, [], self.keys, choice=choice)

    def test_review_replaces_chapter(self):
        key = self.keys[0]
        better = '나' * len(self.long)
        writer = Fake(json.dumps({key: self.long}), json.dumps({key: better}))
        self.assertEqual(self.write(R.Choice(writer, 'GPT', Fake('- 고쳐요'), 'Claude'))[key], better)

    def test_much_shorter_revision_is_not_taken(self):
        key = self.keys[0]
        writer = Fake(json.dumps({key: self.long}), json.dumps({key: '짧음'}))
        self.assertEqual(self.write(R.Choice(writer, 'GPT', Fake('- 고쳐요'), 'Claude'))[key], self.long)

    def test_revision_without_chapters_counts_as_failed(self):
        key = self.keys[0]
        writer = Fake(json.dumps({key: self.long}), json.dumps({'other': 'x'}))
        choice = R.Choice(writer, 'GPT', Fake('- 고쳐요'), 'Claude')
        self.assertEqual(self.write(choice)[key], self.long)
        self.assertIn('마치지 못했어요', choice.notes[0])


if __name__ == '__main__':
    unittest.main()
