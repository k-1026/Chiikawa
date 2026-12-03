"""기본 양식 조립기: 레이아웃 + 테마 + 내용(JSON) → HTML → PNG.

에이전트(LLM)는 CSS 를 처음부터 쓰지 않고, 아래 세 가지만 정한다.
  - layout : hero / ticket / split / type (표지·포스터),  point / recap / cta (카드뉴스 속지)
  - theme  : 색 팔레트, 제목 스타일, 배경, 질감, 장식 (컨셉마다 새로)
  - content: 들어갈 글과 그림
디테일(입체 제목, 말풍선, 질감, 장식 배치, 단위 계산)은 이 파일과 design/base.css 가 책임진다.
"""
import html
import json
import random
import re
from pathlib import Path

from . import config, render

DESIGN_DIR = config.ROOT / "design"
BASE_CSS = (DESIGN_DIR / "base.css").read_text(encoding="utf-8")

FORMATS = {           # 규격 이름 → render.PAGES 키
    "poster": "A3", "A3": "A3",
    "card": "card", "cardnews": "card",
    "story": "story", "square": "square",
}
LAYOUTS = {"hero", "ticket", "split", "type", "point", "recap", "cta", "crowd", "scene", "art"}
TITLE_STYLES = {"extrude", "sticker", "outline", "clean", "rainbow"}
BG_STYLES = {"gradient", "rays", "split", "grid", "blob", "night"}
TEXTURES = {"grain", "halftone", "dots", "none"}
DECOS = {"clouds", "sun", "sparkles", "confetti", "wave", "ring", "stars"}
MESSAGE_STYLES = {"pill", "tilt", "ribbon"}
HAND = {"tape", "stamp", "torn", "sticker_chips"}          # 손맛 그래픽
FONT_DIR = DESIGN_DIR / "fonts"
FONTS = {   # 이름 → (파일, 굵기 메모). 모두 Google Fonts OFL
    "BlackHanSans": "BlackHanSans-Regular.ttf",   # 제목: 굵고 묵직
    "DoHyeon": "DoHyeon-Regular.ttf",             # 제목: 반듯한 굵은 고딕
    "Jua": "Jua-Regular.ttf",                     # 제목: 둥글고 귀여움
    "NanumPen": "NanumPenScript-Regular.ttf",     # 손글씨: 펜
    "Gaegu": "Gaegu-Bold.ttf",                    # 손글씨: 굵은 연필
    "PoorStory": "PoorStory-Regular.ttf",         # 손글씨: 삐뚤빼뚤
    "Pretendard": "",                             # 시스템 기본 고딕
}
TITLE_FONTS = {"BlackHanSans", "DoHyeon", "Jua", "Pretendard"}
HAND_FONTS = {"NanumPen", "Gaegu", "PoorStory"}
ROLES = {"hero", "reaction", "peek"}
BRANDS_DIR = DESIGN_DIR / "brands"
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

DEFAULT_THEME = {
    "palette": {"bg": "#bfe8ff", "bg2": "#fff4c4", "primary": "#0b5cad", "secondary": "#39b54a",
                "accent": "#ffd23f", "pop": "#ff5a5f", "ink": "#16233a", "paper": "#ffffff"},
    "title_style": "extrude", "bg_style": "gradient", "texture": "grain",
    "deco": ["clouds", "sparkles"], "message_style": "pill", "title_size": 22, "mascot_h": 92,
    "font_title": "BlackHanSans", "font_hand": "Gaegu", "hand": ["tape", "sticker_chips"],
}


def load_brand(name: str | None) -> dict | None:
    if not name:
        return None
    path = BRANDS_DIR / f"{name}.json"
    if not path.exists():
        raise DesignError(f"브랜드 팩이 없어요: {name} (있는 것: {[x.stem for x in BRANDS_DIR.glob('*.json')]})")
    return json.loads(path.read_text(encoding="utf-8"))


def brand_logo(title, brand: dict | None) -> str:
    """제목이 브랜드 이름(정식·옛 이름)이고 브랜드 팩에 기본 로고가 있으면 그 로고의 data URI, 아니면 ""."""
    if not brand or not brand.get("logo") or not title:
        return ""
    names = {str(a).replace(" ", "") for a in [brand.get("logotype"), *(brand.get("title_aliases") or [])] if a}
    f = config.ROOT / brand["logo"]
    if str(title).replace(" ", "") not in names or not f.is_file():
        return ""
    from .render import _data_uri
    return _data_uri(f)


def brand_title(title, brand: dict | None):
    """브랜드 팩의 옛 제목(예: '대사투')이면 정식 제목(logotype, 예: '대사투 페스티벌')으로 바꾼다."""
    if not brand or not brand.get("logotype") or not title:
        return title
    key = str(title).replace(" ", "")
    if key in {str(a).replace(" ", "") for a in brand.get("title_aliases") or []}:
        return brand["logotype"]
    return title


class DesignError(ValueError):
    pass


# ------------------------------------------------------------------ 테마
def normalize_theme(theme: dict | None, brand: dict | None = None) -> dict:
    t = json.loads(json.dumps(DEFAULT_THEME))
    theme = json.loads(json.dumps(theme or {}))
    if brand:   # 브랜드 팩의 고정값이 에이전트가 정한 값보다 우선
        lock = brand.get("lock") or {}
        theme.setdefault("palette", {}).update(lock.get("palette") or {})
        for k, v in lock.items():
            if k != "palette":
                theme[k] = v
    for k, v in (theme.get("palette") or {}).items():
        if k in t["palette"] and isinstance(v, str) and HEX.match(v.strip()):
            t["palette"][k] = v.strip()
    def pick(key, allowed):
        v = theme.get(key)
        if v is not None:
            if v not in allowed:
                raise DesignError(f"theme.{key} 는 {sorted(allowed)} 중 하나여야 합니다 (받은 값: {v})")
            t[key] = v
    pick("title_style", TITLE_STYLES); pick("bg_style", BG_STYLES)
    pick("texture", TEXTURES); pick("message_style", MESSAGE_STYLES)
    pick("font_title", TITLE_FONTS); pick("font_hand", HAND_FONTS)
    if "hand" in theme:
        bad = [d for d in theme["hand"] if d not in HAND]
        if bad:
            raise DesignError(f"theme.hand 에 없는 손맛 그래픽: {bad}. 가능한 것: {sorted(HAND)}")
        t["hand"] = list(theme["hand"])
    if "deco" in theme:
        bad = [d for d in theme["deco"] if d not in DECOS]
        if bad:
            raise DesignError(f"theme.deco 에 없는 장식: {bad}. 가능한 장식: {sorted(DECOS)}")
        t["deco"] = list(theme["deco"])[:5]
    for key, lo, hi in (("title_size", 10, 40), ("mascot_h", 40, 100)):
        if key in theme:
            t[key] = max(lo, min(hi, float(theme[key])))
    return t


