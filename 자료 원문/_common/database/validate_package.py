# -*- coding: utf-8 -*-
"""패키지 오프라인 검증(DB 연결 없음). 모든 패키지가 이 파일 하나를 쓴다.

오류로 잡는 것
  - CSV 인코딩·헤더(규격에 없는 컬럼, 빠진 컬럼), 중복 ID, 빈 ID
  - DDL 의 NOT NULL·빈 문자열 금지·CHECK(허용값·형식)·FK(복합 FK 포함)를 위반하는 값
  - 원문 파일 없음·SHA-256 불일치
  - 빈 본문, 본문 잘림, 글자 수 불일치
  - approved 인데 등급이 S·A 가 아니거나 보관 원문 대조가 안 됨 / 본문이 보관 원문에 글자 그대로 없음 / Aside 보고만 있음
  - 서지·메타 정보만 담은 청크
  - 적용 방식이 맞지 않거나 대상이 0건인 차단·경고 규칙, 다른 패키지에 걸리는 규칙 범위
  - SQL 함수 안의 규칙 ID
  - 기준 MD 가 현재 main 과 다른데 stale 표시가 없음
  - rule_tests.csv·search_tests.csv 의 없는 chunk_id·rule_id
  - 패키지 안에 남은 마이그레이션 복사본, 비밀값·휴대전화 번호 패턴
경고로 나열하는 것(사람이 확인)
  - 제목의 숫자·지역명이 인용 본문에 없는 청크, 400자 초과, 매우 짧은 청크, 쓰이지 않는 원문 등
  - 일관성(다른 패키지와 비교 포함):
    · 원문 제목의 지역과 청크 지역 칸이 다른데 적용 범위(applies_to)가 비어 있음
    · 수치(figure) 청크에 기준 시점(period_text)이 없음
    · 다른 패키지에 같은 원문(주소·제목)이 이미 있음 — 한 자료는 한 번만 등록
    · 다른 패키지에 본문이 같은 청크가 있는데 지역·적용 범위·기준 시점이 다름

사용(자료 원문/ 에서):  python -I _common/database/validate_package.py --all
                        python -I _common/database/validate_package.py <패키지 폴더>
"""
import csv
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kb_spec  # noqa: E402
import kb_text  # noqa: E402
from kb_spec import BOOL, DATE, INT, NUM  # noqa: E402

SECRET_PATTERNS = [r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}", r"sk_(live|test)_[A-Za-z0-9]{16,}",
                   r"(?i)service_role_key\s*=\s*\S{20,}", r"postgres(ql)?://[^\s:]+:[^\s@]+@"]
# 입력란의 예시 글자(placeholder="010-1234-1234")는 실제 번호가 아니므로 뺀다.
MOBILE = r"(?<!placeholder=\")01[016789]-\d{3,4}-\d{4}"
META_ONLY = r"(?s)\s*(\[?시행[^\]]*\]?\s*\[[^\]]*\]|.{0,40}\n(저자|발행일|저널명|권|페이지|펴낸).*)\s*"
REGION_WORDS = ["대구", "경북", "경남", "경상", "부산", "울산", "제주", "전북", "전남", "강원", "충청", "서울", "영남", "군위"]
# 본문이 같은 사본끼리 같아야 하는 칸 (승인 상태는 원문 등급을 따르므로 보도자료=승인, 옮긴 기사=참고만이 정상)
SAME_TEXT_FIELDS = ("region", "applies_to", "period_text")
_PUNCT = re.compile(r"[\s'\"`‘’“”·…,.!?<>《》〈〉「」『』\[\]\-]")


def url_key(u):
    """http/https·www·끝 '/'·쿼리 순서·빈 쿼리값이 달라도 같은 주소로 본다."""
    m = re.match(r"(?i)^\s*https?://(?:www\.)?([^/?#]+)([^?#]*)\??([^#]*)", u or "")
    if not m:
        return ""
    query = "&".join(sorted(p for p in m.group(3).split("&") if p and not p.endswith("=")))
    return (m.group(1) + m.group(2).rstrip("/") + ("?" + query if query else "")).lower()


