# -*- coding: utf-8 -*-
"""검증용 공통 도구(대상 저장소의 검사 코드를 쓰지 않고 따로 작성). 임시 DB 는 127.0.0.1 의 PGlite 만 쓴다."""
import glob
import hashlib
import os
import socket
import subprocess
import sys
import time

import psycopg

ROOT = r"C:\Users\admin\Desktop\k뉴딜 팀 프로젝트\자료 원문"
COMMON = os.path.join(ROOT, "_common")
MIG = sorted(glob.glob(os.path.join(COMMON, "database", "migrations", "*.sql")))
OUT = os.path.dirname(os.path.abspath(__file__))


class DB:
    def __init__(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        self.url = f"postgresql://postgres@127.0.0.1:{self.port}/postgres"
        self.proc = subprocess.Popen(["node", os.path.join(COMMON, "tools", "pglite_server.mjs"), str(self.port)],
                                     cwd=os.path.join(COMMON, "tools"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        line = self.proc.stdout.readline()
        assert line.startswith("READY"), line
        self.version = line.strip()
        self.conn = psycopg.connect(self.url, autocommit=True, prepare_threshold=None)

    def q(self, sql, params=None):
        with self.conn.cursor() as c:
            c.execute(sql, params)
            return c.fetchall() if c.description else []

    def reconnect(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        self.conn = psycopg.connect(self.url, autocommit=True, prepare_threshold=None)
        self.q("reset role")

    def close(self):
        try:
            self.conn.close()
        finally:
            self.proc.terminate()


def split_sql(text):
    """문장 단위로 나눈다(작은따옴표, $tag$ 인용, -- 주석, /* */ 주석을 지킨다)."""
    out, buf, i, n = [], [], 0, len(text)
    while i < n:
        ch = text[i]
        if text.startswith("--", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            buf.append(text[i:j]); i = j; continue
        if text.startswith("/*", i):
            j = text.find("*/", i) + 2
            buf.append(text[i:j]); i = j; continue
        if ch == "'":
            j = i + 1
            while j < n:
                if text[j] == "'" and j + 1 < n and text[j + 1] == "'":
                    j += 2; continue
                if text[j] == "'":
                    break
                j += 1
            buf.append(text[i:j + 1]); i = j + 1; continue
        if ch == "$":
            j = text.find("$", i + 1)
            tag = text[i:j + 1] if j > 0 else ""
            if tag and all(c.isalnum() or c == "_" for c in tag[1:-1]):
                k = text.find(tag, j + 1)
                buf.append(text[i:k + len(tag)]); i = k + len(tag); continue
        if ch == ";":
            s = "".join(buf).strip()
            if s:
                out.append(s)
            buf = []; i += 1; continue
        buf.append(ch); i += 1
    s = "".join(buf).strip()
    if s:
        out.append(s)
    return [s for s in out if any(l.strip() and not l.strip().startswith("--") for l in s.split("\n"))]


def apply_file(db, path, mode):
    """mode='file': 파일 전체를 한 번에(파일 단위). mode='auto': 문장마다 자동 커밋."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        if mode == "file":
            db.conn.execute(text)
        else:
            for st in split_sql(text):
                db.conn.execute(st)
        return None
    except Exception as e:  # noqa: BLE001
        try:
            db.conn.execute("rollback")
        except Exception:  # noqa: BLE001
            pass
        return f"{os.path.basename(path)} [{mode}]: {type(e).__name__}: {str(e)[:300]}"


SNAP = {
    "columns": """select table_name, column_name, data_type, udt_name, is_nullable, coalesce(column_default,''), coalesce(generation_expression,'')
                  from information_schema.columns where table_schema='kb' order by 1,2""",
    "constraints": """select c.conrelid::regclass::text, c.conname, c.contype::text, pg_get_constraintdef(c.oid) from pg_constraint c
                      join pg_namespace n on n.oid=c.connamespace where n.nspname='kb' order by 1,2""",
    "indexes": "select tablename, indexname, indexdef from pg_indexes where schemaname='kb' order by 1,2",
    "functions": """select p.proname, pg_get_function_identity_arguments(p.oid), pg_get_functiondef(p.oid), p.prosecdef::text,
                    coalesce(p.proconfig::text,''), coalesce(p.proacl::text,'') from pg_proc p join pg_namespace n on n.oid=p.pronamespace
                    where n.nspname='kb' order by 1,2""",
    "relations": """select c.relname, c.relkind::text, c.relrowsecurity::text, c.relforcerowsecurity::text, coalesce(c.reloptions::text,''),
                    coalesce(c.relacl::text,''), case when c.relkind='v' then pg_get_viewdef(c.oid) else '' end
                    from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='kb' and c.relkind in ('r','v','m','S') order by 1""",
    "column_acl": """select c.relname, a.attname, a.attacl::text from pg_attribute a join pg_class c on c.oid=a.attrelid
                     join pg_namespace n on n.oid=c.relnamespace where n.nspname='kb' and a.attacl is not null order by 1,2""",
    "policies": "select tablename, policyname, permissive, roles::text, cmd, coalesce(qual,''), coalesce(with_check,'') from pg_policies where schemaname='kb' order by 1,2",
    "schema_acl": "select nspname, coalesce(nspacl::text,'') from pg_namespace where nspname='kb'",
    "comments": """select c.relname, a.attnum, coalesce(d.description,'') from pg_class c join pg_namespace n on n.oid=c.relnamespace
                   left join pg_attribute a on a.attrelid=c.oid and a.attnum>0 and not a.attisdropped
                   left join pg_description d on d.objoid=c.oid and d.objsubid=a.attnum
                   where n.nspname='kb' and c.relkind in ('r','v') order by 1,2""",
    "default_acl": "select defaclrole::regrole::text, defaclnamespace::regnamespace::text, defaclobjtype::text, defaclacl::text from pg_default_acl order by 1,2,3",
}


def snapshot(db):
    db.q("reset role")
    snap = {}
    for k, sql in SNAP.items():
        rows = db.q(sql)
        snap[k] = hashlib.sha256(repr(rows).encode("utf-8")).hexdigest()[:16] + f"({len(rows)})"
    tables = [r[0] for r in db.q("select c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='kb' and c.relkind='r' order by 1")]
    data = {}
    for t in tables:
        n, h = db.q(f'select count(*), coalesce(md5(string_agg(md5(x::text), \'\' order by md5(x::text))), \'\') from kb."{t}" x')[0]
        data[t] = (n, h)
    snap["data"] = data
    return snap


def diff(a, b):
    out = [k for k in a if k != "data" and a[k] != b.get(k)]
    out += [f"data:{t}" for t in a["data"] if a["data"][t] != b["data"].get(t)]
    out += [f"data:+{t}" for t in b["data"] if t not in a["data"]]
    return out


def load_all(db, tag):
    """대상의 실제 적재 스크립트를 임시 DB 접속정보만 넘겨 실행한다."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("SUPABASE", "PG", "DATABASE", "KB_"))}
    env.update(SUPABASE_DB_URL=db.url, KB_DB_ROLE="service_role", PYTHONIOENCODING="utf-8")
    db.conn.close()
    r = subprocess.run([sys.executable, "-I", os.path.join(COMMON, "database", "load_kb.py"), "--all", "--apply",
                        "--errors-dir", os.path.join(OUT, f"load_errors_{tag}")], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    with open(os.path.join(OUT, f"load_{tag}.log"), "w", encoding="utf-8") as f:
        f.write(r.stdout + "\n--- stderr ---\n" + r.stderr)
    time.sleep(0.3)
    db.reconnect()
    return r.returncode, r.stdout, r.stderr
