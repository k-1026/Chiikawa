"""마스코트 자세 라이브러리.

D파트 자세 시트(4열 × 3행)를 잘라 자세별 투명 PNG 로 만들고, 감정 태그를 붙여 둔다.
에이전트는 태그로 자세를 고른다 (예: "환영" → 반가워 꼬리붕붕, 별빛 냥인사).

다시 만들기:  python agent.py build-poses
"""
import json
from pathlib import Path

from PIL import Image

from . import config
from .cutout import remove_white_bg

LIB_DIR = config.ROOT / "design" / "assets" / "mascots"
LIB_JSON = LIB_DIR / "library.json"
SHEETS = config.ROOT.parent / "세부지침안_main_20261201" / "D파트" / "Mascot" / "character"

# 시트 정보: 그림 행의 위·아래 y (라벨 글자 줄은 뺀 범위). 시트 분석으로 확인한 값.
SPEC = [
    {
        "character": "외지몽", "key": "oejimong", "status": "확정본 v01",
        "file": SHEETS / "외지몽_성체_표정자세_확정본_v01" / "외지몽_성체_표정자세_확정레퍼런스_v01.png",
        "rows": [(100, 368), (402, 671), (704, 968)],
        "poses": [
            ("기본 미소", ["기본", "미소", "차분", "안내"]),
            ("활짝 웃음", ["기쁨", "신남", "축하"]),
            ("깜짝 놀람", ["놀람", "알림", "강조"]),
            ("시무룩·서운", ["슬픔", "아쉬움", "마감"]),
            ("반가워 꼬리붕붕", ["환영", "인사", "반가움"]),
            ("궁금해 갸우뚱", ["궁금", "질문", "퀴즈"]),
            ("쿵쿵 발견", ["발견", "탐색", "호기심", "엎드림"]),
            ("손! 칭찬해", ["칭찬", "인사", "앉음"]),
            ("놀아줘 앞발쭉", ["장난", "초대", "신남", "엎드림"]),
            ("신나서 발라당", ["신남", "기쁨", "축하", "누움"]),
            ("으르렁 경계", ["경고", "주의", "화남"]),
            ("졸려 꾸벅", ["졸림", "밤", "휴식", "앉음"]),
        ],
    },
    {
        "character": "대키미", "key": "daekimi", "status": "v01 (미확정 표기 — D파트 확정본 나오면 교체)",
        "file": SHEETS / "대키미_성체_표정자세_v01" / "대키미_성체_표정자세_레퍼런스_v01.png",
        "rows": [(112, 398), (436, 694), (734, 1030)],
        "poses": [
            ("별빛 냥인사", ["인사", "환영", "윙크"]),
            ("골골 행복", ["행복", "만족", "앉음"]),
            ("꾹꾹 좋아", ["좋음", "기쁨", "엎드림"]),
            ("냥당당", ["자신감", "당당", "자랑"]),
            ("사냥 집중", ["집중", "도전", "탐색", "엎드림"]),
            ("깜짝 꼬리펑", ["놀람", "알림", "강조", "앉음"]),
            ("하악! 저리가", ["화남", "경고", "주의"]),
            ("삐짐 꼬리탁", ["삐짐", "불만", "티격태격"]),
            ("눈치 슬쩍", ["눈치", "의심", "몰래"]),
            ("애교 부비부비", ["애교", "사랑", "부끄러움"]),
            ("메롱 장난", ["장난", "놀림", "티격태격"]),
            ("졸려 식빵", ["졸림", "밤", "휴식", "누움"]),
        ],
    },
]

# 처음 받은 4포즈 (inputs/mascot) 도 라이브러리에 함께 둔다
EXTRA = [
    ("대키미", "daekimi", "서기", ["기본", "서기", "안내"], "inputs/mascot/대키미_서기.png"),
    ("대키미", "daekimi", "앉아 인사", ["인사", "환영", "앉음"], "inputs/mascot/대키미_앉아인사.png"),
    ("외지몽", "oejimong", "서기", ["기본", "서기", "안내"], "inputs/mascot/외지몽_서기.png"),
    ("외지몽", "oejimong", "앉아 인사", ["인사", "환영", "앉음"], "inputs/mascot/외지몽_앉아인사.png"),
]


