# -*- coding: utf-8 -*-
"""대조표 검사: 원본 규칙이 축약본에서 빠지지 않았는지 기계적으로 확인한다.

python -X utf8 -I output/지침_축약/_tools/check_mapping.py B02 [B03 ...]

검사 항목
 1. 원본_문장이 원본 파일(git show)에 그대로 있다
 2. 축약본_문장이 축약본(또는 공통 규칙)에 그대로 있다
 3. 상태 값이 맞고, 삭제는 사유가, 유지·합침·공통으로이동은 축약본_문장이 있다
 4. 원본의 모든 줄(목록·표 행·인용·문단)이 대조표 어느 행엔가 걸린다
 5. 원본 숫자·파트 ID 참조가 축약본(+공통)에 있거나, 삭제 행에서 사유와 함께 빠졌다
종료 코드 0 = 통과, 1 = 문제 있음
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]           # output/지침_축약
REPO = __import__("subprocess").run(["git", "-C", str(BASE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()  # 이 폴더가 든 저장소
STATES = {"유지", "합침", "공통으로이동", "삭제"}


def norm(s: str) -> str:
    s = s.replace("**", "")
    s = re.sub(r"^\s*(?:[-*]|\d+\.|>)\s+", "", s)
    s = s.strip().strip("|").strip()
    return re.sub(r"\s+", " ", s)


def norm_doc(text: str) -> str:
    lines = []
    for ln in text.splitlines():
        if re.match(r"^\|\s*:?-", ln):
            continue
        lines.append(norm(ln))
    return "\n".join(lines)


def units(text: str):
    """원본을 검사 단위(줄)로 자른다. 제목·표 머리행·구분선·빈 줄은 뺀다."""
    out, lines = [], text.splitlines()
    for n, ln in enumerate(lines):
        s = ln.lstrip()
        if not s or s.startswith("#") or re.match(r"^\|\s*:?-", s):
            continue
        if s.startswith("|") and n + 1 < len(lines) and re.match(r"^\|\s*:?-", lines[n + 1].lstrip()):
            continue  # 표 머리행 (목록 안에 들여 쓴 표 포함)
        u = norm(ln)
        if re.fullmatch(r"\s*\*\*[^*]+\*\*\s*:?\s*", ln) or re.fullmatch(r"\s*-{3,}\s*", ln) or s.startswith("```"):
            continue  # 줄 전체가 굵은 글씨인 소제목, 가로줄, 코드 블록 울타리
        if u in ("금지", "일반 규칙") or len(u) < 2:
            continue
        out.append((n + 1, u))
    return out


NUM = re.compile(r"\d+(?:[.,]\d+)?")
REF = re.compile(r"\b[A-KPY]\d{2}(?:\s\d-\d)?\b")


def check(i: str) -> int:
    manifest = json.loads((BASE / "manifest.json").read_text("utf-8"))
    e = next(g for g in manifest["guidelines"] if g["id"] == i)
    src = subprocess.run(["git", "-C", str(REPO), "show", f"{manifest['meta']['ref']}:{e['source_file']}"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    short = (BASE / e["prompt_file"]).read_text("utf-8")
    common = "\n".join(p.read_text("utf-8") for p in sorted((BASE / "공통").glob("*.md")))
    src_n, short_n, common_n = norm_doc(src), norm_doc(short), norm_doc(common)
    rows = list(csv.DictReader(open(BASE / "_대조표" / f"{i}.csv", encoding="utf-8-sig")))
    errs = []

    for r in rows:
        rn, st = r["rule_no"], r["상태"]
        o, c = norm(r["원본_문장"]), norm(r["축약본_문장"])
        if st not in STATES:
            errs.append(f"{rn}: 상태 값 '{st}'")
        if not o or o not in src_n:
            errs.append(f"{rn}: 원본_문장이 원본에 없음 → {o[:60]}")
        if st == "삭제":
            if not r["삭제_사유"].strip():
                errs.append(f"{rn}: 삭제인데 사유 없음")
        else:
            target = common_n if st == "공통으로이동" else short_n
            if not c:
                errs.append(f"{rn}: 축약본_문장 없음")
            elif c not in target:
                errs.append(f"{rn}: 축약본_문장이 {'공통' if st == '공통으로이동' else '축약본'}에 없음 → {c[:60]}")

    # 4. 원본 줄 커버리지 (변경 이력 장 전체 포함)
    mapped = [norm(r["원본_문장"]) for r in rows]
    for ln_no, u in units(src):
        if not any(m and m in u for m in mapped):
            errs.append(f"원본 {ln_no}줄이 대조표에 없음 → {u[:70]}")

    # 5. 숫자·ID 보존 (변경 이력 장과 삭제 행은 제외)
    body = re.split(r"^## 변경 이력", src, flags=re.M)[0]
    deleted = " ".join(r["원본_문장"] for r in rows if r["상태"] == "삭제")
    kept_text = short + "\n" + common
    for tok in sorted(set(NUM.findall(body)), key=lambda x: (len(x), x)):
        if tok not in kept_text and tok not in deleted:
            errs.append(f"숫자 '{tok}'가 축약본·공통·삭제 행 어디에도 없음")
    for tok in sorted(set(REF.findall(body))):
        if tok not in kept_text and tok not in deleted:
            errs.append(f"참조 '{tok}'가 축약본·공통·삭제 행 어디에도 없음")

    stat = {}
    for r in rows:
        stat[r["상태"]] = stat.get(r["상태"], 0) + 1
    ratio = len(short.encode("utf-8")) / len(src.encode("utf-8"))
    print(f"[{i}] 대조표 {len(rows)}행 {stat} · 원본 {len(src.encode('utf-8'))}B → 축약 {len(short.encode('utf-8'))}B ({ratio:.0%})")
    for x in errs:
        print("  ✗", x)
    print("  ✓ 통과" if not errs else f"  → 문제 {len(errs)}건")
    return 1 if errs else 0


def check_common() -> int:
    """_대조표/공통.csv: 원본_위치 = '<레포 경로> §<장>'. 원본은 여러 파일, 축약본은 공통/*.md."""
    ref = json.loads((BASE / "manifest.json").read_text("utf-8"))["meta"]["ref"]
    common_n = norm_doc("\n".join(p.read_text("utf-8") for p in sorted((BASE / "공통").glob("*.md"))))
    rows = list(csv.DictReader(open(BASE / "_대조표" / "공통.csv", encoding="utf-8-sig")))
    cache, errs = {}, []
    for r in rows:
        rn, st = r["rule_no"], r["상태"]
        path = r["원본_위치"].split(" ")[0]   # '<레포 경로> <장 설명>' — 경로에는 공백 없음
        if path not in cache:
            cache[path] = norm_doc(subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{path}"],
                                                  capture_output=True, check=True).stdout.decode("utf-8"))
        o, c = norm(r["원본_문장"]), norm(r["축약본_문장"])
        if st not in STATES:
            errs.append(f"{rn}: 상태 값 '{st}'")
        if o not in cache[path]:
            errs.append(f"{rn}: 원본_문장이 {path}에 없음 → {o[:60]}")
        if st == "삭제":
            if not r["삭제_사유"].strip():
                errs.append(f"{rn}: 삭제인데 사유 없음")
        elif not c or c not in common_n:
            errs.append(f"{rn}: 축약본_문장이 공통에 없음 → {c[:60]}")
    stat = {}
    for r in rows:
        stat[r["상태"]] = stat.get(r["상태"], 0) + 1
    print(f"[공통] 대조표 {len(rows)}행 {stat} · 원본 파일 {len(cache)}개")
    for x in errs:
        print("  ✗", x)
    print("  ✓ 통과" if not errs else f"  → 문제 {len(errs)}건")
    return 1 if errs else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(2)
    sys.exit(max(check_common() if a == "공통" else check(a) for a in args))
