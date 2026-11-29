"""DB스키마/tools/load.py — data/*.jsonl 을 Supabase(daesatu 스키마)에 반영한다. **반영 담당자가 실행한다.**

무엇을 하는 파일인가
- 기본은 미리보기: DB 를 읽기만 하고 표별 현재 행 수, 넣을 행·지워질 행 수, 새로 임베딩할 조각 수를 보여 준다.
- --apply: check 먼저 → 새 조각만 임베딩(멈춰도 이어서) → 한 트랜잭션에서 schema.sql 실행,
  새 표는 spec.LOAD_ORDER 역순 DELETE 후 INSERT, knowledge_chunks 는 DB 에 없는 id 만 INSERT. 실패하면 ROLLBACK.
- --prune-chunks 를 같이 줄 때만 오래된 조각을 지운다(아래 "범위" 참고). 기존 표(users, orgs, …)는 만들거나 바꾸지 않는다.
- 비밀값(DATABASE_URL, GEMINI_API_KEY)은 출력하지 않는다. 오류 메시지에서도 값은 ***로 가린다.

입력
- DB스키마/data/*.jsonl, schema.sql, manifest.json (build.py 가 만든 것. check.py 를 통과해야 함)
- 「대사투!페스티벌 데모 시안/데모_v06/.env」의 DATABASE_URL, GEMINI_API_KEY, EMBEDDING_MODEL, EMBEDDING_DIM
  (파일을 직접 읽어 환경변수로 옮긴다. 미리보기에는 DATABASE_URL 만 필요)
- DB 드라이버는 psycopg(3) 또는 psycopg2 중 설치된 것을 쓴다. 이 파일은 아무것도 설치하지 않는다.
- 임베딩은 rgh.py 의 embed_texts(…, 'RETRIEVAL_DOCUMENT', partial_path=…) 를 쓰고 numpy·google-genai 가 필요하다(rgh 와 같음).

실행 (저장소 루트에서)
    python DB스키마/tools/load.py                      # 미리보기(DB 읽기만)
    python DB스키마/tools/load.py --apply              # 반영
    python DB스키마/tools/load.py --apply --prune-chunks

범위 (이 파일이 고른 안전 해석 — 반영 전에 확인할 것)
- 이번 data/ 는 --file 로 일부 파일만 변환한 결과다. 그래서 --prune-chunks 는 "jsonl 에 없는 모든 조각"이 아니라
  manifest 의 대상 파일(file 이름)에 속하면서 jsonl 에 없는 조각 id 만 지운다. 다른 파일의 조각은 건드리지 않는다.
- 새 표 5개는 DELETE 후 INSERT 이므로 data/ 가 이번 범위의 전부로 바뀐다(다른 사람이 먼저 넣은 행도 지워진다).
  파일을 나눠 반영할 때는 앞 파일 + 새 파일을 같이 지정해 다시 build·check 한 data/ 로 반영해야 한다.
- knowledge_chunks 의 열은 spec.CHUNK_KEYS + embedding(pgvector) 으로 가정한다. --apply 는 시작 전에
  information_schema 로 열을 확인하고, 모르는 NOT NULL 열이 있거나 열이 없으면 아무것도 바꾸지 않고 멈춘다.
- 임베딩 입력은 rgh.embed_input(조각) 이다(기존 색인과 같은 방식).
"""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
import check  # noqa: E402
import spec  # noqa: E402

SCHEMA_DIR = build.SCHEMA_DIR
DATA = SCHEMA_DIR / 'data'
ENV_PATH = build.ROOT / '대사투!페스티벌 데모 시안/데모_v06/.env'
ENV_KEYS = ('DATABASE_URL', 'GEMINI_API_KEY', 'EMBEDDING_MODEL', 'EMBEDDING_DIM')
SECRET_KEYS = ('DATABASE_URL', 'GEMINI_API_KEY')
NEW_TABLES = list(spec.LOAD_ORDER)
CHUNK_COLS = list(spec.CHUNK_KEYS) + ['embedding']
SCHEMA = spec.SCHEMA


# ------------------------------------------------------------------ 환경
def read_env(need):
    """.env 에서 ENV_KEYS 를 읽어 os.environ 에 넣는다(rgh 가 환경변수를 쓰므로). 값은 출력하지 않는다.
    need 에 든 키가 없으면 키 '이름'만 알리고 멈춘다."""
    if not ENV_PATH.exists():
        raise SystemExit('.env 가 없습니다: 데모_v06/.env (.env.example 을 참고해 만드세요)')
    vals = {}
    for line in ENV_PATH.read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        k, v = k.strip(), v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
            v = v[1:-1]
        if k in ENV_KEYS:
            vals[k] = v
    missing = [k for k in need if not vals.get(k)]
    if missing:
        raise SystemExit('.env 에 없는 항목: ' + ', '.join(missing))
    os.environ.update(vals)
    return vals


