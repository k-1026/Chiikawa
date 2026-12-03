"""우리 기관 양식: 목차 읽기 → 장 짝짓기 → 작업 저장 → 문서 모양. AI 는 부르지 않는다."""
import base64
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
import agency_form_v06 as AF
import narrative_v06 as N
import plan_form_v06 as F
from auth_v06 import Store
from plan_schema_v06 import normalize_plan, plan_model

SAMPLE = ROOT / 'assets_v06' / '예시_기관양식_가상구.docx'
TEXT = '''2027년 시험시 축제 계획서
1. 사업 개요
가. 사업명
2. 추진 배경
3. 세부 프로그램
4. 시민 참여 방안
※ 시민이 함께하는 방안을 작성
5. 예산 계획
'''


def upload(name, raw):
    return AF.from_upload({'name': name, 'data': base64.b64encode(raw).decode()})


class Parse(unittest.TestCase):
    def test_sample_form_is_read_in_order_and_mapped(self):
        form = upload(SAMPLE.name, SAMPLE.read_bytes())
        self.assertEqual(form['name'], '2027년 가상구 지역축제 사업계획서')
        self.assertEqual([s['title'][:2] for s in form['sections']], ['Ⅰ.', 'Ⅱ.', 'Ⅲ.', 'Ⅳ.', 'Ⅴ.', 'Ⅵ.', 'Ⅶ.', 'Ⅷ.'])
        by = {s['title']: s for s in form['sections']}
        self.assertEqual(by['Ⅰ. 사업 개요']['keys'], ['overview', 'outline'])
        self.assertEqual(by['Ⅵ. 소요 예산']['keys'], ['budget'])
        self.assertEqual((by['Ⅶ. 지역 상생 방안']['keys'], by['Ⅶ. 지역 상생 방안']['custom']), ([], 'x1'))
        self.assertEqual(by['Ⅶ. 지역 상생 방안']['items'], ['지역 상권 연계', '주민 참여 방안'])
        keys = [k for s in form['sections'] for k in s['keys']] + form['left']
        self.assertEqual(sorted(keys), sorted(AF.KEYS))   # 모든 장은 한 번씩만 어딘가에 들어간다

    def test_numbered_text_form_and_custom_guide(self):
        form = upload('form.txt', TEXT.encode())
        self.assertEqual([s['title'] for s in form['sections']], ['1. 사업 개요', '2. 추진 배경', '3. 세부 프로그램', '4. 시민 참여 방안', '5. 예산 계획'])
        guide = AF.custom_guides(form)
        self.assertEqual(list(guide), ['x1'])
        self.assertIn('시민이 함께하는 방안', guide['x1'][1])

    def test_bad_files_are_refused(self):
        for name, raw in [('a.hwp', b'x'), ('a.txt', '목차 없음\n그냥 글'.encode()), ('a.pdf', b'not pdf'), ('a.txt', b'')]:
            with self.assertRaises(AF.FormError, msg=name):
                upload(name, raw)


class ChatBrief(unittest.TestCase):
    """기획봇 대화에 넣는 기관 양식 목차 안내."""
    def test_brief_lists_sections_in_order_only_when_agency_template(self):
        form = upload(SAMPLE.name, SAMPLE.read_bytes())
        text = AF.brief({'agency_form': form, 'flow': {'template': 'agency'}})
        titles = [s['title'] for s in form['sections']]
        self.assertTrue(text.startswith('우리 기관 양식'))
        self.assertEqual([t for t in titles if t in text], titles)
        self.assertLess(text.index(titles[0]), text.index(titles[-1]))
        self.assertEqual(AF.brief({'agency_form': form, 'flow': {'template': 'base'}}), '')
        self.assertEqual(AF.brief({'flow': {'template': 'agency'}}), '')
        self.assertEqual(AF.brief({'agency_form': {'sections': 'x'}, 'flow': {'template': 'agency'}}), '')


