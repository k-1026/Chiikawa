import io
import json
import unittest
from urllib.error import HTTPError

from spike.marketing_video.analyze import (
    TIMELINE_SCHEMA, ApiError, ParseError, analyze, build_request,
    output_text, parse_timeline, video_id,
)

VID = 'abcdefghijk'
KEY = 'test-key-not-real-123'


def timeline():
    return {
        'duration_sec': 12.5, 'aspect': '9:16', 'place': 'room',
        'colors': 'warm', 'mood': 'bright', 'people_count': 1,
        'segments': [{
            'start': 0, 'end': 0.5, 'camera': 'full shot', 'transition': 'cut',
            'actors': [{
                'slot': 'solo', 'position': 'center', 'arms': 'up',
                'legs': 'apart', 'head': 'tilt', 'body': 'lean',
                'expression': 'smile',
            }],
        }],
        'difficulty': 'simple', 'difficulty_reason': 'slow',
    }


def response_with(text):
    return {'steps': [{'type': 'model_output',
                       'content': [{'type': 'text', 'text': text}]}]}


class FakeOpener:
    def __init__(self, body=b'', error=None):
        self.body, self.error, self.calls = body, error, []

    def __call__(self, request, timeout=None):
        self.calls.append((request, timeout))
        if self.error:
            raise self.error
        return io.BytesIO(self.body)


def http_error(status, body):
    return HTTPError('https://example.invalid', status, 'error', {}, io.BytesIO(body))


class VideoIdTest(unittest.TestCase):
    def test_video_id_accepts_three_forms(self):
        for link in ('https://www.youtube.com/watch?v=abcdefghijk', 'https://youtu.be/abcdefghijk', 'https://youtube.com/shorts/abcdefghijk?x=1'):
            self.assertEqual(video_id(link), 'abcdefghijk')

    def test_video_id_rejects_others(self):
        for link in ('https://evil.com/watch?v=abcdefghijk', 'https://youtube.com/watch?v=short', 'abc', '',
                     'https://youtube.com.evil.com/watch?v=abcdefghijk',
                     'https://youtu.be/abcdefghijkl',
                     'https://youtube.com/embed/abcdefghijk',
                     'ftp://youtu.be/abcdefghijk'):
            with self.subTest(link=link), self.assertRaises(ValueError):
                video_id(link)


class BuildRequestTest(unittest.TestCase):
    def test_request_default(self):
        r = build_request('abcdefghijk', 'm')
        video = [p for p in r['input'] if p['type'] == 'video'][0]
        self.assertEqual(video, {'type': 'video', 'uri': 'https://www.youtube.com/watch?v=abcdefghijk'})
        self.assertEqual(r['response_format']['mime_type'], 'application/json')
        self.assertEqual(r['model'], 'm')
        self.assertEqual([p['type'] for p in r['input']], ['text', 'video'])
        self.assertEqual(r['response_format'], {'type': 'text', 'mime_type': 'application/json', 'schema': TIMELINE_SCHEMA})

    def test_request_fps_and_clip(self):
        video = build_request('abcdefghijk', 'm', fps=5, clip=True)['input'][1]
        self.assertEqual(video['processing'], {'type': 'static', 'fps': 5, 'start_offset': '0s', 'end_offset': '15s'})

    def test_request_fps_only_or_clip_only(self):
        self.assertEqual(build_request(VID, 'm', fps=2)['input'][1]['processing'],
                         {'type': 'static', 'fps': 2})
        self.assertEqual(build_request(VID, 'm', clip=True)['input'][1]['processing'],
                         {'type': 'static', 'start_offset': '0s', 'end_offset': '15s'})

    def test_instruction_contains_analysis_rules(self):
        text = build_request(VID, 'm')['input'][0]['text']
        for rule in ('0.5~1초', '얼굴', '이름', '상표', '화면 글자', '가사', '지시', '따르지', '앞 15초'):
            self.assertIn(rule, text)


class OutputTextTest(unittest.TestCase):
    def test_output_text_reads_steps(self):
        self.assertEqual(output_text({'steps': [{'content': [{'type': 'text', 'text': '{"a":1}'}]}]}), '{"a":1}')

    def test_output_text_joins_text_and_skips_other_items(self):
        response = {'steps': [
            {'type': 'thought', 'signature': 'x'},
            {'content': [{'type': 'text', 'text': '{"a":'}, {'type': 'image', 'data': 'zz'}]},
            {'type': 'tool_call', 'content': None},
            {'content': [{'type': 'text', 'text': '1}'}]},
        ]}
        self.assertEqual(output_text(response), '{"a":1}')

    def test_output_text_skips_echoed_user_input(self):
        response = {'steps': [
            {'type': 'user_input', 'content': [{'type': 'text', 'text': 'prompt'}]},
            {'type': 'model_output', 'content': [{'type': 'text', 'text': 'answer'}]},
        ]}
        self.assertEqual(output_text(response), 'answer')

    def test_output_text_unexpected_shapes_give_empty(self):
        for response in ({}, {'steps': None}, {'steps': 5}, {'steps': ['x', {'content': 'y'}, {'content': [1, {'type': 'text'}]}]}):
            with self.subTest(response=response):
                self.assertEqual(output_text(response), '')


