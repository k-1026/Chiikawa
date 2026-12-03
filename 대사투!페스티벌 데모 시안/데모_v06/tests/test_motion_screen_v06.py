"""motion_v06.js 화면 동작 시험(node)을 전체 테스트에 넣는다."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MotionScreenTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_motion_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'motion_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_sns_marketing_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'mkt_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_left_menu_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'nav_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_my_work_screen(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'mywork_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_my_plans_years_and_search(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'myplans_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_goods_photo_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'goods_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_wait_box_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'wait_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_video_maker_screen(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'dreamina_free_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_phone_is_blocked(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'device_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        html = (ROOT / 'index_v06.html').read_text(encoding='utf-8')
        self.assertLess(html.index('device_v06.js'), html.index('app_v06.js'))
        self.assertIn("'/device_v06.js'", (ROOT / 'backend' / 'server_v06.py').read_text(encoding='utf-8'))
        self.assertIn("'device_v06.js'", (ROOT / 'tools' / 'package_vercel.py').read_text(encoding='utf-8'))
        boot = next(line for line in (ROOT / 'app_v06.js').read_text(encoding='utf-8').splitlines() if line.startswith('(async()=>{'))
        self.assertTrue(boot.startswith('(async()=>{if(isPhone()){phoneScreen();return}'), '서버를 부르기 전에 휴대폰이면 멈춘다')

    def test_opinion_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'opinion_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_opinion_is_wired_served_and_packaged(self):
        html = (ROOT / 'index_v06.html').read_text(encoding='utf-8')
        self.assertLess(html.index('opinion_v06.js'), html.index('app_v06.js'))
        self.assertIn("'/opinion_v06.js'", (ROOT / 'backend' / 'server_v06.py').read_text(encoding='utf-8'))
        self.assertIn("'opinion_v06.js'", (ROOT / 'tools' / 'package_vercel.py').read_text(encoding='utf-8'))
        app = (ROOT / 'app_v06.js').read_text(encoding='utf-8')
        shell = next(line for line in app.splitlines() if line.startswith('function shell()'))
        self.assertLess(shell.index('opinionButton()'), shell.index("button('로그아웃'"), '로그아웃 바로 옆(앞)에 있어야 해요')
        admin = next(line for line in app.splitlines() if line.startswith('function admin()'))
        self.assertIn("feedback:'받은 의견'", admin)
        self.assertIn('opinionAdmin(content)', app)
        self.assertIn("feedback_status:'의견 상태 변경'", app)

    def test_script_is_served_and_packaged(self):
        html = (ROOT / 'index_v06.html').read_text(encoding='utf-8')
        self.assertLess(html.index('marketing_v06.js'), html.index('motion_v06.js'))
        self.assertLess(html.index('motion_v06.js'), html.index('app_v06.js'))
        self.assertIn("'/motion_v06.js'", (ROOT / 'backend' / 'server_v06.py').read_text(encoding='utf-8'))
        self.assertIn("'motion_v06.js'", (ROOT / 'tools' / 'package_vercel.py').read_text(encoding='utf-8'))
        self.assertIn('motionSection', (ROOT / 'marketing_v06.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
