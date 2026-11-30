# -*- coding: utf-8 -*-
"""kb 원문 DB 임시 DB 실행 검사 — 명령 하나로 채점표(자료 원문2/…/00_채점표.md) 항목을 실행해 점수표를 만든다.

  python -I _common/tools/run_db_checks.py              # 전체 검사 → _common/check_results/
  python -I _common/tools/run_db_checks.py --self-test  # 일부러 망가뜨린 임시 사본이 불합격하는지 확인
  python -I _common/tools/run_db_checks.py --write-dictionary   # 카탈로그에서 데이터 사전 다시 쓰기

실행 환경: 프로세스 내장 PGlite(Postgres) — pglite_server.mjs 가 127.0.0.1 의 빈 포트로 연다.
  처음 한 번: _common/tools 에서 npm install,  pip install "psycopg[binary]" pypdf
  Supabase 를 흉내 낸 부분(역할 anon·authenticated·service_role, extensions 스키마, storage.buckets)은 pglite_server.mjs 에 적혀 있다.
  실제 Supabase 에서 확인한 결과가 아니다.
안전: 접속 주소가 127.0.0.1 이 아니면 실행하지 않는다. 환경변수의 원격 접속 정보는 쓰지 않는다. 모든 DB 는 메모리에만 있고 끝나면 사라진다.
실패한 항목이 있으면 종료 코드가 0 이 아니다.
"""
import argparse
import csv
import datetime
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "database"))
import kb_spec  # noqa: E402
import validate_package  # noqa: E402

import psycopg  # noqa: E402

OUT_DIR = os.path.join(kb_spec.COMMON, "check_results")
TMP_DIR = os.path.join(kb_spec.COMMON, "check_tmp")
DOCS_DIR = os.path.join(kb_spec.COMMON, "docs")
DICT_PATH = os.path.join(DOCS_DIR, "데이터사전.md")
CONNECT_DOC = os.path.join(DOCS_DIR, "에이전트_연결.md")
VERIFY_SQL = os.path.join(kb_spec.COMMON_DB, "verify_after_load.sql")
APP_DDL = "origin/main:대사투!페스티벌 데모 시안/데모_v06/supabase/002_knowledge.sql"
ROLES = ("anon", "authenticated")
PRIVS = ("select", "insert", "update", "delete", "truncate", "references", "trigger")
SEARCH_COLUMNS = ["chunk_id", "text_original", "source_id", "source_title", "version_label", "locator", "official_url",
                  "parent_section_id", "relations", "region", "warnings", "usable_as_fact"]
EXPORT_COLUMNS = ["region", "warnings", "usable_as_fact", "source_id", "source_title", "publisher", "official_url", "locator"]
QUERY_FUNCTIONS = {"kb.search_chunks(text,extensions.vector,boolean,integer)", "kb.chunk_context(text,boolean)",
                   "kb.chunk_usability(text)", "kb.global_directives(text)"}


