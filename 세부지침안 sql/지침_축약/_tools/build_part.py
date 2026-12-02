# -*- coding: utf-8 -*-
"""번호 표시 축약본(_tools/src/<ID>.ann.md) → 축약본(<파트>/<ID>.md) + 대조표(_대조표/<ID>.csv).

python -X utf8 -I output/지침_축약/_tools/build_part.py B03 B04 ...

번호 표시 규칙 (원본 줄 번호는 `git show origin/main:<원본>` 기준, 1부터)
- 축약본 각 줄 끝에 ` @@12` / ` @@12,14-16` : 그 줄이 원본 몇 번째 줄에서 왔는지
- ` @@-` : 원본에 없는 구조용 줄 (머리말 안내, 묶음 제목 등). 규칙·값을 넣으면 안 됨
- ` @@?` : 판단이 필요한 줄 — 본문에 `[확인 필요]`가 있어야 함
- 제목(#)·빈 줄·표 구분선·표 머리행은 번호 없이 둬도 됨. 그 밖의 줄에 번호가 없으면 오류.
- 파일 끝 <!--map ... --> 블록:
    del 120-140 | 삭제 사유
    common 5 | 공통 3장 | 공통 규칙 파일에 실제로 있는 문장 일부

원본의 모든 검사 단위(목록·표 행·인용·문단 줄)는 번호 표시, del, common 중 하나에 걸려야 한다.
상태: 원본 줄 1개 ↔ 축약 줄 1개면 유지, 여러 줄이 얽히면 합침, del은 삭제, common은 공통으로이동.
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_mapping as cm  # noqa: E402

BASE = cm.BASE
ANCHOR = re.compile(r"\s*@@([0-9,\-]+|-|\?)\s*$")


def rng(spec: str) -> list:
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def structural(ln: str, nxt: str) -> bool:
    s = ln.strip()
    return (not s or s.startswith("#") or s.startswith("```") or re.match(r"^\|\s*:?-", s) is not None
            or (s.startswith("|") and re.match(r"^\|\s*:?-", nxt.strip() or "x") is not None)
            or re.fullmatch(r"\*\*[^*]+\*\*\s*:?", s) is not None
            or re.fullmatch(r"-{3,}", s) is not None)


def heading_of(lines, idx):
    for j in range(idx, -1, -1):
        if lines[j].startswith("#"):
            return lines[j].lstrip("#").strip()[:40]
    return "머리말"


def build(i: str) -> int:
    manifest = json.loads((BASE / "manifest.json").read_text("utf-8"))
    e = next(g for g in manifest["guidelines"] if g["id"] == i)
    src = subprocess.run(["git", "-C", str(cm.REPO), "show", f"{manifest['meta']['ref']}:{e['source_file']}"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    src_lines = src.splitlines()
    ann = (BASE / "_tools" / "src" / f"{i}.ann.md").read_text("utf-8")
    # `@@copy 17-160` 줄은 원본 17~160줄을 글자 그대로 옮긴다 (줄마다 번호 표시를 자동으로 단다).
    expanded = []
    for ln in ann.splitlines():
        cm_ = re.fullmatch(r"@@copy\s+([0-9,\-]+)\s*", ln)
        if not cm_:
            expanded.append(ln)
            continue
        for n in rng(cm_[1]):
            t = src_lines[n - 1]
            if not t.strip() or t.lstrip().startswith("#") or t.lstrip().startswith("```"):
                expanded.append(t)
            else:
                expanded.append(f"{t} @@{n}")
    ann = "\n".join(expanded) + "\n"
    m = re.search(r"<!--map\n(.*?)-->\s*$", ann, re.S)
    mapblock = m[1] if m else ""
    body = ann[:m.start()] if m else ann
    errs = []

    dels, commons = {}, {}
    for ln in mapblock.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        kind, rest = ln.split(" ", 1)
        if kind == "del":
            spec, reason = [x.strip() for x in rest.split("|", 1)]
            for n in rng(spec):
                dels[n] = reason
        elif kind == "common":
            spec, where, text = [x.strip() for x in rest.split("|", 2)]
            for n in rng(spec):
                commons[n] = (where, text)
        else:
            errs.append(f"map 블록 알 수 없는 줄: {ln}")

    out_lines, refs = [], {}   # refs: src line -> [(out line no, text)]
    blines = body.rstrip("\n").splitlines()
    for k, ln in enumerate(blines):
        nxt = blines[k + 1] if k + 1 < len(blines) else ""
        am = ANCHOR.search(ln)
        clean = ANCHOR.sub("", ln) if am else ln
        out_lines.append(clean)
        if not am:
            if not structural(ln, nxt):
                errs.append(f"축약본 {k + 1}줄 번호 없음 → {ln[:60]}")
            continue
        tag = am[1]
        if tag == "-":
            continue
        if tag == "?":
            if "[확인 필요]" not in clean:
                errs.append(f"축약본 {k + 1}줄 @@? 인데 [확인 필요] 없음")
            continue
        for n in rng(tag):
            if not 1 <= n <= len(src_lines):
                errs.append(f"축약본 {k + 1}줄 원본 줄 번호 {n} 범위 밖")
                continue
            refs.setdefault(n, []).append((k + 1, clean))

    short_text = "\n".join(out_lines).rstrip() + "\n"
    out_path = BASE / e["prompt_file"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(short_text, "utf-8")

    # 원본 검사 단위
    unit_lines = {n: u for n, u in cm.units(src)}
    rows = []
    out_refcount = {}
    for n, lst in refs.items():
        for (k, _) in lst:
            out_refcount[k] = out_refcount.get(k, 0) + 1
    for n, u in unit_lines.items():
        pos = f"L{n} · {heading_of(src_lines, n - 1)}"
        # 한 줄이 일부는 남고(번호·common) 일부는 지워질(del) 수 있다 → 행을 각각 만든다.
        partial = n in dels and (n in commons or n in refs)
        if n in commons:
            where, text = commons[n]
            rows.append([pos, u, where, text, "공통으로이동", ""])
        if n in refs:
            for (k, txt) in refs[n]:
                state = "유지" if len(refs[n]) == 1 and out_refcount.get(k, 0) == 1 and not partial else "합침"
                rows.append([pos, u, f"L{k} · {heading_of(out_lines, k - 1)}", cm.norm(txt), state, ""])
        if n in dels:
            rows.append([pos, u, "", "", "삭제", ("(일부) " if partial else "") + dels[n]])
        if not (n in dels or n in commons or n in refs):
            errs.append(f"원본 {n}줄이 어디에도 안 걸림 → {u[:60]}")
    for n in list(dels) + list(commons):
        if n not in unit_lines and n <= len(src_lines) and src_lines[n - 1].strip() and not src_lines[n - 1].startswith("#"):
            pass  # 구분선·머리행 등 단위 아닌 줄을 범위로 함께 지운 것은 허용

    with open(BASE / "_대조표" / f"{i}.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule_no", "원본_위치", "원본_문장", "축약본_위치", "축약본_문장", "상태", "삭제_사유"])
        for r_no, r in enumerate(rows, 1):
            w.writerow([f"{i}-{r_no:03d}", *r])

    for x in errs:
        print(f"  ✗ [{i}] {x}")
    rc = cm.check(i)
    return 1 if errs else rc


if __name__ == "__main__":
    sys.exit(max(build(i) for i in sys.argv[1:]) if sys.argv[1:] else 2)
