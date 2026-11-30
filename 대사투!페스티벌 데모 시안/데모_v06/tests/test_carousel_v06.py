"""인스타 게시물(캐러셀) 문구 시험. 실제 Gemini 는 부르지 않는다."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
import carousel_v06 as C
from auth_v06 import Error


def answer(n=7, **changes):
    out = {'slides': [{'headline': '제목 %d' % i, 'body': '본문 %d' % i} for i in range(n)],
           'caption': {'text': '첫 줄\n\n저장해 두세요', 'hashtags': ['#대구', '대구사투리', '#대구', '#FYP', '#대키미', '#외지몽', '#축제', '#여섯번째']},
           'alt': '파란 바탕에 흰 글씨 표지'}
    out.update(changes)
    return json.dumps(out, ensure_ascii=False)


class Write:
    def __init__(self, text):
        self.text, self.calls = text, []

    def __call__(self, system, prompt):
        self.calls.append((system, prompt))
        return self.text


BODY = {'topic': '대구 사투리 축제 알리기', 'name': '대사투! 페스티벌', 'date': '2027년 5월 3일', 'place': '두류공원', 'price': '', 'join': '', 'extra': ''}


class Carousel(unittest.TestCase):
    def test_roles_come_from_position(self):
        out = C.create(BODY, Write(answer(7)))
        self.assertEqual([s['role'] for s in out['slides']], ['cover', 'stake', 'idea', 'idea', 'idea', 'recap', 'cta'])
        self.assertEqual(out['slides'][0], {'role': 'cover', 'headline': '제목 0', 'body': '본문 0'})

    def test_sends_only_filled_inputs_with_korean_rules(self):
        write = Write(answer())
        C.create(BODY, write)
        system, prompt = write.calls[0]
        self.assertIn('입력에 없는', system)
        self.assertEqual(json.loads(prompt[prompt.index('{'):]), {k: v for k, v in BODY.items() if v})

    def test_input_is_checked_before_calling_ai(self):
        write = Write(answer())
        for bad in [{}, {'topic': ' '}, {'topic': '가'}, {'topic': '축제', 'place': 'x' * 201}, {'topic': '축제', 'date': 5}]:
            with self.assertRaises(Error):
                C.create(bad, write)
        self.assertEqual(write.calls, [])

    def test_hashtags_are_cleaned_and_limited(self):
        out = C.create(BODY, Write(answer()))
        self.assertEqual(out['caption']['hashtags'], ['#대구', '#대구사투리', '#대키미', '#외지몽', '#축제'])

    def test_links_are_removed_from_caption(self):
        text = answer(caption={'text': '보러 오세요 https://example.com/a?b=1 www.test.kr', 'hashtags': []})
        self.assertNotRegex(C.create(BODY, Write(text))['caption']['text'], r'https?://|www\.')

    def test_bad_ai_answers_are_rejected(self):
        for bad in ['not json', '[]', answer(5), answer(11), answer(7, slides=[{'headline': '', 'body': ''}] * 7), answer(7, caption='x'),
                    answer(7, caption={'text': '', 'hashtags': []})]:
            with self.subTest(bad=bad[:40]), self.assertRaises(Error) as caught:
                C.create(BODY, Write(bad))
            self.assertEqual(caught.exception.status, 502)

    def test_ai_failure_has_a_plain_message(self):
        def boom(system, prompt):
            raise RuntimeError('secret detail')
        with self.assertRaises(Error) as caught:
            C.create(BODY, boom)
        self.assertEqual(caught.exception.status, 502)
        self.assertNotIn('secret', str(caught.exception))

    @unittest.skipUnless(shutil.which('node'), 'node 필요')
    def test_screen_checks(self):
        done = subprocess.run(['node', str(ROOT / 'tests' / 'carousel_flow_check.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == '__main__':
    unittest.main()
