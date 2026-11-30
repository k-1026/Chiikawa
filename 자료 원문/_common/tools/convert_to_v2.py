# -*- coding: utf-8 -*-
"""패키지 CSV 를 kb v2 형식으로 바꾼다(컬럼·형식만. 판정과 본문은 바꾸지 않는다).

패키지 생성기(tools/build_dataset.py)가 CSV 를 쓴 뒤 마지막에 이 변환을 부른다.
여러 번 실행해도 결과가 같다(이미 v2 인 파일은 그대로 둔다).

사용:  python -I _common/tools/convert_to_v2.py <패키지 폴더> [...]   또는   --all

바꾸는 것
  knowledge_chunks  related_chunk_ids 컬럼 제거(같은 내용은 chunk_links.csv). region 컬럼이 없으면 '미상'.
                    locator 가 빈 청크: 본문이 보관 원문에 글자 그대로 있으면 그 사실을 위치로 적고, 없으면 적재 CSV 에서 뺀다.
  operating_rules   target_chunk_ids → rule_targets.csv. apply_mode·applies_scope 컬럼 추가.
                    조건도 대상도 없는 규칙은 적재할 수 없으므로 docs/결정필요_규칙.csv 로 옮긴다(임의로 대상을 정하지 않는다).
  review_issues     claim_ids·source_ids → review_issue_claims.csv·review_issue_sources.csv
  chunk_links       패키지 표시가 없는 링크 ID(CLK-0001)는 CLK-<패키지>-0001 로(다른 패키지와 겹침)
  md_claims         stale 컬럼이 없으면 false
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database"))
import kb_spec  # noqa: E402
import kb_text  # noqa: E402

VERIFIED_LOCATOR = "본문(보관 원문에서 글자 대조로 확인)"
RULE_COLUMNS = ["rule_id", "rule_scope", "rule_text", "enforcement", "apply_mode", "applies_scope", "scope_md_id",
                "condition_text", "match_column", "match_operator", "match_value", "warning_text", "rule_source_id",
                "rule_chunk_id", "approval_status"]


def read(d, name):
    path = os.path.join(d, name)
    if not os.path.exists(path):
        return None, None
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames), list(rd)


def write(d, name, fields, rows):
    with open(os.path.join(d, name), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})


def split_ids(s):
    return [x for x in re.split(r"[;,]\s*", s or "") if x]


def convert(pkg, quiet=False):
    d = kb_spec.data_dir(pkg)
    notes = []
    say = notes.append

    _, mds = read(d, "md_documents.csv")
    md_id = mds[0]["md_id"]
    code = md_id[3:] if re.fullmatch(r"MD-K\d\d", md_id) else ""

    # 1. 청크 -----------------------------------------------------------------
    cf, chunks = read(d, "knowledge_chunks.csv")
    lf, links = read(d, "chunk_links.csv")
    _, sources = read(d, "source_documents.csv")
    src = {r["source_id"]: r for r in sources}
    changed = False
    if "related_chunk_ids" in cf:
        pairs = {(r["from_chunk_id"], r["to_chunk_id"]) for r in links}
        n = 0
        for c in chunks:
            for to in split_ids(c["related_chunk_ids"]):
                if (c["chunk_id"], to) not in pairs:
                    n += 1
                    links.append(dict(link_id=f"CLK-{code or 'X'}-R{n:04d}", from_chunk_id=c["chunk_id"], to_chunk_id=to,
                                      relation="must_read_with"))
        if n:
            say(f"related_chunk_ids 에만 있던 연결 {n}건을 chunk_links 로 옮김")
        cf.remove("related_chunk_ids")
        changed = True
    if "region" not in cf:
        cf.insert(cf.index("info_type") + 1, "region")
        for c in chunks:
            c["region"] = "미상"
        say(f"region 컬럼이 없어 {len(chunks)}건을 '미상'으로 채움 — 원문 근거로 지역을 판정해야 함")
        changed = True
    cache, held = {}, []
    for c in chunks:
        if c["locator"].strip():
            continue
        s = src[c["source_id"]]
        ok = False
        if s["original_status"] == "stored":
            if s["source_id"] not in cache:
                cache[s["source_id"]] = kb_text.original_text(os.path.join(pkg, s["original_file_path"]))
            ok = not kb_text.missing_lines(c["text_original"], cache[s["source_id"]])
        if ok:
            c["locator"] = VERIFIED_LOCATOR
            say(f"{c['chunk_id']}: 빈 locator → '{VERIFIED_LOCATOR}' ({s['original_file_path']} 에서 본문 확인)")
        else:
            held.append(c["chunk_id"])
        changed = True
    if held:
        chunks = [c for c in chunks if c["chunk_id"] not in held]
        links = [r for r in links if r["from_chunk_id"] not in held and r["to_chunk_id"] not in held]
        say(f"원문 위치를 특정할 수 없어 적재 CSV 에서 뺀 청크: {held} — 이 청크를 참조하는 다른 표의 행을 사람이 확인해야 함")
    if changed:
        write(d, "knowledge_chunks.csv", cf, chunks)

    # 2. 링크 ID ---------------------------------------------------------------
    if code and any(re.fullmatch(r"CLK-\d+", r["link_id"]) for r in links):
        for r in links:
            m = re.fullmatch(r"CLK-(\d+)", r["link_id"])
            if m:
                r["link_id"] = f"CLK-{code}-{m.group(1)}"
        say("패키지 표시가 없는 chunk_links ID 를 CLK-%s-NNNN 으로 바꿈" % code)
        changed = True
    if changed:
        write(d, "chunk_links.csv", lf, links)

    # 3. 규칙 -----------------------------------------------------------------
    rf, rules = read(d, "operating_rules.csv")
    if "apply_mode" not in rf:
        targets, keep, undecided = [], [], []
        for r in rules:
            t = split_ids(r.get("target_chunk_ids", ""))
            has_cond = bool(r.get("match_column"))
            if t:
                r["apply_mode"] = "targets"
                targets += [dict(rule_id=r["rule_id"], chunk_id=x) for x in t]
                if has_cond:
                    say(f"{r['rule_id']}: 대상 목록과 조건이 함께 있어 대상 목록만 남김 — 확인 필요")
                    r["match_column"] = r["match_operator"] = r["match_value"] = ""
            elif has_cond:
                r["apply_mode"] = "condition"
            else:
                undecided.append(r)
                continue
            r["applies_scope"] = "package" if r.get("scope_md_id") else "kb"
            keep.append(r)
        write(d, "operating_rules.csv", RULE_COLUMNS, [{k: r.get(k, "") for k in RULE_COLUMNS} for r in keep])
        write(d, "rule_targets.csv", ["rule_id", "chunk_id"], targets)
        if undecided:
            os.makedirs(os.path.join(pkg, "docs"), exist_ok=True)
            cols = [c for c in rf if c != "target_chunk_ids"]
            with open(os.path.join(pkg, "docs", "결정필요_규칙.csv"), "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cols + ["decision_needed"], extrasaction="ignore")
                w.writeheader()
                for r in undecided:
                    w.writerow(dict({k: r.get(k, "") for k in cols},
                                    decision_needed="적용 방식 없음(조건·대상 청크·전역 지시 중 하나를 사람이 정해야 적재 가능)"))
            say(f"적용 방식이 없는 규칙 {len(undecided)}건을 docs/결정필요_규칙.csv 로 옮김(적재 대상에서 제외): "
                + ", ".join(r["rule_id"] for r in undecided))
    elif read(d, "rule_targets.csv")[0] is None:
        write(d, "rule_targets.csv", ["rule_id", "chunk_id"], [])

    # 4. 검토 목록 --------------------------------------------------------------
    isf, issues = read(d, "review_issues.csv")
    if "claim_ids" in isf or "source_ids" in isf:
        _, claims = read(d, "md_claims.csv")
        claim_ids = {r["claim_id"] for r in claims}
        ic, isrc = [], []
        for r in issues:
            for x in split_ids(r.get("claim_ids", "")):
                if x in claim_ids:
                    ic.append(dict(issue_id=r["issue_id"], claim_id=x))
                else:
                    say(f"{r['issue_id']}: 없는 claim_id {x} — 연결하지 않음")
            for x in split_ids(r.get("source_ids", "")):
                if x in src:
                    isrc.append(dict(issue_id=r["issue_id"], source_id=x))
                else:
                    say(f"{r['issue_id']}: 없는 source_id {x} — 연결하지 않음")
        write(d, "review_issues.csv", ["issue_id", "issue_type", "description", "next_action"], issues_plain(issues))
        write(d, "review_issue_claims.csv", ["issue_id", "claim_id"], ic)
        write(d, "review_issue_sources.csv", ["issue_id", "source_id"], isrc)
    else:
        for name, cols in (("review_issue_claims.csv", ["issue_id", "claim_id"]),
                           ("review_issue_sources.csv", ["issue_id", "source_id"])):
            if read(d, name)[0] is None:
                write(d, name, cols, [])

    # 5. 주장 -----------------------------------------------------------------
    mf, claims = read(d, "md_claims.csv")
    if "stale" not in mf:
        for r in claims:
            r["stale"] = "false"
        mf = mf + ["stale"]
        write(d, "md_claims.csv", mf, claims)
        say("md_claims.stale 컬럼 추가(false)")
    # 기준 MD 가 main 에서 바뀌었으면 다시 판정하기 전까지 모든 주장을 stale 로 표시한다.
    try:
        import subprocess
        r = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main:" + mds[0]["repo_path"]], cwd=pkg,
                           capture_output=True, text=True)
        cur = r.stdout.strip() if r.returncode == 0 else ""
    except Exception:  # noqa: BLE001
        cur = ""
    if re.fullmatch(r"[0-9a-f]{40}", cur) and cur != mds[0]["git_blob_sha"] and any(c["stale"] != "true" for c in claims):
        for c in claims:
            c["stale"] = "true"
        write(d, "md_claims.csv", mf, claims)
        say(f"기준 MD 가 main 에서 바뀜({mds[0]['git_blob_sha'][:8]} → {cur[:8]}): 주장 {len(claims)}건을 stale 로 표시 — 다시 판정해야 함")

    if not quiet:
        print(f"[{os.path.basename(pkg)}] " + ("변경 없음(이미 v2)" if not notes else ""))
        for n in notes:
            print("  -", n)
    return notes


def issues_plain(issues):
    return [dict(issue_id=r["issue_id"], issue_type=r["issue_type"], description=r["description"],
                 next_action=r.get("next_action", "")) for r in issues]


if __name__ == "__main__":
    args = sys.argv[1:]
    pkgs = kb_spec.list_packages() if args == ["--all"] else [os.path.abspath(a) for a in args]
    if not pkgs:
        sys.exit(__doc__)
    for p in pkgs:
        convert(p)
