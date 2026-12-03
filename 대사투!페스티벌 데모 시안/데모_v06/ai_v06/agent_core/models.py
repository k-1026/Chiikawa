"""모델 연결부. 모델 회사와 통신하는 코드는 이 파일에만 둔다(SDK 없이 HTTP 호출).

기본 모델: MODEL_PROVIDER 가 비었거나 gemini 면 Gemini, openai 면 OpenAI 호환 방식(OPENAI_API_KEY, OPENAI_MODEL,
OPENAI_BASE_URL)을 쓴다. 사용자가 화면에서 고르는 유료 모델은 claude_model()(Messages API)과 gpt_model()(Responses API)이다. 다른 방식은 complete() 를 가진 객체를 만들어 PROVIDERS 에 넣으면 된다.
구글 검색·영상 보기·PDF 읽기·검색용 벡터는 Gemini 전용이라 gemini_model() 과 embed() 를 쓴다.

공통 메시지 형식
  {"role": "user", "text": str}
  {"role": "assistant", "text": str, "tool_calls": [{"id", "name", "args"}], "raw": 모델이 준 원본}
  {"role": "tool", "results": [{"id", "name", "content"}]}
도구 명세: {"name", "description", "parameters": JSON Schema}
모델 객체는 complete(system, messages, tools=None, **옵션) 로 assistant 메시지 하나를 돌려준다.
"""
import base64
import json
import re
import os
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

BASE = 'https://generativelanguage.googleapis.com/v1beta/models/'
RETRY_STATUS = (429, 500, 502, 503, 504)
# 서버 전체에서 동시에 보내는 모델 요청 수. 무료 한도(분당 요청 수)를 넘기지 않게 막는다.
_GATE = threading.BoundedSemaphore(max(1, int(os.getenv('MODEL_PARALLEL', '3') or 3)))
# 유료 모델은 답이 오래 걸리므로, 무료 API 의 자리를 막지 않게 따로 둔다.
PAID_GATE = threading.BoundedSemaphore(4)


