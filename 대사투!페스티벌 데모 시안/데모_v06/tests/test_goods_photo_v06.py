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



class QuickDraftTests(unittest.TestCase):
    """시뮬레이션: GPT 실물 시안을 그리는 동안 Cloudflare 빠른 시안을 먼저 보여 주고, GPT 그림이 오면 같은 자리를 바꾼다."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / 'db.sqlite3')
        self.quick_calls = []

    def quick(self, fail=False):
        def draw(store, item, concept, chars, year, prompt, variant, used, taken):
            self.quick_calls.append((item, tuple(chars), variant))
            if fail:
                raise G.GoodsError('Cloudflare 실패')
            return 'QUICK%d' % variant, chars[0] if len(chars) == 1 else 'both', {}, False
        return draw

    def run_create(self, painter, quick=True, on_done=None, draw=None):
        with patch.object(G, '_shrink', lambda b64: b64), patch.object(G, '_quick_design', draw or self.quick()):
            return G.create(self.store, 1, 'keyring', '사투리', 2, 'both', 2027, 'auto', image=painter, on_done=on_done, quick=quick)

    def images(self):
        with self.store.db() as db:
            return {r['id']: r['image'] for r in db.execute('SELECT id, image FROM goods_designs')}

    def test_quick_draft_first_then_gpt_photo_takes_its_place(self):
        import threading
        gate, seen = threading.Event(), []

        class Waiting(Photo):
            def photo(self, prompt, refs):
                gate.wait(2)                     # GPT 는 빠른 시안 두 장이 보인 뒤에 끝난다
                return super().photo(prompt, refs)

        def done(designs, step=0):
            seen.append(([d['id'] for d in designs], [d.get('quick') for d in designs], step, dict(self.images())))
            if len(designs) == 2 and all(d.get('quick') for d in designs):
                gate.set()
        out = self.run_create(Waiting(), on_done=done)
        quick_seen = [s for s in seen if s[1] and all(s[1])]
        self.assertTrue(quick_seen)                                         # 빠른 시안이 먼저 보였다
        self.assertTrue(all(img.startswith('QUICK') for img in quick_seen[-1][3].values()))
        self.assertEqual(sorted(quick_seen[-1][0]), sorted(d['id'] for d in out))   # 같은 자리(같은 id)를 바꾼다
        self.assertEqual(set(self.images().values()), {JPEG_B64})             # 끝나면 모두 GPT 그림
        self.assertEqual([d['quick'] for d in G.list_designs(self.store, 1)], [False, False])
        steps = [s[2] for s in seen]
        self.assertEqual(steps, sorted(steps)); self.assertEqual(len(set(steps)), len(steps))   # 바뀔 때마다 화면이 다시 읽도록 번호가 오른다

    def test_gpt_failure_keeps_quick_draft(self):
        class Broken(Photo):
            def photo(self, prompt, refs):
                raise G.GoodsError('GPT 한도')
        out = self.run_create(Broken())
        self.assertEqual(len(out), 2)
        self.assertTrue(all(d['quick'] for d in out))
        self.assertTrue(all(d.get('gpt_error') == 'GPT 한도' for d in out))   # 왜 GPT 그림이 없는지 화면에 알린다
        self.assertEqual([d['quick'] for d in G.list_designs(self.store, 1)], [True, True])

    def test_both_failing_still_reports_the_gpt_error(self):
        class Broken(Photo):
            def photo(self, prompt, refs):
                raise G.GoodsError('GPT 한도')
        with self.assertRaises(G.GoodsError):
            self.run_create(Broken(), draw=self.quick(fail=True))

    def test_quick_draft_arriving_after_gpt_is_dropped(self):
        import threading
        gpt_done = threading.Event()

        class Fast(Photo):
            def photo(self, prompt, refs):
                out = super().photo(prompt, refs)
                return out

        def late(store, item, concept, chars, year, prompt, variant, used, taken):
            gpt_done.wait(0.3)
            return 'QUICK', 'both', {}, False
        out = self.run_create(Fast(), draw=late)
        self.assertEqual(len(self.images()), 2)
        self.assertEqual(set(self.images().values()), {JPEG_B64})
        self.assertFalse(any(d['quick'] for d in out))

    def test_quick_uses_same_characters_as_each_gpt_design(self):
        with patch.object(G, '_shrink', lambda b64: b64), patch.object(G, '_quick_design', self.quick()):
            G.create(self.store, 1, 'magnet', '사투리', 2, 'both', 2027, 'auto', image=Photo(), quick=True)
        self.assertEqual(sorted(c[1] for c in self.quick_calls), [('daekimi',), ('oejimong',)])

    def test_without_quick_nothing_changes(self):
        self.run_create(Photo(), quick=False)
        self.assertEqual(self.quick_calls, [])

class ProgressTests(unittest.TestCase):
    """먼저 끝난 시안부터 보여 주기, 한 장만 다시 만들기."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / 'db.sqlite3')

    def test_each_finished_design_is_reported_right_away(self):
        import threading, time
        gate = threading.Event()
        seen = []

        class Uneven(Photo):
            def photo(self, prompt, refs):
                if '첫 번째' in prompt:
                    gate.wait(2)          # 첫 시안이 더 늦게 끝난다
                return super().photo(prompt, refs)

        def done(designs):
            seen.append([d['id'] for d in designs])
            gate.set()
        with patch.object(G, '_shrink', lambda b64: b64):
            out = G.create(self.store, 1, 'keyring', '사투리', 2, 'both', 2027, 'auto', image=Uneven(), on_done=done)
        self.assertEqual([len(x) for x in seen], [1, 2])          # 한 장씩 끝날 때마다 알린다
        self.assertEqual(sorted(seen[-1]), sorted(d['id'] for d in out))   # 결과 목록은 시안 순서, 알림은 끝난 순서
        self.assertEqual(seen[0][0], out[1]['id'])               # 먼저 끝난 두 번째 시안이 먼저 보인다

    def test_photo_designs_are_marked_in_list(self):
        with patch.object(G, '_shrink', lambda b64: b64):
            G.create(self.store, 1, 'keyring', '사투리', 1, 'both', 2027, 'auto', image=Photo())
        self.assertEqual([d['photo'] for d in G.list_designs(self.store, 1)], [True])

    def test_redo_replaces_only_that_design(self):
        painter = Photo()
        with patch.object(G, '_shrink', lambda b64: b64):
            first = G.create(self.store, 1, 'magnet', '사투리', 2, 'both', 2027, 'auto', image=painter, pose_request='윙크')
            new = G.redo(self.store, 1, first[1]['id'], painter)
        ids = [d['id'] for d in G.list_designs(self.store, 1)]
        self.assertNotIn(first[1]['id'], ids)
        self.assertIn(first[0]['id'], ids)
        self.assertIn(new['id'], ids)
        prompt, refs = painter.calls[-1]
        self.assertEqual(refs, painter.calls[1][1])               # 같은 캐릭터(외지몽)
        self.assertIn('윙크', prompt)
        self.assertIn('다른 구도', prompt)
        with self.store.db() as db:
            row = db.execute('SELECT who FROM goods_designs WHERE id=?', (new['id'],)).fetchone()
        self.assertEqual(row['who'], 'oejimong')

    def test_redo_refuses_other_users_or_old_style_designs(self):
        with patch.object(G, '_shrink', lambda b64: b64):
            mine = G.create(self.store, 1, 'keyring', '사투리', 1, 'both', 2027, 'auto', image=Photo())
        with self.assertRaises(G.GoodsError):
            G.redo(self.store, 2, mine[0]['id'], Photo())
        with self.store.db() as db:
            db.execute("INSERT INTO goods_designs(id,user_id,item,concept,prompt,image,created_at,who,pose) VALUES('old',1,'keyring','x','bg prompt','img',1,'both','daekimi_01')")
        with self.assertRaises(G.GoodsError):
            G.redo(self.store, 1, 'old', Photo())


