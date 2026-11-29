"""DB스키마/tools/check.py — build.py 결과(data/*.jsonl, schema.sql, manifest.json)를 원본과 대조해 점검한다.

무엇을 하는 파일인가
- 아래 11개 점검을 모두 통과하면 종료 코드 0, 하나라도 실패하면 1. 결과는 DB스키마/점검결과.md 에 쓴다.
- 표준 라이브러리만 쓴다. DB·.env·AI API 에 접근하지 않는다. 원본은 `git show HEAD:경로` 로만 읽는다.
- load.py --apply 도 이 점검을 먼저 부른다(run_checks).

점검 기준
 1 manifest·파일 일치: manifest 의 기준 커밋 = 지금 HEAD, spec.py·schema.sql·각 jsonl 의 sha256 과 행 수 일치,
   jsonl 은 한 줄=객체 1개·json.dumps(ensure_ascii=False, sort_keys=True) 형태·id 순 정렬·끝 줄바꿈.
   (기준 커밋이 다르면 실패 → 다른 브랜치로 복사했다면 build.py 를 다시 실행)
 2 키·타입·CHECK: 각 행의 키 = spec.column_names, 값 타입 = spec 열 타입, NULL 은 허용 열만, spec 의 CHECK 식 만족.
 3 id·UNIQUE 중복 0: 표마다 id 중복, spec 의 UNIQUE 열 묶음 중복.
 4 외래 키: spec 의 fks 열 값(NULL 제외)이 부모 표 id 에 있음. 지침 표는 guideline 문서, research_facts 는 research 문서만.
 5 NFC: 모든 문자열(키 포함)이 NFC.
 6 raw_markdown: NFC(git show HEAD 원문)과 같고, content_sha256·line_count 가 맞음. 대상 문서 목록과 guide_docs 도 일치.
 7 line 줄에 내용: guide_items 는 text 첫 줄, guide_table_rows 는 비어 있지 않은 셀, research_facts 는 채워진 값·urls 가
   각 행의 line 줄(raw_markdown 기준)에 그대로 들어 있음.
 8 문서별 표 수: raw_markdown 을 여기서 따로 세어(코드 블록 밖, "|" 줄 + 정렬 줄) manifest 의 표 수와 비교.
   지침 문서는 guide_table_rows 의 표(+행 없는 표) 수 = 원문 표 수이고 표별 행 수가 같음.
   리서치 문서는 research_facts 로 간 표의 행 수가 원문 행 수와 같음. 리서치 표 중 변환 안 된 표는 정보로 보고한다.
 9 CSV: git 원본을 다시 읽어 행 수·열 수(14)·모든 셀 값이 research_sources 와 같음.
10 조각: git 원본으로 조각을 다시 만들어도 id 집합·개수가 knowledge_chunks.jsonl 과 같음.
11 두 번 빌드해도 바이트 같음: 임시 폴더에 build 를 두 번 돌려 서로, 그리고 현재 DB스키마/ 파일과 바이트까지 같음.
 + warnings(오류 아님): build 가 남긴 것. --file 로 일부만 처리하므로 spec.EXPECTED 는 비교하지 않는다.

실행 (저장소 루트에서)
    python DB스키마/tools/check.py --file "king_sns조사.md" [--file …]   # build.py 와 같은 --file 을 준다. 옵션이 없으면 사용법만 보인다.
"""
import csv
import hashlib
import io
import json
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
import spec  # noqa: E402

SCHEMA_DIR = build.SCHEMA_DIR
DATA = SCHEMA_DIR / 'data'
NAMES = list(spec.LOAD_ORDER) + ['knowledge_chunks']


def nfc(s):
    return unicodedata.normalize('NFC', s)


def read_jsonl(name):
    p = DATA / (name + '.jsonl')
    return [json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l]


