"""트렌디 카드뉴스(시뮬레이션): Claude 가 장 구성·문구·캐릭터 연출·말풍선을 정하고, 그림은 GPT(내 ChatGPT 계정)가 그린다.
GPT 를 못 쓰면(한도·로그인) 공식 표정·자세 시트에서 잘라 둔 24자세와 코드로 그린 말풍선으로 대신한다.
카드 양식(파스텔 배경·큰 손글씨풍 제목·알약 목록·2x2 칸·가격 강조·마무리)은 HTML 로 만들고 Chrome 으로 1080x1350 PNG 를 찍는다.
글자는 언제나 코드가 올린다(그림 AI 는 한글을 자주 틀린다)."""
import base64
import html
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from auth_v06 import Error

ROOT = Path(__file__).resolve().parents[1]
AGENT = ROOT / 'image_agent'
FONTS = AGENT / 'design' / 'fonts'
REFS = (ROOT / 'assets_v06' / 'mascot_refs' / 'daekimi_sheet.jpg', ROOT / 'assets_v06' / 'mascot_refs' / 'oejimong_sheet.jpg')
W, H = 1080, 1350
# 함께 나오는 손님 캐릭터: 입력 칸 어디든 이름(또는 회사 이름)을 적으면 모든 장에 나온다.
# GPT 장면 장은 그림 AI 에 참고 그림과 함께 넘겨 축제 배경 전체로 그리고, 나머지 장은 잘라 둔 그림(cut)을 대키미·외지몽 옆에 세운다.
GUESTS = {
    '원스터': {'names': ('원스터', '윈스터', 'onester', 'cj'), 'ref': ROOT / 'assets_v06' / 'mascot_refs' / 'onester.png',
               'cut': ROOT / 'assets_v06' / 'mascot_refs' / 'onester_cut.png',
               'look': '하얀 알약(캡슐) 모양 몸, 점 두 개 눈과 웃는 입, 몸통에 위에서부터 파랑·빨강·연두·짙은 회색 네 줄 띠, 하얀 팔다리',
               # GPT 장면 장(표지·강조·마무리)마다 그릴 곳
               'scenes': {'cover': '축제장 입구에서 셋이 반갑게 만나 함께 걸어 들어간다',
                          'highlight': 'CJ 이벤트존 부스 앞에서 원스터가 대키미·외지몽에게 이벤트를 소개한다(부스에 글자는 넣지 않는다)',
                          'closing': '대구 10미 맛집거리 먹거리 부스에서 셋이 납작만두·떡볶이 같은 대구 음식을 맛있게 먹는다'}},
}
LAYOUTS = ('cover', 'explain', 'list', 'grid', 'highlight', 'closing')
THEMES = {
    'lemon': {'bg': '#fff4bf', 'bg2': '#ffe98a', 'line': 'rgba(240,190,60,.22)', 'ink': '#2a2418', 'accent': '#1f6fd1', 'accent2': '#35a845', 'box': '#fffdf3', 'pattern': 'stripe'},
    'mint': {'bg': '#e4f6d9', 'bg2': '#c8ecb7', 'line': 'rgba(90,170,90,.18)', 'ink': '#1f2a1c', 'accent': '#1f6fd1', 'accent2': '#e8743b', 'box': '#fbfff8', 'pattern': 'grid'},
    'sky': {'bg': '#e2f0ff', 'bg2': '#c9e2ff', 'line': 'rgba(60,130,220,.16)', 'ink': '#14233b', 'accent': '#ff6b8b', 'accent2': '#1f6fd1', 'box': '#ffffff', 'pattern': 'dots'},
}
STICKERS = ('heart', 'stack', 'badge', 'pill', 'burst', 'box')
# GPT 가 한 번 그려 둔 고정 양식(표지·내용·마무리). 매번 바뀌는 것은 바깥 배경색·내용·캐릭터뿐이다.
TEMPLATES = ROOT / 'assets_v06' / 'cardnews_templates'
COLORS = {'blue': '#2d5be3', 'coral': '#ff6b5e', 'green': '#1fa36b', 'purple': '#7357e6', 'orange': '#ff8a1f', 'pink': '#f25c9a'}
FAILED = '트렌디 카드뉴스를 만들지 못했어요. 잠시 후 다시 눌러 주세요.'
STICKER_CACHE = ROOT / '.runtime' / 'trendy_stickers'   # GPT 가 한 번 그린 말풍선 세트를 계속 다시 쓴다(이미지 한도를 아낀다)


def gpt_scene_count():
    """한 번 만들 때 GPT 로 새로 그릴 장면 수(표지·강조·마무리 순). 나머지 장은 공식 자세. LOCAL_GPT_SCENES 로 바꾼다."""
    raw = os.environ.get('LOCAL_GPT_SCENES', '3').strip()
    return int(raw) if raw.isdigit() else 3


def scene_slots(slides, limit):
    """GPT 장면을 쓸 장 번호: 표지 → 마무리 → 강조(highlight) → 나머지 순으로 limit 개."""
    order = [0, len(slides) - 1] + [i for i, s in enumerate(slides) if s['layout'] == 'highlight'] + list(range(len(slides)))
    out = []
    for i in order:
        if i not in out and 0 <= i < len(slides):
            out.append(i)
    return sorted(out[:limit])


def poses():
    """공식 시트에서 잘라 둔 자세(투명 PNG). {id: {character, name, tags, path}}"""
    out = {}
    for item in json.loads((AGENT / 'design' / 'assets' / 'mascots' / 'library.json').read_text(encoding='utf-8')):
        path = AGENT / item['file']
        if item['id'][:7] in ('daekimi', 'oejimon') and path.exists() and '/inputs/' not in str(path):
            out[item['id']] = {'character': item['character'], 'name': item['name'], 'tags': item.get('tags', []), 'path': path}
    return out


# ------------------------------------------------------------------ 1. Claude 기획
SCHEMA = {'type': 'object', 'required': ['theme', 'slides', 'caption'], 'properties': {
    'theme': {'type': 'string', 'enum': list(THEMES)},
    'color': {'type': 'string', 'enum': ['blue', 'coral', 'green', 'purple', 'orange', 'pink']},
    'caption': {'type': 'string'},
    'decor': {'type': 'array', 'minItems': 6, 'maxItems': 6, 'items': {'type': 'string'}},
    'slides': {'type': 'array', 'minItems': 6, 'maxItems': 8, 'items': {'type': 'object', 'required': ['layout', 'title', 'chars'], 'properties': {
        'layout': {'type': 'string', 'enum': list(LAYOUTS)},
        'kicker': {'type': 'string'}, 'title': {'type': 'string'}, 'accent': {'type': 'string'}, 'body': {'type': 'string'},
        'items': {'type': 'array', 'items': {'type': 'string'}}, 'banner': {'type': 'string'},
        'value': {'type': 'string'}, 'value_sub': {'type': 'string'}, 'button': {'type': 'string'},
        'scene': {'type': 'string'},
        'chars': {'type': 'array', 'minItems': 1, 'maxItems': 2, 'items': {'type': 'object', 'required': ['pose'], 'properties': {'pose': {'type': 'string'}}}},
        'stickers': {'type': 'array', 'maxItems': 2, 'items': {'type': 'object', 'required': ['shape', 'text', 'who'], 'properties': {
            'shape': {'type': 'string', 'enum': list(STICKERS)}, 'text': {'type': 'string'}, 'who': {'type': 'string', 'enum': ['대키미', '외지몽']}}}}}}}}}

