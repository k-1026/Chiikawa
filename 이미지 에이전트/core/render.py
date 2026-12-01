"""HTML -> PNG 변환 (이 PC 의 Chrome/Edge 헤드리스 사용, 추가 설치 없음).
배경 이미지를 AI 로 만들고 싶을 때는 make_background() 를 쓴다(Gemini 키 필요).
"""
import base64
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import config

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser() -> str:
    if config.CHROME_PATH and Path(config.CHROME_PATH).exists():
        return config.CHROME_PATH
    for c in CANDIDATES:
        if Path(c).exists():
            return c
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    raise RuntimeError("Chrome/Edge 를 찾지 못했습니다. .env 에 CHROME_PATH 를 지정하세요.")


BASE_CSS = f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {config.SLIDE_W}px; height: {config.SLIDE_H}px; overflow: hidden; }}
body {{ font-family: 'Pretendard', 'Noto Sans KR', 'Malgun Gothic', sans-serif;
        font-size: 40px; line-height: 1.35; word-break: keep-all; }}
.slide {{ position: relative; width: {config.SLIDE_W}px; height: {config.SLIDE_H}px; overflow: hidden; }}
.slide > .bg {{ position: absolute; inset: 0; background-size: cover; background-position: center; z-index: 0; }}
.slide > .content {{ position: relative; z-index: 1; width: 100%; height: 100%; }}
"""


def _data_uri(path: Path) -> str:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


# 렌더 후 레이아웃을 스스로 점검하는 스크립트. 결과를 <title> 에 넣어 --dump-dom 으로 읽는다.
LAYOUT_JS = """
window.addEventListener('load', () => {
  const W = %d, H = %d, SAFE = 120, MIN_FONT = 32, issues = [];
  const leaves = [...document.querySelectorAll('.content *')].filter(el =>
    [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  const name = el => (el.textContent.trim().slice(0, 18));
  const rects = leaves.map(el => {
    const r = document.createRange(); r.selectNodeContents(el);
    return [el, r.getBoundingClientRect()];
  });
  for (const [el, r] of rects) {
    if (!r.width) continue;
    if (r.left < 0 || r.top < 0 || r.right > W || r.bottom > H) issues.push('화면 밖으로 잘림: "' + name(el) + '"');
    else if (r.left < SAFE || r.top < SAFE || r.right > W - SAFE || r.bottom > H - SAFE)
      issues.push('가장자리 120px 안(안전영역 밖): "' + name(el) + '"');
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < MIN_FONT) issues.push('글자 ' + fs + 'px (32px 미만): "' + name(el) + '"');
  }
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const [a, ra] = rects[i], [b, rb] = rects[j];
    if (a.contains(b) || b.contains(a) || !ra.width || !rb.width) continue;
    const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
    const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
    if (ox > 4 && oy > 4) issues.push('글자끼리 겹침: "' + name(a) + '" / "' + name(b) + '"');
  }
  document.querySelectorAll('.content *').forEach(el => {
    const cs = getComputedStyle(el);
    if (cs.overflow !== 'visible' && (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2))
      issues.push('상자 안 내용 넘침: "' + name(el) + '"');
  });
  document.title = 'LAYOUT:' + JSON.stringify(issues.slice(0, 15));
});
""" % (config.SLIDE_W, config.SLIDE_H)


def build_html(body: str, css: str, bg: Path | None, title: str) -> str:
    bg_div = f'<div class="bg" style="background-image:url(\'{_data_uri(bg)}\')"></div>' if bg else ""
    return (
        "<!doctype html><html lang=\"ko\"><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title><style>{BASE_CSS}\n{css}</style>"
        f"<script>{LAYOUT_JS}</script></head>"
        f"<body><div class=\"slide\">{bg_div}<div class=\"content\">{body}</div></div></body></html>"
    )


def _chrome(html_path: Path, extra: list[str]) -> subprocess.CompletedProcess:
    profile = tempfile.mkdtemp(prefix="imgagent_chrome_")  # 켜져 있는 Chrome 과 분리
    cmd = [
        find_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--force-device-scale-factor=1", "--no-first-run", "--no-default-browser-check",
        "--allow-file-access-from-files", f"--user-data-dir={profile}",
        f"--window-size={config.SLIDE_W},{config.SLIDE_H}",
        "--virtual-time-budget=3000", *extra,
        html_path.resolve().as_uri(),
    ]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=120)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def check_layout(html_path: Path) -> list[str]:
    """잘림·겹침·작은 글자·안전영역 침범을 브라우저에서 측정해 돌려준다."""
    proc = _chrome(html_path, ["--dump-dom"])
    m = re.search(r"<title>LAYOUT:(.*?)</title>", proc.stdout, re.S)
    if not m:
        return ["(레이아웃 점검 실패)"]
    try:
        return json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError:
        return ["(레이아웃 점검 결과 해석 실패)"]


def screenshot(html_path: Path, png_path: Path) -> None:
    png_path = png_path.resolve()
    proc = _chrome(html_path, [f"--screenshot={png_path}"])
    if not png_path.exists():
        raise RuntimeError(f"PNG 생성 실패: {png_path.name} {proc.stderr[-300:]}")


def render_slides(run_dir: Path, css: str, slides: list[dict]) -> list[tuple[str, list[str]]]:
    """slides: [{"html": "<div>..</div>", "background": "bg_01.png"(선택)}, ...]"""
    html_dir = run_dir / "slides_html"
    png_dir = run_dir / "slides_png"
    html_dir.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for i, s in enumerate(slides, 1):
        bg = None
        if s.get("background"):
            cand = (run_dir / s["background"]).resolve()
            if cand.is_file() and run_dir.resolve() in cand.parents:
                bg = cand
        doc = build_html(s.get("html", ""), css or "", bg, f"slide {i}")
        hp = html_dir / f"slide_{i:02d}.html"
        pp = png_dir / f"slide_{i:02d}.png"
        hp.write_text(doc, encoding="utf-8")
        if pp.exists():
            pp.unlink()
        screenshot(hp, pp)
        out.append((str(pp.relative_to(run_dir)), check_layout(hp)))
    return out


def make_background(run_dir: Path, prompt: str, filename: str) -> str:
    """Gemini 이미지 모델로 배경 이미지를 만든다. 키가 없으면 RuntimeError."""
    if not config.GEMINI_API_KEY:
        raise RuntimeError(
            "AI 배경 생성 불가: GEMINI_API_KEY 가 없습니다. CSS 그라데이션·도형으로 배경을 대신 만드세요."
        )
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    resp = client.models.generate_content(
        model=config.GEMINI_IMAGE_MODEL,
        contents=prompt + "\nNo text, no letters, no logos in the image. Portrait 4:5 background.",
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio="4:5"),
        ),
    )
    for cand in resp.candidates or []:
        for part in (cand.content.parts if cand.content else []) or []:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                name = Path(filename).name or "bg.png"
                if not name.lower().endswith((".png", ".jpg", ".jpeg")):
                    name += ".png"
                path = run_dir / "backgrounds" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(part.inline_data.data)
                return str(path.relative_to(run_dir))
    raise RuntimeError("이미지 모델이 이미지를 돌려주지 않았습니다.")
