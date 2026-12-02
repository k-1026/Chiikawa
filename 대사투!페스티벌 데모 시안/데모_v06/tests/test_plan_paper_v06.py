"""최종 기획안의 A4 미리보기: PDF 와 같은 본문·모양을 화면에 보낸다."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'tools'))
import plan_export_v06 as X
from plan_schema_v06 import plan_model
from package_vercel import PUBLIC_FILES


class Paper(unittest.TestCase):
    def test_same_body_and_style_as_the_pdf(self):
        model = plan_model({'festival_name': '<script>x</script> 축제', 'narr': {}})
        paper = X.paper(model)
        self.assertEqual(paper['body'], X.model_to_html(model, full=False))
        self.assertEqual(paper['cls'], 'form d0')
        self.assertNotIn('<script>', paper['body'])
        self.assertIn('.doc{', paper['css'])
        self.assertNotIn('\nbody{', paper['css'])
        self.assertIn('목차', paper['body'])

    def test_screen_file_is_served_and_deployed(self):
        html = (ROOT / 'index_v06.html').read_text(encoding='utf-8')
        self.assertIn('plan_paper_v06.js', PUBLIC_FILES)
        self.assertLess(html.index('plan_paper_v06.js'), html.index('app_v06.js'))
        self.assertIn("'/plan_paper_v06.js'", (ROOT / 'backend/server_v06.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
