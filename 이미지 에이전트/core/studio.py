"""디자인 스튜디오 흐름 (코드가 단계·순서·종료를 정한다)

  1) research 에이전트  : 인터넷에서 레퍼런스 조사
  2) designer 에이전트  : 기본 양식으로 서로 다른 추천안 3개 렌더링
  3) 코드              : 추천 보드(board.html) 만들고 열기 → 사용자가 고를 때까지 멈춤
  4) pick              : 고른 안 + 추가 요청으로 designer 가 최종본 제작
  (--auto 면 3에서 멈추지 않고 1안으로 4까지)
"""
import html
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

import time
from concurrent.futures import ThreadPoolExecutor

from . import config, design, llm, render, research as web
from .loop import Agent, log

FORMAT_NAMES = {"poster": "포스터 (A3)", "card": "카드뉴스 (1080×1350)", "story": "스토리 (1080×1920)", "square": "정사각 (1080×1080)"}


def extract_json(text: str):
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", t, re.S)
    if m:
        t = m.group(1)
    s, e = t.find("{"), t.rfind("}")
    if s < 0 or e <= s:
        return None
    try:
        return json.loads(t[s:e + 1], strict=False)
    except json.JSONDecodeError:
        return None


def _open(path: Path) -> None:
    if config.get("NO_OPEN"):   # 시험 실행 등에서 창을 띄우지 않을 때
        return
    try:
        os.startfile(str(path))  # Windows: 기본 브라우저·뷰어로 열기
    except Exception:
        pass


def _mascot_list() -> str:
    imgs = render.list_input_images()
    return "\n".join(f"- {p}" for p in imgs) if imgs else "(없음)"


# ------------------------------------------------------------------ 1·2단계
BRAND_HINTS = {"daesatu": ("대사투", "대구 사투리 페스티벌")}


def _poster_rules() -> str:
    from .concepts import catalog_text
    return ("\n\n[홍보 포스터 규칙 — 한눈에 보는 그림 한 장, 카드뉴스와 다르다]\n"
            "- 레퍼런스(inputs/references/target_*.webp, 팀이 만든 대사투 밤하늘 키비주얼)는 '이런 디자인도 있다'는 참고일 뿐 따라 할 틀이 아니다. "
            "세 안 중 많아야 한 안만 그 결(keyvisual·keyvisual_top + 밤하늘 애니)을 쓰고, 나머지는 전혀 다른 방향으로 간다.\n"
            "- 세 안은 구도·그림체·색·컨셉·캐릭터 연출이 모두 달라야 한다. composition 은 keyvisual / keyvisual_top / sky_sign / giant_object / "
            "diagonal / stage / side_column / window 중에서, style 은 anime_night / anime_sunset / storybook_pastel / clay3d / flat_vector / "
            "paper_cut / risograph / watercolor / retro_comic / night_neon 또는 새 영어 설명으로 — 세 안이 서로 겹치지 않게. "
            "밤하늘만 반복하지 말고 낮·노을·실내·추상 그래픽 등 시간과 분위기도 바꾼다.\n"
            "- 공통: 포스터는 한눈에 — 행사 이름이 가장 크고, 정보는 날짜·장소 위주로 짧게. 프로그램 목록·해시태그 같은 긴 설명은 카드뉴스 몫. "
            "캐릭터는 우리 원본 PNG 를 코드가 얹는다.\n"
            "- keyvisual 계열을 쓰는 안만: content.art.dialect_art = {\"text\": 대키미 사투리 한마디(2~6글자, J 사전 자동 사용 단어), \"ids\": [J ID]} 를 넣으면 "
            "가운데 하늘색 빛 말풍선 안에 들어가고, art.bubble_reply 에 외지몽 표준어 반응(선택)은 초록 말풍선에 들어간다.\n"
            "- 제목: 브랜드 팩에 기본 로고(logo)가 있으면(대사투: '대사투! FESTIVAL' 로고) 제목 자리에 그 로고가 자동으로 들어간다 — "
            "content.title 은 행사 이름 그대로 두고 title_img 는 넣지 않는다. 로고가 잘 보이게 제목 자리 배경은 차분하게.\n"
            "- make_art: title 에 행사 이름(로고가 있으면 AI 제목 레터링은 건너뜀), title_look 은 안의 그림체에 맞게(안마다 다르게), cast_mode 도 안마다 다르게.\n"
            "- 안마다 컨셉(장면·시간·분위기)을 다르게: content.art.concept 에 id 또는 새 컨셉 이름. 아래 목록은 예시일 뿐 새로 지어내도 된다.\n"
            "[컨셉 예시]\n" + catalog_text())


def detect_brand(request: str) -> str | None:
    for key, words in BRAND_HINTS.items():
        if any(w in request for w in words):
            return key
    return None


REF_JSON = config.ROOT / "design" / "references.json"


def pinned_refs() -> list[dict]:
    """design/references.json 의 사용자 고정 레퍼런스 (이미지는 inputs/references/, 보드에서만 보여 줌)."""
    if not REF_JSON.exists():
        return []
    data = json.loads(REF_JSON.read_text(encoding="utf-8"))
    out = []
    for r in data.get("refs") or []:
        out.append({"title": f"[고정] {r['title']}", "url": "", "image": "", "local": r["file"], "site": "사용자 지정",
                    "why": " / ".join(r.get("learn") or []), "tags": r.get("learn") or [], "pinned": True})
    return out


def reference_brief() -> str:
    """디자이너에게 주는 고정 레퍼런스 분석 (그림이 아니라 글로)."""
    if not REF_JSON.exists():
        return ""
    data = json.loads(REF_JSON.read_text(encoding="utf-8"))
    lines = ["[고정 레퍼런스에서 배울 원칙 — 그림·구도·문구는 옮기지 않는다]"]
    lines += [f"- {x}" for x in data.get("principles") or []]
    for r in data.get("refs") or []:
        lines.append(f"· {r['title']}: 배치={r['layout']} / 제목 글자={r.get('lettering', '')} / "
                     f"캐릭터={r['characters']} / 정보={r['info']} / 색={r['palette']}")
    return "\n".join(lines)


