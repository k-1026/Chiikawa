"""이미지 에이전트 실행 진입점 (직접 구현 방식).

사용 예:
  python agent.py setup     (처음 한 번: API 키 등록)
  python agent.py list
  python agent.py run ig-carousel "봄 축제 플리마켓 참가 안내 카드뉴스"
  python agent.py run ig-caption --file inputs/요청.txt
  python agent.py parallel ig-reel,ig-caption "텀블러 펀딩 오픈 알림"
  python agent.py cardnews "소상공인 플리마켓 참가 신청 방법"

cardnews 파이프라인 (단계·순서·종료를 코드가 결정):
  1단계  ig-carousel  : 슬라이드 문구 + 1080x1350 PNG
  2단계  ig-caption, ig-story 를 동시에(병렬) 실행 : 1단계 결과를 받아 캡션·스토리 작성
  3단계  summary.md 로 묶기
"""
import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from core import config, llm, render, tools  # noqa: E402
from core.loop import Agent, log, new_run_dir  # noqa: E402


def run_one(skill: str, request: str, run_dir: Path) -> dict:
    return Agent(skill, run_dir).run(request)


def run_parallel(skills: list[str], request_for, parent: Path) -> list[dict]:
    """같은 단계의 에이전트들을 스레드로 동시에 실행한다. 각자 독립된 대화를 가진다."""
    with ThreadPoolExecutor(max_workers=len(skills)) as ex:
        futs = [ex.submit(run_one, s, request_for(s), parent / s) for s in skills]
        return [f.result() for f in futs]


COPY_ONLY = """

[이번 실행 규칙 — 문구만]
이번에는 슬라이드 **문구만** 쓴다. 이미지 렌더링은 다음 단계(디자인 스튜디오)가 한다.
카드뉴스는 홍보 포스터와 역할이 다르다: 포스터는 한눈에 시선(이름·마스코트·핵심 문구)만, **설명은 카드뉴스가 담는다.**
그래서 이 카드뉴스는 축제·행사의 내용을 충실히 전한다 — 컨셉(왜 이 행사인지, 세계관·메시지), 프로그램 하나하나, 일정·장소.

장 구성 (7~10장, 요청에 있는 내용만큼):
1. COVER   — 표지. 6단어 이내 + 약속 한 줄.
2. INTRO   — 행사 컨셉 소개: 무슨 행사인지, 핵심 메시지, (마스코트가 있으면) 마스코트 세계관을 2~3문장으로.
3~. PROGRAM — 프로그램 한 장에 하나씩. headline 에 프로그램 이름, body 에 무엇을 하는지 1~2문장,
             points 에 요청에 적힌 사실(무엇을·언제·어디서·누가·참여 방법)을 2~4개 짧은 항목으로.
             icon 에 그 프로그램을 나타낼 그림 설명(영어, 구체적으로).
N. INFO    — 일정·장소·운영시간·오시는 길: info 에 [{"label": "일시", "value": "..."}, ...] 로.
N+1. RECAP — 한눈에 정리(저장용) 목록.
LAST. CTA  — 행동 하나(저장·공유·방문 등).
- 장당 headline 3~10단어, body 45단어 이내, points 항목은 20자 안팎. 문단이 길어지면 장을 나눈다.
- **요청에 없는 사실(시간표·가격·신청 링크·인원 등)을 지어내지 않는다.** 모르면 그 항목을 빼고, notes 에 "확인 필요"로 적는다.
- 사투리를 쓸 수 있으면(대사투 등) 장마다 dialect 에 대키미가 할 짧은 사투리 한마디와 ids(J 사전 ID)를 넣어도 된다(말풍선용, 선택).
  외지몽은 표준어만.
final 에는 아래 JSON 을 문자열로 그대로 넣는다:
{"slides": [{"no": 1, "role": "COVER", "headline": "...", "body": "...", "points": ["..."], "info": [{"label": "...", "value": "..."}],
  "icon": "...", "dialect": {"text": "...", "ids": ["..."]}}, ...], "handle": "@계정(받았으면)", "notes": "가정·확인 필요"}
role 은 COVER / INTRO / PROGRAM / INFO / STAKE / POINT / RECAP / CTA 중 하나. 없는 필드는 빼도 된다."""


