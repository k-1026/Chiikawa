"""HTML -> PNG 변환 (이 PC 의 Chrome/Edge 헤드리스 사용, 추가 설치 없음).
배경 이미지를 AI 로 만들고 싶을 때는 make_background() 를 쓴다(기본은 무료 Pollinations).
"""
import base64
import html
import io
import json
import os
import re
import shutil
import subprocess
import random
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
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


# 페이지 규격: CSS 크기(w,h) × scale = 실제 PNG 픽셀. safe = 가장자리 여백, min_font = 최소 글자 크기(CSS px)
PAGES = {
    "slide": {"w": config.SLIDE_W, "h": config.SLIDE_H, "scale": 1, "safe": 120, "min_font": 32},
    # A3 세로 297×420mm. CSS 1240×1754 를 2배로 찍어 2480×3508 px (A3 비율, 화면·SNS용)
    "A3": {"w": 1240, "h": 1754, "scale": 2, "safe": 60, "min_font": 20},
    "card": {"w": 1080, "h": 1350, "scale": 1, "safe": 60, "min_font": 24},     # 카드뉴스 4:5
    "story": {"w": 1080, "h": 1920, "scale": 1, "safe": 90, "min_font": 26},    # 스토리·릴스 9:16
    "square": {"w": 1080, "h": 1080, "scale": 1, "safe": 60, "min_font": 24},   # 정사각 1:1
}


def base_css(page: dict) -> str:
    w, h = page["w"], page["h"]
    return f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {w}px; height: {h}px; overflow: hidden; }}
body {{ font-family: 'Pretendard', 'Noto Sans KR', 'Malgun Gothic', sans-serif;
        font-size: 40px; line-height: 1.35; word-break: keep-all; }}
