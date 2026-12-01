"""마케팅 AI: 인스타그램 게시물(캐러셀) 장별 문구를 AI 로 쓴다(기본 Gemini, 화면에서 고른 모델이 있으면 그 모델).
- 규칙 출처는 ai_v06/third_party/instagram-agent-skill-LICENSE.txt (MIT).
- 이미지는 화면(carousel_v06.js)이 브라우저에서 그린다. 입력과 결과는 저장하지 않는다.
- 입력에 없는 숫자·빈칸·글자 수는 담당자가 고친 글까지 보도록 화면에서 확인한다."""
import json
import re
import sys
from pathlib import Path

from auth_v06 import Error
from marketing_v06 import instructions

# 칸 이름: (화면 이름, 최대 글자 수)
FIELDS = {'topic': ('주제', 100), 'name': ('행사 이름', 100), 'date': ('날짜·시간', 100), 'place': ('장소', 200),
          'price': ('요금', 100), 'join': ('참여 방법', 200), 'extra': ('더 알릴 내용', 500)}
SLIDES_MIN, SLIDES_MAX = 6, 10
GENERIC_TAGS = ('#viral', '#fyp', '#foryou', '#explorepage')
BAD_ANSWER = 'AI 가 문구를 제대로 만들지 못했어요. 다시 눌러 주세요.'
_TEXT = {'type': 'STRING'}
SCHEMA = {'type': 'OBJECT', 'required': ['slides', 'caption', 'alt'], 'properties': {
    'slides': {'type': 'ARRAY', 'minItems': SLIDES_MIN, 'maxItems': SLIDES_MAX,
               'items': {'type': 'OBJECT', 'required': ['headline', 'body'], 'properties': {'headline': _TEXT, 'body': _TEXT}}},
    'caption': {'type': 'OBJECT', 'required': ['text', 'hashtags'], 'properties': {'text': _TEXT, 'hashtags': {'type': 'ARRAY', 'items': _TEXT}}},
    'alt': _TEXT}}


def clean_input(body):
    out = {}
    for key, (label, limit) in FIELDS.items():
        value = body.get(key, '')
        if not isinstance(value, str) or len(value.strip()) > limit:
            raise Error('%s 칸은 %d자 이내로 적어 주세요.' % (label, limit))
        if value.strip():
            out[key] = value.strip()
    if len(out.get('topic', '')) < 2:
        raise Error('알리고 싶은 주제를 2자 이상 적어 주세요.')
    return out


def _ask(system, prompt):
    folder = str(Path(__file__).resolve().parent.parent / 'ai_v06')
    if folder not in sys.path:
        sys.path.append(folder)
    from agent_core import models
    return models.default_model().complete(system, [{'role': 'user', 'text': prompt}], timeout=70,
                                           temperature=0.7, schema=SCHEMA, max_tokens=12000)['text']


def _text(value, limit):
    if not isinstance(value, str):
        raise ValueError('글이 아님')
    return value.strip()[:limit]


def _tags(values):
    out = []
    for value in values if isinstance(values, list) else []:
        word = re.sub(r'[^\w]', '', value) if isinstance(value, str) else ''
        tag = '#' + word[:30]
        if word and tag.lower() not in GENERIC_TAGS and tag not in out:
            out.append(tag)
    return out[:5]


def shape(data):
    """AI 답을 화면이 쓰는 모양으로 정리한다. 장의 역할은 위치로 정한다."""
    slides = data['slides']
    if not SLIDES_MIN <= len(slides) <= SLIDES_MAX:
        raise ValueError('장 수')
    last = len(slides) - 1
    roles = {0: 'cover', 1: 'stake', last - 1: 'recap', last: 'cta'}
    out = [{'role': roles.get(i, 'idea'), 'headline': _text(s['headline'], 60), 'body': _text(s['body'], 300)} for i, s in enumerate(slides)]
    caption = re.sub(r'(https?://|www\.)\S+', '', _text(data['caption']['text'], 2200)).strip()
    if not caption or not all(s['headline'] for s in out):
        raise ValueError('빈 글')
    return {'slides': out, 'caption': {'text': caption, 'hashtags': _tags(data['caption'].get('hashtags'))},
            'alt': _text(data['alt'], 150)}


def create(body, write=None, choice=None):
    given = clean_input(body)
    try:
        system, material = instructions('carousel_writer'), '다음 입력 자료로 작성해 줘.\n' + json.dumps(given, ensure_ascii=False)
        if choice:
            def write(system, prompt):
                return choice.writer.ask(prompt, system=system, schema=SCHEMA, max_tokens=12000)

        def read(text):
            return shape(json.loads(text, strict=False))

        answer = (write or _ask)(system, material)
        value = read(answer)
        if choice:
            value = choice.polish(answer, value, material, system, read, schema=SCHEMA, max_tokens=12000)
        return value
    except Exception as error:   # 모델 오류 내용은 화면에 보내지 않는다
        print('carousel failed:', type(error).__name__, file=sys.stderr)
        raise Error(BAD_ANSWER, 502)
