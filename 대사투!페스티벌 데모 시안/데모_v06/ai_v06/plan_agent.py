"""대화 내용을 '대사투! 페스티벌 기획안(8개 항목)' 필드로 정리하는 에이전트.
search_docs 로 main 자료를 찾아 사실(기간·장소 등)을 확인하고, 대화에서 정해진 것만 채운다."""
import json
import re
import threading
from pathlib import Path

from agent_core import agents, loop, models
import config  # noqa: F401  환경변수와 자료 경로를 먼저 준비한다
from tool import TOOL_FUNCS, TOOL_SPECS

KEYS = {
    "festival_name": "축제 이름(컨셉 포함)", "concept": "컨셉 한 줄", "period": "개최 기간", "place": "개최 장소",
    "host": "주최·주관", "visitors": "예상 관람객 / 순간 최대 인원", "budget_total": "총 사업비",
    "goal": "핵심 목표", "necessity": "필요성", "differentiation": "차별화 전략",
    "programs": "[{name, desc}] 프로그램 3~5개", "schedule": "일정표 행들. 한 행은 [구분(낮/저녁/밤), 1일차, 2일차, …]이며 개최 기간의 날짜 수만큼 칸을 둔다(selections 의 schedule_days 참고). 마지막 날 행사는 마지막 칸에 둔다",
    "layout": "배치도 설명", "stay_link": "체류·상권 연결", "mascot": "마스코트(대키미·외지몽) 활용",
    "scale": "운영 규모(부스·인력)", "partners": "협력 기관·네트워크", "prep": "준비 단계 일정",
    "budget_items": "[{item, basis, amount}] 사업비 항목", "safety_staff": "안전 인력", "safety_peak": "순간 최대·동시 수용 인원",
    "safety_org": "안전관리 조직·인파·교통 대책", "heat": "폭염 대응", "cautions": "유의 사항",
    "effects": "기대효과",
    "scope": "사업 범위·구역(장소의 구역 범위)", "budget_vat": "예산의 부가세 포함 여부", "prep_period": "준비 기간", "report_due": "결과보고 제출 기한(행사 종료 후 며칠 이내)",
    "promo_pre": "사전 홍보 전략", "promo_off": "오프라인 홍보(옥외·인쇄물)", "promo_on": "온라인 홍보(SNS·유튜브·언론)", "report_plan": "보고 일정(착수·중간·결과)",
    "permits": "인허가·민원 대응", "opinion": "주민·상인 의견수렴 방법", "kpi": "[{metric, method, target}] 성과지표(예: 방문객 수, 매출 변동, 참여 인원)와 측정 방법", "org_intro": "신청 단체 소개", "track_record": "동종 행사 실적", "commitment": "자기부담 확약",
}

AGENT = agents.load(Path(__file__).resolve().parent / "정의", known_tools=set(TOOL_SPECS))["planner"]
SYSTEM = AGENT["prompt"].replace(
    "%KEYS%", json.dumps(KEYS, ensure_ascii=False, indent=1))


def _parse(text: str) -> dict:
    t = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("JSON을 찾지 못했어요")
    return json.loads(t[a:b + 1])


def _revised(first, text):
    new = {k: v for k, v in _parse(text).items() if k in KEYS}
    if not new:
        raise ValueError("고친 글에 기획안 항목이 없어요")
    return {**first, **new}


MIN_SEARCHES, MAX_SEARCHES = 2, 5   # planner.md 의 검색 규칙을 코드가 지키게 한다


def write_plan(transcript: list, selections: str = "", choice=None) -> dict:
    """choice 는 화면에서 고른 모델(ai_review_v06.Choice). 없으면 기본 모델."""
    lines = [f"{'사용자' if m.get('role') == 'user' else '대키미봇'}: {str(m.get('text', ''))[:600]}"
             for m in transcript[-40:] if str(m.get("text", "")).strip()]
    q = "## 대화 기록\n" + "\n".join(lines) + (f"\n\n## 사용자가 고른 선택\n{selections}" if selections else "") + \
        "\n\n위 내용으로 기획안 JSON을 작성해."
    searches, lock = [], threading.Lock()

    def search(query):
        with lock:
            if len(searches) >= MAX_SEARCHES:
                return "실행하지 않았습니다: 검색은 %d번까지입니다. 받은 결과로 답하세요." % MAX_SEARCHES
            searches.append(query)
        return TOOL_FUNCS["search_docs"](query)

    def todo(steps):
        if len(searches) >= MIN_SEARCHES:
            return None
        return ("[안내] 아직 답을 받을 수 없다. search_docs 를 %d번 이상 부른 뒤에 JSON 을 써라. (지금 %d번)"
                % (MIN_SEARCHES, len(searches)))

    funcs = {name: (search if name == "search_docs" else TOOL_FUNCS[name]) for name in AGENT["tools"]}
    out = loop.run(choice.writer if choice else models.default_model(), SYSTEM, q, [TOOL_SPECS[t] for t in AGENT["tools"]],
                   funcs, max_steps=8, parallel=True, until=todo)  # 여러 검색을 한 번에 부르면 동시에 찾는다
    if not out["finished"]:
        raise ValueError(out["reply"])
    raw = out["reply"]
    f = _parse(raw)
    if choice:  # 고친 글에서 빠진 항목은 처음 값을 남긴다
        first = f
        f = choice.polish(raw, first, q, SYSTEM, lambda text: _revised(first, text))
    f["_searches"] = searches
    return f