def _lum(hexc: str) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return .2126 * ch(r) + .7152 * ch(g) + .0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def on_color(bg: str, ink: str, paper: str) -> str:
    """bg 위에 올릴 글자색: ink 와 paper 중 대비가 큰 쪽."""
    return ink if contrast(bg, ink) >= contrast(bg, paper) else paper


def font_css(t: dict) -> str:
    out = []
    for fam in {t["font_title"], t["font_hand"], "Jua", "DoHyeon", "BlackHanSans", "Gaegu"}:
        f = FONTS.get(fam)
        if f and (FONT_DIR / f).exists():
            out.append(f"@font-face{{font-family:'{fam}';src:url('{(FONT_DIR / f).resolve().as_uri()}');font-display:block;}}")
    fam_t = "var(--font)" if t["font_title"] == "Pretendard" else f"'{t['font_title']}', var(--font)"
    out.append(f":root{{--font-title:{fam_t};--font-hand:'{t['font_hand']}', var(--font);"
               f"--title-weight:{900 if t['font_title'] == 'Pretendard' else 400};}}")
    return "\n".join(out)


def theme_css(t: dict, page: dict) -> str:
    p = t["palette"]
    ons = {f"on-{k}": on_color(p[k], p["ink"], p["paper"]) for k in ("primary", "secondary", "accent", "pop")}
    # 종이(paper) 위에 쓰는 강조 글자색: primary 가 너무 밝으면 ink 로
    ons["primary-on-paper"] = p["primary"] if contrast(p["primary"], p["paper"]) >= 3 else p["ink"]
    # 제목 글자색: 배경과 대비가 약하면(밝은 배경에 밝은 주색) 진한 글자색으로
    ons["title-color"] = p["primary"] if min(contrast(p["primary"], p["bg"]), contrast(p["primary"], p["bg2"])) >= 2.2 else p["ink"]
    return (":root{" + f"--u:{page['w'] / 100:.3f}px;"
            + "".join(f"--{k}:{v};" for k, v in p.items())
            + "".join(f"--{k}:{v};" for k, v in ons.items())
            + "--primary-deep:color-mix(in srgb, var(--primary) 62%, black);"
            + f"--title-size:{t['title_size']};--mascot-h:{t['mascot_h']}%;" + "}")


# ------------------------------------------------------------------ 장식
SPARKLE = ("<svg viewBox='0 0 100 100' width='100%' height='100%'><path d='M50 0 C54 34 66 46 100 50 C66 54 54 66 50 100 "
           "C46 66 34 54 0 50 C34 46 46 34 50 0Z' fill='{c}'/></svg>")
STAR5 = ("<svg viewBox='0 0 100 100' width='100%' height='100%'><path d='M50 4 61 37 96 37 68 58 79 92 50 71 21 92 32 58 4 37 39 37Z' "
         "fill='{c}' stroke='{s}' stroke-width='5' stroke-linejoin='round'/></svg>")
CLOUD = ("<svg viewBox='0 0 200 100' width='100%' height='100%'><path d='M40 90 C10 90 4 62 26 54 C22 30 52 20 66 36 "
         "C76 8 124 6 134 34 C156 22 184 38 176 60 C196 66 192 90 170 90Z' fill='{c}'/></svg>")
WAVE = ("<svg viewBox='0 0 1000 120' preserveAspectRatio='none' width='100%' height='100%'>"
        "<path d='M0 60 C150 10 300 110 500 60 C700 10 850 110 1000 60 V120 H0Z' fill='{a}' opacity='.55'/>"
        "<path d='M0 80 C180 40 320 120 520 80 C720 40 860 120 1000 85 V120 H0Z' fill='{b}' opacity='.7'/></svg>")


def deco_html(t: dict, page: dict, seed: int) -> str:
    rnd = random.Random(seed)
    W, H = page["w"], page["h"]
    p = t["palette"]
    out = []

    def edge_spot():  # 가장자리 띠(가운데 글자 영역 피함)
        while True:
            x, y = rnd.uniform(-2, 98), rnd.uniform(-2, 98)
            if (x < 14 or x > 86 or y < 12) and y < 84:   # 아래쪽 바닥글 띠는 비워 둠
                return x, y

    for d in t["deco"]:
        if d == "clouds":
            for i in range(3):
                w = rnd.uniform(16, 30); x = rnd.choice([rnd.uniform(-8, 12), rnd.uniform(70, 92)])
                y = rnd.uniform(3, 30) if i < 2 else rnd.uniform(40, 60)
                out.append(f"<div class='cloud' style='left:{x}%;top:{y}%;width:{w}%;aspect-ratio:2/1'>"
                           f"{CLOUD.format(c=p['paper'])}</div>")
        elif d == "sun":
            s = rnd.uniform(22, 30)
            out.append(f"<div class='sun' style='right:{-s * .3}%;top:{-s * .25 * W / H}%;width:{s}%;aspect-ratio:1'></div>")
        elif d == "sparkles":
            for _ in range(7):
                x, y = edge_spot(); s = rnd.uniform(2.2, 5)
                c = rnd.choice([p["paper"], p["accent"], p["pop"]])
                out.append(f"<div style='left:{x}%;top:{y}%;width:{s}%;aspect-ratio:1'>{SPARKLE.format(c=c)}</div>")
        elif d == "stars":
            for _ in range(6):
                x, y = edge_spot(); s = rnd.uniform(3, 6)
                out.append(f"<div style='left:{x}%;top:{y}%;width:{s}%;aspect-ratio:1;transform:rotate({rnd.uniform(-25, 25):.0f}deg)'>"
                           f"{STAR5.format(c=p['accent'], s=p['ink'])}</div>")
        elif d == "confetti":
            for _ in range(22):
                x, y = edge_spot()
                c = rnd.choice([p["accent"], p["pop"], p["secondary"], p["primary"], p["paper"]])
                out.append(f"<div class='confetti' style='left:{x}%;top:{y}%;width:{rnd.uniform(.8, 1.8):.2f}%;"
                           f"aspect-ratio:{rnd.choice(['1/2.6', '1/1', '2.4/1'])};background:{c};transform:rotate({rnd.uniform(0, 360):.0f}deg)'></div>")
        elif d == "wave":
            out.append(f"<div class='wave' style='height:{9 * W / H:.1f}%'>{WAVE.format(a=p['secondary'], b=p['primary'])}</div>")
        elif d == "ring":
            s = rnd.uniform(40, 55)
            out.append(f"<div class='ring' style='left:{50 - s / 2}%;top:{40 - s / 2 * W / H}%;width:{s}%;aspect-ratio:1'></div>")
    return "<div class='deco'>" + "".join(out) + "</div>"