class ModelError(RuntimeError):
    """모델 호출 실패. code 는 HTTP 상태(없으면 None). 키·요청 내용은 담지 않는다."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def post(url, key, body, timeout=90, tries=4, sleep=time.sleep, opener=urllib.request.urlopen, budget=150, clock=time.monotonic, headers=None, retry_network=True, gate=None):
    """POST 하고 JSON 을 돌려준다. 한도 초과·서버 오류·연결 끊김은 간격을 늘려 다시 시도한다."""
    data = json.dumps(body).encode('utf-8')
    started = clock()

    def out_of_time(wait):  # 다시 시도하면 전체 상한을 넘는가
        return clock() - started + wait >= budget

    for attempt in range(tries):
        wait = min(30, 4 * 2 ** attempt)
        request = urllib.request.Request(url, data=data, method='POST',
                                         headers={'Content-Type': 'application/json', **(headers or {'x-goog-api-key': key})})
        try:
            with gate or _GATE:  # 기다리는 동안(sleep)에는 자리를 비워 준다
                with opener(request, timeout=max(1, min(timeout, budget - (clock() - started)))) as response:
                    return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode('utf-8', 'replace')
            except Exception:
                detail = ''
            # 하루 한도를 다 썼으면 기다려도 소용없다
            if e.code not in RETRY_STATUS or 'PerDay' in detail or attempt == tries - 1 or out_of_time(wait):
                raise ModelError('모델 호출 실패 (HTTP %d)' % e.code, e.code) from None
        except OSError as e:
            if not retry_network or attempt == tries - 1 or out_of_time(wait):
                raise ModelError('모델에 연결하지 못했습니다 (%s)' % type(e).__name__) from None
        sleep(wait)


def to_gemini(system, messages, tools=None, temperature=0, json_mode=False, schema=None, max_tokens=None, google_search=False):
    contents = []
    for m in messages:
        if m['role'] == 'user':
            parts = [{'inlineData': {'mimeType': f['mime'], 'data': base64.b64encode(f['data']).decode()}} for f in m.get('files', [])]
            parts += [{'fileData': {'fileUri': uri}} for uri in m.get('videos', [])]   # 공개 YouTube 주소
            contents.append({'role': 'user', 'parts': parts + [{'text': m['text']}]})
        elif m['role'] == 'assistant':
            # 원본을 그대로 돌려보낸다(도구 호출에 딸린 서명 등을 잃지 않게)
            contents.append(m.get('raw') or {'role': 'model', 'parts': [{'text': m['text']}]})
        else:
            parts = []
            for r in m['results']:
                response = {'name': r['name'], 'response': {'result': r['content']}}
                if r.get('call_id'):
                    response['id'] = r['call_id']
                parts.append({'functionResponse': response})
            contents.append({'role': 'user', 'parts': parts})
    config = {'temperature': temperature}
    if json_mode or schema:
        config['responseMimeType'] = 'application/json'
    if schema:
        config['responseJsonSchema'] = schema
    if max_tokens:
        config['maxOutputTokens'] = max_tokens
    body = {'contents': contents, 'generationConfig': config}
    if system:
        body['systemInstruction'] = {'parts': [{'text': system}]}
    if tools:
        body['tools'] = [{'functionDeclarations': [
            {'name': t['name'], 'description': t['description'], 'parametersJsonSchema': t['parameters']} for t in tools]}]
    elif google_search:
        body['tools'] = [{'google_search': {}}]
    return body


def from_gemini(data):
    candidates = data.get('candidates') or []
    if not candidates:
        raise ModelError('모델이 답을 주지 않았습니다')
    content = candidates[0].get('content') or {'role': 'model', 'parts': []}
    parts = content.get('parts') or []
    calls = []
    for i, p in enumerate(parts):
        if 'functionCall' in p:
            f = p['functionCall']
            calls.append({'id': 'call%d' % i, 'call_id': f.get('id'), 'name': f['name'], 'args': f.get('args') or {}})
    return {'role': 'assistant', 'text': ''.join(p['text'] for p in parts if 'text' in p and not p.get('thought')),
            'tool_calls': calls, 'raw': content,
            'finish': candidates[0].get('finishReason', ''),
            'sources': [c.get('web', {}) for c in (candidates[0].get('groundingMetadata') or {}).get('groundingChunks', [])]}


class GeminiModel:
    def __init__(self, api_key, model, transport=post):
        self.api_key, self.model, self._post = api_key, model, transport

    def complete(self, system, messages, tools=None, timeout=90, tries=4, budget=150, **options):
        body = to_gemini(system, messages, tools, **options)
        return from_gemini(self._post(BASE + self.model + ':generateContent', self.api_key, body, timeout=timeout, tries=tries, budget=budget))

    def ask(self, prompt, system='', **options):
        """대화 없이 한 번 묻고 글만 받는다."""
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']

    def web_search(self, query):
        """구글 검색을 켠 한 번의 호출. 답 뒤에 출처 주소를 붙인다."""
        # 무료 한도(429)에 걸리면 오래 기다리지 않는다. 검색 하나가 기획봇 답 전체를 몇 분씩 붙잡지 않게.
        out = self.complete('', [{'role': 'user', 'text': query}], google_search=True, tries=2, budget=25)
        sources = ['- %s %s' % (s.get('title', ''), s.get('uri', '')) for s in out['sources'] if s.get('uri')]
        return out['text'] + ('\n\n출처:\n' + '\n'.join(sources[:6]) if sources else '')


def to_openai(system, messages, tools=None, temperature=0, json_mode=False, schema=None, max_tokens=None, google_search=False):
    if google_search:
        raise ModelError('이 모델 연결부는 구글 검색을 지원하지 않습니다')
    if schema:
        system = (system + '\n\n' if system else '') + '답은 다음 JSON 스키마를 따르는 JSON 하나만 쓴다:\n' + json.dumps(schema, ensure_ascii=False)
    elif json_mode:
        system = (system + '\n\n' if system else '') + '답은 JSON 으로만 쓴다.'
    out = [{'role': 'system', 'content': system}] if system else []
    for m in messages:
        if m['role'] == 'user':
            if m.get('videos'):
                raise ModelError('이 모델 연결부는 영상을 보지 못합니다')
            content = m['text']
            if m.get('files'):
                content = [{'type': 'text', 'text': m['text']}]
                for f in m['files']:
                    if not f['mime'].startswith('image/'):
                        raise ModelError('이 모델 연결부는 이미지 파일만 읽습니다')
                    data = base64.b64encode(f['data']).decode()
                    content.append({'type': 'image_url', 'image_url': {'url': 'data:%s;base64,%s' % (f['mime'], data)}})
            out.append({'role': 'user', 'content': content})
        elif m['role'] == 'assistant':
            out.append(m.get('raw') or {'role': 'assistant', 'content': m['text']})
        else:
            out += [{'role': 'tool', 'tool_call_id': r['id'], 'content': r['content']} for r in m['results']]
    body = {'messages': out, 'temperature': temperature}
    if json_mode or schema:
        body['response_format'] = {'type': 'json_object'}
    if max_tokens:
        body['max_tokens'] = max_tokens
    if tools:
        body['tools'] = [{'type': 'function', 'function': {k: t[k] for k in ('name', 'description', 'parameters')}} for t in tools]
    return body


def from_openai(data):
    choices = data.get('choices') or []
    if not choices:
        raise ModelError('모델이 답을 주지 않았습니다')
    message = choices[0].get('message') or {}
    calls = []
    for call in message.get('tool_calls') or []:
        try:
            args = json.loads(call['function'].get('arguments') or '{}')
        except ValueError:
            args = {}   # 빈 입력으로 실행하면 도구 오류가 모델에게 돌아가 다시 시도한다
        calls.append({'id': call['id'], 'name': call['function']['name'], 'args': args if isinstance(args, dict) else {}})
    finish = choices[0].get('finish_reason') or ''
    return {'role': 'assistant', 'text': message.get('content') or '', 'tool_calls': calls, 'raw': message,
            'finish': 'MAX_TOKENS' if finish == 'length' else finish, 'sources': []}


class OpenAICompatibleModel:
    """OpenAI 의 chat/completions 방식을 받는 서버. 가짜 통신으로만 시험했다."""

    def __init__(self, api_key, model, base_url='https://api.openai.com/v1', transport=post):
        self.api_key, self.model, self._post = api_key, model, transport
        self.url = base_url.rstrip('/') + '/chat/completions'

    def complete(self, system, messages, tools=None, timeout=90, **options):
        body = {'model': self.model, **to_openai(system, messages, tools, **options)}
        return from_openai(self._post(self.url, self.api_key, body, timeout=timeout,
                                      headers={'Authorization': 'Bearer ' + self.api_key}))

    def ask(self, prompt, system='', **options):
        """대화 없이 한 번 묻고 글만 받는다."""
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']


UNSUPPORTED_LIMITS = ('minItems', 'maxItems', 'minimum', 'maximum', 'multipleOf', 'minLength', 'maxLength')


def plain_schema(schema):
    """Gemini 식으로 적은 스키마(대문자 type 등)를 Claude·GPT 가 받는 JSON Schema 로 바꾼 새 사본."""
    if not isinstance(schema, dict):
        return schema
    out = {k: v for k, v in schema.items() if k not in UNSUPPORTED_LIMITS}
    if isinstance(out.get('type'), str):
        out['type'] = out['type'].lower()
    if 'properties' in out:
        out['properties'] = {name: plain_schema(v) for name, v in out['properties'].items()}
    if 'items' in out:
        out['items'] = plain_schema(out['items'])
    for key in ('anyOf', 'allOf'):
        if key in out:
            out[key] = [plain_schema(v) for v in out[key]]
    if out.get('type') == 'object':
        out['additionalProperties'] = False
    return out


JSON_ONLY = '답은 설명 없이 JSON 하나만 쓴다.'


def _data(f):
    return base64.b64encode(f['data']).decode()


def to_claude(system, messages, tools=None, json_mode=False, schema=None, max_tokens=None, final=False,
              temperature=None, google_search=False):
    """temperature 는 이 모델이 받지 않아 보내지 않는다."""
    if google_search:
        raise ModelError('Claude 연결부는 구글 검색을 지원하지 않습니다')
    if json_mode and not schema:
        system = (system + '\n\n' if system else '') + JSON_ONLY
    out = []

    def add_user(blocks):  # 도구 결과와 이어지는 안내는 한 사용자 차례로 합친다
        if out and out[-1]['role'] == 'user':
            out[-1]['content'] += blocks
        else:
            out.append({'role': 'user', 'content': blocks})

    for m in messages:
        if m['role'] == 'user':
            if m.get('videos'):
                raise ModelError('Claude 연결부는 영상을 보지 못합니다')
            blocks = []
            for f in m.get('files', []):
                if f['mime'] != 'application/pdf' and not f['mime'].startswith('image/'):
                    raise ModelError('Claude 연결부는 이미지와 PDF 만 읽습니다')
                blocks.append({'type': 'document' if f['mime'] == 'application/pdf' else 'image',
                               'source': {'type': 'base64', 'media_type': f['mime'], 'data': _data(f)}})
            add_user(blocks + [{'type': 'text', 'text': m['text']}])
        elif m['role'] == 'assistant':
            # 받은 블록을 그대로 돌려보낸다(생각 블록을 고치면 거절된다)
            out.append({'role': 'assistant', 'content': m.get('raw') or [{'type': 'text', 'text': m['text']}]})
        else:
            add_user([{'type': 'tool_result', 'tool_use_id': r['id'], 'content': r['content']} for r in m['results']])
    body = {'messages': out, 'max_tokens': max(max_tokens or 0, 16000),
            'output_config': {'effort': 'high'}, 'fallbacks': 'default'}
    if schema:
        body['output_config']['format'] = {'type': 'json_schema', 'schema': plain_schema(schema)}
    if system:
        body['system'] = system
    if tools:
        body['tools'] = [{'name': t['name'], 'description': t['description'], 'input_schema': t['parameters']} for t in tools]
        if final:
            body['tool_choice'] = {'type': 'none'}
    return body


def from_claude(data):
    stop = data.get('stop_reason') or ''
    if stop == 'refusal':
        raise ModelError('모델이 이 요청에 답하지 않았습니다')
    content = data.get('content') or []
    calls = [{'id': b['id'], 'name': b['name'], 'args': b.get('input') or {}} for b in content if b.get('type') == 'tool_use']
    if stop == 'max_tokens' and calls:
        raise ModelError('답이 길이 한도에서 잘려 도구를 실행하지 않았습니다')
    text = ''.join(b['text'] for b in content if b.get('type') == 'text')
    if not content:
        raise ModelError('모델이 답을 주지 않았습니다')
    return {'role': 'assistant', 'text': text, 'tool_calls': calls, 'raw': content,
            'finish': 'MAX_TOKENS' if stop == 'max_tokens' else stop, 'sources': []}


class _PaidModel:
    """유료 모델 공통: 답을 오래 기다리고, 시간이 넘은 요청은 다시 보내지 않는다(이중 과금 방지)."""

    def __init__(self, api_key, model, transport=post):
        self.api_key, self.model, self._post = api_key, model, transport

    def _send(self, url, body, timeout, headers):
        wait = max(timeout, 240)
        return self._post(url, self.api_key, body, timeout=wait, budget=wait + 60, tries=3,
                          retry_network=False, gate=PAID_GATE, headers=headers)

    def ask(self, prompt, system='', **options):
        """대화 없이 한 번 묻고 글만 받는다."""
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']


class ClaudeModel(_PaidModel):
    # 마지막 차례에도 지침·도구 목록을 바꾸지 말아야 한다(loop.run 이 본다)
    fixed_prefix = True

    def complete(self, system, messages, tools=None, timeout=90, **options):
        body = {'model': self.model, **to_claude(system, messages, tools, **options)}
        return from_claude(self._send('https://api.anthropic.com/v1/messages', body, timeout, {
            'x-api-key': self.api_key, 'anthropic-version': '2026-10-21',
            'anthropic-beta': 'server-side-fallback-2026-07-01'}))


def to_responses(system, messages, tools=None, json_mode=False, schema=None, max_tokens=None,
                 temperature=None, google_search=False):
    """temperature 는 최신 GPT 가 받지 않아 보내지 않는다."""
    if google_search:
        raise ModelError('GPT 연결부는 구글 검색을 지원하지 않습니다')
    if json_mode and not schema:
        system = (system + '\n\n' if system else '') + JSON_ONLY
    items = []
    for m in messages:
        if m['role'] == 'user':
            if m.get('videos'):
                raise ModelError('GPT 연결부는 영상을 보지 못합니다')
            content = [{'type': 'input_text', 'text': m['text']}]
            for f in m.get('files', []):
                if not f['mime'].startswith('image/'):
                    raise ModelError('GPT 연결부는 이미지 파일만 읽습니다')
                content.append({'type': 'input_image', 'image_url': 'data:%s;base64,%s' % (f['mime'], _data(f))})
            items.append({'role': 'user', 'content': content})
        elif m['role'] == 'assistant':
            items += m.get('raw') or [{'role': 'assistant', 'content': m['text']}]
        else:
            items += [{'type': 'function_call_output', 'call_id': r['id'], 'output': r['content']} for r in m['results']]
    body = {'input': items, 'store': False, 'max_output_tokens': max(max_tokens or 0, 25000)}
    if system:
        body['instructions'] = system
    if schema:
        body['text'] = {'format': {'type': 'json_schema', 'name': 'answer', 'strict': False, 'schema': plain_schema(schema)}}
    if tools:
        body['tools'] = [{'type': 'function', 'name': t['name'], 'description': t['description'],
                          'parameters': t['parameters'], 'strict': False} for t in tools]
    return body


def from_responses(data):
    status = data.get('status') or ''
    if status not in ('completed', 'incomplete'):
        raise ModelError('모델이 답을 만들지 못했습니다')
    output = data.get('output') or []
    calls, texts = [], []
    for item in output:
        if item.get('type') == 'function_call':
            try:
                args = json.loads(item.get('arguments') or '{}')
            except ValueError:
                args = {}
            calls.append({'id': item['call_id'], 'name': item['name'], 'args': args if isinstance(args, dict) else {}})
        elif item.get('type') == 'message':
            for part in item.get('content') or []:
                if part.get('type') == 'refusal':
                    raise ModelError('모델이 이 요청에 답하지 않았습니다')
                if part.get('type') == 'output_text':
                    texts.append(part.get('text') or '')
    cut = status == 'incomplete'
    if cut and (calls or not ''.join(texts)):
        raise ModelError('답이 한도에서 잘렸습니다')
    if not calls and not texts:
        raise ModelError('모델이 답을 주지 않았습니다')
    return {'role': 'assistant', 'text': ''.join(texts), 'tool_calls': calls, 'raw': output,
            'finish': 'MAX_TOKENS' if cut else status, 'sources': []}


class OpenAIResponsesModel(_PaidModel):
    """OpenAI Responses API. 최신 GPT 는 도구를 쓸 때 이 방식이 필요하다. 가짜 통신으로만 시험했다."""

    def __init__(self, api_key, model, base_url='https://api.openai.com/v1', transport=post):
        super().__init__(api_key, model, transport)
        self.url = base_url.rstrip('/') + '/responses'

    def complete(self, system, messages, tools=None, timeout=90, **options):
        options.pop('final', None)
        body = {'model': self.model, **to_responses(system, messages, tools, **options)}
        return from_responses(self._send(self.url, body, timeout, {'Authorization': 'Bearer ' + self.api_key}))


# claude -p 에 넘기는 환경. .env 의 키(ANTHROPIC_API_KEY 등)는 넘기지 않아 내 Claude 구독 로그인으로 실행된다.
CLAUDE_CODE_ENV = ('HOME', 'PATH', 'USER', 'LOGNAME', 'LANG', 'TMPDIR')
TOOL_GUIDE = """

