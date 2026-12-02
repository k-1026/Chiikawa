# -*- coding: utf-8 -*-
"""요청 문장 → 에이전트에 넣을 축약 지침 묶음을 고른다 (라우터).

python -X utf8 -I output/지침_축약/_tools/route.py "10미 부스 배치 다시 짜줘"
python -X utf8 -I output/지침_축약/_tools/route.py "B-2 재배분" --top 3
python -X utf8 -I output/지침_축약/_tools/route.py "골든벨 신청" --json
python -X utf8 -I output/지침_축약/_tools/route.py "스탬프 보상" --paths   # 파일 경로만 (하네스가 그대로 읽게)

고르는 순서
1. 요청에 지침 ID·별칭(B02, B-2, P0-3, D03-01, Y.지도)이 있으면 그 지침을 바로 고른다.
2. 팀 라우팅표(순환형축제에이전트/지침/라우팅표.md)의 "요청 유형·예시 요청"과 요청을 비교해 행을 고른다.
   → 그 행의 호출 파트, 같이 볼 원본, 단계 검증을 따른다.
3. 고른 파트 안에서 지침 제목·입력·미확정·축약본 본문과 요청이 얼마나 겹치는지로 지침을 고른다.
4. 늘 넣는 것: 공통/00_공통규칙.md + P/P10.md (공통 규칙 머리말: 하네스는 둘을 모든 파트 지침 앞에 넣는다).
5. 고른 지침의 defers_to(원본지정표: 그 값의 원본 파트)는 "참고 원본"으로 붙인다.
라우팅표에 맞는 행이 없고 ID도 없으면 정하지 않고 "담당자에게 어떤 파트 일인지 묻기"를 돌려준다 (라우팅표 규칙).
"""
import argparse
import math
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]          # output/지침_축약
REPO = __import__("subprocess").run(["git", "-C", str(BASE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()  # 이 폴더가 든 저장소
ALWAYS = ["공통/00_공통규칙.md", "P/P10.md"]
STOP = set("해줘 다시 좀 하고 하는 있는 어떻게 무엇 뭐 것 거 수 등 및 또는 그리고 에서 으로 로 를 을 이 가 은 는 의 와 과 도 만 해 줘 짜줘 정리 알려줘 만들어줘 써줘 봐줘".split())


# ---------- 읽기 ----------
def manifest():
    return json.loads((BASE / "manifest.json").read_text("utf-8"))


def read_routing(man):
    """라우팅표.md 를 git 에서 읽어 행 목록으로. 못 읽으면 manifest 의 harness.routes 를 모은다."""
    ref, path = man["meta"]["ref"], man["meta"]["harness_refs"]["routing"]
    try:
        text = subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{path}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    except Exception:
        text = ""
    rows = []
    for ln in text.splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) != 5 or cells[0] in ("요청 유형",) or set(cells[0]) <= set("-: "):
            continue
        rows.append({"요청 유형": cells[0], "예시 요청": cells[1], "호출": cells[2],
                     "같이 볼 원본": cells[3], "단계 검증": cells[4]})
    if rows:
        return rows
    seen, out = set(), []
    for g in man["guidelines"]:
        for r in g["harness"]["routes"]:
            k = r.get("요청 유형")
            if k and k not in seen:
                seen.add(k)
                out.append({"요청 유형": k, "예시 요청": "", "호출": r.get("호출", ""),
                            "같이 볼 원본": ", ".join(r.get("같이 볼 원본", [])), "단계 검증": r.get("단계 검증", "")})
    return out


def short_text(g):
    p = BASE / g["prompt_file"]
    return p.read_text("utf-8") if p.exists() else ""


# ---------- ID·별칭 ----------
def alias_map(man):
    m = {}
    for g in man["guidelines"]:
        for a in [g["id"]] + g.get("aliases", []):
            m[a.upper()] = g["id"]
    return m


ID_PAT = re.compile(r"(?<![A-Za-z0-9])(P0-\d{1,2}|[A-KPY]\d{2}-\d{2}|[A-KPY]-\d{1,2}(?:-\d)?|[A-KPY]\d{2}(?:\d{2})?)(?![0-9])", re.I)


def resolve_ref(tok, amap, man):
    """'P0-4', 'D-1', 'G-3', 'Y.지도', 'H-10' 같은 표기를 지침 ID 목록으로. 지침이 아니면 [] ."""
    t = tok.strip()
    if not t or t in ("—", "-", "없음"):
        return []
    if "Y.지도" in t or t.startswith("세부지침안/Y"):
        return [g["id"] for g in man["guidelines"] if g["id"] in ("Y01", "Y02")]
    ids = []
    for m in ID_PAT.finditer(t):
        k = m[1].upper()
        if k in amap:
            ids.append(amap[k])
        else:  # H-10 → H10 처럼 두 자리로 맞춰 본다
            mm = re.fullmatch(r"([A-KPY])0?-?(\d{1,2})", k)
            if mm and f"{mm[1]}{int(mm[2]):02d}" in amap:
                ids.append(amap[f"{mm[1]}{int(mm[2]):02d}"])
    return ids


# ---------- 점수 ----------
def grams(s):
    """한국어 합성어도 잡히게 낱말 + 글자 2-gram."""
    s = re.sub(r"[`*_#>|()\[\]{}\"'“”‘’·,.:;!?~/\\-]", " ", s.lower())
    words = [w for w in s.split() if w not in STOP and len(w) > 1]
    out = set(words)
    for w in words:
        out |= {w[i:i + 2] for i in range(len(w) - 1)}
    return out


def overlap(q, text):
    t = grams(text)
    return sum(1 for x in q if x in t) / max(1, len(q))


_DOCS = {}


def doc_index(G):
    """지침별 검색용 글(제목·입력·미확정·축약본)과 글자조각 빈도(df). 흔한 말은 가볍게, 드문 말은 무겁게 센다."""
    if not _DOCS:
        import math
        docs, raw = {}, {}
        for i, g in G.items():
            raw[i] = (g["title"] + " " + short_text(g)).lower()
            docs[i] = grams(g["title"] + " " + " ".join(g.get("inputs", [])) + " " + " ".join(g.get("open_issues", [])) + " " + short_text(g))
        df = {}
        for s in docs.values():
            for x in s:
                df[x] = df.get(x, 0) + 1
        n = len(docs)
        _DOCS.update(docs=docs, raw=raw, idf={x: math.log((n + 1) / (c + 0.5)) for x, c in df.items()}, n=n)
    return _DOCS


def wscore(q, i, G):
    d = doc_index(G)
    idf = d["idf"]
    total = sum(idf.get(x, 0.0) for x in q) or 1.0
    # 많이 나올수록 조금 더 (1번 0.5 → 7번 이상 1.0)
    body = sum(idf.get(x, 0.0) * min(1.0, 0.5 + 0.17 * math.log2(1 + d["raw"][i].count(x)))
               for x in q if x in d["docs"][i]) / total
    t = grams(G[i]["title"])
    title = sum(idf.get(x, 0.0) for x in q if x in t) / total
    return 2 * title + body


def part_of(call):
    return re.findall(r"part-agent ([A-KPY])", call)


# ---------- 라우팅 ----------
def route(req, top=3, man=None, show_all=False):
    man = man or manifest()
    amap = alias_map(man)
    G = {g["id"]: g for g in man["guidelines"]}
    rows = read_routing(man)
    q = grams(ID_PAT.sub(" ", req.replace("Y.지도", "지도")))   # ID 표기 자체는 점수에서 뺀다
    res = {"요청": req, "라우팅표 행": None, "호출": None, "단계 검증": None,
           "지침": [], "같이 볼 원본": [], "참고 원본(defers_to)": [], "늘 넣는 파일": ALWAYS, "메모": []}

    # 1) 직접 지정한 ID
    direct = []
    for m in ID_PAT.finditer(req):
        direct += resolve_ref(m[1], amap, man)
    if "Y.지도" in req:
        direct += ["Y01", "Y02"]
    direct = list(dict.fromkeys(direct))

    # 2) 라우팅표 행
    scored = sorted(((overlap(q, r["요청 유형"] + " " + r["예시 요청"]), i) for i, r in enumerate(rows)), reverse=True)
    row = None
    not_in_table = False
    if scored and scored[0][0] >= 0.15:
        row = rows[scored[0][1]]
        if row["요청 유형"] == "표에 없음":
            row, not_in_table = None, True
    # 2-1) 예시 요청에 없는 말(예: "골든벨")은 지침 제목으로 파트를 추정해 그 파트를 부르는 행을 쓴다 (추정이라고 표시)
    if not row and not direct and not not_in_table:
        best = sorted(((overlap(q, g["title"]), g["id"]) for g in G.values()), reverse=True)
        if best and best[0][0] >= 0.5:
            p = G[best[0][1]]["part"]
            cand = [r for r in rows if p in part_of(r["호출"])[:1]] or [r for r in rows if p in part_of(r["호출"])]
            if cand:
                row = cand[0]
                res["메모"].append(f"라우팅표 예시에 직접 없는 요청 — 지침 제목({best[0][1]} {G[best[0][1]]['title']})으로 '{row['요청 유형']}' 행을 추정함. 맞는지 확인 권장")
    parts = []
    if row:
        res.update({"라우팅표 행": row["요청 유형"], "호출": row["호출"], "단계 검증": row["단계 검증"]})
        parts = part_of(row["호출"])
        for tok in re.split(r"[,·]", row["같이 볼 원본"]):
            for i in resolve_ref(tok, amap, man):
                res["같이 볼 원본"].append(i)
            if tok.strip() and not resolve_ref(tok, amap, man) and tok.strip() not in ("—",):
                res["메모"].append(f"같이 볼 원본 '{tok.strip()}'은 축약 지침이 아님 — 원문 위치에서 읽음")
        if len(scored) > 1 and scored[1][0] >= 0.6 * scored[0][0] and scored[1][0] >= 0.15:
            res["메모"].append(f"다른 후보 행: {rows[scored[1][1]]['요청 유형']} (점수 비슷함 — 애매하면 담당자 확인)")
    if direct:
        parts = list(dict.fromkeys(parts + [G[i]["part"] for i in direct]))

    if not row and not direct:
        res["메모"].append("라우팅표에 맞는 요청 유형이 없음 → 정하지 않고 담당자에게 어떤 파트 일인지 묻는다 (라우팅표 '표에 없음')")
        # 참고용 후보만 보여 준다
        cand = sorted(((overlap(q, g["title"] + " " + " ".join(g.get("inputs", []))), g["id"]) for g in G.values()), reverse=True)[:top]
        res["참고 후보(확정 아님)"] = [{"id": i, "title": G[i]["title"], "점수": round(s, 2)} for s, i in cand if s > 0]
        return res

    # 3) 파트 안에서 지침 고르기
    pool = [g for g in G.values() if g["part"] in parts] if parts else list(G.values())
    sc = sorted(((wscore(q, g["id"], G), g["id"]) for g in pool), reverse=True)
    if parts and sc:
        always_ids = {Path(f).stem for f in ALWAYS}
        out = sorted(((wscore(q, i, G), i) for i in G if G[i]["part"] not in parts and i not in always_ids), reverse=True)
        if out and out[0][0] > sc[0][0] * 1.2 and out[0][0] >= 0.5:
            o = G[out[0][1]]
            res["메모"].append(f"다른 파트 지침이 요청에 더 맞음: {o['id']} {o['title']} ({o['part']}파트, 점수 {out[0][0]:.2f} > {sc[0][0]:.2f}) — 라우팅표 행이 맞는지 확인 권장")
    chosen = list(direct)
    for s, i in sc:
        if len(chosen) >= max(top, len(direct)):
            break
        if i not in chosen and s > 0 and q:
            chosen.append(i)
    if not chosen and sc:
        chosen = [sc[0][1]]
    score = dict((i, s) for s, i in sc)
    for i in chosen:
        g = G[i]
        res["지침"].append({"id": i, "title": g["title"], "part": g["part"], "status": g.get("status"),
                           "file": g["prompt_file"], "점수": round(score.get(i, 9.99), 2) if i not in direct else "지정"})
        for d in g["harness"].get("defers_to", []):
            # 요청과 관련 있는 원본지정 항목만 (모든 지침에 붙는 스탬프·타임테이블 같은 항목이 매번 끼지 않게)
            if not show_all and overlap(q, d.get("내용", "")) < 0.2:
                continue
            for j in resolve_ref(d.get("원본", ""), amap, man):
                if j not in chosen:
                    res["참고 원본(defers_to)"].append({"id": j, "내용": d.get("내용"), "상태": d.get("상태")})
        if g.get("needs_approval"):
            res["메모"].append(f"{i}: 담당자 승인·사람이 할 일 {len(g['needs_approval'])}개 (manifest needs_approval) — 에이전트가 정하지 않음")
    always_ids = {Path(f).stem for f in ALWAYS}
    res["같이 볼 원본"] = [i for i in dict.fromkeys(res["같이 볼 원본"]) if i not in chosen and i not in always_ids]
    uniq, seen = [], set(chosen) | set(res["같이 볼 원본"])
    for d in res["참고 원본(defers_to)"]:
        if d["id"] not in seen:
            seen.add(d["id"])
            uniq.append(d)
    res["참고 원본(defers_to)"] = uniq
    return res


def files(res, man=None):
    man = man or manifest()
    G = {g["id"]: g for g in man["guidelines"]}
    out = list(res["늘 넣는 파일"])
    for x in res["지침"]:
        out.append(x["file"])
    for i in res["같이 볼 원본"]:
        out.append(G[i]["prompt_file"])
    return list(dict.fromkeys(out))


def show(res, man):
    print(f"요청: {res['요청']}")
    if res["라우팅표 행"]:
        print(f"라우팅표 행: {res['라우팅표 행']}  |  호출: {res['호출']}  |  단계 검증: {res['단계 검증']}")
    if res["지침"]:
        print("\n[넣을 지침]")
        for x in res["지침"]:
            print(f"  {x['id']:6} {x['title']}  ({x['status'] or '-'}, 점수 {x['점수']})  {x['file']}")
    if res["같이 볼 원본"]:
        print("\n[같이 볼 원본 (라우팅표)] " + ", ".join(res["같이 볼 원본"]))
    if res["참고 원본(defers_to)"]:
        print("\n[참고 원본 — 값의 원본은 이쪽 (원본지정표), 필요한 장만]")
        for d in res["참고 원본(defers_to)"]:
            print(f"  {d['id']:6} {d['내용']}  [{d['상태']}]")
    if res.get("참고 후보(확정 아님)"):
        print("\n[참고 후보 — 확정 아님]")
        for d in res["참고 후보(확정 아님)"]:
            print(f"  {d['id']:6} {d['title']} (점수 {d['점수']})")
    if res["메모"]:
        print("\n[메모]")
        for m in res["메모"]:
            print("  - " + m)
    if res["지침"]:
        fs = files(res, man)
        size = sum((BASE / f).stat().st_size for f in fs if (BASE / f).exists())
        print(f"\n[에이전트에 넣는 파일 {len(fs)}개, 약 {size // 1024}KB]")
        for f in fs:
            print("  " + f)


def main():
    ap = argparse.ArgumentParser(description="요청 → 축약 지침 묶음")
    ap.add_argument("request", nargs="+", help="요청 문장 (지침 ID·별칭 포함 가능)")
    ap.add_argument("--top", type=int, default=3, help="고를 지침 수 (기본 3)")
    ap.add_argument("--json", action="store_true", help="JSON 으로 출력")
    ap.add_argument("--paths", action="store_true", help="넣을 파일 경로만 한 줄씩")
    ap.add_argument("--all", action="store_true", help="요청과 덜 관련된 참고 원본(defers_to)도 모두 보기")
    a = ap.parse_args()
    man = manifest()
    res = route(" ".join(a.request), a.top, man, a.all)
    if a.json:
        print(json.dumps({**res, "files": files(res, man) if res["지침"] else []}, ensure_ascii=False, indent=1))
    elif a.paths:
        if not res["지침"]:
            print("라우팅 못 함 — 담당자에게 어떤 파트 일인지 묻기", file=sys.stderr)
            sys.exit(3)
        for f in files(res, man):
            print((BASE / f).as_posix())
    else:
        show(res, man)


if __name__ == "__main__":
    main()
