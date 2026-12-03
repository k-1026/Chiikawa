"""사투리 문구 관리 (J파트 사전 연결).

- J파트 자료집(`J사투리사전_자료집.md`)의 표를 읽는다. 판정: 자동 사용 / ⚠️ 사람 확인 / 반려
- 에이전트에게는 '자동 사용' 단어 목록을 주고, 말풍선 등에 쓴 사투리는 ID 를 함께 적게 한다.
- 점검: 반려 단어는 막고, ⚠️ 단어와 "-노" 말끝(J02 2-5)은 '사람 확인 필요'로 표시한다.
"""
import re
from functools import lru_cache

from pathlib import Path

from . import config

_NAME = Path("사투리 사전 전체자료") / "J사투리사전_자료집.md"
_CANDIDATES = [   # J파트 최신 원본이 있으면 그것을, 없으면(팀원 컴퓨터) 에이전트에 함께 넣은 사본을 씀
    config.ROOT.parent / "세부지침안_main_20261201" / "J파트" / _NAME,
    config.ROOT.parent / "세부지침안" / "J파트" / _NAME,
    config.ROOT / "design" / "dialect" / "J사투리사전_자료집.md",
]
CORPUS = next((c for c in _CANDIDATES if c.exists()), _CANDIDATES[0])
JDIR = CORPUS.parent.parent
PRIORITY = {"생활자료(많이)": 0, "현장조사(적당히)": 1, "사전만(적게)": 2}


@lru_cache(maxsize=1)
def load() -> dict:
    """ID → {id, word, std, verdict, flags, usage, pos, example}"""
    out = {}
    if not CORPUS.exists():
        return out
    for line in CORPUS.read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\| (D\d+|S-[0-9a-f]+) \|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 9:
            continue
        _id, word, std, verdict, flags, _src, usage, pos, example = cells[:9]
        out[_id] = {"id": _id, "word": word, "std": std, "verdict": verdict, "flags": flags,
                    "usage": usage, "pos": pos, "example": example}
    return out


def catalog_text(limit: int = 160) -> str:
    """에이전트용: 자동 사용 단어 (D 단어 먼저, 그다음 생활자료 많이 쓰는 것)."""
    words = [w for w in load().values() if w["verdict"] == "자동 사용"]
    words.sort(key=lambda w: (not w["id"].startswith("D"), PRIORITY.get(w["usage"], 3), w["word"]))
    rows = [f"{w['id']} {w['word']} = {w['std']}" + (f" (예: {w['example']})" if w['example'] not in ('', '확인 안 됨', '—') else "")
            for w in words[:limit]]
    return "\n".join(rows) if rows else "(J파트 사전을 찾지 못함)"


def check(text: str, ids: list[str] | None) -> dict:
    """문구 하나를 점검한다. 반환: {status: ok|review|block, notes: [...]}"""
    db = load()
    notes, status = [], "ok"
    for _id in ids or []:
        w = db.get(_id)
        if not w:
            notes.append(f"J 자료집에 없는 ID: {_id}")
            status = "review"
        elif w["verdict"] == "반려":
            notes.append(f"반려 단어 {w['id']} {w['word']} ({w['flags']})")
            status = "block"
        elif w["verdict"].startswith("⚠️"):
            notes.append(f"⚠️ 사람 확인 필요 — {w['id']} {w['word']} ({w['flags']})")
            status = "review" if status == "ok" else status
    core = re.sub(r"[\s!?.~…,]+$", "", text or "")
    if core.endswith("노"):
        allowed = any(db.get(i, {}).get("word", "").endswith("노") and i.startswith("D") for i in ids or [])
        if not allowed:
            notes.append('⚠️ 사람 확인 필요 — "-노" 말끝 (J02 2-5: 말투 놀이·조롱으로 읽히지 않는지)')
            status = "review" if status == "ok" else status
    if text and not ids:
        notes.append("사투리 ID 가 없음 — 표준어 문구이거나, J 자료집 대조가 안 된 사투리")
    return {"status": status, "notes": notes}


# 사투리 말끝 (자료집 단어가 아니어도 사투리로 읽히는 꼴)
DIALECT_ENDINGS = re.compile(r"(데이|카노|카이|능교|니더|입니더|합니더|하이소|오이소|가이소|라카|아이가|있나\?|하나\?|"
                             r"가나\?|겠나\?|했나\?|나\?$|노$|예$|심더|씨더|그라|머꼬|뭐꼬|퍼뜩|억수로|단디|마카|쫌)")
STANDARD_ONLY = {"외지몽"}   # 표준어만 쓰는 캐릭터 (D01 2-2: 외지인 여행자)


def looks_dialect(text: str) -> list[str]:
    """자료집 단어나 사투리 말끝이 들어 있으면 그 부분을 돌려준다 (ID 없이 쓴 사투리 찾기)."""
    hits = []
    plain = re.sub(r"[!?.~…,\"'“”‘’]", " ", text or "")
    tokens = plain.split()
    for w in load().values():
        word = w["word"].split("/")[0].strip()
        if len(word) >= 3 and word in plain:
            hits.append(word)
        elif len(word) == 2 and word in tokens:
            hits.append(word)
    core = re.sub(r"[\s~…,.!]+$", "", text or "")
    for tok in tokens + [core]:
        m = DIALECT_ENDINGS.search(tok)
        if m:
            hits.append(m.group(0))
    return sorted(set(hits))


def check_speaker(speaker: str | None, text: str, ids: list[str] | None) -> dict:
    """화자 규칙까지 포함한 점검. 외지몽은 표준어만 (D01 2-2) — 사투리가 보이면 사용 불가."""
    res = check(text, ids)
    if speaker in STANDARD_ONLY:
        hits = looks_dialect(text)
        if ids or hits:
            res["status"] = "block"
            res["notes"] = [f"{speaker}은(는) 표준어만 써요 (D01 2-2: 외지인 여행자, 질문·반응형). "
                            f"사투리로 보이는 부분: {', '.join(ids or []) + (' ' if ids else '') + ', '.join(hits)}"]
        else:
            res["notes"] = [n for n in res["notes"] if "ID 가 없음" not in n]
    return res
