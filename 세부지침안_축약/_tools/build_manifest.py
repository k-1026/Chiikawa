# -*- coding: utf-8 -*-
"""세부지침안 manifest.json 생성기 (읽기 전용).

- 레포는 `git show origin/main:<경로>` 로만 읽는다. 작업 트리·레포 파일은 건드리지 않는다.
- 머리말(구분·진행·최종 수정·기준 문서)과 본문 일부(읽는 파트, 매년 받을 입력, 다른 파트 연결)를 추출한다.
- 팀 하네스(`순환형축제에이전트/지침/`)의 라우팅표·원본지정표를 읽어 각 항목에 연결한다.
- 값을 찾지 못하면 빈 값으로 둔다(추측하지 않는다).
- 이미 손으로 채운 값(overrides.json)은 덮어쓴다: 축약 상태, needs_approval 등.

실행:  python -I output/지침_축약/_tools/build_manifest.py
"""
import json
import re
import subprocess
import os
import sys
from pathlib import Path

def _repo_top(p):
    """이 폴더가 들어 있는 git 저장소의 맨 위 (output/지침_축약 이든 레포의 세부지침안_축약 이든 동작)."""
    import subprocess
    return Path(subprocess.run(["git", "-C", str(p), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())

OUT = Path(__file__).resolve().parents[1]          # 축약 폴더 (output/지침_축약 또는 레포의 세부지침안_축약)
REPO = _repo_top(OUT)                               # 원본은 git show <REF>:<경로> 로만 읽는다
REF = os.environ.get("KB_GUIDE_REF", "origin/main")  # 원본 기준. 시험할 때만 환경변수로 바꿈
GUIDE_DIR = "세부지침안/"
HARNESS = "순환형축제에이전트/지침/"

PART_NAMES = {
    "P": "공통 기본 정보", "A": "사투리 콘텐츠", "B": "10미·7구 맛집", "C": "소상공인 플리마켓",
    "D": "굿즈", "E": "부대 프로그램", "F": "홍보", "G": "관광 연계", "H": "운영",
    "I": "성과", "J": "사투리 사전·검수", "K": "웹", "Y": "지도",
}
EXCLUDE = re.compile(r"제작패키지|재현패키지|/Mascot/|Lifestyle/|/참고자료/|사투리 사전 전체자료")
ID_FILE = re.compile(r"/([A-Z])(\d{2})(\d{2})?_[^/]*\.md$")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(REPO), *args],
                       capture_output=True, check=True)
    return r.stdout.decode("utf-8")


def show(path: str) -> str:
    return git("show", f"{REF}:{path}")


# ---------- ID 표기 정규화 (P0-3 → P03, B-1 → B01, D03-01 → D0301) ----------
REF_PAT = re.compile(r"(?<![A-Za-z0-9])(P0-\d{1,2}|[A-KPY]\d{2}-\d{2}|[A-KPY]-\d{1,2}(?:-\d)?|[A-KPY]\d{2}(?:\d{2})?|M-\d)(?![0-9])")


def norm_id(tok: str) -> str:
    if tok.startswith("M-"):
        return tok
    if tok.startswith("P0-"):
        return "P" + tok[3:].zfill(2)
    m = re.fullmatch(r"([A-Z])(\d{2})-(\d{2})", tok)
    if m:
        return f"{m[1]}{m[2]}{m[3]}"
    m = re.fullmatch(r"([A-Z])-(\d{1,2})-(\d)", tok)
    if m:
        return f"{m[1]}{m[2].zfill(2)}{m[3].zfill(2)}"
    m = re.fullmatch(r"([A-Z])-(\d{1,2})", tok)
    if m:
        return f"{m[1]}{m[2].zfill(2)}"
    return tok


def refs_in(text: str, known: set, self_id: str = "") -> list:
    out = []
    for tok in REF_PAT.findall(text or ""):
        i = norm_id(tok)
        if i != self_id and (i in known or i.startswith("M-")) and i not in out:
            out.append(i)
    return out


