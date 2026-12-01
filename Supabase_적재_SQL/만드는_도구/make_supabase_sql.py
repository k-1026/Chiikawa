# -*- coding: utf-8 -*-
"""자료 원문/ 의 마이그레이션 + 전 패키지 CSV 를 Supabase SQL 편집기·psql 에 그대로 넣을 수 있는 SQL 파일로 만든다.
방법: 임시 DB(내장 PGlite, 127.0.0.1)에 실제 마이그레이션과 실제 적재 스크립트를 돌린 뒤, 들어간 행을 INSERT 문으로 내보낸다.
그다음 빈 임시 DB 에 만든 SQL 만 실행해 표별 건수·내용 해시가 같은지 확인한다. 원격 DB 에는 접속하지 않는다."""
import datetime
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import DB, MIG, ROOT, apply_file, load_all, snapshot  # noqa: E402

OUT = os.path.join(os.path.dirname(ROOT), "Supabase_적재_SQL")
os.makedirs(OUT, exist_ok=True)
SKIP = {"load_runs"}          # 적재 스크립트의 실행 기록 — 데이터가 아니라 내보내지 않는다

a = DB()
errs = [e for e in (apply_file(a, p, "file") for p in MIG) if e]
assert not errs, errs
rc, out, err = load_all(a, "sqlgen")
assert rc == 0, out[-400:]
q = a.q
tables = [r[0] for r in q("select c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='kb' and c.relkind='r' order by 1") if r[0] not in SKIP]
deps = {t: set() for t in tables}
selfref = {}
for child, parent, ccols, pcols in q("""select k.conrelid::regclass::text, k.confrelid::regclass::text,
        (select array_agg(a.attname order by x.o) from unnest(k.conkey) with ordinality x(n,o) join pg_attribute a on a.attrelid=k.conrelid and a.attnum=x.n),
        (select array_agg(a.attname order by x.o) from unnest(k.confkey) with ordinality x(n,o) join pg_attribute a on a.attrelid=k.confrelid and a.attnum=x.n)
        from pg_constraint k join pg_namespace n on n.oid=k.connamespace where n.nspname='kb' and k.contype='f'"""):
    c, p = child.replace("kb.", ""), parent.replace("kb.", "")
    if c == p:
        selfref.setdefault(c, []).append((ccols, pcols))
    elif c in deps and p in deps:
        deps[c].add(p)
order = []
while deps:
    ready = sorted(t for t, d in deps.items() if not d)
    assert ready, deps
    for t in ready:
        order.append(t)
        del deps[t]
    for d in deps.values():
        d.difference_update(ready)


def export(t):
    cols = [r[0] for r in q("select column_name from information_schema.columns where table_schema='kb' and table_name=%s and is_generated='NEVER' order by ordinal_position", (t,))]
    pk = q("""select (select array_agg(a.attname order by x.o) from unnest(k.conkey) with ordinality x(n,o)
                      join pg_attribute a on a.attrelid=k.conrelid and a.attnum=x.n)
              from pg_constraint k where k.conrelid=%s::regclass and k.contype='p'""", (f"kb.{t}",))[0][0]
    collist = ", ".join('"%s"' % c for c in cols)
    vals = " || ', ' || ".join('quote_nullable("%s"::text)' % c for c in cols)
    key = " || chr(31) || ".join('coalesce("%s"::text, \'\')' % c for c in pk)
    rows = q(f'select {key}, {vals} from kb."{t}" order by 1')
    if t in selfref:          # 부모 행이 먼저 들어가도록 깊이 순으로 정렬
        ccols, pcols = selfref[t][0]
        ck = " || chr(31) || ".join('coalesce("%s"::text, \'\')' % c for c in pcols)
        pkk = " || chr(31) || ".join('coalesce("%s"::text, \'\')' % c for c in ccols)
        nullp = " or ".join('"%s" is null' % c for c in ccols)
        par = {r[0]: (None if r[2] else r[1]) for r in q(f'select {ck}, {pkk}, ({nullp}) from kb."{t}"')}
        # par: 자기 키(부모가 가리키는 컬럼 조합) → 부모 키
        selfkey = {r[0]: r[1] for r in q(f'select {key}, {ck} from kb."{t}"')}

        def depth(k, seen=0):
            p = par.get(k)
            return 0 if p is None or seen > 50 else 1 + depth(p, seen + 1)
        rows.sort(key=lambda r: (depth(selfkey[r[0]]), r[0]))
    head = f'insert into kb."{t}" ({collist}) values\n'
    out, n = [], 0
    for i in range(0, len(rows), 200):          # 200 행씩 묶어 한 문장으로
        part = rows[i:i + 200]
        out.append(head + ",\n".join(f"  ({r[1]})" for r in part) + "\non conflict do nothing;\n")
        n += len(part)
    return n, "".join(out)