.slide {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
.slide > .bg {{ position: absolute; inset: 0; background-size: cover; background-position: center; z-index: 0; }}
.slide > .content {{ position: relative; z-index: 1; width: 100%; height: 100%; }}
"""


def _data_uri(path: Path) -> str:
    mime = {".png": "image/png", ".webp": "image/webp"}.get(path.suffix.lower(), "image/jpeg")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


_IMG_REF = r"(?:inputs/|backgrounds/|design/assets/)[^\"'()]+?\.(?:png|jpe?g|webp)"


def inline_images(text: str, run_dir: Path) -> str:
    """HTML/CSS 안의 inputs/… 또는 실행 폴더 그림 경로를 data URI 로 바꿔 넣는다."""
    def quoted(m):
        p = resolve_background(run_dir, m.group(2))
        return f"{m.group(1)}{_data_uri(p)}{m.group(1)}" if p else m.group(0)

    def url(m):
        p = resolve_background(run_dir, m.group(2))
        return f"url('{_data_uri(p)}')" if p else m.group(0)

    text = re.sub(r"url\(([\"']?)(" + _IMG_REF + r")\1\)", url, text)
    return re.sub(r"([\"'])(" + _IMG_REF + r")\1", quoted, text)


# 말풍선을 캐릭터 머리 바로 위로 옮기는 스크립트 (점검 스크립트보다 먼저 실행).
# 그림이 object-fit:contain 으로 칸 안에 작게 그려지면 칸 맨 위에 붙은 말풍선이 붕 떠 보이기 때문에,
# 실제 그려진 그림 위치(더듬이 끝 = 그림 위쪽 끝)를 재서 그 바로 위에 말풍선 아래 끝을 맞춘다.
BUBBLE_JS = r"""
window.addEventListener('load', () => {
  for (const actor of document.querySelectorAll('.actor')) {
    const im = actor.querySelector('img'), bub = actor.querySelector(':scope > .bubble');
    if (!im || !bub || !im.naturalWidth) continue;
    const cs = getComputedStyle(im), bw = im.offsetWidth, bh = im.offsetHeight;
    let dw = bw, dh = bh, ox = 0, oy = 0;
    if (cs.objectFit === 'contain') {
      const sc = Math.min(bw / im.naturalWidth, bh / im.naturalHeight);
      dw = im.naturalWidth * sc; dh = im.naturalHeight * sc;
      const pos = cs.objectPosition.split(' ').map(v => parseFloat(v) / 100);
      ox = (bw - dw) * (isNaN(pos[0]) ? .5 : pos[0]); oy = (bh - dh) * (isNaN(pos[1]) ? .5 : pos[1]);
    }
    const a = actor.getBoundingClientRect(), r = im.getBoundingClientRect();
    const sy = r.height / bh;
    const headTop = r.top + oy * sy - a.top;                 // 더듬이 끝 (그림 위쪽 끝)
    const gap = Math.max(6, dh * sy * 0.02);
    bub.style.top = Math.max(0, headTop - bub.offsetHeight - gap) + 'px';
    // 가로: 머리 가운데 쪽으로 조금 당겨서 '이 캐릭터가 하는 말'로 보이게
    const cx = r.left + (ox + dw / 2) * (r.width / bw) - a.left;
    // 왼쪽 캐릭터는 말풍선을 바깥(왼쪽)으로, 오른쪽 캐릭터는 바깥(오른쪽)으로 펼쳐 서로 부딪히지 않게
    const left = actor.matches(':nth-child(even)') ? cx - bub.offsetWidth * 0.25 : cx - bub.offsetWidth * 0.75;
    bub.style.left = Math.max(-a.left + 8, left) + 'px'; bub.style.right = 'auto';
  }
});
"""


# 글자 맞춤: 상자(두루마리·패널·티켓·정보 카드) 안의 한 줄 글자가 상자 안쪽 폭보다 넓으면 글자 크기를 줄여 맞춘다.
FIT_JS = r"""
window.addEventListener('load', () => {
  const boxes = '.scroll, .panel, .ticket, .info, .bottom, .art-info, .art-title-box, .art-msg, .art-line, .kv-info, .page';
  for (const el of document.querySelectorAll('.date-big, .ribbon-place, .kicker, .message, .title, .date-sub, .sign, .headline')) {
    const box = el.parentElement.closest(boxes);
    if (!box) continue;
    const cs = getComputedStyle(box);
    const inner = box.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    let fs = parseFloat(getComputedStyle(el).fontSize), guard = 0;
    while (el.getBoundingClientRect().width > inner && guard++ < 40) { fs *= 0.95; el.style.fontSize = fs + 'px'; }
  }
  // art 정보 상자: 안쪽 내용을 통째로 같은 비율로 줄여 상자에 맞춘다 (모양·비율 유지)
  for (const box of document.querySelectorAll('.art-info')) {
    const inner = box.querySelector('.art-inner'); if (!inner) continue;
    const cs = getComputedStyle(box);
    const bw = box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const bh = box.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    const k = Math.min(1, bw / inner.scrollWidth, bh / inner.scrollHeight);
    if (k < 1) inner.style.zoom = k;
  }
});
"""


# 렌더 후 레이아웃을 스스로 점검하는 스크립트. 결과를 <title> 에 넣어 --dump-dom 으로 읽는다.
LAYOUT_JS = r"""
window.addEventListener('load', () => {
  const W = %(w)d, H = %(h)d, SAFE = %(safe)d, MIN_FONT = %(min_font)d, issues = [];
  const leaves = [...document.querySelectorAll('.content *')].filter(el =>
    [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  const name = el => (el.textContent.trim().slice(0, 18));
  const lines = el => {
    const out = [];
    el.childNodes.forEach(n => { if (n.nodeType === 3 && n.textContent.trim()) {
      const r = document.createRange(); r.selectNodeContents(n);
      const box = el.getBoundingClientRect();  // 글꼴 여백이 줄 상자 밖으로 삐져나온 부분은 잘라 냄
      for (const q of r.getClientRects()) if (q.width) {
        const top = Math.max(q.top, box.top), bottom = Math.min(q.bottom, box.bottom);
        if (bottom > top) out.push({left: q.left, right: q.right, top, bottom, height: bottom - top});
      } } });
    return out;
  };
  const rects = leaves.map(el => {
    const r = document.createRange(); r.selectNodeContents(el);
    return [el, r.getBoundingClientRect()];
  });
  for (const [el, r] of rects) {
    if (!r.width) continue;
    if (r.left < 0 || r.top < 0 || r.right > W || r.bottom > H) issues.push('화면 밖으로 잘림: "' + name(el) + '"');
    else if (r.left < SAFE || r.top < SAFE || r.right > W - SAFE || r.bottom > H - SAFE)
      issues.push('가장자리 ' + SAFE + 'px 안(안전영역 밖): "' + name(el) + '"');
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < MIN_FONT) issues.push('글자 ' + fs + 'px (' + MIN_FONT + 'px 미만): "' + name(el) + '"');
  }
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const [a] = rects[i], [b] = rects[j];
    if (a.contains(b) || b.contains(a)) continue;
    if (a.classList.contains('ch') && b.classList.contains('ch')) continue;   // 아치 제목 글자끼리는 일부러 겹침
    // 줄 단위 실제 글자 상자끼리 비교 (줄 간격 여백 때문에 생기는 오탐을 줄임)
    const la = lines(a), lb = lines(b);
    let hit = false;
    for (const ra of la) for (const rb of lb) {
      const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ox > 4 && oy > Math.min(ra.height, rb.height) * 0.25) hit = true;
    }
    if (hit) issues.push('글자끼리 겹침: "' + name(a) + '" / "' + name(b) + '"');
  }
  // 상자 밖으로 삐져나옴: 두루마리·패널·티켓·정보 카드 안의 글자가 그 상자 안쪽(여백 포함 테두리)을 넘는지
  for (const [el] of rects) {
    const box = el.closest('.scroll, .panel, .ticket, .info, .chip, .bubble, .ribbon-place, .message, .kicker');
    if (!box || box === el) continue;
    const b = box.getBoundingClientRect();
    for (const q of lines(el)) {
      if (q.left < b.left - 2 || q.right > b.right + 2) { issues.push('상자 밖으로 삐져나옴: "' + name(el) + '"'); break; }
    }
  }
  for (const el of document.querySelectorAll('.scroll > *, .panel > *, .ticket > *, .art-info > *')) {
    const box = el.parentElement.getBoundingClientRect(), r = el.getBoundingClientRect();
    if (r.width && (r.left < box.left - 2 || r.right > box.right + 2)) issues.push('상자 밖으로 삐져나옴: "' + name(el) + '"');
  }
  // 어색한 줄바꿈: 마지막 줄이 너무 짧거나, 숫자·날짜 사이에서 끊김
  for (const [el] of rects) {
    const ls = lines(el);
    if (ls.length < 2) continue;
    const rows = [];
    for (const q of ls) { const r = rows.find(x => Math.abs(x.top - q.top) < 4); if (r) r.w += q.right - q.left; else rows.push({top: q.top, w: q.right - q.left}); }
    if (rows.length < 2) continue;
    const maxw = Math.max(...rows.map(r => r.w)), last = rows[rows.length - 1].w;
    const txt = el.textContent.trim();
    if (last < maxw * 0.22) issues.push('어색한 줄바꿈(마지막 줄이 너무 짧음): "' + name(el) + '"');
    else if (/\d\.\s*\d/.test(txt) && !el.querySelector('br')) issues.push('숫자·날짜가 두 줄로 나뉨: "' + name(el) + '"');
  }
  // 글자 대비: 단색 배경 위 글자색 대비가 3 미만이면 경고 (그라데이션·그림 배경은 건너뜀)
  const rgb = s => { const v = (s.match(/[\d.]+/g) || []).map(Number);
    return s.startsWith('color(') ? [v[0] * 255, v[1] * 255, v[2] * 255, v[3]] : v; };
  const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  for (const [el] of rects) {
    const cs = getComputedStyle(el);
    if (parseFloat(cs.webkitTextStrokeWidth) > 0) continue;
    let p = el, bg = null;
    while (p && p !== document.documentElement) {
      const s = getComputedStyle(p);
      if (s.backgroundImage !== 'none') { bg = 'img'; break; }
      const c = rgb(s.backgroundColor);
      if (c.length >= 3 && (c[3] === undefined || c[3] > .6)) { bg = c; break; }
      p = p.parentElement;
    }
    if (!bg || bg === 'img') continue;
    const a = lum(rgb(cs.color)), b = lum(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    if (ratio < 3) issues.push('글자 대비 낮음(' + ratio.toFixed(1) + '): "' + name(el) + '"');
  }
  // 글자가 다른 상자에 가려졌는지: 글자 중심점에 실제로 보이는 요소가 그 글자 요소인지
  for (const [el] of rects) {
    if (el.closest('.stamp, .hand, .peek')) continue;   // 맨 위 장식층(클릭 통과)은 제외
    for (const q of lines(el).slice(0, 2)) {
      const x = (q.left + q.right) / 2, y = (q.top + q.bottom) / 2;
      if (x < 0 || y < 0 || x > W || y > H) continue;
      const top = document.elementFromPoint(x, y);
      if (top && top !== el && !el.contains(top) && !top.contains(el) && !top.closest('.texture, .deco')) {
        issues.push('글자가 다른 요소에 가려짐: "' + name(el) + '"'); break;
      }
    }
  }
  // 캐릭터 얼굴 가림: 자세 라이브러리의 얼굴 위치(data-face)를 실제 그려진 그림 위치로 바꿔, 그 위를 덮는 글자를 찾는다
  for (const im of document.querySelectorAll('.content img[data-face]')) {
    if (!im.naturalWidth) continue;   // 배경 군중 캐릭터 얼굴도 점검
    const [f0, f1, f2, f3] = im.dataset.face.split(',').map(Number);
    const cs = getComputedStyle(im), b = im.getBoundingClientRect();
    const bw = im.offsetWidth, bh = im.offsetHeight;
    let dw = bw, dh = bh, ox = 0, oy = 0;
    if (cs.objectFit === 'contain') {
      const sc = Math.min(bw / im.naturalWidth, bh / im.naturalHeight);
      dw = im.naturalWidth * sc; dh = im.naturalHeight * sc;
      const pos = cs.objectPosition.split(' ').map(v => parseFloat(v) / 100);
      ox = (bw - dw) * (isNaN(pos[0]) ? .5 : pos[0]); oy = (bh - dh) * (isNaN(pos[1]) ? .5 : pos[1]);
    }
    const sx = b.width / bw, sy = b.height / bh;                       // 크기 변환(스케일) 반영
    const flipped = /matrix\(\s*-/.test(cs.transform);
    const x0 = flipped ? 1 - f2 : f0, x1 = flipped ? 1 - f0 : f2;
    const face = {left: b.left + (ox + x0 * dw) * sx, right: b.left + (ox + x1 * dw) * sx,
                  top: b.top + (oy + f1 * dh) * sy, bottom: b.top + (oy + f3 * dh) * sy};
    const area = (face.right - face.left) * (face.bottom - face.top);
    const who = im.getAttribute('alt') || '캐릭터';
    for (const [el] of rects) {
      for (const q of lines(el)) {
        const ox2 = Math.min(face.right, q.right) - Math.max(face.left, q.left);
        const oy2 = Math.min(face.bottom, q.bottom) - Math.max(face.top, q.top);
        if (ox2 > 0 && oy2 > 0 && ox2 * oy2 > area * 0.04) {
          issues.push('캐릭터 얼굴이 글자에 가려짐: ' + who + ' / "' + name(el) + '"'); break;
        }
      }
    }
  }
  const imgs = [...document.querySelectorAll('.content img')].filter(im => !im.closest('.crowd') && !im.classList.contains('hb')).map(im => [im, im.getBoundingClientRect()]);
  for (const [im, ri] of imgs) {
    const label = im.getAttribute('alt') || 'img';
    if (!im.complete || !im.naturalWidth) issues.push('그림을 못 불러옴: ' + label);
    for (const [el, r] of rects) {
      if (!r.width || el.closest('.bubble')) continue;   // 말풍선은 항상 캐릭터 위층
      const ox = Math.min(ri.right, r.right) - Math.max(ri.left, r.left);
      const oy = Math.min(ri.bottom, r.bottom) - Math.max(ri.top, r.top);
      if (ox > 30 && oy > 30) issues.push('그림과 글자가 겹침(가려질 수 있음): ' + label + ' / "' + name(el) + '"');
    }
  }
  document.querySelectorAll('.content *').forEach(el => {
    if (el.closest('.deco, .texture, .fig')) return;
    const cs = getComputedStyle(el);
    if (cs.overflow !== 'visible' && (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2))
      issues.push('상자 안 내용 넘침: "' + name(el) + '"');
  });
  document.title = 'LAYOUT:' + JSON.stringify(issues.slice(0, 15));
});
"""


def build_html(body: str, css: str, bg: Path | None, title: str, page: dict | None = None,
               run_dir: Path | None = None, body_classes: list[str] | None = None) -> str:
    page = page or PAGES["slide"]
    bg_div = f'<div class="bg" style="background-image:url(\'{_data_uri(bg)}\')"></div>' if bg else ""
    if run_dir is not None:
        body, css = inline_images(body, run_dir), inline_images(css, run_dir)
    return (
        "<!doctype html><html lang=\"ko\"><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title><style>{base_css(page)}\n{css}</style>"
        f"<script>{FIT_JS}</script><script>{BUBBLE_JS}</script><script>{LAYOUT_JS % page}</script></head>"
        f"<body class=\"{' '.join(body_classes or [])}\"><div class=\"slide\">{bg_div}"
        f"<div class=\"content\">{body}</div></div></body></html>"
    )


def _chrome(html_path: Path, extra: list[str], page: dict | None = None) -> subprocess.CompletedProcess:
    page = page or PAGES["slide"]
    profile = tempfile.mkdtemp(prefix="imgagent_chrome_")  # 켜져 있는 Chrome 과 분리
    cmd = [
        find_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
        f"--force-device-scale-factor={page['scale']}", "--no-first-run", "--no-default-browser-check",
        "--allow-file-access-from-files", f"--user-data-dir={profile}",
        f"--window-size={page['w']},{page['h']}",
        "--virtual-time-budget=3000", *extra,
        html_path.resolve().as_uri(),
    ]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=180)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def check_layout(html_path: Path, page: dict | None = None) -> list[str]:
    """잘림·겹침·작은 글자·안전영역 침범을 브라우저에서 측정해 돌려준다."""
    proc = _chrome(html_path, ["--dump-dom"], page)
    m = re.search(r"<title>LAYOUT:(.*?)</title>", proc.stdout, re.S)
    if not m:
        return ["(레이아웃 점검 실패)"]
    try:
        return json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError:
        return ["(레이아웃 점검 결과 해석 실패)"]


def screenshot(html_path: Path, png_path: Path, page: dict | None = None) -> None:
    png_path = png_path.resolve()
    proc = _chrome(html_path, [f"--screenshot={png_path}"], page)
    if not png_path.exists():
        raise RuntimeError(f"PNG 생성 실패: {png_path.name} {proc.stderr[-300:]}")


IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")


def resolve_background(run_dir: Path, ref: str) -> Path | None:
    """배경 경로: 이번 실행 폴더(make_background 결과) 또는 inputs/ (사용자가 넣은 그림)."""
    ref = ref.strip().replace("\\", "/")
    assets = (config.ROOT / "design" / "assets").resolve()
    roots = [run_dir.resolve(), config.INPUTS_DIR.resolve(), assets]
    cands = [run_dir / ref, config.INPUTS_DIR / ref, config.ROOT / ref]
    if ref.startswith("inputs/"):
        cands.insert(0, config.INPUTS_DIR / ref[len("inputs/"):])
    for c in cands:
        c = c.resolve()
        if (config.INPUTS_DIR / "references").resolve() in c.parents:
            continue   # 레퍼런스(다른 기관 저작물)는 그림 재료로 쓰지 않음
        if c.is_file() and c.suffix.lower() in IMAGE_EXT and any(r in c.parents for r in roots):
            return c
    return None


def list_input_images() -> list[str]:
    if not config.INPUTS_DIR.exists():
        return []
    return sorted(
        "inputs/" + p.relative_to(config.INPUTS_DIR).as_posix()
        for p in config.INPUTS_DIR.rglob("*")
        if p.suffix.lower() in IMAGE_EXT and "references" not in p.relative_to(config.INPUTS_DIR).parts
    )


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
            bg = resolve_background(run_dir, s["background"])
        doc = build_html(s.get("html", ""), css or "", bg, f"slide {i}", PAGES["slide"], run_dir)
        hp = html_dir / f"slide_{i:02d}.html"
        pp = png_dir / f"slide_{i:02d}.png"
        hp.write_text(doc, encoding="utf-8")
        if pp.exists():
            pp.unlink()
        screenshot(hp, pp)
        out.append((str(pp.relative_to(run_dir)), check_layout(hp)))
    return out


def render_page(run_dir: Path, html_body: str, css: str, size: str, name: str,
                out_sub: str = "design", body_classes: list[str] | None = None,
                background: str = "") -> tuple[str, list[str]]:
    """규격(size) 한 장을 렌더링한다. 반환: (PNG 경로, 레이아웃 점검 결과)"""
    page = PAGES[size]
    out_dir = run_dir / out_sub
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^0-9A-Za-z가-힣_-]", "_", name) or "page"
    hp, pp = out_dir / f"{stem}.html", out_dir / f"{stem}.png"
    bg = resolve_background(run_dir, background) if background else None
    hp.write_text(build_html(html_body, css, bg, stem, page, run_dir, body_classes), encoding="utf-8")
    if pp.exists():
        pp.unlink()
    screenshot(hp, pp, page)
    return str(pp.relative_to(run_dir)), check_layout(hp, page)


def render_poster(run_dir: Path, html_body: str, css: str, size: str = "A3",
                  background: str = "", name: str = "poster") -> tuple[str, list[str]]:
    """포스터 한 장을 렌더링한다. 반환: (PNG 경로, 레이아웃 점검 결과)"""
    page = PAGES.get(size)
    if not page or size == "slide":
        raise RuntimeError(f"모르는 규격: {size}. 가능한 규격: {[k for k in PAGES if k != 'slide']}")
    bg = resolve_background(run_dir, background) if background else None
    out_dir = run_dir / "poster"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^0-9A-Za-z가-힣_-]", "_", name) or "poster"
    hp, pp = out_dir / f"{stem}.html", out_dir / f"{stem}.png"
    hp.write_text(build_html(html_body, css or "", bg, stem, page, run_dir), encoding="utf-8")
    if pp.exists():
        pp.unlink()
    screenshot(hp, pp, page)
    return str(pp.relative_to(run_dir)), check_layout(hp, page)


def _save_bg(run_dir: Path, filename: str, data: bytes) -> str:
    name = Path(filename).name or "bg.png"
    if not name.lower().endswith((".png", ".jpg", ".jpeg")):
        name += ".png"
    path = run_dir / "backgrounds" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path.relative_to(run_dir))


_pollinations_lock = threading.Lock()
_pollinations_last = 0.0


# ── 대사투 사이트 연결 때 추가: 그림 스위치(ART_MODE) ─────────────────────────────
# off = AI 그림을 아예 그리지 않음(배포 사이트, 추가 비용 0). 유료 나노 바나나·워터마크 폴리네이션스 모두 막는다.
# gpt = 내 ChatGPT 구독(Codex)으로만 그림(내 컴퓨터 시뮬레이션). 나노 바나나 자리를 GPT 가 대신한다.
# 값이 없으면 원래(king 브랜치) 동작.
def art_mode() -> str:
    return os.environ.get("ART_MODE", "").strip().lower()


def _codex_image(prompt: str, refs=()) -> str:
    """사이트의 ai_v06 에 있는 Codex 그림 함수(내 ChatGPT 구독). base64 JPEG 를 돌려준다."""
    import sys
    ai = Path(__file__).resolve().parents[2] / "ai_v06"
    if str(ai) not in sys.path:
        sys.path.append(str(ai))
    from agent_core import models
    return models.codex_image(prompt, refs=refs)


def _gpt_generate(prompt: str, ratio: str, images: list[bytes] | None) -> bytes:
    from PIL import Image
    with tempfile.TemporaryDirectory() as folder:
        refs = []
        for i, im in enumerate(images or []):
            f = Path(folder) / f"ref{i}.png"
            f.write_bytes(im)
            refs.append(str(f))
        note = ("\n\nAspect ratio " + ratio + ". The first attached image(s) are layout guides: follow their composition "
                "but do not copy the guide boxes or any guide text.") if refs else "\n\nAspect ratio " + ratio + "."
        data = base64.b64decode(_codex_image(prompt + note, refs=refs))
    buf = io.BytesIO()
    Image.open(io.BytesIO(data)).convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def _pollinations(prompt: str) -> bytes:
    """Pollinations 무료 이미지 생성. 키 없이 동작(45초에 1장, 작은 크기, 워터마크).
    POLLINATIONS_API_KEY(무료 가입)가 있으면 제한·워터마크 없이 1080x1350."""
    if art_mode() in ("off", "gpt"):
        raise RuntimeError("무료 워터마크 그림은 쓰지 않아요(ART_MODE=" + art_mode() + ").")
    global _pollinations_last
    key = config.POLLINATIONS_API_KEY
    params = {"width": config.SLIDE_W, "height": config.SLIDE_H, "seed": random.randint(1, 10**9)}
    if key:
        params["nologo"] = "true"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:900])
           + "?" + urllib.parse.urlencode(params))
    headers = {"User-Agent": "image-agent"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    gap = 0 if key else 46  # 무료(키 없음)는 IP 당 45초에 1장
    with _pollinations_lock:  # 병렬 에이전트끼리도 순서대로
        for attempt in range(4):
            wait = _pollinations_last + gap - time.time()
            if wait > 0:
                print(f"  (무료 이미지 생성 대기 {wait:.0f}초)", flush=True)
                time.sleep(wait)
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=180) as r:
                    data, ctype = r.read(), r.headers.get_content_type()
                _pollinations_last = time.time()
                if ctype.startswith("image/"):
                    return data
                raise RuntimeError(f"이미지가 아닌 응답: {data[:200]!r}")
            except urllib.error.HTTPError as e:
                _pollinations_last = time.time()
                body = e.read().decode("utf-8", "replace")
                if (e.code in (402, 429) or e.code >= 500) and attempt < 3:  # 무료 한도·혼잡은 기다렸다 재시도
                    m = re.search(r"Retry after (\d+)s", body)
                    time.sleep(int(m.group(1)) + 2 if m else 30)
                    continue
                raise RuntimeError(f"Pollinations 오류 {e.code}: {body[:200]}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:  # 연결 끊김
                _pollinations_last = time.time()
                if attempt < 3:
                    time.sleep(10)
                    continue
                raise RuntimeError(f"Pollinations 연결 실패: {e}") from e
    raise RuntimeError("Pollinations 무료 한도 때문에 이미지를 받지 못했습니다.")


GEMINI_RATIOS = {"poster": "2:3", "a3": "2:3", "card": "4:5", "story": "9:16", "square": "1:1", "slide": "16:9"}


def gemini_models(stage: str = "final") -> tuple[list[str], str]:
    """단계별 Gemini 이미지 모델 순서와 크기. 시안(draft) = 2 Lite 저해상도, 최종(final) = 나노 바나나 2 고화질."""
    if stage == "draft":
        return list(dict.fromkeys(config.GEMINI_IMAGE_DRAFT_MODELS)), config.GEMINI_IMAGE_DRAFT_SIZE
    return list(dict.fromkeys([config.GEMINI_IMAGE_MODEL] + config.GEMINI_IMAGE_FALLBACK_MODELS)), config.GEMINI_IMAGE_SIZE


def gemini_generate(prompt: str, ratio: str, stage: str = "final", images: list[bytes] | None = None) -> tuple[bytes, str]:
    """Gemini 이미지 모델로 한 장. images 를 주면(구도 가이드 등) 함께 보낸다.
    한도를 다 쓴 모델은 이번 실행에서 건너뛰고 다음 모델로. 모두 다 쓰면 '한도(quota)' 오류. 반환: (그림, 쓴 모델)"""
    if art_mode() == "off":
        raise RuntimeError("AI 그림이 꺼져 있어요. CSS 로 그려 주세요.")
    if art_mode() == "gpt":
        return _gpt_generate(prompt, ratio, images), "gpt"
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    models, size = gemini_models(stage)
    contents = [types.Part.from_bytes(data=im, mime_type="image/png") for im in (images or [])] + [prompt]
    errors = []
    for model in models:
        with _exhausted_lock:
            if "gemini:" + model in _exhausted:
                continue
        resp = None
        for img_cfg in (types.ImageConfig(aspect_ratio=ratio, image_size=size), types.ImageConfig(aspect_ratio=ratio)):
            try:
                resp = client.models.generate_content(
                    model=model, contents=contents,
                    config=types.GenerateContentConfig(response_modalities=["IMAGE"], image_config=img_cfg))
                break
            except Exception as e:
                msg = str(e)[:200]
                low = msg.lower()
                if any(w in low for w in _QUOTA_WORDS) or "404" in msg or "not_found" in low:
                    with _exhausted_lock:
                        _exhausted.add("gemini:" + model)
                    errors.append(f"{model}: {msg[:80]}")
                    print(f"  ({model} 한도 초과·사용 불가 → 다음 Gemini 이미지 모델로)", flush=True)
                    resp = None
                    break
                if img_cfg.image_size and ("image_size" in low or "invalid" in low):
                    continue        # 이 모델이 크기 지정을 못 받으면 크기 없이 한 번 더
                raise
        if resp is None:
            continue
        for cand in resp.candidates or []:
            for part in (cand.content.parts if cand.content else []) or []:
                if getattr(part, "inline_data", None) and part.inline_data.data:
                    if model != models[0]:
                        print(f"  (그림은 {model} 로 만들었어요)", flush=True)
                    return part.inline_data.data, model
        raise RuntimeError(f"{model} 이 이미지를 돌려주지 않았습니다.")
    raise RuntimeError("Gemini 이미지 모델 한도 초과(quota) — " + " / ".join(errors))


def _gemini_image(prompt: str, fmt: str = "poster", stage: str = "final") -> bytes:
    """글자·캐릭터 없는 배경 한 장."""
    ratio = GEMINI_RATIOS.get((fmt or "poster").lower(), "4:5")
    data, _ = gemini_generate(prompt + f"\nNo text, no letters, no logos, no characters or mascots. Full-bleed {ratio} background scene.",
                              ratio, stage)
    return data


IMAGE_NAMES = {"gemini": "나노 바나나(Gemini)", "canva": "캔바", "openai": "OpenAI 이미지", "pollinations": "무료 Pollinations"}
_exhausted: set[str] = set()   # 이번 실행에서 한도를 다 쓴 모델 — 다음 장부터 바로 건너뜀
_exhausted_lock = threading.Lock()
_QUOTA_WORDS = ("429", "resource_exhausted", "quota", "rate limit", "billing", "insufficient", "한도")


def _make_one(provider: str, run_dir: Path, prompt: str, full: str, filename: str, fmt: str, stage: str = "final") -> str:
    stem = Path(filename).stem
    if provider == "gemini":
        return _save_bg(run_dir, stem + ".png", _gemini_image(prompt, fmt, stage))
    if provider == "canva":
        from . import canva_bg
        path = canva_bg.generate(prompt, run_dir / "backgrounds" / (stem + ".png"), fmt)
        return str(path.relative_to(run_dir))
    if provider == "openai":
        from openai import OpenAI
        client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=config.LLM_TIMEOUT)
        resp = client.images.generate(model=config.OPENAI_IMAGE_MODEL, prompt=full, size="1024x1536", n=1)
        b64 = resp.data[0].b64_json if resp.data else None
        if not b64:
            raise RuntimeError("이미지 모델이 이미지를 돌려주지 않았습니다.")
        return _save_bg(run_dir, stem + ".png", base64.b64decode(b64))
    if provider == "pollinations":
        return _save_bg(run_dir, stem + ".jpg", _pollinations(full))
    raise RuntimeError(f"모르는 이미지 모델: {provider}")


def make_background(run_dir: Path, prompt: str, filename: str, fmt: str = "poster", stage: str = "final") -> str:
    """AI 로 글자 없는 배경 이미지를 만든다. config.AI_IMAGE_ORDER 순서대로 시도하고,
    실패하면 다음 모델로 넘어간다 (기본: 나노 바나나 2 → 캔바 → OpenAI → 무료 Pollinations)."""
    order = config.image_providers(stage)
    if not order:
        raise RuntimeError("AI 배경이 꺼져 있습니다. CSS 그라데이션·도형으로 배경을 대신 만드세요.")
    full = prompt + "\nNo text, no letters, no logos in the image. Portrait background for a 4:5 card."
    with _exhausted_lock:
        todo = [p for p in order if f"{p}:{stage}" not in _exhausted] or order[-1:]
    errors = []
    for i, provider in enumerate(todo):
        try:
            rel = _make_one(provider, run_dir, prompt, full, filename, fmt, stage)
            try:   # 어떤 장면을 그렸는지 남김 — 최종본에서 같은 장면을 고화질로 다시 그릴 때 씀
                (run_dir / rel).with_suffix(".json").write_text(json.dumps(
                    {"prompt": prompt, "format": fmt, "provider": provider, "stage": stage}, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
            return rel
        except Exception as e:
            msg = str(e)[:200]
            errors.append(f"{IMAGE_NAMES.get(provider, provider)}: {msg}")
            if any(w in msg.lower() for w in _QUOTA_WORDS):
                with _exhausted_lock:
                    _exhausted.add(f"{provider}:{stage}")
                msg = "한도 초과 — 이번 실행에서는 더 쓰지 않음"
            nxt = IMAGE_NAMES.get(todo[i + 1], todo[i + 1]) if i + 1 < len(todo) else None
            print(f"  ({IMAGE_NAMES.get(provider, provider)} 배경 실패: {msg}"
                  + (f" → {nxt}(으)로 넘어감)" if nxt else ")"), flush=True)
    raise RuntimeError("모든 이미지 모델이 실패했습니다: " + " / ".join(errors))
