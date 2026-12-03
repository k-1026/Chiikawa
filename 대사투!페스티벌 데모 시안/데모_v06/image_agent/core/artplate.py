"""아트 판(art plate): 나노 바나나가 포스터의 '틀' 자체를 그린다.

- 구도(COMPOSITIONS): 제목 자리·정보 자리·캐릭터 자리를 화면 % 로 정해 두고, 코드가 그 배치를 그린 '구도 가이드' 그림을
  나노 바나나에 함께 보낸다. 나노 바나나는 그 구도대로 장면을 그리고, 정보 자리에는 글자 없는 빈 물건(간판·현수막·
  무대 막·티켓 등)을, 캐릭터 자리에는 빈 땅·빈 공간을 남긴다.
- 그림체(ART_STYLES): 같은 구도도 그림체를 바꾸면 전혀 다른 포스터가 된다.
- 캐릭터는 원본 PNG(자세 라이브러리)를 코드가 캐릭터 자리에 얹는다 (AI 가 캐릭터를 그리지 않음).
- 날짜·장소 같은 정보 글자는 코드가 쓴다(오타 0). 제목만 AI 레터링을 그리고, 글자를 다시 읽어 틀리면 코드 제목으로 되돌린다.

시안(draft) = 나노 바나나 2 Lite 저해상도, 최종본(final) = 나노 바나나 2 고화질. 같은 설정(사이드카 json)으로 다시 그린다.
"""
from __future__ import annotations

import io
import json
import re
from pathlib import Path

from . import config, render

# 화면 % 좌표. title/info: (x, y, w, h). chars: (가운데 x, 발 y, 폭 w)
COMPOSITIONS = {
    "sky_sign": {
        "desc": "위쪽 넓은 하늘에 제목, 가운데에 커다란 빈 간판/현수막, 아래 땅 양쪽에 캐릭터 자리",
        "title": (8, 7, 84, 19), "info": (14, 30, 72, 34),
        "chars": [(21, 89, 28), (80, 89, 26)],
        "solo": [(24, 90, 38)], "extra": [(50, 92, 13), (7, 72, 11), (93, 72, 11)],
    },
    "giant_object": {
        "desc": "화면 가운데를 꽉 채우는 아주 큰 물건(무대·TV·티켓·도시락통 등) 하나, 그 앞면이 정보판, 캐릭터는 물건 아래 모서리에서 기대거나 걸터앉음",
        "title": (8, 6, 84, 17), "info": (16, 27, 68, 44),
        "chars": [(17, 89, 25), (83, 89, 23)],
        "solo": [(20, 90, 34)], "extra": [(50, 92, 13), (8, 66, 11), (92, 66, 11)],
    },
    "diagonal": {
        "desc": "왼쪽 위에서 오른쪽 아래로 흐르는 대각선 구도. 왼쪽 위 제목, 오른쪽에 큰 캐릭터, 왼쪽 아래에 빈 정보판",
        "title": (6, 6, 62, 20), "info": (6, 56, 52, 32),
        "chars": [(74, 76, 40), (89, 89, 16)],
        "solo": [(73, 80, 46)], "extra": [(64, 92, 12), (88, 42, 12)],
    },
    "stage": {
        "desc": "축제 무대. 위쪽 무대 간판 자리에 제목, 무대 위 가운데에 캐릭터 둘, 무대 앞 아래쪽에 가로로 긴 빈 현수막",
        "title": (10, 7, 80, 18), "info": (6, 68, 88, 21),
        "chars": [(36, 63, 26), (64, 63, 24)],
        "solo": [(50, 64, 34)], "extra": [(13, 62, 14), (87, 62, 14)],
    },
    "side_column": {
        "desc": "왼쪽 절반은 캐릭터가 노는 장면, 오른쪽에 세로로 긴 빈 깃발/세로 간판. 제목은 위쪽 가로로",
        "title": (6, 5, 88, 16), "info": (54, 25, 40, 60),
        "chars": [(28, 88, 38), (34, 50, 18)],
        "solo": [(27, 89, 46)], "extra": [(9, 64, 12), (46, 89, 11)],
    },
    "window": {
        "desc": "가운데 동그란 창(또는 아치·액자) 안에 캐릭터 둘이 보이고, 위에 제목, 아래쪽에 가로로 긴 빈 정보 띠",
        "title": (8, 6, 84, 17), "info": (8, 71, 84, 18),
        "chars": [(40, 64, 22), (61, 64, 20)],
        "solo": [(50, 64, 30)], "extra": [(14, 66, 14), (86, 66, 14)],
    },
}