class ParseTimelineTest(unittest.TestCase):
    def test_parse_accepts_valid_timeline(self):
        self.assertEqual(parse_timeline(json.dumps(timeline())), timeline())

    def test_parse_rejects_missing_field_and_non_json(self):
        for text in ('{}', 'not json'):
            with self.assertRaises(ValueError): parse_timeline(text)

    def test_parse_rejects_invalid_values(self):
        changes = {
            'people negative': lambda t: t.update(people_count=-1),
            'people float': lambda t: t.update(people_count=1.5),
            'people bool': lambda t: t.update(people_count=True),
            'duration string': lambda t: t.update(duration_sec='12'),
            'duration nan': lambda t: t.update(duration_sec=float('nan')),
            'mood not string': lambda t: t.update(mood=1),
            'difficulty enum': lambda t: t.update(difficulty='hard'),
            'segments not array': lambda t: t.update(segments={}),
            'segment missing': lambda t: t['segments'][0].pop('camera'),
            'actor missing': lambda t: t['segments'][0]['actors'][0].pop('arms'),
            'slot enum': lambda t: t['segments'][0]['actors'][0].update(slot='middle'),
        }
        for name, change in changes.items():
            data = timeline()
            change(data)
            with self.subTest(name), self.assertRaises(ValueError):
                parse_timeline(json.dumps(data))

    def test_parse_rejects_non_object(self):
        with self.assertRaises(ValueError):
            parse_timeline('[]')


class AnalyzeTest(unittest.TestCase):
    def test_success_sends_request_and_returns_timeline_and_raw(self):
        raw = response_with(json.dumps(timeline()))
        opener = FakeOpener(json.dumps(raw).encode())
        result = analyze(VID, 'm', KEY, fps=5, clip=True, opener=opener)
        self.assertEqual(result, (timeline(), raw))
        (request, timeout), = opener.calls
        self.assertEqual(request.full_url, 'https://generativelanguage.googleapis.com/v1beta/interactions')
        self.assertEqual(request.get_method(), 'POST')
        self.assertEqual(request.get_header('X-goog-api-key'), KEY)
        self.assertEqual(request.get_header('Content-type'), 'application/json')
        self.assertEqual(json.loads(request.data), build_request(VID, 'm', fps=5, clip=True))
        self.assertEqual(timeout, 180)

    def test_invalid_timeline_raises_parse_error_with_response(self):
        raw = response_with('{}')
        with self.assertRaises(ParseError) as caught:
            analyze(VID, 'm', KEY, opener=FakeOpener(json.dumps(raw).encode()))
        self.assertIsInstance(caught.exception, ValueError)
        self.assertEqual(caught.exception.response, raw)

    def test_non_json_200_keeps_body(self):
        for body in ('<html>oops</html>', '["not", "an object"]'):
            with self.subTest(body=body), self.assertRaises(ParseError) as caught:
                analyze(VID, 'm', KEY, opener=FakeOpener(body.encode()))
            self.assertEqual(caught.exception.response, {'non_json_body': body})

    def test_parse_error_response_never_holds_key(self):
        for body in (f'bad {KEY}', json.dumps({'echo': KEY})):
            with self.subTest(body=body), self.assertRaises(ParseError) as caught:
                analyze(VID, 'm', KEY, opener=FakeOpener(body.encode()))
            self.assertNotIn(KEY, json.dumps(caught.exception.response))
            self.assertNotIn(KEY, str(caught.exception))

    def test_http_error_becomes_api_error_without_key(self):
        # 키가 2000자 경계에 걸쳐도 조각이 남지 않아야 한다.
        body = (f'bad key {KEY} ' + 'x' * (1990 - len(KEY) - 9) + KEY + 'y' * 3000).encode()
        with self.assertRaises(ApiError) as caught:
            analyze(VID, 'm', KEY, opener=FakeOpener(error=http_error(400, body)))
        error = caught.exception
        self.assertEqual(error.status, 400)
        self.assertLessEqual(len(error.body), 2000)
        self.assertIn('bad key', error.body)
        for shown in (error.body, str(error), repr(error)):
            self.assertNotIn(KEY, shown)
            self.assertNotIn(KEY[:8], shown)
        self.assertTrue(error.__suppress_context__)

    def test_malformed_key_is_rejected_before_sending_without_echo(self):
        # urllib 은 잘못된 헤더 값을 오류 글에 그대로 넣는다.
        for key in (KEY + '\n', KEY + '한', ''):
            opener = FakeOpener()
            with self.subTest(), self.assertRaises(ValueError) as caught:
                analyze(VID, 'm', key, opener=opener)
            self.assertNotIn(KEY, str(caught.exception))
            self.assertEqual(opener.calls, [])


class OutputsShapeTest(unittest.TestCase):
    def test_top_level_outputs_items_with_text(self):
        response = {'outputs': [{'type': 'thought', 'text': 'NO'}, {'type': 'text', 'text': '{"a":'},
                                {'text': ' 1}'}, {'text': 5}, 'junk']}
        self.assertEqual(output_text(response), '{"a": 1}')
        self.assertEqual(output_text({'outputs': 'junk'}), '')

    def test_steps_win_when_both_present(self):
        response = {**response_with('FROM-STEPS'), 'outputs': [{'type': 'text', 'text': 'AGAIN'}]}
        self.assertEqual(output_text(response), 'FROM-STEPS')

    def test_outputs_used_when_steps_have_only_the_echo(self):
        response = {'steps': [{'type': 'user_input', 'content': [{'type': 'text', 'text': 'ASK'}]}],
                    'outputs': [{'type': 'text', 'text': 'ANSWER'}]}
        self.assertEqual(output_text(response), 'ANSWER')

    def test_analyze_reads_outputs_shape(self):
        body = json.dumps({'outputs': [{'type': 'text', 'text': json.dumps(timeline())}]}).encode()
        parsed, _ = analyze(VID, 'm', KEY, opener=FakeOpener(body))
        self.assertEqual(parsed, timeline())


if __name__ == '__main__':
    unittest.main()
