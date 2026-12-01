"""이미지 에이전트 실행 진입점 (직접 구현 방식).

사용 예:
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
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from core import config, llm, tools  # noqa: E402
from core.loop import Agent, log, new_run_dir  # noqa: E402


def run_one(skill: str, request: str, run_dir: Path) -> dict:
    return Agent(skill, run_dir).run(request)


def run_parallel(skills: list[str], request_for, parent: Path) -> list[dict]:
    """같은 단계의 에이전트들을 스레드로 동시에 실행한다. 각자 독립된 대화를 가진다."""
    with ThreadPoolExecutor(max_workers=len(skills)) as ex:
        futs = [ex.submit(run_one, s, request_for(s), parent / s) for s in skills]
        return [f.result() for f in futs]


def cmd_cardnews(request: str) -> None:
    root = new_run_dir("cardnews")
    log("pipeline", f"카드뉴스 파이프라인 시작 -> {root}")

    r1 = run_one("ig-carousel", request, root / "1_ig-carousel")
    if r1["status"] != "done":
        log("pipeline", "1단계 실패, 중단합니다.")
        _summary(root, request, [r1])
        return

    carousel = r1["final"]

    def req2(skill: str) -> str:
        if skill == "ig-caption":
            return (f"원래 요청: {request}\n\n아래 카드뉴스(캐러셀)에 붙일 캡션을 써라. "
                    f"캐러셀용 캡션(Job B)이다.\n\n=== 캐러셀 결과 ===\n{carousel}")
        return (f"원래 요청: {request}\n\n아래 카드뉴스 게시물을 알리는 오늘의 스토리 시퀀스를 짜라.\n\n"
                f"=== 캐러셀 결과 ===\n{carousel}")

    stage2 = run_parallel(["ig-caption", "ig-story"], req2, root / "2_parallel")
    _summary(root, request, [r1, *stage2])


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


def main() -> None:
    ap = argparse.ArgumentParser(description="이미지 에이전트 (직접 구현)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="에이전트(스킬)와 도구 목록")
    p = sub.add_parser("run", help="에이전트 하나 실행")
    p.add_argument("skill")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p = sub.add_parser("parallel", help="여러 에이전트를 같은 요청으로 동시에 실행")
    p.add_argument("skills", help="쉼표로 구분 (예: ig-reel,ig-caption)")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    p = sub.add_parser("cardnews", help="카드뉴스 파이프라인 (carousel -> caption+story 병렬)")
    p.add_argument("request", nargs="?", default="")
    p.add_argument("--file")
    a = ap.parse_args()

    if a.cmd == "list":
        print(f"LLM 백엔드: {config.resolve_backend()}  (바꾸려면 .env 의 LLM_BACKEND)")
        for s, ts in tools.SKILL_TOOLS.items():
            print(f"  {s:13s} 도구: {', '.join(ts)}")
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
    elif a.cmd == "cardnews":
        cmd_cardnews(request)


if __name__ == "__main__":
    main()
