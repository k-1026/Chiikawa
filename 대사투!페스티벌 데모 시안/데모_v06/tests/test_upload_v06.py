"""YouTube 업로드 버튼 시험. 실제 Google·YouTube 는 부르지 않는다."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'tools'))
import server_v06
from package_vercel import PUBLIC_FILES


class Upload(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_browser_upload_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'upload_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_only_a_well_formed_client_id_is_shown_to_the_browser(self):
        good = '123456789012-abc123def.apps.googleusercontent.com'
        self.assertEqual(server_v06.google_client_id({'GOOGLE_CLIENT_ID': good}), good)
        for bad in ['', 'GOCSPX-secretvalue123', 'abc', good + '/x', good + ' extra']:
            self.assertEqual(server_v06.google_client_id({'GOOGLE_CLIENT_ID': bad}), '', bad)
        self.assertEqual(server_v06.google_client_id({}), '')

    def test_page_ships_the_script_before_the_app_and_allows_google(self):
        self.assertIn('upload_v06.js', PUBLIC_FILES)
        html = (ROOT / 'index_v06.html').read_text(encoding='utf-8')
        self.assertLess(html.index('upload_v06.js'), html.index('app_v06.js'))
        server = (ROOT / 'backend' / 'server_v06.py').read_text(encoding='utf-8')
        self.assertIn("'/upload_v06.js'", server)
        for source in ['https://accounts.google.com/gsi/client', "connect-src 'self' https://www.googleapis.com https://accounts.google.com/gsi/", "media-src 'self' data: blob:"]:
            self.assertIn(source, server)


if __name__ == '__main__':
    unittest.main()
