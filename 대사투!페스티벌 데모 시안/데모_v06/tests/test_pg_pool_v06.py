"""Supabase 연결은 모든 서버(Render·시뮬·팀원 컴퓨터)가 합쳐 15개까지라, 컴퓨터에서 켠 서버는 적게 쓰고 쉬는 연결은 빨리 돌려준다."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import pg_store_v06 as PG


class PoolSizeTests(unittest.TestCase):
    def test_render_server_keeps_more_connections_than_a_computer(self):
        self.assertEqual(PG.pool_size({'RENDER': 'true'}), 6)
        self.assertEqual(PG.pool_size({}), 2)

    def test_pool_size_can_be_set_but_stays_within_limits(self):
        self.assertEqual(PG.pool_size({'PG_POOL_MAX': '4'}), 4)
        self.assertEqual(PG.pool_size({'PG_POOL_MAX': '99'}), 8)
        self.assertEqual(PG.pool_size({'PG_POOL_MAX': 'x', 'RENDER': 'true'}), 6)


if __name__ == '__main__':
    unittest.main()
