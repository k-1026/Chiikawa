"""설정: .env 파일과 환경변수를 읽는다 (외부 라이브러리 없이)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 이미지 에이전트/
UPSTREAM = ROOT / "upstream"                            # 원본 스킬(수정하지 않음)
SKILLS_DIR = UPSTREAM / "skills"
DATA_DIR = ROOT / "data"                                # 원본의 ~/.claude/instagram/ 자리
OUTPUTS_DIR = ROOT / "outputs"                          # 실행 결과
INPUTS_DIR = ROOT / "inputs"                            # 사용자가 넣는 참고 자료
LOCAL_SKILLS_DIR = ROOT / "skills_local"               # 우리가 만든 스킬 (poster 등)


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


# LLM 백엔드: auto | openai | gemini | claude_cli
#   auto = OPENAI_API_KEY 있으면 openai, 아니면 GEMINI_API_KEY 있으면 gemini, 둘 다 없으면 claude_cli
LLM_BACKEND = get("LLM_BACKEND", "auto")
OPENAI_API_KEY = get("OPENAI_API_KEY")
OPENAI_MODEL = get("OPENAI_MODEL", "gpt-5.5")
OPENAI_IMAGE_MODEL = get("OPENAI_IMAGE_MODEL", "gpt-image-2")
GEMINI_API_KEY = get("GEMINI_API_KEY") or get("GOOGLE_API_KEY")
GEMINI_MODEL = get("GEMINI_MODEL", "gemini-3.8-flash")  # 무료 등급 (2026-12 기준)
# 위 모델을 못 쓰면(없어짐·한도) 차례로 바꿔 시도할 무료 모델들
GEMINI_FALLBACK_MODELS = [m.strip() for m in get(
    "GEMINI_FALLBACK_MODELS", "gemini-3.6-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite").split(",") if m.strip()]
GEMINI_IMAGE_MODEL = get("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")  # 나노 바나나 2
GEMINI_IMAGE_SIZE = get("GEMINI_IMAGE_SIZE", "1K")   # 0.5K / 1K / 2K / 4K (클수록 비쌈)
# AI 배경 이미지
#   pollinations = 무료(기본, 키 없이 45초에 1장·워터마크, POLLINATIONS_API_KEY 무료 가입 시 제한 없음)
#   gemini / openai = 유료(장당 요금)   off = 끔
AI_IMAGE_PROVIDER = get("AI_IMAGE_PROVIDER", "canva")   # canva(기본, Claude Code 의 캔바 연결) / pollinations / gemini / openai / off
POLLINATIONS_API_KEY = get("POLLINATIONS_API_KEY")
MAX_AI_IMAGES = int(get("MAX_AI_IMAGES", "3"))  # 에이전트 1회 실행당 최대 장수 (0 이면 끔)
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
    if LLM_BACKEND in ("openai", "gemini", "claude_cli"):
        return LLM_BACKEND
    if OPENAI_API_KEY:
        return "openai"
    return "gemini" if GEMINI_API_KEY else "claude_cli"


def resolve_image_provider() -> str:
    """AI 배경 이미지를 만들 곳: pollinations(무료) / gemini / openai / "" (끔)."""
    p = AI_IMAGE_PROVIDER.lower()
    if p == "off" or MAX_AI_IMAGES <= 0:
        return ""
    if p == "gemini":
        return "gemini" if GEMINI_API_KEY else ""
    if p == "openai":
        return "openai" if OPENAI_API_KEY else ""
    if p == "canva":
        return "canva"
    return "pollinations"