def walk_strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, list):
        for x in o:
            yield from walk_strings(x)
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from walk_strings(v)


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Result:
    def __init__(self, num, title):
        self.num, self.title, self.errors, self.info = num, title, [], []

    def err(self, msg):
        self.errors.append(msg)

    @property
    def ok(self):
        return not self.errors


def short(errs, n=8):
    return errs[:n] + (['… 외 %d건' % (len(errs) - n)] if len(errs) > n else [])


# ------------------------------------------------------------------ 점검 1~11
def c1(ctx):
    r = Result(1, 'manifest와 파일 일치')
    m = ctx['manifest']
    want = build.resolve_only(ctx['tree'], ctx['only'])
    if m['files'].get('selected') != want:
        r.err('--file 로 지정한 파일 %s ≠ manifest 의 대상 %s (build.py 를 같은 --file 로 다시 실행)' % (want, m['files'].get('selected')))
    if m['base_commit'] != ctx['head']:
        r.err('manifest 기준 커밋 %s ≠ 현재 HEAD %s (build.py 를 다시 실행)' % (m['base_commit'][:7], ctx['head'][:7]))
    if m['spec_sha256'] != sha((HERE / 'spec.py').read_bytes()):
        r.err('spec.py 가 build 이후 바뀜')
    schema = (SCHEMA_DIR / 'schema.sql').read_bytes()
    if sha(schema) != m['sha256'].get('schema.sql'):
        r.err('schema.sql sha256 불일치')
    if schema != spec.schema_sql().encode('utf-8'):
        r.err('schema.sql ≠ spec.schema_sql()')
    found = sorted(p.name for p in DATA.glob('*.jsonl'))
    if found != sorted(n + '.jsonl' for n in NAMES):
        r.err('data/ 의 jsonl 파일 목록이 표 목록과 다름: %s' % found)
    for n in NAMES:
        b = (DATA / (n + '.jsonl')).read_bytes()
        if sha(b) != m['sha256'].get(n + '.jsonl'):
            r.err('%s.jsonl sha256 불일치' % n)
        lines = b.decode('utf-8').split('\n')
        if lines and lines[-1] == '':
            lines.pop()
        elif b:
            r.err('%s.jsonl 끝에 줄바꿈 없음' % n)
        if len(lines) != m['rows'].get(n):
            r.err('%s 행 수 %d ≠ manifest %s' % (n, len(lines), m['rows'].get(n)))
        ids = []
        for i, l in enumerate(lines, 1):
            o = json.loads(l)
            if l != json.dumps(o, ensure_ascii=False, sort_keys=True):
                r.err('%s.jsonl %d번째 줄이 표준 형식이 아님' % (n, i))
                break
            ids.append(o['id'])
        if ids != sorted(ids):
            r.err('%s.jsonl 이 id 순이 아님' % n)
    return r


def type_ok(typ, v):
    if typ == 'text':
        return isinstance(v, str)
    if typ == 'int':
        return isinstance(v, int) and not isinstance(v, bool)
    if typ == 'boolean':
        return isinstance(v, bool)
    if typ == 'text[]':
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    if typ == 'jsonb':
        return isinstance(v, dict)
    return False


def check_expr_ok(expr, row):
    """spec 의 CHECK 식(IN / IS NULL OR … IN)을 직접 평가. 모르는 모양이면 None."""
    m = re.fullmatch(r"(\w+) IN \((.*)\)", expr)
    if m:
        return row[m.group(1)] in re.findall(r"'([^']*)'", m.group(2))
    m = re.fullmatch(r"(\w+) IS NULL OR (\w+) IN \((.*)\)", expr)
    if m:
        return row[m.group(1)] is None or row[m.group(2)] in re.findall(r"'([^']*)'", m.group(3))
    return None