# 포스터 전용 구도: 한눈에 시선 — 큰 제목, 사투리 글자(hero), 마스코트, 핵심 문구(message), 정보는 작은 한 줄(info).
# 프로그램·축제 설명은 카드뉴스로 (포스터에 정보판 없음).
COMPOSITIONS.update({
    "duel": {
        "kind": "poster",
        "desc": "마주 보기·토론·대결. 위에 제목, 그 아래 두 캐릭터 사이 위쪽에 큰 사투리 글자, 캐릭터는 왼쪽·오른쪽에서 마주 봄",
        "title": (8, 4, 84, 15), "hero": (12, 21, 76, 19), "message": (10, 75, 80, 7), "info": (7, 84, 86, 4.5),
        "chars": [(24, 73, 30), (76, 73, 30)],
        "solo": [(50, 73, 40)], "extra": [(50, 73, 15), (9, 50, 11), (91, 50, 11)],
    },
    "giant_word": {
        "kind": "poster",
        "desc": "화면 가운데 거대한 사투리 글자 조형물, 캐릭터가 글자 위에 올라앉고 앞에 기댐",
        "title": (8, 4, 84, 14), "hero": (5, 30, 90, 28), "message": (10, 74, 80, 7), "info": (7, 83.5, 86, 4.5),
        "chars": [(24, 35, 13), (76, 71, 26)],
        "solo": [(70, 72, 34)], "extra": [(52, 35, 11), (16, 72, 16)],
    },
    "spotlight": {
        "kind": "poster",
        "desc": "주인공 하나를 크게. 위에 제목, 오른쪽 위에 사투리가 만화 효과음처럼 터져 나오고, 왼쪽 아래 큰 주인공",
        "title": (6, 4, 88, 14), "hero": (40, 20, 56, 24), "message": (8, 78, 84, 6), "info": (7, 85.5, 86, 4),
        "chars": [(34, 77, 46), (84, 77, 22)],
        "solo": [(36, 77, 54)], "extra": [(64, 77, 14), (90, 58, 10)],
    },
    "scene_wide": {
        "kind": "poster",
        "desc": "넓은 장면(교실·야시장·역 등). 사투리 글자는 장면 위쪽 간판·칠판 자리에, 캐릭터는 장면 아래쪽에서 연기",
        "title": (8, 4, 84, 14), "hero": (14, 19, 72, 16), "message": (10, 79, 80, 6.5), "info": (7, 87, 86, 4),
        "chars": [(30, 76, 28), (70, 76, 26)],
        "solo": [(50, 76, 38)], "extra": [(12, 78, 14), (88, 78, 14), (50, 60, 12)],
    },
})


# 키비주얼 포스터 (2026-12-03 사용자 목표 레퍼런스: inputs/references/target_*.webp)
# 그림 한 장이 곧 포스터: 위 30% 특대 두 줄 제목(별 궤적이 감쌈) · 가운데 빛나는 빈 말풍선 둘 · 아래 절반 마스코트 둘(우리 PNG)
# · 정보 한 줄만. 문구 띠·받침·바닥글·해시태그·머리말 없음.
COMPOSITIONS.update({
    "keyvisual": {
        "kind": "poster", "minimal": True,
        "desc": "위 30% 특대 두 줄 제목(별 궤적 고리가 감쌈), 가운데 빛나는 빈 말풍선 둘, 아래 절반 언덕·풍경 위 큰 캐릭터 둘, 맨 아래 정보 한 줄",
        "title": (7, 6, 86, 28), "hero": (22, 37, 56, 14), "info": (8, 90.5, 84, 4.2),
        "chars": [(27, 88, 47), (73, 88, 45)],
        "solo": [(50, 89, 60)], "extra": [(50, 88, 18), (9, 80, 13), (91, 80, 13)],
    },
    "keyvisual_top": {
        "kind": "poster", "minimal": True,
        "desc": "위 28% 특대 두 줄 제목, 바로 아래 정보 한 줄, 가운데 빛나는 빈 말풍선 둘, 아래 절반 큰 캐릭터 둘",
        "title": (7, 5, 86, 27), "info": (12, 33, 76, 4.2), "hero": (22, 41, 56, 13),
        "chars": [(27, 93, 47), (73, 93, 45)],
        "solo": [(50, 94, 60)], "extra": [(50, 92, 18), (9, 84, 13), (91, 84, 13)],
    },
})


def is_minimal(comp: str) -> bool:
    return bool((COMPOSITIONS.get(comp) or {}).get("minimal"))


def kv_info_line(c: dict) -> str:
    """키비주얼 정보 한 줄: 날짜 · 장소 (레퍼런스: '2027.08.20–22 · 대구 두류공원')."""
    return " · ".join(str(c[k]).strip() for k in ("date_big", "place") if c.get(k))


def is_poster(comp: str) -> bool:
    return (COMPOSITIONS.get(comp) or {}).get("kind") == "poster"


def info_line(c: dict) -> str:
    """포스터 정보 한 줄: 날짜 · 시간 · 장소 (작게)."""
    return " · ".join(str(c[k]).strip() for k in ("date_big", "date_sub", "place") if c.get(k))


ART_STYLES = {
    "clay3d": "cute 3D clay / soft vinyl toy diorama, rounded shapes, soft studio lighting, pastel but vivid",
    "flat_vector": "bold flat vector illustration, clean geometric shapes, limited bright palette, subtle grain",
    "paper_cut": "layered paper-cut craft collage, visible paper edges and soft drop shadows, handmade feel",
    "risograph": "risograph print style, 3-4 spot colors, halftone dots, slight misregistration, retro festival print",
    "watercolor": "storybook watercolor and colored pencil, warm hand-drawn textures, airy",
    "retro_comic": "retro Korean 90s comic / pop art, thick outlines, halftone shading, energetic speed lines",
    "night_neon": "summer night market with warm string lights and soft neon glow, cozy dark navy sky",
    "anime_night": "2D cel-shaded anime key visual, dreamy starry night sky in navy and violet, soft glow and sparkles, "
                   "painterly clouds, warm golden accents, detailed but calm",
    "anime_sunset": "2D cel-shaded anime key visual at dusk, sunset gradient from peach to violet with the first stars, "
                    "soft glow, painterly clouds",
    "storybook_pastel": "soft pastel storybook anime illustration, gentle grain, glowing fairy lights, calm dreamy mood",
}


def info_blank(path: Path, comp: str) -> bool:
    """아트 판의 정보 자리가 정말 비어 있는지(밝고 무늬가 적은 빈 면인지) 그림을 직접 본다.
    AI 가 빈 간판을 다른 곳에 그렸으면 False → 코드가 정보 상자를 카드로 바꿔 글자가 읽히게 한다."""
    from PIL import Image, ImageFilter, ImageStat
    im = Image.open(path).convert("L")
    W, H = im.size
    x, y, w, h = COMPOSITIONS[comp]["info"]
    box = (W * (x + w * .12) / 100, H * (y + h * .12) / 100, W * (x + w * .88) / 100, H * (y + h * .88) / 100)
    reg = im.crop(tuple(int(v) for v in box)).resize((200, max(20, int(200 * h / w * 1.4))))
    edges = ImageStat.Stat(reg.filter(ImageFilter.FIND_EDGES)).mean[0]
    return edges <= 14 and ImageStat.Stat(reg).mean[0] >= 190


