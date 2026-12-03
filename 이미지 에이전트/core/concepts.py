"""포스터 컨셉 목록: 대사투 세계관(대키미 = 대구 토박이 고양이, 외지몽 = 얼라별에서 온 여행자)에 맞는 장면 아이디어.

포스터는 '한눈에 시선'이 목적이라 정보 대신 컨셉 장면 하나 + 사투리 글자 + 마스코트 + 핵심 문구로 승부한다.
에이전트는 이 목록에서 고르거나, 같은 결의 새 컨셉을 지어낼 수 있다 (세 안은 서로 다른 컨셉).
scene/props 는 나노 바나나에게 넘길 영어 설명 — 캐릭터는 그리지 않고, 캐릭터가 설 자리와 소품만 그린다.
"""
from __future__ import annotations

CONCEPTS = [
    {"id": "debate_stage", "name": "사투리 토론 무대",
     "story": "무대 위 토론 연단 두 개, 대키미와 외지몽이 마주 보고 토론한다. 대키미의 사투리가 무대 위로 크게 터져 나온다.",
     "composition": "duel",
     "scene": "a festival debate stage at night with spotlights, red curtains and a big audience area glow",
     "props": "two debate podiums with microphones facing each other on the left and right of the stage",
     "cast": "duo: 대키미(자신만만·당당) vs 외지몽(갸우뚱·놀람) 마주 보기"},
    {"id": "giant_word", "name": "거대 사투리 글자 조형물",
     "story": "공원 한가운데 서 있는 거대한 사투리 글자 조형물(포토존). 캐릭터들이 글자 위에 올라앉고 기대고 매달린다.",
     "composition": "giant_word",
     "scene": "a sunny city park festival plaza with trees, bunting flags and a big open photo-zone area in the middle",
     "props": "a low wide photo-zone platform where a giant lettering sculpture will stand",
     "cast": "troupe: 여러 자세로 글자 위·옆에 흩어져 놀기"},
    {"id": "first_arrival", "name": "외지몽, 대구에 처음 온 날",
     "story": "얼라별 우주선이 막 착륙했다. 외지몽이 내려서자 대키미가 사투리로 반긴다. 처음 듣는 말에 외지몽이 갸우뚱.",
     "composition": "spotlight",
     "scene": "a small cute round spaceship that has just landed in a Daegu park at golden hour, soft dust and sparkles",
     "props": "a small landed round spaceship with an open hatch and a little ramp",
     "cast": "duo 또는 solo: 외지몽(궁금해 갸우뚱) 주인공, 대키미가 반기기"},
    {"id": "dialect_class", "name": "사투리 교실",
     "story": "칠판 앞 대키미 선생님이 사투리를 가르치고, 외지몽 학생이 따라 한다.",
     "composition": "scene_wide",
     "scene": "a bright cozy classroom with a big green chalkboard, wooden desks and summer light through the windows",
     "props": "a big blank green chalkboard across the upper wall and a teacher's desk",
     "cast": "duo: 대키미(당당·설명) + 외지몽(손! 칭찬해·신남)"},
    {"id": "night_market", "name": "야시장 흥정",
     "story": "포장마차 불빛 아래 사투리로 흥정하는 대키미, 신기하게 구경하는 외지몽.",
     "composition": "scene_wide",
     "scene": "a lively Korean summer night market street with warm lanterns, food stalls and string lights",
     "props": "a pojangmacha food tent stall with a warm lamp in the middle",
     "cast": "duo 또는 troupe: 대키미(신남) + 외지몽(쿵쿵 발견)"},
    {"id": "daefrica_summer", "name": "대프리카 한여름",
     "story": "대구의 한여름 더위. 부채·수박·분수 앞에서 더위에 늘어진 캐릭터들, 그래도 축제는 신난다.",
     "composition": "spotlight",
     "scene": "a blazing hot Daegu summer day, heat shimmer, a cooling fountain, watermelon slices and hand fans",
     "props": "a round splash fountain and a parasol with a cooler box",
     "cast": "solo 또는 duo: 졸려·발라당 자세 + 신남 자세 대비"},
    {"id": "radio_live", "name": "사투리 라디오 생방송",
     "story": "ON AIR 불이 켜진 라디오 부스. 대키미 DJ의 사투리가 전파를 타고 퍼진다.",
     "composition": "duel",
     "scene": "a retro radio broadcasting studio booth with an on-air lamp, big microphones and sound waves",
     "props": "a radio desk with two big studio microphones and headphones on stands",
     "cast": "duo: 대키미(DJ·당당) + 외지몽(게스트·놀람)"},
    {"id": "translator", "name": "사투리 번역기",
     "story": "외지몽이 우주 번역기를 들이대지만 대키미의 사투리 앞에서 번역기가 고장 난다. 그래도 둘은 웃는다.",
     "composition": "spotlight",
     "scene": "a playful sci-fi festival corner with floating holograms and sparkling signal waves",
     "props": "a cute retro-futuristic translator gadget on a stand with blinking lights and signal waves",
     "cast": "duo: 외지몽(깜짝 놀람) + 대키미(메롱 장난)"},
]

DIALECT_ART_MODES = {
    "sculpture": "나노 바나나가 사투리를 거대한 입체 글자 조형물로 그림 — 캐릭터가 그 위에 올라앉고 기대고 매달림",
    "motif": "글자 획에 마스코트 모티브(더듬이·고양이 귀·리본 꼬리·발바닥 패드, 하늘색·초록색)를 넣은 사투리 레터링",
}


def catalog_text() -> str:
    rows = [f"- {c['id']} ({c['name']}): {c['story']} [구도 {c['composition']}] [캐스팅 {c['cast']}]" for c in CONCEPTS]
    return "\n".join(rows)


def get(cid: str) -> dict | None:
    return next((c for c in CONCEPTS if c["id"] == cid), None)