# ------------------------------------------------------------------ 내용 조각
def esc(s) -> str:
    return html.escape(str(s or "")).replace("\n", "<br>")


def nobreak_date(s: str) -> str:
    """'2027. 8. 20(금) ~ 8. 22(일)' 같은 값이 숫자 사이에서 끊기지 않게 덩어리로 묶는다 (숫자 있는 값만)."""
    if not re.search(r"\d", str(s or "")):
        return esc(s)
    parts = re.split(r"(\s*[~·/]\s*)", str(s or ""))
    out = "".join(f"<span class='nb'>{esc(x)}</span>" if i % 2 == 0 else esc(x) for i, x in enumerate(parts))
    return re.sub(r"\(([월화수목금토일])\)", r"<span class='dow'>(\1)</span>", out)   # (금) → 작은 괄호 글씨 (동그라미 뱃지는 뭉개져 보여서 뺌)


def _mascot_src(m: dict) -> str:
    """pose(라이브러리 id) 또는 src(inputs/·design/assets/ 경로)를 그림 경로로."""
    from . import library
    if m.get("pose"):
        hit = library.resolve(m["pose"])
        if not hit:
            ids = ", ".join(x["id"] for x in library.load())
            raise DesignError(f"자세 라이브러리에 없는 pose: {m['pose']}. 쓸 수 있는 id: {ids}")
        return hit["file"]
    src = str(m.get("src") or "")
    if not src.startswith(("inputs/", "backgrounds/", "design/assets/")):
        raise DesignError(f"마스코트는 pose(라이브러리 id) 나 inputs/·design/assets/ 경로로 지정하세요: {src}")
    return src


def _mascot_style(m: dict) -> str:
    tilt = max(-10.0, min(10.0, float(m.get("tilt", 0) or 0)))          # D01: 기울기는 ±10도까지
    scale = max(.6, min(1.3, float(m.get("scale", 1) or 1)))
    return f"--flip:{-1 if m.get('flip') else 1};--tilt:{tilt}deg;--scale:{scale};"


def _img_tag(m: dict) -> str:
    """마스코트 그림 태그. 자세 라이브러리의 얼굴 위치(data-face)를 붙여 '얼굴 가림' 점검에 쓴다."""
    from . import library
    src = _mascot_src(m)
    hit = next((x for x in library.load() if x["file"] == src), None)
    face = f" data-face=\"{','.join(str(v) for v in hit['face'])}\"" if hit and hit.get("face") else ""
    name = m.get('alt') or m.get('name') or (hit or {}).get("character") or 'mascot'
    return f"<img src=\"{src}\" alt=\"{esc(name)}\"{face}>"


def block_kicker(c):
    return f"<div class='kicker'><span class='dot'></span>{esc(c['kicker'])}<span class='dot'></span></div>" if c.get("kicker") else ""


TITLE_COLORS = ["var(--pop)", "var(--accent)", "var(--secondary)", "var(--primary)"]


def block_title(c, t=None):
    if not c.get("title"):
        return ""
    if c.get("_logo"):
        return f"<div class='title has-logo'><img class='brand-logo' src=\"{c['_logo']}\" alt=\"{esc(c['title'])}\"></div>"
    title = str(c["title"])
    per_char = (t and t["title_style"] == "rainbow") or c.get("title_arch")
    if not per_char:
        return f"<div class='title'>{esc(title)}</div>"
    arch = float(c.get("title_arch") or 0)          # 0~3: 가운데가 올라가는 정도 (u 단위 ×)
    chars = [ch for ch in title]
    n = max(1, len([ch for ch in chars if ch.strip()]) - 1)
    spans, k = [], 0
    for ch in chars:
        if not ch.strip():
            spans.append(" ")
            continue
        x = (k / n) * 2 - 1 if n else 0               # -1 ~ 1
        dy = -arch * 2.2 * (1 - x * x)
        rot = x * arch * 3
        spans.append(f"<span class='ch' style='--c:{TITLE_COLORS[k % 4]};--dy:calc(var(--u)*{dy:.2f});--rot:{rot:.1f}deg'>{esc(ch)}</span>")
        k += 1
    return f"<div class='title'>{''.join(spans)}</div>"


def block_sign(c):
    sg = c.get("sign")
    if not sg:
        return ""
    return f"<div class='sign'><span class='arr'>{esc(sg.get('arrow', '↑'))}</span>{esc(sg.get('text', ''))}</div>"


def block_dateline(c):
    out = ""
    if c.get("date_big"):
        out += f"<div class='date-big'>{nobreak_date(c['date_big'])}</div>"
    if c.get("date_sub"):
        out += f"<div class='date-sub'>{esc(c['date_sub'])}</div>"
    if c.get("place"):
        out += f"<div class='ribbon-place'>{esc(c['place'])}</div>"
    return out