SYSTEM = """너는 인스타그램 카드뉴스 기획자다. 요즘 유행하는 귀엽고 정보가 한눈에 들어오는 카드뉴스(파스텔 배경, 큰 손글씨풍 제목, 캐릭터, 알약 모양 목록)를 6~8장으로 기획한다.
반드시 지킬 것:
- 입력에 적힌 사실(날짜·장소·요금·방법)만 쓴다. 없는 숫자·시간·인원·이벤트를 지어내지 않는다. 모르면 그 장을 만들지 않는다.
- 장 형식(layout): cover(표지, 1장째) → explain(무엇인가요?) → list(이런 분께/준비물 등 3~4줄) → grid(2x2 주요 활동·정보 4칸) → highlight(핵심 숫자·날짜·무료 강조) → closing(마지막, 저장·방문 유도). 형식은 섞어 써도 되지만 첫 장은 cover, 마지막은 closing.
- title: 짧고 리듬감 있게. 한 줄 7자 안팎, 최대 2줄(줄바꿈은 \\n). accent: title 안에서 색으로 강조할 낱말 하나(그대로 들어 있어야 함).
- kicker: 제목 위 작은 한 줄(14자 이내). body: 2~3줄, 줄당 20자 안팎. items: list 는 3~4개(각 16자 이내), grid 는 정확히 4개(각 9자 이내).
- banner: grid 아래 알약 한 줄(18자 이내). value: highlight 의 큰 글자(8자 이내, 예: '무료', '10.3~10.5'), value_sub: 그 아래 작은 설명, button: 알약 버튼 글(12자 이내).
- chars: 그 장에 나올 캐릭터 자세 1~2개. 아래 자세 목록의 id 만 쓰고, 장 내용·감정에 맞게 고른다. 같은 자세를 되도록 반복하지 않는다. 표지·마무리는 두 캐릭터를 함께.
- scene: 그 장의 캐릭터 연출을 한 문장으로(자세·표정·행동). 그림 AI 에 줄 설명이다. 글자·말풍선은 넣지 않는다.
- stickers: 장마다 0~2개의 아주 짧은 감탄 말풍선(2~5자, 예: '네!', '귀엽다', '최고!', '신나!'). who 는 말하는 캐릭터.
  대키미는 대구 사투리를 써도 되고(예: '억수로 좋다!', '와 대단하데이'), 외지몽은 반드시 표준어만 쓴다(사투리 말끝·단어 금지).
- '대사투' 세 글자는 그대로 쓴다. 할매 말투·지역 비하 표현은 쓰지 않는다.
- caption: 게시 글(첫 줄에 날짜·장소 같은 핵심, 3~5문단, 마지막에 해시태그 3~5개). 외지몽의 말을 넣는다면 표준어.
- theme: lemon(노랑)/mint(연두)/sky(하늘) 중 내용 분위기에 맞게 하나.
- color: 카드 바깥 배경색. blue/coral/green/purple/orange/pink 중 내용 분위기에 맞게 하나(가을 축제면 orange·coral 도 좋다).
- decor: 카드 가장자리에 흩뿌릴 작은 소품 그림 6개(주제·계절에 맞는 사물, 예: '단풍잎', '은행잎', '도토리', '마이크', '음표', '반짝이 별'). 글자·숫자·사람·로고는 안 된다."""


def guests(fields):
    """입력에 이름이 적힌 손님 캐릭터(순서 유지)."""
    text = ' '.join(str(v) for v in fields.values() if v).lower()
    return [k for k, g in GUESTS.items() if any(n.lower() in text for n in g['names']) and g['ref'].exists()]


def guest_note(names):
    """손님이 있을 때 Claude 에게 덧붙이는 연출 지시."""
    if not names:
        return ''
    who = ', '.join(names)
    return ('\n\n[함께 나오는 손님 캐릭터: %s]\n'
            '- 대키미·외지몽과 함께 축제를 찾아와 돌아다니는 손님이다. 손님은 표준어만 쓴다.\n'
            '- 손님은 모든 장에 함께 나온다. chars 는 자세 목록의 대키미·외지몽 id 만 쓴다(손님 그림은 따로 붙인다).\n'
            '- 강조(highlight) 장을 꼭 1장 넣어 입력에 적힌 CJ 이벤트(이벤트존·참여 방법)를 알린다. 입력에 없는 이벤트 내용은 지어내지 않는다.\n'
            '- 표지·강조·마무리 장은 그림 AI 가 축제 장면을 카드 배경 전체로 그린다'
            '(표지: 축제장에서 셋이 함께 걷기, 강조: CJ 이벤트존, 마무리: 대구 10미 맛집거리에서 함께 음식 먹기). '
            '그 장들의 scene 에는 그 장면 속 셋의 행동·표정을 한 문장으로 쓴다.' % who)


def plan(fields, model):
    lines = ['%s: %s' % (k, v) for k, v in fields.items() if v]
    pose_list = '\n'.join('- %s (%s, %s: %s)' % (i, p['character'], p['name'], ','.join(p['tags'])) for i, p in poses().items())
    prompt = '[알릴 내용]\n' + '\n'.join(lines) + '\n\n[자세 목록]\n' + pose_list + guest_note(guests(fields))
    text = model.ask(prompt, system=SYSTEM, schema=SCHEMA, timeout=300)
    try:
        data = json.loads(text)
    except ValueError:
        raise Error(FAILED, 502) from None
    out = clean_plan(data)
    out['guests'] = guests(fields)
    return out


DIALECT = ('온나', '오이소', '하이소', '데이', '억수로', '마카', '단디', '머꼬', '아이가', '카이', '맞나', '있나', '쫌', '와카노', '했나', '한다이', '그라', '머라카', '가가')


def _dialect(text):
    t = text.replace(' ', '')
    return any(m in t for m in DIALECT) or t.rstrip('!?~.').endswith('노')


def clean_plan(data):
    """AI 가 낸 기획을 화면에 안전한 모양으로 다듬는다(빠진 칸·없는 자세·긴 글)."""
    library = poses()
    theme = data.get('theme') if data.get('theme') in THEMES else 'lemon'
    slides = []
    for raw in (data.get('slides') or [])[:8]:
        if not isinstance(raw, dict):
            continue
        s = {k: str(raw.get(k) or '').strip() for k in ('layout', 'kicker', 'title', 'accent', 'body', 'banner', 'value', 'value_sub', 'button', 'scene')}
        s['layout'] = s['layout'] if s['layout'] in LAYOUTS else 'explain'
        s['items'] = [str(x).strip()[:24] for x in (raw.get('items') or []) if str(x).strip()][:4]
        if s['layout'] == 'grid' and len(s['items']) < 4:
            s['layout'] = 'list' if len(s['items']) >= 2 else 'explain'
        if s['layout'] == 'list' and len(s['items']) < 2:
            s['layout'] = 'explain'
        if s['layout'] == 'highlight' and not s['value']:
            s['layout'] = 'explain'
        s['chars'] = [c['pose'] for c in (raw.get('chars') or []) if isinstance(c, dict) and c.get('pose') in library][:2]
        if not s['chars']:
            s['chars'] = ['daekimi_01']
        s['stickers'] = [{'shape': st.get('shape') if st.get('shape') in STICKERS else 'pill', 'text': str(st.get('text') or '').strip()[:7],
                          'who': st.get('who') if st.get('who') in ('대키미', '외지몽') else '대키미'}
                         for st in (raw.get('stickers') or []) if isinstance(st, dict) and str(st.get('text') or '').strip()][:2]
        for st in s['stickers']:   # 외지몽은 표준어만: 사투리 말풍선은 대키미의 말로 돌린다
            if st['who'] == '외지몽' and _dialect(st['text']):
                st['who'] = '대키미'
        slides.append(s)
    if len(slides) < 3:
        raise Error(FAILED, 502)
    slides[0]['layout'], slides[-1]['layout'] = 'cover', 'closing'
    decor = [str(x).strip()[:12] for x in (data.get('decor') or []) if str(x).strip()][:6]
    while len(decor) < 6:
        decor.append(['단풍잎', '반짝이 별', '은행잎', '작은 하트', '구름', '꽃'][len(decor)])
    color = data.get('color') if data.get('color') in COLORS else 'blue'
    return {'theme': theme, 'color': color, 'slides': slides, 'caption': str(data.get('caption') or '').strip()[:2200], 'decor': decor}


# ------------------------------------------------------------------ 2. 그림 (GPT, 안 되면 공식 자세)
def _cutout(jpeg_b64):
    import sys
    sys.path.insert(0, str(AGENT))
    from core.cutout import remove_white_bg
    from PIL import Image
    im = remove_white_bg(Image.open(io.BytesIO(base64.b64decode(jpeg_b64))))
    box = im.getbbox()
    if box:
        im = im.crop(box)
    out = io.BytesIO()
    im.save(out, 'PNG')
    return out.getvalue()


def gpt_scene(slide, painter):
    """GPT 가 그 장의 캐릭터 장면을 흰 배경에 그린다 → 배경을 따서 투명 PNG."""
    names = sorted({poses()[p]['character'] for p in slide['chars']})
    prompt = ('첨부한 두 장은 공식 캐릭터 디자인 시트다. 대키미(하늘색 고양이, 분홍 꼬리 리본)와 외지몽(초록 강아지형 외계인, 더듬이 2개)의 '
              '생김새·색·비율·질감은 시트와 똑같이 유지하고, 자세와 표정만 새로 그린다.\n'
              '등장: %s. 장면: %s\n전신이 다 보이게 그린다. 배경은 완전한 흰색(#FFFFFF) 단색이고 그림자·바닥·소품·글자·말풍선은 넣지 않는다. 정사각형.'
              % (', '.join(names), slide['scene'] or '반갑게 인사하는 모습'))
    return _cutout(painter(prompt, refs=REFS))


def gpt_backdrop(slide, guest_names, painter):
    """손님이 있을 때: 대키미·외지몽·손님이 축제장을 함께 돌아다니는 장면을 카드 배경 전체(세로 4:5)로 그린다. JPEG 바이트."""
    refs = list(REFS) + [GUESTS[g]['ref'] for g in guest_names]
    looks = ' '.join('%s(%s)' % (g, GUESTS[g]['look']) for g in guest_names)
    place = next((GUESTS[g]['scenes'].get(slide['layout']) for g in guest_names if GUESTS[g]['scenes'].get(slide['layout'])),
                 '셋이 함께 축제장을 걸어 다니며 구경한다')
    prompt = ('첨부한 그림은 순서대로 대키미 디자인 시트, 외지몽 디자인 시트, %s 그림이다. '
              '대키미(하늘색 고양이, 분홍 꼬리 리본), 외지몽(초록 강아지형 외계인, 더듬이 2개), %s의 생김새·색·비율은 첨부 그림과 똑같이 유지한다.\n'
              '장소: 대사투! 페스티벌 밤 축제장(먹거리 부스, 줄 조명, 멀리 야외 무대). 장면: %s. %s\n'
              '세로 4:5 구도. 캐릭터 셋은 화면 아래쪽 절반에 전신이 다 보이게 둔다. 위쪽 45%%는 밤하늘·줄 조명처럼 단순하게 비워 둔다(글자를 올릴 자리).\n'
              '그림 안에 글자·간판 글씨·숫자·로고·말풍선은 절대 넣지 않는다. 귀엽고 밝은 일러스트풍.'
              % (', '.join(guest_names), looks, place, slide['scene'] or ''))
    return base64.b64decode(painter(prompt, refs=refs))