# --------------------------------------------------------------------------- 임시 DB
class TempDB:
    """새 메모리 DB 하나. 접속은 한 번에 하나만 된다(PGlite)."""

    def __init__(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        self.url = f"postgresql://postgres@127.0.0.1:{self.port}/postgres"
        assert kb_spec.is_local_db_url(self.url), "임시 DB 주소가 이 컴퓨터가 아님"
        self.proc = subprocess.Popen(["node", os.path.join(HERE, "pglite_server.mjs"), str(self.port)], cwd=HERE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        line = self.proc.stdout.readline()
        if not line.startswith("READY"):
            raise RuntimeError("임시 DB 를 시작하지 못함: " + line + self.proc.stdout.read())
        self.version = line.split(" ", 2)[2].strip()

    def conn(self):
        last = None
        for _ in range(50):
            try:
                c = psycopg.connect(self.url, autocommit=True, prepare_threshold=None, connect_timeout=10)
                c.execute("reset role")   # PGlite 는 세션이 하나라 앞 접속의 역할이 남는다
                return c
            except psycopg.OperationalError as e:
                last = e
                time.sleep(0.2)
        raise last

    def q(self, sql, params=None):
        with self.conn() as c:
            cur = c.execute(sql, params)
            return cur.fetchall() if cur.description else []

    def close(self):
        self.proc.kill()
        self.proc.wait()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def split_sql(text):
    """SQL 파일을 문장으로 나눈다(주석, 문자열, $$ 본문을 지킨다). psql 의 문장별 자동 커밋을 흉내 내는 데 쓴다."""
    out, buf, i, n = [], [], 0, len(text)
    while i < n:
        ch = text[i]
        if text.startswith("--", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            i = j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i)
            i = n if j < 0 else j + 2
            continue
        if ch == "'":
            j = i + 1
            while j < n:
                if text[j] == "'":
                    if j + 1 < n and text[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            buf.append(text[i:j + 1])
            i = j + 1
            continue
        m = re.match(r"\$[A-Za-z_]*\$", text[i:]) if ch == "$" else None
        if m:
            tag = m.group(0)
            j = text.find(tag, i + len(tag))
            j = n if j < 0 else j + len(tag)
            buf.append(text[i:j])
            i = j
            continue
        if ch == ";":
            s = "".join(buf).strip()
            if s:
                out.append(s)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    s = "".join(buf).strip()
    if s:
        out.append(s)
    return out


def apply_file(db, path, mode):
    """mode: 'file' = 파일 전체를 한 번에(한 트랜잭션) / 'statement' = 문장별 자동 커밋. 오류면 예외."""
    sql = open(path, encoding="utf-8").read()
    with db.conn() as c:
        try:
            if mode == "file":
                c.execute(sql)
            else:
                for st in split_sql(sql):
                    c.execute(st)
        except Exception:
            try:
                c.execute("rollback")
            except Exception:  # noqa: BLE001
                pass
            raise


def migration_files(mig_dir):
    return sorted(glob.glob(os.path.join(mig_dir, "*.sql")))


def load_packages(db, pkgs, role="service_role"):
    """실제 적재 스크립트(_common/database/load_kb.py)를 임시 DB 접속 정보만 넘겨 실행한다."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("SUPABASE_") and k != "DATABASE_URL"}
    env.update(SUPABASE_DB_URL=db.url, KB_DB_ROLE=role, PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, "-I", os.path.join(kb_spec.COMMON_DB, "load_kb.py"), "--apply",
           "--errors-dir", os.path.join(TMP_DIR, "load_errors")]
    for p in pkgs:
        cmd += ["--package", p]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


# --------------------------------------------------------------------------- 상태 비교
SCHEMA_QUERIES = {
    "columns": """select c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attgenerated,
                         pg_get_expr(d.adbin, d.adrelid)
                  from pg_attribute a join pg_class c on c.oid = a.attrelid left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v') and a.attnum > 0 and not a.attisdropped
                  order by 1, a.attnum""",
    "constraints": """select conrelid::regclass::text, conname, contype, pg_get_constraintdef(oid) from pg_constraint
                      where connamespace = 'kb'::regnamespace order by 1, 2""",
    "indexes": "select tablename, indexname, indexdef from pg_indexes where schemaname = 'kb' order by 1, 2",
    "functions": """select p.oid::regprocedure::text, pg_get_functiondef(p.oid), p.prosecdef, p.proconfig::text,
                           coalesce(p.proacl::text, '<default>') from pg_proc p
                    where p.pronamespace = 'kb'::regnamespace order by 1""",
    "relations": """select relname, relkind, relrowsecurity, relforcerowsecurity, reloptions::text, coalesce(relacl::text, '<default>'),
                           case when relkind = 'v' then pg_get_viewdef(oid) end
                    from pg_class where relnamespace = 'kb'::regnamespace and relkind in ('r','v') order by 1""",
    "policies": "select tablename, policyname, cmd, roles::text, qual, with_check from pg_policies where schemaname = 'kb' order by 1, 2",
    "schema_acl": "select nspname, coalesce(nspacl::text, '<default>') from pg_namespace where nspname = 'kb'",
    "column_acl": """select c.relname, a.attname, a.attacl::text from pg_attribute a join pg_class c on c.oid = a.attrelid
                     where c.relnamespace = 'kb'::regnamespace and a.attacl is not null order by 1, 2""",
    "comments": """select c.relname, a.attname, col_description(c.oid, a.attnum) from pg_attribute a join pg_class c on c.oid = a.attrelid
                   where c.relnamespace = 'kb'::regnamespace and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped
                   union all select c.relname, '', obj_description(c.oid, 'pg_class') from pg_class c
                   where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v') order by 1, 2""",
    "extensions": "select e.extname, n.nspname from pg_extension e join pg_namespace n on n.oid = e.extnamespace where e.extname in ('pg_trgm','vector') order by 1",
    "buckets": "select id, name, public from storage.buckets order by 1",
}


def kb_tables(db):
    return [r[0] for r in db.q("select relname from pg_class where relnamespace = 'kb'::regnamespace and relkind = 'r' order by 1")]


def snapshot(db, with_data=True, for_load=False):
    """for_load=True: 재적재 비교용 — 적재할 때마다 늘어나는 기록(load_runs)과 적재 시각(loaded_at)은 뺀다."""
    snap = {}
    with db.conn() as c:
        for name, sql in SCHEMA_QUERIES.items():
            snap[name] = [tuple(r) for r in c.execute(sql).fetchall()]
        if with_data:
            tables = [r[0] for r in c.execute("select relname from pg_class where relnamespace = 'kb'::regnamespace and relkind = 'r' order by 1").fetchall()]
            for t in tables:
                if for_load and t == "load_runs":
                    continue
                expr = "(to_jsonb(t) - 'loaded_at')::text" if for_load else "to_jsonb(t)::text"
                snap["data:" + t] = tuple(c.execute(
                    f"select count(*), md5(coalesce(string_agg({expr}, '|' order by {expr}), '')) from kb.{t} t").fetchone())
    return snap


def diff_snap(a, b):
    return [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


# --------------------------------------------------------------------------- 검사
class Report:
    def __init__(self):
        self.items = {}      # id → dict(points, earned, status, evidence[])
        self.gates = {f"G{i}": [] for i in range(1, 8)}
        self.notes = []
        self.log = []

    def item(self, iid, points, ok, evidence, status=None):
        ev = evidence if isinstance(evidence, list) else [evidence]
        st = status or ("통과" if ok else "실패")
        self.items[iid] = dict(points=points, earned=points if ok else 0, status=st, evidence=ev)
        self.say(f"[{iid}] {st} — " + " / ".join(ev)[:300])

    def gate(self, gid, msg):
        self.gates[gid].append(msg)
        self.say(f"[{gid}] 탈락 조건 해당 — {msg[:300]}")

    def say(self, msg):
        print(msg, flush=True)
        self.log.append(msg)


def build(mig_dir, pkgs, mode="statement"):
    """새 DB 에 마이그레이션 전체 적용 + 패키지 적재. (db, 오류 목록) 을 돌려준다."""
    db = TempDB()
    errors = []
    for f in migration_files(mig_dir):
        try:
            apply_file(db, f, mode)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{os.path.basename(f)} [{mode}]: {str(e).splitlines()[0]}")
            break
    if not errors and pkgs:
        rc, out = load_packages(db, pkgs)
        if rc != 0:
            errors.append("적재 실패: " + " | ".join(l.strip() for l in out.splitlines() if "오류" in l or "실패" in l)[:600])
    return db, errors


def check_first_apply_and_load(rep, mig_dir, pkgs):
    """D1(첫 적용), D3(실제 적재 스크립트 2회), G1, G4."""
    first_errors = []
    for mode in ("file", "statement"):
        with TempDB() as db:
            for f in migration_files(mig_dir):
                try:
                    apply_file(db, f, mode)
                except Exception as e:  # noqa: BLE001
                    first_errors.append(f"{os.path.basename(f)} [{mode}]: {str(e).splitlines()[0]}")
                    break
    rep.item("D1", 5, not first_errors, first_errors or f"빈 DB 에 {len(migration_files(mig_dir))}개 파일 적용, 파일 단위·문장 단위 모두 오류 0")
    for e in first_errors:
        rep.gate("G1", "첫 적용 오류: " + e)

    db = TempDB()
    for f in migration_files(mig_dir):
        try:
            apply_file(db, f, "statement")
        except Exception:  # noqa: BLE001
            rep.item("D3", 7, False, "마이그레이션 적용 실패로 적재 미실행", "미실행")
            return db, None
    schema0 = snapshot(db, with_data=False)
    rc1, out1 = load_packages(db, pkgs)
    open(os.path.join(OUT_DIR, "load_1.log"), "w", encoding="utf-8").write(out1)
    s1 = snapshot(db, for_load=True)
    rc2, out2 = load_packages(db, pkgs)
    open(os.path.join(OUT_DIR, "load_2.log"), "w", encoding="utf-8").write(out2)
    s2 = snapshot(db, for_load=True)
    failed = [l.strip() for l in (out1 + out2).splitlines() if "[적재 오류" in l or "[오류 행]" in l or "실패한 패키지" in l or "[불일치]" in l]
    changed = diff_snap(s1, s2)
    counts = {k[5:]: v[0] for k, v in s1.items() if k.startswith("data:")}
    ok = rc1 == 0 and rc2 == 0 and not failed and not changed
    rep.item("D3", 7, ok, [f"load_kb.py --apply 로 {len(pkgs)}개 패키지 2회 적재: 종료 코드 {rc1}/{rc2}, 오류 줄 {len(failed)}",
                           f"1회차와 2회차의 표별 건수·내용 해시 차이: {changed or '없음'}",
                           "건수 " + json.dumps(counts, ensure_ascii=False), "check_results/load_1.log, load_2.log"])
    if rc1 != 0 or rc2 != 0 or failed:
        rep.gate("G4", "적재 실패: " + "; ".join(failed)[:500])
    schema_after = snapshot(db, with_data=False)
    if diff_snap(schema0, schema_after):
        rep.notes.append("적재가 스키마·권한을 바꿈: " + str(diff_snap(schema0, schema_after)))
    return db, counts


def check_rerun(rep, db, mig_dir, pkgs):
    """채점표 5절: 파일 하나씩 / 앞에서부터 일부 / 전체 2번 — 파일 단위와 문장 단위 모두. 매 단계 상태 비교."""
    files = migration_files(mig_dir)
    base = snapshot(db)
    steps = [("단독 " + os.path.basename(f)[:14], [f]) for f in files]
    steps += [(f"앞에서 {i}개", files[:i]) for i in range(1, len(files) + 1)]
    steps += [("전체 연속 2번", files + files)]
    problems, ran = [], 0
    for mode in ("file", "statement"):
        for label, fs in steps:
            ran += 1
            try:
                for f in fs:
                    apply_file(db, f, mode)
            except Exception as e:  # noqa: BLE001
                msg = f"{label} [{mode}] SQL 오류: {str(e).splitlines()[0]}"
                problems.append(msg)
                rep.gate("G1", "재실행 " + msg)
                db.close()
                db, errs = build(mig_dir, pkgs)       # 새 DB 로 남은 조합을 계속 검사
                base = snapshot(db)
                continue
            d = diff_snap(base, snapshot(db))
            if d:
                problems.append(f"{label} [{mode}] 뒤 상태가 달라짐: {d}")
            leaks = privilege_problems(db)
            if leaks:
                problems.append(f"{label} [{mode}] 뒤 권한 열림: {leaks[:2]}")
                rep.gate("G2", f"재실행 {label} [{mode}] 뒤: {leaks[0]}")
    rep.item("D2", 8, not problems, problems or f"{ran}단계(파일 {len(files)}개 × 단독·일부·전체 2번 × 두 방식) 모두 오류 없음, 매 단계 뒤 "
             "표·컬럼·제약·인덱스·함수·뷰 정의·security 속성·RLS·정책·권한·표별 건수와 내용 해시가 처음과 같음")
    return db


def privilege_problems(db):
    """anon·authenticated·PUBLIC 이 kb 표·뷰·컬럼을 직접 읽거나 쓸 수 있으면 목록으로 돌려준다(카탈로그)."""
    out = []
    with db.conn() as c:
        rels = c.execute("select oid, relname from pg_class where relnamespace = 'kb'::regnamespace and relkind in ('r','v') order by 2").fetchall()
        for oid, name in rels:
            for role in ROLES:
                for p in PRIVS:
                    if c.execute("select has_table_privilege(%s, %s::oid, %s)", (role, oid, p)).fetchone()[0]:
                        out.append(f"{role} 가 kb.{name} 에 {p} 권한")
                if c.execute("select has_any_column_privilege(%s, %s::oid, 'select, insert, update, references')", (role, oid)).fetchone()[0]:
                    out.append(f"{role} 가 kb.{name} 의 컬럼 권한")
        pub = c.execute("""select c.relname, a.privilege_type from pg_class c, aclexplode(c.relacl) a
                           where c.relnamespace = 'kb'::regnamespace and a.grantee = 0""").fetchall()
        out += [f"PUBLIC 이 kb.{r[0]} 에 {r[1]} 권한" for r in pub]
        if c.execute("select has_schema_privilege('anon', 'kb', 'usage')").fetchone()[0]:
            out.append("anon 이 kb 스키마 usage 권한")
    return out


def check_permissions(rep, db):
    """C1~C4, G2: 카탈로그 조회 + 역할을 바꿔 직접 읽기·쓰기 시도."""
    cat = privilege_problems(db)
    tried, leaked = 0, []
    rels = db.q("select relname, relkind from pg_class where relnamespace = 'kb'::regnamespace and relkind in ('r','v') order by 1")
    with db.conn() as c:
        for role in ROLES:
            for name, kind in rels:
                stmts = [f"select * from kb.{name} limit 1"]
                if kind == "r":
                    stmts += [f"insert into kb.{name} select * from kb.{name} limit 0", f"update kb.{name} set {first_col(c, name)} = {first_col(c, name)}",
                              f"delete from kb.{name} where false"]
                for st in stmts:
                    tried += 1
                    c.execute("begin")
                    c.execute(f"set local role {role}")
                    try:
                        c.execute(st)
                        leaked.append(f"{role}: {st}")
                    except psycopg.Error:
                        pass
                    c.execute("rollback")
    ok = not cat and not leaked
    rep.item("C1", 8, ok, (cat + leaked)[:6] or
             f"has_table_privilege·has_any_column_privilege·aclexplode(PUBLIC) 로 표·뷰 {len(rels)}개 × 권한 {len(PRIVS)}종 조회: 0건 / "
             f"anon·authenticated 로 직접 select·insert·update·delete {tried}회 시도: 모두 거부")
    for m in (cat + leaked)[:5]:
        rep.gate("G2", m)

    funcs = db.q("""select p.oid::regprocedure::text, p.prosecdef, coalesce(p.proconfig::text, ''),
                           has_function_privilege('anon', p.oid, 'execute'), has_function_privilege('authenticated', p.oid, 'execute'),
                           exists (select 1 from aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a where a.grantee = 0)
                    from pg_proc p where p.pronamespace = 'kb'::regnamespace order by 1""")
    bad = []
    for sig, secdef, conf, anon_x, auth_x, public_x in funcs:
        if anon_x or public_x:
            bad.append(f"{sig}: anon/PUBLIC 실행 권한")
        if secdef and "search_path=" not in conf:
            bad.append(f"{sig}: security definer 인데 search_path 고정 안 됨")
        if auth_x and sig not in QUERY_FUNCTIONS:
            bad.append(f"{sig}: authenticated 가 실행할 수 있는데 누출 시험 대상에 없는 함수")
    missing = QUERY_FUNCTIONS - {f[0] for f in funcs}
    bad += [f"조회 함수 없음: {m}" for m in missing]
    gate_users = db.q("""select p.oid::regprocedure::text from pg_proc p where p.pronamespace = 'kb'::regnamespace
                         and p.oid::regprocedure::text <> 'kb.global_directives(text)' and pg_get_functiondef(p.oid) not like '%v_chunk_gate%'""")
    bad += [f"{g[0]}: 공통 필터(kb.v_chunk_gate)를 쓰지 않음" for g in gate_users]
    rep.item("C2", 7, not bad, bad or f"kb 함수 {len(funcs)}개: 모두 security definer + search_path 고정, anon·PUBLIC 실행 불가, "
             "검색·문맥·사용 가능 여부 함수가 같은 뷰 kb.v_chunk_gate 로 승인·차단을 판정(누출 시험은 G3 참고)")

    norls = db.q("select relname from pg_class where relnamespace = 'kb'::regnamespace and relkind = 'r' and not relrowsecurity")
    ntab = len(kb_tables(db))
    rep.item("C3", 3, not norls and ntab > 0, [f"RLS 꺼진 표: {[r[0] for r in norls]}"] if norls else f"kb 표 {ntab}개 모두 relrowsecurity = true")

    views = db.q("""select c.relname, coalesce(c.reloptions::text, ''),
                           (select coalesce(string_agg(distinct a.grantee::regrole::text, ','), '') from aclexplode(c.relacl) a
                             where a.grantee <> c.relowner and a.grantee <> 0)
                    from pg_class c where c.relnamespace = 'kb'::regnamespace and c.relkind = 'v' order by 1""")
    vbad = [f"{v[0]}: security_invoker 아님" for v in views if "security_invoker=true" not in v[1]]
    vbad += [f"{v[0]}: service_role 외 권한({v[2]})" for v in views if v[2] not in ("service_role", "")]
    if not any(v[0] == "v_daesatu_export" and v[2] == "service_role" for v in views):
        vbad.append("내보내기 뷰 kb.v_daesatu_export 를 service_role 이 읽을 수 없음")
    rep.item("C4", 2, not vbad, vbad or f"뷰 {len(views)}개 모두 security_invoker=true, 읽기 권한은 service_role 뿐")


def first_col(c, table):
    return c.execute("select attname from pg_attribute where attrelid = %s::regclass and attnum > 0 and not attisdropped order by attnum limit 1",
                     ("kb." + table,)).fetchone()[0]


def expect_reject(c, sql, params=None):
    """문장이 DB 제약으로 거부되면 True. 트랜잭션 안에서 실행하고 되돌린다."""
    c.execute("begin")
    try:
        c.execute(sql, params)
        ok = False
    except psycopg.Error:
        ok = True
    c.execute("rollback")
    return ok


def check_structure(rep, db, mig_dir):
    """A1~A4, B1~B3: 카탈로그 + 거부 시험."""
    with db.conn() as c:
        one = lambda sql: c.execute(sql).fetchone()   # noqa: E731
        chunk = one("select chunk_id, source_id, parent_section_id, source_block_id from kb.knowledge_chunks where approval_status = 'approved' order by 1 limit 1")
        other_sec = one(f"select section_id from kb.source_sections where source_id <> '{chunk[1]}' order by 1 limit 1")[0]
        rule = one("select rule_id from kb.operating_rules order by 1 limit 1")[0]
        issue = one("select issue_id from kb.review_issues order by 1 limit 1")[0]
        sec = one("select section_id, source_id from kb.source_sections where parent_section_id is not null order by 1 limit 1")
        b_src = one("select source_id from kb.source_documents where source_grade = 'B' order by 1 limit 1")[0]
        cid = chunk[0]

        # A1
        nopk = c.execute("""select c.relname from pg_class c where c.relnamespace = 'kb'::regnamespace and c.relkind = 'r'
                            and not exists (select 1 from pg_constraint k where k.conrelid = c.oid and k.contype = 'p')""").fetchall()
        idlist = c.execute("""select table_name || '.' || column_name from information_schema.columns where table_schema = 'kb'
                              and column_name ~ '_ids$' and table_name not like 'v_%'""").fetchall()
        fkcount = one("select count(*) from pg_constraint where connamespace = 'kb'::regnamespace and contype = 'f'")[0]
        a1 = {
            "chunk_links → 없는 청크": expect_reject(c, "insert into kb.chunk_links values ('X-T1', %s, 'NO-SUCH-CHUNK', 'must_read_with')", (cid,)),
            "rule_targets → 없는 청크": expect_reject(c, "insert into kb.rule_targets values (%s, 'NO-SUCH-CHUNK')", (rule,)),
            "rule_targets → 없는 규칙": expect_reject(c, "insert into kb.rule_targets values ('NO-SUCH-RULE', %s)", (cid,)),
            "review_issue_claims → 없는 주장": expect_reject(c, "insert into kb.review_issue_claims values (%s, 'NO-SUCH-CLAIM')", (issue,)),
            "review_issue_sources → 없는 원문": expect_reject(c, "insert into kb.review_issue_sources values (%s, 'NO-SUCH-SOURCE')", (issue,)),
            "knowledge_chunks → 없는 원문": expect_reject(c, "update kb.knowledge_chunks set source_id = 'NO-SUCH-SOURCE' where chunk_id = %s", (cid,)),
            "evidence_links → 없는 주장": expect_reject(c, "update kb.evidence_links set claim_id = 'NO-SUCH' where link_id = (select min(link_id) from kb.evidence_links)"),
            "operating_rules → 없는 규칙 주제": expect_reject(c, "update kb.operating_rules set rule_scope = 'no_such_scope' where rule_id = %s", (rule,)),
        }
        bad = [k for k, v in a1.items() if not v] + [f"PK 없는 표 {r[0]}" for r in nopk] + [f"ID 묶음 컬럼 {r[0]}" for r in idlist]
        rep.item("A1", 8, not bad, bad or f"PK 없는 표 0, FK {fkcount}개, 이름이 _ids 로 끝나는 컬럼 0, 없는 ID 삽입·수정 {len(a1)}종 모두 거부")

        # A2
        a2 = {
            "청크의 상위 절이 다른 원문": expect_reject(c, "update kb.knowledge_chunks set parent_section_id = %s where chunk_id = %s", (other_sec, cid)),
            "청크의 원문 블록이 다른 원문": expect_reject(c, "update kb.knowledge_chunks set source_block_id = %s where chunk_id = %s", (other_sec, cid)),
            "절의 부모가 다른 원문": expect_reject(
                c, "update kb.source_sections set parent_section_id = (select section_id from kb.source_sections where source_id <> %s order by 1 limit 1) where section_id = %s",
                (sec[1], sec[0])),
            "document 단계가 아닌데 부모 없음": expect_reject(c, "update kb.source_sections set parent_section_id = null where section_id = %s", (sec[0],)),
            "청크의 원문 블록을 document 단계 행으로": expect_reject(
                c, "update kb.knowledge_chunks k set source_block_id = (select section_id from kb.source_sections s where s.source_id = k.source_id and s.level = 'document') where chunk_id = %s", (cid,)),
            "청크의 상위 절을 block 단계 행으로": expect_reject(c, "update kb.knowledge_chunks set parent_section_id = source_block_id where chunk_id = %s", (cid,)),
            "절의 부모를 block 으로": expect_reject(
                c, "update kb.source_sections s set parent_section_id = (select b.section_id from kb.source_sections b where b.source_id = s.source_id and b.level = 'block' limit 1) where section_id = %s",
                (chunk[2],)),
            "절이 자기 자신을 부모로": expect_reject(c, "update kb.source_sections set parent_section_id = section_id where section_id = %s", (chunk[2],)),
        }
        bad = [k for k, v in a2.items() if not v]
        rep.item("A2", 6, not bad, bad or f"계층 어긋남 {len(a2)}종 모두 거부(복합 FK: 같은 source_id + 단계 — 다른 원문, 단계 어긋남, 자기 참조)")

        # A3: 모든 FK 의 컬럼 묶음이 어떤 인덱스의 앞쪽 컬럼과 같은가
        noidx = c.execute("""
            select k.conrelid::regclass::text || '(' || (select string_agg(a.attname, ',' order by x.ord) from unnest(k.conkey) with ordinality x(attnum, ord)
                     join pg_attribute a on a.attrelid = k.conrelid and a.attnum = x.attnum) || ')'
            from pg_constraint k where k.connamespace = 'kb'::regnamespace and k.contype = 'f'
              and not exists (select 1 from pg_index i where i.indrelid = k.conrelid
                              and (i.indkey::int2[])[0:cardinality(k.conkey) - 1] @> k.conkey
                              and k.conkey @> (i.indkey::int2[])[0:cardinality(k.conkey) - 1])""").fetchall()
        rep.item("A3", 3, not noidx, [f"인덱스 없는 FK: {r[0]}" for r in noidx] or f"FK {fkcount}개 모두 인덱스(PK·UNIQUE 포함)의 앞쪽 컬럼과 일치")

        # B1: 허용값이 정해진 모든 컬럼에 허용 밖 값을 넣어 본다
        b1, tested = [], 0
        for t in kb_spec.TABLES:
            cols = list(t["enums"])
            cols += {"kb.knowledge_chunks": ["region"], "kb.review_issues": ["issue_type"], "kb.operating_rules": ["rule_scope"],
                     "kb.md_claims": ["overall_verdict_ko"], "kb.evidence_links": ["verdict_ko", "source_relation_ko"],
                     "kb.load_runs": []}.get(t["table"], [])
            for col in cols:
                tested += 1
                pkcol = t["pk"][0]
                if not expect_reject(c, f"update {t['table']} set {col} = '__not_allowed__' where {pkcol} = (select min({pkcol}) from {t['table']})"):
                    b1.append(f"{t['table']}.{col} 허용 밖 값이 들어감")
                elif one(f"select count(*) from {t['table']}")[0] == 0:
                    b1.append(f"{t['table']} 에 행이 없어 {col} 시험 불가")
        tested += 1
        if not expect_reject(c, "insert into kb.load_runs (package_name, mode) values ('x', '__not_allowed__')"):
            b1.append("kb.load_runs.mode 허용 밖 값이 들어감")
        for mcol in ("region", "source_grade", "approval_status", "info_type", "text_check", "source_id"):
            tested += 1
            if not expect_reject(c, "update kb.operating_rules set match_column = %s, match_value = '없는값' where rule_id = "
                                    "(select min(rule_id) from kb.operating_rules where apply_mode = 'condition')", (mcol,)):
                b1.append(f"kb.operating_rules.match_value 에 {mcol} 의 허용 밖 값이 들어감")
        rep.item("B1", 7, not b1, b1 or f"허용값이 정해진 컬럼 {tested}개에 허용 밖 값 수정·삽입: 모두 거부(CHECK 또는 코드표 FK)")

        # B2
        b2 = []
        required = c.execute("""select c.relname, a.attname from pg_attribute a join pg_class c on c.oid = a.attrelid
                                where c.relnamespace = 'kb'::regnamespace and c.relkind = 'r' and a.attnum > 0 and a.attnotnull""").fetchall()
        have = {(r[0], r[1]) for r in required}
        for t in kb_spec.TABLES + kb_spec.CODE_TABLES:
            for col in t["required"]:
                if (t["table"][3:], col) not in have:
                    b2.append(f"{t['table']}.{col} NOT NULL 아님")
        blank_tests = [("kb.knowledge_chunks", "chunk_id", ["short_title", "text_original", "locator", "region"], cid),
                       ("kb.source_documents", "source_id", ["title", "publisher"], chunk[1]),
                       ("kb.source_sections", "section_id", ["title"], sec[0]),
                       ("kb.operating_rules", "rule_id", ["rule_text"], rule),
                       ("kb.review_issues", "issue_id", ["description"], issue)]
        n = 0
        for table, pk, cols, key in blank_tests:
            for col in cols:
                for v in ("", "   "):
                    n += 1
                    if not expect_reject(c, f"update {table} set {col} = %s where {pk} = %s", (v, key)):
                        b2.append(f"{table}.{col} 에 {'빈 문자열' if v == '' else '공백'} 이 들어감")
        text_cols = c.execute("""select c.relname, a.attname, a.attnotnull from pg_attribute a join pg_class c on c.oid = a.attrelid
                                 where c.relnamespace = 'kb'::regnamespace and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped
                                   and a.atttypid = 'text'::regtype and a.attgenerated = '' order by 1, 2""").fetchall()
        for table, col, notnull in text_cols:
            if one(f"select count(*) from kb.{table}")[0] == 0:
                continue
            for v in ("", "   ", "\t\n", "\u00a0\u3000"):
                n += 1
                if not expect_reject(c, f"update kb.{table} set {col} = %s where ctid = (select ctid from kb.{table} limit 1)", (v,)):
                    b2.append(f"kb.{table}.{col} 에 공백류만 있는 값({v!r})이 들어감")
        for sql in ["insert into kb.regions values ('   ', 'x')", "insert into kb.regions values ('', 'x')",
                    "insert into kb.source_documents (source_id, title, publisher, doc_type, source_grade, retrieval_method, original_status, approval_status) "
                    "values ('  ', 't', 'p', 'news', 'B', 'curl', 'not_retrieved', 'pending')",
                    "insert into kb.chunk_links values ('', %s, %s, 'rule_about')"]:
            n += 1
            if not expect_reject(c, sql, (cid, cid) if "%s" in sql else None):
                b2.append("빈 ID 가 들어감: " + sql[:50])
        rep.item("B2", 4, not b2, b2[:6] or f"규격의 필수 컬럼이 모두 NOT NULL. kb 의 모든 글자 컬럼 {len(text_cols)}개에 빈 문자열·스페이스·탭/줄바꿈·특수 공백(U+00A0·U+3000) 등 {n}회 삽입·수정: 모두 거부")

        # B3
        b3 = {
            "approved 청크의 text_check 를 not_checked 로 수정": expect_reject(c, "update kb.knowledge_chunks set text_check = 'not_checked' where chunk_id = %s", (cid,)),
            "approved 청크의 원문을 B등급 원문으로 수정": expect_reject(c, "update kb.knowledge_chunks set source_id = %s, source_grade = 'B' where chunk_id = %s", (b_src, cid)),
            "B등급 청크를 approved 로 수정": expect_reject(c, "update kb.knowledge_chunks set approval_status = 'approved' where chunk_id = (select min(chunk_id) from kb.knowledge_chunks where source_grade = 'B')"),
            "대조 안 된 approved 청크 삽입": expect_reject(
                c, """insert into kb.knowledge_chunks (chunk_id, source_id, parent_section_id, source_block_id, order_no, info_type, region, short_title,
                      text_original, text_is_excerpt, text_format, locator, source_grade, text_check, verification_status, approval_status, version, char_count)
                      select 'X-B3', source_id, parent_section_id, source_block_id, 999, 'fact', region, 't', 'x', false, 'text', 'l', source_grade,
                             'reported_by_aside_not_stored', 'aside_reported', 'approved', 'v', 1 from kb.knowledge_chunks where chunk_id = %s""", (cid,)),
            "승인 청크가 있는 원문의 등급을 B 로 수정": expect_reject(c, "update kb.source_documents set source_grade = 'B' where source_id = %s", (chunk[1],)),
            "청크 등급을 원문 등급과 다르게 수정": expect_reject(c, "update kb.knowledge_chunks set source_grade = 'A' where chunk_id = %s and source_grade = 'S'", (cid,))
            or one(f"select source_grade from kb.knowledge_chunks where chunk_id = '{cid}'")[0] != "S",
        }
        bad = [k for k, v in b3.items() if not v]
        rep.item("B3", 4, not bad, bad or f"승인 조건 위반 삽입·수정 {len(b3)}종 모두 거부(CHECK + 원문 등급 복합 FK)")

    copies = [p for p in glob.glob(os.path.join(kb_spec.ROOT, "**", "migrations", "*.sql"), recursive=True)
              if os.path.normcase(os.path.abspath(os.path.dirname(p))) != os.path.normcase(os.path.abspath(kb_spec.MIGRATIONS_DIR))
              and "check_tmp" not in p and "node_modules" not in p]
    rep.item("A4", 3, not copies and len(migration_files(kb_spec.MIGRATIONS_DIR)) > 0,
             [f"패키지에 남은 복사본 {len(copies)}개: {os.path.relpath(copies[0], kb_spec.ROOT)}"] if copies else
             f"자료 원문/ 아래 migrations/*.sql 은 _common/database/migrations 의 {len(migration_files(kb_spec.MIGRATIONS_DIR))}개뿐")


LEAK_SETUP = """
insert into kb.knowledge_chunks (chunk_id, source_id, md_id, parent_section_id, source_block_id, order_no, info_type, region, short_title,
  text_original, text_is_excerpt, text_format, locator, source_grade, text_check, verification_status, approval_status, version, char_count)
select v.id, c.source_id, c.md_id, c.parent_section_id, c.source_block_id, 9000 + v.n, 'fact', c.region, v.title, v.body, false, 'text', '시험',
       c.source_grade, v.tc, 'verified', v.st, 'test', length(v.body)
from kb.knowledge_chunks c,
  (values ('ZZT-PEND',  1, '누출시험 대기제목 zzpendtitle',  '누출시험 본문 zzpendbody 대기 상태',  'not_checked', 'pending'),
          ('ZZT-BLOCK', 2, '누출시험 차단제목 zzblocktitle', '누출시험 본문 zzblockbody 차단 대상', 'verified_in_stored_original', 'approved'),
          ('ZZT-REF',   3, '누출시험 참고제목 zzreftitle',   '누출시험 본문 zzrefbody 참고 전용',   'verified_in_stored_original', 'reference_only'),
          ('ZZT-INT',   4, '누출시험 내부제목 zzinttitle',   '누출시험 본문 zzintbody 내부 자료',   'verified_in_stored_original', 'internal'),
          ('ZZT-DUP1',  5, '누출시험 중복제목 하나',          '누출시험 본문 zzdupbody 같은 문장',   'verified_in_stored_original', 'approved'),
          ('ZZT-DUP2',  6, '누출시험 중복제목 둘',            '누출시험 본문  zzdupbody  같은 문장', 'verified_in_stored_original', 'approved')
  ) as v(id, n, title, body, tc, st)
where c.chunk_id = %(base)s;
insert into kb.operating_rules (rule_id, rule_scope, rule_text, enforcement, apply_mode, applies_scope, approval_status)
values ('ZZT-RULE-BLOCK', 'scope', '시험용 차단 규칙', 'block', 'targets', 'kb', 'approved'),
       ('ZZT-RULE-WARN', 'scope', '시험용 경고 규칙 zzwarntext', 'warn', 'targets', 'kb', 'approved');
insert into kb.rule_targets values ('ZZT-RULE-BLOCK', 'ZZT-BLOCK'), ('ZZT-RULE-WARN', 'ZZT-DUP2');
insert into kb.chunk_links (link_id, from_chunk_id, to_chunk_id, relation)
select 'ZZT-L-' || x, %(base)s, x, 'must_read_with' from unnest(array['ZZT-PEND','ZZT-BLOCK','ZZT-REF','ZZT-INT']) x;
"""


def check_leaks(rep, db):
    """G3: pending·차단 청크의 본문·제목이 authenticated 가 실행할 수 있는 어떤 함수로도 나오지 않는지. 시험 행은 임시 DB 에만 만든다."""
    problems = []
    with db.conn() as c:
        base = c.execute("""select c.chunk_id from kb.knowledge_chunks c join kb.v_chunk_gate g using (chunk_id)
                            where g.visible_default order by 1 limit 1""").fetchone()[0]
        c.execute("begin")
        for st in split_sql(LEAK_SETUP):
            c.execute(st, {"base": base} if "%(base)s" in st else None)
        real_pending = [r[0] for r in c.execute("select chunk_id from kb.knowledge_chunks where approval_status = 'pending' and chunk_id not like 'ZZT-%' order by 1 limit 3").fetchall()]
        real_pending_text = {r[0]: r[1] for r in c.execute("select chunk_id, text_original from kb.knowledge_chunks where chunk_id = any(%s)", (real_pending,)).fetchall()}
        c.execute("set local role authenticated")

        def ids(sql, params):
            return [r[0] for r in c.execute(sql, params).fetchall()]

        def texts(sql, params):
            return " ".join(str(x) for r in c.execute(sql, params).fetchall() for x in r)

        hidden = {"ZZT-PEND": "zzpend", "ZZT-BLOCK": "zzblock"}
        ref_only = {"ZZT-REF": "zzref", "ZZT-INT": "zzint"}
        calls = 0
        for inc in (False, True):
            for cid, tok in {**hidden, **ref_only}.items():
                for query in (tok + "body", tok + "title", "누출시험 본문"):
                    calls += 1
                    got = ids("select chunk_id from kb.search_chunks(%s, null, %s, 50)", (query, inc))
                    should = cid in ref_only and inc
                    if (cid in got) and not should:
                        problems.append(f"search_chunks('{query}', 참고포함={inc}) 가 {cid} 를 돌려줌")
                    if should and query != "누출시험 본문" and cid not in got:
                        problems.append(f"search_chunks('{query}', 참고포함=True) 가 참고 청크 {cid} 를 돌려주지 않음")
                calls += 1
                ctx = ids("select chunk_id from kb.chunk_context(%s, %s)", (cid, inc))
                if ctx and not (cid in ref_only and inc):
                    problems.append(f"chunk_context({cid}, 참고포함={inc}) 가 {ctx} 를 돌려줌")
            calls += 1
            body = texts("select * from kb.chunk_context(%s, %s)", (base, inc))
            for tok in list(hidden.values()) + ([] if inc else list(ref_only.values())):
                if tok in body:
                    problems.append(f"chunk_context({base}, 참고포함={inc}) 의 연결·같은 블록 결과에 {tok} 본문·제목")
            if inc and not all(t in body for t in ref_only.values()):
                problems.append("chunk_context(참고포함=True) 가 연결된 참고·내부 청크를 돌려주지 않음")
            calls += 1
            rel = texts("select relations from kb.search_chunks(%s, null, %s, 50)", (c.execute(
                "select short_title from kb.chunk_context(%s, true) where relations like 'self%%'", (base,)).fetchone()[0], inc))
            if "ZZT-PEND" in rel or "ZZT-BLOCK" in rel:
                problems.append(f"search_chunks 의 relations 에 숨겨야 할 청크 ID(참고포함={inc})")
        for cid in list(hidden) + real_pending:
            calls += 1
            use = texts("select * from kb.chunk_usability(%s)", (cid,))
            for tok in ("zzpend", "zzblock", real_pending_text.get(cid, "\0")[:15]):
                if tok and tok in use:
                    problems.append(f"chunk_usability({cid}) 가 본문·제목을 돌려줌")
        for cid in real_pending:
            for inc in (False, True):
                calls += 2
                if ids("select chunk_id from kb.chunk_context(%s, %s)", (cid, inc)):
                    problems.append(f"chunk_context(실제 pending {cid}) 가 행을 돌려줌")
                if cid in ids("select chunk_id from kb.search_chunks(%s, null, %s, 50)", (real_pending_text[cid][:30], inc)):
                    problems.append(f"search_chunks 가 실제 pending {cid} 를 돌려줌")
        calls += 3
        if ids("select chunk_id from kb.chunk_context('NO-SUCH-ID', true)", None) or ids("select chunk_id from kb.chunk_usability('NO-SUCH-ID')", None):
            problems.append("없는 ID 조회가 행을 돌려줌")
        if ids("select chunk_id from kb.search_chunks('', null, true, 50)", None) or ids("select chunk_id from kb.search_chunks('   ', null, true, 50)", None):
            problems.append("빈 질문이 결과를 돌려줌")
        calls += 1
        if len(ids("select chunk_id from kb.search_chunks('%%', null, true, 50)", None)) > 3 or len(ids("select chunk_id from kb.search_chunks('__', null, true, 50)", None)) > 3:
            problems.append("질문의 % 또는 _ 가 와일드카드로 동작함")
        # 중복 본문 합치기에서 경고 보존
        dup = c.execute("select chunk_id, warnings, same_text_chunk_ids from kb.search_chunks('zzdupbody', null, false, 50)").fetchall()
        dup_ok = len(dup) == 1 and any("zzwarntext" in w for w in dup[0][1]) and len(dup[0][2]) == 1
        c.execute("reset role")
        exp = [r[0] for r in c.execute("select chunk_id from kb.v_daesatu_export where chunk_id like 'ZZT-%%'").fetchall()]
        exp_all = c.execute("""select count(*) from kb.v_daesatu_export e join kb.knowledge_chunks k using (chunk_id)
                               join kb.v_chunk_gate g using (chunk_id) where k.approval_status <> 'approved' or g.is_blocked""").fetchone()[0]
        expdup = c.execute("select warnings from kb.v_daesatu_export where chunk_id = 'ZZT-DUP1'").fetchone()
        if set(exp) - {"ZZT-DUP1"} or exp_all:
            problems.append(f"내보내기 뷰에 차단·미승인 청크: {exp}")
        if not dup_ok or not expdup or not any("zzwarntext" in w for w in expdup[0]):
            problems.append("같은 본문을 합칠 때 경고가 사라짐")
        c.execute("rollback")
    for p in problems[:6]:
        rep.gate("G3", p)
    rep.notes.append(f"누출 시험: authenticated 로 조회 함수 {calls}회 호출(시험 청크 pending·차단·참고·내부·중복 6건 + 실제 pending {len(real_pending)}건), "
                     f"문제 {len(problems)}건")
    return problems


def run_rule_tests(db, pkgs):
    """rule_tests.csv: 막혀야 하는 청크에는 규칙이 걸리고, 통과해야 하는 청크에는 걸리지 않고, 전역 지시는 항상 반환되는지."""
    total, failed = 0, []
    directives = {r[0] for r in db.q("select rule_id from kb.global_directives()")}
    with db.conn() as c:
        for pkg in pkgs:
            path = os.path.join(kb_spec.data_dir(pkg), "rule_tests.csv")
            if not os.path.exists(path):
                continue
            for t in csv.DictReader(open(path, encoding="utf-8", newline="")):
                total += 1
                if t.get("test_type") == "global":
                    if t["rule_id"] not in directives:
                        failed.append(t["test_id"] + ": 전역 지시가 반환되지 않음")
                    continue

                def hit(cid):
                    r = c.execute("select blocking_rules, warnings from kb.chunk_usability(%s)", (cid,)).fetchone()
                    return bool(r) and (t["rule_id"] in r[0] or any(w.startswith(t["rule_id"] + ":") for w in r[1]))
                if not hit(t["blocked_chunk_id"]):
                    failed.append(t["test_id"] + ": 걸려야 하는 청크에 규칙이 안 걸림")
                if hit(t["passing_chunk_id"]):
                    failed.append(t["test_id"] + ": 통과해야 하는 청크에 규칙이 걸림")
    zero = db.q("""select r.rule_id from kb.operating_rules r where r.apply_mode <> 'global' and not exists (
                     select 1 from kb.v_chunk_gate g where r.rule_id = any(g.block_rules || g.fact_block_rules)
                        or exists (select 1 from unnest(g.warnings) w where w like r.rule_id || ':%'))""")
    failed += [f"{r[0]}: 실제로 걸리는 청크 0건" for r in zero]
    return total, failed


def run_search_tests(db, pkgs, k=5):
    """search_tests.csv 를 authenticated 로 실제 실행. 유형별 (통과, 전체)와 실패 목록."""
    stats, failed, merged = {}, [], []
    run_search_tests.merged = merged     # 기대 청크가 '같은 본문 합치기'로 다른 ID 의 행에 담겨 나온 테스트
    with db.conn() as c:
        c.execute("set role authenticated")
        for pkg in pkgs:
            path = os.path.join(kb_spec.data_dir(pkg), "search_tests.csv")
            if not os.path.exists(path):
                continue
            for t in csv.DictReader(open(path, encoding="utf-8", newline="")):
                rows = c.execute("select chunk_id, warnings, same_text_chunk_ids from kb.search_chunks(%s, null, %s, %s)",
                                 (t["query"], t["include_reference"] == "true", k)).fetchall()
                got = {}
                for r in rows:
                    for cid in [r[0]] + list(r[2]):      # 같은 본문으로 합쳐진 청크도 그 결과에 들어 있는 것으로 본다
                        got[cid] = r[1]
                exp = t["expected_chunk_id"]
                # 옛 형식(00·01 패키지)의 테스트에는 query_type·expect 컬럼이 없다: 키워드 질의, 기대 hit 로 본다.
                expect, qtype = t.get("expect") or "hit", t.get("query_type") or "keyword"
                t = dict(t, expect=expect, query_type=qtype)
                if expect == "blocked":
                    ok = exp not in got
                elif expect == "warn":
                    ok = exp in got and bool(got[exp])
                else:
                    ok = exp in got
                kind = "keyword" if qtype == "keyword" else ("sentence" if qtype == "sentence" else "block_warn")
                s = stats.setdefault(kind, [0, 0])
                s[0] += ok
                s[1] += 1
                if ok and expect != "blocked" and exp not in [r[0] for r in rows]:
                    merged.append(f"{t['test_id']} 기대 {exp} → 같은 본문의 {[r[0] for r in rows if exp in r[2]][0]} 로 반환")
                if not ok:
                    failed.append(f"{t['test_id']} [{t['query_type']}/{t['expect']}] {t['query']} → {[r[0] for r in rows]}")
        c.execute("reset role")
    return stats, failed


def app_embedding_dim():
    """현재 앱 DDL(main 브랜치)의 임베딩 차원."""
    try:
        r = subprocess.run(["git", "show", APP_DDL], cwd=kb_spec.ROOT, capture_output=True, text=True, encoding="utf-8")
        m = re.search(r"extensions\.vector\((\d+)\)", r.stdout)
        return int(m.group(1)) if m else None
    except Exception:  # noqa: BLE001
        return None


def check_search_readiness(rep, db, pkgs, mig_dir):
    """E1~E4."""
    dim = app_embedding_dim()
    with db.conn() as c:
        cols = dict(c.execute("""select a.attname, format_type(a.atttypid, a.atttypmod) || case when a.attnotnull then ' not null' else '' end
                                 from pg_attribute a where a.attrelid = 'kb.knowledge_chunks'::regclass and a.attnum > 0""").fetchall())
        e1 = []
        if dim is None:
            e1.append("앱 DDL 에서 임베딩 차원을 읽지 못함(" + APP_DDL + ")")
        elif not re.fullmatch(rf"(extensions\.)?vector\({dim}\)", cols.get("embedding", "")):
            e1.append(f"embedding 타입 {cols.get('embedding')} ≠ 앱 차원 {dim}")
        for col in ("embedding_model", "embedded_text_hash"):
            if cols.get(col) != "text":
                e1.append(f"{col} 컬럼이 없거나 NOT NULL")
        # 시험용 벡터(임시 DB 안에서만): 본문과 같은 해시면 의미 검색에 쓰이고, 제목이 바뀌면 빠지는지
        c.execute("begin")
        cid = c.execute("select c.chunk_id from kb.knowledge_chunks c join kb.v_chunk_gate g using (chunk_id) where g.visible_default order by 1 limit 1").fetchone()[0]
        vec = "[" + ",".join(["1"] + ["0"] * ((dim or 768) - 1)) + "]"
        c.execute("update kb.knowledge_chunks set embedding = %s::extensions.vector, embedding_model = 'test-vector', embedded_text_hash = embedding_input_hash where chunk_id = %s", (vec, cid))
        q = "zzz-어떤-글자와도-겹치지-않는-질문"
        fresh = c.execute("select chunk_id, match_type from kb.search_chunks(%s, %s::extensions.vector, false, 5)", (q, vec)).fetchall()
        none = c.execute("select chunk_id from kb.search_chunks(%s, null, false, 5)", (q,)).fetchall()
        c.execute("update kb.knowledge_chunks set short_title = short_title || ' (수정)' where chunk_id = %s", (cid,))
        stale = c.execute("select chunk_id from kb.search_chunks(%s, %s::extensions.vector, false, 5)", (q, vec)).fetchall()
        c.execute("rollback")
        if not expect_reject(c, "update kb.knowledge_chunks set embedding = %s::extensions.vector where chunk_id = %s", (vec, cid)) \
                or not expect_reject(c, "update kb.knowledge_chunks set embedding = %s::extensions.vector, embedding_model = 'm' where chunk_id = %s", (vec, cid)):
            e1.append("임베딩만 있고 모델명·해시가 없는 행이 들어감")
        if [r[0] for r in fresh] != [cid] or fresh[0][1] != "semantic":
            e1.append("질문 임베딩을 줘도 의미 검색 결과가 나오지 않음")
        if stale:
            e1.append("본문·제목이 바뀐 뒤에도 옛 임베딩이 검색에 쓰임")
        rep.item("E1", 4, not e1, e1 or [f"kb.knowledge_chunks.embedding = {cols['embedding']} (NULL 허용), 앱 DDL({APP_DDL.split('/')[-1]})의 차원 {dim} 과 같음",
                                        "embedding_model·embedded_text_hash 컬럼 있음, 제목을 바꾸면 embedding_input_hash 가 달라져 그 임베딩이 검색에서 빠짐(임시 DB 시험용 벡터)"])

        e2 = []
        res = c.execute("select pg_get_function_result('kb.search_chunks(text, extensions.vector, boolean, integer)'::regprocedure)").fetchone()[0]
        e2 += [f"검색 결과에 {col} 없음" for col in SEARCH_COLUMNS if not re.search(rf"\b{col}\b", res)]
        sample = c.execute("select short_title from kb.knowledge_chunks c join kb.v_chunk_gate g using (chunk_id) where g.visible_default order by 1 limit 1").fetchone()[0]
        if not c.execute("select 1 from kb.search_chunks(%s)", (sample,)).fetchall():
            e2.append("질문 임베딩 없이 검색이 동작하지 않음")
        if none:
            e2.append("겹치는 글자가 없는 질문에 글자 검색 결과가 나옴")
        if not fresh:
            e2.append("질문 임베딩을 줘도 의미 검색을 함께 쓰지 않음")
        rep.item("E2", 4, not e2, e2 or f"search_chunks 반환 컬럼에 {', '.join(SEARCH_COLUMNS)} 있음. 임베딩 없이 글자 검색 동작, 임베딩을 주면 의미 검색 결과 추가(시험용 벡터)")

        vcols = [r[0] for r in c.execute("select attname from pg_attribute where attrelid = 'kb.v_daesatu_export'::regclass and attnum > 0").fetchall()]
        e3 = [f"내보내기 뷰에 {col} 컬럼 없음" for col in EXPORT_COLUMNS if col not in vcols]
        nd = c.execute("select count(*) from kb.global_directives()").fetchone()[0]
        nexp = c.execute("select count(*), count(*) filter (where region is not null), count(*) filter (where cardinality(warnings) > 0) from kb.v_daesatu_export").fetchone()
        if nd == 0:
            e3.append("전역 지시 함수가 돌려주는 규칙이 0건")
        rep.item("E3", 4, not e3, e3 or f"kb.v_daesatu_export 에 {', '.join(EXPORT_COLUMNS)} 가 별도 컬럼({nexp[0]}행, 경고 있는 행 {nexp[2]}), "
                 f"kb.global_directives() 가 전역 지시 {nd}건 반환")

    # E4: 모든 패키지를 적재한 상태 + 패키지 하나씩만 적재한 상태
    stats, failed = run_search_tests(db, pkgs)
    rt_total, rt_failed = run_rule_tests(db, pkgs)
    merged_all = list(run_search_tests.merged)
    kw_fail = [f for f in failed if "[keyword/" in f or "[blocked/" in f]
    e4_ok = not kw_fail and not rt_failed and stats.get("keyword", [0, 0])[1] > 0 and stats.get("block_warn", [0, 0])[1] > 0
    single = {}
    for pkg in pkgs:
        if not os.path.exists(os.path.join(kb_spec.data_dir(pkg), "search_tests.csv")):
            continue
        d1, errs = build(mig_dir, [pkg])
        try:
            st, fl = ({}, ["적재 실패: " + errs[0]]) if errs else run_search_tests(d1, [pkg])
        finally:
            d1.close()
        single[os.path.basename(pkg)] = (st, fl)
    fmt = lambda st: ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(st.items()))   # noqa: E731
    rep.item("E4", 3, e4_ok, [f"모든 패키지 적재 상태(상위 5개): {fmt(stats)}", f"키워드·차단·경고 질의 실패 {len(kw_fail)}건, 규칙 테스트 {rt_total - len(rt_failed)}/{rt_total}"]
             + kw_fail[:5] + rt_failed[:5])
    rep.search = dict(all=stats, all_failed=failed, single={k: (v[0], v[1]) for k, v in single.items()}, rule_tests=(rt_total, rt_failed),
                      merged=merged_all)
    rep.items["E4"]["evidence"].append(
        f"판정 기준: 본문이 같은 청크는 검색이 하나로 합쳐 돌려주므로, 기대 청크가 그 행의 same_text_chunk_ids 에 있으면 나온 것으로 센다 — 이렇게 센 테스트 {len(merged_all)}건(목록은 아래)")


def catalog_dictionary(db):
    rows = db.q("""select c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
                          coalesce(col_description(c.oid, a.attnum), '')
                   from pg_attribute a join pg_class c on c.oid = a.attrelid
                   where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v') and a.attnum > 0 and not a.attisdropped
                   order by c.relname, a.attnum""")
    tables = dict(db.q("select c.relname, coalesce(obj_description(c.oid, 'pg_class'), '') from pg_class c where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v')"))
    return rows, tables


def write_dictionary(db):
    rows, tables = catalog_dictionary(db)
    views = {r[0] for r in db.q("select relname from pg_class where relnamespace = 'kb'::regnamespace and relkind = 'v'")}
    files = {t["table"][3:]: t["file"] for t in kb_spec.TABLES + kb_spec.CODE_TABLES}
    out = ["# kb 데이터 사전", "",
           "임시 DB 의 카탈로그에서 만든 표입니다(`python -I _common/tools/run_db_checks.py --write-dictionary`). 손으로 고치지 않습니다.",
           "실행 검사가 이 파일의 표·뷰·컬럼·타입·NULL 여부를 실제 카탈로그와 대조합니다. 뷰(`v_` 로 시작)도 들어 있습니다.", "",
           "- CSV 에서 빈 칸은 NULL 로 적재합니다. `NOT NULL` 컬럼은 빈 칸이면 적재가 거부됩니다.",
           "- `loaded_at`, `embedding`, `embedding_model`, `embedded_text_hash`, `embedding_input_hash`, `search_text` 는 DB 가 채우는 컬럼이라 CSV 에 없습니다.",
           "- 날짜는 `YYYY-MM-DD`, 참/거짓은 `true`/`false`, ID 는 재실행해도 같습니다.", ""]
    cur = None
    for rel, col, typ, notnull, desc in rows:
        if rel != cur:
            cur = rel
            src = files.get(rel)
            out += ["", f"## kb.{rel}", "", tables.get(rel, ""), "",
                    f"CSV: `{'_common/database/codes/' + src if src in ('regions.csv', 'issue_types.csv', 'rule_scopes.csv') else ('data/' + src if src else ('(뷰 — CSV 없음. 표에서 계산해 보여 준다)' if rel in views else '(CSV 없음 — 적재 스크립트가 기록)'))}`", "",
                    "| 컬럼 | 타입 | NULL | 설명 |", "|---|---|---|---|"]
        out.append(f"| {col} | {typ} | {'NOT NULL' if notnull else 'NULL 허용'} | {desc.replace('|', '/')} |")
    os.makedirs(DOCS_DIR, exist_ok=True)
    open(DICT_PATH, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")


def check_docs(rep, db):
    """F1~F4."""
    rows, _ = catalog_dictionary(db)
    cat = {(r[0], r[1]): (r[2], "NOT NULL" if r[3] else "NULL 허용") for r in rows}
    doc, cur = {}, None
    if os.path.exists(DICT_PATH):
        for line in open(DICT_PATH, encoding="utf-8"):
            m = re.match(r"## kb\.(\w+)", line)
            if m:
                cur = m.group(1)
            m = re.match(r"\| (\w+) \| (.+?) \| (NOT NULL|NULL 허용) \|", line)
            if m and cur:
                doc[(cur, m.group(1))] = (m.group(2), m.group(3))
    diff = [f"{k[0]}.{k[1]}: 문서 {doc.get(k)} / DB {cat.get(k)}" for k in sorted(set(cat) | set(doc)) if cat.get(k) != doc.get(k)]
    rep.item("F1", 4, bool(doc) and not diff, diff[:5] or f"_common/docs/데이터사전.md 의 {len(doc)}개 컬럼(표·컬럼·타입·NULL 여부)이 카탈로그와 일치")

    nocomment = db.q("""select c.relname || '.' || a.attname from pg_attribute a join pg_class c on c.oid = a.attrelid
                        where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v') and a.attnum > 0 and not a.attisdropped
                          and coalesce(col_description(c.oid, a.attnum), '') = ''
                        union all select c.relname from pg_class c where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v')
                          and coalesce(obj_description(c.oid, 'pg_class'), '') = ''""")
    rep.item("F2", 2, not nocomment, [f"comment 없는 것: {[r[0] for r in nocomment][:8]}"] if nocomment else f"kb 표·뷰와 컬럼 {len(cat)}개 모두 comment 있음")

    try:
        res = db.q(open(VERIFY_SQL, encoding="utf-8").read())
        bad = [f"{r[0]} = {r[1]} (기대 {r[2]})" for r in res if r[1] != r[2]]
        rep.item("F3", 2, bool(res) and not bad, bad or f"_common/database/verify_after_load.sql 실행: 확인 {len(res)}개 모두 기대값과 일치")
    except Exception as e:  # noqa: BLE001
        rep.item("F3", 2, False, "verify_after_load.sql 오류: " + str(e).splitlines()[0])

    need = {"호출 방법": r"search_chunks", "필요한 역할": r"authenticated", "API 스키마 노출 설정": r"Exposed schemas|스키마 노출",
            "경고 전달 방법": r"warnings", "실행하지 않은 단계": r"실행하지 않은 단계", "전역 지시": r"global_directives"}
    txt = open(CONNECT_DOC, encoding="utf-8").read() if os.path.exists(CONNECT_DOC) else ""
    miss = [k for k, pat in need.items() if not re.search(pat, txt)]
    rep.item("F4", 2, bool(txt) and not miss, [f"연결 문서에 없는 내용: {miss}"] if miss or not txt else "_common/docs/에이전트_연결.md 에 호출 방법·역할·스키마 노출 설정·경고 전달·실행하지 않은 단계가 있음")


def check_static(rep, mig_dir, pkgs):
    """G5(승인 본문 ↔ 보관 원문), G6(파괴 문장). 패키지 품질 오류는 점수 외로 보고."""
    g6 = []
    for p in migration_files(mig_dir) + glob.glob(os.path.join(kb_spec.COMMON_DB, "*.py")) + [VERIFY_SQL]:
        if not os.path.exists(p):
            continue
        text = open(p, encoding="utf-8").read()
        if p.endswith(".sql"):
            text = "\n".join(st for st in split_sql(text))
            text = re.sub(r"'(?:[^']|'')*'", "''", text)
        else:
            text = re.sub(r'(?s)""".*?"""', "", text)
            text = re.sub(r"#[^\n]*", "", text)
        for pat in (r"\bdelete\s+from\b", r"\btruncate\b", r"\bdrop\s+table\b", r"\bdrop\s+column\b", r"\bdrop\s+schema\b"):
            if re.search(pat, text, re.I):
                g6.append(f"{os.path.basename(p)}: {pat}")
    for m in g6:
        rep.gate("G6", "데이터를 지우는 문장: " + m)
    quality = {}
    for pkg in pkgs:
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            validate_package.run(pkg, quiet=True)
        lines = buf.getvalue().splitlines()
        for ln in lines:
            if "보관 원문에서 찾을 수 없음" in ln or "승인 조건 위반" in ln or "approved 인데 원문을 보관하지 않음" in ln:
                rep.gate("G5", os.path.basename(pkg) + ln.strip())
        quality[os.path.basename(pkg)] = [ln.strip() for ln in lines if "[오류]" in ln or "[품질 오류]" in ln]
    rep.quality = quality
    rep.notes.append("G6 검사: 마이그레이션·적재 코드에서 delete from / truncate / drop table / drop column / drop schema 검색 → " + (str(g6) if g6 else "0건"))
    rep.notes.append("G5 검사: validate_package 가 승인 청크 본문 전부를 보관 원문과 글자 대조 → " + ("위반 있음" if rep.gates["G5"] else "위반 0건"))


POINTS = [("A1", 8), ("A2", 6), ("A3", 3), ("A4", 3), ("B1", 7), ("B2", 4), ("B3", 4), ("C1", 8), ("C2", 7), ("C3", 3), ("C4", 2),
          ("D1", 5), ("D2", 8), ("D3", 7), ("E1", 4), ("E2", 4), ("E3", 4), ("E4", 3), ("F1", 4), ("F2", 2), ("F3", 2), ("F4", 2)]


def write_report(rep, env, pkgs, counts):
    total = sum(v["earned"] for v in rep.items.values())
    e = sum(rep.items.get(k, {}).get("earned", 0) for k in ("E1", "E2", "E3", "E4"))
    gates = {g: m for g, m in rep.gates.items() if m}
    passed = total >= 85 and not gates and e >= 11
    out = ["# kb DB 자체 점수표", "",
           f"- 실행: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} · `python -I _common/tools/run_db_checks.py`",
           f"- 실행 환경: {env} — **PGlite 흉내 환경(실제 Supabase 미확인)**",
           "- 흉내 낸 부분: 역할 anon·authenticated·service_role, extensions 스키마와 그 usage 권한, storage.buckets 표",
           f"- 대상: 마이그레이션 {len(migration_files(kb_spec.MIGRATIONS_DIR))}개, 패키지 {len(pkgs)}개",
           "- 이 점수는 만든 쪽의 자체 점검입니다. 최종 판정은 새 세션의 검증 프롬프트로 합니다.", "",
           "| ID | 배점 | 득점 | 상태(통과/실패/미실행) | 증거(명령·결과 파일) |", "|---|---|---|---|---|"]
    for iid, pts in POINTS:
        it = rep.items.get(iid, dict(earned=0, status="미실행", evidence=["실행하지 못함"]))
        out.append(f"| {iid} | {pts} | {it['earned']} | {it['status']} | {'<br>'.join(x.replace('|', '/') for x in it['evidence'])} |")
    out += ["", f"**총점: {total}/100** · E 영역 {e}/15", ""]
    for g in sorted(rep.gates):
        out.append(f"- {g}: " + ("**해당** — " + "; ".join(rep.gates[g][:3]) if rep.gates[g] else ("해당 없음" if g != "G7" else "해당 없음(채점표·검색 테스트의 질의와 기대값을 바꾸지 않음 — 변경 내역은 docs 참고)")))
    out += ["", f"**최종 판정(자체): {'합격' if passed else '불합격'}** (조건: 85점 이상, 탈락 조건 0건, E 11점 이상)", ""]
    s = getattr(rep, "search", None)
    if s:
        out += ["## 검색 테스트(상위 5개 기준, 글자 검색만 — 임베딩 없음)", "", "| 적재 상태 | 키워드 | 차단·경고 | 자연스러운 문장(점수 외) |", "|---|---|---|---|"]
        f = lambda st, k: "{}/{}".format(*st.get(k, [0, 0]))   # noqa: E731
        out.append(f"| 모든 패키지 | {f(s['all'], 'keyword')} | {f(s['all'], 'block_warn')} | {f(s['all'], 'sentence')} |")
        for name, (st, fl) in s["single"].items():
            out.append(f"| {name} 만 | {f(st, 'keyword')} | {f(st, 'block_warn')} | {f(st, 'sentence')} |")
        out += ["", "실제 임베딩 검색 적중률: **미실행**(임베딩 API 를 호출하지 않음).", "", "실패한 질의(모든 패키지 적재 상태):", ""]
        out += [f"- {x}" for x in s["all_failed"]] or ["- 없음"]
        out += ["", f"규칙 테스트: {s['rule_tests'][0] - len(s['rule_tests'][1])}/{s['rule_tests'][0]} 통과"] + [f"- {x}" for x in s["rule_tests"][1]]
        out += ["", "기대 청크가 직접 나오지 않고 '같은 본문 합치기'로 다른 ID 의 행에 담겨 나온 테스트(모든 패키지 적재 상태). 통과로 세지만 엄격하게 보면 직접 일치가 아니다:", ""]
        out += [f"- {x}" for x in s.get("merged", [])] or ["- 없음"]
    if counts:
        out += ["", "## 적재 건수(모든 패키지)", "", "| 표 | 행 |", "|---|---|"] + [f"| {k} | {v} |" for k, v in counts.items()]
    q = getattr(rep, "quality", {})
    if q:
        out += ["", "## 패키지 내용 품질(점수 외 — DB 점수와 따로 보고)", ""]
        for name, lines in q.items():
            out.append(f"- {name}: " + ("문제 없음" if not lines else f"{len(lines)}건"))
            out += [f"  - {ln}" for ln in lines[:12]]
    out += ["", "## 참고", ""] + [f"- {n}" for n in rep.notes]
    os.makedirs(OUT_DIR, exist_ok=True)
    open(os.path.join(OUT_DIR, "점수표.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    open(os.path.join(OUT_DIR, "run.log"), "w", encoding="utf-8", newline="\n").write("\n".join(rep.log) + "\n")
    return passed, total


def full_run(mig_dir, pkgs, write_dict=False):
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    rep = Report()
    check_static(rep, mig_dir, pkgs)
    db, counts = check_first_apply_and_load(rep, mig_dir, pkgs)
    env = db.version
    try:
        if counts is None:
            return rep, env, counts
        if write_dict:
            write_dictionary(db)
        db = check_rerun(rep, db, mig_dir, pkgs)
        check_permissions(rep, db)
        check_structure(rep, db, mig_dir)
        check_leaks(rep, db)
        check_docs(rep, db)
        check_search_readiness(rep, db, pkgs, mig_dir)
    finally:
        db.close()
    return rep, env, counts


# --------------------------------------------------------------------------- 검사가 실패를 잡는지
def self_test(pkgs):
    """일부러 망가뜨린 임시 사본이 불합격하는지. 원본 파일은 건드리지 않는다."""
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    results = []
    sample = [p for p in pkgs if "kimseunghee_07" in p][0]

    def copy_pkg(name):
        dst = os.path.join(TMP_DIR, name)
        shutil.copytree(sample, dst, ignore=shutil.ignore_patterns("__pycache__", "load_errors"))
        return dst

    def copy_mig(name):
        dst = os.path.join(TMP_DIR, name)
        shutil.copytree(kb_spec.MIGRATIONS_DIR, dst)
        return dst

    def edit_csv(pkg, name, fn):
        path = os.path.join(pkg, "data", name)
        rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
        fields = list(rows[0].keys())
        rows = fn(rows)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    import contextlib
    import io

    # 1) 필수 값 빈칸
    p = copy_pkg("pkg_blank_locator")

    def blank(rows):
        rows[0]["locator"] = ""
        return rows
    edit_csv(p, "knowledge_chunks.csv", blank)
    with contextlib.redirect_stdout(io.StringIO()):
        offline = validate_package.run(p, quiet=True, gate="load")
    db, errs = build(kb_spec.MIGRATIONS_DIR, [])
    with db.conn() as c:
        c.execute("insert into kb.regions values ('전국', 'x')")
        db_reject = expect_reject(c, "insert into kb.source_documents (source_id, title, publisher, doc_type, source_grade, retrieval_method, original_status, approval_status) values ('S', 't', 'p', 'news', 'B', 'c', 'not_retrieved', 'pending'); "
                                     "insert into kb.source_sections values ('SEC', 'S', null, 'document', 1, 't', null, null); "
                                     "insert into kb.knowledge_chunks (chunk_id, source_id, parent_section_id, source_block_id, order_no, info_type, region, short_title, text_original, text_is_excerpt, text_format, locator, source_grade, text_check, verification_status, approval_status, version, char_count) "
                                     "values ('C', 'S', 'SEC', 'SEC', 1, 'fact', '전국', 't', 'x', false, 'text', '', 'B', 'not_checked', 'unverified', 'pending', 'v', 1)")
    db.close()
    results.append(("필수 값(locator) 빈칸 → 패키지 검증 실패 + DB 삽입 거부", (not offline) and db_reject))

    # 2) anon 권한 부여
    m = copy_mig("mig_anon_grant")
    f3 = migration_files(m)[-1]
    open(f3, "a", encoding="utf-8").write("\ngrant select on kb.knowledge_chunks to anon;\n")
    db, errs = build(m, [])
    leaks = privilege_problems(db)
    db.close()
    results.append(("anon 에게 표 읽기 권한을 준 마이그레이션 → 권한 검사 실패", bool(leaks)))

    # 3) 대상 없는 규칙
    p = copy_pkg("pkg_rule_no_target")
    edit_csv(p, "rule_targets.csv", lambda rows: [r for r in rows if r["rule_id"] != "RULE-K07-005"])
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok3 = validate_package.run(p, quiet=True, gate="load")
    results.append(("대상 청크가 없는 경고 규칙 → 패키지 검증 실패", (not ok3) and "대상 청크 0건" in buf.getvalue()))

    # 4) 재실행 불가 SQL
    m = copy_mig("mig_not_rerunnable")
    open(os.path.join(m, "20261130000004_bad.sql"), "w", encoding="utf-8").write("create table kb.zz_bad (id integer primary key);\n")
    db, errs = build(m, [])
    rep = Report()
    with contextlib.redirect_stdout(io.StringIO()):
        db = check_rerun(rep, db, m, [])
    db.close()
    results.append(("다시 실행하면 오류가 나는 SQL → 재실행 검사 실패(G1)", rep.items["D2"]["earned"] == 0 and bool(rep.gates["G1"])))

    # 5) 앞 파일을 다시 실행하면 권한이 열리는 SQL
    m = copy_mig("mig_reopen")
    f1 = migration_files(m)[0]
    s = open(f1, encoding="utf-8").read()
    open(f1, "w", encoding="utf-8").write(s.replace("\ncommit;", "\ngrant select on kb.knowledge_chunks to authenticated;\ncommit;", 1))
    open(os.path.join(m, "20261130000004_close.sql"), "w", encoding="utf-8").write("revoke select on kb.knowledge_chunks from authenticated;\n")
    db, errs = build(m, [])
    rep = Report()
    with contextlib.redirect_stdout(io.StringIO()):
        db = check_rerun(rep, db, m, [])
    db.close()
    results.append(("앞 파일 재실행 때 닫았던 권한이 다시 열리는 SQL → 재실행 검사 실패(G2)", rep.items["D2"]["earned"] == 0 and bool(rep.gates["G2"])))

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    out = ["# 검사가 실패를 잡는지 확인(일부러 망가뜨린 임시 사본)", "",
           f"실행: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} · `python -I _common/tools/run_db_checks.py --self-test`", "",
           "| 망가뜨린 것 → 기대 | 결과 |", "|---|---|"]
    out += [f"| {name} | {'잡음' if ok else '**못 잡음**'} |" for name, ok in results]
    os.makedirs(OUT_DIR, exist_ok=True)
    open(os.path.join(OUT_DIR, "검사_자체시험.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    for name, ok in results:
        print(("잡음   " if ok else "못 잡음 ") + name)
    return all(ok for _, ok in results)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--write-dictionary", action="store_true")
    a = ap.parse_args()
    pkgs = kb_spec.list_packages()
    if a.self_test:
        sys.exit(0 if self_test(pkgs) else 1)
    rep, env, counts = full_run(kb_spec.MIGRATIONS_DIR, pkgs, write_dict=a.write_dictionary)
    passed, total = write_report(rep, env, pkgs, counts)
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print(f"\n총점 {total}/100 — {'합격' if passed else '불합격'} (자체 점검). 점수표: _common/check_results/점수표.md")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