# 군중형 자리표: (가로 %, 세로 %, 폭 %, 기울기) — 가장자리·모서리 위주, 크기를 크게·중간·작게 섞어 리듬을 만든다.
# 가운데(두루마리·주인공 자리)는 비워 둔다. 머리·더듬이가 화면 밖으로 나가지 않게 위쪽 여백을 둔다.
CROWD_SLOTS = [            # 좌우를 일부러 다르게(비대칭) — 크기·높이·기울기를 엇갈리게
    (-3, 29, 21, -6),   # 왼쪽 중간 (조금 크게, 조금 위)
    (84, 41, 15, 7),    # 오른쪽 중간 (작게, 조금 아래)
    (-6, 71, 33, -3),   # 왼쪽 아래 가장 크게
    (79, 80, 23, 5),    # 오른쪽 아래 중간
    (2, 0.5, 11, -8),   # 왼쪽 위 모서리 작게
    (83, 2.5, 14, 8),   # 오른쪽 위 모서리 (왼쪽보다 조금 크게)
    (4, 54, 12, 5),     # 왼쪽 작게
    (86, 61, 10, -5),   # 오른쪽 아주 작게
]


CROWD_SLOTS_SHORT = [      # 카드·정사각(세로가 짧음): 아래 캐릭터를 바닥글 위로 올림
    (-3, 27, 19, -6), (85, 40, 14, 7), (-5, 64, 26, -3), (81, 64, 18, 5),
    (2, 0.5, 10, -8), (84, 2.5, 12, 8), (5, 50, 11, 5), (87, 55, 9, -5),
]


def layout_hint(c):   # 속지(군중 배경을 덤으로 깐 장)는 4명까지 줄일 수 있음
    return bool(c.get("headline") or c.get("items"))


def block_crowd(c, short: bool = False):
    """군중 배경: 자세 라이브러리 캐릭터를 크기 섞어 가장자리에 흩어 놓는다 (빼곡한 반복 금지)."""
    from . import library
    cr = c.get("crowd")
    if not cr:
        return ""
    lib = {x["id"]: x["file"] for x in library.load()}
    poses = [p for p in (cr.get("poses") or []) if p in lib] or [x for x in lib][:8]
    count = max(4 if (layout_hint(c) or c.get("background")) else 6,   # 그림 배경이 있으면 4명까지
                min(len(CROWD_SLOTS), int(cr.get("count", 8))))
    imgs = []
    for i, (x, y, w, rot) in enumerate((CROWD_SLOTS_SHORT if short else CROWD_SLOTS)[:count]):
        f = lib[poses[i % len(poses)]]
        flip = -1 if x > 50 else 1            # 화면 가운데를 바라보게
        hit = next((it for it in library.load() if it["file"] == f), {})
        face = f" data-face=\"{','.join(str(v) for v in hit['face'])}\"" if hit.get("face") else ""
        imgs.append(f"<img src=\"{f}\" alt=\"{hit.get('character', '캐릭터')}(배경)\"{face} style='left:{x}%;top:{y}%;width:{w}%;"
                    f"transform:scaleX({flip}) rotate({rot}deg)'>")
    return f"<div class='crowd scatter'>{''.join(imgs)}</div>"


def block_cast(c):
    """장면 속 등장인물: 화면 % 좌표 (x: 가운데, y: 발 위치), w: 폭 %."""
    out = []
    for m in c.get("cast") or []:
        x = max(4.0, min(96.0, float(m.get("x", 50))))
        y = max(20.0, min(100.0, float(m.get("y", 80))))
        w = max(8.0, min(40.0, float(m.get("w", 16))))
        bub = f"<div class='bubble'>{esc(m['bubble'])}</div>" if m.get("bubble") else ""
        side = "r" if x > 60 else ("l" if x < 40 else "")      # 가장자리 캐릭터는 말풍선을 화면 안쪽으로 펼침
        if side and m.get("flip"):
            side = {"r": "l", "l": "r"}[side]                   # 좌우 반전된 상자 안에서는 반대쪽
        out.append(f"<div class='cast {side}' style='left:{x}%;top:{y}%;--w:{w}%;{_mascot_style(m)}'>{bub}{_img_tag(m)}</div>")
    return "".join(out)


def block_message(c, t):
    if not c.get("message"):
        return ""
    cls = {"pill": "", "tilt": " tilt", "ribbon": " ribbon"}[t["message_style"]]
    return f"<div class='message{cls}'>{esc(c['message'])}</div>"


def block_stage(c, style=""):
    actors = []
    for i, m in enumerate(x for x in (c.get("mascots") or []) if x.get("role", "hero") != "peek"):
        role = m.get("role", "hero")
        if role not in ROLES:
            raise DesignError(f"mascots[].role 은 {sorted(ROLES)} 중 하나")
        bub = f"<div class='bubble{' alt' if i % 2 else ''}'>{esc(m['bubble'])}</div>" if m.get("bubble") else ""
        actors.append(f"<div class='actor {role}' style='{_mascot_style(m)}'>{bub}<div class='fig'>{_img_tag(m)}</div></div>")
    return f"<div class='stage' style='{style}'>{''.join(actors)}</div>" if actors else ""


def block_peeks(c, page):
    """화면 가장자리에서 빼꼼. 몸 아래쪽만 최대 30% 까지 프레임 밖 (머리·더듬이는 항상 안쪽, D01)."""
    from PIL import Image
    out = []
    for m in (c.get("mascots") or []):
        if m.get("role") != "peek":
            continue
        from . import library
        src = _mascot_src(m)
        w_u = max(14.0, min(40.0, float(m.get("size", 28))))           # 폭 (페이지 폭 %)
        iw, ih = Image.open(config.ROOT / src if not src.startswith("inputs/") else config.INPUTS_DIR / src[7:]).size
        h_u = w_u * ih / iw
        crop = max(0.0, min(30.0, float(m.get("crop", 22)))) / 100     # 아래쪽만 최대 30%
        hit = next((x for x in library.load() if x["file"] == src), None)
        if hit and {"엎드림", "누움"} & set(hit["tags"]):
            crop = 0.0                                                   # 머리가 아래쪽에 있는 자세는 자르지 않음 (D01)
        vis_u = h_u * (1 - crop)
        corner = m.get("corner", "bottom-right")
        if corner not in ("bottom-left", "bottom-right"):
            corner = "bottom-right"
        bub = f"<div class='bubble alt'>{esc(m['bubble'])}</div>" if m.get("bubble") else ""
        out.append(f"<div class='peek {corner}' style='--peek-w:{w_u};--peek-vis:{vis_u:.2f};{_mascot_style(m)}'>"
                   f"{bub}<div class='clip'>{_img_tag(m)}</div></div>")
    return "".join(out)