def c2(ctx):
    r = Result(2, '키·타입·CHECK가 spec과 일치')
    errs = []
    for n in spec.LOAD_ORDER:
        cols = spec.TABLES[n]['columns']
        names = [c[0] for c in cols]
        for row in ctx['rows'][n]:
            if sorted(row) != sorted(names):
                errs.append('%s %s: 키가 spec 과 다름 %s' % (n, row.get('id'), sorted(set(row) ^ set(names))))
                continue
            for col, typ, nullable, _ in cols:
                v = row[col]
                if v is None:
                    if not nullable:
                        errs.append('%s %s.%s: NULL 불가인데 NULL' % (n, row['id'], col))
                elif not type_ok(typ, v):
                    errs.append('%s %s.%s: 타입 %s 아님' % (n, row['id'], col, typ))
            for expr in spec.TABLES[n]['checks']:
                ok = check_expr_ok(expr, row)
                if ok is None:
                    errs.append('%s: 평가할 수 없는 CHECK 식 %s' % (n, expr))
                    break
                if not ok:
                    errs.append('%s %s: CHECK 위반 %s' % (n, row['id'], expr))
    for row in ctx['rows']['knowledge_chunks']:
        if sorted(row) != sorted(spec.CHUNK_KEYS):
            errs.append('knowledge_chunks %s: 키가 CHUNK_KEYS 와 다름' % row.get('id'))
            break
        if not (isinstance(row['seq'], int) and all(isinstance(row[k], str) for k in ('id', 'source', 'file', 'heading', 'text'))):
            errs.append('knowledge_chunks %s: 타입 오류' % row['id'])
    for e in short(errs):
        r.err(e)
    return r


def c3(ctx):
    r = Result(3, 'id·UNIQUE 중복 0')
    for n in NAMES:
        ids = [x['id'] for x in ctx['rows'][n]]
        if len(ids) != len(set(ids)):
            r.err('%s: id 중복 %d건' % (n, len(ids) - len(set(ids))))
    for n in spec.LOAD_ORDER:
        for cols in spec.TABLES[n]['unique']:
            keys = [tuple(x[c] for c in cols) for x in ctx['rows'][n]]
            if len(keys) != len(set(keys)):
                r.err('%s: UNIQUE%s 중복 %d건' % (n, cols, len(keys) - len(set(keys))))
    return r


def c4(ctx):
    r = Result(4, '외래 키 연결')
    errs = []
    docs = {d['id']: d for d in ctx['rows']['guide_docs']}
    for n in spec.LOAD_ORDER:
        for col, parent, _ in spec.TABLES[n]['fks']:
            pids = {x['id'] for x in ctx['rows'][parent]}
            for row in ctx['rows'][n]:
                v = row[col]
                if v is not None and v not in pids:
                    errs.append('%s %s.%s=%s 가 %s 에 없음' % (n, row['id'], col, v, parent))
    for n, want in (('guide_items', 'guideline'), ('guide_table_rows', 'guideline'), ('research_facts', 'research')):
        for row in ctx['rows'][n]:
            d = docs.get(row['doc_id'])
            if d and d['collection'] != want:
                errs.append('%s %s: doc_id 가 %s 문서가 아님' % (n, row['id'], want))
    for e in short(errs):
        r.err(e)
    return r


def c5(ctx):
    r = Result(5, 'NFC')
    for n in NAMES:
        bad = sum(1 for row in ctx['rows'][n] for s in walk_strings(row) if s != nfc(s))
        if bad:
            r.err('%s: NFC 아닌 문자열 %d개' % (n, bad))
    return r


def c6(ctx):
    r = Result(6, 'raw_markdown = git show HEAD 원문')
    sel = build.select_files(ctx['tree'], ctx['only'])
    docs = {d['repo_path']: d for d in ctx['rows']['guide_docs']}
    if sorted(docs) != sel['docs']:
        r.err('guide_docs 의 문서 목록이 대상 파일 목록과 다름 (차이 %d개)' % len(set(docs) ^ set(sel['docs'])))
    errs = []
    for p in sel['docs']:
        d = docs.get(p)
        if not d:
            continue
        text = nfc(build.read_blob(ctx['tree'][p]).decode('utf-8'))
        if d['raw_markdown'] != text:
            errs.append('%s: raw_markdown 이 원문과 다름' % p)
        if d['content_sha256'] != sha(d['raw_markdown'].encode('utf-8')):
            errs.append('%s: content_sha256 불일치' % p)
        if d['line_count'] != len(build.split_lines(text)):
            errs.append('%s: line_count 불일치' % p)
    for e in short(errs):
        r.err(e)
    return r