def ratio_of(fmt: str) -> str:
    return render.GEMINI_RATIOS.get((fmt or "poster").lower(), "2:3")


def _px(ratio: str, width: int = 512) -> tuple[int, int]:
    a, b = (int(x) for x in ratio.split(":"))
    return width, int(width * b / a)


def char_box(spot) -> tuple[float, float, float, float]:
    """캐릭터 자리 (x, y, w) → 화면 % 상자 (x, y, w, h). 캐릭터는 폭의 약 1.25배 높이."""
    cx, foot, w = spot
    h = w * 1.25
    return cx - w / 2, foot - h, w, h


def guide_png(comp: str, fmt: str) -> bytes:
    """구도 가이드: 테두리·글자 없이 흐린 색면만 (테두리를 그대로 따라 그리는 것을 막음).
    연한 하늘색 = 제목 자리(차분하게), 흰색 = 정보 자리(빈 물건 앞면), 나머지 = 중간 회녹색(자유롭게 장면)."""
    from PIL import Image, ImageDraw, ImageFilter
    c = COMPOSITIONS[comp]
    W, H = _px(ratio_of(fmt))
    im = Image.new("RGB", (W, H), (176, 190, 176))
    d = ImageDraw.Draw(im)

    def area(r, fill):
        x, y, w, h = r
        d.rounded_rectangle((W * x / 100, H * y / 100, W * (x + w) / 100, H * (y + h) / 100), radius=W // 30, fill=fill)

    area(c["title"], (205, 228, 250))
    if c.get("kind") == "poster":
        area(c["hero"], (250, 210, 225))
        if c.get("message"):
            area(c["message"], (205, 228, 250))
        area(c["info"], (205, 228, 250))
    else:
        area(c["info"], (255, 255, 255))
    im = im.filter(ImageFilter.GaussianBlur(W / 90))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


CAST_MODES = {"solo": "캐릭터 한 명을 크게 (주인공 한 컷)", "duo": "둘이 마주 보며 반응",
              "troupe": "여러 자세로 4~5명이 무리 지어 (같은 캐릭터 다른 자세도 가능)"}


def cast_spots(comp: str, mode: str = "duo") -> list:
    """캐스팅 방식별 캐릭터 자리 목록. solo: 큰 자리 1개, duo: 2개, troupe: 2개 + 작은 자리들."""
    c = COMPOSITIONS[comp]
    if mode == "solo":
        return list(c.get("solo") or c["chars"][:1])
    if mode == "troupe":
        return list(c["chars"]) + list(c.get("extra") or [])
    return list(c["chars"])


def spots_text(comp: str, mode: str = "duo") -> str:
    """캐릭터 자리를 글로: 'lower-left (around 20% from left, standing at 93% height)' 처럼."""
    out = []
    for cx, foot, w in cast_spots(comp, mode):
        hx = "left" if cx < 40 else ("right" if cx > 60 else "center")
        vy = "bottom" if foot > 85 else ("middle" if foot > 55 else "upper")
        size = "big" if w >= 30 else ("medium" if w >= 18 else "small")
        out.append(f"a {size} open spot at the {vy}-{hx}")
    return "; ".join(out) + (" (never write any numbers, labels, percentages or markers in the artwork)")


PLATE_PROMPT = """Create a vertical {ratio} illustrated ARTWORK for a summer festival poster.
Art style: {style}
Scene and mood: {scene}
Color direction: {palette}
The attached blurry color map is ONLY a placement map. Do not copy its colors, soft shapes or edges into the artwork:
- Light blue area = where a big title will be added later: keep that part calm and simple (open sky, plain wall or soft gradient).
- White area = draw {obj} exactly there, filling it, with a large completely BLANK flat surface facing the viewer (text is added later).
- Gray-green area = the rest of the scene. Characters will be added later at: {spots}. Make those spots plain natural
  ground or floor that simply continues the scene (no frames, no panels, no platforms, no boxes, no picture-in-picture).
- Everywhere else: rich, polished decorative details that fit the scene.
Strictly: no text, no letters, no numbers, no logos, no watermark, no people, no animals, no mascots or characters anywhere."""

POSTER_PLATE_PROMPT = """Create a vertical {ratio} illustrated key-visual ARTWORK for a summer festival poster that grabs attention at a glance.
Art style: {style}
Concept scene and mood: {scene}
Color direction: {palette}
The attached blurry color map is ONLY a placement map. Do not copy its colors, soft shapes or edges into the artwork:
- Light blue areas = a big title (top), a slogan line and a small info line will be added later there: keep those parts calm
  and simple (open sky, plain wall, curtain or soft gradient), no busy detail.
- Pink area = a big piece of 3D lettering will be added later there: keep it a calm open backdrop that frames it nicely
  (soft light, glow or simple background), nothing important drawn there.
- Gray-green area = the concept scene with its props: {obj}. Characters will be added later at: {spots}. Make those spots
  plain ground, floor or space that simply continues the scene (no frames, no panels, no boxes, no picture-in-picture).
- Make it one strong, dramatic, eye-catching scene (lighting, depth, festive energy), not a flat background.
Strictly: no text, no letters, no numbers, no logos, no watermark, no people, no animals, no mascots or characters anywhere."""

KEYVISUAL_PLATE_PROMPT = """Create a vertical {ratio} anime-style KEY VISUAL illustration for a summer festival poster — one beautiful,
dreamy picture that IS the poster (like a movie key visual), not a background with boxes.
Art style: {style}
Scene and mood: {scene}
Color direction: {palette}
The attached blurry color map is ONLY a placement map. Do not copy its colors, soft shapes or edges into the artwork:
- Light blue area at the top = a huge two-line title will be added there later. Keep it open sky, but draw a glowing
  shooting-star trail / ring of golden light dust that loops AROUND that area like an orbit (around it, not across its middle).
- Pink area in the middle = draw TWO glowing, completely EMPTY speech bubbles there (one soft sky-blue, one soft green), made of
  light and sparkles, side by side, linked by a trail of glittering light dust. Absolutely nothing written inside them.
- The lower half = the scene: {obj}. Two characters will be added later at: {spots}. Make those spots open ground (grass hill,
  path or plaza) in the foreground that simply continues the scene — no frames, no platforms, no boxes.
- Small light-blue strip = one short info line will be added there: keep it calm and dark enough for small white text.
- Soft depth: glowing city lights and landmarks far behind, a few dark leaves or grass silhouettes in the very front corners.
Strictly: no text, no letters, no numbers, no logos, no watermark, no people in the foreground, no animals,
no mascots or characters anywhere (small distant crowd silhouettes are fine)."""

TITLE_PROMPT = """Design a hand-lettered Korean festival title logo that reads exactly "{text}" ({n} Hangul syllables: {chars}).
All {n} syllables must be the same size, same weight and same style — do not emphasize any single syllable.
Lettering style: {look}. Overall art style to match: {style}. Colors: {colors}.
Thick, bold, playful, very legible, with depth (outline / shadow / extrusion) built into the letters.
{layout}
Place only the logo on a pure flat white (#FFFFFF) background, centered, with generous white margin. No other text, no characters, no frame."""


def _save(run_dir: Path, name: str, data: bytes, meta: dict) -> str:
    rel = render._save_bg(run_dir, name, data)
    (run_dir / rel).with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return rel.replace("\\", "/")


UPSCALE_PLATE = """The FIRST attached image is an approved draft of this artwork. Recreate it as a polished, high-resolution final:
keep exactly the same composition, the same objects in the same positions and sizes, the same blank sign/banner surface
in the same place, the same open spots and the same color scheme. Only add detail, cleaner shapes, better lighting and texture.
"""


def make_plate(run_dir: Path, comp: str, style: str, scene: str, obj: str, palette: str, fmt: str = "poster",
               stage: str = "final", name: str = "plate", draft: bytes | None = None,
               cast_mode: str = "duo") -> tuple[str, str]:
    """아트 판 한 장. 반환 (경로, 쓴 모델). Gemini 를 못 쓰면 무료 그림(구도 가이드 없이)으로."""
    if comp not in COMPOSITIONS:
        raise ValueError(f"composition 은 {sorted(COMPOSITIONS)} 중 하나")
    style_txt = ART_STYLES.get(style, style)
    ratio = ratio_of(fmt)
    tpl = KEYVISUAL_PLATE_PROMPT if is_minimal(comp) else (POSTER_PLATE_PROMPT if is_poster(comp) else PLATE_PROMPT)
    prompt = tpl.format(ratio=ratio, style=style_txt, scene=scene, palette=palette or "bright and harmonious",
                        obj=obj or ("festival props that fit the concept" if is_poster(comp) else "a big blank wooden signboard"),
                        spots=spots_text(comp, cast_mode))
    meta = {"kind": "plate", "composition": comp, "style": style, "scene": scene, "object": obj, "palette": palette,
            "format": fmt, "stage": stage, "cast_mode": cast_mode}
    try:
        if not config.GEMINI_API_KEY and render.art_mode() != "gpt":
            raise RuntimeError("Gemini 키 없음")
        imgs = ([draft] if draft else []) + [guide_png(comp, fmt)]
        data, model = render.gemini_generate((UPSCALE_PLATE + "\n" if draft else "") + prompt, ratio, stage, images=imgs)
        meta["model"] = model
        return _save(run_dir, f"{name}.png", data, meta), model
    except Exception as e:
        print(f"  (나노 바나나 아트 판 실패 → 무료 그림으로 대신: {str(e)[:150]})", flush=True)
        c = COMPOSITIONS[comp]
        free = (f"{style_txt}. {scene}. Composition: {c['desc']}. The sign/banner surface is blank. "
                "No text, no letters, no people, no characters.")
        data = render._pollinations(free)
        meta["model"] = "pollinations"
        return _save(run_dir, f"{name}.jpg", data, meta), "pollinations"


def _read_title(png: bytes) -> dict:
    """그린 제목을 Gemini 가 다시 읽는다: 글자가 맞는지, 글자 크기가 고른지, 다른 글자가 섞였는지."""
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    q = ('이 그림 속 글자를 한 글자도 고치지 말고 그대로 읽어라. JSON 하나만: '
         '{"text": "읽은 글자 전부", "equal_size": 글자 크기가 서로 거의 같으면 true, "other_text": 다른 글자·숫자가 더 있으면 true}')
    for model in [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS]:
        try:
            r = client.models.generate_content(
                model=model, contents=[types.Part.from_bytes(data=png, mime_type="image/png"), q],
                config=types.GenerateContentConfig(response_mime_type="application/json"))
            return json.loads(r.text or "{}", strict=False)
        except Exception:
            continue
    return {}


def make_title(run_dir: Path, text: str, look: str, style: str, colors: str, stage: str = "final",
               name: str = "title", tries: int = 2, draft: bytes | None = None,
               two_lines: bool = False) -> tuple[str, str]:
    """AI 제목 레터링(배경 투명 PNG). 다시 읽어서 글자가 정확하고 크기가 고르면 경로를, 아니면 ("", 이유)."""
    from PIL import Image
    from .cutout import remove_white_bg
    if not config.GEMINI_API_KEY or render.art_mode() in ("off", "gpt"):   # 그림 스위치가 있으면 제목은 코드 글자(오타 0)
        return "", "Gemini 키가 없거나 그림 스위치가 켜져 코드 제목을 씀"
    chars = ", ".join(ch for ch in text if ch.strip())
    words = text.split()
    layout = (f'Set it in TWO stacked, centered lines: "{words[0]}" on the first line and "{" ".join(words[1:])}" on the second line, '
              "both lines huge and about the same width. Every letter has a thick dark navy outline and a soft drop shadow "
              "(so it stays readable on a night sky)." if two_lines and len(words) > 1 else "")
    prompt = TITLE_PROMPT.format(text=text, n=len([c for c in text if c.strip()]), chars=chars, look=look or "chunky 3D",
                                 style=ART_STYLES.get(style, style), colors=colors or "bright", layout=layout)
    why = ""
    for k in range(tries):
        try:
            if draft:
                data, model = render.gemini_generate(
                    "The attached image is the approved draft of this title lettering. Recreate the SAME lettering design "
                    "(same letter shapes, colors, outline and depth) in high resolution, sharper and cleaner.\n" + prompt,
                    "4:3" if two_lines else "16:9", stage, images=[draft])
            else:
                data, model = render.gemini_generate(prompt, "4:3" if two_lines else "16:9", stage)
        except Exception as e:
            return "", f"레터링 생성 실패: {str(e)[:120]}"
        got = _read_title(data)
        read = re.sub(r"\s", "", str(got.get("text", "")))
        if read == re.sub(r"\s", "", text) and got.get("equal_size") is not False and not got.get("other_text"):
            im = remove_white_bg(Image.open(io.BytesIO(data)))
            im = im.crop(im.getbbox() or (0, 0, *im.size))
            buf = io.BytesIO()
            im.save(buf, "PNG")
            meta = {"kind": "title", "text": text, "look": look, "style": style, "colors": colors, "stage": stage,
                    "model": model, "two_lines": two_lines}
            return _save(run_dir, f"{name}.png", buf.getvalue(), meta), ""
        why = f"읽은 글자 '{read}'" + (", 글자 크기가 고르지 않음" if got.get("equal_size") is False else "") \
              + (", 다른 글자 섞임" if got.get("other_text") else "")
        print(f"  (제목 레터링 {k + 1}회: {why} → 다시)", flush=True)
    return "", f"AI 레터링이 정확하지 않아 코드 제목을 씀 ({why})"


ICON_PROMPT = """Draw a matching set of {n} sticker-style icons arranged in a {cols} x {rows} grid on a pure flat white (#FFFFFF) background.
Each icon is a separate, self-contained object with lots of white space around it (icons must not touch each other).
Art style for all icons (must match the poster): {style}. Colors: {colors}.
Make them rich, characterful and specific — NOT generic flat UI icons, not plain circles, not numbers.
Icons, in reading order (left to right, top to bottom):
{items}
Strictly: no text, no letters, no numbers, no people, no animals or mascots, no frame, no background scenery."""


def _blobs(im, n: int, cols: int | None = None, rows: int | None = None):
    """흰 배경을 지운 그림에서 큰 덩어리 n 개의 상자(원래 크기 좌표)를 읽는 순서대로."""
    from collections import deque
    a = im.getchannel("A")
    k = max(1, im.width // 240)
    small = a.resize((im.width // k, im.height // k))
    w, h = small.size
    px = small.load()
    seen = bytearray(w * h)
    boxes = []
    for y in range(h):
        for x in range(w):
            if seen[y * w + x] or px[x, y] < 40:
                continue
            q, x0, y0, x1, y1, cnt = deque([(x, y)]), x, y, x, y, 0
            seen[y * w + x] = 1
            while q:
                cx, cy = q.popleft()
                cnt += 1
                x0, y0, x1, y1 = min(x0, cx), min(y0, cy), max(x1, cx), max(y1, cy)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and px[nx, ny] >= 40:
                        seen[ny * w + nx] = 1
                        q.append((nx, ny))
            boxes.append((cnt, (x0 * k, y0 * k, (x1 + 1) * k, (y1 + 1) * k)))
    # 조각(말풍선·그림자 등)을 칸별로 묶는다: 조각 가운데가 속한 격자 칸의 상자에 합침
    cols = cols or (2 if n in (2, 4) else min(3, n))
    rows = rows or (n + cols - 1) // cols
    cells = {}
    big = max((c for c, _ in boxes), default=0)
    for cnt, (x0, y0, x1, y1) in boxes:
        if cnt < big * 0.01:          # 먼지 같은 아주 작은 점은 버림
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        key = (min(rows - 1, int(cy * rows / im.height)), min(cols - 1, int(cx * cols / im.width)))
        b = cells.get(key)
        cells[key] = (x0, y0, x1, y1) if not b else (min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1))
    if len(cells) < n:
        return []
    return [cells[k] for k in sorted(cells)][:n]


def make_icons(run_dir: Path, items: list[str], style: str, colors: str, stage: str = "final", name: str = "icons",
               draft: bytes | None = None) -> tuple[list[str], str]:
    """프로그램 아이콘 세트를 한 장에 그려 하나씩 오려 낸다 (배경 투명 PNG). 반환 (경로들, 쓴 모델 또는 실패 이유)."""
    from PIL import Image
    from .cutout import remove_white_bg
    n = len(items)
    if not n or not config.GEMINI_API_KEY:
        return [], "아이콘 없음"
    cols = 2 if n in (2, 4) else min(3, n)
    rows = (n + cols - 1) // cols
    prompt = ICON_PROMPT.format(n=n, cols=cols, rows=rows, style=ART_STYLES.get(style, style), colors=colors or "bright",
                                items="\n".join(f"{i}. {x}" for i, x in enumerate(items, 1)))
    if draft:
        prompt = ("The attached image is the approved draft of this icon set. Recreate the SAME icons (same objects, "
                  "same arrangement and colors) in high resolution, sharper and more detailed.\n" + prompt)
    try:
        data, model = render.gemini_generate(prompt, "1:1" if cols == rows else "4:3", stage, images=[draft] if draft else None)
    except Exception as e:
        return [], f"아이콘 생성 실패: {str(e)[:120]}"
    sheet = render._save_bg(run_dir, f"{name}_sheet.png", data)
    meta = {"kind": "icons", "items": items, "style": style, "colors": colors, "stage": stage, "model": model}
    (run_dir / sheet).with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    cut = remove_white_bg(Image.open(io.BytesIO(data)))
    boxes = _blobs(cut, n)
    if not boxes:   # 덩어리를 못 찾으면 격자로 자르기
        W, H = cut.size
        boxes = [(c * W // cols, r * H // rows, (c + 1) * W // cols, (r + 1) * H // rows)
                 for r in range(rows) for c in range(cols)][:n]
    out = []
    for i, b in enumerate(boxes, 1):
        pad = 8
        ic = cut.crop((max(0, b[0] - pad), max(0, b[1] - pad), min(cut.width, b[2] + pad), min(cut.height, b[3] + pad)))
        ic = ic.crop(ic.getbbox() or (0, 0, *ic.size))
        buf = io.BytesIO()
        ic.save(buf, "PNG")
        out.append(render._save_bg(run_dir, f"{name}_{i}.png", buf.getvalue()).replace("\\", "/"))
    return out, model


HOLDERS = ["message", "time", "place"]   # 순서: 메시지 리본, 시간 태그, 장소 명판
HOLDER_PROMPT = """Draw 3 separate BLANK text-holder graphics stacked vertically (one per row) on a pure flat white (#FFFFFF) background,
with lots of white space between them (they must not touch). They will hold Korean text added later, so they must be EMPTY.
Art style (must match the poster exactly): {style}. Colors: {colors}.
Row 1: a wide decorative ribbon banner for a slogan, about 6:1 wide, with folded tails.
Row 2: a small rounded tag / label, about 3:1 wide.
Row 3: a long name plate / signboard strip, about 7:1 wide.
Each holder must have a large plain LIGHT-colored (cream / pale) flat center surface so dark text is readable on it.
Rich, crafted and specific to the art style — not a plain flat rectangle, not generic UI.
Strictly: no text, no letters, no numbers, no icons, no people, no characters, no scenery."""


def make_holders(run_dir: Path, style: str, colors: str, stage: str = "final", name: str = "holders",
                 draft: bytes | None = None) -> tuple[list[str], str]:
    """글자 받침 3종(메시지 리본·시간 태그·장소 명판)을 그림체에 맞게 그려 오려 낸다. 반환 (경로들, 모델 또는 실패 이유)."""
    from PIL import Image
    from .cutout import remove_white_bg
    if not config.GEMINI_API_KEY:
        return [], "Gemini 키 없음"
    prompt = HOLDER_PROMPT.format(style=ART_STYLES.get(style, style), colors=colors or "bright")
    if draft:
        prompt = ("The attached image is the approved draft of these text holders. Recreate the SAME holders (same shapes, "
                  "colors, order) in high resolution, sharper and more detailed, still completely blank.\n" + prompt)
    try:
        data, model = render.gemini_generate(prompt, "3:4", stage, images=[draft] if draft else None)
    except Exception as e:
        return [], f"받침 생성 실패: {str(e)[:120]}"
    sheet = render._save_bg(run_dir, f"{name}_sheet.png", data)
    meta = {"kind": "holders", "style": style, "colors": colors, "stage": stage, "model": model}
    (run_dir / sheet).with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    cut = remove_white_bg(Image.open(io.BytesIO(data)))
    boxes = _blobs(cut, 3, cols=1, rows=3)
    if not boxes:
        return [], "받침 3개를 찾지 못함"
    out = []
    for key, b in zip(HOLDERS, boxes):
        ic = cut.crop((max(0, b[0] - 4), max(0, b[1] - 4), min(cut.width, b[2] + 4), min(cut.height, b[3] + 4)))
        ic = ic.crop(ic.getbbox() or (0, 0, *ic.size))
        buf = io.BytesIO()
        ic.save(buf, "PNG")
        out.append(render._save_bg(run_dir, f"{name}_{key}.png", buf.getvalue()).replace("\\", "/"))
    return out, model


# 정보 글자도 그림체에 맞게 AI 가 그린다 (받침 + 글자 한 몸). 다시 읽어 한 글자라도 틀리면 받침+코드 글자로 대신.
LETTER_KEYS = {   # content 키 → (그릴 모양, 비율)
    "kicker":   ("a slim wide label strip with the text on it in ONE single line", "21:9"),
    "message":  ("a wide decorative ribbon banner with folded tails, the slogan lettered on the ribbon", "21:9"),
    "date_big": ("big bold date lettering only (no banner, no box) in ONE single line - the most important info, very legible numerals", "21:9"),
    "date_sub": ("a small wide tag / label with the text on it in ONE single line", "21:9"),
    "place":    ("a long name plate / signboard strip with the text on it in ONE single line", "21:9"),
    "info_line": ("a slim small info strip with the text on it in ONE single line, quiet and secondary", "21:9"),
}
DIALECT_SHAPES = {   # 사투리 글자(hero) — 포스터의 주인공급 그래픽
    "sculpture": ("a GIANT chunky 3D lettering sculpture of this word, standing like a festival photo-zone landmark, "
                  "thick solid letters with flat tops that small characters could sit on, dramatic light and shadow, "
                  "exclamation energy", "16:9"),
    "motif": ("big playful bold lettering of this word where the letter strokes carry mascot motifs: a few letters sprout two "
              "thin antennae with little round tips, small pointed cat ears with pink insides on some letters, a curled tail "
              "with a pink ribbon on the last letter, pink paw-pad dots as accents; letters colored sky blue (#6DCFF5) and "
              "fresh green (#4CC85A) with a dark navy outline. Only motifs on letters - do NOT draw any animal or character", "16:9"),
}
LETTER_PROMPT = """Design ONE piece of Korean festival poster typography on a pure flat white (#FFFFFF) background:
{shape}.
The text must read EXACTLY: "{text}"
Copy every Hangul syllable, digit and symbol exactly, in this order, nothing added or removed ({n} characters, spaces ignored).
Art style (must match the poster exactly - letters AND holder made in this style): {style}. Colors: {colors}.
The lettering itself should be crafted in that style (shape, depth, texture, outline), not a plain computer font,
but stay very easy to read, all letters the same size, with strong contrast against its holder.
Letter color: ONE main color (at most one extra accent color for a single word) - never a different color per letter, no rainbow.
Strictly: no other text, no extra words, no icons, no people, no characters, no scenery. Lots of white margin around it.
The background must be pure flat white everywhere - no paper texture, no torn paper, no backdrop, no ground shadow."""


def _norm(t) -> str:
    return re.sub(r"\s", "", str(t)).replace("～", "~").replace("．", ".")


def make_letter(run_dir: Path, key: str, text: str, style: str, colors: str, stage: str = "final",
                name: str = "letter", tries: int = 2, draft: bytes | None = None,
                style_ref: bytes | None = None, shape: tuple | None = None) -> tuple[str, str]:
    """정보 글자 한 덩이를 그림체로 그린다. 다시 읽어 정확하면 (경로, 모델), 아니면 ("", 이유)."""
    from PIL import Image
    from .cutout import remove_white_bg
    if not config.GEMINI_API_KEY or render.art_mode() in ("off", "gpt") or not text or (key not in LETTER_KEYS and not shape):
        return "", "레터링 안 함"
    shape, ratio = shape or LETTER_KEYS[key]
    prompt = LETTER_PROMPT.format(shape=shape, text=text, n=len(_norm(text)), style=ART_STYLES.get(style, style),
                                  colors=colors or "bright")
    if draft:
        prompt = ("The attached image is the approved draft of this lettering. Recreate the SAME design (same holder, "
                  "letter shapes, colors and layout) in high resolution, sharper and cleaner, with the exact same text.\n" + prompt)
    imgs = ([draft] if draft else []) + ([style_ref] if style_ref else [])
    if style_ref:
        prompt = (f"The {'LAST' if draft else 'attached'} image is the poster artwork this lettering will sit on. "
                  "Make the lettering and its holder look like they belong in that artwork: same material, texture, "
                  "lighting and color mood. Do NOT copy anything else from it.\n" + prompt)
    why = ""
    for k in range(tries):
        try:
            data, model = render.gemini_generate(prompt, ratio, stage, images=imgs or None)
        except Exception as e:
            return "", f"{key} 레터링 생성 실패: {str(e)[:120]}"
        got = _read_title(data)
        read = _norm(got.get("text", ""))
        im = remove_white_bg(Image.open(io.BytesIO(data)))
        bb = im.getbbox() or (0, 0, *im.size)
        edges = sum((bb[0] <= 2, bb[1] <= 2, bb[2] >= im.width - 2, bb[3] >= im.height - 2))
        if edges >= 3:   # 바탕(종이 질감·그림자)이 안 지워져 사방에 붙어 있음
            why = "바탕이 안 지워짐"
            print(f"  ({key} 레터링 {k + 1}회: {why} → 다시)", flush=True)
            continue
        if read == _norm(text) and not got.get("other_text"):
            im = im.crop(bb)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            meta = {"kind": "letter", "key": key, "text": text, "style": style, "colors": colors, "stage": stage,
                    "model": model}
            return _save(run_dir, f"{name}.png", buf.getvalue(), meta), model
        why = f"읽은 글자 '{read}'"
        print(f"  ({key} 레터링 {k + 1}회: {why} → 다시)", flush=True)
    return "", f"{key} 레터링 부정확 ({why}) - 받침+코드 글자로 대신"


def palette_words(theme: dict) -> str:
    p = (theme or {}).get("palette") or {}
    return ", ".join(f"{k} {p[k]}" for k in ("primary", "secondary", "accent", "pop", "ink") if p.get(k)) or "bright"


def make_letters(run_dir: Path, content: dict, theme: dict, stage: str, prefix: str,
                 drafts: dict | None = None, cache: dict | None = None) -> list[str]:
    """content 의 kicker·message·날짜·시간·장소를 그림체 레터링으로 (병렬). content.art.letters 를 채운다."""
    from concurrent.futures import ThreadPoolExecutor
    art = content.setdefault("art", {})
    style, colors = art.get("style", ""), palette_words(theme)
    poster = is_poster(art.get("composition") or "")
    if is_minimal(art.get("composition") or ""):
        art["letters"] = {}
        return ["키비주얼: 정보 한 줄은 코드 글자 (AI 레터링은 제목만)"]
    if poster:
        content["info_line"] = info_line(content)
        jobs = {k: content[k] for k in ("kicker", "message", "info_line") if content.get(k)}
    else:
        jobs = {k: content[k] for k in LETTER_KEYS if content.get(k) and k != "info_line"}
    da = art.get("dialect_art") if isinstance(art.get("dialect_art"), dict) else {}
    da_mode = da.get("mode") if da.get("mode") in ("sculpture", "motif") else "sculpture"   # 옛 값(mosaic·body)은 조형물로
    if poster and da.get("text"):
        jobs["dialect"] = da["text"]
    drafts = drafts or {}
    cache = {} if cache is None else cache   # (그림체, 색, 키, 글) → 경로: 디자이너가 고쳐 다시 내도 같은 글이면 재사용
    letters, notes = {}, []
    for k in list(jobs):
        hit = cache.get((style, colors, content.get("background"), k, jobs[k]))
        if hit:
            letters[k] = {"src": hit, "text": jobs.pop(k)}
    ref = None
    bg = run_dir / str(content.get("background") or "_")
    if bg.is_file():   # 아트 판을 그림체 참고로 (작게 줄여서)
        from PIL import Image
        im = Image.open(bg).convert("RGB")
        im.thumbnail((768, 768))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        ref = buf.getvalue()
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {k: ex.submit(make_letter, run_dir, k, t, style, colors, stage, f"{prefix}_{k}", 2, drafts.get(k), ref,
                             DIALECT_SHAPES[da_mode] if k == "dialect" else None)
                for k, t in jobs.items()}
    for k, f in futs.items():
        rel, info = f.result()
        if rel:
            letters[k] = {"src": rel.replace("\\", "/"), "text": jobs[k]}
            cache[(style, colors, content.get("background"), k, jobs[k])] = letters[k]["src"]
        else:
            notes.append(info)
    art["letters"] = letters
    return [f"글자 레터링 {len(letters)}개 ({', '.join(letters)})"] + notes


def upgrade(root: Path, run_dir: Path, content: dict, theme: dict | None = None) -> list[str]:
    """고른 시안의 아트 판·제목을 같은 설정으로 최종 품질(나노 바나나 2)로 다시 그린다. 바꾼 경로 목록."""
    if render.art_mode() in ("off", "gpt"):   # 그림 스위치: 시안 그림을 그대로 최종본에 쓴다(다시 그리지 않음)
        return []
    art = content.get("art") or {}
    done = []

    def find(rel):
        for base in (root / "2_proposals", run_dir):
            f = base / rel
            if rel and f.is_file() and f.with_suffix(".json").is_file():
                return f, json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
        return None, None

    def on_white(f: Path) -> bytes:   # 투명 레터링을 흰 바탕 PNG 로 (참고 그림용)
        from PIL import Image
        im = Image.open(f).convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        buf = io.BytesIO()
        bg.convert("RGB").save(buf, "PNG")
        return buf.getvalue()

    f, m = find(content.get("background") or "")
    if m and m.get("kind") == "plate" and m.get("stage") != "final":
        rel, model = make_plate(run_dir, m["composition"], m["style"], m["scene"], m.get("object", ""),
                                m.get("palette", ""), m.get("format", "poster"), "final", "plate_final",
                                draft=on_white(f), cast_mode=m.get("cast_mode", "duo"))
        content["background"] = rel
        done.append(f"아트 판 → {rel} ({model})")
    f, t = find(art.get("title_img") or "")
    if t and t.get("stage") != "final":
        rel, why = make_title(run_dir, t["text"], t.get("look", ""), t.get("style", ""), t.get("colors", ""), "final",
                              "title_final", draft=on_white(f), two_lines=bool(t.get("two_lines")))
        if rel:
            art["title_img"] = rel
            done.append(f"제목 레터링 → {rel}")
        else:   # 최종 레터링이 틀리면 시안 레터링 대신 코드 제목으로 (시안 품질 그림을 최종에 쓰지 않음)
            art.pop("title_img", None)
            done.append(why)
        content["art"] = art
    holders = art.get("holders") or []
    if holders:
        sheet = str(Path(holders[0]).parent / (Path(holders[0]).stem.rsplit("_", 1)[0] + "_sheet.png")).replace("\\", "/")
        f, hm = find(sheet)
        if hm and hm.get("stage") != "final":
            paths, model = make_holders(run_dir, hm.get("style", ""), hm.get("colors", ""), "final", "holders_final",
                                        draft=on_white(f))
            if len(paths) == 3:
                art["holders"] = paths
                done.append(f"글자 받침 3종 → 고화질 ({model})")
            else:
                done.append(f"글자 받침 고화질 실패 — 시안 받침 유지: {model}")
        content["art"] = art
    if theme is not None:   # 정보 글자 레터링: 시안 레터링을 참고로 고화질, 시안에 없던 것은 새로
        drafts = {}
        for k, v in (art.get("letters") or {}).items():
            f, lm = find(v.get("src", ""))
            if f and lm and v.get("text") == content.get(k):
                drafts[k] = on_white(f)
        done += make_letters(run_dir, content, theme, "final", "letter_final", drafts)
        art = content["art"]
    icons = art.get("icons") or []
    if icons:
        sheet = str(Path(icons[0]).parent / (Path(icons[0]).stem.rsplit("_", 1)[0] + "_sheet.png")).replace("\\", "/")
        f, ic = find(sheet)
        if ic and ic.get("stage") != "final":
            paths, model = make_icons(run_dir, ic["items"], ic.get("style", ""), ic.get("colors", ""), "final",
                                      "icons_final", draft=on_white(f))
            if len(paths) == len(icons):
                art["icons"] = paths
                done.append(f"아이콘 {len(paths)}개 → 고화질 ({model})")
            else:
                done.append(f"아이콘 고화질 실패 — 시안 아이콘 유지: {model}")
        content["art"] = art
    return done
