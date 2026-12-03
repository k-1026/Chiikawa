"""포스터 만들기: 이미지 에이전트(king 브랜치) 포스터를 사이트에서 부른다.
- 추가 비용이 들지 않게: 배포 서버(버셀)는 AI 그림을 끄고, 내 컴퓨터(시뮬레이션)는 내 ChatGPT 구독(GPT)으로만 그린다.
- 유료 나노 바나나(Gemini 그림)와 워터마크 무료 그림(폴리네이션스)은 어느 쪽에서도 부르지 않는다."""
import base64
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'image_agent'))

import poster_agent_v06 as P  # noqa: E402
from auth_v06 import Error  # noqa: E402
from core import render  # noqa: E402  (image_agent/core)


def png_bytes():
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), (10, 20, 30)).save(buf, 'JPEG')
    return buf.getvalue()


class ArtSwitchTest(unittest.TestCase):
    """이미지 에이전트 안의 그림 스위치(ART_MODE)."""

    def test_off_never_calls_paid_or_watermarked_images(self):
        with mock.patch.dict(os.environ, {'ART_MODE': 'off', 'GEMINI_API_KEY': 'x'}):
            with mock.patch('google.genai.Client', side_effect=AssertionError('유료 Gemini 그림을 부름')):
                with self.assertRaises(RuntimeError):
                    render.gemini_generate('하늘', '3:4')
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('폴리네이션스를 부름')):
                with self.assertRaises(RuntimeError):
                    render._pollinations('하늘')

    def test_gpt_mode_draws_with_my_chatgpt_subscription(self):
        seen = {}

        def fake_codex(prompt, refs=()):
            seen['prompt'], seen['refs'] = prompt, [Path(r).read_bytes() for r in refs]
            return base64.b64encode(png_bytes()).decode()

        with mock.patch.dict(os.environ, {'ART_MODE': 'gpt', 'GEMINI_API_KEY': 'x'}):
            with mock.patch('google.genai.Client', side_effect=AssertionError('유료 Gemini 그림을 부름')):
                with mock.patch.object(render, '_codex_image', fake_codex):
                    data, model = render.gemini_generate('밤하늘 축제', '3:4', images=[b'guide'])
        self.assertEqual(model, 'gpt')
        self.assertTrue(data.startswith(b'\x89PNG'), 'PNG 로 바꿔 돌려준다')
        self.assertIn('밤하늘 축제', seen['prompt'])
        self.assertIn('3:4', seen['prompt'])
        self.assertEqual(seen['refs'], [b'guide'], '구도 가이드 그림도 함께 보낸다')
        with mock.patch.dict(os.environ, {'ART_MODE': 'gpt'}):
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('폴리네이션스를 부름')):
                with self.assertRaises(RuntimeError):
                    render._pollinations('하늘')


class PosterAgentTest(unittest.TestCase):
    def env(self, **extra):
        base = {'PATH': '/usr/bin', 'GEMINI_API_KEY': 'g', 'OPENAI_API_KEY': 'o', 'DATABASE_URL': 'd'}
        base.update(extra)
        return base

    def test_deployed_site_turns_ai_pictures_off(self):
        env = P.agent_env(self.env())
        self.assertEqual(env['ART_MODE'], 'off')
        self.assertEqual(env['LLM_BACKEND'], 'gemini')
        self.assertNotIn('OPENAI_API_KEY', env)
        self.assertNotIn('DATABASE_URL', env)

    def test_my_computer_draws_with_gpt_only_when_local_gpt(self):
        env = P.agent_env(self.env(LOCAL_CLAUDE='1', LOCAL_GPT='1'))
        self.assertEqual((env['ART_MODE'], env['LLM_BACKEND']), ('gpt', 'claude_cli'))
        self.assertGreater(int(env['MAX_AI_IMAGES']), 0)
        self.assertEqual(P.agent_env(self.env(LOCAL_CLAUDE='1'))['ART_MODE'], 'off')

    def test_request_needs_a_topic_and_keeps_only_given_facts(self):
        with self.assertRaises(Error):
            P.clean_input({'topic': ' '})
        text = P.request_text(P.clean_input({'topic': '대구 사투리 축제', 'date': '10월 3일', 'place': ''}))
        self.assertIn('대사투', text)            # 브랜드 팩이 켜지게
        self.assertIn('날짜·시간: 10월 3일', text)
        self.assertNotIn('장소', text)

    def test_runs_design_poster_auto_and_returns_the_final_picture(self):
        made = {}

        def runner(cmd, env, report=None):
            made['cmd'], made['env'] = cmd, env
            root = P.AGENT_DIR / 'outputs' / 'test_design_poster'
            final = root / '3_final_1안' / 'design'
            final.mkdir(parents=True, exist_ok=True)
            (final / 'final.png').write_bytes(b'\x89PNG poster')
            (root / 'state.json').write_text('{"finals": {"1": ["3_final_1안/design/final.png"]}}', encoding='utf-8')
            return '[studio] 시작 → %s\n[studio] 최종본 1장' % root

        out = P.create({'topic': '대구 사투리 축제'}, runner=runner, env=self.env())
        self.assertEqual(made['cmd'][2:4], ['agent.py', 'design'])
        self.assertEqual(made['cmd'][4], 'poster')
        self.assertIn('--auto', made['cmd'])
        self.assertEqual(base64.b64decode(out['poster']['data']), b'\x89PNG poster')
        self.assertTrue(out['poster']['name'].endswith('.png'))
        self.assertEqual(out['art'], 'off')
        self.assertFalse((P.AGENT_DIR / 'outputs' / 'test_design_poster').exists(), '결과 폴더는 읽은 뒤 지운다')

    def test_no_picture_is_a_clear_error(self):
        with self.assertRaises(Error):
            P.create({'topic': '축제'}, runner=lambda cmd, env, report=None: '아무것도 못 함', env=self.env())

    def test_progress_steps(self):
        self.assertEqual(P._progress('[studio] 시작 → x')['done'], 1)
        log = ['[21:09:54] [studio] 시작 → x', '[21:10:02] [studio] 레퍼런스 3개', '[21:15:00] [studio] 1안 완료',
               '[21:16:00] [studio] 추천 보드 → b', '[21:20:00] [studio] 최종본 1장 → x  (상태: ok)']   # 이미지 에이전트가 실제로 찍는 줄
        self.assertEqual([P._progress('\n'.join(log[:i + 1]))['done'] for i in range(len(log))], [1, 2, 3, 4, 5])


class PosterRouteTest(unittest.TestCase):
    def test_poster_runs_beside_cardnews_and_youtube(self):
        import server_v06 as SV
        self.assertEqual(SV.job_kind('/api/marketing/poster-agent'), 'poster')


if __name__ == '__main__':
    unittest.main()
