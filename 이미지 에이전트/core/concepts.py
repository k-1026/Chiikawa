"""포스터 컨셉 목록: 대사투 세계관(대키미 = 대구 토박이 고양이, 외지몽 = 얼라별에서 온 여행자)에 맞는 장면 아이디어.

포스터는 '한눈에 시선'이 목적이라 정보 대신 컨셉 장면 하나 + 사투리 글자 + 마스코트 + 핵심 문구로 승부한다.
에이전트는 이 목록에서 고르거나, 같은 결의 새 컨셉을 지어낼 수 있다 (세 안은 서로 다른 컨셉).
scene/props 는 나노 바나나에게 넘길 영어 설명 — 캐릭터는 그리지 않고, 캐릭터가 설 자리와 소품만 그린다.
"""
from __future__ import annotations

CONCEPTS = [   # 키비주얼 구조(위 특대 두 줄 제목 · 가운데 빛나는 빈 말풍선 둘 · 아래 마스코트 둘)는 같고, 장면·시간·분위기가 다르다
    {"id": "starry_duryu", "name": "두류공원 별밤",
     "story": "별이 쏟아지는 밤, 두류공원 언덕에서 대키미와 외지몽이 처음 만나 손을 흔든다. 하늘엔 두 사람의 말풍선이 빛난다.",
     "composition": "keyvisual", "style": "anime_night",
     "scene": "a starry summer night sky over Duryu Park in Daegu, violet clouds, the Daegu 83 Tower glowing on a hill far away, "
              "a glass-dome concert hall and city lights by a lake in the distance",
     "props": "a soft grassy hill in the foreground with tiny wild flowers",
     "cast": "duo: 대키미·외지몽 나란히, 서로 보며 손 흔들기·걷기"},
    {"id": "festival_night", "name": "축제의 밤",
     "story": "줄 전구와 천막이 반짝이는 축제장 밤. 무대 조명과 사람들 실루엣 너머로 두 친구가 반갑게 인사한다.",
     "composition": "keyvisual_top", "style": "anime_night",
     "scene": "a lively summer festival night in a Daegu park: string lights, white festival tents, an outdoor stage with purple "
              "spotlights, small distant crowd silhouettes, the 83 Tower on a hill under a starry sky",
     "props": "a grassy path in the foreground lined with warm lanterns",
     "cast": "duo: 신남·인사 자세로 마주 보기"},
    {"id": "dusk_hill", "name": "노을 언덕의 첫 별",
     "story": "해가 지는 언덕, 하늘에 첫 별이 뜬다. 외지몽이 얼라별에서 막 도착해 대키미와 눈이 마주친다.",
     "composition": "keyvisual", "style": "anime_sunset",
     "scene": "a summer dusk over a Daegu park hill, sky fading from peach to violet with the first stars, a tiny shooting star, "
              "the 83 Tower silhouette and warm city lights far away",
     "props": "a grassy hilltop in the foreground with fireflies starting to glow",
     "cast": "duo: 외지몽(호기심) + 대키미(반김)"},
    {"id": "spaceship_night", "name": "얼라별 우주선 착륙",
     "story": "별밤 공원에 작은 우주선이 내려앉았다. 외지몽이 내려서고 대키미가 반긴다.",
     "composition": "keyvisual_top", "style": "storybook_pastel",
     "scene": "a dreamy starry night in a Daegu park where a small cute round spaceship has softly landed far behind, glowing "
              "sparkles and light dust, the 83 Tower and city lights in the distance",
     "props": "a soft lawn in the foreground with glowing dandelions",
     "cast": "duo 또는 solo: 외지몽 주인공 + 대키미"},
    {"id": "fireworks", "name": "불꽃놀이 밤하늘",
     "story": "축제 마지막 밤 불꽃이 터지는 하늘 아래, 두 친구가 같이 올려다보며 웃는다.",
     "composition": "keyvisual", "style": "anime_night",
     "scene": "a summer night sky full of soft pastel fireworks over a Daegu park lake, reflections on the water, "
              "the 83 Tower glowing far away",
     "props": "a grassy bank in the foreground with string lights",
     "cast": "duo: 신남·기쁨 자세"},
    {"id": "firefly_lake", "name": "반딧불 호숫가",
     "story": "반딧불이 떠다니는 호숫가 밤. 조용하고 몽환적인 분위기 속 두 친구의 대화.",
     "composition": "keyvisual_top", "style": "storybook_pastel",
     "scene": "a calm summer night by a park lake in Daegu with hundreds of fireflies, starry sky, glowing reeds, "
              "the 83 Tower softly lit across the water",
     "props": "a lakeside lawn in the foreground",
     "cast": "duo: 차분·미소 자세"},
]

DIALECT_ART_MODES = {
    "sculpture": "나노 바나나가 사투리를 거대한 입체 글자 조형물로 그림 — 캐릭터가 그 위에 올라앉고 기대고 매달림",
    "motif": "글자 획에 마스코트 모티브(더듬이·고양이 귀·리본 꼬리·발바닥 패드, 하늘색·초록색)를 넣은 사투리 레터링",
}


def catalog_text() -> str:
    rows = [f"- {c['id']} ({c['name']}): {c['story']} [구도 {c['composition']}] [그림체 {c.get('style', '')}] "
            f"[캐스팅 {c['cast']}]\n  scene: {c['scene']}\n  object: {c['props']}" for c in CONCEPTS]
    return "\n".join(rows)


def get(cid: str) -> dict | None:
    return next((c for c in CONCEPTS if c["id"] == cid), None)
