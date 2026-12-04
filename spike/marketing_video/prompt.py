"""동작 시간표와 캐릭터 고정 규칙으로 영상 생성 지시문(영어)을 만든다 (설계 4.2).

시간표는 영상에서 모델이 만든 글이라 믿지 않는다. 정해진 항목만 골라 넣고,
자유 글은 한 줄로 만든 뒤 길이를 자른다.
"""
from __future__ import annotations

import math
import re

from spike.marketing_video.analyze import CLIP_SEC

MIN_CLIP_SEC = 4
TEXT_LIMIT = 300
FIXED_BAN = 'No captions, no logos, no on-screen text, no humans.'

_ACTION_FIELDS = ('position', 'arms', 'legs', 'head', 'body', 'expression')
_BOTH = 'Daekimi and Oejimong'
_SLOT_NAMES = {'left': 'Daekimi', 'right': 'Oejimong', 'solo': _BOTH}
_PAIR_ROLES = (
    'Daekimi performs the actions of the performer who starts on the left of the screen. '
    'Oejimong performs the actions of the performer who starts on the right of the screen.'
)


def clip_duration(seconds: float, segments: list = ()) -> int:
    """duration_sec 와 구간 끝 시각 중 긴 것을 4~15초 정수로 맞춘다."""
    longest = max([seconds, *(segment['end'] for segment in segments)])
    return min(max(math.ceil(longest), MIN_CLIP_SEC), CLIP_SEC)


def reference_line(daekimi: int, oejimong: int) -> str:
    """올린 순서(대키미 먼저)대로 참고 이미지 번호와 캐릭터를 잇는 문장."""
    def part(first: int, count: int, name: str) -> str:
        numbers = ', '.join(str(number) for number in range(first, first + count))
        noun, verb = ('image', 'shows') if count == 1 else ('images', 'show')
        return f'Reference {noun} {numbers} {verb} {name}.'

    return ' '.join((part(1, daekimi, 'Daekimi'), part(daekimi + 1, oejimong, 'Oejimong'),
                     'Never mix their features.'))


def _clean(text: str) -> str:
    # split() 은 \r, \n, \u2028 같은 줄바꿈도 모두 나눈다.
    return ' '.join(text.split())[:TEXT_LIMIT]


def _strip_comments(rules: str) -> str:
    marked = re.sub(r'<!--.*?-->', '\0', rules, flags=re.DOTALL)
    # 주석만 있던 줄은 줄째 지우고, 글 옆의 주석은 주석만 지운다.
    marked = re.sub(r'^[ \t]*\0[ \t\0]*(?:\n|$)', '', marked, flags=re.MULTILINE)
    return marked.replace('\0', '').strip()


def _roles(people: int) -> str:
    if people < 1:
        raise ValueError('사람이 없는 영상은 지원하지 않습니다')
    if people == 1:
        return f'{_BOTH} side by side perform the same actions as the single performer.'
    if people == 2:
        return _PAIR_ROLES
    return f'Follow only the two central performers. {_PAIR_ROLES}'


def _segment_lines(segments: list, people: int) -> list:
    lines = []
    for segment in segments:
        # 지시문에 적는 자릿수(.1f)로 맞춘 뒤 비교해야 길이 0 구간이 남지 않는다.
        start, end = (round(min(max(segment[key], 0), CLIP_SEC), 1) for key in ('start', 'end'))
        if end <= start:  # CLIP_SEC 뒤에서 시작하는 구간도 여기서 빠진다
            continue
        camera = _clean(segment['camera'])  # 빈 항목은 이름도 적지 않는다
        lines.append(f'{start:.1f}-{end:.1f}s' + (f' camera: {camera}' if camera else ''))
        for actor in segment['actors']:
            name = _SLOT_NAMES.get(actor['slot'])
            if name is None:
                continue
            if people == 1:
                name = _BOTH
            values = ((field, _clean(actor[field])) for field in _ACTION_FIELDS)
            actions = '; '.join(f'{field}: {value}' for field, value in values if value)
            if actions:
                lines.append(f'- {name}: {actions}')
        transition = _clean(segment['transition'])
        if transition:
            lines.append(f'transition to next: {transition}')
    if not lines:
        raise ValueError(f'앞 {CLIP_SEC}초 안에 쓸 수 있는 구간이 없습니다')
    return lines


def build_prompt(timeline: dict, rules: str) -> str:
    people = timeline['people_count']
    blocks = [
        _strip_comments(rules),
        _roles(people),
        FIXED_BAN,  # 길이 제한을 모르므로, 뒤가 잘려도 남도록 구간보다 앞에 둔다
        '\n'.join(f'{label}: {_clean(timeline[key])}' for label, key in
                  (('Place', 'place'), ('Colors', 'colors'), ('Mood', 'mood'))),
        '\n'.join(_segment_lines(timeline['segments'], people)),
    ]
    return '\n\n'.join(blocks)