class JobProgressTests(unittest.TestCase):
    def test_running_job_shows_reported_progress(self):
        import threading
        import jobs_v06 as J
        jobs, release, reported = J.Jobs(), threading.Event(), threading.Event()

        def work():
            J.report({'done': 1, 'total': 2})
            reported.set()
            release.wait(2)
            return {'ok': True}
        job = jobs.start(7, work)
        self.assertTrue(reported.wait(2))
        self.assertEqual(jobs.get(7, job), {'state': 'running', 'progress': {'done': 1, 'total': 2}})
        release.set()
        for _ in range(100):
            if jobs.get(7, job)['state'] == 'done':
                break
            import time; time.sleep(0.02)
        self.assertEqual(jobs.get(7, job)['result'], {'ok': True})
        J.report({'x': 1})   # 작업 밖에서는 아무 일도 하지 않는다


class ServerWrapTests(unittest.TestCase):
    """서버는 사용 횟수를 세려고 그림 함수를 감싼다. 감싸도 실물 시안 모드가 살아 있어야 한다(전에는 사라졌다)."""

    def test_wrapper_keeps_photo_mode_and_counts_once(self):
        import server_v06 as S
        used = []
        painter = Photo()
        wrapped = S.count_once(painter, lambda: used.append(1))
        self.assertIs(getattr(wrapped, 'makes_photos', False), True)
        self.assertEqual(wrapped.photo('a', ['r']), JPEG_B64)
        self.assertEqual(wrapped.photo('b', ['r']), JPEG_B64)
        self.assertEqual(used, [1])                      # 시안 여러 장이어도 한 번만 센다
        plain = S.count_once(lambda prompt: 'bg:' + prompt, lambda: used.append(2))
        self.assertFalse(getattr(plain, 'makes_photos', False))
        self.assertEqual(plain('x'), 'bg:x')
        self.assertEqual(used, [1, 2])


class CountRaceTests(unittest.TestCase):
    def test_two_designs_drawn_at_once_count_once(self):
        """2장을 동시에 그려도 하루 사용 횟수는 한 번만 깎인다(실제 시험에서 두 번 깎였다)."""
        import threading, time
        import server_v06 as S
        used = []

        def slow_consume():
            time.sleep(0.2)
            used.append(1)
        wrapped = S.count_once(Photo(), slow_consume)
        threads = [threading.Thread(target=wrapped.photo, args=('p%d' % i, ['r'])) for i in range(2)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(used, [1])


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
