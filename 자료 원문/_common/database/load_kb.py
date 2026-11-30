# -*- coding: utf-8 -*-
"""kb 스키마 공통 적재 스크립트 (Supabase Postgres + Storage).

기본은 사전 점검(dry-run)이다. DB 에 쓰려면 --apply 를 명시해야 한다.
이 스크립트는 어떤 행도 지우지 않는다. 재실행하면 같은 ID 의 행을 갱신(upsert)한다.
임베딩 컬럼(embedding 등)은 건드리지 않는다 — 적재 후 앱의 임베딩 단계가 채운다.

환경변수(비밀값은 코드·파일에 쓰지 말 것):
  SUPABASE_DB_URL            Postgres 연결 문자열. --apply, --check-db 에 필요
  KB_DB_ROLE                 (선택) 접속 뒤 바꿀 역할. 예: service_role
  SUPABASE_URL               https://<project>.supabase.co  (--upload-originals, --verify-storage 에 필요)
  SUPABASE_SERVICE_ROLE_KEY  Storage 업로드·확인용 키

적재 순서(FK 의존 순서):
  코드표  regions → issue_types → rule_scopes                     (_common/database/codes/)
  패키지  source_documents → md_documents → source_sections → knowledge_chunks → chunk_links → md_claims
          → evidence_links → domain_figures → domain_places → operating_rules → rule_targets
          → review_issues → review_issue_claims → review_issue_sources

사용 예(자료 원문/ 에서):
  python -I _common/database/load_kb.py --all                       # 모든 패키지 사전 점검(DB 연결 없음)
  python -I _common/database/load_kb.py --package <패키지 폴더>      # 한 패키지 사전 점검
  python -I _common/database/load_kb.py --all --check-db            # DB 건수·남은 행만 확인(쓰기 없음)
  python -I _common/database/load_kb.py --all --apply               # 적재(패키지마다 한 트랜잭션)
  python -I _common/database/load_kb.py --all --apply --allow-partial   # 형식이 잘못된 행은 오류 파일로 빼고 적재
  python -I _common/database/load_kb.py --all --upload-originals    # originals/ 를 Storage 버킷에 업로드
  python -I _common/database/load_kb.py --all --verify-storage      # Storage 파일을 내려받아 SHA-256 과 DB 경로 대조
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kb_spec  # noqa: E402
import validate_package  # noqa: E402
from kb_spec import BOOL, DATE, INT, NUM  # noqa: E402

# 패키지 CSV 에서 빠진 연결 행이 DB 에 남았는지 보는 쿼리(지우지 않고 보고만 한다)
LEFTOVER_CHECKS = [
    ("kb.rule_targets", "operating_rules.csv", "rule_id", "rule_targets.csv", ("rule_id", "chunk_id"),
     "select rule_id, chunk_id from kb.rule_targets where rule_id = any(%s)"),
    ("kb.review_issue_claims", "review_issues.csv", "issue_id", "review_issue_claims.csv", ("issue_id", "claim_id"),
     "select issue_id, claim_id from kb.review_issue_claims where issue_id = any(%s)"),
    ("kb.review_issue_sources", "review_issues.csv", "issue_id", "review_issue_sources.csv", ("issue_id", "source_id"),
     "select issue_id, source_id from kb.review_issue_sources where issue_id = any(%s)"),
    ("kb.chunk_links", "knowledge_chunks.csv", "chunk_id", "chunk_links.csv", ("link_id",),
     "select link_id from kb.chunk_links where from_chunk_id = any(%s)"),
]


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def convert(value, typ):
    if value is None or value == "":
        return None
    if typ == INT:
        return int(value)
    if typ == NUM:
        float(value)   # 형식 검사
        return value   # Postgres numeric 으로 문자열 전달(정밀도 보존)
    if typ == BOOL:
        if value not in ("true", "false"):
            raise ValueError(f"boolean 아님: {value}")
        return value == "true"
    if typ == DATE:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    return value


def prepare(folder, specs, errors_dir):
    """CSV 를 읽어 타입 변환. 형식이 잘못된 행은 오류 목록으로 분리."""
    prepared, total_bad = {}, 0
    for t in specs:
        rows, errs = [], []
        for i, r in enumerate(read_csv(os.path.join(folder, t["file"])), start=2):
            try:
                for k in t["pk"]:
                    if not r.get(k):
                        raise ValueError(f"{k} 비어 있음")
                for k in t["required"]:
                    if r.get(k, "") == "":
                        raise ValueError(f"필수 컬럼 {k} 비어 있음")
                rows.append({k: convert(v, t["types"].get(k)) for k, v in r.items()})
            except Exception as e:  # noqa: BLE001
                errs.append(dict(r, _line=i, _error=str(e)))
        if t["table"] in kb_spec.SELF_PARENT:
            col = kb_spec.SELF_PARENT[t["table"]]
            rows.sort(key=lambda x: (x[col] is not None, x.get("level") == "block"))
        prepared[t["table"]] = rows
        if errs:
            total_bad += len(errs)
            os.makedirs(errors_dir, exist_ok=True)
            path = os.path.join(errors_dir, f"{t['table'].split('.')[-1]}_errors.csv")
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(errs[0].keys()))
                w.writeheader()
                w.writerows(errs)
            print(f"  [오류 행] {t['table']}: {len(errs)}건 → {path}")
    return prepared, total_bad


def connect():
    url = os.environ.get("SUPABASE_DB_URL")
    if not url:
        sys.exit("SUPABASE_DB_URL 환경변수가 없습니다.")
    try:
        import psycopg  # type: ignore
    except ImportError:
        sys.exit('psycopg 가 없습니다. 먼저 설치하세요: pip install "psycopg[binary]"')
    conn = psycopg.connect(url, prepare_threshold=None)
    role = os.environ.get("KB_DB_ROLE")
    if role:
        if not role.replace("_", "").isalnum():
            sys.exit("KB_DB_ROLE 값이 올바르지 않습니다.")
        conn.execute(f'set role "{role}"')
        conn.commit()
    return conn


def counts(cur, specs):
    out = {}
    for t in specs:
        cur.execute(f"select count(*) from {t['table']}")
        out[t["table"]] = cur.fetchone()[0]
    return out


def upsert(cur, t, rows):
    if not rows:
        return 0
    cols = list(rows[0].keys())
    rest = [c for c in cols if c not in t["pk"]]
    action = ("do update set " + ", ".join(f"{c} = excluded.{c}" for c in rest)) if rest else "do nothing"
    sql = (f"insert into {t['table']} ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))}) "
           f"on conflict ({', '.join(t['pk'])}) {action}")
    for r in rows:
        cur.execute(sql, tuple(r[c] for c in cols))
    return len(rows)


def storage_request(method, key, data=None, content_type="application/octet-stream"):
    base = os.environ.get("SUPABASE_URL", "").rstrip("/")
    secret = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not base or not secret:
        sys.exit("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY 환경변수가 없습니다.")
    req = urllib.request.Request(f"{base}/storage/v1/object/{kb_spec.BUCKET}/{key}", data=data, method=method)
    req.add_header("Authorization", f"Bearer {secret}")
    req.add_header("apikey", secret)
    if data is not None:
        req.add_header("Content-Type", content_type)
        req.add_header("x-upsert", "true")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def storage_key(row):
    # storage_object_path = "research-originals/<key>"
    return row["storage_object_path"].split("/", 1)[1]


CONTENT_TYPES = {".md": "text/markdown; charset=utf-8", ".html": "text/html; charset=utf-8", ".pdf": "application/pdf"}


def upload_originals(pkg):
    rows = [r for r in read_csv(os.path.join(kb_spec.data_dir(pkg), "source_documents.csv")) if r["original_file_path"]]
    for r in rows:
        path = os.path.join(pkg, r["original_file_path"])
        ctype = CONTENT_TYPES.get(os.path.splitext(path)[1].lower(), "application/octet-stream")
        with open(path, "rb") as f:
            storage_request("POST", storage_key(r), f.read(), ctype)
        print(f"  업로드: {r['storage_object_path']}")
    print(f"  업로드 {len(rows)}건 완료")


def verify_storage(pkg):
    """Storage 파일의 SHA-256 을 CSV 와 대조하고, DB 에 적힌 경로·해시가 CSV 와 같은지도 본다(DB 연결이 있을 때)."""
    rows = [r for r in read_csv(os.path.join(kb_spec.data_dir(pkg), "source_documents.csv")) if r["original_file_path"]]
    bad = 0
    for r in rows:
        try:
            ok = hashlib.sha256(storage_request("GET", storage_key(r))).hexdigest() == r["original_sha256"]
        except urllib.error.HTTPError as e:
            ok = False
            print(f"  [없음] {r['storage_object_path']} ({e.code})")
        if not ok:
            bad += 1
            print(f"  [불일치] {r['source_id']} {r['storage_object_path']}")
    if os.environ.get("SUPABASE_DB_URL"):
        with connect() as conn:
            cur = conn.cursor()
            cur.execute("select source_id, storage_object_path, original_sha256 from kb.source_documents where source_id = any(%s)",
                        ([r["source_id"] for r in rows],))
            db = {x[0]: (x[1], x[2]) for x in cur.fetchall()}
            for r in rows:
                if db.get(r["source_id"]) != (r["storage_object_path"], r["original_sha256"]):
                    bad += 1
                    print(f"  [DB 경로·해시 다름] {r['source_id']}")
            conn.rollback()
    print(f"  Storage 대조: 문제 {bad}건 / 원문 {len(rows)}건")
    return bad == 0


def load_codes(cur):
    prepared, bad = prepare(kb_spec.CODES_DIR, kb_spec.CODE_TABLES, os.path.join(kb_spec.COMMON, "load_errors"))
    if bad:
        sys.exit("코드표 CSV 에 잘못된 행이 있습니다.")
    for t in kb_spec.CODE_TABLES:
        upsert(cur, t, prepared[t["table"]])
    return {t["table"]: len(prepared[t["table"]]) for t in kb_spec.CODE_TABLES}


def report_leftovers(cur, d, prepared):
    """패키지 CSV 에는 없는데 DB 에 남아 있는 행. 지우지 않고 알려 주기만 한다."""
    found = 0
    for t in kb_spec.TABLES:
        if len(t["pk"]) != 1:
            continue
        pk = t["pk"][0]
        ids = [r[pk] for r in prepared[t["table"]]]
        prefix = os.path.commonprefix(ids) if len(ids) > 1 else ""
        if len(prefix) < 6:
            continue
        cur.execute(f"select count(*) from {t['table']} where left({pk}, %s) = %s and not ({pk} = any(%s))", (len(prefix), prefix, ids))
        n = cur.fetchone()[0]
        if n:
            found += n
            print(f"  [남은 행] {t['table']}: 패키지에서 빠졌는데 DB 에 남은 행 {n}건(ID 가 {prefix}… 로 시작) — 지우지 않음")
    for table, parent_file, parent_col, link_file, cols, sql in LEFTOVER_CHECKS:
        parents = [r[parent_col] for r in read_csv(os.path.join(d, parent_file))]
        keep = {tuple(r[c] for c in cols) for r in read_csv(os.path.join(d, link_file))}
        cur.execute(sql, (parents,))
        extra = [x for x in cur.fetchall() if tuple(x) not in keep]
        if extra:
            found += len(extra)
            print(f"  [남은 연결] {table}: 패키지에서 빠졌는데 DB 에 남은 행 {len(extra)}건 — 지우지 않음. 예: {extra[0]}")
    return found


def load_package(pkg, args):
    name = os.path.basename(pkg)
    d = kb_spec.data_dir(pkg)
    print(f"\n=== {name}")
    print("1) 패키지 검증")
    if not validate_package.run(pkg, quiet=True, gate="load"):
        print("  실패 — python -I _common/database/validate_package.py 로 확인하세요.")
        return False
    print("  통과(DB 가 거부할 오류 없음. [품질 오류]가 위에 있으면 적재는 하되 사람이 확인해야 함)")
    print("2) 행 변환·형식 검사")
    prepared, total_bad = prepare(d, kb_spec.TABLES, args.errors_dir or os.path.join(pkg, "load_errors"))
    print("  " + ", ".join(f"{t['table'][3:]}={len(prepared[t['table']])}" for t in kb_spec.TABLES))
    if total_bad and args.apply and not args.allow_partial:
        print(f"  잘못된 행 {total_bad}건 — 적재 중단(--allow-partial 로 제외 후 적재 가능)")
        return False
    if args.upload_originals:
        print("3) Storage 업로드")
        upload_originals(pkg)
    if args.verify_storage:
        print("3) Storage 대조")
        if not verify_storage(pkg):
            return False
    if not (args.apply or args.check_db):
        return not total_bad

    conn = connect()
    try:
        cur = conn.cursor()
        before = counts(cur, kb_spec.TABLES)
        print("4) 적재 전 건수 " + json.dumps({k[3:]: v for k, v in before.items()}, ensure_ascii=False))
        report_leftovers(cur, d, prepared)
        if not args.apply:
            conn.rollback()
            return True
        code_counts = load_codes(cur)
        cur.execute("insert into kb.load_runs (package_name, mode, counts_before, error_rows) values (%s, %s, %s, %s) returning run_id",
                    (name, "apply_partial" if total_bad else "apply", json.dumps(before), total_bad))
        run_id = cur.fetchone()[0]
        print("5) 적재(upsert) — 코드표 " + json.dumps({k[3:]: v for k, v in code_counts.items()}))
        for t in kb_spec.TABLES:
            upsert(cur, t, prepared[t["table"]])
        after = counts(cur, kb_spec.TABLES)
        print("6) 적재 후 건수 " + json.dumps({k[3:]: v for k, v in after.items()}, ensure_ascii=False))
        problems = 0
        for t in kb_spec.TABLES:
            rows = prepared[t["table"]]
            if not rows:
                continue
            if len(t["pk"]) == 1:
                cur.execute(f"select count(*) from {t['table']} where {t['pk'][0]} = any(%s)", ([r[t["pk"][0]] for r in rows],))
            else:
                a, b = t["pk"]
                cur.execute(f"select count(*) from {t['table']} where ({a} || chr(31) || {b}) = any(%s)",
                            ([r[a] + chr(31) + r[b] for r in rows],))
            found = cur.fetchone()[0]
            if found != len(rows):
                problems += 1
                print(f"  [불일치] {t['table']}: 패키지 {len(rows)} / DB {found}")
        if problems:
            conn.rollback()
            print("  적재 후 검사 실패 — 이 패키지는 전체 롤백했습니다.")
            return False
        cur.execute("update kb.load_runs set finished_at = %s, counts_after = %s where run_id = %s",
                    (datetime.now(timezone.utc), json.dumps(after), run_id))
        conn.commit()
        print("  적재 완료(커밋됨)")
        return True
    except Exception as e:  # noqa: BLE001
        conn.rollback()
        print(f"  [적재 오류 — 이 패키지는 전체 롤백] {type(e).__name__}: {e}")
        return False
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", action="append", default=[], help="패키지 폴더(여러 번 쓸 수 있음)")
    ap.add_argument("--all", action="store_true", help="자료 원문/ 아래 모든 *_원문DB 패키지")
    ap.add_argument("--apply", action="store_true", help="DB 에 실제로 적재")
    ap.add_argument("--allow-partial", action="store_true", help="형식이 잘못된 행을 빼고 적재")
    ap.add_argument("--check-db", action="store_true", help="DB 연결해 건수만 확인(쓰기 없음)")
    ap.add_argument("--upload-originals", action="store_true")
    ap.add_argument("--verify-storage", action="store_true")
    ap.add_argument("--errors-dir", default=None, help="오류 행 파일 폴더(기본: <패키지>/load_errors)")
    args = ap.parse_args()
    pkgs = kb_spec.list_packages() if args.all else [os.path.abspath(p) for p in args.package]
    if not pkgs:
        ap.error("--package <폴더> 또는 --all 이 필요합니다.")
    failed = [os.path.basename(p) for p in pkgs if not load_package(p, args)]
    mode = "적재" if args.apply else ("DB 확인" if args.check_db else "사전 점검(DB 연결·쓰기 없음)")
    print(f"\n{mode}: 성공 {len(pkgs) - len(failed)} / 전체 {len(pkgs)}")
    if failed:
        print("실패한 패키지: " + ", ".join(failed))
        sys.exit(1)
    if args.apply:
        print("적재 후 _common/database/verify_after_load.sql 로 확인하세요. 임베딩은 비어 있습니다(적재 후 생성 필요).")


if __name__ == "__main__":
    main()