[도구 사용법]
아래 도구를 쓸 수 있다. 도구가 필요하면 tool_calls 에 {"name", "args"} 를 넣고 text 는 비워 둔다.
도구 결과를 받아 최종 답을 쓸 때는 text 에 답을 쓰고 tool_calls 는 빈 배열로 둔다.
도구 목록: """


WEB_SEARCH_GUIDE = """웹 검색으로 질문에 답한다. 찾은 사실만 짧게 쓰고, 찾지 못한 것은 찾지 못했다고 쓴다.
답 끝에 '출처:' 를 쓰고 그 아래에 참고한 페이지 제목과 주소를 '- 제목 주소' 모양으로 붙인다."""


class ClaudeCodeModel:
    """내 컴퓨터에 로그인된 Claude 구독(Claude Code)으로 글을 쓴다. API 키가 필요 없다(시뮬레이션 전용).
    claude 는 도구를 직접 실행하지 않는다. 부를 도구는 정해진 JSON 으로 받아 이 프로그램이 실행한다."""

    def __init__(self, model, runner=None):
        self.model, self._run = model, runner

    def complete(self, system, messages, tools=None, timeout=90, json_mode=False, schema=None, google_search=False, **ignored):
        if google_search:
            raise ModelError('Claude 구독 연결부는 구글 검색을 지원하지 않습니다')
        names = [t['name'] for t in tools or []]
        if tools:
            system = (system or '') + TOOL_GUIDE + json.dumps(tools, ensure_ascii=False)
            schema = {'type': 'object', 'required': ['text', 'tool_calls'], 'properties': {
                'text': {'type': 'string'},
                'tool_calls': {'type': 'array', 'items': {'type': 'object', 'required': ['name', 'args'], 'properties': {
                    'name': {'type': 'string', 'enum': names}, 'args': {'type': 'object'}}}}}}
        elif json_mode and not schema:
            system = (system + '\n\n' if system else '') + JSON_ONLY
        out = self._call(system or '', _transcript(messages), schema, max(timeout, 300))
        calls = []
        if tools:
            data = out.get('structured_output') or _json(out.get('result'))
            text = str(data.get('text') or '') if isinstance(data, dict) else ''
            for i, c in enumerate(data.get('tool_calls') or [] if isinstance(data, dict) else []):
                if isinstance(c, dict) and c.get('name') in names and isinstance(c.get('args'), dict):
                    calls.append({'id': 'call%d' % i, 'name': c['name'], 'args': c['args']})
        elif schema:
            data = out.get('structured_output')
            text = json.dumps(data, ensure_ascii=False) if data is not None else _strip_fence(out.get('result') or '')
        else:
            text = out.get('result') or ''
            if json_mode:
                text = _strip_fence(text)
        return {'role': 'assistant', 'text': text, 'tool_calls': calls, 'raw': None, 'finish': '', 'sources': []}

    def ask(self, prompt, system='', **options):
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']

    def web_search(self, query):
        """내 Claude 구독의 웹 검색으로 찾는다. 웹 검색 도구 하나만 허락한다(파일·명령 도구 없음)."""
        out = self._call(WEB_SEARCH_GUIDE, query, None, 300, tools='WebSearch')
        return out.get('result') or ''

    def helper(self):
        """조사를 돕는 보조 AI 용. 여러 번 새로 실행되므로 더 빠른 모델(기본 sonnet)을 쓴다."""
        return ClaudeCodeModel(os.getenv('LOCAL_CLAUDE_HELPER_MODEL') or 'sonnet', self._run)

    def _call(self, system, prompt, schema, timeout, tools=''):
        env = {k: os.environ[k] for k in CLAUDE_CODE_ENV if k in os.environ}
        env['ENABLE_CLAUDEAI_MCP_SERVERS'] = 'false'   # claude.ai 에 연결한 MCP(힉스필드 등)를 붙이지 않는다
        with tempfile.TemporaryDirectory() as folder:
            system_file = os.path.join(folder, 'system.txt')
            with open(system_file, 'w', encoding='utf-8') as f:
                f.write(system)
            cmd = ['claude', '-p', '--output-format', 'json', '--no-session-persistence', '--tools', tools, '--setting-sources', '',
                   '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}', '--system-prompt-file', system_file, '--model', self.model]
            if tools:
                cmd += ['--allowedTools', tools]
            if schema:
                cmd += ['--json-schema', json.dumps(schema, ensure_ascii=False)]
            try:
                done = (self._run or subprocess.run)(cmd, input=prompt, cwd=folder, env=env, capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                raise ModelError('Claude 응답 시간이 지났습니다') from None
            except OSError:
                raise ModelError('Claude Code 를 실행하지 못했습니다. 이 컴퓨터에 Claude Code 가 설치·로그인되어 있어야 합니다') from None
        out = _json(done.stdout)
        if done.returncode != 0 or not isinstance(out, dict) or out.get('is_error'):
            raise ModelError('Claude 구독으로 답을 받지 못했습니다(사용 한도나 로그인 상태를 확인해 주세요)')
        return out


def _transcript(messages):
    """공통 메시지 형식을 claude 에 보낼 글 하나로 만든다."""
    parts = []
    for m in messages:
        if m['role'] == 'user':
            parts.append('[사용자]\n' + m['text'] + ('\n(첨부 파일 %d개는 이 연결부에서 읽을 수 없습니다)' % len(m['files']) if m.get('files') else ''))
        elif m['role'] == 'assistant':
            calls = [{'name': c['name'], 'args': c['args']} for c in m.get('tool_calls') or []]
            parts.append('[AI]\n' + (m.get('text') or '') + ('\n[AI 도구 호출] ' + json.dumps(calls, ensure_ascii=False) if calls else ''))
        else:
            parts += ['[도구 결과: %s]\n%s' % (r['name'], r['content']) for r in m['results']]
    return '\n\n'.join(parts)


def _json(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _strip_fence(text):
    text = text.strip()
    if text.startswith('```'):
        text = text.split('\n', 1)[1] if '\n' in text else ''
        text = text.rsplit('```', 1)[0]
    return text.strip()


def search_web(query, runner=None):
    """웹 검색. 내 컴퓨터 시뮬레이션(LOCAL_CLAUDE=1)은 내 Claude 구독으로 먼저 찾고, 안 되면 구글 검색(Gemini)을 쓴다.
    배포 사이트는 구글 검색(Gemini)만 쓴다."""
    if os.getenv('LOCAL_CLAUDE') == '1':
        try:
            return ClaudeCodeModel(os.getenv('LOCAL_CLAUDE_HELPER_MODEL') or 'sonnet', runner).web_search(query)
        except ModelError:
            pass
    return gemini_model().web_search(query)


def claude_model(transport=post):
    key = os.getenv('ANTHROPIC_API_KEY')
    if key:
        return ClaudeModel(key, os.getenv('ANTHROPIC_MODEL') or 'claude-opus-5-5', transport)
    if os.getenv('LOCAL_CLAUDE') == '1':   # 내 컴퓨터 시뮬레이션: 로그인된 Claude 구독을 쓴다
        return ClaudeCodeModel(os.getenv('LOCAL_CLAUDE_MODEL') or 'opus')
    raise ModelError('AI 설정이 없습니다')


def gpt_model(transport=post):
    key = os.getenv('OPENAI_API_KEY')
    if not key:
        raise ModelError('AI 설정이 없습니다')
    return OpenAIResponsesModel(key, os.getenv('OPENAI_MODEL') or 'gpt-6.2-sol',
                                os.getenv('OPENAI_BASE_URL') or 'https://api.openai.com/v1', transport)


def openai_image(api_key, prompt, model, base_url='https://api.openai.com/v1', transport=post):
    """OpenAI Images API 로 그림 한 장을 만든다. base64(JPEG) 를 돌려준다.
    오래 걸릴 수 있고, 시간이 넘은 요청은 다시 보내지 않는다(이중 과금 방지)."""
    body = {'model': model, 'prompt': prompt, 'n': 1, 'size': '1024x1024', 'quality': 'medium',
            'output_format': 'jpeg', 'output_compression': 85}
    reply = transport(base_url.rstrip('/') + '/images/generations', api_key, body, timeout=180, budget=200, tries=3,
                      retry_network=False, gate=PAID_GATE, headers={'Authorization': 'Bearer ' + api_key})
    image = ((reply.get('data') or [{}])[0] or {}).get('b64_json')
    if not image:
        raise ModelError('이미지를 받지 못했습니다')
    return image


def _usage_limit(text):
    """Codex 출력에 ChatGPT 그림 사용 한도가 찼다는 기록이 있으면 안내 문장, 없으면 ''."""
    if 'usage_limit_reached' not in text:
        return ''
    m = re.search(r'resets_in_seconds\\*"?\s*:\s*(\d+)', text)
    wait = ' 약 %d분 뒤 다시 만들 수 있어요.' % max(1, -(-int(m.group(1)) // 60)) if m else ' 잠시 뒤 다시 만들 수 있어요.'
    return 'ChatGPT 그림 사용 한도가 찼어요.' + wait


def codex_image(prompt, refs=(), runner=None, timeout=300):
    """내 ChatGPT 계정(Codex 로그인)으로 그림 한 장을 만든다. base64(JPEG) 를 돌려준다. API 키가 필요 없다(시뮬레이션 전용).
    Codex 는 읽기 전용으로 실행해 파일을 쓰거나 명령을 바꾸지 못하게 하고, 그림은 이 실행의 이미지 폴더에서 가져온다."""
    env = {k: os.environ[k] for k in CLAUDE_CODE_ENV if k in os.environ}   # OPENAI_API_KEY 는 넘기지 않는다(구독으로 실행)
    text = ('$imagegen ' + prompt + '\n\n그림 1장만 만든다. 파일을 저장하거나 다른 명령을 실행하지 않는다.')
    with tempfile.TemporaryDirectory() as folder:
        # 그림 지시는 길게 생각할 필요가 없어 생각 단계를 낮춘다(준비 시간을 줄인다)
        cmd = ['codex', 'exec', '--skip-git-repo-check', '-s', 'read-only', '--json', '-c', 'model_reasoning_effort="low"', '-C', folder]
        for ref in refs:   # 참고 그림(공식 디자인 시트 등)
            cmd += ['-i', str(ref)]
        cmd.append('-')
        try:
            done = (runner or subprocess.run)(cmd, input=text, cwd=folder, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ModelError('ChatGPT(Codex) 그림 응답 시간이 지났습니다') from None
        except OSError:
            raise ModelError('Codex 를 실행하지 못했습니다. 이 컴퓨터에 Codex 가 설치·로그인되어 있어야 합니다') from None
    thread = None
    for line in (done.stdout or '').splitlines():
        event = _json(line)
        if isinstance(event, dict) and event.get('type') == 'thread.started':
            thread = str(event.get('thread_id') or '')
            break
    if done.returncode != 0 or not thread or not all(c.isalnum() or c == '-' for c in thread):
        raise ModelError('ChatGPT(Codex)로 그림을 받지 못했습니다(로그인·사용 한도를 확인해 주세요)')
    folder = os.path.join(os.path.expanduser('~'), '.codex', 'generated_images', thread)
    try:
        files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))]
    except OSError:
        files = []
    if not files:
        limit = _usage_limit((done.stderr or '') + (done.stdout or ''))
        if limit:
            raise ModelError(limit, code='usage_limit')
        raise ModelError('ChatGPT(Codex)가 그림을 만들지 않았습니다')
    from PIL import Image
    import io
    out = io.BytesIO()
    Image.open(max(files, key=os.path.getmtime)).convert('RGB').save(out, 'JPEG', quality=85)
    return base64.b64encode(out.getvalue()).decode()


def embed(texts, task_type, api_key=None, model=None, dim=None, transport=post):
    """글 목록을 숫자 벡터(길이 1로 맞춤)로 바꾼다. 지침 문서 검색에 쓴다."""
    key = api_key or os.getenv('GEMINI_API_KEY')
    model = model or os.getenv('EMBEDDING_MODEL')
    dim = int(dim or os.getenv('EMBEDDING_DIM', 768))
    if not key or not model:
        raise ModelError('검색용 모델 설정이 없습니다')
    body = {'requests': [{'model': 'models/' + model, 'content': {'parts': [{'text': t}]},
                          'taskType': task_type, 'outputDimensionality': dim} for t in texts]}
    data = transport(BASE + model + ':batchEmbedContents', key, body)
    out = []
    for item in data['embeddings']:
        norm = sum(v * v for v in item['values']) ** 0.5 or 1.0
        out.append([v / norm for v in item['values']])
    return out


def gemini_model(transport=post):
    """Gemini 전용 기능(구글 검색·영상·PDF 읽기·검색용 벡터)에 쓴다."""
    key, name = os.getenv('GEMINI_API_KEY'), os.getenv('GEMINI_MODEL')
    if not key or not name:
        raise ModelError('AI 설정이 없습니다')
    return GeminiModel(key, name, transport)


def openai_model(transport=post):
    key, name = os.getenv('OPENAI_API_KEY'), os.getenv('OPENAI_MODEL')
    if not key or not name:
        raise ModelError('AI 설정이 없습니다')
    return OpenAICompatibleModel(key, name, os.getenv('OPENAI_BASE_URL') or 'https://api.openai.com/v1', transport)


PROVIDERS = {'gemini': gemini_model, 'openai': openai_model}


def default_model(transport=post):
    """글과 도구를 쓰는 에이전트의 모델. MODEL_PROVIDER 로 고른다."""
    provider = (os.getenv('MODEL_PROVIDER') or 'gemini').strip().lower()
    if provider not in PROVIDERS:
        raise ModelError('MODEL_PROVIDER 는 %s 중 하나여야 합니다' % ', '.join(PROVIDERS))
    return PROVIDERS[provider](transport)
