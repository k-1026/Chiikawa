"""이미지 에이전트(카드뉴스 디자인 스튜디오) 연결부. 실제 에이전트·AI 는 부르지 않는다(runner 를 바꿔 끼운다)."""
import base64
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
import cardnews_agent_v06 as CA
from auth_v06 import Error

BODY = {'topic': '가을 축제 안내', 'name': '대사투 페스티벌', 'date': '10월 3일', 'place': '두류공원', 'price': '무료', 'join': '', 'extra': ''}


def png(color):
    out = io.BytesIO()
    Image.new('RGB', (1080, 1350), color).save(out, 'PNG')
    return out.getvalue()


class FakeAgent:
    """agent.py cardnews --auto 가 남기는 폴더 모양을 흉내 낸다."""

    def __init__(self, slides=2, caption='가을 축제에 놀러 오세요!\n\n#대사투페스티벌', board=True):
        self.slides, self.caption, self.board, self.seen = slides, caption, board, None

    def __call__(self, cmd, env, report=None):
        self.seen = {'cmd': cmd, 'env': env}
        root = CA.AGENT_DIR / 'outputs' / '20261202_000000_cardnews'
        design = CA.AGENT_DIR / 'outputs' / '20261202_000001_design'
        (design / '3_final_1안' / 'design').mkdir(parents=True, exist_ok=True)
        root.mkdir(parents=True, exist_ok=True)
        names = []
        for i in range(self.slides):
            name = '3_final_1안/design/final_%02d.png' % (i + 1)
            (design / name).write_bytes(png((10 * i, 0, 0)))
            names.append(name)
        (design / 'state.json').write_text(json.dumps({'finals': {'1': names}}), encoding='utf-8')
        if self.board:
            (root / 'design_board.txt').write_text(str(design / 'board.html'), encoding='utf-8')
        (root / 'summary.md').write_text('# 카드뉴스 결과\n\n## ig-caption  (done)\n\n폴더: `2_parallel/ig-caption`\n\n' + self.caption
                                         + '\n\n## ig-story  (done)\n\n스토리 내용', encoding='utf-8')
        if report:
            report(CA._progress('[ig-carousel] 시작\n[pipeline] 문구 6장 완료\n[studio] 추천안'))
        self.root, self.design = root, design
        return '[00:00:00] [pipeline] 카드뉴스 파이프라인 시작 -> %s\n[00:00:09] [pipeline] 완료\n' % root


