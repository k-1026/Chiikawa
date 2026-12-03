"""AI 눈 검수: 완성 이미지를 Gemini(이미지 이해, 무료 등급)가 직접 보고 체크리스트로 채점한다.

코드 점검(잘림·겹침·대비)이 못 잡는 것 — "캐릭터가 멀뚱하다", "템플릿 같다", "빽빽하다" — 을 잡는다.
Gemini 키가 없으면 건너뛰고 그렇게 표시한다.
"""
import json
import time
from pathlib import Path

from . import config

RUBRIC = [
    ("character", "캐릭터 연출", "캐릭터가 장면 속에서 연기하는가(자세·방향·크기에 변화와 의도가 있는가). 정면으로 나란히 서 있기만 하면 2점 이하"),
    ("not_template", "템플릿 티 없음", "손맛·의외성·리듬이 있는가. 반듯한 상자만 쌓여 있으면 2점 이하"),
    ("flow", "시선 흐름", "제목 → 캐릭터 → 핵심 정보 순으로 3초 안에 읽히는가"),
    ("density", "여백·밀도", "빽빽하지도 휑하지도 않은가. 빈 구멍이나 답답한 곳이 있으면 감점"),
    ("polish", "완성도", "겹침·어색한 줄바꿈·삐져나온 요소·흐릿한 그림이 없는가"),
]
# 홍보 포스터: 한눈에 시선 — 정보량이 아니라 컨셉·사투리 그래픽·마스코트·핵심 문구로 채점 (키는 같게 유지)
POSTER_RUBRIC = {
    "flow": "한눈에 읽히는가: 특대 축제 이름 → 마스코트 둘 → 장면 순으로 2초 안에. 날짜·장소는 작은 한 줄이면 충분(크거나 상자에 담기면 감점)",
    "density": "영화 포스터 같은 한 장의 키비주얼인가: 상자·띠·받침·글이 많으면 2점 이하, 장면·하늘·빛이 화면을 채우면 가점",
    "not_template": "장면·캐릭터·제목이 한 그림처럼 어울리는가: 캐릭터가 붙여 넣은 듯 떠 보이거나 배경 위에 글만 얹은 느낌이면 2점 이하",
}
PASS_MIN, PASS_AVG = 3, 3.6

PROMPT = """너는 까다로운 아트디렉터다. 이 시안을 실무 홍보물로 내보낼 수 있는지 냉정하게 채점한다.
점수는 1~5. 5는 '전문 디자이너가 만든 홍보물 수준', 3은 '쓸 수는 있지만 평범', 1은 '문제 있음'. 너그럽게 주지 마라.
항목:
{items}
{brief}
반드시 JSON 하나만:
{{"scores": {{"character": 0, "not_template": 0, "flow": 0, "density": 0, "polish": 0}},
 "best": "가장 좋은 점 한 줄",
 "fixes": ["고칠 점 (무엇을 어떻게, 구체적으로) 최대 4개"]}}"""


def available() -> bool:
    return bool(config.GEMINI_API_KEY)


def review(png: Path, brief: str = "", kind: str = "") -> dict:
    """반환: {scores, avg, passed, best, fixes} 또는 {skipped: 이유}"""
    if not available():
        return {"skipped": "Gemini 키가 없어 AI 눈 검수를 건너뜀"}
    from google import genai
    from google.genai import types
    from PIL import Image
    import io

    im = Image.open(png).convert("RGB")
    im.thumbnail((1100, 1600))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    rub = POSTER_RUBRIC if kind == "poster" else {}
    items = "\n".join(f"- {k} ({name}): {rub.get(k, desc)}" for k, name, desc in RUBRIC)
    prompt = PROMPT.format(items=items, brief=f"[의도]\n{brief}" if brief else "")
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    models = [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS]
    last = ""
    for attempt in range(4):
        model = models[min(attempt, len(models) - 1)]
        try:
            r = client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json"))
            data = json.loads(r.text or "{}", strict=False)
            sc = {k: max(1, min(5, int((data.get("scores") or {}).get(k, 1)))) for k, _, _ in RUBRIC}
            avg = sum(sc.values()) / len(sc)
            return {"scores": sc, "avg": round(avg, 2), "passed": min(sc.values()) >= PASS_MIN and avg >= PASS_AVG,
                    "best": str(data.get("best", "")), "fixes": [str(x) for x in (data.get("fixes") or [])][:4],
                    "model": model}
        except Exception as e:  # 503 혼잡·형식 오류 → 잠깐 쉬고 다른 모델로
            last = f"{type(e).__name__}: {str(e)[:120]}"
            time.sleep(4 * (attempt + 1))
    return {"skipped": f"AI 눈 검수 실패 ({last})"}


BG_RUBRIC = [
    ("match", "요청 일치", "요청한 장면·분위기·색감과 맞는가"),
    ("quality", "화질·완성도", "선명하고 뭉개짐·왜곡·이상한 물체가 없는가"),
    ("clean", "글자 없음", "글자·로고·워터마크·사람/캐릭터가 없는가 (있으면 1~2점)"),
    ("space", "얹기 좋은 여백", "위에 제목·캐릭터를 얹을 차분한 공간이 있는가"),
    ("mood", "홍보물 느낌", "축제·캐릭터 홍보물 배경으로 매력적인가"),
]

BG_PROMPT = """너는 까다로운 아트디렉터다. 이 그림은 홍보물(포스터·카드뉴스)의 '배경'으로 쓸 후보다.
위에 글자와 캐릭터를 나중에 얹는다. 점수는 1~5, 너그럽게 주지 마라.
[요청한 배경]
{prompt}
항목:
{items}
반드시 JSON 하나만:
{{"scores": {{"match": 0, "quality": 0, "clean": 0, "space": 0, "mood": 0}}, "note": "한 줄 평"}}"""


def score_background(png: Path, prompt: str) -> dict:
    """배경 후보 한 장 채점. 반환: {scores, avg, note, model} 또는 {skipped}"""
    if not available():
        return {"skipped": "Gemini 키가 없어 채점을 건너뜀"}
    from google import genai
    from google.genai import types
    from PIL import Image
    import io

    im = Image.open(png).convert("RGB")
    im.thumbnail((1000, 1400))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    items = "\n".join(f"- {k} ({name}): {desc}" for k, name, desc in BG_RUBRIC)
    text = BG_PROMPT.format(prompt=prompt[:800], items=items)
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    models = [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS]
    last = ""
    for attempt in range(4):
        model = models[min(attempt, len(models) - 1)]
        try:
            r = client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"), text],
                config=types.GenerateContentConfig(response_mime_type="application/json"))
            data = json.loads(r.text or "{}", strict=False)
            sc = {k: max(1, min(5, int((data.get("scores") or {}).get(k, 1)))) for k, _, _ in BG_RUBRIC}
            return {"scores": sc, "avg": round(sum(sc.values()) / len(sc), 2),
                    "note": str(data.get("note", "")), "model": model}
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:120]}"
            time.sleep(3 * (attempt + 1))
    return {"skipped": f"채점 실패 ({last})"}


def summary(r: dict) -> str:
    if r.get("skipped"):
        return r["skipped"]
    names = {k: n for k, n, _ in RUBRIC}
    return (f"평균 {r['avg']} ({'통과' if r['passed'] else '미달'}) — "
            + ", ".join(f"{names[k]} {v}" for k, v in r["scores"].items())
            + (" / 고칠 점: " + "; ".join(r["fixes"]) if r.get("fixes") else ""))
