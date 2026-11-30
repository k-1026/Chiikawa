"""동작 시간표 확인과 영상 생성 지시문(영어) 조립.
시간표는 남의 영상에서 모델이 만든 글이라 믿지 않는다. 정해진 항목만 골라 한 줄로 만들고 길이를 자른다."""
import math
import re
from pathlib import Path

CHARACTER_DIR = Path(__file__).resolve().parent.parent / 'ai_v06' / 'character'
NAMES = {'daekimi': 'Daekimi', 'oejimong': 'Oejimong'}
CLIP_SEC, MIN_CLIP_SEC = 15, 4
TEXT_LIMIT = 300
FIXED_BAN = 'No captions, no logos, no on-screen text, no humans.'
ACTION_FIELDS = ('position', 'arms', 'legs', 'head', 'body', 'expression')


def _object(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties)}


_STRING, _NUMBER = {'type': 'string'}, {'type': 'number'}
SCHEMA = _object({
    'duration_sec': _NUMBER, 'aspect': _STRING, 'place': _STRING, 'colors': _STRING, 'mood': _STRING,
    'people_count': {'type': 'integer'},
    'segments': {'type': 'array', 'items': _object({
        'start': _NUMBER, 'end': _NUMBER, 'camera': _STRING, 'transition': _STRING,
        'actors': {'type': 'array', 'items': _object(dict({'slot': {'type': 'string', 'enum': ['left', 'right', 'solo']}},
                                                         **{k: _STRING for k in ACTION_FIELDS}))}})},
    'difficulty': {'type': 'string', 'enum': ['simple', 'may_differ']},
})


def check(value, schema=SCHEMA, path='timeline'):
    """SCHEMA 가 쓰는 규칙만 검사한다. 틀리면 ValueError."""
    kind = schema['type']
    if kind == 'object':
        if not isinstance(value, dict) or any(k not in value for k in schema['required']):
            raise ValueError(path)
        for k in schema['required']:
            check(value[k], schema['properties'][k], path + '.' + k)
    elif kind == 'array':
        if not isinstance(value, list):
            raise ValueError(path)
        for item in value:
            check(item, schema['items'], path)
    elif kind == 'string':
        if not isinstance(value, str):
            raise ValueError(path)
    else:
        if isinstance(value, bool) or not isinstance(value, int if kind == 'integer' else (int, float)) or not math.isfinite(value):
            raise ValueError(path)
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError(path)
    return value


def picked(character):
    return ['daekimi', 'oejimong'] if character == 'both' else [character]


def images(character):
    """대키미를 먼저 올린다. 지시문 끝의 번호 설명과 순서가 같아야 한다."""
    return [CHARACTER_DIR / (key + '_board.png') for key in picked(character)]


def clip_duration(timeline):
    longest = max([timeline['duration_sec']] + [s['end'] for s in timeline['segments']])
    return min(max(math.ceil(longest), MIN_CLIP_SEC), CLIP_SEC)


def _rules(character):
    text = (CHARACTER_DIR / 'rules_v01.md').read_text(encoding='utf-8')
    marked = re.sub(r'<!--.*?-->', '\0', text, flags=re.DOTALL)
    marked = re.sub(r'^[ \t]*\0[ \t\0]*(?:\n|$)', '', marked, flags=re.MULTILINE).replace('\0', '').strip()
    if character == 'both':
        return marked
    # 고르지 않은 캐릭터의 생김새 설명은 빼고, 나오지 말라고 적는다
    other = NAMES['oejimong' if character == 'daekimi' else 'daekimi']
    blocks = [b for b in re.split(r'\n\s*\n', marked) if b.split('\n')[0].strip() != other]
    return '\n\n'.join(blocks) + '\n\nOnly %s appears in this video. Do not show %s.' % (NAMES[character], other)


def _clean(text):
    return ' '.join(text.split())[:TEXT_LIMIT]


def _roles(character, people):
    if people < 1:
        raise ValueError('no performer')
    central = 'Follow only the two central performers. ' if people > 2 else ''
    if character != 'both':
        name = NAMES[character]
        who = 'the single performer' if people == 1 else 'the performer who starts on the left of the screen'
        return central + '%s performs the actions of %s.' % (name, who)
    if people == 1:
        return 'Daekimi and Oejimong side by side perform the same actions as the single performer.'
    return central + ('Daekimi performs the actions of the performer who starts on the left of the screen. '
                      'Oejimong performs the actions of the performer who starts on the right of the screen.')


def _actor_name(character, people, slot):
    if character != 'both':
        return NAMES[character] if people == 1 or slot in ('left', 'solo') else None
    if people == 1 or slot == 'solo':
        return 'Daekimi and Oejimong'
    return NAMES['daekimi' if slot == 'left' else 'oejimong']


def _segments(character, timeline):
    lines = []
    for segment in timeline['segments']:
        start, end = (round(min(max(segment[k], 0), CLIP_SEC), 1) for k in ('start', 'end'))
        if end <= start:
            continue
        camera = _clean(segment['camera'])
        lines.append('%.1f-%.1fs' % (start, end) + (' camera: ' + camera if camera else ''))
        for actor in segment['actors']:
            name = _actor_name(character, timeline['people_count'], actor['slot'])
            actions = '; '.join('%s: %s' % (k, _clean(actor[k])) for k in ACTION_FIELDS if _clean(actor[k]))
            if name and actions:
                lines.append('- %s: %s' % (name, actions))
        if _clean(segment['transition']):
            lines.append('transition to next: ' + _clean(segment['transition']))
    if not lines:
        raise ValueError('no segments')
    return lines


def reference_line(character):
    parts = ['Reference image %d shows %s.' % (i, NAMES[key]) for i, key in enumerate(picked(character), 1)]
    return ' '.join(parts + (['Never mix their features.'] if len(parts) > 1 else []))


def build(timeline, character):
    # 길이 제한을 모르므로, 뒤가 잘려도 남도록 고정 규칙·참고 이미지 설명을 동작 구간보다 앞에 둔다
    return '\n\n'.join([
        _rules(character), reference_line(character), _roles(character, timeline['people_count']), FIXED_BAN,
        '\n'.join('%s: %s' % (label, _clean(timeline[k])) for label, k in (('Place', 'place'), ('Colors', 'colors'), ('Mood', 'mood'))),
        '\n'.join(_segments(character, timeline))])