STICKER_PROMPT = ('귀엽고 트렌디한 카드뉴스용 "빈 말풍선 스티커" 6개를 한 장에 3열×2행으로 그린다. 각 스티커는 서로 떨어져 있고 칸 가운데에 둔다.\n'
                  '순서(왼쪽 위부터): 1) 빨강→분홍 그라데이션 하트, 2) 주황·노랑·분홍 둥근 말풍선 3개 묶음, 3) 하늘색→노랑 타원 말풍선(위에 작은 노란 배지), '
                  '4) 분홍 둥근 말풍선 2개 겹침(꼬리 있음), 5) 노란 별 터짐 모양(폭발 말풍선), 6) 보라→분홍 그라데이션 팔각 상자(위에 작은 노란 타원).\n'
                  '스타일: 굵은 검은 외곽선, 부드러운 그라데이션, 살짝 광택, 만화풍. 말풍선 안은 비워 둔다(글자·숫자·기호 절대 없음).\n'
                  '배경은 완전한 흰색(#FFFFFF) 단색, 그림자 없음. 가로로 긴 3:2 비율.')
# 글자를 올릴 자리(스티커 상자 안의 비율): 가운데 x, 가운데 y, 글자 칸 너비
TEXT_SPOT = {'heart': (.5, .42, .56), 'stack': (.62, .48, .40), 'badge': (.5, .62, .66), 'pill': (.62, .70, .44), 'burst': (.5, .52, .50), 'box': (.5, .64, .68)}


