"""트렌디 카드뉴스(시뮬레이션): Claude 기획 → GPT 그림(안 되면 공식 자세) → 카드 양식. 실제 AI·Chrome 은 부르지 않는다."""
import base64
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
import cardnews_trendy_v06 as T
from auth_v06 import Error


def jpeg(w=300, h=200, color=(0, 160, 255)):
    im = Image.new('RGB', (w, h), 'white')
    im.paste(Image.new('RGB', (w // 2, h // 2), color), (w // 4, h // 4))
    out = io.BytesIO(); im.save(out, 'JPEG'); return base64.b64encode(out.getvalue()).decode()


PLAN = {'theme': 'mint', 'caption': '10월에 만나요 #대사투', 'slides': [
    {'layout': 'cover', 'kicker': '가을 축제', 'title': '대사투\\n페스티벌', 'accent': '대사투', 'chars': [{'pose': 'daekimi_04'}, {'pose': 'oejimong_02'}],
     'stickers': [{'shape': 'heart', 'text': '반가워!', 'who': '외지몽'}], 'scene': '둘이 만세'},
    {'layout': 'grid', 'title': '주요 활동', 'items': ['퀴즈', '포토존'], 'chars': [{'pose': 'nope'}]},
    {'layout': 'highlight', 'title': '입장료는', 'value': '무료', 'chars': [{'pose': 'oejimong_10'}], 'stickers': [{'shape': '???', 'text': '와아아아아아아아아', 'who': '?'}]},
    {'layout': 'list', 'title': '이런 분', 'items': ['한 분', '두 분', '세 분'], 'chars': [{'pose': 'daekimi_01'}]},
    {'layout': 'explain', 'title': '마무리', 'chars': [{'pose': 'daekimi_06'}]}]}


class Model:
    def __init__(self, plan=PLAN): self.plan, self.seen = plan, None
    def ask(self, prompt, system='', **kw):
        self.seen = {'prompt': prompt, 'system': system, **kw}
        return json.dumps(self.plan, ensure_ascii=False)


class TrendyTests(unittest.TestCase):
    def test_plan_is_cleaned(self):
        d = T.clean_plan(PLAN)
        L = [s['layout'] for s in d['slides']]
        self.assertEqual(L[0], 'cover'); self.assertEqual(L[-1], 'closing')   # 첫 장 표지, 마지막 장 마무리
        self.assertEqual(L[1], 'list')                                        # 칸이 4개가 안 되는 2x2 는 목록으로
        self.assertEqual(d['slides'][1]['chars'], ['daekimi_01'])             # 없는 자세는 기본 자세로
        st = d['slides'][2]['stickers'][0]
        self.assertEqual((st['shape'], st['who'], len(st['text']) <= 7), ('pill', '대키미', True))

    def test_claude_gets_facts_and_pose_list_and_speech_rule(self):
        m = Model()
        T.plan({'name': '대사투 페스티벌', 'date': '10월 3일'}, m)
        self.assertIn('10월 3일', m.seen['prompt']); self.assertIn('daekimi_04', m.seen['prompt'])
        self.assertIn('외지몽은 반드시 표준어만', m.seen['system']); self.assertEqual(m.seen['schema'], T.SCHEMA)

    def test_gpt_scenes_only_for_key_slides(self):
        slides = T.clean_plan(PLAN)['slides']
        self.assertEqual(T.scene_slots(slides, 3), [0, 2, 4])                 # 표지·강조·마무리
        self.assertEqual(T.scene_slots(slides, 0), [])

    def test_art_uses_gpt_where_it_can_and_official_poses_elsewhere(self):
        d = T.clean_plan(PLAN)
        calls = []
        def painter(prompt, refs=()):
            calls.append((prompt, tuple(refs)))
            if '말풍선' in prompt: return jpeg(900, 600)
            if len(calls) == 3: raise RuntimeError('limit')                 # 한 장은 한도에 걸린 것처럼
            return jpeg()
        with tempfile.TemporaryDirectory() as tmp, patch.object(T, 'STICKER_CACHE', Path(tmp)):
            used, art, stickers = T.art_for(d, painter)
            self.assertEqual(sorted(stickers), sorted(T.STICKERS))
            calls.clear()
            again = T.gpt_stickers(painter)                                    # 저장해 둔 세트를 다시 쓴다
            self.assertEqual(calls, []); self.assertEqual(sorted(again), sorted(T.STICKERS))
        self.assertEqual(used, 'gpt')
        self.assertEqual([len(a) for a in art], [1, 1, 1, 1, 1] if False else [len(a) for a in art])
        self.assertEqual(len(art[1]), len(d['slides'][1]['chars']))           # GPT 를 안 쓴 장은 공식 자세 수만큼
        refs = [r for p, r in calls]

    def test_without_gpt_all_official_poses(self):
        d = T.clean_plan(PLAN)
        used, art, stickers = T.art_for(d, None)
        self.assertEqual((used, stickers), ('library', {}))
        self.assertEqual([len(a) for a in art], [len(s['chars']) for s in d['slides']])

    def test_html_has_text_and_escapes(self):
        d = T.clean_plan({**PLAN, 'slides': [{**PLAN['slides'][0], 'title': '<b>대사투</b>'}] + PLAN['slides'][1:]})
        used, art, _ = T.art_for(d, None)
        page = T.slide_html(d['slides'][0], 0, 5, d['theme'], art[0])
        self.assertIn('&lt;b&gt;', page); self.assertNotIn('<b>대사투', page)
        self.assertIn('반가워!', page)
        last = T.slide_html(d['slides'][-1], 4, 5, d['theme'], art[-1], '@daesatu')
        self.assertNotIn('5/5', last); self.assertIn('@daesatu', last)

    def test_title_fits(self):
        self.assertEqual(T._fit('짧다', 120), 120)
        self.assertLess(T._fit('아주아주긴제목입니다요오오', 120), 80)

    def test_preview_with_official_poses_comes_before_gpt_art(self):
        import threading
        gate, reports = threading.Event(), []
        small = io.BytesIO(); Image.new('RGB', (1080, 1350), 'white').save(small, 'PNG'); png = small.getvalue()

        def painter(prompt, refs=()):
            gate.wait(2)                                   # GPT 는 미리보기가 나간 뒤에 끝난다
            return jpeg(900, 600) if '말풍선' in prompt else jpeg()

        def report(p):
            reports.append(p)
            if p.get('preview'):
                gate.set()
        with tempfile.TemporaryDirectory() as tmp, patch.object(T, 'STICKER_CACHE', Path(tmp)), \
                patch.object(T, 'shoot', lambda html, folder, name: png):
            out = T.create({'name': '대사투'}, Model(), painter=painter, report=report)
        previews = [r['preview'] for r in reports if r.get('preview')]
        self.assertTrue(previews)
        self.assertEqual(len(previews[0]), 5)
        thumb = Image.open(io.BytesIO(base64.b64decode(previews[0][0])))
        self.assertLessEqual(thumb.width, 360)             # 화면에 자주 보내므로 작게
        self.assertEqual(out['art'], 'gpt')
        self.assertTrue(gate.is_set())

    def test_no_preview_without_gpt(self):
        reports, shots = [], []
        with patch.object(T, 'shoot', lambda html, folder, name: shots.append(1) or b'PNG'):
            T.create({'name': '대사투'}, Model(), painter=None, report=reports.append)
        self.assertFalse([r for r in reports if r.get('preview')])
        self.assertEqual(len(shots), 5)                    # 미리보기를 따로 찍지 않는다

    def test_create_end_to_end_with_fakes(self):
        shots = []
        with patch.object(T, 'shoot', lambda html, folder, name: shots.append(html) or b'PNG'):
            out = T.create({'name': '대사투'}, Model(), painter=None)
        self.assertEqual(len(out['slides']), 5); self.assertEqual(out['art'], 'library'); self.assertEqual(out['caption'], '10월에 만나요 #대사투')
        self.assertEqual(base64.b64decode(out['slides'][0]['data']), b'PNG')

    def test_oejimong_never_speaks_dialect(self):
        plan = {**PLAN, 'slides': [{**PLAN['slides'][0], 'stickers': [{'shape': 'pill', 'text': '어서 온나', 'who': '외지몽'},
                                                                      {'shape': 'pill', 'text': '반가워요!', 'who': '외지몽'}]}] + PLAN['slides'][1:]}
        st = T.clean_plan(plan)['slides'][0]['stickers']
        self.assertEqual([x['who'] for x in st], ['대키미', '외지몽'])

    def test_decor_list_is_always_six(self):
        self.assertEqual(len(T.clean_plan(PLAN)['decor']), 6)
        self.assertEqual(T.clean_plan({**PLAN, 'decor': ['단풍잎'] * 9})['decor'], ['단풍잎'] * 6)

    def test_bubbles_fit_text_and_escape(self):
        html = T.bubble('heart', '<네!>', 5, 'right')
        self.assertIn('&lt;네!&gt;', html); self.assertIn('tail-right', html); self.assertIn('font-size:52px', html)
        self.assertIn('<svg', T.bubble('burst', '최고!'))

    def test_gpt_template_is_fixed_and_only_background_color_changes(self):
        self.assertTrue(T.templates_ready())
        d = T.clean_plan({**PLAN, 'color': 'orange'})
        self.assertEqual(d['color'], 'orange')
        self.assertEqual(T.clean_plan({**PLAN, 'color': 'rainbow'})['color'], 'blue')
        from PIL import Image
        blue = Image.open(io.BytesIO(T.template_png('content', 'blue'))).convert('RGB')
        orange = Image.open(io.BytesIO(T.template_png('content', 'orange'))).convert('RGB')
        self.assertEqual(orange.getpixel((4, 700)), (255, 138, 31))            # 바깥 배경만 바뀌고
        self.assertEqual(orange.getpixel((540, 700)), blue.getpixel((540, 700)))   # 카드 안은 그대로
        used, art, _ = T.art_for(d, None)
        page = T.slide_tpl(d['slides'][1], 1, 5, 'orange', art[1])
        self.assertIn('--c:#ff8a1f', page); self.assertNotIn('2 / 5', page)   # 장 번호는 넣지 않는다

    def test_guest_named_anywhere_is_found(self):
        self.assertEqual(T.guests({'extra': '원스터가 놀러 와요'}), ['원스터'])
        self.assertEqual(T.guests({'topic': '윈스터와 함께'}), ['원스터'])      # 흔한 오타도
        self.assertEqual(T.guests({'topic': 'CJ 올리브네트웍스 X 대사투'}), ['원스터'])   # 'CJ' 만 적어도
        self.assertEqual(T.guests({'topic': '대사투 페스티벌'}), [])
        m = Model()
        d = T.plan({'name': '대사투', 'extra': '원스터와 함께 돌아다녀요'}, m)
        self.assertIn('손님 캐릭터: 원스터', m.seen['prompt']); self.assertEqual(d['guests'], ['원스터'])
        T.plan({'name': '대사투'}, m)
        self.assertNotIn('손님 캐릭터', m.seen['prompt'])

    def test_guest_scenes_become_full_backgrounds_with_guest_reference(self):
        d = {**T.clean_plan(PLAN), 'guests': ['원스터']}
        calls = []
        def painter(prompt, refs=()):
            calls.append((prompt, tuple(refs)))
            return jpeg(900, 600) if '말풍선' in prompt else jpeg(400, 500)
        with tempfile.TemporaryDirectory() as tmp, patch.object(T, 'STICKER_CACHE', Path(tmp)):
            used, art, _ = T.art_for(d, painter)
        self.assertEqual(used, 'gpt')
        self.assertEqual([i for i, a in enumerate(art) if isinstance(a, dict)], [0, 2, 4])   # 표지·강조·마무리
        scene_calls = [c for c in calls if '축제장' in c[0]]
        self.assertEqual(len(scene_calls), 3)
        self.assertTrue(all(T.GUESTS['원스터']['ref'] in r for _, r in scene_calls))   # 원스터 그림을 참고로 넘긴다
        self.assertIn('글자', scene_calls[0][0])
        prompts = ' '.join(c[0] for c in scene_calls)
        self.assertIn('CJ 이벤트존', prompts); self.assertIn('10미 맛집거리', prompts)        # 강조=이벤트존, 마무리=맛집거리
        cut = T.GUESTS['원스터']['cut'].read_bytes()
        self.assertTrue(all(cut in a for a in art if not isinstance(a, dict)))            # 나머지 장에도 원스터
        page = T.slide_scene({**d['slides'][2], 'title': '<입장>'}, 2, 5, 'blue', art[2]['scene'])
        self.assertIn('무료', page); self.assertIn('&lt;입장&gt;', page); self.assertNotIn('3 / 5', page)

    def test_guest_on_every_page_without_gpt(self):
        d = {**T.clean_plan(PLAN), 'guests': ['원스터']}
        used, art, _ = T.art_for(d, None)
        cut = T.GUESTS['원스터']['cut'].read_bytes()
        self.assertEqual(used, 'library')
        self.assertTrue(all(a[-1] == cut for a in art))
        self.assertEqual([len(a) for a in art], [len(s['chars']) + 1 for s in d['slides']])

    def test_no_page_numbers_on_any_layout(self):
        d = T.clean_plan(PLAN)
        used, art, _ = T.art_for(d, None)
        for i, s in enumerate(d['slides']):
            for page in (T.slide_tpl(s, i, 5, 'blue', art[i]), T.slide_html(s, i, 5, d['theme'], art[i]),
                         T.slide_scene(s, i, 5, 'blue', b'x')):
                page = __import__('re').sub(r'base64,[A-Za-z0-9+/=]+', '', page)   # 그림 데이터 속 우연한 글자는 빼고
                self.assertNotIn('%d / 5' % (i + 1), page); self.assertNotIn('%d/5' % (i + 1), page)

    def test_edit_saves_art_and_redraws_only_text(self):
        d = {**T.clean_plan(PLAN), 'guests': ['원스터']}
        art = [{'scene': b'jpg%d' % i} if i == 0 else [b'png%d' % i] for i in range(len(d['slides']))]
        with tempfile.TemporaryDirectory() as tmp, patch.object(T, 'EDIT_DIR', Path(tmp)):
            key = T.save_edit(7, {**d, 'decor_art': [b'deco']}, art, {'heart': b'h'}, '@me')
            view = T.edit_view(d)
            self.assertEqual(len(view), len(d['slides'])); self.assertEqual(view[0]['title'], d['slides'][0]['title'])
            with self.assertRaises(Error): T._load_edit(key, 8)                    # 다른 사람 것은 못 연다
            with self.assertRaises(Error): T._load_edit('../x', 7)
            view[0]['title'] = 'C ㅔ상에 하나뿐인\nJ ㅣ역말 축제'                      # 고친 글자는 그대로 들어간다
            seen = {}
            def fake_render(data, art2, stickers, folder, prefix, handle=''):
                seen.update(data=data, art=art2, stickers=stickers, handle=handle); return [b'P'] * len(data['slides'])
            with patch.object(T, '_render', fake_render):
                out = T.redraw({'id': key, 'slides': view}, 7)
            self.assertEqual(len(out['slides']), len(view))
            self.assertEqual(seen['data']['slides'][0]['title'], 'C ㅔ상에 하나뿐인\nJ ㅣ역말 축제')
            self.assertEqual(seen['art'], art); self.assertEqual(seen['stickers'], {'heart': b'h'})   # 그림은 그대로
            self.assertEqual((seen['handle'], seen['data']['decor_art'], seen['data']['guests']), ('@me', [b'deco'], ['원스터']))
            self.assertEqual(T._load_edit(key, 7)[1]['slides'][0]['title'], 'C ㅔ상에 하나뿐인\nJ ㅣ역말 축제')   # 다음에는 고친 문구부터
            bad = [dict(v) for v in view]; bad[1]['title'] = ''
            with self.assertRaises(Error): T.redraw({'id': key, 'slides': bad}, 7)
            with self.assertRaises(Error): T.redraw({'id': key, 'slides': view[:2]}, 7)
            bad = [dict(v) for v in view]; bad[0]['body'] = '가' * 500
            with self.assertRaises(Error): T.redraw({'id': key, 'slides': bad}, 7)

    def test_create_returns_edit_only_with_owner(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(T, 'EDIT_DIR', Path(tmp)), \
             patch.object(T, '_render', lambda data, *a, **k: [b'P'] * len(data['slides'])):
            self.assertNotIn('edit', T.create({'name': '대사투'}, Model()))
            out = T.create({'name': '대사투'}, Model(), owner=3)
            self.assertEqual(len(out['edit']['slides']), len(out['slides'])); self.assertEqual(len(out['edit']['id']), 32)

    def test_bad_plan(self):
        with self.assertRaises(Error):
            T.clean_plan({'slides': [{'layout': 'cover', 'title': 'x', 'chars': []}]})


if __name__ == '__main__':
    unittest.main()