def scrub(msg, vals):
    """오류 메시지에서 비밀값을 ***로 가린다."""
    for k in SECRET_KEYS:
        if vals.get(k):
            msg = msg.replace(vals[k], '***')
    return msg


def connect(url):
    """psycopg(3) → psycopg2 순으로 시도. 설치된 것이 없으면 안내하고 멈춘다."""
    try:
        import psycopg
        return psycopg.connect(url)
    except ImportError:
        pass
    try:
        import psycopg2
        return psycopg2.connect(url)
    except ImportError:
        raise SystemExit('psycopg 또는 psycopg2 가 필요합니다(이 파일은 설치하지 않습니다).')


# ------------------------------------------------------------------ 데이터
def read_rows(name):
    return [json.loads(l) for l in (DATA / (name + '.jsonl')).read_text(encoding='utf-8').splitlines() if l]


def load_manifest():
    return json.loads((SCHEMA_DIR / 'manifest.json').read_text(encoding='utf-8'))


def qt(table):
    return '%s."%s"' % (SCHEMA, table)


def table_exists(cur, table):
    cur.execute('SELECT to_regclass(%s) IS NOT NULL', ('%s."%s"' % (SCHEMA, table),))
    return cur.fetchone()[0]


def db_ids(cur, table):
    if not table_exists(cur, table):
        return None
    cur.execute('SELECT id FROM %s' % qt(table))
    return {r[0] for r in cur.fetchall()}


def stale_chunk_ids(cur, chunks, files):
    """manifest 대상 파일에 속하면서 jsonl 에 없는 knowledge_chunks id (--prune-chunks 가 지울 것)."""
    keep = {c['id'] for c in chunks}
    cur.execute('SELECT id FROM %s WHERE "file" = ANY(%%s)' % qt('knowledge_chunks'), (list(files),))
    return sorted(r[0] for r in cur.fetchall() if r[0] not in keep)


# ------------------------------------------------------------------ 미리보기
def preview(vals):
    manifest = load_manifest()
    files = [p.rsplit('/', 1)[-1] for p in manifest['files']['selected']]
    chunks = read_rows('knowledge_chunks')
    conn = connect(vals['DATABASE_URL'])
    try:
        cur = conn.cursor()
        cur.execute('SET TRANSACTION READ ONLY')
        print('미리보기(DB 읽기만). 기준 커밋 %s, 대상 파일 %d개' % (manifest['base_commit'][:7], len(files)))
        print('%-18s %8s %8s %8s' % ('표', '현재', '넣을', '지울'))
        for t in NEW_TABLES:
            ids = db_ids(cur, t)
            n = len(read_rows(t))
            print('%-18s %8s %8d %8s' % (t, '(표 없음)' if ids is None else len(ids), n, 0 if ids is None else len(ids)))
        ids = db_ids(cur, 'knowledge_chunks')
        if ids is None:
            print('knowledge_chunks 표가 없습니다(기존 표라 이 도구가 만들지 않습니다).')
        else:
            new = [c for c in chunks if c['id'] not in ids]
            stale = stale_chunk_ids(cur, chunks, files)
            print('%-18s 현재 %d / jsonl %d / 새로 임베딩할 조각 %d / --prune-chunks 시 지울 조각 %d' % (
                'knowledge_chunks', len(ids), len(chunks), len(new), len(stale)))
        print('※ 새 표는 DELETE 후 INSERT 라 "지울"은 현재 행 전부입니다. 반영은 --apply.')
    finally:
        conn.rollback()
        conn.close()


# ------------------------------------------------------------------ 반영
def vector_literal(vec):
    return '[' + ','.join('%.8g' % float(x) for x in vec) + ']'


def verify_chunk_columns(cur):
    """knowledge_chunks 가 기대한 열을 갖고, 모르는 NOT NULL 열(기본값 없음)이 없는지 확인."""
    cur.execute("SELECT column_name, is_nullable, column_default FROM information_schema.columns "
                "WHERE table_schema = %s AND table_name = 'knowledge_chunks'", (SCHEMA,))
    cols = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    if not cols:
        raise SystemExit('knowledge_chunks 표가 없습니다.')
    lack = [c for c in CHUNK_COLS if c not in cols]
    extra = [c for c, (nul, dflt) in cols.items() if c not in CHUNK_COLS and nul == 'NO' and dflt is None]
    if lack or extra:
        raise SystemExit('knowledge_chunks 열이 가정과 다릅니다. 없는 열: %s / 값을 줄 수 없는 NOT NULL 열: %s' % (lack, extra))


