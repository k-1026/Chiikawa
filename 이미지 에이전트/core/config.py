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
# 나노 바나나 2 한도를 다 쓰면 차례로 넘어갈 Gemini 이미지 모델 (다 쓰면 AI_IMAGE_ORDER 의 다음 곳으로)
GEMINI_IMAGE_FALLBACK_MODELS = [m.strip() for m in get(
    "GEMINI_IMAGE_FALLBACK_MODELS", "gemini-nano-banana-2.1,gemini-3.1-flash-lite-image,gemini-2.5-flash-image").split(",") if m.strip()]
GEMINI_IMAGE_SIZE = get("GEMINI_IMAGE_SIZE", "2K")   # 최종본 크기 0.5K / 1K / 2K / 4K (클수록 비쌈, A3 포스터는 2K 추천)
# 추천 시안(초안)용 — 가장 싼 나노 바나나 2 Lite 를 작은 크기로
GEMINI_IMAGE_DRAFT_MODELS = [m.strip() for m in get(
    "GEMINI_IMAGE_DRAFT_MODELS", "gemini-3.1-flash-lite-image,gemini-2.5-flash-image").split(",") if m.strip()]
GEMINI_IMAGE_DRAFT_SIZE = get("GEMINI_IMAGE_DRAFT_SIZE", "0.5K")
# AI 배경 이미지
#   pollinations = 무료(기본, 키 없이 45초에 1장·워터마크, POLLINATIONS_API_KEY 무료 가입 시 제한 없음)
#   gemini / openai = 유료(장당 요금)   off = 끔
AI_IMAGE_PROVIDER = get("AI_IMAGE_PROVIDER", "gemini")   # off 로 두면 AI 배경을 끔 (그 밖의 값은 아래 순서를 따름)
# 배경 이미지를 만들 순서: 앞에서부터 쓰고, 실패·한도 초과면 다음으로 넘어감
#   gemini = 나노 바나나 2(기본)  canva = 캔바 연결  openai = gpt-image  pollinations = 무료(마지막 안전망)
AI_IMAGE_ORDER = [p.strip().lower() for p in get(
    "AI_IMAGE_ORDER", "gemini,canva,openai,pollinations").split(",") if p.strip()]
# 추천 시안(초안) 단계: 나노 바나나 2 Lite 저해상도(GEMINI_IMAGE_DRAFT_*) → 실패 시 무료. 고화질은 최종본에만 씀
AI_IMAGE_ORDER_DRAFT = [p.strip().lower() for p in get(
    "AI_IMAGE_ORDER_DRAFT", "gemini,pollinations").split(",") if p.strip()]
# 후보 비교(기본 꺼짐 — 켜면 한 장에 여러 모델 요금이 나감): 아래 모델들로 배경을 한 장씩 만들고 AI 눈이 채점해 가장 좋은 것을 씀
AI_IMAGE_COMPARE = get("AI_IMAGE_COMPARE", "off").lower() not in ("off", "0", "false", "no")
AI_IMAGE_COMPARE_MODELS = [p.strip().lower() for p in get(
    "AI_IMAGE_COMPARE_MODELS", "gemini,canva,openai").split(",") if p.strip()]
POLLINATIONS_API_KEY = get("POLLINATIONS_API_KEY")
# 레퍼런스(고정 레퍼런스 + 인터넷 조사)를 쓸지. 기본 끔 (2026-12-03 사용자 결정: 레퍼런스 빼고 진행)
USE_REFERENCES = get("USE_REFERENCES", "off").lower() in ("on", "1", "true", "yes")
MAX_AI_IMAGES = int(get("MAX_AI_IMAGES", "3"))  # 에이전트 1회 실행당 최대 장수 (0 이면 끔)
CLAUDE_CLI = get("CLAUDE_CLI", "claude")
CLAUDE_MODEL = get("CLAUDE_MODEL", "opus")

# 루프 통제
MAX_STEPS = int(get("MAX_STEPS", "30"))
# 시안(이름)별 render_design 최대 횟수 — 넘으면 다음 안으로 (토큰 절약)
MAX_RENDERS_PER_DESIGN = int(get("MAX_RENDERS_PER_DESIGN", "6"))
# AI 에게 다시 보낼 때 이보다 오래된 긴 기록은 줄여서 보냄 (최근 메시지 수)
KEEP_FULL_MESSAGES = int(get("KEEP_FULL_MESSAGES", "4"))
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


def image_providers(stage: str = "final") -> list[str]:
    """AI 배경을 시도할 순서 (키가 없는 곳은 뺌). 빈 목록이면 AI 배경 끔.
    stage="draft"(추천 시안) 면 무료 순서(AI_IMAGE_ORDER_DRAFT), 그 밖엔 최종 순서(AI_IMAGE_ORDER)."""
    if AI_IMAGE_PROVIDER.lower() == "off" or MAX_AI_IMAGES <= 0:
        return []
    usable = {"gemini": bool(GEMINI_API_KEY), "openai": bool(OPENAI_API_KEY),
              "canva": True, "pollinations": True}
    order = [p for p in (AI_IMAGE_ORDER_DRAFT if stage == "draft" else AI_IMAGE_ORDER) if usable.get(p)]
    return list(dict.fromkeys(order)) or ["pollinations"]


def resolve_image_provider() -> str:
    """지금 맨 먼저 쓸 AI 배경 모델 ("" 이면 끔)."""
    order = image_providers()
    return order[0] if order else ""