class Document(unittest.TestCase):
    def plan(self):
        form = upload(SAMPLE.name, SAMPLE.read_bytes())
        return normalize_plan({'festival_name': '시험 축제', 'form': form, 'narr': {'x1': '□ 지역 상권 연계\n○ 상점 쿠폰', 'budget': '□ 예산', 'zz': '버림'}})

    def test_plan_keeps_form_and_custom_text_only(self):
        plan = self.plan()
        self.assertEqual(plan['narr'], {'x1': '□ 지역 상권 연계\n○ 상점 쿠폰', 'budget': '□ 예산'})
        self.assertEqual(len(plan['form']['sections']), 8)
        self.assertNotIn('form', normalize_plan({'form': {'sections': 'x'}}))

    def test_document_follows_the_form_order_and_titles(self):
        model = plan_model(self.plan())
        heads = [s['h'] for s in model['sections']]
        self.assertEqual(heads[:2], ['', '목차'])
        self.assertEqual(heads[2:10], [s['title'] for s in self.plan()['form']['sections']])
        self.assertEqual(heads[10], '붙임. 참고 내용')
        self.assertEqual(model['title'], '2027년 가상구 지역축제 사업계획서')
        x1 = model['sections'][2 + 6]
        self.assertEqual(x1['blocks'][0], {'t': 'h3', 'text': '□ 지역 상권 연계'})
        self.assertNotIn('12. 신청 단체 · 확약', heads)

    def test_without_form_the_base_form_is_used(self):
        model = plan_model(normalize_plan({'festival_name': '시험 축제'}))
        self.assertIn('12. 신청 단체 · 확약', [s['h'] for s in model['sections']])


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        self.uid = self.store.provision_manager('양식담당', 'Agency-form-private-2026!')['id']
        self.form = upload(SAMPLE.name, SAMPLE.read_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, **w):
        return self.store.save_workspace(self.uid, dict({'messages': [], 'conditions': {}, 'plan': {'festival_name': 'a'}, 'goods': []}, **w))

    def test_agency_template_attaches_the_form_to_the_plan(self):
        out = self.save(agency_form=self.form, flow={'step': 2, 'template': 'agency'})
        self.assertEqual(out['flow']['template'], 'agency')
        self.assertEqual(out['plan']['form']['sections'][0]['title'], 'Ⅰ. 사업 개요')
        # 다시 기본 양식을 고르면 기획안에서 양식을 뗀다(고른 양식은 남겨 둔다)
        out = self.save(agency_form=self.form, flow={'step': 2, 'template': 'base'}, plan=out['plan'])
        self.assertEqual(out['flow']['template'], 'base')
        self.assertNotIn('form', out['plan'])
        self.assertTrue(out['agency_form'])

    def test_agency_without_a_form_stays_base(self):
        out = self.save(flow={'step': 2, 'template': 'agency'})
        self.assertEqual(out['flow']['template'], 'base')

    def test_opening_a_saved_agency_plan_brings_the_form_back(self):
        plan = normalize_plan({'festival_name': 'a', 'form': self.form})
        out = self.save(plan=plan)
        self.assertEqual(out['agency_form']['name'], self.form['name'])
        self.assertIn('form', out['plan'])


class Narrative(unittest.TestCase):
    def test_custom_chapter_is_written_with_its_own_title_and_guide(self):
        asked = []

        def call(prompt, system):
            asked.append(prompt)
            return '{"x1": "%s"}' % ('□ 지역 상권 연계 ' * 200)
        form = upload(SAMPLE.name, SAMPLE.read_bytes())
        out = N.write({'festival_name': 'a'}, {}, [], ['x1'], call=call, custom=AF.custom_guides(form))
        self.assertIn('x1', out)
        self.assertIn('Ⅶ. 지역 상생 방안', asked[0])
        self.assertIn('지역 상권 연계 / 주민 참여 방안', asked[0])


if __name__ == '__main__':
    unittest.main()