class CardnewsAgentTests(unittest.TestCase):
    def tearDown(self):
        # 시험이 만든 폴더만 지운다(같은 때 돌고 있는 실제 실행의 결과 폴더는 건드리지 않는다)
        import shutil
        for name in ('20261202_000000_cardnews', '20261202_000001_design'):
            shutil.rmtree(CA.AGENT_DIR / 'outputs' / name, ignore_errors=True)

    def env(self, **more):
        return {'PATH': '/usr/bin', 'GEMINI_API_KEY': 'g-key', 'ANTHROPIC_API_KEY': 'paid', 'OPENAI_API_KEY': 'paid',
                'DATABASE_URL': 'db', 'SNS_TOKEN_KEY': 'k', 'GEMINI_MODEL': 'site-model', **more}

    def test_returns_slides_in_order_with_caption_and_cleans_up(self):
        agent, seen = FakeAgent(slides=3), []
        out = CA.create(BODY, runner=agent, report=seen.append, env=self.env())
        self.assertEqual([s['name'] for s in out['slides']], ['daesatu-cardnews-01.png', 'daesatu-cardnews-02.png', 'daesatu-cardnews-03.png'])
        reds = [Image.open(io.BytesIO(base64.b64decode(s['data']))).getpixel((5, 5))[0] for s in out['slides']]
        self.assertEqual(reds, [0, 10, 20])
        self.assertEqual(out['caption'], '가을 축제에 놀러 오세요!\n\n#대사투페스티벌')
        self.assertEqual(out['via'], 'gemini')
        self.assertFalse(agent.root.exists())                 # 결과 폴더는 읽은 뒤 지운다
        self.assertEqual(seen, [{'done': 3, 'total': 5}])
        cmd = agent.seen['cmd']
        self.assertEqual(cmd[2:4], ['agent.py', 'cardnews']); self.assertEqual(cmd[-1], '--auto')
        self.assertIn('대사투', cmd[4]); self.assertIn('두류공원', cmd[4]); self.assertIn('표준어', cmd[4])

    def test_caption_with_its_own_headings(self):
        caption = '## 캡션\n가을 축제에 놀러 오세요!\n\n## 해시태그\n#대사투페스티벌 #대구'
        out = CA.create(BODY, runner=FakeAgent(caption=caption), env=self.env())
        self.assertEqual(out['caption'], caption)

    def test_caption_uses_the_copy_block_of_the_report(self):
        report = ('## 캡션 (Job B)\n\n설명 문단\n\n### 복사용 캡션\n\n```\n10월에 만나요.\n\n#대사투페스티벌\n```\n\n'
                  '### 영수증\n\n```\nCAPTION READY\n```')
        out = CA.create(BODY, runner=FakeAgent(caption=report), env=self.env())
        self.assertEqual(out['caption'], '10월에 만나요.\n\n#대사투페스티벌')

    def test_caption_without_code_block_stops_before_the_checklist(self):
        report = '가을날 두류공원에서 만나요!\n\n#대사투페스티벌\nCAPTION READY\n\njob: B'
        out = CA.create(BODY, runner=FakeAgent(caption=report), env=self.env())
        self.assertEqual(out['caption'], '가을날 두류공원에서 만나요!\n\n#대사투페스티벌')

    def test_free_gemini_on_server_and_no_paid_or_secret_keys(self):
        agent = FakeAgent()
        CA.create(BODY, runner=agent, env=self.env())
        env = agent.seen['env']
        self.assertEqual(env['LLM_BACKEND'], 'gemini'); self.assertEqual(env['AI_IMAGE_PROVIDER'], 'off'); self.assertEqual(env['NO_OPEN'], '1')
        for key in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'DATABASE_URL', 'SNS_TOKEN_KEY'):
            self.assertNotIn(key, env)

    def test_my_claude_subscription_on_this_computer(self):
        agent = FakeAgent()
        out = CA.create(BODY, runner=agent, env=self.env(LOCAL_CLAUDE='1'))
        self.assertEqual(agent.seen['env']['LLM_BACKEND'], 'claude_cli'); self.assertEqual(out['via'], 'claude')

    def test_no_ai_connected(self):
        with self.assertRaises(Error) as c:
            CA.create(BODY, runner=FakeAgent(), env={'PATH': '/usr/bin'})
        self.assertEqual(c.exception.status, 503)

    def test_bad_input(self):
        for body in ({**BODY, 'topic': '', 'name': ''}, {**BODY, 'topic': 3}, {**BODY, 'extra': '가' * 501}):
            with self.assertRaises(Error):
                CA.create(body, runner=FakeAgent(), env=self.env())

    def test_failures_become_friendly_errors_and_clean_up(self):
        for agent in (FakeAgent(slides=0), FakeAgent(board=False)):
            with self.assertRaises(Error) as c:
                CA.create(BODY, runner=agent, env=self.env())
            self.assertEqual(str(c.exception), CA.FAILED)
            self.assertFalse(agent.root.exists())
        with self.assertRaises(Error):
            CA.create(BODY, runner=lambda cmd, env, report=None: 'no marker', env=self.env())
        outside = lambda cmd, env, report=None: '[pipeline] 카드뉴스 파이프라인 시작 -> /tmp\n'
        with self.assertRaises(Error):
            CA.create(BODY, runner=outside, env=self.env())   # 에이전트 폴더 밖은 읽지도 지우지도 않는다

    def test_one_at_a_time(self):
        self.assertTrue(CA._LOCK.acquire(blocking=False))
        try:
            with self.assertRaises(Error) as c:
                CA.create(BODY, runner=FakeAgent(), env=self.env())
            self.assertEqual(c.exception.status, 429)
        finally:
            CA._LOCK.release()

    def test_agent_folder_is_shipped(self):
        for rel in ('agent.py', 'core/studio.py', 'design/brands/daesatu.json', 'upstream/skills/ig-carousel/SKILL.md'):
            self.assertTrue((CA.AGENT_DIR / rel).exists(), rel)


if __name__ == '__main__':
    unittest.main()