head_commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
stamp = datetime.date.today().isoformat()
note = f"""-- kb 원문 DB — Supabase 적재용 SQL (만든 날 {stamp}, 저장소 커밋 {head_commit})
-- 이 파일은 `자료 원문/_common/database/migrations/` 의 마이그레이션과 `자료 원문/*_원문DB/data/*.csv` 에서 자동으로 만든 것입니다.
-- 기준은 마이그레이션 파일과 CSV 입니다. 내용을 고칠 때는 이 파일이 아니라 그쪽을 고친 뒤 다시 만드세요.
-- 다시 실행해도 안전합니다(구조는 재실행 안전, 데이터는 이미 있는 행을 건너뜀). 기존 행을 지우거나 바꾸지 않습니다.
-- 임베딩 컬럼은 비어 있습니다(적재 후 임베딩 생성 필요). 원문 파일(originals/)은 이 SQL 에 들어 있지 않습니다.
"""
schema = note + "\n" + "\n\n".join(f"-- ===== {os.path.basename(p)} =====\n" + open(p, encoding="utf-8").read().rstrip() for p in MIG) + "\n"
data_parts, counts = [], {}
for t in order:
    n, sql = export(t)
    counts[t] = n
    if n:
        data_parts.append(f"-- ----- kb.{t}: {n}행 -----\n{sql}")
data = note + "-- 구조(1_구조.sql)를 먼저 실행한 뒤 이 파일을 실행하세요. 표 순서는 참조(FK) 순서입니다.\n\nbegin;\n\n" + "\n".join(data_parts) + "\ncommit;\n"
files = {"1_구조.sql": schema, "2_데이터.sql": data, "kb_전체_한번에.sql": schema + "\n\n-- ================= 데이터 =================\n\n" + data.split("\n\nbegin;", 1)[0].split(note, 1)[1] + "\nbegin;" + data.split("\n\nbegin;", 1)[1]}
for name, text in files.items():
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
base = snapshot(a)
a.close()

# ---- 검증: 빈 DB 에 만든 SQL 만 실행 ----
res = {}
for label, seq in (("구조→데이터", ["1_구조.sql", "2_데이터.sql"]), ("한번에", ["kb_전체_한번에.sql"]), ("한번에 두 번", ["kb_전체_한번에.sql", "kb_전체_한번에.sql"])):
    b = DB()
    try:
        for name in seq:
            b.conn.execute(files[name])
        s = snapshot(b)
        diff = [t for t in base["data"] if t not in SKIP and base["data"][t] != s["data"].get(t)]
        cat = [k for k in base if k != "data" and base[k] != s.get(k)]
        res[label] = ("일치" if not diff and not cat else f"다름: 데이터 {diff} 카탈로그 {cat}")
    except Exception as e:  # noqa: BLE001
        res[label] = "오류: " + str(e)[:200]
    b.close()
print("표 순서:", " → ".join(order))
print("행 수:", {t: n for t, n in counts.items()}, "합계", sum(counts.values()))
for name in files:
    print(name, round(os.path.getsize(os.path.join(OUT, name)) / 1024), "KB")
print("검증:", res)