def embed_new(new_chunks):
    """새 조각만 임베딩(rgh.embed_texts). 멈춰도 이어서 하도록 partial 파일을 쓴다. [(조각, 벡터)] 반환."""
    if not new_chunks:
        return []
    rgh = build.load_rgh()
    tag = hashlib.sha256('|'.join(c['id'] for c in new_chunks).encode()).hexdigest()[:8]
    partial = SCHEMA_DIR / ('embed_partial_%s.npy' % tag)
    texts = [rgh.embed_input(c) for c in new_chunks]
    vecs = rgh.embed_texts(rgh.get_client(), texts, 'RETRIEVAL_DOCUMENT', partial_path=partial)
    return list(zip(new_chunks, vecs)), partial


def apply(vals, prune):
    manifest = load_manifest()
    only = manifest['files']['selected']
    print('1/4 점검(check) 실행')
    results, _, _ = check.run_checks([p.rsplit('/', 1)[-1] for p in only])
    bad = [r for r in results if not r.ok]
    if bad:
        for r in bad:
            print('  실패: %d. %s' % (r.num, r.title))
            for e in r.errors[:3]:
                print('     - ' + e)
        raise SystemExit('점검에 실패해 반영하지 않습니다.')
    files = [p.rsplit('/', 1)[-1] for p in only]
    chunks = read_rows('knowledge_chunks')

    conn = connect(vals['DATABASE_URL'])
    partial = None
    try:
        cur = conn.cursor()
        verify_chunk_columns(cur)
        have = db_ids(cur, 'knowledge_chunks')
        new = [c for c in chunks if c['id'] not in have]
        print('2/4 새로 임베딩할 조각 %d개 (이미 있는 %d개는 건너뜀)' % (len(new), len(chunks) - len(new)))
        embedded, partial = (embed_new(new) if new else ([], None))

        print('3/4 한 트랜잭션으로 반영')
        cur.execute((SCHEMA_DIR / 'schema.sql').read_text(encoding='utf-8'))
        for t in reversed(NEW_TABLES):
            cur.execute('DELETE FROM %s' % qt(t))
        for t in NEW_TABLES:
            cols = spec.column_names(t)
            ctype = {c[0]: c[1] for c in spec.TABLES[t]['columns']}
            marks = ', '.join('%s::jsonb' % '%s' if ctype[c] == 'jsonb' else '%s' for c in cols)
            sql = 'INSERT INTO %s (%s) VALUES (%s)' % (qt(t), ', '.join('"%s"' % c for c in cols), marks)
            data = [tuple(json.dumps(r[c], ensure_ascii=False) if ctype[c] == 'jsonb' else r[c] for c in cols)
                    for r in read_rows(t)]
            if data:
                cur.executemany(sql, data)
            print('   %-18s %d행' % (t, len(data)))
        if embedded:
            sql = 'INSERT INTO %s (%s) VALUES (%s)' % (
                qt('knowledge_chunks'), ', '.join('"%s"' % c for c in CHUNK_COLS),
                ', '.join(['%s'] * len(spec.CHUNK_KEYS) + ['%s::vector']))
            cur.executemany(sql, [tuple(c[k] for k in spec.CHUNK_KEYS) + (vector_literal(v),) for c, v in embedded])
        print('   %-18s 새 조각 %d행' % ('knowledge_chunks', len(embedded)))
        if prune:
            stale = stale_chunk_ids(cur, chunks, files)
            if stale:
                cur.execute('DELETE FROM %s WHERE id = ANY(%%s)' % qt('knowledge_chunks'), (stale,))
            print('   --prune-chunks: 대상 파일의 오래된 조각 %d개 삭제' % len(stale))
        conn.commit()
        print('4/4 완료(COMMIT)')
    except BaseException as e:
        conn.rollback()
        print('실패 → ROLLBACK: %s: %s' % (type(e).__name__, scrub(str(e), vals)[:300]))
        raise SystemExit(1)
    finally:
        conn.close()
    if partial and partial.exists():
        partial.unlink()


def main():
    argv = sys.argv[1:]
    unknown = [a for a in argv if a not in ('--apply', '--prune-chunks')]
    if unknown or ('--prune-chunks' in argv and '--apply' not in argv):
        raise SystemExit('사용법: load.py [--apply [--prune-chunks]]  (옵션 없으면 미리보기)')
    if '--apply' in argv:
        vals = read_env(ENV_KEYS)
        apply(vals, '--prune-chunks' in argv)
    else:
        preview(read_env(('DATABASE_URL',)))


if __name__ == '__main__':
    main()