def context_block(brand: str | None) -> str:
    """디자이너에게 주는 재료: 자세 라이브러리, 사투리 단어, 브랜드 팩, inputs 그림."""
    from . import dialect, library
    parts = [f"[자세 라이브러리 — mascots[].pose 에 id 를 쓴다]\n{library.catalog_text()}",
             f"[사투리 자동 사용 단어 — ID 를 bubble_ids / notes[].ids 에 적는다]\n{dialect.catalog_text(140)}",
             f"[inputs 그림 (장면·배경용)]\n{_mascot_list()}",
             reference_brief() if config.USE_REFERENCES else ""]
    if brand:
        b = design.load_brand(brand)
        parts.insert(0, "[브랜드 팩 — 고정값은 코드가 덮어씀]\n" + json.dumps(b, ensure_ascii=False, indent=1))
    return "\n\n".join(parts)


def start(request: str, fmt: str, auto: bool = False, brand: str | None = None, copy: str | None = None) -> Path:
    if fmt not in FORMAT_NAMES:
        raise SystemExit(f"형식은 {list(FORMAT_NAMES)} 중 하나예요.")
    brand = brand or detect_brand(request)
    root = config.OUTPUTS_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_design_{fmt}"
    root.mkdir(parents=True, exist_ok=True)
    log("studio", f"시작 → {root}" + (f" (브랜드 팩: {brand})" if brand else ""))

    # 1) 레퍼런스 조사 (검색어 → 검색·페이지 정보 수집 → 고르기)
    if config.USE_REFERENCES:
        research = collect_references(request, fmt, root / "1_research")
        refs = pinned_refs() + (research.get("references") or [])   # 사용자 고정 레퍼런스를 맨 앞에
    else:   # 레퍼런스 끔 (기본) — 조사 없이 바로 시안
        research, refs = {"references": [], "insights": []}, []
    research["references"] = refs
    for i, ref in enumerate(refs):
        ref["id"] = i
    (root / "references.json").write_text(json.dumps(research, ensure_ascii=False, indent=1), encoding="utf-8")
    log("studio", f"레퍼런스 {len(refs)}개")

    # 2) 추천안 3개
    ref_text = "\n".join(f"[{r['id']}] {r.get('title', '')} ({r.get('site', '')}) — {r.get('why', '')}" for r in refs)
    copy_block = f"\n\n[장별 문구 — 카드뉴스 표지는 1번 장 문구를 쓴다]\n{copy}" if copy else ""
    POSTER_RULES = _poster_rules() if fmt == "poster" else ""
    base = (f"[형식] format = {fmt}\n[요청]\n{request}{copy_block}\n\n"
            f"[레퍼런스 경향]\n" + "\n".join(f"- {x}" for x in research.get("insights") or []) +
            f"\n\n[레퍼런스 목록 (ref_ids 에 번호를 쓴다)]\n{ref_text or '(없음)'}"
            + (POSTER_RULES if fmt == "poster" and config.GEMINI_API_KEY else "")
            + ("\n\n[이번 시안 규칙] layout \"art\" 로 만든다. make_art 를 한 번 불러 "
               "composition·style·object(빈 간판 종류)·scene 을 정한다(앞 안과 같은 구도·같은 그림체 금지, make_art 에 cast_mode 를 넘김). "
               "title 에 행사 이름을 넘겨 AI 제목 레터링도 받고, chips(프로그램)가 있으면 icons 에 프로그램마다 구체적인 그림 설명(영어)을 "
               "넘겨 그림체에 맞는 AI 아이콘을 받아 content.art.icons 에 넣는다. 글자 받침(holders)도 받아 content.art.holders 에 넣는다. content.art.style 에 make_art 의 style 값을 적는다. "
               "캐릭터는 art.cast 로 원본 자세 라이브러리를 구도 자리에 얹는다(pose 에는 자세 라이브러리의 id 를 그대로 쓴다). "
               "troupe 는 두 캐릭터를 서로 다른 자세로 4~5명(같은 캐릭터 다른 자세 허용), 큰 자리에 주인공·작은 자리에 반응하는 자세. "
               "말풍선은 2개까지."
               if config.GEMINI_API_KEY and fmt != "poster" else "")
            + f"\n\n{context_block(brand)}")
    # 시안 3개를 따로 만든다 — 각자 자기 기록만 다시 읽어서 토큰이 적고, 앞 안 요약을 받아 겹치지 않게 한다
    modes = ([("duo", "두 캐릭터", ""), ("duo", "대키미", ""), ("solo", "외지몽", "")] if fmt == "poster"
             else [("solo", "외지몽", "motif"), ("duo", "대키미", "sculpture"), ("troupe", "두 캐릭터", "sculpture")])
    designers: dict = {}
    proposals = []
    for i in (1, 2, 3):
        d = Agent("designer", root / "2_proposals")
        d.ctx.brand = brand
        d.ctx.image_stage = "draft"   # 시안 그림은 나노 바나나 2 Lite 저해상도 (고화질은 최종본에만)
        d.ctx.max_images = 5          # 아트 판 + 제목 레터링 + 아이콘 + 글자 받침 + 여유 1
        designers[i] = d
        done = "\n".join(
            f"- {q.get('id')}안 '{q.get('name', '')}': layout={q.get('layout')}, "
            f"art={json.dumps({k: ((q.get('content') or {}).get('art') or {}).get(k) for k in ('concept', 'composition', 'style', 'cast_mode', 'dialect_art')}, ensure_ascii=False)}, "
            f"자세={[c.get('pose') for c in (((q.get('content') or {}).get('art') or {}).get('cast') or []) if isinstance(c, dict)]}"
            for q in proposals) or "(아직 없음)"
        mode, hero, da_mode = modes[i - 1]
        r = d.run(f"[모드] proposals — 이번에는 {i}안 하나만 만든다 (render_design name = proposal_{i}).\n"
                  f"final 은 {{\"proposals\": [ {{\"id\": {i}, ...}} ]}} 처럼 이 안 하나만 담는다.\n"
                  + (f"[이 안의 연출] cast_mode = {mode}, 주인공 = {hero}"
                     + ".\n" if config.GEMINI_API_KEY else "")
                  + f"[이미 만든 안 — 구도·그림체·연출·자세 id 를 겹치지 않게]\n{done}\n\n" + base)
        got = [x for x in ((extract_json(r["final"]) or {}).get("proposals") or []) if isinstance(x, dict)][:1]
        for x in got:
            x["id"] = i
            proposals.append(x)
        log("studio", f"{i}안 " + ("완료" if got else "실패"))
    if not proposals:
        log("studio", "추천안을 받지 못했어요. 2_proposals/transcript.jsonl 을 확인하세요.")
        return root

    # 정보 글자(머리말·메시지·날짜·시간·장소)도 그림체 레터링으로 (시안 단계 모델, 틀리면 받침+코드 글자).
    # 디자이너가 고쳐 다시 내면 art 가 새로 오므로 렌더 전마다 채운다 (같은 글은 캐시로 재사용).
    letter_cache: dict = {}

    def add_letters(props):
        if not config.GEMINI_API_KEY:
            return
        from . import artplate
        for p in props:
            if p.get("layout") == "art" and isinstance(p.get("content"), dict):
                for d in artplate.make_letters(root / "2_proposals", p["content"], p.get("theme") or {}, "draft",
                                               f"proposal_{p.get('id', 0)}_letter", cache=letter_cache):
                    log("studio", f"{p.get('id')}안 {d}")

    # 코드 점검 + AI 눈 검수 → 문제가 있으면 디자이너에게 되돌려 고치게 한다 (최대 2번)
    (root / "board").mkdir(exist_ok=True)
    for round_ in range(3):
        add_letters(proposals)
        _copy_backgrounds(root / "2_proposals", root)   # 시안 그림은 2_proposals 에 저장됨 → 보드 렌더 위치로
        render_proposals(root, proposals, fmt, brand, review_it=True, brief=request[:300])
        def blocked(p):  # 사용 불가 사투리 (반려 단어, 외지몽 사투리 등)
            return [f"'{d['text']}' — {'; '.join(d['notes'])}" for d in p.get("dialect") or [] if d["status"] == "block"]
        bad = [p for p in proposals
               if p.get("issues") or blocked(p) or (p.get("review", {}).get("passed") is False)]
        if not bad or round_ == 2:
            break
        log("studio", f"검수에서 {len(bad)}안 미달 → 디자이너에게 수정 요청 ({round_ + 1}/2)")
        fb = "\n".join(
            f"- {p['id']}안: " + ("; ".join(p.get("issues") or []) or "코드 점검 통과")
            + ((" | 사투리 사용 불가: " + " / ".join(blocked(p))) if blocked(p) else "")
            + (" | 눈 검수: " + review_summary(p)) for p in bad)
        for p in bad:   # 미달인 안만, 그 안을 만든 디자이너에게 되돌린다 (자기 기록만 다시 읽음)
            d = designers.get(p.get("id"))
            if not d:
                continue
            d.ctx.renders.clear()
            mine = "\n".join(x for x in fb.splitlines() if x.startswith(f"- {p['id']}안"))
            rr = d.run(
                f"[검수 결과] 아래 지적을 반영해서 {p['id']}안을 고쳐 proposals JSON(이 안 하나)을 다시 final 로 내라. "
                "캐릭터 연출 점수가 낮으면 pose·role·flip·tilt 를 바꾸고, "
                "템플릿 티가 나면 chips_style·hand·notes 로 리듬을 준다.\n" + mine)
            fixed = [x for x in ((extract_json(rr["final"]) or {}).get("proposals") or []) if isinstance(x, dict)][:1]
            if fixed:
                fixed[0]["id"] = p["id"]
                proposals = [fixed[0] if q.get("id") == p["id"] else q for q in proposals]
    state = {"request": request, "format": fmt, "brand": brand, "copy": copy,
             "proposals": proposals, "research": research}
    (root / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    board = write_board(root, state)
    log("studio", f"추천 보드 → {board}")

    if auto:
        log("studio", "--auto: 점수가 가장 높은 안으로 최종 제작")
        best = max(proposals, key=lambda p: (not p.get("issues"), p.get("review", {}).get("avg", 0)))
        finish(root, best["id"], "")
    else:
        _open(board)
    return root


def review_summary(p: dict) -> str:
    from . import review
    return review.summary(p.get("review") or {"skipped": "검수 안 함"})


def render_proposals(root: Path, proposals: list, fmt: str, brand: str | None = None,
                     review_it: bool = False, brief: str = "") -> None:
    from . import review
    for i, p in enumerate(proposals, 1):
        p["id"] = i
        p.setdefault("format", fmt)
        try:
            png, issues = design.render_design(root, p["format"], p["layout"], p.get("theme"), p.get("content"),
                                               f"proposal_{i}", brand=brand)
            p["png"], p["issues"] = png, issues
            p["dialect"] = design.dialect_report(p.get("content") or {})
            design.thumbnail(root / png, root / "board" / f"proposal_{i}.jpg", 900)
            if review_it and not issues:
                p["review"] = review.review(root / png, f"{p.get('name', '')}: {p.get('oneliner', '')}\n{brief}",
                                            kind="poster" if fmt == "poster" else "")
                log("studio", f"{i}안 눈 검수: {review.summary(p['review'])[:90]}")
        except Exception as e:  # 한 안이 깨져도 나머지는 보여 준다
            p["png"], p["issues"] = "", [f"렌더링 실패: {e}"]


def _ask_json(backend, system: str, prompt: str):
    for _ in range(2):
        try:
            obj = extract_json(backend.complete(system, [{"role": "user", "content": prompt}]))
            if obj:
                return obj
        except llm.LLMError as e:
            log("research", f"LLM 오류: {e}")
    return None


def collect_references(request: str, fmt: str, out_dir: Path) -> dict:
    """레퍼런스 조사: ① LLM 이 검색어를 만들고 ② 코드가 검색·페이지 정보를 모으고 ③ LLM 이 고른다."""
    out_dir.mkdir(parents=True, exist_ok=True)
    backend = llm.make_backend()
    sysmsg = "너는 디자인 레퍼런스 리서처다. 요청한 JSON 객체 하나만 출력한다."
    q = _ask_json(backend, sysmsg,
                  f"[만들 것] {FORMAT_NAMES[fmt]}\n[요청]\n{request}\n\n"
                  "이 콘셉트의 디자인 레퍼런스를 찾을 웹 검색어 6개를 만들어라. 한국어 4개 + 영어 2개. "
                  "형식·주제·분위기·캐릭터 활용을 섞고, 템플릿 판매 사이트만 나오지 않게 구체적으로. "
                  '형식: {"queries": ["...", "..."]}') or {}
    queries = [x for x in (q.get("queries") or []) if isinstance(x, str)][:6] or [
        f"{FORMAT_NAMES[fmt].split()[0]} 디자인 레퍼런스", "축제 포스터 캐릭터 디자인", "festival poster design mascot"]
    log("research", "검색어: " + " / ".join(queries))

    cands, seen = [], set()
    for qq in queries:
        try:
            for r in web.web_search(qq, 8):
                key = r["url"].split("#")[0].rstrip("/")
                if key not in seen:
                    seen.add(key)
                    cands.append(r)
        except Exception as e:
            log("research", f"검색 실패({qq}): {e}")
        time.sleep(1.2)  # 무료 검색이라 천천히
    log("research", f"후보 {len(cands)}개, 페이지 정보 읽는 중")

    def meta(r):
        try:
            m = web.page_meta(r["url"])
            return {**r, **{k: v for k, v in m.items() if v}}
        except Exception:
            return {**r, "site": re.sub(r"^https?://([^/]+).*", r"\1", r["url"]), "image": ""}
    with ThreadPoolExecutor(max_workers=8) as ex:
        cands = list(ex.map(meta, cands[:36]))
    cands.sort(key=lambda r: (not r.get("image"),))   # 대표 이미지 있는 것 먼저
    (out_dir / "candidates.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")

    listing = "\n".join(
        f"[{i}] {c.get('title', '')[:70]} | {c.get('site', '')} | 이미지:{'O' if c.get('image') else 'X'} | "
        f"{(c.get('description') or c.get('snippet') or '')[:140]}" for i, c in enumerate(cands))
    pick = _ask_json(backend, sysmsg,
                     f"[만들 것] {FORMAT_NAMES[fmt]}\n[요청]\n{request}\n\n[검색으로 모은 후보]\n{listing}\n\n"
                     "이 중 디자인 참고로 가장 쓸모 있는 것을 6~9개 골라라. 같은 사이트는 최대 3개, 이미지 O 우선, "
                     "로그인 전용·무관한 광고·단순 템플릿 목록은 빼라. 후보에 없는 사실은 지어내지 마라.\n"
                     '형식: {"insights": ["공통 경향 3~5줄"], "picks": [{"idx": 0, "why": "배울 점 한 줄", "tags": ["색감"]}]}') or {}
    refs = []
    for p in pick.get("picks") or []:
        try:
            c = cands[int(p["idx"])]
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        refs.append({"title": c.get("title", ""), "url": c.get("url", ""), "image": c.get("image", ""),
                     "site": c.get("site", ""), "why": p.get("why", ""), "tags": p.get("tags") or []})
    if not refs:  # LLM 이 못 고르면 이미지 있는 앞쪽 후보로
        refs = [{"title": c.get("title", ""), "url": c["url"], "image": c.get("image", ""), "site": c.get("site", ""),
                 "why": (c.get("description") or c.get("snippet") or "")[:80], "tags": []} for c in cands[:6]]
    result = {"insights": pick.get("insights") or [], "references": refs[:9], "queries": queries}
    (out_dir / "research.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


# ------------------------------------------------------------------ 3단계: 추천 보드
def _swatches(theme: dict) -> str:
    pal = design.normalize_theme(theme or {})["palette"]
    return "".join(f"<span class='sw' style='background:{v}' title='{k} {v}'></span>" for k, v in pal.items())


def _img(path: Path, width: int = 0) -> str:
    """보드에 그림을 직접 넣는다(data URI) — 어떤 뷰어에서 열어도 보이게."""
    if not path.exists():
        return ""
    if width:
        tmp = path.with_suffix(".board.jpg")
        design.thumbnail(path, tmp, width)
        path = tmp
    return render._data_uri(path)


def _review_html(p: dict) -> str:
    from . import review
    r = p.get("review")
    if not r:
        return ""
    if r.get("skipped"):
        return f"<p class='muted2'>AI 눈 검수: {html.escape(r['skipped'])}</p>"
    names = {k: n for k, n, _ in review.RUBRIC}
    bars = "".join(f"<div class='rb'><span>{names[k]}</span><i style='width:{v * 20}%'></i><b>{v}</b></div>" for k, v in r["scores"].items())
    fixes = "".join(f"<li>{html.escape(x)}</li>" for x in r.get("fixes") or [])
    return (f"<div class='rev {'pass' if r['passed'] else 'fail'}'><div class='rh'>AI 아트디렉터 채점 · 평균 <b>{r['avg']}</b> "
            f"{'✓ 통과' if r['passed'] else '△ 미달'}</div>{bars}"
            + (f"<p class='best'>👍 {html.escape(r.get('best', ''))}</p>" if r.get('best') else "")
            + (f"<ul class='fx'>{fixes}</ul>" if fixes else "") + "</div>")


def _dialect_html(p: dict) -> str:
    rows = []
    for d in p.get("dialect") or []:
        flag = {"ok": "✓", "review": "⚠️ 사람 확인 필요", "block": "⛔ 사용 불가"}[d["status"]]
        note = "; ".join(x for x in d["notes"] if "ID 가 없음" not in x)
        rows.append(f"<li class='d-{d['status']}'><b>{html.escape(d['text'])}</b> <small>({d['where']})</small> — {flag}"
                    + (f" <small>{html.escape(note)}</small>" if note else "") + "</li>")
    return f"<div class='dia'><div class='rh'>사투리 점검 (J파트 사전)</div><ul>{''.join(rows)}</ul></div>" if rows else ""


def write_board(root: Path, state: dict, final: list[str] | None = None) -> Path:
    refs = (state.get("research") or {}).get("references") or []
    insights = (state.get("research") or {}).get("insights") or []
    e = html.escape
    cards = []
    for p in state["proposals"]:
        t = design.normalize_theme(p.get("theme") or {})
        used = [r for r in refs if r.get("id") in (p.get("ref_ids") or [])]
        issues = p.get("issues") or []
        cards.append(f"""
<article class="card">
  <div class="shot"><span class="no">{p['id']}</span><img src="{_img(root / 'board' / f"proposal_{p['id']}.jpg")}" alt="{e(str(p.get('name', '')))}"></div>
  <div class="meta">
    <h2>{p['id']}안 · {e(str(p.get('name', '')))}</h2>
    <p class="one">{e(str(p.get('oneliner', '')))}</p>
    <div class="sws">{_swatches(p.get('theme'))}</div>
    <div class="tags"><span>{e(p.get('layout', ''))}</span><span>제목 {e(t['title_style'])}</span><span>배경 {e(t['bg_style'])}</span><span>질감 {e(t['texture'])}</span>{''.join(f'<span>{e(d)}</span>' for d in t['deco'])}</div>
    <p class="why">{e(str(p.get('why', '')))}</p>
    {'<p class="refs">참고: ' + ' · '.join(f'<a href="{e(r.get("url", ""))}" target="_blank">[{r["id"]}] {e(r.get("site", ""))}</a>' for r in used) + '</p>' if used else ''}
    {'<p class="warn">점검 경고: ' + e('; '.join(issues)) + '</p>' if issues else '<p class="ok">✓ 레이아웃 점검 통과</p>'}
    {_review_html(p)}
    {_dialect_html(p)}
    <div class="cmd"><code>python agent.py pick "{e(root.name)}" {p['id']}</code></div>
  </div>
</article>""")
    ref_cards = "".join(f"""
<a class="ref" href="{e(r.get('url', ''))}" target="_blank" rel="noopener">
  <div class="thumb">{f'<img src="{_img(config.ROOT / r["local"], 420)}" alt="">' if r.get('local') and (config.ROOT / r["local"]).exists() else (f'<img src="{e(r["image"])}" alt="" loading="lazy" referrerpolicy="no-referrer">' if r.get('image') else '<span>미리보기 없음</span>')}</div>
  <div class="rt"><b>[{r['id']}] {e(str(r.get('title', ''))[:60])}</b><small>{e(r.get('site', ''))}</small><p>{e(str(r.get('why', '')))}</p></div>
</a>""" for r in refs)
    final_html = ""
    if final:
        final_html = "<section><h3>최종본</h3><div class='finals'>" + "".join(
            f"<a href='{e(f)}' target='_blank'><img src='{_img(root / f, 900)}'></a>" for f in final) + "</div></section>"
    doc = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>추천 보드 · {e(state['request'][:30])}</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;font:15px/1.6 'Pretendard','Noto Sans KR','Malgun Gothic',sans-serif;background:#f4f2ee;color:#1b1d21}}
header{{background:#14161b;color:#fff;padding:36px 48px 30px}} header small{{color:#ff8fa3;font-weight:800;letter-spacing:.12em}}
header h1{{margin:6px 0 8px;font-size:30px}} header p{{margin:0;color:#c9ccd3;max-width:900px;white-space:pre-wrap}}
details{{margin-top:10px;color:#c9ccd3}} summary{{cursor:pointer;font-size:13px}} pre{{white-space:pre-wrap;font:13px/1.6 inherit;background:#1f232b;border-radius:10px;padding:12px 14px;max-width:900px}}
main{{padding:28px 48px 60px;max-width:1500px;margin:0 auto}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}}
.card{{background:#fff;border-radius:18px;overflow:hidden;box-shadow:0 6px 24px rgba(0,0,0,.08);display:flex;flex-direction:column}}
.shot{{position:relative;background:#e9e6df;padding:18px;display:flex;justify-content:center}}
.shot img{{width:100%;border-radius:8px;box-shadow:0 10px 30px rgba(0,0,0,.18)}}
.no{{position:absolute;left:14px;top:12px;width:44px;height:44px;border-radius:50%;background:#14161b;color:#fff;display:grid;place-items:center;font-weight:900;font-size:22px;z-index:2}}
.meta{{padding:18px 20px 20px;display:flex;flex-direction:column;gap:8px}} .meta h2{{margin:0;font-size:20px}}
.one{{margin:0;font-weight:700}} .why{{margin:0;color:#4b5263;font-size:14px}}
.sws{{display:flex;gap:6px}} .sw{{width:26px;height:26px;border-radius:7px;border:1px solid rgba(0,0,0,.12)}}
.tags{{display:flex;flex-wrap:wrap;gap:6px}} .tags span{{font-size:12px;background:#f0eee9;border-radius:99px;padding:2px 9px;color:#4b5263}}
.refs{{margin:0;font-size:13px}} .refs a{{color:#2f6fd6;text-decoration:none;margin-right:4px}}
.warn{{margin:0;font-size:12.5px;color:#b45309;background:#fff7ed;border-radius:8px;padding:6px 9px}} .ok{{margin:0;font-size:13px;color:#15803d}}
.rev{{border-radius:10px;padding:10px 12px;background:#f6f7fb;font-size:13px}} .rev.pass{{background:#effaf3}} .rev.fail{{background:#fff7ed}}
.rh{{font-weight:800;margin-bottom:6px}} .rb{{display:grid;grid-template-columns:92px 1fr 18px;align-items:center;gap:8px;margin:3px 0}}
.rb i{{display:block;height:8px;border-radius:9px;background:linear-gradient(90deg,#ff8fa3,#ffd23f,#35c04a)}} .rb span{{color:#4b5263}}
.best{{margin:6px 0 0}} .fx{{margin:6px 0 0;padding-left:18px;color:#4b5263}} .muted2{{margin:0;font-size:12.5px;color:#8a8f99}}
.dia{{font-size:13px;background:#f6f7fb;border-radius:10px;padding:10px 12px}} .dia ul{{margin:0;padding-left:16px}} .d-review{{color:#b45309}} .d-block{{color:#b91c1c}}
.cmd code{{display:block;background:#14161b;color:#e8eaee;border-radius:8px;padding:9px 12px;font:13px Consolas,monospace;user-select:all}}
section{{margin-top:38px}} h3{{font-size:20px;margin:0 0 12px}}
.ins{{background:#fff;border-radius:14px;padding:14px 20px;margin:0}} .ins li{{margin:3px 0}}
.refs-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}}
.ref{{background:#fff;border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 3px 12px rgba(0,0,0,.06)}}
.thumb{{aspect-ratio:16/10;background:#e9e6df;display:grid;place-items:center;overflow:hidden}} .thumb img{{width:100%;height:100%;object-fit:cover}} .thumb span{{color:#8a8f99;font-size:13px}}
.rt{{padding:10px 12px}} .rt small{{display:block;color:#8a8f99}} .rt p{{margin:4px 0 0;font-size:13px;color:#4b5263}}
.how{{background:#fff;border-radius:14px;padding:16px 20px}} .how code{{background:#f0eee9;border-radius:6px;padding:2px 6px}}
.finals{{display:flex;gap:16px;flex-wrap:wrap}} .finals img{{width:360px;border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.15)}}
@media (max-width:1100px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body>
<header><small>IMAGE AGENT · 추천 보드</small><h1>{FORMAT_NAMES.get(state['format'], state['format'])} 추천안 3개</h1><p>{e(state['request'].strip().splitlines()[0][:120])}</p>
<details><summary>요청 전문 보기</summary><pre>{e(state['request'])}</pre></details></header>
<main>
<div class="grid">{''.join(cards)}</div>
{final_html}
<section><h3>고르는 법</h3><div class="how">
<p>마음에 드는 안의 번호로 아래처럼 실행하면 최종본을 만들어요. 고칠 점이 있으면 따옴표 안에 덧붙이세요.</p>
<p><code>python agent.py pick "{e(root.name)}" 2</code> &nbsp; <code>python agent.py pick "{e(root.name)}" 2 "색은 1안처럼, 말풍선 빼기"</code></p>
<p>미리보기는 축소본이에요. 원본 크기 시안은 <code>design/proposal_번호.png</code> 에 있어요.</p></div></section>
<section><h3>레퍼런스에서 본 경향</h3><ul class="ins">{''.join(f'<li>{e(str(x))}</li>' for x in insights) or '<li>(없음)</li>'}</ul></section>
<section><h3>레퍼런스 {len(refs)}개 <small style="font-weight:400;color:#8a8f99">— 방향 참고용 링크예요. 디자인·이미지를 가져오지 않았어요.</small></h3>
<div class="refs-grid">{ref_cards or '<p>찾지 못했어요.</p>'}</div></section>
</main></body></html>"""
    path = root / "board.html"
    path.write_text(doc, encoding="utf-8")
    return path


# ------------------------------------------------------------------ 4단계: 최종 제작
def contact_sheet(root: Path, pngs: list[str], out: Path, cols: int = 4) -> Path:
    from PIL import Image
    ims = [Image.open(root / p).convert("RGB") for p in pngs]
    w = 420
    ims = [im.resize((w, int(im.height * w / im.width))) for im in ims]
    h = max(im.height for im in ims)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + 16), rows * (h + 16)), "white")
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * (w + 16), (i // cols) * (h + 16)))
    sheet.save(out, quality=88)
    return out


def find_run(name: str) -> Path:
    if name in ("latest", "last", "최근"):
        runs = sorted(p for p in config.OUTPUTS_DIR.glob("*_design_*") if (p / "state.json").exists())
        if not runs:
            raise SystemExit("추천 보드를 만든 기록이 없어요.")
        return runs[-1]
    p = Path(name)
    if not p.is_absolute():
        p = config.OUTPUTS_DIR / name
    if not (p / "state.json").exists():
        raise SystemExit(f"추천 보드 폴더를 찾지 못했어요: {p}")
    return p


def _copy_backgrounds(src_dir: Path, dst_dir: Path) -> None:
    if (src_dir / "backgrounds").is_dir():
        shutil.copytree(src_dir / "backgrounds", dst_dir / "backgrounds", dirs_exist_ok=True)


def _upgrade_background(root: Path, run_dir: Path, content: dict, fmt: str) -> str:
    """고른 시안의 무료 배경을 같은 장면 설명으로 고화질 모델(나노 바나나 2 우선)에서 한 장 다시 그린다.
    성공하면 content["background"] 를 새 경로로 바꾸고 그 경로를, 아니면 "" 를 돌려준다."""
    bg = str(content.get("background") or "").replace("\\", "/")
    if not bg or bg.startswith("inputs/"):
        return ""
    src = next((c for c in (root / "2_proposals" / bg, run_dir / bg) if c.is_file()), None)
    meta = src.with_suffix(".json") if src else None
    if not meta or not meta.is_file():
        return ""
    info = json.loads(meta.read_text(encoding="utf-8"))
    if info.get("stage") == "final":
        return ""
    try:
        rel = render.make_background(run_dir, info["prompt"], Path(bg).stem + "_final.png",
                                     info.get("format") or fmt, stage="final").replace("\\", "/")
    except Exception as e:
        log("studio", f"고화질 배경을 못 만들어 시안 배경을 그대로 써요: {str(e)[:150]}")
        return ""
    used = json.loads((run_dir / rel).with_suffix(".json").read_text(encoding="utf-8")).get("provider")
    log("studio", f"최종본 배경을 고화질로 다시 그림 → {rel} ({render.IMAGE_NAMES.get(used, used)})")
    content["background"] = rel
    return rel


def finish(root: Path, choice: int, notes: str) -> list[str]:
    state = json.loads((root / "state.json").read_text(encoding="utf-8"))
    chosen = next((p for p in state["proposals"] if p.get("id") == choice), None)
    if not chosen:
        raise SystemExit(f"{choice}안이 없어요. 있는 안: {[p['id'] for p in state['proposals']]}")
    fmt = chosen.get("format", state["format"])
    run_dir = root / f"3_final_{choice}안"
    spec = json.loads(json.dumps({k: chosen[k] for k in ("name", "layout", "theme", "content") if k in chosen}))
    brand = state.get("brand")
    _copy_backgrounds(root / "2_proposals", run_dir)
    if spec.get("layout") == "art":
        from . import artplate
        done = artplate.upgrade(root, run_dir, spec.setdefault("content", {}), spec.get("theme") or {})
        for d in done:
            log("studio", f"최종 고화질: {d}")
        upgraded = spec["content"].get("background", "") if done else ""
    else:
        upgraded = _upgrade_background(root, run_dir, spec.get("content") or {}, fmt)
    agent = Agent("designer", run_dir)
    agent.ctx.brand = brand
    agent.ctx.max_images = (0 if upgraded else 1) + (1 if fmt == "card" else 0)   # 고화질 배경 한 장 + 카드뉴스 아이콘 세트 한 장
    bg_rule = (f"\n\n[배경] 시안 그림을 같은 설정의 고화질 그림({upgraded})으로 바꿔 두었다(제목 레터링 포함). "
               "content.background·content.art(title_img·letters·icons·holders 포함)와 글 문구는 위 [고른 안] 값 그대로 쓰고 make_background·make_art 는 부르지 않는다."
               if upgraded else
               "\n\n[배경] 그림 배경이 필요하면 make_background 를 딱 한 번만 불러 고화질 배경을 만든다.")
    copy_block = f"\n\n[장별 문구 — 이 문구를 그대로 쓴다]\n{state['copy']}" if state.get("copy") else ""
    if fmt == "card" and state.get("copy"):
        copy_block += ("\n\n[카드뉴스 속지] 장별 문구의 역할(INTRO·PROGRAM·INFO·RECAP·CTA)대로 장을 만든다. PROGRAM 장의 아이콘 설명을 모아 "
                       "make_icons 를 딱 한 번 불러(style 은 표지 그림체) 장마다 content.icon 에 넣는다. 항목은 points, 일정·장소는 info.")
    r = agent.run(
        f"[모드] final (최종본)\n[형식] format = {fmt}\n[원래 요청]\n{state['request']}{copy_block}\n\n"
        f"[고른 안 — {choice}안]\n{json.dumps(spec, ensure_ascii=False, indent=1)}\n\n"
        f"[사용자 추가 요청]\n{notes or '(없음) — 고른 안을 다듬어 완성도만 높여라'}{bg_rule}\n\n{context_block(brand)}")
    pngs = sorted(str(p.relative_to(root)).replace("\\", "/") for p in (run_dir / "design").glob("final*.png")
                  if re.fullmatch(r"final(_\d+)?", p.stem))
    if not pngs:  # 에이전트가 최종 렌더를 못 했으면 고른 안 그대로라도 최종본으로
        png, _ = design.render_design(run_dir, fmt, spec["layout"], spec.get("theme"), spec.get("content"), "final",
                                      brand=brand)
        pngs = [str((run_dir / png).relative_to(root)).replace("\\", "/")]
    from . import review
    target = root / pngs[0] if len(pngs) == 1 else contact_sheet(root, pngs, run_dir / "all_pages.jpg")
    first = review.review(target, ("여러 장짜리 카드뉴스 전체를 한 장에 모은 것이다. 장마다 캐릭터 가림·겹침·잘림도 본다.\n"
                                   if len(pngs) > 1 else "") + state["request"][:300])
    log("studio", "최종본 눈 검수: " + review.summary(first)[:120])
    state.setdefault("final_reviews", {})[str(choice)] = first
    state.setdefault("finals", {})[str(choice)] = pngs
    (root / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    board = write_board(root, state, pngs)
    log("studio", f"최종본 {len(pngs)}장 → {run_dir}  (상태: {r['status']})")
    _open(root / pngs[0])
    return pngs


# ------------------------------------------------------------------ 5단계: 자동 개선 반복
def _last_final_spec(run_dir: Path, name: str = "final") -> dict | None:
    """최종본 폴더의 실행 기록에서 마지막으로 렌더링한 final 의 layout·theme·content 를 꺼낸다."""
    spec = None
    t = run_dir / "transcript.jsonl"
    if not t.exists():
        return None
    for line in t.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["kind"] == "tool" and e["data"]["name"] == "render_design" and e["data"]["args"].get("name") == name:
            spec = e["data"]["args"]
    return spec


def improve(root: Path, choice: int, rounds: int = 5, target: float = 4.6, notes: str = "") -> dict:
    """채점 → 고칠 점을 디자이너에게 → 다시 렌더·점검·채점 → 더 좋을 때만 남김. (포스터·스토리·정사각 1장용)"""
    from . import review
    state = json.loads((root / "state.json").read_text(encoding="utf-8"))
    run_dir = root / f"3_final_{choice}안"
    best = (run_dir / "improve_best.json")
    spec = json.loads(best.read_text(encoding="utf-8")) if best.exists() else _last_final_spec(run_dir)
    if not spec:
        raise SystemExit("고칠 최종본 기록을 찾지 못했어요. 먼저 pick 으로 최종본을 만드세요.")
    brand = state.get("brand")
    fmt, layout = spec.get("format", state["format"]), spec["layout"]
    work = run_dir / "improve"
    work.mkdir(exist_ok=True)

    def score(png: Path, issues: list) -> tuple:
        r = review.review(png, state["request"][:300])
        avg = r.get("avg", 0) if not r.get("skipped") else 0
        return (0 if issues else 1, avg), r                       # 점검 통과가 먼저, 그다음 평균 점수

    png0, iss0 = design.render_design(run_dir, fmt, layout, spec.get("theme"), spec.get("content"), "final", brand=brand)
    best_key, best_rev = score(run_dir / png0, iss0)
    best_spec, best_issues = spec, iss0
    history = [{"round": 0, "avg": best_rev.get("avg"), "issues": len(iss0), "kept": True}]
    log("improve", f"시작 점수: {review.summary(best_rev)[:100]}")

    if (run_dir / "backgrounds").is_dir():   # 개선 시도도 최종본과 같은 배경을 쓰게 복사
        shutil.copytree(run_dir / "backgrounds", work / "backgrounds", dirs_exist_ok=True)
    agent = Agent("designer", work)
    agent.ctx.brand = brand
    agent.ctx.max_images = 0   # 자동 개선은 배치만 고침 — 유료 배경을 다시 그리지 않음
    stale = 0
    for rnd in range(1, rounds + 1):
        if best_key[0] == 1 and best_key[1] >= target:
            log("improve", f"목표 {target}점 도달 — 멈춤")
            break
        fb = ("; ".join(best_issues) or "코드 점검 통과") + " | 아트디렉터: " + review.summary(best_rev)
        r = agent.run(
            f"[모드] 개선 (한 장)\n[형식] format = {fmt}\n[원래 요청]\n{state['request']}\n\n"
            f"[지금까지 가장 좋은 안]\n{json.dumps({'layout': layout, 'theme': best_spec.get('theme'), 'content': best_spec.get('content')}, ensure_ascii=False)}\n\n"
            f"[검수 결과]\n{fb}\n\n[사용자 추가 요청]\n{notes or '(없음)'}\n\n"
            "위 지적을 하나씩 반영해 더 나은 한 장을 만든다. layout 은 그대로 둔다. render_design(name: 'try') 로 확인하고 "
            "점검이 '문제 없음'이면, final 에 JSON 하나만: {\"theme\": {...}, \"content\": {...}}\n\n" + context_block(brand))
        cand = extract_json(r["final"]) or {}
        if not cand.get("content"):
            log("improve", f"{rnd}회: 새 안을 받지 못함")
            stale += 1
            if stale >= 2:
                break
            continue
        cspec = {"format": fmt, "layout": layout, "theme": cand.get("theme") or best_spec.get("theme"), "content": cand["content"]}
        try:
            png, iss = design.render_design(work, fmt, layout, cspec["theme"], cspec["content"], f"round_{rnd}", brand=brand)
        except design.DesignError as e:
            log("improve", f"{rnd}회: 렌더 실패 {e}")
            continue
        key, rev = score(work / png, iss)
        kept = key > best_key
        history.append({"round": rnd, "avg": rev.get("avg"), "issues": len(iss), "kept": kept})
        log("improve", f"{rnd}회: {'채택' if kept else '버림'} — 점검 {len(iss)}건, {review.summary(rev)[:90]}")
        if kept:
            best_key, best_rev, best_spec, best_issues = key, rev, cspec, iss
            stale = 0
        else:
            stale += 1
            if stale >= 2:
                log("improve", "두 번 연속 나아지지 않음 — 멈춤")
                break

    # 가장 좋은 안을 최종본으로 (원래 최종본은 final_before.png 로 보관)
    before = run_dir / "design" / "final_before.png"
    if not before.exists() and (run_dir / "design" / "final.png").exists():
        shutil.copyfile(run_dir / "design" / "final.png", before)
    design.render_design(run_dir, fmt, layout, best_spec.get("theme"), best_spec.get("content"), "final", brand=brand)
    best.write_text(json.dumps(best_spec, ensure_ascii=False, indent=1), encoding="utf-8")
    (run_dir / "improve_history.json").write_text(json.dumps(history, ensure_ascii=False, indent=1), encoding="utf-8")
    state.setdefault("final_reviews", {})[str(choice)] = best_rev
    (root / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    log("improve", f"끝 — 최고 점수 {best_rev.get('avg')} (기록: improve_history.json)")
    return {"best": best_rev, "history": history, "png": run_dir / "design" / "final.png"}


# ------------------------------------------------------------------ 이미 만든 디자인과 같은 모양으로 (추천 보드 건너뜀)
def start_like(request: str, fmt: str, like_root: Path, like_choice: int, copy: str | None = None,
               notes: str = "") -> Path:
    """다른 결과물(예: 포스터 최종본)의 theme·캐릭터 연출을 그대로 이어받아 바로 최종 제작한다."""
    src_dir = like_root / f"3_final_{like_choice}안"
    best = src_dir / "improve_best.json"
    spec = json.loads(best.read_text(encoding="utf-8")) if best.exists() else _last_final_spec(src_dir)
    if not spec:
        raise SystemExit(f"따라 할 최종본 기록을 찾지 못했어요: {src_dir}")
    src_state = json.loads((like_root / "state.json").read_text(encoding="utf-8"))
    brand = src_state.get("brand") or detect_brand(request)
    root = config.OUTPUTS_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_design_{fmt}"
    root.mkdir(parents=True, exist_ok=True)
    log("studio", f"'{like_root.name}' {like_choice}안과 같은 모양으로 시작 → {root}")
    proposal = {"id": 1, "name": f"{like_root.name} {like_choice}안 따라 하기", "format": fmt,
                "layout": spec["layout"], "theme": spec.get("theme"), "content": spec.get("content")}
    state = {"request": request, "format": fmt, "brand": brand, "copy": copy, "proposals": [proposal],
             "like": {"run": like_root.name, "choice": like_choice}}
    (root / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    rule = (f"[같은 모양 규칙] 위 '고른 안'은 이미 완성된 {FORMAT_NAMES.get(spec.get('format', 'poster'), '')} 최종본이다. "
            "theme(팔레트·제목 스타일·배경·질감·장식·글꼴·손맛 그래픽)는 한 글자도 바꾸지 않는다. "
            f"표지(final_01)는 같은 layout({spec['layout']})으로 이 형식 크기에 맞게 다시 배치하고, "
            "속지·정리 장·마지막 장도 같은 색·장식·말풍선 말투·캐릭터 연출 방식(크기 섞기, 마주 보기, 기울기)으로 이어서 "
            "한 세트로 보이게 한다. 장마다 다른 자세를 쓴다."
            + (" 군중형이므로 속지(point·recap·cta)는 모두 panel: \"scroll\" 과 crowd(4~6명, 장마다 다른 poses)를 쓰고, "
               "kicker 는 표지와 같은 풀네임, 말풍선 1~2개로 캐릭터가 내용에 반응하게 한다." if spec["layout"] == "crowd" else ""))
    finish(root, 1, rule + ("\n" + notes if notes else ""))
    return root
