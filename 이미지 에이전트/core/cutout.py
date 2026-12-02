"""흰 배경 캐릭터 그림에서 배경을 투명하게 따고(누끼), 격자로 나눠 저장한다. (PIL 만 사용)

가장자리와 이어진 '거의 흰색' 영역만 지우므로, 캐릭터 안쪽의 흰 부분(눈빛, 배)은 남는다.
"""
from collections import deque
from pathlib import Path

from PIL import Image, ImageFilter

WHITE = 232      # 이보다 밝고
CHROMA = 18      # 채도 차이가 이보다 작으면 배경 후보


def _is_bg(px) -> bool:
    r, g, b = px[:3]
    return min(r, g, b) >= WHITE and max(r, g, b) - min(r, g, b) <= CHROMA


def remove_white_bg(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    w, h = im.size
    src = im.load()
    bg = bytearray(w * h)
    q = deque()
    for x in range(w):
        q.append((x, 0)); q.append((x, h - 1))
    for y in range(h):
        q.append((0, y)); q.append((w - 1, y))
    while q:
        x, y = q.popleft()
        i = y * w + x
        if bg[i] or not _is_bg(src[x, y]):
            continue
        bg[i] = 1
        if x > 0: q.append((x - 1, y))
        if x < w - 1: q.append((x + 1, y))
        if y > 0: q.append((x, y - 1))
        if y < h - 1: q.append((x, y + 1))
    mask = Image.new("L", (w, h), 255)
    mp = mask.load()
    for y in range(h):
        row = y * w
        for x in range(w):
            if bg[row + x]:
                mp[x, y] = 0
    # 경계를 살짝 부드럽게 (계단 현상 줄이기)
    mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    im.putalpha(mask)
    return im


def split_grid(path: Path, rows: int, cols: int, names: list[str], out_dir: Path,
               upscale: int = 1) -> list[Path]:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for r in range(rows):
        for c in range(cols):
            k = r * cols + c
            cell = im.crop((c * w // cols, r * h // rows, (c + 1) * w // cols, (r + 1) * h // rows))
            cut = remove_white_bg(cell)
            bbox = cut.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
            if bbox:
                pad = 6
                cut = cut.crop((max(bbox[0] - pad, 0), max(bbox[1] - pad, 0),
                                min(bbox[2] + pad, cut.width), min(bbox[3] + pad, cut.height)))
            if upscale > 1:
                cut = cut.resize((cut.width * upscale, cut.height * upscale), Image.LANCZOS)
            name = names[k] if k < len(names) else f"{path.stem}_{k + 1:02d}"
            p = out_dir / f"{name}.png"
            cut.save(p)
            saved.append(p)
    return saved