def part_refs_in(text: str) -> list:
    """'I(성과)'처럼 파트 글자만 쓴 참조."""
    out = []
    for m in re.finditer(r"(?<![A-Za-z0-9])([A-KPY])\s*\(", text or ""):
        if m[1] not in out:
            out.append(m[1])
    return out


def aliases(i: str) -> list:
    m = re.fullmatch(r"([A-Z])(\d{2})(\d{2})?", i)
    if not m:
        return []
    p, n, s = m[1], int(m[2]), m[3]
    a = []
    if s:
        a += [f"{p}{m[2]}-{s}", f"{p}-{n}-{int(s)}"]
    else:
        a.append(f"{p}-{n}")
        if p == "P":
            a.append(f"P0-{n}")
    return a


# ---------- 머리말·본문 추출 ----------
def header_block(md: str) -> str:
    lines = md.splitlines()
    out = []
    for ln in lines[1:15]:
        if ln.startswith(">"):
            out.append(ln.lstrip("> ").strip())
        elif out and ln.strip() == "":
            break
    return "\n".join(out)


def field(header: str, name: str) -> str:
    m = re.search(rf"{name}\s*:?\s*(.+?)(?:\s+·\s+(?:구분|기본 지침|진행|최종 수정|목차)\b|$)", header, re.M)
    return m[1].strip().strip("*").strip() if m else ""


def parse_status(raw: str):
    raw = raw.replace("**", "").strip()
    st = ""
    for k in ("확정", "초안", "작성 중", "대기"):
        if raw.startswith(k):
            st = k
            break
    v = re.search(r"\bv\d+(?:-\d+)?\b", raw)
    return st, (v[0] if v else "")


def section(md: str, title_pat: str) -> str:
    m = re.search(rf"^##\s*\d*\.?\s*{title_pat}.*?$(.*?)(?=^##\s|\Z)", md, re.M | re.S)
    return m[1] if m else ""


def table_first_col(sec: str) -> list:
    """표마다 머리행(구분선 바로 위 행)은 빼고 첫 칸만 모은다."""
    rows, lines = [], sec.splitlines()
    for n, ln in enumerate(lines):
        if not ln.startswith("|") or re.match(r"^\|\s*:?-", ln):
            continue
        if n + 1 < len(lines) and re.match(r"^\|\s*:?-", lines[n + 1]):
            continue  # 머리행
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if cells and cells[0]:
            rows.append(cells[0])
    return rows


BARE_PART = re.compile(r"(?<![\w-])([A-K])(?=\s*[·:,]|\s*$)")


def md_table(md: str) -> list:
    rows, head = [], None
    for ln in md.splitlines():
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if re.match(r"^:?-+", cells[0]):
            continue
        if head is None:
            head = cells
        else:
            rows.append(dict(zip(head, cells)))
    return rows