def gpt_decor(names, painter):
    """GPT 가 그린 작은 소품 6개(3x2) → [투명 PNG]."""
    from PIL import Image
    prompt = ('카드뉴스 가장자리에 흩뿌릴 귀여운 소품 그림 6개를 한 장에 3열×2행으로 그린다. 각 그림은 서로 떨어져 칸 가운데에 둔다.\n'
              '그릴 것(왼쪽 위부터): %s.\n스타일: 굵은 검은 외곽선, 파스텔 색, 단순하고 귀여운 손그림 스티커 느낌. 글자·숫자·사람·로고 없음.\n'
              '배경은 완전한 흰색(#FFFFFF) 단색, 그림자 없음. 가로로 긴 3:2 비율.' % ', '.join(names))
    sheet = Image.open(io.BytesIO(base64.b64decode(painter(prompt))))
    w, h = sheet.size
    out = []
    for i in range(6):
        cell = sheet.crop((w * (i % 3) // 3, h * (i // 3) // 2, w * (i % 3 + 1) // 3, h * (i // 3 + 1) // 2))
        buf = io.BytesIO()
        cell.convert('RGB').save(buf, 'JPEG', quality=95)
        out.append(_cutout(base64.b64encode(buf.getvalue()).decode()))
    return out


def gpt_stickers(painter, cache=None):
    """GPT 가 그린 빈 말풍선 시트(3x2) → {모양: 투명 PNG}. 저장해 둔 세트가 있으면 그것을 쓴다."""
    cache = STICKER_CACHE if cache is None else cache
    saved = {shape: cache / (shape + '.png') for shape in STICKERS}
    if all(f.exists() for f in saved.values()):
        return {shape: f.read_bytes() for shape, f in saved.items()}
    from PIL import Image
    sheet = Image.open(io.BytesIO(base64.b64decode(painter(STICKER_PROMPT))))
    w, h = sheet.size
    out = {}
    for i, shape in enumerate(STICKERS):
        cell = sheet.crop((w * (i % 3) // 3, h * (i // 3) // 2, w * (i % 3 + 1) // 3, h * (i // 3 + 1) // 2))
        buf = io.BytesIO()
        cell.convert('RGB').save(buf, 'JPEG', quality=95)
        out[shape] = _cutout(base64.b64encode(buf.getvalue()).decode())
    cache.mkdir(parents=True, exist_ok=True)
    for shape, png in out.items():
        saved[shape].write_bytes(png)
    return out


def art_for(plan_data, painter=None, report=None):
    """장마다 캐릭터 그림 목록과 말풍선. GPT 가 되면 장면·말풍선 시트를 동시에 그리고, 못 그린 것은 공식 자세·코드 말풍선으로.
    (쓴 것 'gpt'|'library', [[png 바이트]], {모양: png})"""
    library = poses()
    out = [None] * len(plan_data['slides'])
    used, stickers = 'library', {}
    if painter:
        guest_names = plan_data.get('guests') or []

        def one(i):
            try:
                if guest_names:   # 손님이 있으면 장면 전체를 배경으로({'scene': JPEG})
                    return i, {'scene': gpt_backdrop(plan_data['slides'][i], guest_names, painter)}
                return i, gpt_scene(plan_data['slides'][i], painter)
            except Exception as e:
                print('trendy gpt scene failed: ' + type(e).__name__, flush=True)
                return i, None

        def sheet():
            try:
                return gpt_stickers(painter)
            except Exception as e:
                print('trendy gpt stickers failed: ' + type(e).__name__, flush=True)
                return {}
        def decor():
            if templates_ready():   # GPT 고정 양식을 쓰면 장식 소품은 필요 없다(이미지 한도를 아낀다)
                return []
            try:
                return gpt_decor(plan_data.get('decor') or [], painter)
            except Exception as e:
                print('trendy gpt decor failed: ' + type(e).__name__, flush=True)
                return []
        with ThreadPoolExecutor(3) as ex:
            sticker_job, decor_job = ex.submit(sheet), ex.submit(decor)
            for i, png in ex.map(one, scene_slots(plan_data['slides'], gpt_scene_count())):
                if png:
                    out[i], used = (png if isinstance(png, dict) else [png]), 'gpt'
                if report:
                    report({'done': 2, 'total': 4})
            stickers = sticker_job.result()
            plan_data['decor_art'] = decor_job.result()
    for i, s in enumerate(plan_data['slides']):
        if out[i] is None:   # 공식 자세 + 손님(잘라 둔 그림)
            out[i] = [library[p]['path'].read_bytes() for p in s['chars']] + \
                     [GUESTS[g]['cut'].read_bytes() for g in plan_data.get('guests') or [] if GUESTS[g]['cut'].exists()]
    return used, out, stickers


# ------------------------------------------------------------------ 3. 카드 양식
def _font_css():
    faces = {'Jua': 'Jua-Regular.ttf', 'Gaegu': 'Gaegu-Bold.ttf', 'BlackHan': 'BlackHanSans-Regular.ttf', 'DoHyeon': 'DoHyeon-Regular.ttf'}
    return ''.join("@font-face{font-family:'%s';src:url('%s')}" % (k, (FONTS / v).as_uri()) for k, v in faces.items())


def _e(text):
    return html.escape(text or '')


def _lines(text):
    return [l.strip() for l in (text or '').replace('\\n', '\n').split('\n') if l.strip()][:2]


def _fit(text, base, width=940):
    """가장 긴 줄이 칸에 들어가도록 글자 크기를 줄인다(한글 한 글자 ≈ 1em)."""
    longest = max([len(l) for l in _lines(text)] or [1])
    return min(base, int(width / (longest * 0.98)))


def _title(text, accent):
    lines = _lines(text)
    out = []
    for line in lines:
        safe = _e(line)
        if accent and accent in line:
            safe = safe.replace(_e(accent), '<span class="ac">%s</span>' % _e(accent), 1)
        out.append(safe)
    return '<br>'.join(out)


def _img(png):
    return 'data:image/png;base64,' + base64.b64encode(png).decode()


BUBBLE_COLORS = {'heart': '#ffd1e0', 'stack': '#fff1a8', 'badge': '#d6ecff', 'pill': '#ffffff', 'burst': '#ffe14d', 'box': '#e7dcff'}


def bubble(shape, text, rot=0, tail='left'):
    """요즘 카드뉴스식 말풍선: 글자에 딱 맞는 크기, 파스텔 단색 + 검은 테두리 + 흰 다이컷 외곽선 + 살짝 그림자.
    모양(shape)마다 색·꾸밈만 바뀐다(burst 는 별 터짐, heart 는 작은 하트 장식)."""
    t = _e(text)
    size = 52 if len(text) <= 4 else 46 if len(text) <= 6 else 40
    color = BUBBLE_COLORS.get(shape, '#ffffff')
    if shape == 'burst':
        return ('<div class="bub burst" style="transform:rotate(%ddeg)"><svg viewBox="0 0 100 100" preserveAspectRatio="none">'
                '<polygon points="50,2 60,22 82,10 76,34 98,40 78,56 92,78 66,74 60,98 48,78 30,96 28,72 4,76 20,56 2,38 26,32 18,8 40,22" '
                'fill="%s" stroke="#1d1d1d" stroke-width="2.6" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'
                '<span style="font-size:%dpx">%s</span></div>' % (rot, color, size, t))
    deco = '<i class="heartdot">♥</i>' if shape == 'heart' else '<i class="spark">✦</i>' if shape in ('badge', 'box') else ''
    return ('<div class="bub %s tail-%s" style="transform:rotate(%ddeg);background:%s"><span style="font-size:%dpx">%s</span>%s</div>'
            % (shape, tail, rot, color, size, t, deco))


def sticker_img(png, shape, text, rot=0, width=300):
    """GPT 가 그린 말풍선 위에 글자를 올린다."""
    from PIL import Image
    w0, h0 = Image.open(io.BytesIO(png)).size
    h = int(width * h0 / max(1, w0))
    cx, cy, tw = TEXT_SPOT.get(shape, (.5, .5, .6))
    size = max(34, min(60, int(width * tw / max(1, len(text)) / 0.86)))
    color = 'color:#fff;-webkit-text-stroke:2px #1d1d1d' if shape in ('heart', 'box') else 'color:#1d1d1d'
    return ('<div class="stk" style="width:%dpx;height:%dpx;transform:rotate(%ddeg)"><img src="%s" style="position:absolute;inset:0;width:100%%;height:100%%">'
            '<span style="position:absolute;left:%dpx;top:%dpx;transform:translate(-50%%,-50%%);font-size:%dpx;%s">%s</span></div>'
            % (width, h, rot, _img(png), int(width * cx), int(h * cy), size, color, _e(text)))


def sticker_svg(shape, text, rot=0):
    """두 번째 참고처럼 굵은 외곽선·그라데이션 말풍선. 글자는 HTML 로 올린다."""
    t = _e(text)
    shapes = {
        'heart': ('<svg viewBox="0 0 200 180"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff4b4b"/><stop offset="1" stop-color="#ffb6d1"/></linearGradient></defs>'
                  '<path d="M100 170 C20 110 6 70 22 40 C40 8 86 10 100 44 C114 10 160 8 178 40 C194 70 180 110 100 170Z" fill="url(#g)" stroke="#1d1d1d" stroke-width="7"/></svg>',
                  'heart', 230, 210),
        'stack': ('<svg viewBox="0 0 240 190"><ellipse cx="120" cy="40" rx="78" ry="34" fill="#ffb347" stroke="#1d1d1d" stroke-width="6"/>'
                  '<ellipse cx="96" cy="96" rx="86" ry="36" fill="#ffe066" stroke="#1d1d1d" stroke-width="6"/>'
                  '<ellipse cx="138" cy="152" rx="90" ry="34" fill="#ffb3d1" stroke="#1d1d1d" stroke-width="6"/></svg>', 'stack', 270, 214),
        'badge': ('<svg viewBox="0 0 260 170"><defs><linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#bfe6ff"/><stop offset="1" stop-color="#fff59a"/></linearGradient></defs>'
                  '<ellipse cx="130" cy="100" rx="122" ry="64" fill="url(#b)" stroke="#1d1d1d" stroke-width="6"/>'
                  '<ellipse cx="88" cy="38" rx="44" ry="24" fill="#ffe14d" stroke="#1d1d1d" stroke-width="5"/></svg>', 'badge', 290, 190),
        'pill': ('<svg viewBox="0 0 250 120"><path d="M50 10 H200 A50 50 0 0 1 200 100 H70 L40 116 L46 96 A50 50 0 0 1 50 10Z" fill="#ffc6dc" stroke="#1d1d1d" stroke-width="6"/></svg>',
                 'pill', 270, 130),
        'burst': ('<svg viewBox="0 0 240 200"><polygon points="120,6 142,52 190,26 176,76 234,84 184,112 214,160 158,146 146,196 118,156 86,194 80,144 24,160 56,114 6,88 62,74 46,26 96,50" '
                  'fill="#ffe14d" stroke="#1d1d1d" stroke-width="6" stroke-linejoin="round"/></svg>', 'burst', 260, 216),
        'box': ('<svg viewBox="0 0 250 190"><defs><linearGradient id="x" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f05bd6"/><stop offset="1" stop-color="#ffc4ec"/></linearGradient></defs>'
                '<polygon points="30,40 220,40 244,64 244,166 220,186 30,186 6,166 6,64" fill="url(#x)" stroke="#1d1d1d" stroke-width="6"/>'
                '<ellipse cx="125" cy="40" rx="42" ry="24" fill="#ffe14d" stroke="#1d1d1d" stroke-width="5"/></svg>', 'box', 270, 206),
    }
    svg, cls, w, h = shapes.get(shape, shapes['pill'])
    inner = {'heart': .62, 'stack': .70, 'badge': .78, 'pill': .74, 'burst': .55, 'box': .74}.get(cls, .7) * w
    size = max(24, min(46, int(inner / max(1, len(text)) / 0.95)))
    return ('<div class="stk %s" style="width:%dpx;height:%dpx;transform:rotate(%ddeg)">%s<span style="font-size:%dpx">%s</span></div>'
            % (cls, w, h, rot, svg, size, t))


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1350px;overflow:hidden}
body{font-family:'Jua','Apple SD Gothic Neo','Noto Sans CJK KR',sans-serif;color:var(--ink);background:var(--bg);position:relative}
.bgp{position:absolute;inset:0}
.stripe{background:repeating-linear-gradient(90deg,var(--bg) 0 54px,var(--bg2) 54px 108px);opacity:.55}
.grid{background-image:linear-gradient(var(--line) 2px,transparent 2px),linear-gradient(90deg,var(--line) 2px,transparent 2px);background-size:54px 54px}
.dots{background-image:radial-gradient(var(--line) 5px,transparent 6px);background-size:46px 46px}
.cloud{position:absolute;background:#fff;border-radius:60px;box-shadow:0 0 0 5px rgba(0,0,0,.04)}
.cloud:before,.cloud:after{content:'';position:absolute;background:#fff;border-radius:50%}
.cloud:before{width:58%;height:150%;left:14%;top:-60%}.cloud:after{width:40%;height:120%;right:12%;top:-40%}
.star{position:absolute;width:46px;height:46px}
.page{position:absolute;top:44px;right:52px;font-family:'Jua';font-size:30px;background:#fff;border:4px solid #1d1d1d;border-radius:30px;padding:6px 20px}
.kicker{position:absolute;left:0;right:0;top:92px;text-align:center;font-family:'Gaegu';font-size:44px;letter-spacing:1px}
.kicker span{background:linear-gradient(transparent 58%,var(--bg2) 58%);padding:0 10px}
.title{position:absolute;left:60px;right:60px;text-align:center;font-family:'Jua';line-height:1.12;letter-spacing:-1px;
  -webkit-text-stroke:2px var(--ink);text-shadow:0 7px 0 rgba(0,0,0,.08)}
.title .ac{color:var(--accent)}
.char{position:absolute;display:flex;gap:10px;align-items:flex-end;justify-content:center;left:0;right:0}
.char img{object-fit:contain;filter:drop-shadow(0 10px 0 rgba(0,0,0,.08))}
.box{position:absolute;left:90px;right:90px;background:var(--box);border:5px solid #1d1d1d;border-radius:26px;padding:34px 40px;
  font-family:'Apple SD Gothic Neo','Noto Sans CJK KR',sans-serif;font-weight:700;font-size:38px;line-height:1.55;text-align:center;box-shadow:0 10px 0 rgba(0,0,0,.12)}
.pills{position:absolute;left:100px;right:100px;display:flex;flex-direction:column;gap:40px}
.pills div{background:var(--box);border:5px solid #1d1d1d;border-radius:60px;padding:30px 30px;text-align:center;font-size:48px;box-shadow:0 8px 0 rgba(0,0,0,.12)}
.gridbox{position:absolute;left:90px;right:90px;display:grid;grid-template-columns:1fr 1fr;background:var(--box);border:5px solid #1d1d1d;border-radius:30px;overflow:hidden;box-shadow:0 10px 0 rgba(0,0,0,.12)}
.gridbox div{padding:44px 20px;text-align:center;font-size:44px;line-height:1.25;color:var(--accent)}
.gridbox div:nth-child(1),.gridbox div:nth-child(2){border-bottom:4px dashed #1d1d1d}
.gridbox div:nth-child(odd){border-right:4px dashed #1d1d1d}
.banner{position:absolute;left:120px;right:120px;background:var(--bg2);border:5px solid #1d1d1d;border-radius:60px;padding:22px;text-align:center;font-size:40px}
.value{position:absolute;left:150px;right:150px;background:var(--box);border:6px solid #1d1d1d;border-radius:36px;text-align:center;padding:26px 20px;box-shadow:0 12px 0 rgba(0,0,0,.12)}
.value b{display:block;font-family:'BlackHan';font-size:150px;line-height:1.05;color:var(--accent);-webkit-text-stroke:3px #1d1d1d;font-weight:400}
.value i{display:block;font-style:normal;font-size:38px;margin-top:6px}
.button{position:absolute;left:250px;right:250px;background:#cfe6ff;border:5px solid #1d1d1d;border-radius:60px;padding:22px;text-align:center;font-size:42px}
.stk{position:absolute;display:flex;align-items:center;justify-content:center}
.stk svg{position:absolute;inset:0;width:100%;height:100%}
.stk span{position:relative;font-family:'Jua';line-height:1.1;text-align:center;white-space:nowrap;color:#1d1d1d}
.stk.heart span{color:#fff;-webkit-text-stroke:2px #1d1d1d;margin-top:-14px}
.stk.box span{color:#1d1d1d;margin-top:40px}
.stk.badge span{margin-top:30px}
.stk.pill span{margin-top:-10px}
.handle{position:absolute;left:300px;right:300px;bottom:70px;background:#fff;border:4px solid #1d1d1d;border-radius:40px;padding:14px;text-align:center;font-size:32px}
.foot{position:absolute;left:0;right:0;bottom:30px;text-align:center;font-family:'Gaegu';font-size:30px;opacity:.75}
.decor{position:absolute;object-fit:contain;filter:drop-shadow(0 4px 0 rgba(0,0,0,.08))}
.title.side{font-size:150px;line-height:1.05;text-align:center;width:170px}
.ground{position:absolute;left:-80px;right:-80px;bottom:-260px;height:520px;border-radius:50%;background:var(--bg2);border-top:5px solid rgba(0,0,0,.08)}
.arc text{paint-order:stroke}
.bub{position:relative;display:inline-flex;align-items:center;justify-content:center;padding:18px 34px;border:5px solid #1d1d1d;border-radius:44px;
  box-shadow:0 0 0 9px #fff,0 0 0 13px rgba(29,29,29,.08),0 14px 0 9px rgba(0,0,0,.10);white-space:nowrap}
.bub span{font-family:'Jua';color:#1d1d1d;line-height:1;letter-spacing:-1px}
.bub:after{content:'';position:absolute;bottom:-17px;width:26px;height:26px;background:inherit;border-right:5px solid #1d1d1d;border-bottom:5px solid #1d1d1d}
.bub.tail-left:after{left:30px;transform:rotate(45deg) skew(8deg,8deg)}
.bub.tail-right:after{right:30px;transform:rotate(45deg) skew(8deg,8deg)}
.bub.burst{padding:56px 60px;border:0;background:none;box-shadow:none}
.bub.burst:after{display:none}
.bub.burst svg{position:absolute;inset:0;width:100%;height:100%;filter:drop-shadow(0 0 0 #fff) drop-shadow(0 10px 0 rgba(0,0,0,.10))}
.bub.burst span{position:relative}
.bub i{position:absolute;font-style:normal;line-height:1}
.heartdot{top:-26px;right:-14px;font-size:46px;color:#ff5c8a;-webkit-text-stroke:3px #1d1d1d}
.spark{top:-24px;left:-14px;font-size:40px;color:#ffd84d;-webkit-text-stroke:2px #1d1d1d}
"""

STAR = ('<svg class="star" style="left:%dpx;top:%dpx;transform:rotate(%ddeg)" viewBox="0 0 40 40"><path d="M20 2 L25 15 L38 16 L28 25 L31 38 L20 31 L9 38 L12 25 L2 16 L15 15Z" '
        'fill="#ffd84d" stroke="#1d1d1d" stroke-width="3" stroke-linejoin="round"/></svg>')


PATTERNS = ('stripe', 'grid', 'dots')
# 장식(소품) 자리: 가장자리 위주. (x, y, 크기, 기울기)
DECOR_SPOTS = [(40, 40, 110, -12), (930, 230, 100, 14), (30, 1120, 120, 8), (920, 1150, 110, -10), (930, 40, 90, 10), (40, 600, 90, -6)]


def _imgs(art, height, max_w):
    return ''.join('<img src="%s" style="height:%dpx;max-width:%dpx">' % (_img(p), height, max_w) for p in art)


def _split_title(text, accent):
    """2x2 장 제목: 캐릭터 양옆으로 나눠 세로로 쌓는다(예: 주요 | 활동)."""
    lines = _lines(text)
    if len(lines) < 2:
        flat = (lines or [''])[0].replace(' ', '')
        half = (len(flat) + 1) // 2
        lines = [flat[:half], flat[half:]]
    def stack(word):
        return '<br>'.join('<span class="ac">%s</span>' % _e(ch) if accent and ch in accent else _e(ch) for ch in word)
    return stack(lines[0]), stack(lines[1])


def _split_title_words(text):
    lines = _lines(text)
    if len(lines) >= 2:
        return lines[:2]
    flat = (lines or [''])[0].replace(' ', '')
    return [flat[:(len(flat) + 1) // 2], flat[(len(flat) + 1) // 2:]]


def _arc_title(text, accent):
    """마무리 장: 첫 줄은 둥글게 휜 글자, 둘째 줄은 곧게."""
    lines = _lines(text)
    first, second = (lines + [''])[:2] if len(lines) > 1 else ('', lines[0] if lines else '')
    size = min(130, int(1500 / max(1, len(first) * 1.05))) if first else 0
    arc = ('<svg class="arc" viewBox="0 0 1080 420" style="position:absolute;left:0;top:90px;width:1080px;height:420px">'
           '<path id="arc" d="M 120 380 Q 540 -60 960 380" fill="none"/>'
           '<text text-anchor="middle" style="font-family:Jua;font-size:%dpx;fill:var(--ink);stroke:var(--ink);stroke-width:2px">'
           '<textPath href="#arc" startOffset="50%%">%s</textPath></text></svg>' % (size, _e(first))) if first else ''
    return arc, second


def slide_html(s, index, total, theme, art, handle='', stickers=None, decor=None):
    t = THEMES[theme]
    L = s['layout']
    pattern = t['pattern'] if L in ('cover', 'closing') else PATTERNS[index % 3]
    if decor:
        pieces = [decor[(index + k) % len(decor)] for k in range(4)]
        deco = ''.join('<img class="decor" src="%s" style="left:%dpx;top:%dpx;width:%dpx;transform:rotate(%ddeg)">' % (_img(pc), x, y, size, r)
                       for pc, (x, y, size, r) in zip(pieces, DECOR_SPOTS[index % 2::1][:4]))
    else:
        deco = ''.join(['<div class="cloud" style="left:40px;top:250px;width:150px;height:56px"></div>',
                        '<div class="cloud" style="right:30px;top:560px;width:120px;height:46px"></div>',
                        STAR % (70, 70, -12), STAR % (960, 300, 14), STAR % (110, 1150, 8)])
    gpt_scene = len(art) == 1 and len(s['chars']) > 1   # GPT 장면 한 장에 캐릭터가 둘
    h = _char_h(L, len(art)) + (60 if gpt_scene else 0)
    imgs = _imgs(art, h, 980 // max(1, len(art)))
    ground = '<div class="ground"></div>'
    if L == 'cover':
        body = ('<div class="kicker"><span>%s</span></div><div class="title" style="top:190px;font-size:%dpx">%s</div>%s'
                '<div class="char" style="bottom:90px">%s</div>' % (_e(s['kicker']) or '대사투 페스티벌', _fit(s['title'], 132), _title(s['title'], s['accent']), ground, imgs))
    elif L == 'explain':
        body = ('<div class="title" style="top:110px;font-size:%dpx">%s</div><div class="char" style="top:330px">%s</div>'
                '<div class="box" style="bottom:130px;font-size:42px">%s</div>' % (_fit(s['title'], 110), _title(s['title'], s['accent']), imgs, _e(s['body']).replace('\n', '<br>')))
    elif L == 'list':
        rows = ''.join('<div>%s</div>' % _e(x) for x in s['items'])
        body = ('<div class="title" style="top:130px;left:70px;right:440px;text-align:left;font-size:%dpx">%s</div>'
                '<div class="char" style="top:70px;left:auto;right:30px;width:440px">%s</div>'
                '<div class="pills" style="top:%dpx">%s</div>' % (_fit(s['title'], 100, 560), _title(s['title'], s['accent']), _imgs(art, 380, 440 // max(1, len(art))),
                                                                 520 if len(s['items']) > 3 else 580, rows))
    elif L == 'grid' and max(len(x) for x in _split_title_words(s['title'])) > 2:   # 양옆 세로 제목은 2자씩일 때만
        cells = ''.join('<div>%s</div>' % _e(x) for x in s['items'][:4])
        banner = '<div class="banner" style="bottom:100px">%s</div>' % _e(s['banner']) if s['banner'] else ''
        body = ('<div class="title" style="top:90px;font-size:%dpx">%s</div><div class="char" style="top:270px">%s</div>'
                '<div class="gridbox" style="top:680px">%s</div>%s' % (_fit(s['title'], 104), _title(s['title'], s['accent']), imgs, cells, banner))
    elif L == 'grid':
        left, right = _split_title(s['title'], s['accent'])
        cells = ''.join('<div>%s</div>' % _e(x) for x in s['items'][:4])
        banner = '<div class="banner" style="bottom:100px">%s</div>' % _e(s['banner']) if s['banner'] else ''
        body = ('<div class="title side" style="top:110px;left:50px;right:auto">%s</div><div class="title side" style="top:110px;left:auto;right:50px">%s</div>'
                '<div class="char" style="top:120px">%s</div><div class="gridbox" style="top:680px">%s</div>%s'
                % (left, right, _imgs(art, 440 if gpt_scene else 380, 640 // max(1, len(art))), cells, banner))
    elif L == 'highlight':
        button = '<div class="button" style="bottom:110px">%s</div>' % _e(s['button']) if s['button'] else ''
        body = ('<div class="title" style="top:110px;font-size:%dpx">%s</div><div class="char" style="top:330px">%s</div>'
                '<div class="value" style="top:720px"><b style="font-size:%dpx">%s</b><i>%s</i></div>%s'
                % (_fit(s['title'], 110), _title(s['title'], s['accent']), imgs, min(150, int(700 / (max(1, len(s['value'])) * 0.62))),
                   _e(s['value']), _e(s['value_sub']), button))
    else:  # closing
        arc, second = _arc_title(s['title'], s['accent'])
        body = ('%s<div class="title" style="top:%dpx;font-size:%dpx">%s</div>%s<div class="char" style="bottom:200px">%s</div><div class="handle">%s</div>'
                % (arc, 360 if arc else 170, _fit(second, 128), _title(second, s['accent']), ground, imgs, _e(handle or '대사투 페스티벌')))
    sticker_html = ''
    # (왼쪽 기준 x 또는 오른쪽 기준 -x, y, 기울기, 꼬리 방향) — 캐릭터 머리 위·옆 빈 곳
    spots = {'cover': [(60, 620, -6, 'right'), (-60, 600, 6, 'left')], 'closing': [(60, 640, -6, 'right'), (-60, 620, 6, 'left')],
             'explain': [(60, 360, -6, 'right'), (-60, 340, 6, 'left')], 'list': [(-60, 470, 5, 'right'), (60, 1150, -4, 'right')],
             'grid': [(60, 560, -5, 'right'), (-60, 560, 5, 'left')], 'highlight': [(60, 360, -6, 'right'), (-60, 340, 6, 'left')]}[L]
    for st, (x, y, r, tail) in zip(s['stickers'], spots):
        side = 'left:%dpx' % x if x >= 0 else 'right:%dpx' % -x
        sticker_html += '<div style="position:absolute;%s;top:%dpx">%s</div>' % (side, y, bubble(st['shape'], st['text'], r, tail))
    page = ''   # 장 번호(몇 번째 장/전체)는 넣지 않는다
    style = ':root{--bg:%s;--bg2:%s;--line:%s;--ink:%s;--accent:%s;--box:%s}' % (t['bg'], t['bg2'], t['line'], t['ink'], t['accent'], t['box'])
    return ('<!doctype html><html><head><meta charset="utf-8"><style>%s%s%s</style></head><body><div class="bgp %s"></div>%s%s%s%s'
            '<div class="foot">주최 대구얼라들 · #대사투</div></body></html>' % (_font_css(), style, CSS, pattern, deco, body, sticker_html, page))


_RECOLORED = {}


def template_png(name, color):
    """고정 양식의 바깥 배경만 고른 색으로 바꾼다(카드·장식은 그대로)."""
    key = (name, color)
    if key not in _RECOLORED:
        from PIL import Image, ImageDraw
        im = Image.open(TEMPLATES / (name + '.png')).convert('RGB')
        rgb = tuple(int(COLORS[color][i:i + 2], 16) for i in (1, 3, 5))
        for pt in ((2, 2), (1077, 2), (2, 1347), (1077, 1347), (2, 700), (1077, 700), (540, 2), (540, 1347)):
            if sum(abs(a - b) for a, b in zip(im.getpixel(pt), rgb)) > 12:
                ImageDraw.floodfill(im, pt, rgb, thresh=70)
        buf = io.BytesIO()
        im.save(buf, 'PNG')
        _RECOLORED[key] = buf.getvalue()
    return _RECOLORED[key]


def templates_ready():
    return all((TEMPLATES / (n + '.png')).exists() for n in ('cover', 'content', 'closing')) and (TEMPLATES / 'boxes.json').exists()


TPL_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1350px;overflow:hidden}
body{position:relative;font-family:'Apple SD Gothic Neo','Noto Sans CJK KR',sans-serif;color:#111}
.tpl{position:absolute;inset:0;width:1080px;height:1350px}
.pg{position:absolute}
.logo{position:absolute;right:46px;top:34px;font-family:'Jua';font-size:30px;color:var(--c)}
.kick{position:absolute;left:0;right:0;text-align:center}
.kick span{display:inline-block;font-family:'Jua';font-size:36px;color:var(--c);border:4px solid var(--c);border-radius:40px;padding:8px 30px;background:#fff}
.tt{position:absolute;left:40px;right:40px;text-align:center;font-family:'DoHyeon';line-height:1.18;letter-spacing:-1px;color:#141414}
.tt .ac{color:var(--c);background:linear-gradient(transparent 62%,#ffe45c 62%);padding:0 4px}
.ch{position:absolute;left:0;right:0;display:flex;gap:6px;justify-content:center;align-items:flex-end}
.ch img{object-fit:contain}
.bodyt{position:absolute;left:70px;right:70px;text-align:center;font-weight:700;font-size:38px;line-height:1.6;color:#2b2b2b}
.bodyt mark{background:var(--c);color:#fff;padding:2px 10px;border-radius:6px}
.rows{position:absolute;left:70px;right:70px;display:flex;flex-direction:column;gap:22px}
.rows div{display:flex;align-items:center;gap:22px;background:var(--t);border-radius:22px;padding:24px 28px;font-weight:800;font-size:38px}
.rows b{flex:none;width:52px;height:52px;border-radius:50%;background:var(--c);color:#fff;font-size:32px;display:flex;align-items:center;justify-content:center}
.g4{position:absolute;left:60px;right:60px;display:grid;grid-template-columns:1fr 1fr;gap:18px}
.g4 div{background:var(--t);border-radius:24px;padding:34px 16px;text-align:center;font-family:'DoHyeon';font-size:46px;color:#1a1a1a}
.g4 div:before{content:'';display:block;width:18px;height:18px;border-radius:50%;background:var(--c);margin:0 auto 12px}
.pill{position:absolute;left:0;right:0;text-align:center}
.pill span{display:inline-block;font-family:'Jua';font-size:38px;border-radius:50px;padding:18px 44px}
.pill.soft span{background:var(--t);color:#1a1a1a}
.pill.strong span{background:var(--c);color:#fff;box-shadow:0 8px 0 rgba(0,0,0,.15)}
.big{position:absolute;left:0;right:0;text-align:center}
.big b{display:block;font-family:'DoHyeon';font-weight:400;color:var(--c);line-height:1}
.big i{display:block;font-style:normal;font-weight:800;font-size:36px;color:#333;margin-top:14px}
.num{position:absolute;right:40px;bottom:34px;font-family:'Jua';font-size:28px;color:#aab}
"""


def _tint(color, alpha=0.12):
    rgb = [int(COLORS[color][i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(int(255 - (255 - c) * alpha) for c in rgb)


def _mark(text, accent):
    safe = _e(text).replace('\n', '<br>')
    if accent and accent in text:
        safe = safe.replace(_e(accent), '<mark>%s</mark>' % _e(accent), 1)
    return safe


def slide_tpl(s, index, total, color, art, handle=''):
    """GPT 고정 양식 위에 내용·캐릭터를 올린다. 카드 안 좌표는 양식마다 찾아 둔 흰 카드 영역(boxes.json) 기준."""
    L = s['layout']
    name = 'cover' if L == 'cover' else 'closing' if L == 'closing' else 'content'
    x0, y0, x1, y1 = json.loads((TEMPLATES / 'boxes.json').read_text())[name]
    pw, ph = x1 - x0, y1 - y0
    gpt_scene = len(art) == 1 and len(s['chars']) > 1
    def chars(h, top=None, bottom=None):
        hh = h + (50 if gpt_scene else 0)
        pos = 'top:%dpx' % top if top is not None else 'bottom:%dpx' % bottom
        return '<div class="ch" style="%s">%s</div>' % (pos, _imgs(art, hh, (pw - 80) // max(1, len(art))))
    def title(top, base):
        return '<div class="tt" style="top:%dpx;font-size:%dpx">%s</div>' % (top, _fit(s['title'], base, pw - 100), _title(s['title'], s['accent']))
    kick = '<div class="kick" style="top:58px"><span>%s</span></div>' % _e(s['kicker']) if s['kicker'] else ''
    t0 = 150 if s['kicker'] else 90
    if L == 'cover':
        inner = (kick or '<div class="kick" style="top:58px"><span>대사투 페스티벌</span></div>') + title(150, 110) + chars(500, bottom=60)
    elif L == 'explain':
        inner = kick + title(t0, 92) + chars(360, top=t0 + 250) + '<div class="bodyt" style="bottom:70px">%s</div>' % _mark(s['body'], s['accent'])
    elif L == 'list':
        rows = ''.join('<div><b>✓</b>%s</div>' % _e(x) for x in s['items'])
        inner = kick + title(t0, 88) + chars(170 if len(s['items']) > 3 else 220, top=t0 + 205) + '<div class="rows" style="bottom:60px">%s</div>' % rows
    elif L == 'grid':
        cells = ''.join('<div>%s</div>' % _e(x) for x in s['items'][:4])
        banner = '<div class="pill soft" style="bottom:50px"><span>%s</span></div>' % _e(s['banner']) if s['banner'] else ''
        inner = kick + title(t0, 88) + chars(260, top=t0 + 220) + '<div class="g4" style="bottom:%dpx">%s</div>%s' % (150 if banner else 70, cells, banner)
    elif L == 'highlight':
        button = '<div class="pill strong" style="bottom:56px"><span>%s</span></div>' % _e(s['button']) if s['button'] else ''
        size = min(170, int((pw - 120) / (max(1, len(s['value'])) * 0.62)))
        inner = (kick + title(t0, 92) + chars(280, top=t0 + 220) +
                 '<div class="big" style="bottom:%dpx"><b style="font-size:%dpx">%s</b><i>%s</i></div>%s' % (170 if button else 90, size, _e(s['value']), _e(s['value_sub']), button))
    else:
        button = '<div class="pill strong" style="bottom:60px"><span>%s</span></div>' % _e(s['button'] or ('인스타그램 ' + handle if handle else '저장하고 놀러 오세요'))
        inner = kick + title(t0, 110) + chars(470, bottom=150) + button
    bubbles = ''
    spots = {'cover': [(40, ph - 600, -6, 'right'), (-40, ph - 620, 6, 'left')], 'closing': [(40, ph - 640, -6, 'right'), (-40, ph - 660, 6, 'left')]}.get(
        L, [(30, t0 + 200, -6, 'right'), (-30, t0 + 190, 6, 'left')])
    for st, (x, y, r, tail) in zip(s['stickers'], spots):
        side = 'left:%dpx' % x if x >= 0 else 'right:%dpx' % -x
        bubbles += '<div style="position:absolute;%s;top:%dpx;transform:scale(.82);transform-origin:%s top">%s</div>' % (side, y, 'left' if x >= 0 else 'right', bubble(st['shape'], st['text'], r, tail))
    num = ''   # 장 번호(몇 번째 장/전체)는 넣지 않는다
    style = ':root{--c:%s;--t:%s}' % (COLORS[color], _tint(color))
    return ('<!doctype html><html><head><meta charset="utf-8"><style>%s%s%s%s</style></head><body>'
            '<img class="tpl" src="%s"><div class="pg" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"><div class="logo">대사투</div>%s%s%s</div></body></html>'
            % (_font_css(), style, TPL_CSS, CSS[CSS.index('.bub{'):], _img(template_png(name, color)), x0, y0, pw, ph, inner, bubbles, num))


SCENE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1350px;overflow:hidden}
body{position:relative;font-family:'Apple SD Gothic Neo','Noto Sans CJK KR',sans-serif;color:#111;background:#14213d}
.bg{position:absolute;inset:0;width:1080px;height:1350px;object-fit:cover}
.shade{position:absolute;left:0;right:0;top:0;height:760px;background:linear-gradient(rgba(10,16,40,.55),rgba(10,16,40,0))}
.logo{position:absolute;left:56px;top:46px;font-family:'Jua';font-size:34px;color:#fff;text-shadow:0 3px 0 rgba(0,0,0,.35)}
.kick{position:absolute;left:0;right:0;top:120px;text-align:center}
.kick span{display:inline-block;font-family:'Jua';font-size:38px;color:var(--c);background:#fff;border-radius:40px;padding:8px 32px;box-shadow:0 6px 0 rgba(0,0,0,.18)}
.tt{position:absolute;left:50px;right:50px;text-align:center;font-family:'DoHyeon';line-height:1.15;letter-spacing:-1px;color:#fff;
    -webkit-text-stroke:3px #141414;paint-order:stroke fill;text-shadow:0 8px 0 rgba(0,0,0,.35)}
.tt .ac{color:#ffe45c}
.panel{position:absolute;left:90px;right:90px;background:rgba(255,255,255,.92);border-radius:34px;padding:30px 36px;text-align:center;
       box-shadow:0 12px 0 rgba(0,0,0,.22)}
.panel b{display:block;font-family:'DoHyeon';font-weight:400;color:var(--c);line-height:1.05}
.panel i{display:block;font-style:normal;font-weight:800;font-size:36px;color:#333;margin-top:10px}
.panel p{font-weight:700;font-size:36px;line-height:1.5;color:#2b2b2b}
.panel .btn{display:inline-block;margin-top:16px;font-family:'Jua';font-size:38px;color:#fff;background:var(--c);border-radius:50px;padding:14px 40px}
.num{position:absolute;right:46px;top:50px;font-family:'Jua';font-size:28px;color:#fff}
"""


def slide_scene(s, index, total, color, scene, handle=''):
    """축제 장면 그림을 카드 전체 배경으로 깔고, 위쪽에 제목·아래쪽에 흰 칸으로 핵심 정보를 올린다(글자는 언제나 코드가 올린다)."""
    L = s['layout']
    kick = '<div class="kick"><span>%s</span></div>' % _e(s['kicker']) if s['kicker'] else ''
    top = 200 if s['kicker'] else 130
    size = _fit(s['title'], 120 if L == 'cover' else 100, 960)
    title = '<div class="tt" style="top:%dpx;font-size:%dpx">%s</div>' % (top, size, _title(s['title'], s['accent']))
    panel_top = top + int(max(1, len(_lines(s['title']))) * size * 1.15) + 36   # 제목 바로 아래(캐릭터는 그림 아래쪽 절반에 있다)
    parts = []
    if L == 'highlight' and s['value']:
        size = min(150, int(860 / (max(1, len(s['value'])) * 0.62)))
        parts.append('<b style="font-size:%dpx">%s</b>' % (size, _e(s['value'])) + ('<i>%s</i>' % _e(s['value_sub']) if s['value_sub'] else ''))
    elif s['items']:
        parts.append('<p>%s</p>' % '<br>'.join(_e(x) for x in s['items'][:4]))
    elif s['body']:
        parts.append('<p>%s</p>' % _e(s['body']).replace('\n', '<br>'))
    button = s['button'] or (('인스타그램 ' + handle) if (L == 'closing' and handle) else ('저장하고 놀러 오세요' if L == 'closing' else ''))
    if button:
        parts.append('<span class="btn">%s</span>' % _e(button))
    panel = '<div class="panel" style="top:%dpx">%s</div>' % (panel_top, ''.join(parts)) if parts else ''
    num = ''   # 장 번호(몇 번째 장/전체)는 넣지 않는다
    style = ':root{--c:%s}' % COLORS[color]
    src = 'data:image/jpeg;base64,' + base64.b64encode(scene).decode()
    return ('<!doctype html><html><head><meta charset="utf-8"><style>%s%s%s</style></head><body>'
            '<img class="bg" src="%s"><div class="shade"></div><div class="logo">대사투</div>%s%s%s%s</body></html>'
            % (_font_css(), style, SCENE_CSS, src, kick, title, panel, num))


def _char_h(layout, n):
    return {'cover': 560, 'closing': 520, 'explain': 430, 'list': 340, 'grid': 360, 'highlight': 360}.get(layout, 380) - (40 if n > 1 else 0)


def _chrome():
    import sys
    sys.path.insert(0, str(AGENT))
    from core import render
    # 사이트 서버(Docker, root)에서는 Chromium 이 샌드박스 없이만 뜨고 공유 메모리가 작다
    root = os.name != 'nt' and hasattr(os, 'geteuid') and os.geteuid() == 0
    return render.find_browser(), (['--no-sandbox', '--disable-dev-shm-usage'] if root else [])


def shoot(html_text, folder, name):
    """HTML 한 장 → 1080x1350 PNG 바이트."""
    browser, extra = _chrome()
    page = folder / (name + '.html')
    png = folder / (name + '.png')
    page.write_text(html_text, encoding='utf-8')
    profile = tempfile.mkdtemp(prefix='trendy_chrome_')
    try:
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', '--no-first-run',
                        '--allow-file-access-from-files', '--user-data-dir=' + profile, '--window-size=%d,%d' % (W, H),
                        '--virtual-time-budget=3000', *extra, '--screenshot=' + str(png), page.as_uri()],
                       capture_output=True, timeout=120)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not png.exists():
        raise Error(FAILED, 502)
    return png.read_bytes()


# ------------------------------------------------------------------ 4. 전체
_LOCK = threading.Lock()


def _render(data, art, stickers, folder, prefix, handle=''):
    n = len(data['slides'])
    scenes = {i: a['scene'] for i, a in enumerate(art) if isinstance(a, dict)}   # 손님과 함께 그린 축제 배경 장
    if scenes:
        art = [a if not isinstance(a, dict) else [] for a in art]
        def one(i, s):
            if i in scenes:
                return shoot(slide_scene(s, i, n, data['color'], scenes[i], handle), folder, '%s%02d' % (prefix, i))
            if templates_ready():
                return shoot(slide_tpl(s, i, n, data['color'], art[i], handle), folder, '%s%02d' % (prefix, i))
            return shoot(slide_html(s, i, n, data['theme'], art[i], handle, stickers, data.get('decor_art')), folder, '%s%02d' % (prefix, i))
        return [one(i, s) for i, s in enumerate(data['slides'])]
    if templates_ready():
        return [shoot(slide_tpl(s, i, n, data['color'], art[i], handle), folder, '%s%02d' % (prefix, i)) for i, s in enumerate(data['slides'])]
    return [shoot(slide_html(s, i, n, data['theme'], art[i], handle, stickers, data.get('decor_art')), folder, '%s%02d' % (prefix, i))
            for i, s in enumerate(data['slides'])]


PREVIEW_W = 360


def _thumb(png):
    """미리보기용 작은 JPEG(base64). 진행 상황과 함께 화면이 자주 받아 가므로 작게 만든다."""
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert('RGB')
    im.thumbnail((PREVIEW_W, PREVIEW_W * 2))
    out = io.BytesIO()
    im.save(out, 'JPEG', quality=70)
    return base64.b64encode(out.getvalue()).decode()


# ------------------------------------------------------------------ 5. 문구만 고쳐 다시 찍기
# 다 만든 뒤 담당자가 장별 문구를 고치면, 이미 그린 그림(GPT 장면·말풍선)은 그대로 두고 글자만 코드로 다시 올린다(GPT 를 다시 부르지 않는다).
EDIT_DIR = ROOT / '.runtime' / 'trendy_edit'
EDIT_KEEP = 12   # 최근 몇 개만 남긴다
TEXT_LIMITS = {'kicker': 30, 'title': 40, 'accent': 20, 'body': 140, 'value': 14, 'value_sub': 40, 'button': 24, 'banner': 30}
NO_EDIT = '고칠 카드뉴스를 찾지 못했어요. 카드뉴스를 다시 만들어 주세요.'


def edit_view(data):
    """화면에 보여 줄 장별 문구(고칠 수 있는 칸만)."""
    return [{'layout': sl['layout'], **{k: sl.get(k, '') for k in TEXT_LIMITS}, 'items': list(sl.get('items') or [])} for sl in data['slides']]


def save_edit(owner, data, art, stickers, handle=''):
    """그린 그림과 기획을 저장해 두고 id 를 돌려준다."""
    import time
    import uuid
    EDIT_DIR.mkdir(parents=True, exist_ok=True)
    for old in sorted((d for d in EDIT_DIR.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime)[:-(EDIT_KEEP - 1) or None]:
        shutil.rmtree(old, ignore_errors=True)
    key = uuid.uuid4().hex
    folder = EDIT_DIR / key
    folder.mkdir()
    def put(name, raw):
        (folder / name).write_bytes(raw)
        return name
    arts = []
    for i, a in enumerate(art):
        arts.append({'scene': put('scene_%02d.jpg' % i, a['scene'])} if isinstance(a, dict) else [put('art_%02d_%d.png' % (i, j), b) for j, b in enumerate(a)])
    meta = {'owner': str(owner), 'handle': handle, 'time': time.time(), 'art': arts,
            'stickers': {k: put('sticker_%s.png' % k, v) for k, v in (stickers or {}).items() if k in STICKERS},
            'decor': [put('decor_%d.png' % i, b) for i, b in enumerate(data.get('decor_art') or [])],
            'data': {k: v for k, v in data.items() if k != 'decor_art'}}
    (folder / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    return key


def _load_edit(key, owner):
    if not (isinstance(key, str) and len(key) == 32 and all(c in '0123456789abcdef' for c in key)):
        raise Error(NO_EDIT, 404)
    folder = EDIT_DIR / key
    try:
        meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Error(NO_EDIT, 404) from None
    if meta.get('owner') != str(owner):
        raise Error(NO_EDIT, 404)
    get = lambda name: (folder / name).read_bytes()
    art = [{'scene': get(a['scene'])} if isinstance(a, dict) else [get(n) for n in a] for a in meta['art']]
    data = meta['data']
    data['decor_art'] = [get(n) for n in meta['decor']]
    return meta, data, art, {k: get(n) for k, n in meta['stickers'].items()}


def apply_text(data, slides):
    """담당자가 고친 문구를 기획에 넣는다. 장 수·형식은 그대로, 글자 칸만 바꾼다."""
    if not isinstance(slides, list) or len(slides) != len(data['slides']):
        raise Error('장 수가 맞지 않아요. 카드뉴스를 다시 만들어 주세요.')
    for sl, new in zip(data['slides'], slides):
        if not isinstance(new, dict):
            raise Error('고친 문구를 읽지 못했어요.')
        for k, limit in TEXT_LIMITS.items():
            if k in new:
                v = str(new[k] or '').strip()
                if len(v) > limit:
                    raise Error('"%s" 은(는) %d자까지 적을 수 있어요.' % (v[:12] + '…', limit))
                sl[k] = v
        if isinstance(new.get('items'), list):
            items = [str(x).strip()[:24] for x in new['items']][:4]
            if len(items) != len(sl.get('items') or []) or not all(items):
                raise Error('목록 칸은 비우지 말고 개수를 그대로 두어 주세요.')
            sl['items'] = items
        if not sl['title']:
            raise Error('제목이 빈 장이 있어요.')
    return data


def redraw(body, owner):
    """{'id', 'slides': [고친 문구]} → 글자만 다시 올린 카드. {'slides': [{'name','data'}]}"""
    if not _LOCK.acquire(blocking=False):
        raise Error('다른 카드뉴스를 만드는 중이에요. 끝난 뒤 다시 눌러 주세요.', 429)
    try:
        meta, data, art, stickers = _load_edit(body.get('id'), owner)
        apply_text(data, body.get('slides'))
        folder = Path(tempfile.mkdtemp(prefix='trendy_'))
        try:
            pngs = _render(data, art, stickers, folder, 's', meta.get('handle', ''))
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        saved = {k: v for k, v in data.items() if k != 'decor_art'}   # 다음에 또 고칠 때는 고친 문구에서 시작
        meta['data'] = saved
        (EDIT_DIR / body['id'] / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
        return {'slides': [{'name': 'daesatu-cardnews-%02d.png' % (i + 1), 'data': base64.b64encode(p).decode()} for i, p in enumerate(pngs)]}
    finally:
        _LOCK.release()


def create(fields, model, painter=None, report=None, handle='', owner=None):
    """{'slides': [{'name','data'}], 'caption', 'art': 'gpt'|'library'}
    GPT 가 있으면(시뮬레이션) GPT 그림을 그리는 동안 공식 자세로 먼저 찍은 미리보기를 progress['preview'] 로 보여 준다."""
    if not _LOCK.acquire(blocking=False):
        raise Error('다른 카드뉴스를 만드는 중이에요. 끝난 뒤 다시 눌러 주세요.', 429)
    try:
        if report:
            report({'done': 0, 'total': 4})
        data = plan(fields, model)
        if report:
            report({'done': 1, 'total': 4})
        folder = Path(tempfile.mkdtemp(prefix='trendy_'))
        try:
            if painter:
                with ThreadPoolExecutor(1) as ex:
                    job = ex.submit(art_for, data, painter, None)   # GPT 그림은 뒤에서, 그동안 미리보기를 찍는다
                    try:
                        _u, quick_art, _s = art_for(data, None)
                        preview = [_thumb(p) for p in _render(data, quick_art, {}, folder, 'p', handle)]
                        if report:
                            report({'done': 2, 'total': 4, 'preview': preview})
                    except Exception as e:
                        preview = None
                        print('trendy preview failed: ' + type(e).__name__, flush=True)
                    used, art, stickers = job.result()
                if report:
                    report({'done': 3, 'total': 4, **({'preview': preview} if preview else {})})
            else:
                used, art, stickers = art_for(data, None, report)
                if report:
                    report({'done': 3, 'total': 4})
            pngs = _render(data, art, stickers, folder, 's', handle)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        out = {'slides': [{'name': 'daesatu-cardnews-%02d.png' % (i + 1), 'data': base64.b64encode(p).decode()} for i, p in enumerate(pngs)],
               'caption': data['caption'], 'art': used}
        if owner is not None:   # 다 만든 뒤 문구만 고쳐 다시 찍을 수 있게 그림을 남겨 둔다
            try:
                out['edit'] = {'id': save_edit(owner, data, art, stickers, handle), 'slides': edit_view(data)}
            except OSError as e:
                print('trendy edit save failed: ' + type(e).__name__, flush=True)
        return out
    finally:
        _LOCK.release()
