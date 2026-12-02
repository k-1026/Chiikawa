"""캔바로 '배경 장면' 그림 만들기.

흐름: generate-image(그림 생성) → create-design(그 그림 하나로 꽉 찬 디자인) → export-design(PNG 원본 크기) → 내려받기.
(생성 결과는 캔바 안의 그림 id 와 로그인용 링크만 주기 때문에, 원본 파일은 디자인 내보내기로 받는다.
 캔바 AI 사용량이 그림 생성·디자인 생성 2번 쓰인다.)

에이전트(파이썬)가 이 함수를 부르면 → 백그라운드 Claude Code(`claude -p`)를 띄워
캔바 연결(claude.ai Canva 커넥터)의 generate-image 로 그림을 만들고 → 그림 주소를 받아 → 파일로 내려받는다.

규칙: 배경 장면만. 캐릭터·사람·동물·글자는 그리지 않는다 (마스코트는 자세 라이브러리에서 얹음, D01).
캔바 계정의 월간 AI 사용량이 쓰인다.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from . import config

ALLOWED = ",".join("mcp__claude_ai_Canva__" + t for t in (
    "generate-image", "get-generate-image-job", "create-design", "get-create-design-async-job", "export-design"))
RATIOS = {"poster": "PORTRAIT_3_4", "A3": "PORTRAIT_3_4", "card": "PORTRAIT_4_5",
          "story": "PORTRAIT_9_16", "square": "SQUARE_1_1"}
DESIGN_FORMATS = {"poster": "Poster (Portrait)", "A3": "Poster (Portrait)", "card": "Instagram Post (Portrait)",
                  "story": "Instagram Story", "square": "Instagram Post (Square)"}
GUARD = ("Background scene illustration only. Absolutely no characters, no people, no animals, no mascots, "
         "no text, no letters, no numbers, no logos, no signs with writing. Leave a calm open area at the top for a title.")

INSTRUCTION = """너는 이미지 생성 도우미다. 아래 순서만 정확히 수행하고 다른 말은 하지 않는다.
0. 캔바 도구가 바로 보이지 않으면 ToolSearch 로 "select:mcp__claude_ai_Canva__generate-image,mcp__claude_ai_Canva__get-generate-image-job,mcp__claude_ai_Canva__create-design,mcp__claude_ai_Canva__get-create-design-async-job,mcp__claude_ai_Canva__export-design" 를 먼저 불러온다.
   도구 호출을 글자로 흉내 내지 말고 실제로 호출한다.
1. mcp__claude_ai_Canva__generate-image 를 한 번 호출한다. prompt 에는 [그림 설명]을 글자 그대로, aspectRatio 는 {ratio}.
2. 받은 jobId 로 mcp__claude_ai_Canva__get-generate-image-job 을 SUCCESS 또는 FAILURE 가 될 때까지 다시 호출한다.
   SUCCESS 면 결과의 MEDIA id 를 기억한다.
3. mcp__claude_ai_Canva__create-design 을 한 번 호출한다.
   brief: "Background only. Place the single referenced image so it fills the entire page edge to edge (full bleed). Do not add any text, titles, shapes, icons, logos or other elements. Nothing but this one image."
   format: "{design_format}", references: [그 MEDIA id].
4. 받은 job_id·continuation_token 으로 mcp__claude_ai_Canva__get-create-design-async-job 을 completed 가 될 때까지 호출한다
   (polled_too_early 면 같은 값으로 다시 호출).
5. 완성된 design id 로 mcp__claude_ai_Canva__export-design 을 format {{"type": "png", "lossless": true}} 로 한 번 호출한다.
6. 마지막 응답으로 JSON 한 줄만 출력한다:
   성공: {{"ok": true, "urls": ["export-design 이 돌려준 다운로드 주소를 글자 하나 바꾸지 말고 그대로"], "media_id": "...", "design_id": "..."}}
   실패: {{"ok": false, "error": "어느 단계에서 왜"}}

[그림 설명]
{prompt}"""


class CanvaError(RuntimeError):
    pass


def _claude() -> str:
    exe = shutil.which(config.CLAUDE_CLI) or shutil.which(config.CLAUDE_CLI + ".cmd")
    if not exe:
        raise CanvaError("claude CLI 를 찾지 못했습니다 (캔바 배경은 Claude Code 로그인이 필요해요).")
    return exe


def generate(prompt: str, out_path: Path, fmt: str = "poster") -> Path:
    full = f"{prompt.strip()}\n{GUARD}"
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    # 캔바 도구가 '검색해야 나오는(지연 로딩)' 상태일 수 있어 ToolSearch 는 켜 둔다 (끄면 도구를 못 불러 흉내만 냄)
    cmd = [_claude(), "-p", "--output-format", "json", "--no-session-persistence",
           "--tools", "ToolSearch", "--allowedTools", "ToolSearch," + ALLOWED,
           "--model", config.get("CANVA_HELPER_MODEL", "sonnet")]
    inp = INSTRUCTION.format(ratio=RATIOS.get(fmt, "PORTRAIT_3_4"), design_format=DESIGN_FORMATS.get(fmt, "Poster (Portrait)"), prompt=full)
    for attempt in range(4):
        try:
            proc = subprocess.run(cmd, input=inp, capture_output=True, text=True, encoding="utf-8", timeout=900, env=env)
            break
        except FileNotFoundError:          # Claude Code 자동 업데이트 중
            time.sleep(6 * (attempt + 1))
            cmd[0] = _claude()
    else:
        raise CanvaError("claude CLI 실행 파일을 찾지 못했습니다 (업데이트 중일 수 있어요).")
    try:
        result = json.loads(proc.stdout).get("result", "")
    except json.JSONDecodeError as e:
        raise CanvaError(f"Claude 응답 해석 실패: {proc.stdout[:200]} {proc.stderr[-200:]}") from e
    (out_path.parent / "canva_last_result.txt").parent.mkdir(parents=True, exist_ok=True)
    (out_path.parent / "canva_last_result.txt").write_text(result, encoding="utf-8")   # 문제 확인용 기록
    m = re.search(r"\{.*\}", result, re.S)
    data = json.loads(m.group(0), strict=False) if m else {}
    if not data.get("ok"):
        raise CanvaError(f"캔바 그림 생성 실패: {data.get('error') or result[:300]}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    last = ""
    for url in data.get("urls") or []:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "image-agent"})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob, ctype = r.read(), r.headers.get_content_type()
            if ctype.startswith("image/"):
                out_path.write_bytes(blob)
                return out_path
            last = f"이미지가 아닌 응답({ctype})"
        except Exception as e:
            last = str(e)
    raise CanvaError(f"캔바 그림 내려받기 실패: {last or '주소 없음'}")
