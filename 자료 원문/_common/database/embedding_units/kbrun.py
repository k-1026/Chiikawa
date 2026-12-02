# -*- coding: utf-8 -*-
"""~/.supabase_kb.env 를 읽어 환경변수로 넘기고 작업을 실행한다. 비밀값은 출력하지 않는다.
python kbrun.py check                 # 접속·현재 상태 확인 (읽기만)
python kbrun.py sql <파일.sql>         # SQL 파일을 한 트랜잭션으로 실행
python kbrun.py query "<select ...>"  # 조회 결과 출력
python kbrun.py run <명령...>          # 환경변수를 넣고 다른 명령 실행
"""
import os, re, subprocess, sys
from pathlib import Path

ENV = Path(os.environ["USERPROFILE"]) / os.environ.get("KB_ENV_NAME", ".supabase_kb.env")


def load_env():
    for ln in ENV.read_text("utf-8-sig").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#") or "=" not in ln:
            continue
        k, v = ln.split("=", 1)
        os.environ[k.strip()] = v.strip()


def scrub(msg):
    s = str(msg)
    for k in ("SUPABASE_DB_URL", "SUPABASE_SERVICE_ROLE_KEY", "EMBEDDING_API_KEY"):
        v = os.environ.get(k)
        if v:
            s = s.replace(v, f"<{k}>")
    return re.sub(r"(postgres(?:ql)?://[^:/@]+:)[^@]+@", r"\1***@", s)


def conn():
    import psycopg
    return psycopg.connect(os.environ["SUPABASE_DB_URL"], prepare_threshold=None, connect_timeout=20)


def main():
    load_env()
    cmd = sys.argv[1]
    try:
        if cmd == "check":
            with conn() as c, c.cursor() as cur:
                cur.execute("select current_user, version()")
                u, v = cur.fetchone()
                print("접속 OK · 사용자", u, "·", v.split(",")[0])
                cur.execute("select nspname from pg_namespace where nspname in ('kb','daesatu','extensions') order by 1")
                print("스키마:", [r[0] for r in cur.fetchall()])
                cur.execute("select extname, extversion from pg_extension where extname in ('vector','pg_trgm') order by 1")
                print("확장:", cur.fetchall())
                cur.execute("select count(*) from information_schema.tables where table_schema='kb'")
                print("kb 표 수:", cur.fetchone()[0])
                cur.execute("select count(*) from information_schema.tables where table_schema='public'")
                print("public 표 수:", cur.fetchone()[0])
        elif cmd == "sql":
            p = Path(sys.argv[2])
            with conn() as c, c.cursor() as cur:
                cur.execute(p.read_text("utf-8-sig"))
            print("실행 OK:", p.name)
        elif cmd == "query":
            with conn() as c, c.cursor() as cur:
                cur.execute(sys.argv[2])
                if cur.description:
                    print([d.name for d in cur.description])
                    for r in cur.fetchall():
                        print(r)
        elif cmd == "run":
            r = subprocess.run(sys.argv[2:], capture_output=True, text=True, encoding="utf-8", errors="replace")
            print(scrub(r.stdout)[-6000:])
            if r.stderr.strip():
                print("[stderr]", scrub(r.stderr)[-3000:])
            sys.exit(r.returncode)
    except Exception as e:  # noqa
        print("오류:", type(e).__name__, scrub(e))
        sys.exit(1)


main()