def raw_lines(text):
    ls = text.split('\n')
    if ls and ls[-1] == '':
        ls.pop()
    return [l.rstrip('\r') for l in ls]


def c7(ctx):
    r = Result(7, '각 행의 line 줄에 내용이 있음')
    errs = []
    lines = {d['id']: raw_lines(d['raw_markdown']) for d in ctx['rows']['guide_docs']}

    def line_of(row):
        ls = lines.get(row['doc_id'])
        if ls is None or not (1 <= row['line'] <= len(ls)):
            errs.append('%s: line %s 범위 밖' % (row['id'], row['line']))
            return None
        return ls[row['line'] - 1]

    for row in ctx['rows']['guide_items']:
        ln = line_of(row)
        if ln is not None and ln.strip() != row['text'].split('\n')[0]:
            errs.append('guide_items %s: %d줄이 text 첫 줄과 다름' % (row['id'], row['line']))
    for row in ctx['rows']['guide_table_rows']:
        ln = line_of(row)
        if ln is not None:
            for k, v in row['cells'].items():
                if v and v not in ln:
                    errs.append('guide_table_rows %s: %d줄에 셀 "%s" 없음' % (row['id'], row['line'], v[:20]))
                    break
    for row in ctx['rows']['research_facts']:
        ln = line_of(row)
        if ln is not None:
            vals = [row[k] for k in ('fact_key', 'title', 'content', 'value', 'label', 'source_raw') if row[k]] + row['urls']
            miss = [v for v in vals if v not in ln]
            if miss:
                errs.append('research_facts %s: %d줄에 "%s" 없음' % (row['id'], row['line'], miss[0][:20]))
    for e in short(errs):
        r.err(e)
    return r


def count_tables(text):
    """원문에서 표를 따로 센다: [(데이터 행 수)…] (코드 블록 밖, "|" 줄 다음이 정렬 줄)."""
    lines, out, fence, i = raw_lines(text), [], None, 0
    inside = []
    for ln in lines:
        m = spec.FENCE.match(ln)
        if fence is None:
            inside.append(bool(m))
            fence = m.group(1) if m else None
        else:
            inside.append(True)
            if m and m.group(1) == fence:
                fence = None
    while i < len(lines):
        if (not inside[i] and lines[i].lstrip().startswith('|') and i + 1 < len(lines) and not inside[i + 1]
                and spec.ALIGN_ROW.match(lines[i + 1])):
            j = i + 2
            while j < len(lines) and not inside[j] and lines[j].lstrip().startswith('|'):
                j += 1
            out.append(j - (i + 2))
            i = j
        else:
            i += 1
    return out