def main():
    commit = git("rev-parse", REF).strip()
    all_md = [p for p in git("ls-tree", "-r", "--name-only", REF, "--", GUIDE_DIR).splitlines()
              if p.endswith(".md")]
    files = sorted(p for p in all_md if ID_FILE.search(p) and not EXCLUDE.search(p))
    ids = {}
    for p in files:
        m = ID_FILE.search(p)
        ids[f"{m[1]}{m[2]}{m[3] or ''}"] = p
    known = set(ids)

    # 하네스 표
    routes = md_table(show(HARNESS + "라우팅표.md"))
    owners = md_table(show(HARNESS + "원본지정표.md"))

    overrides_path = OUT / "_tools" / "overrides.json"
    overrides = json.loads(overrides_path.read_text("utf-8")) if overrides_path.exists() else {}

    entries = []
    for i, p in ids.items():
        md = show(p)
        part = i[0]
        h = header_block(md)
        title = re.sub(r"^#\s*", "", md.splitlines()[0])
        title = re.sub(rf"^{i[:3]}(-?\d{{2}})?\.?\s*", "", title)
        title = re.sub(r"\s*—\s*세부 지침\s*$", "", title)
        title = re.sub(r"^\d{2}\.\s*", "", title).strip()   # K파트 '04. 페이지별…'
        st, ver = parse_status(field(h, "진행"))
        basis = field(h, "기준 문서")
        role = section(md, "이 파트의 역할")
        read_by_line = next((ln for ln in role.splitlines() if "읽는 파트" in ln), "")
        links_sec = section(md, "다른 파트 연결")
        inputs_sec = section(md, "매년 받을 입력")
        has_output = bool(re.search(r"^##\s*\d*\.?\s*출력 형식", md, re.M))

        depends = refs_in(basis, known, i)
        if not depends:   # D03 시트처럼 '공통 규칙:' 링크만 있는 경우
            depends = refs_in(field(h, "공통 규칙"), known, i)
        e = {
            "id": i,
            "aliases": aliases(i),
            "title": title,
            "part": part,
            "part_name": PART_NAMES.get(part, ""),
            "kind": field(h, "구분"),
            "status": st,
            "version": ver,
            "updated": field(h, "최종 수정"),
            "base_guideline": field(h, "기본 지침"),
            "source_file": p,
            "source_bytes": len(md.encode("utf-8")),
            "has_output_section": has_output,
            "prompt_file": f"{part}/{i}.md",
            "compress_status": "미축약",
            "depends_on": depends,
            "read_by": refs_in(read_by_line, known, i) + [x for x in part_refs_in(read_by_line) if x != part],
            "links_to": refs_in(" ".join(table_first_col(links_sec)), known, i),
            "inputs": table_first_col(inputs_sec),
            "db_rules": [],
            "rag_scope": [],
            "output_schema": f"schemas/{i}.json",
            "needs_approval": [],
            "harness": {"routes": [], "owner_of": [], "defers_to": []},
        }
        if not h:
            e["notes"] = ["머리말(구분·진행) 없음 — 상태·버전 비워 둠"]
        # 라우팅
        for r in routes:
            sub = r.get("호출할 서브에이전트", "")
            if re.search(rf"part-agent {part}\b", sub):
                e["harness"]["routes"].append({
                    "요청 유형": r.get("요청 유형", ""),
                    "호출": sub,
                    "같이 볼 원본": refs_in(r.get("같이 볼 원본", ""), known) or r.get("같이 볼 원본", ""),
                    "단계 검증": r.get("단계 검증", ""),
                })
        # 원본지정표
        for r in owners:
            src_ids = refs_in(r.get("원본", ""), known)
            keep_ids = refs_in(r.get("다른 파트에 남기는 것", ""), known)
            if i in src_ids:
                e["harness"]["owner_of"].append({"내용": r.get("내용", ""), "상태": r.get("상태", "")})
            bare = BARE_PART.findall(r.get("다른 파트에 남기는 것", ""))
            if i not in src_ids and (i in keep_ids or part in bare):
                e["harness"]["defers_to"].append({"내용": r.get("내용", ""), "원본": r.get("원본", ""),
                                                   "여기에 남길 것": r.get("다른 파트에 남기는 것", ""),
                                                   "상태": r.get("상태", "")})
        # 축약본이 있으면 거기서 상태·승인·미확정·스키마를 채운다
        short_path = OUT / e["prompt_file"]
        if short_path.exists():
            short = short_path.read_text("utf-8")
            e["compress_status"] = "축약 완료"
            e["short_bytes"] = len(short.encode("utf-8"))
            e["mapping_table"] = f"_대조표/{i}.csv"
            e["check_needed"] = short.count("[확인 필요]")
            appr = []
            for ln in short.splitlines():
                if re.search(r"승인|담당자에게 (묻|올|질문)|담당자가 (정|고르|확정|판단|결정)|사람이 해야 하는 일", ln) and not ln.startswith("|---"):
                    t = re.sub(r"\s+", " ", ln.strip().strip("|").strip("-> ").replace("**", ""))
                    appr.append(t[:220])
            e["needs_approval"] = appr
            uns = section(short, "미확정")
            e["open_issues"] = [" / ".join(c for c in [x.strip() for x in r.strip().strip("|").split("|")][:2] if c)
                                for r in uns.splitlines()
                                if r.startswith("|") and not re.match(r"^\|\s*:?-", r) and not r.startswith("| #")]
        if (OUT / "schemas" / f"{i}.json").exists():
            sch = json.loads((OUT / "schemas" / f"{i}.json").read_text("utf-8"))
            e["output_schema"] = f"schemas/{i}.json"
            e["schema_status"] = ("제안 — 원문에 '출력 형식' 장 없음 [확인 필요]" if sch.get("x-status") == "제안"
                                  else "원문 '출력 형식' 장 기반 (열 이름만, 값 형식 [확인 필요])")
        else:
            e["output_schema"] = "schemas/_part_return.json"
            e["schema_status"] = "[확인 필요] 원문에 '출력 형식' 장 없음 — 하네스 반환 형식(반환형식.md)만 적용"
        e.update(overrides.get(i, {}))
        entries.append(e)

    # 파트별 부속 파일·자산
    parts = {}
    for part in sorted({e["part"] for e in entries}, key=lambda x: "PABCDEFGHIJKY".index(x)):
        folder = f"{GUIDE_DIR}{part}파트/"
        mine = [p for p in all_md if p.startswith(folder)]
        support = [p for p in mine if p not in ids.values() and not EXCLUDE.search(p)]
        parts[part] = {
            "name": PART_NAMES.get(part, ""),
            "folder": folder,
            "readme": next((p for p in mine if p == folder + "README.md"), ""),
            "support_files": support,
        }
    # D파트 자산 (에이전트 지침 아님 — 위치만 기록)
    d_all = git("ls-tree", "-r", "--name-only", REF, "--", f"{GUIDE_DIR}D파트/").splitlines()
    assets = {}
    for p in d_all:
        if p.endswith(".md") and not EXCLUDE.search(p):
            continue
        rel = p[len(f"{GUIDE_DIR}D파트/"):]
        top = "/".join(rel.split("/")[:2]) if rel.startswith("D03_") else rel.split("/")[0]
        ext = p.rsplit(".", 1)[-1].lower() if "." in p.rsplit("/", 1)[-1] else "(없음)"
        a = assets.setdefault(top, {"files": 0, "by_ext": {}})
        a["files"] += 1
        a["by_ext"][ext] = a["by_ext"].get(ext, 0) + 1
    parts["D"]["asset_locations"] = {
        "note": "이미지·PDF·zip·생성 프롬프트·빌드 스크립트 등. 에이전트 지침이 아니므로 축약 대상 아님.",
        "folders": {f"{GUIDE_DIR}D파트/{k}": v for k, v in sorted(assets.items())},
    }

    manifest = {
        "meta": {
            "repo": "k-1026/Chiikawa",
            "ref": REF,
            "commit": commit,
            "generated_by": f"{OUT.relative_to(REPO).as_posix()}/_tools/build_manifest.py",
            "harness_refs": {
                "routing": HARNESS + "라우팅표.md",
                "source_owner": HARNESS + "원본지정표.md",
                "version_index": HARNESS + "세부지침안_버전.md",
                "return_format": HARNESS + "반환형식.md",
            },
            "common_prompt_dir": "공통/",
            "id_rule": "파일 이름의 ID(B02, P03, D0301)를 기준으로 하고, 하네스 표기(B-2, P0-3, D03-01)는 aliases에 둔다.",
            "compress_status_values": ["미축약", "샘플(확인 대기)", "축약 완료"],
            "count": len(entries),
        },
        "parts": parts,
        "guidelines": entries,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")

    # 요약
    print(f"commit {commit[:8]} · 지침 {len(entries)}개")
    by = {}
    for e in entries:
        by.setdefault(e["part"], []).append(e)
    for part, es in by.items():
        st = {}
        for e in es:
            st[e["status"] or "(없음)"] = st.get(e["status"] or "(없음)", 0) + 1
        print(f"  {part} {len(es):>2}개  상태 {st}  출력형식장 {sum(e['has_output_section'] for e in es)}  "
              f"라우팅 {'O' if es[0]['harness']['routes'] else '-'}")
    empty_dep = [e["id"] for e in entries if not e["depends_on"]]
    print("depends_on 비어 있음:", " ".join(empty_dep))


if __name__ == "__main__":
    sys.exit(main())