def title_keys(t):
    """웹 검색의 사본 거르기(데모_v06/backend/kb_pg_v06.py _source_keys)와 같은 규칙으로 만든 제목 열쇠들."""
    t = t or ""
    base = re.sub(r"\s*\(.*$", "", t).strip()
    if len(_PUNCT.sub("", base)) < 8 and not re.search(r"\([^()]*\)\s*$", t):
        base = t
    keys = {_PUNCT.sub("", base)}
    if " — " in base:
        tail = _PUNCT.sub("", base.split(" — ")[-1])
        if len(tail) >= 6:
            keys.add(tail)
    return {k for k in keys if k}


_OTHERS = {}


def other_packages(pkg):
    """같은 자료 원문/ 아래 다른 패키지의 원문·청크. 처음 한 번만 읽는다."""
    root = os.path.dirname(pkg)
    if root not in _OTHERS:
        allp = {}
        for p in kb_spec.list_packages(root):
            try:
                d = kb_spec.data_dir(p)
            except FileNotFoundError:
                continue
            got = {}
            for f in ("source_documents.csv", "knowledge_chunks.csv"):
                path = os.path.join(d, f)
                got[f] = read_rows(path, [], f)[1] if os.path.exists(path) else []
            allp[os.path.abspath(p)] = got
        _OTHERS[root] = allp
    return {p: v for p, v in _OTHERS[root].items() if p != os.path.abspath(pkg)}


def read_rows(path, problems, name):
    raw = open(path, "rb").read()
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        problems.append(f"{name}: UTF-8 아님")
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames or []), list(rd), raw.startswith(b"\xef\xbb\xbf")


def check_table(t, fields, rows, problems, name):
    """규격(DDL 과 같은 내용)으로 한 표의 값을 검사."""
    for h in fields:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", h):
            problems.append(f"{name}: 영문 소문자 컬럼명이 아님 '{h}'")
        if h in kb_spec.DB_ONLY_COLUMNS:
            problems.append(f"{name}: DB 가 채우는 컬럼이 CSV 에 있음 '{h}'")
    for col in list(t["required"]) + list(t["pk"]):
        if col not in fields:
            problems.append(f"{name}: 필수 컬럼 없음 '{col}'")
            return
    keys = [tuple(r[k] for k in t["pk"]) for r in rows]
    seen, dup = set(), set()
    for k in keys:
        (dup if k in seen else seen).add(k)
    if dup:
        problems.append(f"{name}: 중복 ID {sorted(dup)[:5]}")
    for r in rows:
        rid = "/".join(r[k] for k in t["pk"]) or "(빈 ID)"
        for col in t["required"]:
            if r[col] == "":
                problems.append(f"{name}:{rid}.{col} 필수값(NOT NULL)이 비어 있음")
        for col, v in r.items():      # DB 는 모든 글자 컬럼에서 공백류(탭·줄바꿈·U+00A0·U+3000 포함)만 있는 값을 거부한다
            if v and not v.strip():
                problems.append(f"{name}:{rid}.{col} 공백만 있음")
        for col, allowed in t["enums"].items():
            if col in r and r[col] != "" and r[col] not in allowed:
                problems.append(f"{name}:{rid}.{col} 허용되지 않은 값 '{r[col]}'")
        for col, pat in t["regex"].items():
            if col in r and r[col] != "" and not re.fullmatch(pat, r[col]):
                problems.append(f"{name}:{rid}.{col} 형식 오류 '{r[col][:20]}'")
        for col, typ in t["types"].items():
            v = r.get(col, "")
            if v == "":
                continue
            try:
                if typ == INT:
                    int(v)
                elif typ == NUM:
                    float(v)
                elif typ == BOOL and v not in ("true", "false"):
                    raise ValueError
                elif typ == DATE:
                    datetime.date.fromisoformat(v)
            except ValueError:
                problems.append(f"{name}:{rid}.{col} {typ} 형식이 아님 '{v}'")


