"""에이전트 루프 직접 구현: LLM 호출 -> 도구 요청 해석 -> 도구 실행 -> 결과 재주입 -> 반복.

- 에이전트 지침: upstream/skills/<skill>/SKILL.md 를 코드가 직접 읽어 시스템 프롬프트에 넣는다.
- 도구 목록: tools.SKILL_TOOLS[skill] (코드로 정의, 그 밖의 도구 요청은 거절).
- 대화: 에이전트마다 독립된 messages 리스트를 만들고 유지한다.
- 흐름 통제: 최대 단계 수, 형식 오류 허용 횟수, 종료 조건(final)을 코드가 정한다.
- 가시성: 모든 LLM 응답·도구 호출·결과를 transcript.jsonl 에 남긴다.
"""
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path

from . import config, llm, tools

_print_lock = threading.Lock()


def log(skill: str, msg: str) -> None:
    with _print_lock:
        print(f"[{datetime.now():%H:%M:%S}] [{skill}] {msg}", flush=True)


RULES = """\
# 이 실행 환경의 운영 규칙 (SKILL 지침보다 아래 규칙이 우선한다)
1. 너는 사람 없이 혼자 끝까지 실행된다. 지침이 사용자에게 묻거나 승인을 기다리라고 하는 지점에서는
   멈추지 말고 합리적으로 가정해 진행하라. 그 가정은 최종 결과의 '가정' 항목에 적는다.
   (예: "copy 를 승인받은 뒤 파일을 만든다" -> 스스로 검토한 뒤 바로 파일을 만든다.)
2. 결과물(슬라이드 문구, 캡션, 대본, 보고)은 모두 한국어로 쓴다. 지침의 영어 예시는 형식 참고용이다.
3. 지침에 나오는 `python3 <이름>.py ...` 명령은 같은 기능의 도구로 실행한다:
   humanize.py -> humanize, detect.py -> detect, caption.py -> caption_lint,
   hookscore.py -> hookscore, beats.py -> beats, swipe.py -> swipe. 파일 대신 텍스트를 인자로 넘긴다.
   humanize/detect 의 상투어 목록은 영어 기준이라 한국어에는 보이지 않는 문자·문장부호 정리 위주로 작동한다.
   점수는 참고로만 쓰고, 한국어 상투 표현은 네가 직접 고친다.
4. `~/.claude/instagram/` 경로(voice.md, log.md, swipe.md, plan.md)는 그대로 써도 된다. 없으면 없는 대로 진행.
5. 아무것도 게시하지 않는다. 파일을 만들 뿐이다.
6. 이미지(카드뉴스) 파일은 render_slides 로 만든다. 1080x1350, 본문 글자 32px 이상, 가장자리 120px 안쪽에 핵심 글자.
   한국어 글꼴은 기본 지정돼 있다. AI 배경이 필요하면 make_background 를 먼저 시도하고, 실패하면 CSS 로 대신한다.
7. 최종 결과물 본문은 write_file 로 result.md 에도 저장한다.

# 응답 형식 (반드시 지킬 것)
매 응답은 JSON 객체 하나만 출력한다. 앞뒤에 다른 글을 쓰지 않는다.
- 도구가 필요할 때:
  {"thought": "지금 무엇을 왜 하는지 한두 문장", "tool_calls": [{"name": "도구이름", "args": {...}}]}
  tool_calls 에 여러 개를 넣으면 순서대로 실행된다.
- 끝났을 때:
  {"thought": "...", "final": "사용자에게 보여줄 최종 결과 (마크다운)"}
도구 결과는 다음 USER 메시지에 TOOL_RESULTS 로 들어온다.
"""


def build_system(skill: str) -> str:
    skill_md = (config.SKILLS_DIR / skill / "SKILL.md").read_text(encoding="utf-8")
    return (
        f"너는 '{skill}' 에이전트다. 아래 SKILL 지침을 따른다.\n\n"
        f"===== SKILL.md ({skill}) =====\n{skill_md}\n===== SKILL.md 끝 =====\n\n"
        f"{RULES}\n# 쓸 수 있는 도구\n{tools.describe(skill)}\n"
    )