def _slide_line(s: dict) -> str:
    """장별 문구 한 장 → 디자이너에게 넘길 글 (항목·정보·아이콘·사투리까지)."""
    out = f"{s.get('no')}. [{s.get('role')}] {s.get('headline', '')}" + (f" — {s['body']}" if s.get("body") else "")
    if s.get("points"):
        out += "\n   · 항목: " + " / ".join(str(x) for x in s["points"])
    if s.get("info"):
        out += "\n   · 정보: " + " / ".join(f"{x.get('label')}: {x.get('value')}" for x in s["info"] if isinstance(x, dict))
    if s.get("icon"):
        out += f"\n   · 아이콘: {s['icon']}"
    d = s.get("dialect") if isinstance(s.get("dialect"), dict) else None
    if d and d.get("text"):
        out += f"\n   · 대키미 사투리: {d['text']} (ids {d.get('ids') or []})"
    return out


def cmd_cardnews(request: str, auto: bool = False, like: list | None = None, copy_from: str = "",
                 notes: str = "") -> None:
    """① ig-carousel 문구 → ② 디자인 스튜디오(레퍼런스·추천안 보드) + 캡션·스토리 동시 실행 → ③ pick 으로 최종 장들
    like=[결과 폴더, 번호] 이면 추천 보드 없이 그 최종본과 같은 모양으로 바로 만든다.
    copy_from=이전 카드뉴스 폴더 이면 그 문구(slides_copy.md)를 다시 쓰고 문구·캡션 단계를 건너뛴다."""
    from core import studio
    if copy_from:
        src = config.OUTPUTS_DIR / copy_from
        copy_text = (src / "slides_copy.md").read_text(encoding="utf-8")
        log("pipeline", f"문구 다시 쓰기: {src / 'slides_copy.md'}")
        if like:
            root = studio.start_like(request, "card", studio.find_run(like[0]), int(like[1]), copy_text, notes)
        else:
            root = studio.start(request, "card", auto, None, copy_text)
        log("pipeline", f"결과: {root}")
        return
    root = new_run_dir("cardnews")
    log("pipeline", f"카드뉴스 파이프라인 시작 -> {root}")

    r1 = Agent("ig-carousel", root / "1_copy", only_tools=["read_file", "list_files", "write_file", "humanize", "detect"]).run(
        request + COPY_ONLY)
    copy = studio.extract_json(r1["final"]) or {}
    slides = copy.get("slides") or []
    if not slides:
        log("pipeline", "문구를 받지 못해 중단합니다. 1_copy/transcript.jsonl 을 확인하세요.")
        return
    copy_text = "\n".join(_slide_line(s) for s in slides)
    if copy.get("handle"):
        copy_text += f"\n(계정: {copy['handle']})"
    (root / "slides_copy.md").write_text(copy_text, encoding="utf-8")
    log("pipeline", f"문구 {len(slides)}장 완료")

    def req2(skill: str) -> str:
        if skill == "ig-caption":
            return (f"원래 요청: {request}\n\n아래 카드뉴스(캐러셀)에 붙일 캡션을 써라. 캐러셀용 캡션(Job B)이다.\n\n"
                    f"=== 슬라이드 문구 ===\n{copy_text}")
        return f"원래 요청: {request}\n\n아래 카드뉴스 게시물을 알리는 오늘의 스토리 시퀀스를 짜라.\n\n=== 슬라이드 문구 ===\n{copy_text}"

    # 디자인(오래 걸림)과 캡션·스토리를 동시에
    with ThreadPoolExecutor(max_workers=2) as ex:
        f_design = (ex.submit(studio.start_like, request, "card", studio.find_run(like[0]), int(like[1]), copy_text, notes)
                    if like else ex.submit(studio.start, request, "card", auto, None, copy_text))
        f_text = ex.submit(run_parallel, ["ig-caption", "ig-story"], req2, root / "2_parallel")
        design_root, stage2 = f_design.result(), f_text.result()
    (root / "design_board.txt").write_text(str(design_root / "board.html"), encoding="utf-8")
    _summary(root, request, [*stage2])
    log("pipeline", f"추천 보드: {design_root / 'board.html'}")
    if not auto:
        log("pipeline", f'안을 고르면:  python agent.py pick "{design_root.name}" 번호')