def c8(ctx):
    r = Result(8, '문서별 원문 표 수 = 변환된 표 수')
    errs = []
    trs, facts = {}, {}
    for row in ctx['rows']['guide_table_rows']:
        trs.setdefault(row['doc_id'], {}).setdefault(row['table_seq'], 0)
        trs[row['doc_id']][row['table_seq']] += 1
    for row in ctx['rows']['research_facts']:
        facts.setdefault(row['doc_id'], {}).setdefault(row['table_seq'], 0)
        facts[row['doc_id']][row['table_seq']] += 1
    total = conv = 0
    for d in ctx['rows']['guide_docs']:
        p, rows = d['repo_path'], count_tables(d['raw_markdown'])
        info = ctx['manifest']['docs'].get(p)
        if info is None or info['tables'] != len(rows):
            errs.append('%s: 원문 표 %d개 ≠ manifest %s' % (p, len(rows), info and info['tables']))
            continue
        total += len(rows)
        if d['collection'] == 'guideline':
            got = trs.get(d['id'], {})
            empty = set(info['empty_tables'])
            if set(got) | empty != set(range(len(rows))):
                errs.append('%s: 변환된 표 번호가 원문 표와 다름' % p)
            for s, n in got.items():
                if s < len(rows) and rows[s] != n:
                    errs.append('%s: 표 %d 행 수 원문 %d ≠ 변환 %d' % (p, s, rows[s], n))
            conv += len(rows)
        else:
            got = facts.get(d['id'], {})
            if set(got) - set(info['fact_tables']) or any(s >= len(rows) for s in got):
                errs.append('%s: research_facts 표 번호가 manifest 와 다름' % p)
            for s, n in got.items():
                if s < len(rows) and rows[s] != n:
                    errs.append('%s: 표 %d 행 수 원문 %d ≠ 변환 %d' % (p, s, rows[s], n))
            conv += len(info['fact_tables'])
    r.info.append('원문 표 %d개 중 행 표로 변환된 표 %d개' % (total, conv))
    if total != conv:
        r.info.append('변환 안 된 %d개는 리서치 표 헤더가 spec.RESEARCH_TABLES 와 달라서 제외(원문은 raw_markdown·조각에 있음)' % (total - conv))
    for e in short(errs):
        r.err(e)
    return r


def c9(ctx):
    r = Result(9, 'CSV 행·열 수')
    p = spec.SOURCE_CSV
    if p not in ctx['tree'] or not build.select_files(ctx['tree'], ctx['only'])['csv']:
        r.info.append('이번 범위에서 CSV 를 뺌 → research_sources 0행이어야 하고 research_facts.source_id 는 모두 NULL')
        if ctx['rows']['research_sources']:
            r.err('CSV 를 뺐는데 research_sources 에 행이 있음')
        if any(f['source_id'] is not None for f in ctx['rows']['research_facts']):
            r.err('CSV 를 뺐는데 source_id 가 NULL 이 아닌 행이 있음')
        return r
    text = build.read_blob(ctx['tree'][p]).decode('utf-8-sig')
    rows = [x for x in csv.reader(io.StringIO(text, newline='')) if x]
    got = ctx['rows']['research_sources']
    if len(rows) - 1 != len(got):
        r.err('CSV 데이터 행 %d ≠ research_sources %d' % (len(rows) - 1, len(got)))
    bad_cols = [i for i, x in enumerate(rows, 1) if len(x) != len(spec.CSV_COLUMNS)]
    if bad_cols:
        r.err('열 수가 %d 가 아닌 행: %s' % (len(spec.CSV_COLUMNS), bad_cols[:5]))
    by_id = {x['id']: x for x in got}
    diff = 0
    for x in rows[1:]:
        g = by_id.get(x[0])
        if not g or any(g[col] != nfc(v) for (_, col), v in zip(spec.CSV_COLUMNS, x)):
            diff += 1
    if diff:
        r.err('원본과 값이 다른 행 %d개' % diff)
    return r


def c10(ctx):
    r = Result(10, '조각을 다시 만들어도 id 집합 같음')
    rgh = build.load_rgh()
    sel = build.select_files(ctx['tree'], ctx['only'])
    ids, n = set(), 0
    for p in sel['chunk_files']:
        for c in build.make_chunks(p, build.read_blob(ctx['tree'][p]).decode('utf-8'), rgh):
            ids.add(c['id'])
            n += 1
    have = {x['id'] for x in ctx['rows']['knowledge_chunks']}
    if ids != have or n != len(ctx['rows']['knowledge_chunks']):
        r.err('조각 id 집합 불일치: 다시 만든 %d개(고유 %d) / 파일 %d개 / 차이 %d개' % (
            n, len(ids), len(ctx['rows']['knowledge_chunks']), len(ids ^ have)))
    return r