def block_notes(c):
    """손글씨 메모(사투리 한마디). pos: 화면 기준 % 좌표"""
    out = []
    for n in c.get("notes") or []:
        x, y = float(n.get("x", 8)), float(n.get("y", 30))
        rot = max(-12.0, min(12.0, float(n.get("rot", -6))))
        out.append(f"<div class='hand' style='left:{x}%;top:{y}%;--rot:{rot}deg'><span class='hl'>{esc(n.get('text'))}</span></div>")
    return "".join(out)


def block_stamp(c):
    st = c.get("stamp")
    if not st:
        return ""
    x, y = float(st.get("x", 74)), float(st.get("y", 55))
    return (f"<div class='stamp' style='left:{x}%;top:{y}%'><div>{esc(st.get('small', ''))}"
            f"<b>{esc(st.get('big', ''))}</b>{esc(st.get('bottom', ''))}</div></div>")


def speaker_of(m: dict) -> str | None:
    """말풍선 화자: 자세 id·파일 이름·alt 로 대키미/외지몽을 알아낸다."""
    key = " ".join(str(m.get(k, "")) for k in ("pose", "src", "alt", "name"))
    if "oejimong" in key or "외지몽" in key:
        return "외지몽"
    if "daekimi" in key or "대키미" in key:
        return "대키미"
    return None


def dialect_report(content: dict) -> list[dict]:
    """말풍선·메모의 사투리를 J파트 사전으로 점검한 결과."""
    from . import dialect
    items = []
    for m in content.get("mascots") or []:
        if m.get("bubble"):
            who = speaker_of(m)
            items.append({"where": f"말풍선({who or '?'})", "text": m["bubble"],
                          **dialect.check_speaker(who, m["bubble"], m.get("bubble_ids"))})
    for m in content.get("cast") or []:
        if m.get("bubble"):
            who = speaker_of(m)
            items.append({"where": f"말풍선({who or '?'})", "text": m["bubble"],
                          **dialect.check_speaker(who, m["bubble"], m.get("bubble_ids"))})
    for m in (content.get("art") or {}).get("cast") or []:
        if m.get("bubble"):
            who = speaker_of(m)
            items.append({"where": f"말풍선({who or '?'})", "text": m["bubble"],
                          **dialect.check_speaker(who, m["bubble"], m.get("bubble_ids"))})
    for n in content.get("notes") or []:
        if n.get("text"):
            items.append({"where": "손글씨", "text": n["text"], **dialect.check(n["text"], n.get("ids"))})
    da = (content.get("art") or {}).get("dialect_art")
    if isinstance(da, dict) and da.get("text"):
        items.append({"where": "사투리 글자", "text": da["text"], **dialect.check(da["text"], da.get("ids"))})
    return items


SKINS = {"clay3d", "flat_vector", "paper_cut", "risograph", "watercolor", "retro_comic", "night_neon"}


def _region(r) -> str:
    x, y, w, h = r
    return f"left:{x}%;top:{y}%;width:{w}%;height:{h}%"


def art_cast(c) -> list[dict]:
    """art.cast 의 spot 번호를 구도의 캐릭터 자리(화면 %)로 바꾼다."""
    from .artplate import COMPOSITIONS, CAST_MODES, cast_spots
    art = c.get("art") or {}
    if (art.get("composition") or "") not in COMPOSITIONS:
        raise DesignError("art.composition 은 " + ", ".join(sorted(COMPOSITIONS)) + " 중 하나")
    mode = art.get("cast_mode") or "duo"
    if mode not in CAST_MODES:
        raise DesignError("art.cast_mode 는 " + " / ".join(CAST_MODES) + " 중 하나")
    spots = cast_spots(art["composition"], mode)
    if (COMPOSITIONS[art["composition"]] or {}).get("minimal"):   # 키비주얼: 말풍선 글 없음 (빛나는 빈 말풍선은 그림 속)
        art = {**art, "cast": [{k: v for k, v in m.items() if k not in ("bubble", "bubble_ids")}
                               for m in art.get("cast") or [] if isinstance(m, dict)]}
    if sum(1 for m in art.get("cast") or [] if m.get("bubble")) > 2:
        raise DesignError("말풍선은 2개까지 (troupe 라도 나머지는 말풍선 없이)")
    out = []
    for m in art.get("cast") or []:
        i = int(m.get("spot", len(out)))
        if not 0 <= i < len(spots):
            raise DesignError(f"art.cast[].spot 은 0~{len(spots) - 1} (cast_mode {mode})")
        cx, foot, w = spots[i]
        scale = max(.7, min(1.25, float(m.get("scale", 1) or 1)))
        out.append({**m, "x": cx, "y": foot, "w": w * scale})
    return out


