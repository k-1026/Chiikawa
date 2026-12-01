"""설정: .env 파일과 환경변수를 읽는다 (외부 라이브러리 없이)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 이미지 에이전트/
UPSTREAM = ROOT / "upstream"                            # 원본 스킬(수정하지 않음)
SKILLS_DIR = UPSTREAM / "skills"
DATA_DIR = ROOT / "data"                                # 원본의 ~/.claude/instagram/ 자리
OUTPUTS_DIR = ROOT / "outputs"                          # 실행 결과
INPUTS_DIR = ROOT / "inputs"                            # 사용자가 넣는 참고 자료


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:   # 이미 설정된 환경변수가 우선
            os.environ[key] = value


_load_dotenv(ROOT / ".env")


def get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# LLM 백엔드: auto(키 있으면 gemini, 없으면 claude_cli) | gemini | claude_cli
LLM_BACKEND = get("LLM_BACKEND", "auto")
GEMINI_API_KEY = get("GEMINI_API_KEY") or get("GOOGLE_API_KEY")
GEMINI_MODEL = get("GEMINI_MODEL", "gemini-2.5-pro")
GEMINI_IMAGE_MODEL = get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
CLAUDE_CLI = get("CLAUDE_CLI", "claude")
CLAUDE_MODEL = get("CLAUDE_MODEL", "opus")

# 루프 통제
MAX_STEPS = int(get("MAX_STEPS", "30"))
MAX_PARSE_FAILS = int(get("MAX_PARSE_FAILS", "3"))
LLM_TIMEOUT = int(get("LLM_TIMEOUT", "600"))

# 렌더링
CHROME_PATH = get("CHROME_PATH")
SLIDE_W, SLIDE_H = 1080, 1350


def resolve_backend() -> str:
    if LLM_BACKEND in ("gemini", "claude_cli"):
        return LLM_BACKEND
    return "gemini" if GEMINI_API_KEY else "claude_cli"
