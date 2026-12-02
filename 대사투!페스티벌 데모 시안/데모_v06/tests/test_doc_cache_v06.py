"""만든 문서를 저장해 다시 쓰는 기능."""
import os, shutil, subprocess, sys, threading, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend')); sys.path.insert(0, str(ROOT / 'tools'))
from doc_cache_v06 import DocCache, doc_key


class Keys(unittest.TestCase):
    def test_same_content_same_key_and_any_change_differs(self):
        a = {'title': '기획안', 'sections': [{'h': '1', 'blocks': []}]}
        self.assertEqual(doc_key(a, 'pdf'), doc_key(dict(reversed(list(a.items()))), 'pdf'))
        self.assertNotEqual(doc_key(a, 'pdf'), doc_key(a, 'docx'))
        self.assertNotEqual(doc_key(a, 'pdf'), doc_key(dict(a, title='다른 기획안'), 'pdf'))
        self.assertRegex(doc_key(a, 'pdf'), r'^[0-9a-f]{64}$')


class Cache(unittest.TestCase):
    def test_second_request_does_not_convert_again(self):
        c, made = DocCache(100), []
        for _ in range(2):
            self.assertEqual(c.get_or_make('k', 'pdf', lambda: made.append(1) or b'PDF'), b'PDF')
        self.assertEqual(len(made), 1)

    def test_simultaneous_requests_convert_once(self):
        c, made, out = DocCache(100), [], []
        def make():
            made.append(1); time.sleep(0.05); return b'PDF'
        threads = [threading.Thread(target=lambda: out.append(c.get_or_make('k', 'pdf', make))) for _ in range(4)]
        [t.start() for t in threads]; [t.join() for t in threads]
        self.assertEqual((len(made), out), (1, [b'PDF'] * 4))

    def test_size_limit_drops_the_oldest_and_failures_are_not_kept(self):
        c = DocCache(10)
        c.get_or_make('a', 'pdf', lambda: b'123456'); c.get_or_make('b', 'pdf', lambda: b'123456')
        self.assertEqual((c.get('a'), c.get('b')), (None, b'123456'))
        with self.assertRaises(RuntimeError):
            c.get_or_make('x', 'pdf', lambda: (_ for _ in ()).throw(RuntimeError()))
        self.assertIsNone(c.get('x'))


class Wiring(unittest.TestCase):
    def test_script_is_served_and_packaged(self):
        from package_vercel import PUBLIC_FILES
        self.assertIn('docs_v06.js', PUBLIC_FILES)
        self.assertIn('mywork_v06.js', PUBLIC_FILES)
        self.assertIn('myplans_v06.js', PUBLIC_FILES)
        html = (ROOT / 'index_v06.html').read_text(encoding='utf-8')
        self.assertLess(html.index('docs_v06.js'), html.index('app_v06.js'))
        self.assertIn("'/docs_v06.js'", (ROOT / 'backend/server_v06.py').read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('node'), 'node 가 필요합니다')
    def test_browser_store_flow(self):
        r = subprocess.run(['node', str(ROOT / 'tests/doc_store_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