def block_art(c, t):
    """아트 판 레이아웃: 그림(구도·그림체·빈 간판)은 나노 바나나가, 글자·캐릭터는 코드가 구도 자리에 얹는다."""
    from .artplate import COMPOSITIONS
    art = c.get("art") or {}
    comp = COMPOSITIONS.get(art.get("composition") or "")
    if not comp:
        raise DesignError("art.composition 은 " + ", ".join(sorted(COMPOSITIONS)) + " 중 하나")
    if c.get("_logo"):   # 브랜드 기본 로고가 AI 제목 레터링보다 우선
        title = f"<img class='art-title-img brand-logo' src=\"{c['_logo']}\" alt=\"{esc(c.get('title'))}\">"
    elif art.get("title_img"):
        title = f"<img class='art-title-img' src=\"{art['title_img']}\" alt=\"{esc(c.get('title'))}\">"
    else:
        title = block_title(c, t)
    if comp.get("minimal"):
        return _block_keyvisual(c, t, art, comp)
    if comp.get("kind") == "poster":
        return _block_art_poster(c, t, art, comp, title)
    style = art.get("info_style", "card")
    if style not in ("card", "object", "glass"):
        raise DesignError("art.info_style 은 card / object / glass 중 하나")
    c["_icons"] = art.get("icons") or []
    x, y, w, h = comp["info"]
    wide = (w * 1.0) / (h * 1.414) > 2.2          # 화면 비율(A3 세로) 감안: 가로로 아주 넓은 띠면 2단
    hold = dict(zip(["message", "time", "place"], art.get("holders") or []))
    lets = {k: v["src"] for k, v in (art.get("letters") or {}).items()
            if isinstance(v, dict) and v.get("src") and v.get("text") == c.get(k)}   # 글이 바뀌었으면 레터링 안 씀

    def lettered(key, fallback):   # 그림체 레터링(글자+받침 한 몸) > AI 받침 + 코드 글자 > CSS
        if not c.get(key):
            return ""
        if key in lets:
            return f"<img class='lt lt-{key.replace('_', '-')}' src=\"{lets[key]}\" alt=\"{esc(c[key])}\">"
        return fallback

    def held(cls, text, img):
        return (f"<div class='held {cls}'><img class='hb' src=\"{img}\" alt=''>"
                f"<span class='ht'>{nobreak_date(text) if cls == 'h-time' else esc(text)}</span></div>") if text else ""
    if len(hold) == 3 or lets:
        h = hold if len(hold) == 3 else {}
        top = lettered("message", held("h-message", c.get("message"), h["message"]) if h else block_message(c, t))
        dates = (lettered("date_big", f"<div class='date-big'>{nobreak_date(c.get('date_big'))}</div>")
                 + lettered("date_sub", held("h-time", c.get("date_sub"), h["time"]) if h
                            else f"<div class='date-sub'>{nobreak_date(c.get('date_sub'))}</div>")
                 + lettered("place", held("h-place", c.get("place"), h["place"]) if h
                            else f"<div class='ribbon-place'>{esc(c.get('place'))}</div>"))
    else:
        top, dates = block_message(c, t), block_dateline(c)
    if wide:
        info = (f"<div class='art-col'>{top}{dates}</div>"
                f"<div class='art-col'>{block_chips(c, 2)}</div>")
    else:
        info = f"{top}{dates}{block_chips(c, 2)}"
    kick = (f"<img class='lt lt-kicker' src=\"{lets['kicker']}\" alt=\"{esc(c['kicker'])}\">"
            if "kicker" in lets else block_kicker(c))
    return (f"<div class='art-title-box' style='{_region(comp['title'])}'>{kick}"
            f"<div class='art-title-in'>{title}</div></div>"
            f"<div class='art-info {style}{' wide' if wide else ''}' style='{_region(comp['info'])}'>"
            f"<div class='art-inner'>{info}</div></div>"
            f"{block_footer(c)}")


def _block_art_poster(c, t, art, comp, title):
    """포스터 구도: 제목 · 사투리 글자(hero) · 핵심 문구 · 정보 한 줄. 프로그램(chips)·정보판은 넣지 않는다(카드뉴스 몫)."""
    from .artplate import info_line
    c = {**c, "info_line": info_line(c)}
    da = art.get("dialect_art") if isinstance(art.get("dialect_art"), dict) else {}
    lets = {k: v["src"] for k, v in (art.get("letters") or {}).items()
            if isinstance(v, dict) and v.get("src")
            and v.get("text") == (da.get("text") if k == "dialect" else c.get(k))}

    def img(key, alt):
        return f"<img class='lt lt-{key.replace('_', '-')}' src=\"{lets[key]}\" alt=\"{esc(alt)}\">"
    kick = img("kicker", c["kicker"]) if "kicker" in lets else block_kicker(c)
    hero = ""
    if da.get("text"):
        hero = img("dialect", da["text"]) if "dialect" in lets else f"<div class='dialect-big'>{esc(da['text'])}</div>"
    msg = (img("message", c["message"]) if "message" in lets else block_message(c, t)) if c.get("message") else ""
    line = (img("info_line", c["info_line"]) if "info_line" in lets
            else f"<div class='info-text'>{nobreak_date(c['info_line'])}</div>") if c.get("info_line") else ""
    return (f"<div class='art-title-box' style='{_region(comp['title'])}'>{kick}"
            f"<div class='art-title-in'>{title}</div></div>"
            f"<div class='art-hero' style='{_region(comp['hero'])}'>{hero}</div>"
            f"<div class='art-msg' style='{_region(comp['message'])}'>{msg}</div>"
            f"<div class='art-line' style='{_region(comp['info'])}'>{line}</div>"
            f"{block_footer(c)}")


def _block_keyvisual(c, t, art, comp):
    """키비주얼 포스터: 특대 두 줄 제목 + 정보 한 줄만. 장면·별 궤적·빈 말풍선은 아트 판이, 캐릭터는 원본 PNG 가 맡는다.
    머리말·문구 띠·받침·바닥글·해시태그는 넣지 않는다 (레퍼런스 target_*.webp)."""
    from .artplate import kv_info_line
    if c.get("_logo"):   # 브랜드 기본 로고가 AI 제목 레터링보다 우선
        title = f"<img class='art-title-img brand-logo' src=\"{c['_logo']}\" alt=\"{esc(c.get('title'))}\">"
    elif art.get("title_img"):
        title = f"<img class='art-title-img' src=\"{art['title_img']}\" alt=\"{esc(c.get('title'))}\">"
    else:
        words = str(c.get("title") or "").split()
        lines = [words[0], " ".join(words[1:])] if len(words) > 1 else words
        title = "<div class='kv-title'>" + "".join(f"<span>{esc(x)}</span>" for x in lines) + "</div>"
    line = kv_info_line(c)
    da = art.get("dialect_art") if isinstance(art.get("dialect_art"), dict) else {}
    # 사투리: 가운데 빛나는 말풍선 중 왼쪽(대키미 쪽, 하늘색)에 짧게. 외지몽 쪽은 표준어 반응(선택) — art.bubble_reply
    hero = ""
    if da.get("text"):
        hero = (f"<div class='kv-bubble-text l'>{esc(da['text'])}</div>"
                + (f"<div class='kv-bubble-text r'>{esc(art['bubble_reply'])}</div>" if art.get("bubble_reply") else ""))
    return (f"<div class='art-title-box kv' style='{_region(comp['title'])}'><div class='art-title-in'>{title}</div></div>"
            + (f"<div class='art-hero kv' style='{_region(comp['hero'])}'>{hero}</div>" if hero else "")
            + (f"<div class='art-line kv' style='{_region(comp['info'])}'><div class='kv-info'>{nobreak_date(line)}</div></div>"
               if line else ""))


