"""모델 연결부. 모델 회사와 통신하는 코드는 이 파일에만 둔다(SDK 없이 HTTP 호출).

공통 메시지 형식
  {"role": "user", "text": str}
  {"role": "assistant", "text": str, "tool_calls": [{"id", "name", "args"}], "raw": 모델이 준 원본}
  {"role": "tool", "results": [{"id", "name", "content"}]}
도구 명세: {"name", "description", "parameters": JSON Schema}
모델 객체는 complete(system, messages, tools=None, **옵션) 로 assistant 메시지 하나를 돌려준다.
"""
import base64
import json
import os
import threading
import time
import urllib.error
import urllib.request

BASE = 'https://generativelanguage.googleapis.com/v1beta/models/'
RETRY_STATUS = (429, 500, 502, 503, 504)
# 서버 전체에서 동시에 보내는 모델 요청 수. 무료 한도(분당 요청 수)를 넘기지 않게 막는다.
_GATE = threading.BoundedSemaphore(max(1, int(os.getenv('MODEL_PARALLEL', '3') or 3)))


class ModelError(RuntimeError):
    """모델 호출 실패. code 는 HTTP 상태(없으면 None). 키·요청 내용은 담지 않는다."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def post(url, key, body, timeout=90, tries=4, sleep=time.sleep, opener=urllib.request.urlopen, budget=150, clock=time.monotonic):
    """POST 하고 JSON 을 돌려준다. 한도 초과·서버 오류·연결 끊김은 간격을 늘려 다시 시도한다."""
    data = json.dumps(body).encode('utf-8')
    started = clock()

    def out_of_time(wait):  # 다시 시도하면 전체 상한을 넘는가
        return clock() - started + wait >= budget

    for attempt in range(tries):
        wait = min(30, 4 * 2 ** attempt)
        request = urllib.request.Request(url, data=data, method='POST',
                                         headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
        try:
            with _GATE:  # 기다리는 동안(sleep)에는 자리를 비워 준다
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
            if attempt == tries - 1 or out_of_time(wait):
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

    def complete(self, system, messages, tools=None, timeout=90, **options):
        body = to_gemini(system, messages, tools, **options)
        return from_gemini(self._post(BASE + self.model + ':generateContent', self.api_key, body, timeout=timeout))

    def ask(self, prompt, system='', **options):
        """대화 없이 한 번 묻고 글만 받는다."""
        return self.complete(system, [{'role': 'user', 'text': prompt}], **options)['text']

    def web_search(self, query):
        """구글 검색을 켠 한 번의 호출. 답 뒤에 출처 주소를 붙인다."""
        out = self.complete('', [{'role': 'user', 'text': query}], google_search=True)
        sources = ['- %s %s' % (s.get('title', ''), s.get('uri', '')) for s in out['sources'] if s.get('uri')]
        return out['text'] + ('\n\n출처:\n' + '\n'.join(sources[:6]) if sources else '')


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


def default_model(transport=post):
    key, name = os.getenv('GEMINI_API_KEY'), os.getenv('GEMINI_MODEL')
    if not key or not name:
        raise ModelError('AI 설정이 없습니다')
    return GeminiModel(key, name, transport)
