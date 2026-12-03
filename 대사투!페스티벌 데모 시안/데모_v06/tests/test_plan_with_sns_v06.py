"""기획안 AI 가 도는 동안 SNS 마케팅 영상을 함께 만드는 경우.
기획안이 몇 분 동안 잡는 잠금(user_lock) 때문에 영상이 기다리면 안 되고,
기획안이 옛 자료로 저장해도 그사이 만든 영상 기록이 지워지면 안 된다."""
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'ai_v06'))
sys.path.insert(0, str(ROOT / 'tests'))
import marketing_v06 as M
import server_v06 as S
from auth_v06 import Store
from test_marketing_v06 import LINK, Studio, Watch


class PlanWithSns(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        self.user = self.store.user(self.store.provision_manager('동시작업담당', 'Parallel-private-2026!')['id'])
        self.uid = self.user['id']

    def tearDown(self):
        self.tmp.cleanup()

    def make_video(self):
        return M.prepare(self.store, self.user, {'link': LINK, 'character': 'both'}, self.store.marketing_lock(self.uid), watch=Watch(), studio=Studio())['id']

    def test_video_does_not_wait_for_plan(self):
        """기획안 AI 가 작업 잠금을 잡고 있어도 영상 작업은 바로 저장된다."""
        planning, done = threading.Event(), threading.Event()

        def plan():
            with S.user_lock(self.uid):   # 기획안 AI 가 도는 동안
                planning.set()
                done.wait(5)

        t = threading.Thread(target=plan)
        t.start()
        planning.wait(5)
        started = time.time()
        job = self.make_video()
        took = time.time() - started
        done.set()
        t.join()
        self.assertLess(took, 2)
        self.assertEqual([j['id'] for j in M.stored(self.store.workspace(self.uid))['jobs']], [job])

    def test_plan_save_keeps_videos_made_meanwhile(self):
        """기획안은 시작할 때 읽은 자료로 저장하지만, 그사이 만든 영상 기록은 남는다."""
        old = self.store.workspace(self.uid)          # 기획안 AI 가 시작할 때 읽은 자료
        job = self.make_video()                        # 그동안 SNS 영상을 만든다
        old['messages'] = [{'role': 'assistant', 'content': '새 기획안'}]
        self.store.save_workspace(self.uid, old)       # 기획안 저장
        w = self.store.workspace(self.uid)
        self.assertEqual(w['messages'][0]['content'], '새 기획안')
        self.assertEqual([j['id'] for j in M.stored(w)['jobs']], [job])

    def test_only_marketing_changes_marketing(self):
        job = self.make_video()
        w = self.store.workspace(self.uid)
        w['marketing'] = {'jobs': []}                  # 다른 곳에서 마케팅 결과를 지우려 해도
        self.store.save_workspace(self.uid, w)
        self.assertEqual([j['id'] for j in M.stored(self.store.workspace(self.uid))['jobs']], [job])


if __name__ == '__main__':
    unittest.main()