def block_info(c):
    cells = c.get("info") or []
    if not cells:
        return ""
    inner = "".join(
        f"<div class='cell'><span class='label'>{esc(x.get('label'))}</span>"
        f"<span class='value'>{nobreak_date(x.get('value'))}</span>"
        + (f"<span class='sub'>{esc(x.get('sub'))}</span>" if x.get("sub") else "") + "</div>"
        for x in cells)
    tape = "<span class='tape tl'></span><span class='tape tr'></span>" if c.get("_tape") else ""
    return f"<div class='info{' has-tape' if tape else ''}' style='--info-cols:{min(len(cells), 3)}'>{tape}{inner}</div>"


def block_chips(c, cols=2):
    items = c.get("chips") or []
    if not items:
        return ""
    title = f"<div class='chips-title'>★ {esc(c.get('chips_title') or '')} ★</div>" if c.get("chips_title") else ""
    icons = c.get("_icons") or []
    if icons and len(icons) == len(items):   # AI 아이콘 타일: 그림 위, 이름 아래
        tiles = "".join(f"<div class='chip icon'><img class='ico' src=\"{ic}\" alt=''><span class='lb'>{esc(x)}</span></div>"
                        for ic, x in zip(icons, items))
        return (f"<div class='chips-wrap'>{title}<div class='chips icons' style='--chip-cols:{min(4, len(items))}'>"
                f"{tiles}</div></div>")
    chips = "".join(f"<div class='chip'><span class='n'>{i}</span>{esc(x)}</div>" for i, x in enumerate(items, 1))
    style = c.get("chips_style", "grid")
    if style not in ("grid", "badges", "scatter"):
        raise DesignError("chips_style 은 grid / badges / scatter 중 하나")
    return f"<div class='chips-wrap'>{title}<div class='chips {style}' style='--chip-cols:{cols}'>{chips}</div></div>"


def block_footer(c):
    if not (c.get("footer_left") or c.get("footer_right")):
        return ""
    raw = str(c.get("footer_left") or "")
    m = re.match(r"^(주최|주관|후원)\s*[:：]?\s*(.+)$", raw)
    left = f"{m.group(1)} <b>{esc(m.group(2))}</b>" if m else esc(raw)
    return f"<div class='footer'><span>{left}</span><span class='tags'>{esc(c.get('footer_right'))}</span></div>"


