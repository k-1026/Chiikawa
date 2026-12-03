"""SNS 업로드 화면 시험. 서버·SNS 는 부르지 않는다."""
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'tools'))
from package_vercel import PUBLIC_FILES

SNS_ENV = ('SNS_TOKEN_KEY', 'GOOGLE_OAUTH_CLIENT_ID', 'GOOGLE_OAUTH_CLIENT_SECRET', 'IG_APP_ID', 'IG_APP_SECRET')


def read(path):
    return path.read_text(encoding='utf-8')


class Upload(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'node 가 없으면 화면 동작 시험은 건너뛴다')
    def test_browser_upload_flow(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'upload_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_browser_side_google_upload_is_gone(self):
        files = [ROOT / n for n in ('upload_v06.js', 'app_v06.js', 'index_v06.html', 'backend/server_v06.py', '.env.example')]
        for path in files + [REPO / 'render.yaml']:
            text = read(path)
            for gone in ('accounts.google.com/gsi', 'GOOGLE_CLIENT_ID', 'google_client_id', 'googleapis.com/upload'):
                self.assertNotIn(gone, text, path.name + ' ' + gone)

    def test_page_ships_the_script_and_the_policy_allows_only_what_it_needs(self):
        self.assertIn('upload_v06.js', PUBLIC_FILES)
        html = read(ROOT / 'index_v06.html')
        self.assertLess(html.index('upload_v06.js'), html.index('app_v06.js'))
        server = read(ROOT / 'backend' / 'server_v06.py')
        self.assertIn("'/upload_v06.js'", server)
        policy = re.search(r"'Content-Security-Policy',\"([^\"]+)\"", server)[1]
        rules = {part.split()[0]: part.split()[1:] for part in policy.split(';')}
        self.assertIn('blob:', rules['img-src'])
        self.assertIn('blob:', rules['media-src'])
        self.assertEqual(rules['script-src'], ["'self'", "'unsafe-inline'"])
        self.assertEqual(rules['connect-src'], ["'self'"])
        self.assertNotIn('accounts.google.com', policy)
        self.assertNotIn('www.googleapis.com', policy)

    def test_server_keeps_both_the_marketing_and_the_publishing_settings(self):
        server = read(ROOT / 'backend' / 'server_v06.py')
        policy = re.search(r"'Content-Security-Policy',\"([^\"]+)\"", server)[1]
        rules = {part.split()[0]: part.split()[1:] for part in policy.split(';')}
        self.assertIn('https:', rules['media-src'])   # 완성한 마스코트 영상 미리보기
        cleaned = re.search(r'for key in \(([^)]*)\):', server)[1]
        for name in SNS_ENV + ('HF_API_KEY_ID', 'HF_API_KEY_SECRET', 'GEMINI_VIDEO_MODEL', 'PUBLIC_ORIGIN'):
            self.assertIn("'%s'" % name, cleaned)
        self.assertIn("'video':video_connected()", server)
        for name in ('upload_v06.js', 'marketing_v06.js', 'carousel_v06.js'):
            self.assertIn(name, PUBLIC_FILES)
            self.assertIn("'/%s'" % name, server)
            self.assertIn('src="%s"' % name, read(ROOT / 'index_v06.html'))
        for name in ('HF_API_KEY_ID', 'HF_API_KEY_SECRET'):
            self.assertIn(name + '=', read(ROOT / '.env.example').splitlines())
            self.assertRegex(read(REPO / 'render.yaml'), r'- key: %s\n\s+sync: false\n' % name)

    def test_server_settings_list_the_five_sns_variables_without_values(self):
        render = read(REPO / 'render.yaml')
        example = read(ROOT / '.env.example').splitlines()
        for name in SNS_ENV:
            self.assertRegex(render, r'- key: %s\n\s+sync: false\n' % name)
            self.assertIn(name + '=', example)


if __name__ == '__main__':
    unittest.main()