def run(pkg, quiet=False, gate="all"):
    """gate="all": 모든 오류가 없어야 True.  gate="load": DB 가 거부할 오류(구조·형식·참조·승인 조건)만 본다.

    내용 품질 오류(서지 전용 청크, Aside 보고가 섞인 승인, stale 미표시)는 DB 제약으로 막을 수 없으므로
    적재를 막지는 않지만 항상 [품질 오류]로 출력하고 gate="all" 에서는 실패로 본다."""
    pkg = os.path.abspath(pkg)
    problems, warnings, quality = [], [], []
    try:
        d = kb_spec.data_dir(pkg)
    except FileNotFoundError as e:
        print("  [오류]", e)
        return False

    data, fields = {}, {}
    for t in kb_spec.TABLES:
        path = os.path.join(d, t["file"])
        if not os.path.exists(path):
            problems.append(f"{t['file']} 없음")
            data[t["file"]], fields[t["file"]] = [], []
            continue
        fields[t["file"]], data[t["file"]], bom = read_rows(path, problems, t["file"])
        if bom:
            warnings.append(f"{t['file']}: BOM 있음")
        check_table(t, fields[t["file"]], data[t["file"]], problems, t["file"])
    codes = {}
    for t in kb_spec.CODE_TABLES:
        cf, rows, _ = read_rows(os.path.join(kb_spec.CODES_DIR, t["file"]), problems, "codes/" + t["file"])
        check_table(t, cf, rows, problems, "codes/" + t["file"])
        codes["codes:" + t["file"]] = rows
    if problems and any("필수 컬럼 없음" in p or "없음" == p[-2:] for p in problems):
        return finish(pkg, data, problems, warnings, quality, quiet, gate)

    # FK (복합 FK 포함) ---------------------------------------------------------
    for t in kb_spec.TABLES:
        for cols, target, tcols in t["fks"]:
            trows = codes[target] if target.startswith("codes:") else data[target]
            have = {tuple(r[c] for c in tcols) for r in trows}
            missing = {tuple(r[c] for c in cols) for r in data[t["file"]]
                       if r.get(cols[0], "") != "" and tuple(r[c] for c in cols) not in have}
            if missing:
                problems.append(f"FK {t['file']}({','.join(cols)}) → {target.replace('codes:', 'codes/')}: 없는 값 {sorted(missing)[:3]}")
    for r in data["source_sections.csv"]:
        if (r["level"] == "document") != (r["parent_section_id"] == ""):
            problems.append(f"source_sections:{r['section_id']} document 단계만 부모가 없어야 함")
    level = {r["section_id"]: r["level"] for r in data["source_sections.csv"]}
    for r in data["source_sections.csv"]:
        want = {"block": "section", "section": "document"}.get(r["level"])
        if r["parent_section_id"] and level.get(r["parent_section_id"]) != want:
            problems.append(f"source_sections:{r['section_id']} 부모의 단계가 {want} 가 아님")
    for r in data["knowledge_chunks.csv"]:
        if level.get(r["parent_section_id"]) != "section":
            problems.append(f"knowledge_chunks:{r['chunk_id']} 상위 절이 section 단계가 아님")
        if level.get(r["source_block_id"]) != "block":
            problems.append(f"knowledge_chunks:{r['chunk_id']} 원문 블록이 block 단계가 아님")
    for r in data["chunk_links.csv"]:
        if r["from_chunk_id"] == r["to_chunk_id"]:
            problems.append(f"chunk_links:{r['link_id']} 자기 자신과 연결")
    for r in data["md_claims.csv"]:
        if kb_spec.VERDICTS.get(r["overall_verdict"]) != r["overall_verdict_ko"]:
            problems.append(f"md_claims:{r['claim_id']} overall_verdict_ko 가 코드와 다름")
    for r in data["evidence_links.csv"]:
        if kb_spec.VERDICTS.get(r["verdict"]) != r["verdict_ko"] or kb_spec.RELATIONS_KO.get(r["source_relation"]) != r["source_relation_ko"]:
            problems.append(f"evidence_links:{r['link_id']} 한글 표기가 코드와 다름")

    # 원문 파일 ----------------------------------------------------------------
    src = {r["source_id"]: r for r in data["source_documents.csv"]}
    for r in src.values():
        if r["original_status"] == "stored":
            p = os.path.join(pkg, r["original_file_path"])
            if not r["original_file_path"] or not r["original_sha256"]:
                problems.append(f"{r['source_id']}: stored 인데 파일 경로·해시 없음")
            elif not os.path.exists(p):
                problems.append(f"원문 파일 없음: {r['original_file_path']}")
            elif hashlib.sha256(open(p, "rb").read()).hexdigest() != r["original_sha256"]:
                problems.append(f"SHA-256 불일치: {r['source_id']}")
        elif r["original_file_path"]:
            problems.append(f"{r['source_id']}: 보관하지 않은 원문에 파일 경로가 있음")
    stored_files = {os.path.basename(r["original_file_path"]) for r in src.values() if r["original_file_path"]}
    for f in glob.glob(os.path.join(pkg, "originals", "*")):
        if os.path.basename(f) not in stored_files:
            warnings.append(f"originals/ 에 목록에 없는 파일: {os.path.basename(f)}")

    # 청크 --------------------------------------------------------------------
    chunks = data["knowledge_chunks.csv"]
    by_id = {c["chunk_id"]: c for c in chunks}
    linked = {r["from_chunk_id"] for r in data["chunk_links.csv"]}
    meta_blocks = {r["section_id"] for r in data["source_sections.csv"] if r["block_type"] == "meta"}
    cache = {}
    for c in chunks:
        cid, t = c["chunk_id"], c["text_original"]
        s = src.get(c["source_id"])
        if s is None:
            continue
        if t.rstrip().endswith(("…", "...")) or "�" in t:
            problems.append(f"{cid}: 잘림·깨짐 표시")
        if c["char_count"].isdigit() and int(c["char_count"]) != len(t):
            problems.append(f"{cid}: char_count 불일치")
        if len(t) > 400:
            warnings.append(f"{cid}: 400자 초과 — 복수 정보 포함 여부 검토")
        if len(kb_text.squash(t)) < 6 and cid not in linked:
            warnings.append(f"{cid}: 매우 짧고 연결 청크 없음 — 단독 의미 검토")
        if c["text_is_excerpt"] == "true" and len(t) > 200:
            warnings.append(f"{cid}: 언론 발췌 200자 초과")
        if c["approval_status"] == "approved":
            if s["source_grade"] not in ("S", "A") or c["text_check"] != "verified_in_stored_original":
                problems.append(f"{cid}: 승인 조건 위반(등급 S·A + 보관 원문 대조 필요)")
            if s["original_status"] != "stored":
                problems.append(f"{cid}: approved 인데 원문을 보관하지 않음")
        if c["text_check"] == "reported_by_aside_not_stored" and c["approval_status"] != "pending":
            problems.append(f"{cid}: Aside 보고만 있는데 pending 이 아님")
        if c["text_check"] in ("not_found_in_original", "not_checked") and c["approval_status"] != "pending":
            problems.append(f"{cid}: 대조 안 된 청크가 pending 이 아님")
        if c["text_check"] == "verified_in_stored_original" and s["original_status"] != "stored":
            problems.append(f"{cid}: 보관 원문 대조라고 했는데 원문이 보관돼 있지 않음")
        if s["original_status"] == "stored" and os.path.exists(os.path.join(pkg, s["original_file_path"])):
            if s["source_id"] not in cache:
                cache[s["source_id"]] = kb_text.original_text(os.path.join(pkg, s["original_file_path"]))
            for ln in kb_text.missing_lines(t, cache[s["source_id"]]):
                problems.append(f"{cid}: 보관 원문에서 찾을 수 없음 '{ln[:30]}'")
        if re.fullmatch(META_ONLY, t) or c["source_block_id"] in meta_blocks:
            quality.append(f"{cid}: 서지·메타 정보만 담은 청크")
        # 제목의 숫자·지역명이 인용 본문에 있는가(후보를 경고로 나열 — 사람이 확인)
        if c["approval_status"] in ("approved", "reference_only"):
            body = kb_text.squash(t).replace(",", "")
            nums = [n for n in re.findall(r"\d[\d,.]*\d|\d", c["short_title"]) if n.replace(",", "") not in body]
            regs = [w for w in REGION_WORDS if w in c["short_title"] and w not in t]
            if nums or regs:
                warnings.append(f"{cid}: 제목의 {'숫자 ' + str(nums) if nums else ''}{' 지역명 ' + str(regs) if regs else ''} 이(가) 인용 본문에 없음 — 확인 필요")
        # 일관성: 지역이 원문 제목과 다르면 이유(적용 범위)를, 수치에는 기준 시점을 적는다
        title_regs = [w for w in REGION_WORDS if w in s["title"]]
        if title_regs and c["region"] and not any(w in c["region"] for w in title_regs) and not c["applies_to"]:
            warnings.append(f"{cid}: 원문 제목의 지역 {title_regs} 과 지역 칸 '{c['region']}' 이 다른데 적용 범위(applies_to)가 비어 있음 — 왜 다른지 적을 것")
        if c["info_type"] == "figure" and not c["period_text"]:
            warnings.append(f"{cid}: 수치 청크에 기준 시점(period_text)이 없음")

    # 일관성: 다른 패키지와 비교 -------------------------------------------------
    o_text, o_url, o_title = {}, {}, {}
    for opkg, od in other_packages(pkg).items():
        name = os.path.basename(opkg)
        for oc in od["knowledge_chunks.csv"]:
            k = kb_text.squash(oc.get("text_original", ""))
            if len(k) >= 20:
                o_text.setdefault(k, []).append((name, oc))
        for osd in od["source_documents.csv"]:
            if osd.get("doc_type") == "user_authored":
                continue
            if url_key(osd.get("official_url")):
                o_url.setdefault(url_key(osd["official_url"]), []).append((name, osd["source_id"]))
            for k in title_keys(osd.get("title")):
                o_title.setdefault(k, []).append((name, osd["source_id"]))
    for s in src.values():
        if s["doc_type"] == "user_authored":
            continue
        same = list(o_url.get(url_key(s["official_url"]), [])) if url_key(s["official_url"]) else []
        same += [x for k in title_keys(s["title"]) for x in o_title.get(k, [])]
        if same:
            where = ", ".join(sorted({f"{n}:{i}" for n, i in same})[:3])
            warnings.append(f"{s['source_id']}: 다른 패키지에 같은 원문이 이미 있음({where}) — 한 자료는 한 번만 등록하고 그 ID를 쓸 것")
    for c in chunks:
        for name, oc in o_text.get(kb_text.squash(c["text_original"]), []):
            diff = [f for f in SAME_TEXT_FIELDS if (c.get(f) or "") != (oc.get(f) or "")]
            if diff:
                warnings.append(f"{c['chunk_id']}: {name}:{oc['chunk_id']} 와 본문이 같은데 {diff} 이(가) 다름 — 같은 값으로 맞출 것")

    # 근거 연결 ----------------------------------------------------------------
    claims_with_ev = {r["claim_id"] for r in data["evidence_links.csv"]}
    for c in data["md_claims.csv"]:
        if c["claim_id"] not in claims_with_ev:
            problems.append(f"{c['claim_id']}: 근거 연결 없음")
    for e in data["evidence_links.csv"]:
        if e["verdict"] != "unverifiable" and e["source_relation"] != "user_authored" and not e["chunk_id"]:
            problems.append(f"{e['link_id']}: 판정했는데 근거 청크 없음")
        ck = by_id.get(e["chunk_id"])
        if ck and e["excerpt"] != ck["text_original"]:
            problems.append(f"{e['link_id']}: excerpt 가 청크 본문과 다름")
        if ck and ck["approval_status"] == "approved" and "Aside" in e["review_note"] and e["verdict"] in ("match", "faithful_summary"):
            quality.append(f"{e['link_id']}: approved 근거 판정 메모에 Aside 보고가 섞임")
    used = ({r["source_id"] for r in chunks} | {r["source_id"] for r in data["evidence_links.csv"]}
            | {r["source_id"] for r in data["domain_figures.csv"] if r["source_id"]})
    for sid in set(src) - used:
        warnings.append(f"{sid}: 어떤 청크·근거에도 쓰이지 않은 원문")

    # 정형 데이터 ---------------------------------------------------------------
    for f in data["domain_figures.csv"]:
        if f["value_status"] in ("unconfirmed", "not_available") and f["value_numeric"]:
            problems.append(f"{f['record_id']}: 미확인인데 값이 있음")
        if f["value_status"] == "actual_zero" and f["value_numeric"] not in ("0", "0.0"):
            problems.append(f"{f['record_id']}: actual_zero 인데 값이 0 이 아님")
        if f["value_status"] == "reported" and not (f["value_numeric"] or f["value_text"]):
            problems.append(f"{f['record_id']}: reported 인데 값 없음")
        if f["approval_status"] == "approved" and "Aside" in f["note"]:
            quality.append(f"{f['record_id']}: approved 수치에 Aside 보고가 섞임")
        if f["currency"] and f["unit"] != f["currency"]:
            warnings.append(f"{f['record_id']}: unit/currency 다름")

    # 규칙 --------------------------------------------------------------------
    md = data["md_documents.csv"][0] if data["md_documents.csv"] else None
    md_id_pkg = md["md_id"] if md else ""
    targets = {}
    for r in data["rule_targets.csv"]:
        targets.setdefault(r["rule_id"], []).append(r["chunk_id"])
    for r in data["operating_rules.csv"]:
        rid, mode = r["rule_id"], r["apply_mode"]
        has_cond = bool(r["match_column"] or r["match_operator"] or r["match_value"])
        if (r["applies_scope"] == "package") != bool(r["scope_md_id"]):
            problems.append(f"{rid}: applies_scope 와 scope_md_id 가 맞지 않음")
        if r["scope_md_id"] and r["scope_md_id"] != md_id_pkg:
            problems.append(f"{rid}: scope_md_id 가 이 패키지 MD({md_id_pkg})가 아님")
        if (mode == "global") != (r["enforcement"] == "directive"):
            problems.append(f"{rid}: 전역 지시(global)와 directive 는 함께 써야 함")
        if mode == "condition" and not (r["match_column"] and r["match_operator"] and r["match_value"].strip()):
            problems.append(f"{rid}: 조건 규칙인데 컬럼·연산자·값이 다 있지 않음")
        if mode == "condition":
            col, val = r["match_column"], r["match_value"]
            allowed = (kb_spec.MATCH_VALUES.get(col) or ({x["region"] for x in codes["codes:regions.csv"]} if col == "region" else set(src)))
            if val not in allowed:
                problems.append(f"{rid}: 조건 값 '{val}' 이(가) {col} 의 허용값이 아님")
        if mode != "condition" and has_cond:
            problems.append(f"{rid}: 조건 규칙이 아닌데 조건 값이 있음")
        if mode != "targets" and targets.get(rid):
            problems.append(f"{rid}: 대상 규칙이 아닌데 rule_targets 에 행이 있음")
        if mode == "global":
            continue
        scope = r["scope_md_id"]
        pool = [c for c in chunks if not scope or c["md_id"] == scope]
        if mode == "targets":
            hit = [c for c in pool if c["chunk_id"] in targets.get(rid, [])]
        else:
            hit = [c for c in pool if (c.get(r["match_column"], "") == r["match_value"]) == (r["match_operator"] == "=")]
        if not hit:
            problems.append(f"{rid}: 대상 청크 0건(규칙이 아무것도 막지 않음)")
    rule_ids = {r["rule_id"] for r in data["operating_rules.csv"]}

    # SQL 함수 안 규칙 ID -------------------------------------------------------
    for p in sorted(glob.glob(os.path.join(kb_spec.MIGRATIONS_DIR, "*.sql"))):
        sql = re.sub(r"--[^\n]*", "", open(p, encoding="utf-8").read())
        if re.search(r"RULE-[A-Z0-9-]*\d", sql):
            problems.append(f"{os.path.basename(p)}: SQL 안에 규칙 ID 가 박혀 있음")
    if os.path.isdir(os.path.join(pkg, "database", "migrations")):
        problems.append("패키지 안에 마이그레이션 복사본이 있음(database/migrations) — 공통 폴더만 써야 함")

    # 기준 MD 가 현재 main 과 같은가 ---------------------------------------------
    if md:
        try:
            r = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main:" + md["repo_path"]], cwd=pkg,
                               capture_output=True, text=True)
            cur = r.stdout.strip() if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", r.stdout.strip()) else ""
        except Exception:  # noqa: BLE001
            cur = ""
        if cur and cur != md["git_blob_sha"]:
            if not any(c["stale"] == "true" for c in data["md_claims.csv"]):
                quality.append(f"기준 MD blob {md['git_blob_sha'][:8]} ≠ 현재 main {cur[:8]} 인데 stale 표시 없음")
            else:
                warnings.append(f"기준 MD 가 main 에서 바뀜({md['git_blob_sha'][:8]} → {cur[:8]}) — stale 주장 재판정 필요")
        elif not cur:
            warnings.append("현재 main 의 MD blob 을 확인하지 못함(git 없음 또는 경로 없음)")

    # 테스트 파일 ---------------------------------------------------------------
    for name, pk in kb_spec.TEST_FILES.items():
        p = os.path.join(d, name)
        if not os.path.exists(p):
            warnings.append(f"{name} 없음")
            continue
        _, rows, _ = read_rows(p, problems, name)
        ids = [r[pk] for r in rows]
        if len(ids) != len(set(ids)) or "" in ids:
            problems.append(f"{name}: 중복·빈 test_id")
        for r in rows:
            for k in ("expected_chunk_id", "blocked_chunk_id", "passing_chunk_id"):
                if r.get(k) and r[k] not in by_id:
                    problems.append(f"{name}:{r[pk]} {k} 없음 {r[k]}")
            if r.get("rule_id") and r["rule_id"] not in rule_ids:
                problems.append(f"{name}:{r[pk]} rule_id 없음 {r['rule_id']}")

    # JSON, 비밀값 --------------------------------------------------------------
    for p in glob.glob(os.path.join(pkg, "json", "*.json")):
        try:
            json.load(open(p, encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            problems.append(f"{os.path.basename(p)}: JSON 오류 {e}")
    for p in glob.glob(os.path.join(pkg, "**", "*"), recursive=True):
        if os.path.isdir(p) or "load_errors" in p or "node_modules" in p:
            continue
        txt = open(p, encoding="utf-8", errors="ignore").read()
        if any(re.search(pat, txt) for pat in SECRET_PATTERNS):
            problems.append(f"비밀값 의심 패턴: {os.path.relpath(p, pkg)}")
        if re.search(MOBILE, txt):
            problems.append(f"휴대전화 번호 패턴: {os.path.relpath(p, pkg)}")

    return finish(pkg, data, problems, warnings, quality, quiet, gate)


def finish(pkg, data, problems, warnings, quality, quiet, gate):
    if not quiet or problems or quality:
        print(f"[{os.path.basename(pkg)}]")
        if not quiet:
            for w in warnings:
                print("  [경고]", w)
        for p in problems:
            print("  [오류]", p)
        for p in quality:
            print("  [품질 오류]", p)
    if not quiet:
        print("  행 수: " + ", ".join(f"{n[:-4]}={len(r)}" for n, r in data.items()))
        print(f"  오류 {len(problems)}건, 품질 오류 {len(quality)}건, 경고 {len(warnings)}건")
    return not problems and (gate == "load" or not quality)


if __name__ == "__main__":
    args = sys.argv[1:]
    pkgs = kb_spec.list_packages() if args == ["--all"] else args
    if not pkgs:
        sys.exit(__doc__)
    results = [run(p) for p in pkgs]
    sys.exit(0 if all(results) else 1)