def compose(layout: str, theme: dict, content: dict, page: dict, seed: int = 7,
            brand: dict | None = None) -> tuple[str, str, list[str]]:
    """(html 조각, css, body 클래스) 를 돌려준다."""
    if layout not in LAYOUTS:
        raise DesignError(f"layout 은 {sorted(LAYOUTS)} 중 하나여야 합니다")
    t = normalize_theme(theme, brand)
    c = dict(content or {})
    if c.get("title"):                         # 브랜드 팩 정식 제목 고정 (대사투 → 대사투 페스티벌)
        c["_logo"] = brand_logo(c["title"], brand)   # 기본 로고가 있으면 제목 자리는 로고 그림
        c["title"] = brand_title(c["title"], brand)
    if brand and brand.get("footer"):          # 브랜드 팩 바닥글 형식 고정
        c.setdefault("footer_left", brand["footer"].get("left", ""))
        c.setdefault("footer_right", brand["footer"].get("right", ""))
    c["_tape"] = "tape" in t["hand"]
    portrait = page["h"] / page["w"] > 1.2
    chip_cols = 2 if portrait else 4
    if len(c.get("chips") or []) in (3, 5, 6) and portrait:
        chip_cols = 3 if len(c["chips"]) != 5 else 2

    if layout == "hero":
        inner = (f"<div class='head'>{block_kicker(c)}{block_title(c, t)}{block_message(c, t)}</div>"
                 f"{block_stage(c)}{block_info(c)}{block_chips(c, chip_cols)}{block_footer(c)}")
    elif layout == "ticket":
        ticket = (f"<div class='ticket'>{block_title(c, t)}{block_message(c, t)}<div class='perf'></div>"
                  f"{block_info(c)}{block_chips(c, chip_cols)}</div>")
        inner = f"{block_kicker(c)}<div style='flex:1'></div>{block_stage(c)}{ticket}{block_footer(c)}"
    elif layout == "split":
        inner = (f"<div class='top'>{block_kicker(c)}{block_title(c, t)}{block_message(c, t)}{block_stage(c)}</div>"
                 f"<div class='bottom'>{block_info(c)}{block_chips(c, chip_cols)}{block_footer(c)}</div>")
    elif layout == "type":
        inner = (f"{block_kicker(c)}{block_title(c, t)}{block_message(c, t)}{block_info(c)}"
                 f"{block_stage(c)}{block_chips(c, chip_cols)}{block_footer(c)}")
    elif layout == "point":
        scroll = c.get("panel") == "scroll"     # 포스터 군중형과 같은 두루마리에 담기
        box = (("<div class='scroll pt'>" if scroll else "<div class='panel'>")
               + (f"<div class='pt-head'>"
                  + (f"<img class='pt-icon' src=\"{c['icon']}\" alt=''>" if c.get("icon") else "")
                  + (f"<div class='num'>{esc(c.get('num'))}</div>" if c.get("num") else "")
                  + (f"<div class='label'>{esc(c.get('label'))}</div>" if c.get("label") else "") + "</div>"
                  if (c.get("icon") or c.get("num") or c.get("label")) else "")
               + f"<div class='headline'>{esc(c.get('headline'))}</div>"
               + (f"<div class='body'>{esc(c.get('body'))}</div>" if c.get("body") else "")
               + (("<ul class='points'>" + "".join(f"<li>{esc(x)}</li>" for x in c["points"][:5]) + "</ul>")
                  if c.get("points") else "")
               + (block_info(c) if c.get("info") else "") + "</div>")
        if scroll:
            inner = (f"{block_kicker(c)}{block_stage(c) if c.get('mascots') else ''}{box}"
                     f"<div style='flex:1'></div>{block_footer(c)}")
        else:
            inner = ("<div style='flex:1'></div>" + box
                     + (block_stage(c, "flex:0 0 26%") if c.get("mascots") else "<div style='flex:1'></div>")
                     + (f"<div class='handle'>{esc(c.get('handle'))}</div>" if c.get("handle") else ""))
    elif layout == "recap":
        items = "".join(f"<div class='chip'><span class='n'>{i}</span>{esc(x)}</div>" for i, x in enumerate(c.get("items") or [], 1))
        if c.get("panel") == "scroll":
            inner = (f"{block_kicker(c)}{block_stage(c) if c.get('mascots') else chr(60) + 'div style=flex:1' + chr(62) + chr(60) + '/div' + chr(62)}<div class='scroll rc'>"
                     f"<div class='headline'>{esc(c.get('headline'))}</div><div class='list'>{items}</div></div>"
                     f"<div style='flex:1'></div>{block_footer(c)}")
        else:
            inner = (f"{block_kicker(c)}<div class='headline' style='font-size:calc(var(--u)*7);font-weight:900;color:var(--primary)'>"
                     f"{esc(c.get('headline'))}</div><div class='list'>{items}</div><div style='flex:1'></div>"
                     + (f"<div class='handle'>{esc(c.get('handle'))}</div>" if c.get("handle") else ""))
    elif layout == "crowd":
        scroll = (f"<div class='scroll'>{block_title(c, t)}{block_message(c, t)}{block_dateline(c)}"
                  f"{block_chips(c, 2)}</div>")   # 프로그램도 두루마리 안에 (2열 작은 칩)
        # 위쪽이 비어 보이지 않게: 풀네임 이름표를 맨 위로 올리고, 남는 공간은 아래(큰 캐릭터 자리)로
        inner = f"{block_kicker(c)}{block_stage(c)}{scroll}<div style='flex:1'></div>{block_footer(c)}"
    elif layout == "art":
        inner = block_art(c, t)
    elif layout == "scene":
        inner = (f"<div class='head'>{block_kicker(c)}{block_title(c, t)}{block_sign(c)}{block_message(c, t)}{block_dateline(c)}</div>"
                 f"<div class='foot'>{block_footer(c)}</div>")   # 장면형은 칩 없이 (언덕 위 등장인물 자리)
    elif c.get("panel") == "scroll":  # cta 를 두루마리에
        cta_txt = (block_title(c, t) + block_message(c, t)) if (c.get("title") or c.get("message")) else (
            f"<div class='headline'>{esc(c.get('headline'))}</div>"
            + (f"<div class='body'>{esc(c.get('body'))}</div>" if c.get("body") else ""))
        inner = (f"{block_kicker(c)}{block_stage(c)}<div class='scroll pt'>{cta_txt}</div>"
                 f"<div style='flex:1'></div>{block_footer(c)}")
    else:  # cta
        inner = (f"{block_kicker(c)}{block_title(c, t)}{block_message(c, t)}{block_stage(c)}"
                 + (f"<div class='handle' style='align-self:center'>{esc(c.get('handle'))}</div>" if c.get("handle") else ""))

    pageno = f"<div class='pageno'>{esc(c.get('pageno'))}</div>" if c.get("pageno") else ""
    extras = block_peeks(c, page) + block_notes(c) + (block_stamp(c) if "stamp" in t["hand"] else "")
    scenery = block_crowd(c, page["h"] / page["w"] < 1.35) if (layout == "crowd" or c.get("crowd")) else ""
    if layout == "scene":
        scenery = "<div class='hill back'></div><div class='hill'></div>" + block_cast(c)
    if layout == "art":
        scenery = block_cast({"cast": art_cast(c)})
    from .artplate import is_minimal
    kv = layout == "art" and is_minimal(str((c.get("art") or {}).get("composition") or ""))
    body = (f"{'' if kv else deco_html(t, page, seed)}{scenery}{pageno}<div class='page lay-{layout}'>{inner}</div>{extras}"
            + ("" if kv else "<div class='texture'></div>"))   # 키비주얼: 장식은 아트 판이 (코드 구름·반짝이·질감 없음)
    classes = [f"ts-{t['title_style']}", f"bg-{t['bg_style']}", f"tex-{t['texture']}"]
    classes += ["torn"] if "torn" in t["hand"] else []
    if layout == "art":
        skin = str((c.get("art") or {}).get("style") or "")
        classes += ["art-body"] + ([f"skin-{skin}"] if skin in SKINS else [])
    classes += ["sticker-chips"] if "sticker_chips" in t["hand"] else []
    css = (font_css(t) + "\n" + BASE_CSS + "\n" + theme_css(t, page) + "\n"
           + ((brand or {}).get("extra_css", "")) + "\n" + (theme.get("extra_css", "") if theme else ""))
    return body, css, classes


def render_design(run_dir: Path, fmt: str, layout: str, theme: dict, content: dict,
                  name: str, out_sub: str = "design", seed: int = 7, brand: str | None = None) -> tuple[str, list[str]]:
    size = FORMATS.get(fmt)
    if not size:
        raise DesignError(f"format 은 {sorted(FORMATS)} 중 하나여야 합니다")
    page = render.PAGES[size]
    if layout == "art" and (content or {}).get("background"):
        art = (content.get("art") or {})
        bg = render.resolve_background(run_dir, str(content["background"]))
        from .artplate import is_poster
        if bg and not is_poster(art.get("composition", "")) and art.get("info_style", "card") in ("object", "glass"):
            from .artplate import info_blank
            if not info_blank(bg, art.get("composition", "")):   # 빈 간판이 제자리에 없음 → 글자가 읽히게 카드로
                content = {**content, "art": {**art, "info_style": "card"}}
    body, css, classes = compose(layout, theme, content, page, seed, load_brand(brand))
    return render.render_page(run_dir, body, css, size, name, out_sub, body_classes=classes + [f"fmt-{fmt}"],
                              background=str((content or {}).get("background") or ""))


def thumbnail(src: Path, dst: Path, width: int = 720) -> None:
    from PIL import Image
    im = Image.open(src)
    im.thumbnail((width, width * 4))
    im.convert("RGB").save(dst, quality=88)
