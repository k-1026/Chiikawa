"""내 ChatGPT 계정(Codex)으로 굿즈 시안 그림을 만드는 연결부. 실제 codex 는 부르지 않는다(runner 를 바꿔 끼운다)."""
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'ai_v06'))
from agent_core import models
import ai_choice_v06 as AC
import goods_v06 as G

THREAD = '01a23230-2d72-7380-9c5d-9d95cf162db8'


def png(color=(0, 0, 255)):
    out = io.BytesIO()
    Image.new('RGB', (8, 8), color).save(out, 'PNG')
    return out.getvalue()


class Runner:
    """codex 대신. 진짜 codex 처럼 ~/.codex/generated_images/<실행 번호>/ 에 그림을 남긴다."""

    def __init__(self, home, images=(png(),), code=0, thread=THREAD, stderr=''):
        self.home, self.images, self.code, self.thread, self.seen, self.stderr = Path(home), images, code, thread, None, stderr

    def __call__(self, cmd, **kw):
        self.seen = dict(cmd=cmd, **kw)
        folder = self.home / '.codex' / 'generated_images' / self.thread
        folder.mkdir(parents=True, exist_ok=True)
        for i, data in enumerate(self.images):
            (folder / ('img%d.png' % i)).write_bytes(data)
        events = [{'type': 'thread.started', 'thread_id': self.thread}, {'type': 'turn.completed'}]
        return subprocess.CompletedProcess(cmd, self.code, stdout='\n'.join(json.dumps(e) for e in events), stderr=self.stderr)


class CodexImageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name

    def paint(self, runner, env=None):
        with patch.dict(os.environ, dict({'HOME': self.home, 'PATH': '/p', 'OPENAI_API_KEY': 'secret', 'DATABASE_URL': 'd'}, **(env or {})), clear=True):
            return models.codex_image('대키미 머그컵 시안', runner=runner)

    def test_returns_jpeg_from_codex_image_folder(self):
        runner = Runner(self.home)
        out = self.paint(runner)
        image = Image.open(io.BytesIO(base64.b64decode(out)))
        self.assertEqual(image.format, 'JPEG')
        cmd = runner.seen['cmd']
        self.assertEqual(cmd[:2], ['codex', 'exec'])
        self.assertEqual(cmd[cmd.index('-s') + 1], 'read-only')     # 파일을 쓰거나 명령을 실행하지 않는다
        self.assertIn('--json', cmd)
        self.assertIn('model_reasoning_effort="low"', cmd)   # 그림 지시는 길게 생각할 필요가 없다
        self.assertIn('$imagegen', runner.seen['input'])
        self.assertIn('대키미 머그컵 시안', runner.seen['input'])
        self.assertNotIn('대키미 머그컵 시안', ' '.join(cmd))       # 지시문은 표준 입력으로
        self.assertNotIn('OPENAI_API_KEY', runner.seen['env'])       # 키가 있으면 API 요금으로 바뀔 수 있어 넘기지 않는다
        self.assertNotIn('DATABASE_URL', runner.seen['env'])
        self.assertGreaterEqual(runner.seen['timeout'], 300)

    def test_uses_newest_image_of_this_run_only(self):
        other = Path(self.home) / '.codex' / 'generated_images' / 'other-run'
        other.mkdir(parents=True)
        (other / 'old.png').write_bytes(png((255, 0, 0)))
        out = self.paint(Runner(self.home, images=(png((0, 0, 255)),)))
        pixel = Image.open(io.BytesIO(base64.b64decode(out))).convert('RGB').getpixel((4, 4))
        self.assertGreater(pixel[2], 200)   # 파란 그림(이번 실행)이고 다른 실행의 빨간 그림이 아니다

    def test_failures_become_model_errors(self):
        for runner in (Runner(self.home, images=()), Runner(self.home, code=1), Runner(self.home, thread='../../escape')):
            with self.assertRaises(models.ModelError):
                self.paint(runner)

        def timeout(cmd, **kw):
            raise subprocess.TimeoutExpired('codex', 1)

        def missing(cmd, **kw):
            raise FileNotFoundError('codex')
        for runner in (timeout, missing):
            with self.assertRaises(models.ModelError):
                self.paint(runner)


    def test_usage_limit_says_so_with_minutes(self):
        """ChatGPT 그림 한도가 차면 '그림을 만들지 않았다'가 아니라 한도와 다시 되는 시간을 알려 준다."""
        err = ('ERROR codex_core::tools::router: error=image generation failed: http 429 Too Many Requests: '
               'Some("{\\"error\\":{\\"type\\":\\"usage_limit_reached\\",\\"resets_in_seconds\\":1131}}")')
        with self.assertRaises(models.ModelError) as e:
            self.paint(Runner(self.home, images=(), stderr=err))
        self.assertEqual(e.exception.code, 'usage_limit')
        self.assertIn('한도', str(e.exception))
        self.assertIn('19분', str(e.exception))

    def test_goods_error_keeps_usage_limit_reason(self):
        def limited(prompt, **kw):
            raise models.ModelError('ChatGPT 그림 사용 한도가 찼어요. 약 19분 뒤 다시 만들 수 있어요.', code='usage_limit')
        with patch.object(models, 'codex_image', limited), patch.dict(os.environ, {'OPENAI_API_KEY': '', 'LOCAL_GPT': '1'}):
            with self.assertRaises(G.GoodsError) as e:
                G.gpt_image()('시안')
        self.assertIn('19분', str(e.exception))


class GoodsChoiceTests(unittest.TestCase):
    def test_goods_uses_my_chatgpt_when_no_key_on_my_computer(self):
        seen = []
        with patch.object(models, 'codex_image', lambda prompt, **kw: seen.append(prompt) or 'b64'), \
                patch.dict(os.environ, {'OPENAI_API_KEY': '', 'LOCAL_GPT': '1'}):
            self.assertEqual(G.gpt_image()('시안'), 'b64')
            self.assertTrue(AC.connected('gpt'))
            self.assertEqual([o.get('via') for o in AC.options() if o['id'] == 'gpt'], ['subscription'])
            # 내 ChatGPT 계정은 굿즈 시안 그림에만 쓴다. 캐러셀 문구는 무료 API 로.
            self.assertEqual(AC.for_route(['gpt'], '/api/goods/design'), 'gpt')
            self.assertIsNone(AC.for_route(['gpt'], '/api/marketing/carousel'))
        self.assertEqual(seen, ['시안'])

    def test_not_connected_without_key_or_local_switch(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': '', 'LOCAL_GPT': ''}):
            self.assertFalse(AC.connected('gpt'))
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'k', 'LOCAL_GPT': '1'}):
            self.assertEqual(AC.for_route(['gpt'], '/api/marketing/carousel'), 'gpt')   # API 키가 있으면 예전처럼


if __name__ == '__main__':
    unittest.main()
