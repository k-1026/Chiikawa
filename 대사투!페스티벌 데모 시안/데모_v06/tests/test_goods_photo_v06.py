"""GPT(내 ChatGPT 계정)로 만드는 실물 같은 굿즈 시안과 기획봇 속도 개선. 실제 codex·claude·Gemini 는 부르지 않는다."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'ai_v06'))
from agent_core import models
from auth_v06 import Store
import goods_v06 as G

JPEG_B64 = '/9j/' + 'A' * 40


class Photo:
    """gpt_image() 가 내 계정 모드에서 돌려주는 그림 함수 대신. 받은 지시문과 참고 그림을 기록한다."""
    makes_photos = True

    def __init__(self):
        self.calls = []

    def __call__(self, prompt):
        raise AssertionError('실물 시안 모드에서는 배경 그림 함수를 쓰지 않는다')

    def photo(self, prompt, refs):
        self.calls.append((prompt, [Path(r).name for r in refs]))
        return JPEG_B64


class GoodsPhotoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / 'db.sqlite3')
        self.uid = 1

    def make(self, item='keyring', who='both', concept='대구 사투리 말풍선', pose_request='', count=2):
        painter = Photo()
        with patch.object(G, '_shrink', lambda b64: b64):
            out = G.create(self.store, self.uid, item, concept, count, who, 2027, 'auto', image=painter, pose_request=pose_request)
        return painter, out

    def test_reference_sheets_are_attached_and_saved_as_design(self):
        painter, out = self.make()
        self.assertEqual(len(out), 2)
        prompt, refs = painter.calls[0]
        self.assertEqual(refs, ['daekimi_sheet.jpg', 'oejimong_sheet.jpg'])
        for path in (G.REF_DIR / r for r in refs):
            self.assertTrue(path.is_file(), path)
        self.assertIn('아크릴 키링', prompt)
        self.assertIn('실제', prompt)                  # 실제 상품 사진처럼
        self.assertIn('시트와 똑같이', prompt)          # 생김새는 공식 시트 그대로
        with self.store.db() as db:
            row = db.execute('SELECT image, prompt, who FROM goods_designs').fetchone()
        self.assertEqual((row['image'], row['who']), (JPEG_B64, 'both'))
        self.assertIn('아크릴 키링', row['prompt'])

    def test_two_designs_are_drawn_at_the_same_time(self):
        import threading, time
        running, peak, lock = [0], [0], threading.Lock()

        class Slow(Photo):
            def photo(self, prompt, refs):
                with lock:
                    running[0] += 1
                    peak[0] = max(peak[0], running[0])
                time.sleep(0.3)
                with lock:
                    running[0] -= 1
                return super().photo(prompt, refs)
        painter = Slow()
        started = time.time()
        with patch.object(G, '_shrink', lambda b64: b64):
            out = G.create(self.store, self.uid, 'keyring', '사투리', 2, 'both', 2027, 'auto', image=painter)
        self.assertEqual((len(out), peak[0]), (2, 2))
        self.assertLess(time.time() - started, 0.55)
        self.assertEqual(len({c[0] for c in painter.calls}), 2)   # 두 장은 서로 다른 지시문

    def test_pose_request_is_used(self):
        painter, _ = self.make(pose_request='대키미는 윙크하며 손 흔들기')
        self.assertIn('대키미는 윙크하며 손 흔들기', painter.calls[0][0])
        self.assertNotEqual(painter.calls[0][0], painter.calls[1][0])   # 두 장은 구도가 다르게

    def test_oejimong_speaks_only_standard_korean(self):
        painter, _ = self.make(who='oejimong', concept='억수로 반갑데이 사투리 인사')
        prompt, refs = painter.calls[0]
        self.assertEqual(refs, ['oejimong_sheet.jpg'])
        self.assertIn('표준어', prompt)
        self.assertNotIn('사투리를 써도', prompt)

    def test_both_characters_split_language(self):
        prompt = self.make(who='both')[0].calls[0][0]
        self.assertIn('대키미의 말은 대구 사투리', prompt)
        self.assertIn('외지몽의 말은 반드시 표준어', prompt)

    def test_daekimi_alone_may_use_dialect(self):
        prompt, refs = self.make(who='daekimi')[0].calls[0]
        self.assertEqual(refs, ['daekimi_sheet.jpg'])
        self.assertIn('대키미의 말은 대구 사투리', prompt)
        self.assertNotIn('외지몽의 말은', prompt)

    def test_single_character_items_alternate(self):
        painter, _ = self.make(item='magnet', who='both')
        self.assertEqual([c[1] for c in painter.calls], [['daekimi_sheet.jpg'], ['oejimong_sheet.jpg']])
        with self.store.db() as db:
            self.assertEqual(sorted(r['who'] for r in db.execute('SELECT who FROM goods_designs')), ['daekimi', 'oejimong'])

    def test_gpt_image_offers_photo_only_in_my_account_mode(self):
        seen = []
        with patch.object(models, 'codex_image', lambda prompt, refs=(), **kw: seen.append((prompt, list(refs))) or 'b64'), \
                patch.dict(os.environ, {'OPENAI_API_KEY': '', 'LOCAL_GPT': '1'}):
            painter = G.gpt_image()
            self.assertEqual(painter.photo('지시', ['/a.jpg']), 'b64')
        self.assertEqual(seen, [('지시', ['/a.jpg'])])
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'k', 'LOCAL_GPT': ''}):
            self.assertFalse(getattr(G.gpt_image(), 'makes_photos', False))   # 기관 API 키 방식은 예전처럼 배경+공식 포즈 합성


class CodexRefTests(unittest.TestCase):
    def test_reference_images_are_attached_with_i(self):
        seen = {}

        def runner(cmd, **kw):
            seen['cmd'] = cmd
            raise FileNotFoundError('stop here')
        with self.assertRaises(models.ModelError):
            models.codex_image('p', refs=['/r/a.jpg', '/r/b.jpg'], runner=runner)
        cmd = seen['cmd']
        self.assertEqual([cmd[i + 1] for i, x in enumerate(cmd) if x == '-i'], ['/r/a.jpg', '/r/b.jpg'])
        self.assertEqual(cmd[-1], '-')


class SpeedTests(unittest.TestCase):
    def test_helpers_use_faster_subscription_model(self):
        with patch.dict(os.environ, {'LOCAL_CLAUDE_HELPER_MODEL': ''}):
            helper = models.ClaudeCodeModel('opus').helper()
        self.assertIsInstance(helper, models.ClaudeCodeModel)
        self.assertEqual(helper.model, 'sonnet')
        with patch.dict(os.environ, {'LOCAL_CLAUDE_HELPER_MODEL': 'haiku'}):
            self.assertEqual(models.ClaudeCodeModel('opus').helper().model, 'haiku')

    def test_orchestrator_gives_helpers_the_faster_model(self):
        with patch.dict(os.environ, {'GEMINI_API_KEY': os.getenv('GEMINI_API_KEY') or 'k', 'GEMINI_MODEL': os.getenv('GEMINI_MODEL') or 'm'}):
            import orchestrator as O
        seen = []
        main = models.ClaudeCodeModel('opus')
        with patch.object(O.agent_defs, 'run_agent', lambda agent, instruction, model, *a, **k: seen.append(model.model) or {'finished': True, 'reply': '완료'}):
            O.run_subagent(next(iter(O.AGENTS)), '찾기', model=main)
        self.assertEqual(seen, ['sonnet'])

    def test_web_search_does_not_wait_long_on_limits(self):
        seen = {}

        def transport(url, key, body, **kw):
            seen.update(kw)
            return {'candidates': [{'content': {'parts': [{'text': '결과'}]}}]}
        models.GeminiModel('k', 'm', transport).web_search('대구 축제')
        self.assertLessEqual(seen.get('tries', 4), 2)
        self.assertLessEqual(seen.get('budget', 150), 30)


if __name__ == '__main__':
    unittest.main()