def c11(ctx):
    r = Result(11, '두 번 빌드해도 바이트 같음')
    files = ['schema.sql', 'manifest.json'] + ['data/%s.jsonl' % n for n in NAMES]
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        build.build(ctx['only'], t1)
        build.build(ctx['only'], t2)
        for f in files:
            a, b, cur = (Path(t1) / f).read_bytes(), (Path(t2) / f).read_bytes(), (SCHEMA_DIR / f).read_bytes()
            if a != b:
                r.err('%s: 두 번 빌드한 결과가 다름' % f)
            elif a != cur:
                r.err('%s: 지금 파일과 새로 빌드한 결과가 다름' % f)
    return r


# ------------------------------------------------------------------ warnings
def expected_warnings(ctx):
    """--file 로 일부 파일만 처리하므로 spec.EXPECTED(전체 파일 수·chunks·csv_rows)는 비교하지 않는다."""
    return []


def load_ctx(only):
    return {'only': only, 'head': build.head_sha(), 'tree': build.list_tree(),
            'manifest': json.loads((SCHEMA_DIR / 'manifest.json').read_text(encoding='utf-8')),
            'rows': {n: read_jsonl(n) for n in NAMES}}


def run_checks(only):
    """점검 1~11 실행. (결과 목록, warnings 목록, manifest) 반환."""
    ctx = load_ctx(only)
    results = []
    for f in (c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11):
        try:
            results.append(f(ctx))
        except Exception as e:  # 점검 자체가 깨져도 실패로 기록
            r = Result(int(f.__name__[1:]), f.__name__)
            r.err('점검 중 예외: %r' % e)
            results.append(r)
    return results, ctx['manifest']['warnings'] + expected_warnings(ctx), ctx['manifest']


def write_report(results, warnings, manifest):
    m = manifest
    L = ['# DB스키마 점검결과', '',
         '- 기준 커밋: `%s`' % m['base_commit'],
         '- 범위: 변환 폴더 %s / 조각 폴더 %s' % (', '.join(m['scope']['collections']), ', '.join(m['scope']['chunk_dirs'])),
         '- 대상 md %d개, 제외 md %d개(%s), CSV %s, 조각 대상 파일 %d개' % (
             m['files']['docs'], len(m['files']['skipped']), ', '.join(m['files']['skipped']) or '-',
             m['files']['csv'] or '-', m['files']['chunk_files']),
         '', '## 표별 행 수', '', '| 표 | 행 수 |', '|---|---|']
    L += ['| %s | %d |' % (n, c) for n, c in m['rows'].items()]
    L += ['', '## 점검 결과 (1~11)', '', '| # | 점검 | 결과 |', '|---|---|---|']
    L += ['| %d | %s | %s |' % (r.num, r.title, '통과' if r.ok else '**실패**') for r in results]
    for r in results:
        if r.errors or r.info:
            L += ['', '### %d. %s' % (r.num, r.title)] + ['- 오류: ' + e for e in r.errors] + ['- ' + i for i in r.info]
    L += ['', '## warnings (오류 아님, 사람이 판단) — %d건' % len(warnings), ''] + ['- ' + w for w in warnings]
    if not warnings:
        L.append('- 없음')
    (SCHEMA_DIR / '점검결과.md').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')


def main():
    only = build.parse_files_arg(sys.argv[1:])
    if not only:
        print(build.USAGE.replace('build.py', 'check.py'))
        sys.exit(2)
    results, warnings, manifest = run_checks(only)
    write_report(results, warnings, manifest)
    for r in results:
        print('%2d %s %s' % (r.num, '통과' if r.ok else '실패', r.title))
        for e in r.errors[:5]:
            print('     - ' + e)
    print('warnings %d건 → 점검결과.md' % len(warnings))
    sys.exit(0 if all(r.ok for r in results) else 1)


if __name__ == '__main__':
    main()
