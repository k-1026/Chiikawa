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
            for attempt in range(4):
                try:
                    proc = subprocess.run(
                        cmd, input=self._render(messages), capture_output=True,
                        text=True, encoding="utf-8", timeout=config.LLM_TIMEOUT, env=env,
                    )
                    break
                except FileNotFoundError:
                    # Claude Code 가 스스로 업데이트하는 순간 실행 파일이 잠깐 사라진다 → 잠시 뒤 다시 찾는다
                    time.sleep(6 * (attempt + 1))
                    exe = shutil.which(config.CLAUDE_CLI) or shutil.which(config.CLAUDE_CLI + ".cmd")
                    if exe:
                        self.exe = cmd[0] = exe
            else:
                raise LLMError("claude CLI 실행 파일을 찾지 못했습니다 (업데이트 중일 수 있어요).")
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
        self._tried = {self.model}

    def _next_model(self) -> str | None:
        for m in config.GEMINI_FALLBACK_MODELS:
            if m not in self._tried:
                self._tried.add(m)
                return m
        return None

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
        from google.genai import errors
        last_err = None
        for attempt in range(6):
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=contents, config=cfg,
                )
                return resp.text or ""
            except errors.ClientError as e:
                msg = str(e)
                if "API key not valid" in msg or "API_KEY_INVALID" in msg:
                    raise LLMError("Gemini 키가 올바르지 않습니다. .env 의 GEMINI_API_KEY 를 확인하세요.") from e
                if e.code == 403:
                    raise LLMError(f"Gemini 키 권한 문제(403): {msg[:200]}") from e
                if e.code == 404 or "not found" in msg.lower() or "no longer available" in msg.lower():
                    nxt = self._next_model()
                    if nxt:
                        print(f"  (Gemini 모델 '{self.model}' 을 쓸 수 없어 '{nxt}' 로 바꿈)", flush=True)
                        self.model = nxt
                        continue
                    raise LLMError(f"Gemini 모델 '{self.model}' 을(를) 쓸 수 없습니다. "
                                   ".env 의 GEMINI_MODEL 을 바꾸세요.") from e
                if e.code == 429:
                    # 무료 등급은 분당 호출 수 제한이 있다. 잠깐 기다렸다가 다시 시도한다.
                    last_err = e
                    if "PerDay" in msg or "per day" in msg.lower():  # 하루 한도: 기다려도 소용없으니 다른 무료 모델로
                        nxt = self._next_model()
                        if nxt:
                            print(f"  (Gemini '{self.model}' 오늘 무료 한도 소진, '{nxt}' 로 바꿈)", flush=True)
                            self.model = nxt
                            continue
                    wait = 20 * (attempt + 1)
                    print(f"  (Gemini 호출 한도에 걸림, {wait}초 기다렸다 다시 시도 {attempt + 1}/6)", flush=True)
                    time.sleep(wait)
                    continue
                raise LLMError(f"Gemini 요청 오류({e.code}): {msg[:300]}") from e
            except errors.ServerError as e:  # 5xx: 잠깐 쉬고 재시도. 붐비면(503) 두 번째부터 다른 무료 모델로 (대사투 사이트 연결 때 추가)
                last_err = e
                if attempt >= 1 and (nxt := self._next_model()):
                    print(f"  (Gemini '{self.model}' 이 붐벼서 '{nxt}' 로 바꿈)", flush=True)
                    self.model = nxt
                    continue
                time.sleep(5 * (attempt + 1))
            except Exception as e:  # 네트워크 오류 등
                last_err = e
                time.sleep(5 * (attempt + 1))
        if isinstance(last_err, errors.ClientError) and last_err.code == 429 and (nxt := self._next_model()):
            print(f"  (Gemini '{self.model}' 무료 한도 소진, '{nxt}' 로 바꿔 다시 시도)", flush=True)
            self.model = nxt
            return self.complete(system, messages)
        if isinstance(last_err, errors.ClientError) and last_err.code == 429:
            raise LLMError("Gemini 호출 한도를 넘었습니다(429). 무료 등급의 하루 한도를 다 썼을 수 있어요. "
                           "내일 다시 하거나 .env 의 GEMINI_MODEL 을 더 가벼운 모델로 바꾸세요.") from last_err
        raise LLMError(f"Gemini 호출 실패: {last_err}")


class OpenAIBackend:
    """OpenAI API (openai SDK, Responses API). .env 의 OPENAI_API_KEY 사용 (Codex 와 같은 키)."""

    name = "openai"

    def __init__(self, model: str | None = None):
        if not config.OPENAI_API_KEY:
            raise LLMError("OPENAI_API_KEY 가 없습니다. .env 에 넣어 주세요.")
        try:
            from openai import OpenAI
        except ImportError as e:
            raise LLMError("pip install openai 가 필요합니다.") from e
        self.client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=config.LLM_TIMEOUT)
        self.model = model or config.OPENAI_MODEL

    def complete(self, system: str, messages: list[dict]) -> str:
        import openai
        try:
            resp = self.client.responses.create(
                model=self.model,
                instructions=system,
                input=[{"role": m["role"], "content": m["content"]} for m in messages],
                text={"format": {"type": "json_object"}},
            )
        except openai.AuthenticationError as e:
            raise LLMError("OpenAI 키가 올바르지 않습니다(401). .env 의 OPENAI_API_KEY 를 확인하세요.") from e
        except openai.NotFoundError as e:
            raise LLMError(f"OpenAI 모델 '{self.model}' 을(를) 쓸 수 없습니다. .env 의 OPENAI_MODEL 을 바꾸세요.") from e
        except openai.RateLimitError as e:
            raise LLMError(f"OpenAI 사용 한도 초과 또는 결제 필요(429): {e}") from e
        except openai.APIError as e:
            raise LLMError(f"OpenAI 호출 실패: {e}") from e
        return resp.output_text or ""


def make_backend(name: str | None = None):
    name = name or config.resolve_backend()
    if name == "openai":
        return OpenAIBackend()
    if name == "gemini":
        return GeminiBackend()
    if name == "claude_cli":
        return ClaudeCLIBackend()
    raise LLMError(f"알 수 없는 백엔드: {name}")