def parse_reply(text: str) -> dict:
    t = text.strip()
    # 1) 통째로 JSON  2) 바깥을 감싼 ```json 펜스  3) 처음 { ~ 마지막 }
    # (final 안의 마크다운에 ``` 가 들어 있을 수 있으므로 펜스 안쪽을 먼저 믿지 않는다)
    cands = [t]
    m = re.match(r"^```(?:json)?\s*(.*)```$", t, re.S)
    if m:
        cands.append(m.group(1).strip())
    start, end = t.find("{"), t.rfind("}")
    if 0 <= start < end:
        cands.append(t[start:end + 1])
    obj, err = None, "JSON 객체를 찾지 못함"
    for c in cands:
        try:
            obj = json.loads(c, strict=False)  # 문자열 안 실제 줄바꿈 허용
            break
        except json.JSONDecodeError as e:
            err = f"JSON 해석 실패: {e}"
    if obj is None:
        raise ValueError(err)
    if not isinstance(obj, dict) or ("final" not in obj and "tool_calls" not in obj):
        raise ValueError("'final' 또는 'tool_calls' 키가 없음")
    return obj


class Agent:
    def __init__(self, skill: str, run_dir: Path, backend=None):
        if skill not in tools.SKILL_TOOLS:
            raise ValueError(f"없는 스킬: {skill}")
        self.skill = skill
        self.run_dir = run_dir
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.backend = backend or llm.make_backend()
        self.system = build_system(skill)
        self.messages: list[dict] = []            # 이 에이전트만의 대화 기록
        self.ctx = tools.Context(skill, run_dir)
        self._log_path = run_dir / "transcript.jsonl"

    def _record(self, kind: str, data) -> None:
        with open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, "data": data}, ensure_ascii=False) + "\n")

    def run(self, request: str) -> dict:
        log(self.skill, f"시작 (백엔드: {self.backend.name}, 폴더: {self.run_dir.name})")
        (self.run_dir / "system_prompt.md").write_text(self.system, encoding="utf-8")
        self.messages.append({"role": "user", "content": request})
        self._record("user", request)

        parse_fails, final, status = 0, None, "max_steps"
        for step in range(1, config.MAX_STEPS + 1):
            if step == config.MAX_STEPS:
                self.messages.append({"role": "user", "content":
                    "단계 한도에 도달했다. 도구를 더 부르지 말고 지금까지의 결과로 final 을 내라."})
            t0 = time.time()
            try:
                reply = self.backend.complete(self.system, self.messages)
            except llm.LLMError as e:
                log(self.skill, f"LLM 오류: {e}")
                self._record("llm_error", str(e))
                status = "llm_error"
                break
            self.messages.append({"role": "assistant", "content": reply})
            self._record("assistant", reply)

            try:
                obj = parse_reply(reply)
                parse_fails = 0
            except (ValueError, json.JSONDecodeError) as e:
                parse_fails += 1
                log(self.skill, f"{step}단계: 응답 형식 오류({e}) {parse_fails}/{config.MAX_PARSE_FAILS}")
                if parse_fails >= config.MAX_PARSE_FAILS:
                    status = "format_error"
                    break
                self.messages.append({"role": "user", "content":
                    f"형식 오류: {e}. 규칙대로 JSON 객체 하나만 다시 출력하라."})
                continue

            if obj.get("thought"):
                log(self.skill, f"{step}단계 ({time.time() - t0:.0f}s): {str(obj['thought'])[:120]}")
            if "final" in obj and not obj.get("tool_calls"):
                final, status = str(obj["final"]), "done"
                break

            results = []
            for call in obj.get("tool_calls") or []:
                name = call.get("name", "") if isinstance(call, dict) else ""
                args = call.get("args", {}) if isinstance(call, dict) else {}
                ok, out = tools.execute(self.ctx, name, args)
                log(self.skill, f"  도구 {name} -> {'성공' if ok else '실패'}")
                self._record("tool", {"name": name, "args": args, "ok": ok, "result": out})
                results.append({"name": name, "ok": ok, "result": out})
            if not results:
                self.messages.append({"role": "user", "content": "tool_calls 가 비어 있다. 도구를 부르거나 final 을 내라."})
                continue
            self.messages.append({"role": "user", "content":
                "TOOL_RESULTS:\n" + json.dumps(results, ensure_ascii=False, indent=1)})

        if final is None:
            final = f"(에이전트가 결과를 내지 못하고 멈춤: {status})"
        if not (self.run_dir / "result.md").exists():
            (self.run_dir / "result.md").write_text(final, encoding="utf-8")
        self._record("end", {"status": status})
        log(self.skill, f"종료: {status}")
        return {"skill": self.skill, "status": status, "final": final,
                "run_dir": str(self.run_dir), "files": self.ctx.files_written}


def new_run_dir(label: str, parent: Path | None = None) -> Path:
    base = parent or config.OUTPUTS_DIR
    return base / f"{datetime.now():%Y%m%d_%H%M%S}_{label}"