def face_box(path: Path) -> list[float] | None:
    """얼굴 위치(그림 크기 대비 0~1 비율 x0,y0,x1,y1)를 두 눈으로 추정한다.
    별빛 눈은 크고 검은 덩어리라서, 검은 픽셀 덩어리 중 가장 큰 2개를 눈으로 보고 그 둘레를 얼굴로 넓힌다."""
    from collections import deque
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    k = max(1, min(w, h) // 220)
    sm = im.resize((w // k, h // k))
    sw, sh = sm.size
    px = sm.load()
    dark = [[px[x, y][3] > 200 and max(px[x, y][:3]) < 60 for x in range(sw)] for y in range(sh)]
    seen = [[False] * sw for _ in range(sh)]
    blobs = []
    for y in range(sh):
        for x in range(sw):
            if dark[y][x] and not seen[y][x]:
                q, pts = deque([(x, y)]), []
                seen[y][x] = True
                while q:
                    cx, cy = q.popleft()
                    pts.append((cx, cy))
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < sw and 0 <= ny < sh and dark[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            q.append((nx, ny))
                blobs.append(pts)
    blobs.sort(key=len, reverse=True)
    eyes = [b for b in blobs[:2] if len(b) >= 12]
    if not eyes:
        return None
    xs = [p[0] for b in eyes for p in b]
    ys = [p[1] for b in eyes for p in b]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    ew, eh = x1 - x0, y1 - y0
    fx0, fx1 = x0 - ew * .30, x1 + ew * .30          # 볼까지
    fy0, fy1 = y0 - eh * 1.1, y1 + eh * 1.2          # 이마·입까지
    need = (fx1 - fx0) * .8 * (sw / sh) * (sh / sw)   # 얼굴은 대략 둥글다: 높이 ≥ 폭의 80% (눈 감은 자세 보정)
    if fy1 - fy0 < need:
        cy = (fy0 + fy1) / 2
        fy0, fy1 = cy - need / 2, cy + need / 2
    return [round(max(0, fx0 / sw), 3), round(max(0, fy0 / sh), 3), round(min(1, fx1 / sw), 3), round(min(1, fy1 / sh), 3)]


def build() -> list[dict]:
    items = []
    for sheet in SPEC:
        if not sheet["file"].exists():
            raise FileNotFoundError(f"자세 시트가 없어요: {sheet['file']}")
        im = Image.open(sheet["file"]).convert("RGB")
        w = im.width
        out = LIB_DIR / sheet["key"]
        out.mkdir(parents=True, exist_ok=True)
        k = 0
        for (top, bottom) in sheet["rows"]:
            for c in range(4):
                name, tags = sheet["poses"][k]
                k += 1
                cell = im.crop((c * w // 4, top, (c + 1) * w // 4, bottom))
                cut = remove_white_bg(cell)
                bbox = cut.getchannel("A").point(lambda a: 255 if a > 10 else 0).getbbox()
                if bbox:
                    cut = cut.crop(bbox)
                cut = cut.resize((cut.width * 2, cut.height * 2), Image.LANCZOS)
                fn = out / f"{sheet['key']}_{k:02d}.png"
                cut.save(fn)
                items.append({
                    "id": f"{sheet['key']}_{k:02d}", "character": sheet["character"], "name": name, "tags": tags,
                    "file": fn.relative_to(config.ROOT).as_posix(), "status": sheet["status"],
                    "size": list(cut.size), "source": sheet["file"].name, "face": face_box(fn),
                })
    for ch, key, name, tags, rel in EXTRA:
        p = config.ROOT / rel
        if p.exists():
            im = Image.open(p)
            items.append({"id": f"{key}_x_{name.replace(' ', '')}", "character": ch, "name": name, "tags": tags,
                          "file": rel, "status": "사용자 제공", "size": list(im.size), "source": "사용자 첨부",
                          "face": face_box(p)})
    LIB_JSON.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    return items


CUSTOM_JSON = LIB_DIR / "custom.json"     # new-pose 로 만든 자세 (build-poses 로 다시 만들어도 지워지지 않음)


def load() -> list[dict]:
    items = json.loads(LIB_JSON.read_text(encoding="utf-8")) if LIB_JSON.exists() else []
    if CUSTOM_JSON.exists():
        items += json.loads(CUSTOM_JSON.read_text(encoding="utf-8"))
    return items


def catalog_text() -> str:
    """에이전트에게 줄 자세 목록 (한 줄에 하나)."""
    rows = [f"- {x['id']} | {x['character']} '{x['name']}' | 태그: {', '.join(x['tags'])}"
            + (" | AI 생성(시트 고정값)" if x["id"].split("_")[1:2] == ["new"] else "") for x in load()]
    return "\n".join(rows) if rows else "(자세 라이브러리 없음 — python agent.py build-poses)"


def resolve(pose: str) -> dict | None:
    """pose 값을 라이브러리 항목으로. id 가 아니어도 파일 경로·파일 이름·한글 이름(대키미_서기 등)을 받아 준다."""
    items = load()
    key = str(pose or "").strip()
    stem = key.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    ko = {"대키미": "daekimi", "외지몽": "oejimong"}
    for k, v in ko.items():
        if stem.startswith(k + "_"):
            stem = f"{v}_x_{stem[len(k) + 1:]}"
    for x in items:
        if key in (x["id"], x["file"]) or stem == x["id"] or stem == x["file"].rsplit("/", 1)[-1].rsplit(".", 1)[0]:
            return x
    return None