def _summary(root: Path, request: str, results: list[dict]) -> None:
    lines = [f"# 카드뉴스 결과\n\n요청: {request}\n"]
    for r in results:
        lines.append(f"\n## {r['skill']}  ({r['status']})\n\n폴더: `{Path(r['run_dir']).relative_to(root)}`\n")
        pngs = [f for f in r["files"] if f.endswith(".png")]
        for p in pngs:
            rel = Path(p).relative_to(root).as_posix()
            lines.append(f"![{Path(p).name}]({rel})")
        lines.append("\n" + r["final"])
    (root / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    log("pipeline", f"완료 -> {root / 'summary.md'}")


def set_env_value(path: Path, key: str, value: str) -> None:
    """ .env 의 KEY=값 한 줄만 바꾼다(없으면 추가). 다른 줄은 그대로 둔다."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    for i, line in enumerate(lines):
        if line.split("=", 1)[0].strip() == key and not line.lstrip().startswith("#"):
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_gemini_key(key: str) -> tuple[str | None, str]:
    """키로 무료 모델에 짧게 요청해 본다. (쓸 수 있는 모델, 메시지)"""
    try:
        from google import genai
        from google.genai import errors
    except ImportError:
        return None, "google-genai 패키지가 없습니다. 먼저 pip install -r requirements.txt 를 실행하세요."
    client = genai.Client(api_key=key)
    last = ""
    for model in [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS]:
        try:
            client.models.generate_content(model=model, contents="ping")
            return model, f"연결 성공: {model}"
        except errors.ClientError as e:
            msg = str(e)
            if "API key not valid" in msg or "API_KEY_INVALID" in msg:
                return None, "키가 올바르지 않습니다. 다시 복사해서 넣어 주세요."
            last = f"{model}: {e.code} {msg[:120]}"
        except Exception as e:  # 네트워크 등
            last = f"{model}: {e}"
    return None, "쓸 수 있는 무료 모델을 찾지 못했습니다. " + last


def read_clipboard() -> str:
    """Windows 클립보드 글자 읽기 (붙여 넣기가 안 되는 터미널 대비)."""
    import subprocess as _sp
    try:
        r = _sp.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                    capture_output=True, text=True, encoding="utf-8", timeout=10)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def cmd_setup() -> None:
    import shutil as _sh
    env = config.ROOT / ".env"
    if not env.exists():
        _sh.copyfile(config.ROOT / ".env.example", env)
    print("=== 이미지 에이전트 API 키 등록 ===")
    print("Gemini 키는 https://aistudio.google.com/apikey 에서 무료로 받을 수 있어요.\n")
    key = ""
    clip = read_clipboard()
    if re.fullmatch(r"(AIza|AQ\.)[0-9A-Za-z_.\-]{20,}", clip):  # 옛 형식 AIza..., 새 형식 AQ....
        print(f"클립보드에 Gemini 키가 있어요: {clip[:4]}...{clip[-4:]}")
        if input("이 키를 쓸까요? (Enter = 예, n = 아니오): ").strip().lower() not in ("n", "no", "아니오"):
            key = clip
    if not key:
        print("키를 복사(Ctrl+C)한 뒤 Enter 만 누르면 클립보드에서 읽어요.")
        print("또는 키를 직접 붙여 넣고 Enter 를 누르세요.")
        print("(지금 저장된 키를 그대로 두려면 s 를 입력)")
        typed = input("Gemini API 키: ").strip()
        if typed.lower() == "s":
            typed = ""
        elif not typed:
            typed = read_clipboard()
            if typed:
                print(f"클립보드에서 읽음: {typed[:4]}...{typed[-4:]}")
        key = typed
    if not key:
        key = config.GEMINI_API_KEY
        if not key:
            sys.exit("키가 입력되지 않았습니다. 다시 실행해 주세요.")
        print("저장된 키로 확인합니다.")
    print("키 확인 중...")
    model, msg = check_gemini_key(key)
    print(msg)
    if not model:
        sys.exit("등록하지 못했습니다.")
    set_env_value(env, "GEMINI_API_KEY", key)
    set_env_value(env, "LLM_BACKEND", "gemini")
    set_env_value(env, "GEMINI_MODEL", model)
    print(f"\n저장 완료: {env}")
    print(f"이제 글은 무료 Gemini({model})로 써요.")

    img_model = config.GEMINI_IMAGE_MODEL
    try:
        from google import genai
        genai.Client(api_key=key).models.get(model=img_model)
        set_env_value(env, "GEMINI_IMAGE_MODEL", img_model)
        set_env_value(env, "AI_IMAGE_PROVIDER", "gemini")
        print(f"배경 그림은 나노 바나나 2({img_model})로 만들어요.")
        print("  ※ 이미지 모델은 무료 등급이 없어요. 키에 결제가 연결돼 있어야 하고, 1K 한 장에 약 $0.067 이에요.")
        print("    결제가 안 돼 있으면 그때그때 무료 그림(Pollinations)으로 대신 만들어요.")
    except Exception as e:
        print(f"이미지 모델({img_model})을 이 키로 찾지 못했어요: {str(e)[:150]}")
        print("배경 그림 설정은 그대로 둡니다.")

    print("\n[선택] Pollinations 키 (AI 배경 그림 무료 생성의 대기·워터마크를 없애요)")
    print("https://enter.pollinations.ai 에서 무료 가입 후 받을 수 있어요. 없으면 Enter.")
    pkey = input("Pollinations 키 (없으면 Enter): ").strip()
    if pkey:
        set_env_value(env, "POLLINATIONS_API_KEY", pkey)
        print("Pollinations 키 저장 완료.")
    print("\n끝! 이제 이렇게 실행하세요:  python agent.py cardnews \"만들 카드뉴스 내용\"")


def main() -> None:
    ap = argparse.ArgumentParser(description="이미지 에이전트 (직접 구현)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="에이전트(스킬)와 도구 목록")
    sub.add_parser("setup", help="API 키 등록 (Gemini, 선택: Pollinations)")
    p = sub.add_parser("run", help="에이전트 하나 실행")
    p.add_argument("skill")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p = sub.add_parser("parallel", help="여러 에이전트를 같은 요청으로 동시에 실행")
    p.add_argument("skills", help="쉼표로 구분 (예: ig-reel,ig-caption)")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p = sub.add_parser("design", help="레퍼런스 조사 → 추천안 3개 보드 → 고르면 최종 제작")
    p.add_argument("format", choices=["poster", "card", "story", "square"])
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p.add_argument("--auto", action="store_true", help="고르지 않고 점수 1위 안으로 끝까지")
    p.add_argument("--brand", help="브랜드 팩 이름 (예: daesatu). 요청에 '대사투'가 있으면 자동")
    p = sub.add_parser("pick", help="추천 보드에서 고른 안으로 최종 제작")
    p.add_argument("run", help="보드 폴더 이름 (최근 것은 latest)")
    p.add_argument("choice", type=int)
    p.add_argument("notes", nargs="?", default="", help="추가 요청 (선택)")
    p = sub.add_parser("poster", help="홍보 포스터 한 장 (기본 A3)")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p = sub.add_parser("cardnews", help="카드뉴스: 문구 → 추천 보드(디자인) + 캡션·스토리 동시 → pick")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p.add_argument("--auto", action="store_true", help="고르지 않고 점수 1위 안으로 끝까지")
    p.add_argument("--like", nargs=2, metavar=("RUN", "CHOICE"),
                   help="이 결과 폴더의 N안 최종본과 같은 모양으로 (추천 보드 건너뜀). 예: --like latest 3")
    p.add_argument("--copy-from", default="", help="이전 카드뉴스 폴더의 문구를 다시 씀 (문구·캡션 단계 건너뜀)")
    p.add_argument("--notes", default="", help="디자이너에게 줄 추가 요청")
    sub.add_parser("build-poses", help="D파트 자세 시트로 자세 라이브러리 다시 만들기")
    p = sub.add_parser("new-pose", help="시트에 없는 새 자세를 D파트 시트 고정값으로 그려 점검 후 라이브러리에 추가")
    p.add_argument("character", help="대키미 / 외지몽")
    p.add_argument("pose", help="자세·표정 설명 (예: \"두 손으로 큰 별을 머리 위로 들고 활짝 웃음\")")
    p.add_argument("--props", default="", help="손에 든 소품 (선택, 작게)")
    p.add_argument("--tags", default="", help="감정 태그, 쉼표 구분 (예: 축하,신남)")
    p.add_argument("--name", default="", help="짧은 자세 이름 (선택)")
    p.add_argument("--tries", type=int, default=3, help="점검 실패 시 다시 그리는 최대 횟수 (기본 3)")
    p.add_argument("--ratio", default="3:4", help="그림 비율 (서기 3:4, 눕기·엎드림 4:3)")
    p.add_argument("--draft", action="store_true", help="싼 시안 모델로 (점검은 같음)")
    p.add_argument("--dry-run", action="store_true", help="그리지 않고 프롬프트·첨부 그림·점검 항목만 보기 (요금 없음)")
    p.add_argument("--no-save", action="store_true", help="통과해도 라이브러리에 넣지 않기")
    p = sub.add_parser("improve", help="최종본을 AI 채점 → 고치기 반복으로 자동 개선")
    p.add_argument("run", help="보드 폴더 이름 (최근 것은 latest)")
    p.add_argument("choice", type=int)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--target", type=float, default=4.6)
    p.add_argument("notes", nargs="?", default="")
    a = ap.parse_args()

    if a.cmd == "build-poses":
        from core import library
        items = library.build()
        print(f"자세 {len(items)}개 → {library.LIB_JSON}")
        return

    if a.cmd == "new-pose":
        from core import newpose
        try:
            if a.dry_run:
                print(newpose.dry_run(a.character, a.pose, a.props))
                return
            res = newpose.make(a.character, a.pose, a.props, [t.strip() for t in a.tags.split(",") if t.strip()],
                               a.name, tries=a.tries, stage="draft" if a.draft else "final", ratio=a.ratio,
                               save=not a.no_save)
        except newpose.PoseError as e:
            sys.exit(f"새 자세 실패: {e}")
        if res["ok"]:
            it = res["item"]
            print(f"\n통과! " + (f"라이브러리 id = {it['id']} → {it['file']}" if it else f"그림: {res['best']}"))
            print("상태: AI 생성 — 쓰기 전에 사람이 D01 기준으로 한 번 확인하세요.")
        else:
            print(f"\n{len(res['attempts'])}번 그렸지만 시트 점검을 통과하지 못했어요: {', '.join(res.get('fails', []))}")
            print(f"가장 나은 시도: {res['best']}  (라이브러리에는 넣지 않음)")
        print(f"시도 기록: {res['folder']}")
        return

    if a.cmd == "setup":
        cmd_setup()
        return

    if a.cmd == "list":
        b = config.resolve_backend()
        model = {"gemini": config.GEMINI_MODEL, "openai": config.OPENAI_MODEL, "claude_cli": config.CLAUDE_MODEL}[b]
        print(f"LLM 백엔드: {b} ({model})  (키 등록: python agent.py setup)")
        order = config.image_providers()
        print("AI 배경 순서: " + (" → ".join(render.IMAGE_NAMES.get(p, p) for p in order) if order else "꺼짐")
              + (" (Pollinations 키 있음)" if config.POLLINATIONS_API_KEY else " (Pollinations 키 없음: 45초 1장·워터마크)"
                 if "pollinations" in order else ""))
        for s, ts in tools.SKILL_TOOLS.items():
            print(f"  {s:13s} 도구: {', '.join(ts)}")
        return

    if a.cmd == "improve":
        from core import studio
        res = studio.improve(studio.find_run(a.run), a.choice, a.rounds, a.target, a.notes)
        print("\n점수 기록: " + ", ".join(f"{h['round']}회 {h['avg']}{'(채택)' if h['kept'] else ''}" for h in res["history"]))
        print(f"최종본: {res['png']}")
        return

    if a.cmd == "pick":
        from core import studio
        try:
            llm.make_backend()
        except llm.LLMError as e:
            sys.exit(f"백엔드 준비 실패: {e}")
        root = studio.find_run(a.run)
        pngs = studio.finish(root, a.choice, a.notes)
        print("\n최종본:\n" + "\n".join(str(root / p) for p in pngs))
        return

    request = a.request
    if a.file:
        request = Path(a.file).read_text(encoding="utf-8")
    if not request.strip():
        ap.error("요청 내용을 주세요 (문자열 또는 --file).")

    try:
        llm.make_backend()  # 시작 전에 백엔드 준비 확인
    except llm.LLMError as e:
        sys.exit(f"백엔드 준비 실패: {e}")

    if a.cmd == "run":
        r = run_one(a.skill, request, new_run_dir(a.skill))
        print("\n" + r["final"] + f"\n\n[결과 폴더] {r['run_dir']}")
    elif a.cmd == "parallel":
        skills = [s.strip() for s in a.skills.split(",") if s.strip()]
        root = new_run_dir("parallel")
        for r in run_parallel(skills, lambda s: request, root):
            print(f"\n===== {r['skill']} ({r['status']}) =====\n{r['final']}")
        print(f"\n[결과 폴더] {root}")
    elif a.cmd == "design":
        from core import studio
        root = studio.start(request, a.format, a.auto, a.brand)
        print(f"\n[추천 보드] {root / 'board.html'}")
        if not a.auto:
            print(f'마음에 드는 안을 고르면:  python agent.py pick "{root.name}" 번호 ["추가 요청"]')
    elif a.cmd == "poster":
        r = run_one("poster", request, new_run_dir("poster"))
        print("\n" + r["final"] + f"\n\n[결과 폴더] {r['run_dir']}")
    elif a.cmd == "cardnews":
        cmd_cardnews(request, a.auto, a.like, a.copy_from, a.notes)


if __name__ == "__main__":
    main()
