"""축제 기획 4단계의 진행 상태 저장 시험."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from auth_v06 import Store


class Flow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        self.base = {'messages': [], 'conditions': {}, 'plan': None, 'goods': []}

    def saved(self, flow):
        self.store.save_workspace(1, dict(self.base, flow=flow))
        return self.store.workspace(1)['flow']

    def test_progress_is_kept_and_cleaned(self):
        self.assertEqual(self.saved({'step': 3, 'no_goods': True, 'final': False, 'extra': 'x'}),
                         {'step': 3, 'template': 'base', 'no_goods': True, 'final': False})
        self.assertEqual(self.saved({'step': 99, 'no_goods': 'yes', 'final': 1}),
                         {'step': 4, 'template': 'base', 'no_goods': False, 'final': False})

    def test_missing_or_broken_progress_is_empty(self):
        for bad in [None, {}, {'step': 'two'}, 'x', []]:
            self.assertIsNone(self.saved(bad), bad)


if __name__ == '__main__':
    unittest.main()
