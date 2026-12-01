"""Claude·GPT 연결부와 요청마다 모델을 고르는 흐름 시험. 실제 AI 를 부르지 않는다."""
import base64
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'ai_v06', ROOT / 'backend'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from agent_core import loop, models

SPEC = {'name': 'calc', 'description': '계산', 'parameters': {'type': 'object', 'properties': {'x': {'type': 'string'}}, 'required': ['x']}}


class Wire:
    """보낸 요청을 기록하고 정해 둔 답을 차례로 돌려주는 가짜 통신."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, url, key, body, **kw):
        self.calls.append({'url': url, 'key': key, 'body': json.loads(json.dumps(body)), **kw})
        return self.answers.pop(0)


def claude_reply(*content, stop='end_turn'):
    return {'content': list(content), 'stop_reason': stop}


def claude_text(text):
    return claude_reply({'type': 'text', 'text': text})


THINK = {'type': 'thinking', 'thinking': '', 'signature': 'sig-1'}
USE = {'type': 'tool_use', 'id': 'toolu_1', 'name': 'calc', 'input': {'x': '1+1'}}


class ClaudeTest(unittest.TestCase):
    def model(self, *answers):
        wire = Wire(*answers)
        return models.ClaudeModel('k-claude', 'claude-opus-5-5', wire), wire

    def test_request_shape(self):
        model, wire = self.model(claude_text('안녕'))
        out = model.complete('지침', [{'role': 'user', 'text': '질문'}], [SPEC], temperature=0.7)
        call = wire.calls[0]
        self.assertEqual(call['url'], 'https://api.anthropic.com/v1/messages')
        self.assertEqual(call['headers']['x-api-key'], 'k-claude')
        self.assertIn('anthropic-version', call['headers'])
        self.assertEqual(call['headers']['anthropic-beta'], 'server-side-fallback-2026-07-01')
        body = call['body']
        self.assertEqual(body['model'], 'claude-opus-5-5')
        self.assertEqual(body['system'], '지침')
        self.assertEqual(body['fallbacks'], 'default')
        self.assertEqual(body['output_config'], {'effort': 'high'})
        self.assertGreaterEqual(body['max_tokens'], 16000)
        self.assertEqual(body['tools'], [{'name': 'calc', 'description': '계산', 'input_schema': SPEC['parameters']}])
        for forbidden in ('temperature', 'thinking', 'tool_choice'):
            self.assertNotIn(forbidden, body)
        self.assertEqual((out['text'], out['tool_calls'], out['finish']), ('안녕', [], 'end_turn'))

    def test_tool_loop_returns_blocks_unchanged(self):
        model, wire = self.model(claude_reply(THINK, USE, stop='tool_use'), claude_text('답은 2'))
        out = loop.run(model, '지침', '1+1?', [SPEC], {'calc': lambda x: '2'}, max_steps=4)
        self.assertEqual(out['reply'], '답은 2')
        second = wire.calls[1]['body']['messages']
        self.assertEqual(second[1], {'role': 'assistant', 'content': [THINK, USE]})
        self.assertEqual(second[2], {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': 'toolu_1', 'content': '2'}]})

    def test_last_turn_keeps_system_and_tools(self):
        """마지막 차례에도 지침·도구 목록을 바꾸지 않고, 도구 사용만 막는다(앞 대화를 고치면 거절될 수 있다)."""
        model, wire = self.model(claude_reply(THINK, USE, stop='tool_use'), claude_text('끝'))
        loop.run(model, '지침', 't', [SPEC], {'calc': lambda x: '2'}, max_steps=2)
        first, last = (c['body'] for c in wire.calls)
        self.assertEqual(last['system'], first['system'])
        self.assertEqual(last['tools'], first['tools'])
        self.assertEqual(last['tool_choice'], {'type': 'none'})
        self.assertEqual(len(last['messages']), 3)
        blocks = last['messages'][2]['content']
        self.assertEqual([b['type'] for b in blocks], ['tool_result', 'text'])
        self.assertIn(loop.LAST_TURN.strip(), blocks[1]['text'])

    def test_schema_is_made_acceptable(self):
        model, wire = self.model(claude_text('{}'))
        gemini_style = {'type': 'OBJECT', 'required': ['slides'], 'properties': {'slides': {
            'type': 'ARRAY', 'minItems': 6, 'maxItems': 10, 'items': {'type': 'OBJECT', 'properties': {'h': {'type': 'STRING'}}}}}}
        model.ask('q', schema=gemini_style)
        sent = wire.calls[0]['body']['output_config']['format']
        self.assertEqual(sent['type'], 'json_schema')
        slides = sent['schema']['properties']['slides']
        self.assertEqual(slides['type'], 'array')
        self.assertNotIn('minItems', slides)
        self.assertNotIn('maxItems', slides)
        self.assertEqual(slides['items']['additionalProperties'], False)
        self.assertEqual(slides['items']['properties']['h'], {'type': 'string'})
        self.assertEqual(sent['schema']['additionalProperties'], False)
        self.assertEqual(gemini_style['type'], 'OBJECT')   # 원본은 그대로

    def test_json_mode_without_schema_adds_instruction(self):
        model, wire = self.model(claude_text('{}'))
        model.ask('q', system='지침', json_mode=True)
        self.assertIn('JSON', wire.calls[0]['body']['system'])

    def test_files(self):
        model, wire = self.model(claude_text('ok'))
        files = [{'mime': 'image/png', 'data': b'abc'}, {'mime': 'application/pdf', 'data': b'pdf'}]
        model.complete('', [{'role': 'user', 'text': '봐', 'files': files}])
        content = wire.calls[0]['body']['messages'][0]['content']
        self.assertEqual([b['type'] for b in content], ['image', 'document', 'text'])
        self.assertEqual(content[0]['source'], {'type': 'base64', 'media_type': 'image/png', 'data': base64.b64encode(b'abc').decode()})

    def test_refusal_and_cut_off_tool_call_are_errors(self):
        for answer in (claude_reply(stop='refusal'), claude_reply(USE, stop='max_tokens')):
            model, _ = self.model(answer)
            with self.assertRaises(models.ModelError):
                model.complete('', [{'role': 'user', 'text': 'q'}], [SPEC])

    def test_cut_off_text_is_marked(self):
        model, _ = self.model(claude_reply({'type': 'text', 'text': '반'}, stop='max_tokens'))
        self.assertEqual(model.complete('', [{'role': 'user', 'text': 'q'}])['finish'], 'MAX_TOKENS')

    def test_gemini_only_features_are_refused(self):
        model, wire = self.model()
        for messages, options in (([{'role': 'user', 'text': 'q', 'videos': ['u']}], {}),
                                  ([{'role': 'user', 'text': 'q'}], {'google_search': True})):
            with self.assertRaises(models.ModelError):
                model.complete('', messages, **options)
        self.assertEqual(wire.calls, [])

    def test_paid_calls_wait_longer_and_do_not_resend_after_timeout(self):
        model, wire = self.model(claude_text('ok'))
        model.complete('', [{'role': 'user', 'text': 'q'}], timeout=70)
        self.assertGreaterEqual(wire.calls[0]['timeout'], 240)
        self.assertGreaterEqual(wire.calls[0]['budget'], 240)
        self.assertIs(wire.calls[0]['retry_network'], False)
        self.assertIs(wire.calls[0]['gate'], models.PAID_GATE)


def gpt_reply(*output, status='completed', details=None):
    return {'status': status, 'output': list(output), 'incomplete_details': details}


def gpt_text(text):
    return gpt_reply({'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': text}]})


REASON = {'type': 'reasoning', 'id': 'rs_1', 'encrypted_content': 'enc', 'summary': []}
CALL = {'type': 'function_call', 'id': 'fc_1', 'call_id': 'call_9', 'name': 'calc', 'arguments': '{"x": "1+1"}'}


class GPTTest(unittest.TestCase):
    def model(self, *answers):
        wire = Wire(*answers)
        return models.OpenAIResponsesModel('k-gpt', 'gpt-6.2-sol', transport=wire), wire

    def test_request_shape(self):
        model, wire = self.model(gpt_text('안녕'))
        out = model.complete('지침', [{'role': 'user', 'text': '질문'}], [SPEC], temperature=0.7)
        call = wire.calls[0]
        self.assertEqual(call['url'], 'https://api.openai.com/v1/responses')
        self.assertEqual(call['headers'], {'Authorization': 'Bearer k-gpt'})
        body = call['body']
        self.assertEqual((body['model'], body['instructions'], body['store']), ('gpt-6.2-sol', '지침', False))
        self.assertGreaterEqual(body['max_output_tokens'], 25000)
        self.assertEqual(body['tools'], [{'type': 'function', 'name': 'calc', 'description': '계산',
                                          'parameters': SPEC['parameters'], 'strict': False}])
        self.assertNotIn('temperature', body)
        self.assertEqual(body['input'], [{'role': 'user', 'content': [{'type': 'input_text', 'text': '질문'}]}])
        self.assertEqual((out['text'], out['tool_calls']), ('안녕', []))
        self.assertIs(call['retry_network'], False)

    def test_tool_loop_passes_all_output_items_back(self):
        model, wire = self.model(gpt_reply(REASON, CALL), gpt_text('2'))
        out = loop.run(model, '지침', '1+1?', [SPEC], {'calc': lambda x: '2'}, max_steps=4)
        self.assertEqual(out['reply'], '2')
        sent = wire.calls[1]['body']['input']
        self.assertEqual(sent[1:3], [REASON, CALL])
        self.assertEqual(sent[3], {'type': 'function_call_output', 'call_id': 'call_9', 'output': '2'})

    def test_schema_and_image(self):
        model, wire = self.model(gpt_text('{}'))
        model.complete('', [{'role': 'user', 'text': '봐', 'files': [{'mime': 'image/png', 'data': b'a'}]}],
                       schema={'type': 'OBJECT', 'properties': {'a': {'type': 'STRING'}}})
        body = wire.calls[0]['body']
        self.assertEqual(body['text']['format'], {'type': 'json_schema', 'name': 'answer', 'strict': False,
                                                  'schema': {'type': 'object', 'additionalProperties': False,
                                                             'properties': {'a': {'type': 'string'}}}})
        self.assertEqual(body['input'][0]['content'][1], {'type': 'input_image', 'image_url': 'data:image/png;base64,YQ=='})

    def test_failures(self):
        refusal = gpt_reply({'type': 'message', 'role': 'assistant', 'content': [{'type': 'refusal', 'refusal': 'no'}]})
        cut = gpt_reply(CALL, status='incomplete', details={'reason': 'max_output_tokens'})
        for answer in (refusal, cut, gpt_reply(status='failed')):
            model, _ = self.model(answer)
            with self.assertRaises(models.ModelError):
                model.complete('', [{'role': 'user', 'text': 'q'}])

    def test_cut_off_text_is_marked(self):
        answer = gpt_text('반')
        answer.update(status='incomplete', incomplete_details={'reason': 'max_output_tokens'})
        model, _ = self.model(answer)
        self.assertEqual(model.complete('', [{'role': 'user', 'text': 'q'}])['finish'], 'MAX_TOKENS')


class PaidFactoryTest(unittest.TestCase):
    def test_defaults_and_overrides(self):
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'a', 'OPENAI_API_KEY': 'o'}, clear=True):
            self.assertEqual(models.claude_model().model, 'claude-opus-5-5')
            self.assertEqual(models.gpt_model().model, 'gpt-6.2-sol')
        env = {'ANTHROPIC_API_KEY': 'a', 'ANTHROPIC_MODEL': 'claude-sonnet-5-5', 'OPENAI_API_KEY': 'o', 'OPENAI_MODEL': 'gpt-x'}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(models.claude_model().model, 'claude-sonnet-5-5')
            self.assertEqual(models.gpt_model().model, 'gpt-x')

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            for factory in (models.claude_model, models.gpt_model):
                with self.assertRaises(models.ModelError):
                    factory()


class PostOptionsTest(unittest.TestCase):
    def test_retry_network_false_sends_once(self):
        sent = []

        def opener(request, timeout):
            sent.append(1)
            raise TimeoutError()

        with self.assertRaises(models.ModelError):
            models.post('https://x', 'k', {}, opener=opener, sleep=lambda s: None, retry_network=False)
        self.assertEqual(len(sent), 1)


if __name__ == '__main__':
    unittest.main()
