"""GPT 굿즈 시안 배경. 실제 OpenAI 를 부르지 않는다."""
import base64
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ('backend', 'ai_v06'):
    sys.path.insert(0, str(ROOT / folder))

import goods_v06 as G  # noqa: E402
from agent_core import models  # noqa: E402
from auth_v06 import Store  # noqa: E402


def picture(color):
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (64, 64), color).save(buf, 'JPEG')
    return base64.b64encode(buf.getvalue()).decode()


class RequestTest(unittest.TestCase):
    def test_request_follows_the_images_api(self):
        sent = {}

        def transport(url, key, body, **kw):
            sent.update(url=url, key=key, body=body, kw=kw)
            return {'created': 1, 'data': [{'b64_json': 'aW1n'}]}

        self.assertEqual(models.openai_image('k', '배경', 'm', 'https://x/v1', transport), 'aW1n')
        self.assertEqual(sent['url'], 'https://x/v1/images/generations')
        self.assertEqual(sent['body'], {'model': 'm', 'prompt': '배경', 'n': 1, 'size': '1024x1024', 'quality': 'medium',
                                        'output_format': 'jpeg', 'output_compression': 85})
        self.assertEqual(sent['kw']['headers'], {'Authorization': 'Bearer k'})
        # 오래 걸려도 기다리고, 시간이 넘은 요청은 다시 보내지 않는다(이중 과금 방지)
        self.assertGreaterEqual(sent['kw']['timeout'], 180)
        self.assertFalse(sent['kw']['retry_network'])
        self.assertIs(sent['kw']['gate'], models.PAID_GATE)

    def test_answer_without_an_image_is_an_error(self):
        for reply in ({}, {'data': []}, {'data': [{}]}):
            with self.assertRaises(models.ModelError):
                models.openai_image('k', 'p', 'm', 'https://x/v1', lambda *a, **k: reply)

    def test_default_and_changed_model(self):
        seen = []
        with mock.patch.object(models, 'openai_image', lambda key, prompt, model, base, *a: seen.append((key, model, base)) or 'b64'):
            with mock.patch.dict(os.environ, {'OPENAI_API_KEY': 'k', 'OPENAI_IMAGE_MODEL': '', 'OPENAI_BASE_URL': ''}):
                self.assertEqual(G.gpt_image()('p'), 'b64')
            with mock.patch.dict(os.environ, {'OPENAI_API_KEY': 'k', 'OPENAI_IMAGE_MODEL': 'other'}):
                G.gpt_image()('p')
        self.assertEqual(seen[0], ('k', 'gpt-image-2.6-flare', 'https://api.openai.com/v1'))
        self.assertEqual(seen[1][1], 'other')

    def test_failure_is_a_plain_message_without_the_cause_text(self):
        def broken(*a):
            raise models.ModelError('모델 호출 실패 (HTTP 429)', 429)

        with mock.patch.object(models, 'openai_image', broken), mock.patch.dict(os.environ, {'OPENAI_API_KEY': 'secret-key'}):
            with self.assertRaises(G.GoodsError) as caught:
                G.gpt_image()('p')
        self.assertIn('GPT', str(caught.exception))
        self.assertIn('429', caught.exception.detail)
        self.assertNotIn('secret-key', str(caught.exception) + caught.exception.detail)


class CreateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        patcher = mock.patch.object(G, 'english_concept', lambda concept: concept)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_gpt_makes_the_background_and_free_service_is_not_called(self):
        prompts = []

        def paint(prompt):
            prompts.append(prompt)
            return picture('red')

        with mock.patch.object(G, 'generate_image', side_effect=AssertionError('무료 이미지를 부름')):
            out = G.create(self.store, 1, 'keyring', '사투리 축제', 2, image=paint)
        self.assertEqual((len(out), len(prompts)), (2, 2))
        self.assertIn('No characters', prompts[0])   # 캐릭터는 원본을 얹는다

    def test_gpt_and_free_backgrounds_are_cached_apart(self):
        with mock.patch.object(G, 'generate_image', return_value=picture('blue')) as free:
            G.create(self.store, 1, 'keyring', '사투리 축제', 1)
            paid = mock.Mock(return_value=picture('red'))
            G.create(self.store, 1, 'keyring', '사투리 축제', 1, image=paid)
            G.create(self.store, 1, 'keyring', '사투리 축제', 1, image=paid)
        self.assertEqual((free.call_count, paid.call_count), (1, 1))

    def test_gpt_failure_does_not_fall_back_silently(self):
        def broken(prompt):
            raise G.GoodsError('GPT 실패')

        with mock.patch.object(G, 'generate_image', side_effect=AssertionError('무료 이미지를 부름')):
            with self.assertRaises(G.GoodsError):
                G.create(self.store, 1, 'keyring', '사투리 축제', 1, image=broken)   # 무료라면 기본 배경으로 만드는 품목

    def test_free_path_still_falls_back_to_plain_background(self):
        with mock.patch.object(G, 'generate_image', side_effect=G.GoodsError('한도')):
            out = G.create(self.store, 1, 'keyring', '사투리 축제', 1)
        self.assertTrue(out[0]['bg_failed'])


if __name__ == '__main__':
    unittest.main()
