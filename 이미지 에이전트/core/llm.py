"""LLM 호출만 담당하는 얇은 층. 모델을 바꿔도 루프·도구 코드는 그대로다.

각 백엔드는 complete(system, messages) -> str 하나만 구현한다.
messages 는 [{"role": "user"|"assistant", "content": str}, ...] 형식이며,
대화 기록은 루프(loop.py)가 에이전트마다 따로 만들고 유지한다.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time

from . import config


class LLMError(RuntimeError):
    pass


class ClaudeCLIBackend:
    """사용자의 Claude 로그인(구독 토큰)으로 `claude -p` 를 '텍스트 생성기'로만 쓴다.

    Claude Code 의 도구·MCP·설정·세션 저장을 모두 끄고(--tools "" 등)
    순수하게 '프롬프트 -> 답변' 한 번만 받는다. 루프와 도구 실행은 우리 코드가 한다.
    """

    name = "claude_cli"

    def __init__(self, model: str | None = None):
        self.model = model or config.CLAUDE_MODEL
        exe = shutil.which(config.CLAUDE_CLI) or shutil.which(config.CLAUDE_CLI + ".cmd")
        if not exe:
            raise LLMError(
                "claude CLI 를 찾지 못했습니다. Claude Code 를 설치·로그인하거나 "
                ".env 에 GEMINI_API_KEY 를 넣어 Gemini 백엔드를 쓰세요."
            )
        self.exe = exe

    @staticmethod
    def _render(messages: list[dict]) -> str:
        # CLI 는 매번 새 세션이므로 우리가 가진 대화 기록 전체를 한 덩어리로 넘긴다.
        parts = ["아래는 지금까지의 대화 기록이다. 마지막 차례에 이어서 응답하라.\n"]
        for m in messages:
            tag = "USER" if m["role"] == "user" else "ASSISTANT(너의 이전 응답)"
            parts.append(f"<<<{tag}>>>\n{m['content']}\n")
        parts.append("<<<ASSISTANT(지금 응답)>>>")
        return "\n".join(parts)

    def complete(self, system: str, messages: list[dict]) -> str:
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(system)
            sys_path = f.name
        cmd = [
            self.exe, "-p",
            "--output-format", "json",
            "--system-prompt-file", sys_path,
            "--tools", "",
            "--no-session-persistence",
            "--strict-mcp-config",
            "--setting-sources", "",
            "--model", self.model,
        ]
        try:
            proc = subprocess.run(
                cmd, input=self._render(messages), capture_output=True,
                text=True, encoding="utf-8", timeout=config.LLM_TIMEOUT, env=env,
            )
        except subprocess.TimeoutExpired as e:
            raise LLMError(f"claude CLI 응답 시간 초과({config.LLM_TIMEOUT}s)") from e
        finally:
            os.unlink(sys_path)
        if proc.returncode != 0 and not proc.stdout.strip():
            raise LLMError(f"claude CLI 오류: {proc.stderr.strip()[:500]}")
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError as e:
            raise LLMError(f"claude CLI 출력 해석 실패: {proc.stdout[:300]}") from e
        if data.get("is_error"):
            raise LLMError(f"claude CLI 오류: {str(data.get('result'))[:500]}")
        return data.get("result") or ""


class GeminiBackend:
    """Google Gemini API (google-genai SDK). .env 의 GEMINI_API_KEY 사용."""

    name = "gemini"

    def __init__(self, model: str | None = None):
        if not config.GEMINI_API_KEY:
            raise LLMError("GEMINI_API_KEY 가 없습니다. .env 에 넣어 주세요.")
        try:
            from google import genai  # noqa: F401
        except ImportError as e:
            raise LLMError("pip install google-genai 가 필요합니다.") from e
        from google import genai
        self.client = genai.Client(api_key=config.GEMINI_API_KEY)
        self.model = model or config.GEMINI_MODEL

    def complete(self, system: str, messages: list[dict]) -> str:
        from google.genai import types
        contents = [
            types.Content(
                role="user" if m["role"] == "user" else "model",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
        )
        last_err = None
        for attempt in range(3):
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=contents, config=cfg,
                )
                return resp.text or ""
            except Exception as e:  # 네트워크·한도 오류는 잠깐 쉬고 재시도
                last_err = e
                time.sleep(2 * (attempt + 1))
        raise LLMError(f"Gemini 호출 실패: {last_err}")


def make_backend(name: str | None = None):
    name = name or config.resolve_backend()
    if name == "gemini":
        return GeminiBackend()
    if name == "claude_cli":
        return ClaudeCLIBackend()
    raise LLMError(f"알 수 없는 백엔드: {name}")
