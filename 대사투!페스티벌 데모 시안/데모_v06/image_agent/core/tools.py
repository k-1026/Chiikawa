"""도구 정의와 실행. LLM 은 도구를 '요청'만 하고, 실제 실행은 이 파일의 코드가 한다.

- TOOLS: 도구 이름 -> (설명, 인자 설명, 실행 함수)
- SKILL_TOOLS: 에이전트(스킬)별로 쓸 수 있는 도구 목록. 여기 없는 도구는 요청해도 거절한다.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from . import config, render, research
from . import design as dsn

SK = config.SKILLS_DIR
SCRIPT = {
    "humanize": SK / "ig-human" / "humanize.py",
    "detect": SK / "ig-human" / "detect.py",
    "caption": SK / "ig-caption" / "caption.py",
    "hookscore": SK / "ig-reel" / "hookscore.py",
    "beats": SK / "ig-reel" / "beats.py",
    "swipe": SK / "ig-viral" / "swipe.py",
}
MAX_RESULT_CHARS = 12000


class ToolError(Exception):
    pass


class Context:
    """도구가 알아야 하는 실행 정보 (어느 스킬, 결과 폴더)."""

    def __init__(self, skill: str, run_dir: Path):
        self.skill = skill
        self.run_dir = run_dir
        self.files_written: list[str] = []
        self.brand = None           # 브랜드 팩 (studio 가 정함)
        self.allowed = None         # 이번 실행에서만 쓸 도구 목록 (None 이면 스킬 기본)
        self.ai_images = 0          # 이번 실행에서 만든 AI 배경 장수 (요금 제한용)
        self.image_stage = "final"  # "draft" = 추천 시안(무료 배경만) / "final" = 최종본(나노 바나나 2 우선)
        self.max_images = None      # 이번 실행 AI 배경 장수 상한 (None 이면 config.MAX_AI_IMAGES)
        self.renders: dict = {}     # 시안(name)별 render_design 횟수 (헛도는 반복 렌더 막기)


# ---------------------------------------------------------------- 경로 처리
DATA_PREFIXES = ("~/.claude/instagram/", "~\\.claude\\instagram\\", "data/")


def _inside(p: Path, root: Path) -> bool:
    p, root = p.resolve(), root.resolve()
    return p == root or root in p.parents


def _resolve_read(ctx: Context, path: str) -> Path:
    path = path.strip()
    for pre in DATA_PREFIXES:
        if path.startswith(pre):
            t = config.DATA_DIR / path[len(pre):]
            if not t.exists():
                raise ToolError(f"아직 없는 파일입니다: {path} (없는 대로 진행하세요)")
            return t
    p = Path(path)
    if p.is_absolute():
        cands = [p]
    else:
        cands = [
            SK / ctx.skill / p,          # 스킬 폴더 기준 (hooks.json, rubric.json 등)
            config.INPUTS_DIR / p.relative_to("inputs") if p.parts[:1] == ("inputs",) else p,
            SK / p,                      # ig-reel/hooks.json 같은 형태
            config.UPSTREAM / p,         # templates/voice.md
            ctx.run_dir / p,             # 이번 실행에서 만든 파일
            config.INPUTS_DIR / p,       # 사용자가 넣은 자료
            config.DATA_DIR / p,
        ]
    allowed = [config.UPSTREAM, config.DATA_DIR, config.INPUTS_DIR, config.LOCAL_SKILLS_DIR, ctx.run_dir]
    for c in cands:
        if c.exists() and any(_inside(c, r) for r in allowed):
            return c
    raise ToolError(f"읽을 수 없는 경로(없거나 허용 범위 밖): {path}")


def _resolve_write(ctx: Context, path: str) -> Path:
    path = path.strip()
    target = None
    for pre in DATA_PREFIXES:
        if path.startswith(pre):
            target = config.DATA_DIR / path[len(pre):]
    if target is None:
        target = ctx.run_dir / path
    if not (_inside(target, ctx.run_dir) or _inside(target, config.DATA_DIR)):
        raise ToolError("쓰기는 이번 실행 폴더나 data/(=~/.claude/instagram/) 안에서만 됩니다.")
    return target


# ---------------------------------------------------------------- 스크립트 실행
def _run(script: Path, args: list[str], stdin: str = "") -> str:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "-I", str(script), *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8",
        timeout=120, env=env,
    )
    out = proc.stdout
    if proc.stderr.strip():
        out += "\n[stderr]\n" + proc.stderr
    if proc.returncode not in (0, 1):  # 일부 스크립트는 경고 시 1 을 돌려준다
        out = f"[exit {proc.returncode}]\n" + out
    return out.strip()


def _tmp(ctx: Context, name: str, text: str) -> Path:
    d = ctx.run_dir / "tmp"
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------- 도구 구현
def t_read_file(ctx, path: str):
    p = _resolve_read(ctx, path)
    if p.is_dir():
        raise ToolError("폴더입니다. list_files 를 쓰세요.")
    return p.read_text(encoding="utf-8", errors="replace")


def t_list_files(ctx, path: str = "."):
    try:
        p = _resolve_read(ctx, path)
    except ToolError:
        if path in (".", "", "run"):
            p = ctx.run_dir
        else:
            raise
    if not p.is_dir():
        raise ToolError("폴더가 아닙니다.")
    return "\n".join(sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir()))


def t_write_file(ctx, path: str, content: str, append: bool = False):
    p = _resolve_write(ctx, path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a" if append else "w", encoding="utf-8") as f:
        f.write(content)
    ctx.files_written.append(str(p))
    return f"저장함: {p}"


def t_humanize(ctx, text: str):
    return _run(SCRIPT["humanize"], ["-", "--json"], text)


def t_detect(ctx, text: str, compare_text: str = ""):
    if compare_text:
        a = _tmp(ctx, "detect_before.txt", text)
        b = _tmp(ctx, "detect_after.txt", compare_text)
        return _run(SCRIPT["detect"], [str(a), str(b)])
    return _run(SCRIPT["detect"], ["-"], text)


def t_caption_lint(ctx, caption: str, keywords: str = ""):
    args = ["-"] + (["--keywords", keywords] if keywords else [])
    return _run(SCRIPT["caption"], args, caption)


def t_hookscore(ctx, hooks: list):
    if isinstance(hooks, str):
        hooks = [hooks]
    return _run(SCRIPT["hookscore"], ["-"], "\n".join(h.strip() for h in hooks if h.strip()))


def t_beats(ctx, script: str, target: float = 0, wpm: float = 0):
    args = ["-"]
    if target:
        args += ["--target", str(target)]
    if wpm:
        args += ["--wpm", str(wpm)]
    return _run(SCRIPT["beats"], args, script)


def t_swipe(ctx, tsv: str, save_to_data: bool = True):
    args = ["-"]
    if save_to_data:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        args += ["--out", str(config.DATA_DIR / "swipe.md")]
    return _run(SCRIPT["swipe"], args, tsv)


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.buf, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.buf.append(data.strip())


def t_fetch_url(ctx, url: str):
    if not re.match(r"^https?://", url):
        raise ToolError("http(s) 주소만 됩니다.")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (image-agent)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read(2_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    if "html" in (r.headers.get_content_type() or ""):
        p = _Text()
        p.feed(raw)
        raw = "\n".join(p.buf)
    return raw


def t_render_slides(ctx, slides: list, css: str = ""):
    if not isinstance(slides, list) or not slides:
        raise ToolError("slides 는 1개 이상의 목록이어야 합니다.")
    if len(slides) > 20:
        raise ToolError("인스타그램 캐러셀은 최대 20장입니다.")
    norm = [s if isinstance(s, dict) else {"html": str(s)} for s in slides]
    missing = [s["background"] for s in norm
               if s.get("background") and not render.resolve_background(ctx.run_dir, s["background"])]
    if missing:
        raise ToolError(f"배경 이미지를 찾지 못함: {missing}. 쓸 수 있는 그림: {render.list_input_images() or '없음'}")
    res = render.render_slides(ctx.run_dir, css, norm)
    ctx.files_written += [str(ctx.run_dir / p) for p, _ in res]
    lines, bad = [], 0
    for p, issues in res:
        bad += bool(issues)
        lines.append(f"{p}: " + ("문제 없음" if not issues else "; ".join(issues)))
    head = "렌더링 완료. 레이아웃 자동 점검 결과(브라우저 측정):\n"
    tail = "\n문제가 있는 장은 고쳐서 render_slides 를 다시 부르세요." if bad else ""
    return head + "\n".join(lines) + tail


def t_web_search(ctx, query: str, max_results: int = 8):
    res = research.web_search(query, int(max_results))
    if not res:
        return "검색 결과 없음. 검색어를 바꿔 보세요."
    return json.dumps(res, ensure_ascii=False, indent=1)


def t_page_meta(ctx, url: str):
    if not re.match(r"^https?://", url):
        raise ToolError("http(s) 주소만 됩니다.")
    return json.dumps(research.page_meta(url), ensure_ascii=False, indent=1)


def t_render_design(ctx, format: str, layout: str, theme: dict, content: dict, name: str = "draft"):
    n = ctx.renders.get(name, 0)
    if n >= config.MAX_RENDERS_PER_DESIGN:
        raise ToolError(f"'{name}' 은 이미 {n}번 렌더했습니다(한도). 더 렌더하지 말고 지금 결과로 다음 안이나 final 로 넘어가세요. "
                        "남은 작은 문제는 검수 단계에서 다시 고칠 기회가 있습니다.")
    ctx.renders[name] = n + 1
    try:
        png, issues = dsn.render_design(ctx.run_dir, format, layout, theme, content, name, brand=ctx.brand)
    except dsn.DesignError as e:
        raise ToolError(str(e))
    ctx.files_written.append(str(ctx.run_dir / png))
    head = f"렌더링 완료: {png}\n레이아웃 자동 점검 결과(브라우저 측정): "
    dia = [d for d in dsn.dialect_report(content or {}) if d["status"] != "ok"]
    tail = ("\n사투리 점검: " + "; ".join(f"'{d['text']}' {', '.join(d['notes'])}" for d in dia)) if dia else ""
    if not issues:
        return head + "문제 없음" + tail
    return head + "\n- " + "\n- ".join(issues) + tail + "\n문제를 고쳐서 render_design 을 다시 부르세요."


def t_render_poster(ctx, html: str, css: str = "", size: str = "A3", background: str = "",
                    name: str = "poster"):
    png, issues = render.render_poster(ctx.run_dir, html, css, size, background, name)
    ctx.files_written.append(str(ctx.run_dir / png))
    head = f"렌더링 완료: {png}\n레이아웃 자동 점검 결과(브라우저 측정): "
    if not issues:
        return head + "문제 없음"
    return head + "\n- " + "\n- ".join(issues) + "\n문제를 고쳐서 render_poster 를 다시 부르세요."


def t_make_background(ctx, prompt: str, filename: str = "bg.png", format: str = "poster"):
    if not config.resolve_image_provider():
        raise ToolError("AI 배경은 꺼져 있습니다. inputs/ 의 그림을 쓰거나 CSS 로 배경을 만드세요.")
    limit = config.MAX_AI_IMAGES if ctx.max_images is None else ctx.max_images
    if ctx.ai_images >= limit:
        raise ToolError(f"AI 배경은 이번 실행에서 {limit}장까지만 만들 수 있습니다. "
                        "이미 만든 배경을 여러 장에 다시 쓰거나 CSS 배경을 쓰세요.")
    ctx.ai_images += 1
    rel = render.make_background(ctx.run_dir, prompt, filename, format, stage=ctx.image_stage)
    ctx.files_written.append(str(ctx.run_dir / rel))
    return f"배경 이미지 저장: {rel}  (render_slides 의 slides[i].background 에 이 경로를 넣으세요)"


def t_make_art(ctx, composition: str, style: str, scene: str, object: str = "", palette: str = "",
               title: str = "", title_look: str = "", title_colors: str = "", format: str = "poster", name: str = "art",
               icons: list | None = None, holders: bool = True, cast_mode: str = "duo"):
    """나노 바나나 아트 판 + (선택) AI 제목 레터링. 시안 단계는 2 Lite 저해상도, 최종은 나노 바나나 2."""
    from . import artplate
    poster = artplate.is_poster(composition)
    if poster:   # 포스터 구도: 프로그램 아이콘·정보 받침 없음 (글자는 렌더 전에 그림체 레터링으로 따로)
        icons, holders = None, False
    limit = config.MAX_AI_IMAGES if ctx.max_images is None else ctx.max_images
    need = 1 + (1 if title else 0) + (1 if icons else 0) + (1 if holders else 0)
    if ctx.ai_images + need > limit:
        raise ToolError(f"AI 그림은 이번 실행에서 {limit}장까지입니다(지금 {ctx.ai_images}장). 이미 만든 아트 판을 다시 쓰세요.")
    ctx.ai_images += need
    plate, model = artplate.make_plate(ctx.run_dir, composition, style, scene, object, palette, format,
                                       ctx.image_stage, f"{name}_plate", cast_mode=cast_mode)
    msg = [f"아트 판: {plate} ({model}) → content.background 에 넣으세요. content.art.composition = \"{composition}\", "
           f"content.art.style = \"{style}\", content.art.cast_mode = \"{cast_mode}\" "
           f"(캐릭터 자리 {len(artplate.cast_spots(composition, cast_mode))}개: spot 0~{len(artplate.cast_spots(composition, cast_mode)) - 1})"]
    if artplate.is_minimal(composition):
        msg.append("키비주얼 구도: 제목(두 줄)·정보 한 줄만 코드가 얹는다. content.kicker·message·chips·footer 와 말풍선은 넣지 않는다. "
                   "content.date_big(예: 2027.08.20–22)·place(예: 대구 두류공원)만 짧게. art.cast 는 2명(duo) 크게, 서로 보게.")
    elif poster:
        msg.append("포스터 구도: content.chips 는 넣지 않는다(프로그램은 카드뉴스 몫). content.art.dialect_art = "
                   "{\"text\": 사투리 한마디, \"ids\": [J 사전 ID], \"mode\": \"sculpture|motif\"} 를 꼭 넣는다 — "
                   "코드가 렌더 전에 그림체 글자로 만들어 hero 자리에 크게 얹는다. 날짜·시간·장소는 정보 한 줄로 작게 자동 배치.")
    logo_used = False
    if title and ctx.brand:   # 브랜드 팩 정식 제목으로 (대사투 → 대사투 페스티벌). 기본 로고가 있으면 AI 제목은 안 그림
        b = dsn.load_brand(ctx.brand)
        if dsn.brand_logo(title, b):
            logo_used, title = True, ""
            ctx.ai_images -= 1   # 제목 몫으로 센 AI 그림 1장 돌려줌
        else:
            title = dsn.brand_title(title, b)
    if logo_used:
        msg.append("제목: 브랜드 기본 로고(대사투! FESTIVAL)가 제목 자리에 자동으로 들어간다 — content.title 은 행사 이름 그대로, title_img 는 넣지 않는다.")
    if title:
        timg, why = artplate.make_title(ctx.run_dir, title, title_look, style, title_colors, ctx.image_stage, f"{name}_title",
                                        two_lines=artplate.is_minimal(composition))
        msg.append(f"제목 레터링: {timg} → content.art.title_img 에 넣으세요" if timg else f"제목 레터링 없음: {why} (코드 제목이 자동으로 들어감)")
    if holders:
        hp, info = artplate.make_holders(ctx.run_dir, style, palette, ctx.image_stage, f"{name}_holders")
        msg.append(f"글자 받침 3종(메시지 리본·시간 태그·장소 명판): {hp} → content.art.holders 에 이 순서 그대로"
                   if hp else f"글자 받침 없음: {info} (CSS 모양으로 대신)")
    if icons:
        paths, info = artplate.make_icons(ctx.run_dir, [str(x) for x in icons], style, palette, ctx.image_stage, f"{name}_icons")
        msg.append(f"프로그램 아이콘 {len(paths)}개: {paths} → content.art.icons 에 chips 와 같은 순서로 넣으세요"
                   if paths else f"아이콘 없음: {info} (숫자 칩으로 대신)")
    return "\n".join(msg)


def t_make_icons(ctx, items: list, style: str = "", palette: str = "", name: str = "icons"):
    """프로그램 아이콘 세트 한 장(AI 그림 1장)을 그려 하나씩 오린다 — 카드뉴스 프로그램 장용."""
    from . import artplate
    limit = config.MAX_AI_IMAGES if ctx.max_images is None else ctx.max_images
    if ctx.ai_images + 1 > limit:
        raise ToolError(f"AI 그림은 이번 실행에서 {limit}장까지입니다(지금 {ctx.ai_images}장). 아이콘 없이 진행하세요.")
    ctx.ai_images += 1
    paths, info = artplate.make_icons(ctx.run_dir, [str(x) for x in items], style, palette, ctx.image_stage, name)
    return (f"아이콘 {len(paths)}개: {paths} → 순서대로 각 장 content.icon 에" if paths
            else f"아이콘 없음: {info} (icon 없이 진행)")


def t_make_pose(ctx, character: str, pose: str, props: str = "", tags: list | None = None, name: str = ""):
    """라이브러리에 없는 자세를 D파트 시트 고정값으로 그려 점검 후 자세 라이브러리에 추가한다."""
    from . import newpose
    limit = config.MAX_AI_IMAGES if ctx.max_images is None else ctx.max_images
    tries = 3
    if ctx.ai_images + 1 > limit:
        raise ToolError(f"AI 그림은 이번 실행에서 {limit}장까지입니다(지금 {ctx.ai_images}장). 라이브러리 자세 중 가장 가까운 것을 쓰세요.")
    tries = max(1, min(tries, limit - ctx.ai_images))
    try:
        res = newpose.make(character, pose, props, [str(t) for t in (tags or [])], name, tries=tries)
    except newpose.PoseError as e:
        raise ToolError(str(e))
    ctx.ai_images += len(res["attempts"])
    if res["ok"]:
        it = res["item"]
        return (f"새 자세 저장: id={it['id']} ({it['character']} '{it['name']}') → mascots[].pose 에 이 id 를 쓰세요. "
                "상태: AI 생성 — 사람 확인 필요")
    return (f"새 자세 {len(res['attempts'])}번 그렸지만 시트 점검을 통과하지 못함: {', '.join(res.get('fails', []))}. "
            "라이브러리 자세 중 가장 가까운 것을 쓰세요.")


# ---------------------------------------------------------------- 도구 목록
TOOLS = {
    "make_pose": (
        "새 자세 만들기: 자세 라이브러리에 맞는 자세가 정말 없을 때만. D파트 시트 고정값(색·비율·귀·안테나 2개·리본/배 무늬·패드)과 "
        "승인 기준 그림으로 흰 배경 단독 전신을 그리고, 시트 체크리스트로 점검해 틀리면 다시 그린 뒤(최대 3번) 라이브러리에 추가. "
        "결과 id 를 mascots[].pose 에 쓴다. 한 실행에 1~2개만(요금). character: 대키미/외지몽, pose: 자세·표정 설명(한국어 가능), "
        "props: 손에 든 소품(선택, 작게)",
        {"character": "str", "pose": "str", "props": "str (선택)", "tags": "list (선택, 감정 태그)", "name": "str (선택, 짧은 이름)"},
        t_make_pose),
    "web_search": ("인터넷 검색(무료). 결과: 제목·주소·요약 목록", {"query": "str", "max_results": "int (선택, 기본 8)"}, t_web_search),
    "page_meta": ("웹페이지의 제목·설명·대표 이미지(og:image) 읽기", {"url": "str"}, t_page_meta),
    "make_art": (
        "나노 바나나 아트 판: 구도(composition)대로 장면·그림체·글자 없는 빈 간판을 그린 포스터 그림 한 장 + (title 을 주면) AI 제목 레터링. "
        "홍보 포스터(키비주얼): keyvisual / keyvisual_top — 특대 두 줄 제목·빛나는 빈 말풍선·큰 캐릭터 둘·정보 한 줄, object 는 앞쪽 땅(예: a soft grassy hill). "
        "(예전 포스터 구도 duel / giant_word / spotlight / scene_wide 도 남아 있음.) "
        "카드·속지용 정보판 구도: sky_sign / giant_object / diagonal / stage / side_column / window. "
        "style: anime_night / anime_sunset / storybook_pastel / clay3d / flat_vector / paper_cut / risograph / watercolor / retro_comic / night_neon (또는 영어 설명). "
        "scene: 장면 설명(영어 권장), object: 정보 자리에 그릴 빈 물건(예: a big blank wooden festival signboard), palette: 색 방향, "
        "title_look: 제목 글자 느낌(예: chunky 3D candy letters). 결과 경로를 content.background / content.art.title_img 에 넣는다",
        {"composition": "str", "style": "str", "scene": "str", "object": "str", "palette": "str (선택)",
         "title": "str (선택, 행사 이름)", "title_look": "str (선택)", "title_colors": "str (선택)",
         "format": "str (기본 poster)", "name": "str (파일 이름 앞부분, 안마다 다르게)",
         "icons": "list (선택, chips 순서대로 각 프로그램을 나타낼 그림 설명 — 영어, 구체적으로)",
         "holders": "bool (기본 true: 메시지·시간·장소 글자 받침을 그림체에 맞게 그림)",
         "cast_mode": "str: solo(한 명 크게) / duo(둘이 반응, 기본) / troupe(여러 자세 4~5명) — 그림이 그 수만큼 빈 자리를 남김"},
        t_make_art),
    "make_icons": (
        "카드뉴스 프로그램 장 아이콘 세트: items(프로그램마다 그림 설명, 영어) 를 한 장에 그려 하나씩 오린 투명 PNG 경로들. "
        "style 은 표지 그림체(art.style)와 같게",
        {"items": "list", "style": "str (선택)", "palette": "str (선택)", "name": "str (선택)"},
        t_make_icons),
    "render_design": (
        "기본 양식으로 한 장을 렌더링. format(poster/card/story/square) + layout + theme + content (designer SKILL 참고). "
        "결과에 레이아웃 자동 점검(잘림·겹침·줄바꿈·대비)이 붙음",
        {"format": "str", "layout": "str", "theme": "object", "content": "object", "name": "str (파일 이름)"},
        t_render_design),
    "render_poster": (
        "포스터 한 장을 PNG 로 렌더링(Chrome). size 기본 A3 = CSS 1240x1754 → 결과 2480x3508. "
        "html 은 <body> 안쪽 조각(.slide>.content 안에 들어감), css 는 스타일. "
        "그림은 <img src=\"inputs/파일.png\"> 처럼 inputs/ 경로를 그대로 쓰면 자동으로 들어감. "
        "background 는 전체 배경 그림 경로(선택). 결과에 레이아웃 자동 점검이 붙음",
        {"html": "str", "css": "str", "size": "str (선택, 기본 A3)", "background": "str (선택)",
         "name": "str (선택, 파일 이름)"}, t_render_poster),
    "read_file": ("파일 읽기. 스킬 폴더의 hooks.json/rubric.json, ~/.claude/instagram/voice.md 등",
                  {"path": "str"}, t_read_file),
    "list_files": ("폴더 목록 보기", {"path": "str (선택, 기본 이번 실행 폴더)"}, t_list_files),
    "write_file": ("파일 저장. 상대경로는 이번 실행 폴더, ~/.claude/instagram/ 는 data/ 로 저장",
                   {"path": "str", "content": "str", "append": "bool (선택)"}, t_write_file),
    "humanize": ("humanize.py 실행: 보이지 않는 문자·em dash·상투어 제거. 결과 JSON {text, report}",
                 {"text": "str"}, t_humanize),
    "detect": ("detect.py 실행: 5개 항목으로 사람다움 점수. compare_text 를 주면 전후 비교",
               {"text": "str", "compare_text": "str (선택)"}, t_detect),
    "caption_lint": ("caption.py 실행: 피드 125자 미리보기 + 캡션 검사",
                     {"caption": "str", "keywords": "str, 쉼표 구분 (선택)"}, t_caption_lint),
    "hookscore": ("hookscore.py 실행: 훅 후보들을 점수로 순위", {"hooks": "list[str]"}, t_hookscore),
    "beats": ("beats.py 실행: 대본 타이밍 비트시트",
              {"script": "str (한 줄에 한 비트)", "target": "초 (선택)", "wpm": "말 속도 (선택)"}, t_beats),
    "swipe": ("swipe.py 실행: 수집한 릴스 TSV 를 계정 중앙값 대비 배수로 순위, data/swipe.md 저장",
              {"tsv": "str (헤더: account followers median views hook)", "save_to_data": "bool (선택)"}, t_swipe),
    "fetch_url": ("공개 웹페이지 텍스트 가져오기(로그인 필요한 곳은 안 됨)", {"url": "str"}, t_fetch_url),
    "render_slides": (
        "슬라이드 HTML 을 1080x1350 PNG 로 렌더링(Chrome). 각 slide 의 html 은 <body> 안쪽 조각이며 "
        ".slide>.content 안에 들어감. css 는 전 슬라이드 공통. background 는 사용자가 inputs/ 에 넣은 그림 "
        "또는 make_background 결과 경로(선택). 배경 위 글자가 잘 읽히도록 어두운/밝은 반투명 막을 깔 것",
        {"slides": "list[{html: str, background: str(선택, inputs/그림.png 또는 make_background 결과)}]", "css": "str"}, t_render_slides),
    "make_background": ("배경 장면 그림 생성(기본: 캔바, 실패 시 무료 그림). 캐릭터·사람·글자 없는 배경만 — 마스코트는 자세 라이브러리로 얹는다. 한 실행에 1~3장, 장면 묘사는 영어로 구체적으로(화풍·색·장소·구도)",
                        {"prompt": "str (영어 권장)", "filename": "str", "format": "str (poster/card/story/square, 선택)"}, t_make_background),
}

COMMON = ["read_file", "list_files", "write_file", "humanize", "detect"]
SKILL_TOOLS = {
    "ig-reel": COMMON + ["hookscore", "beats"],
    "ig-viral": COMMON + ["fetch_url", "swipe", "hookscore"],
    "ig-caption": COMMON + ["caption_lint"],
    "ig-carousel": COMMON + ["caption_lint", "render_slides", "make_background"],
    "ig-story": COMMON,
    "ig-profile": COMMON,
    "ig-plan": COMMON,
    "ig-human": COMMON,
    "ig-comment": COMMON,
    "ig-reply": COMMON,
    "ig-dm": COMMON,
    "ig-repurpose": COMMON + ["hookscore", "beats", "caption_lint"],
    "ig-audit": COMMON + ["hookscore"],
    "poster": ["read_file", "list_files", "write_file", "render_poster", "make_background"],
    "research": ["web_search", "page_meta", "write_file"],
    "designer": ["read_file", "list_files", "write_file", "render_design", "make_background", "make_art", "make_icons", "make_pose"],
}


def describe(skill: str, only: list[str] | None = None) -> str:
    lines = []
    for name in (only or SKILL_TOOLS[skill]):
        desc, params, _ = TOOLS[name]
        ps = ", ".join(f"{k}: {v}" for k, v in params.items())
        lines.append(f"- {name}({ps}) — {desc}")
    return "\n".join(lines)


def execute(ctx: Context, name: str, args: dict) -> tuple[bool, str]:
    """도구 요청을 해석해 실행한다. (성공여부, 결과문자열)"""
    allowed = ctx.allowed or SKILL_TOOLS.get(ctx.skill, [])
    if name not in allowed:
        return False, f"'{name}' 은(는) {ctx.skill} 에이전트가 쓸 수 없는 도구입니다. 허용: {allowed}"
    _, params, fn = TOOLS[name]
    if not isinstance(args, dict):
        return False, "args 는 JSON 객체여야 합니다."
    unknown = set(args) - set(params)
    if unknown:
        return False, f"모르는 인자: {sorted(unknown)}. 가능한 인자: {list(params)}"
    try:
        result = fn(ctx, **args)
    except TypeError as e:
        return False, f"인자 오류: {e}"
    except ToolError as e:
        return False, str(e)
    except Exception as e:  # 도구 실패도 에이전트가 보고 대처하도록 돌려준다
        return False, f"{type(e).__name__}: {e}"
    if not isinstance(result, str):
        result = json.dumps(result, ensure_ascii=False)
    if len(result) > MAX_RESULT_CHARS:
        result = result[:MAX_RESULT_CHARS] + f"\n...(잘림, 전체 {len(result)}자)"
    return True, result
