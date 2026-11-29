"""DB스키마/tools/build.py — md·csv 를 "표 정의 + 표별 JSONL 데이터"로 바꾸는 변환기.

무엇을 하는 파일인가
- git HEAD 에 올라간 원본(spec.COLLECTIONS, spec.CHUNK_DIRS 의 .md 와 spec.SOURCE_CSV)을 읽어
  규칙만으로 변환한다. AI 요약·분류는 하지 않는다. 작업 폴더 파일이 아니라 `git show HEAD:경로` 를 읽는다.
- 원본 파일은 읽기만 한다. DB·.env·AI API 에 접근하지 않는다. 표준 라이브러리만 쓴다.

입력
- 저장소(= DB스키마 폴더의 부모)의 git HEAD. 대상 폴더에 커밋 안 된 변경이 있으면 멈춘다.
- 문서 조각은 「대사투!페스티벌 데모 시안/데모_v06/ai_v06/docs/rgh.py」의 chunk_text 를 import 해 쓴다.

출력 (DB스키마/ 아래)
- schema.sql                spec.schema_sql() 결과
- data/<표이름>.jsonl       guide_docs, research_sources, guide_items, guide_table_rows, research_facts
- data/knowledge_chunks.jsonl
- manifest.json             기준 커밋 SHA, 파일·행 수, 파일별 sha256, 문서별 표 수, warnings
  JSONL: UTF-8, 줄바꿈 \\n, 한 줄에 객체 1개, json.dumps(ensure_ascii=False, sort_keys=True), id 순 정렬.
  시각·임의값을 넣지 않으므로 같은 입력이면 바이트까지 같다.

실행 (저장소 루트에서)
    python DB스키마/tools/build.py --file "king_sns조사.md" [--file "다음.md" …] [--sample]
    # --file 이 없으면 아무것도 처리하지 않고 사용법만 보인다. 결과는 지정한 파일 전체로 새로 만든다(누적하려면 앞 파일도 같이 지정).
    # --sample: 표별 샘플 3줄(160자까지)도 출력

판단 메모 (규칙이 한 가지로 정해지지 않아 이 파일이 고른 해석 — 점검결과·보고에 사람이 볼 것으로 올린다)
- 표 셀이 빈 칸이면 NULL 이 아니라 빈 문자열 ''로 둔다(원문 그대로). CSV 도 같다.
- 항목(guide_items)에서 빈 줄 뒤에 나오는 일반 글 줄은 "앞 항목이 없는 줄"로 보고 depth 0 새 항목으로 만든다.
- 항목 text 는 목록 기호를 포함한 줄 원문(앞뒤 공백만 제거)이다. 이어지는 줄도 앞뒤 공백 제거 후 \\n 으로 붙인다.
- labels 는 text 안의 LABEL 을 모두 찾아 각각의 첫 묶음(예: 확인)을 나온 순서대로 담는다.
- 문서 조각의 source 는 저장소 기준 폴더 경로 전체(세부지침안/ 은 뺌). rgh.source_label 은 '위폴더/아래폴더' 두 단계만 쓰므로
  3단계 이상 깊은 폴더는 다를 수 있다 → 세부지침안을 넣는 2차에서 sync_knowledge_from_repo.py 와 맞는지 확인할 것.
- 문서 조각은 .md 와 SOURCE_CSV 모두 만든다. CSV 는 rgh 처럼 BOM 을 지우지 않고 utf-8 로 읽는다.
- author 는 파일 이름이 영문 이름 + "_" 로 시작할 때만 채운다(한글로 시작하는 파일은 NULL + warning).
"""
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402

SCHEMA_DIR = HERE.parent                 # .../DB스키마
ROOT = SCHEMA_DIR.parent                 # 저장소 루트
RGH_PATH = ROOT / '대사투!페스티벌 데모 시안/데모_v06/ai_v06/docs/rgh.py'
HR = re.compile(r'^\s*([-*_])(\s*\1){2,}\s*$')          # 가로줄
DASH_ROW = re.compile(r'^\s{0,3}-{3,}\s*$')              # setext 후보가 되는 "---" 줄
PART_DIR = re.compile(r'^([A-Z])파트v(\d+)$')
STRUCK = re.compile(r'~~(?:(?!~~).)+~~', re.S)


def nfc(s):
    return unicodedata.normalize('NFC', s)


def deep_nfc(o):
    """문자열을 모두 NFC 로 (dict 키 포함)."""
    if isinstance(o, str):
        return nfc(o)
    if isinstance(o, list):
        return [deep_nfc(x) for x in o]
    if isinstance(o, dict):
        return {nfc(k): deep_nfc(v) for k, v in o.items()}
    return o


# ------------------------------------------------------------------ git
def git(*args):
    """저장소 루트에서 git 실행, 표준출력 바이트."""
    return subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, check=True).stdout


def head_sha():
    return git('rev-parse', 'HEAD').decode().strip()


def source_dirs():
    return sorted(set(spec.COLLECTIONS) | set(spec.CHUNK_DIRS))


def dirty_sources():
    """대상 폴더에 커밋 안 된 변경(수정·삭제·untracked)이 있으면 그 줄들."""
    out = git('status', '--porcelain', '--', *source_dirs()).decode('utf-8', 'replace')
    return [l for l in out.splitlines() if l.strip()]


def list_tree():
    """HEAD 의 모든 파일 {NFC 경로: git 에 저장된 경로}."""
    raw = git('ls-tree', '-r', '-z', '--name-only', 'HEAD').decode('utf-8').split('\0')
    return {nfc(p): p for p in raw if p}


def read_blob(stored_path):
    return git('show', 'HEAD:' + stored_path)


def is_skipped(path):
    name = path.rsplit('/', 1)[-1]
    return any(k in name for k in spec.SKIP_NAME) or any(k in path for k in spec.SKIP_PATH)


def in_dirs(path, dirs):
    return any(path.startswith(d + '/') for d in dirs)


def resolve_only(tree, names):
    """--file 로 받은 이름(파일 이름 또는 저장소 기준 경로)을 대상 md 경로로 바꾼다. 못 찾거나 둘 이상이면 멈춘다."""
    cand = sorted(p for p in tree if p.endswith('.md') and in_dirs(p, spec.COLLECTIONS) and not is_skipped(p))
    out = []
    for n in names:
        n = nfc(n)
        hit = [p for p in cand if p == n or p.rsplit('/', 1)[-1] == n]
        if len(hit) != 1:
            raise SystemExit('--file "%s": 대상 파일 %d개가 잡혔습니다(1개여야 함). 후보: %s' % (
                n, len(hit), ', '.join(p.rsplit('/', 1)[-1] for p in cand) if not hit else hit))
        if hit[0] not in out:
            out.append(hit[0])
    return sorted(out)


def select_files(tree, only):
    """대상·제외 파일 분류. only = --file 로 지정한 파일 이름 목록(필수).
    {'docs','chunk_md','skipped','csv','chunk_files'}. 지정한 파일만 대상이고, 자료원본목록 CSV 는 넣지 않는다."""
    sel = resolve_only(tree, only)
    return {'docs': sel, 'chunk_md': [p for p in sel if in_dirs(p, spec.CHUNK_DIRS)],
            'skipped': [], 'csv': None, 'chunk_files': [p for p in sel if in_dirs(p, spec.CHUNK_DIRS)]}


def check_part_versions(tree):
    """같은 파트 글자의 버전 폴더가 2개 이상이면 멈춘다(세부지침안 대상일 때만)."""
    if '세부지침안' not in spec.COLLECTIONS:
        return
    found = {}
    for p in tree:
        parts = p.split('/')
        if parts[0] == '세부지침안' and len(parts) > 2:
            m = PART_DIR.match(parts[1])
            if m:
                found.setdefault(m.group(1), set()).add(parts[1])
    multi = {k: sorted(v) for k, v in found.items() if len(v) > 1}
    if multi:
        raise SystemExit('같은 파트의 버전 폴더가 2개 이상입니다. 어느 것을 쓸지 정해 주세요: %s' % multi)


# ------------------------------------------------------------------ md 해석 (문자열만 받는 순수 함수)
def split_lines(text):
    """원문 → 줄 목록. 줄 끝 \\r 과 첫 줄 BOM 은 해석용으로만 뗀다(raw_markdown 은 그대로)."""
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    lines = [l.rstrip('\r') for l in lines]
    if lines:
        lines[0] = lines[0].lstrip('﻿')
    return lines


def fence_mask(lines):
    """코드 블록(FENCE 로 열고 닫는 구간, 펜스 줄 포함)이면 True."""
    mask, marker = [], None
    for ln in lines:
        m = spec.FENCE.match(ln)
        if marker is None:
            mask.append(bool(m))
            if m:
                marker = m.group(1)
        else:
            mask.append(True)
            if m and m.group(1) == marker:
                marker = None
    return mask


def headings(lines, mask):
    """[(줄번호, 수준, 제목글자)] — 코드 블록 밖의 HEADING 만."""
    out = []
    for i, ln in enumerate(lines):
        if not mask[i]:
            m = spec.HEADING.match(ln)
            if m:
                out.append((i + 1, len(m.group(1)), m.group(2).strip()))
    return out


def core_kind(heading_text):
    """"## " 제목 → section_kind 또는 None. 번호를 떼고 공백을 모두 지운 글자가 SECTION_KINDS 로 시작하면 그 장."""
    t = re.sub(r'\s+', '', spec.HEADING_NUMBER.sub('', heading_text, count=1))
    for key, kind in spec.SECTION_KINDS:
        if t.startswith(key):
            return kind
    return None


def is_pipe(line):
    return line.lstrip().startswith('|')


def split_cells(line):
    """표 한 줄 → 셀 목록. \\| 와 `백틱 안` 의 | 에서는 나누지 않는다. 앞뒤 빈 셀은 버리고 셀은 앞뒤 공백만 지운다."""
    s = line.strip()
    cells, cur, in_code, i = [], [], False, 0
    while i < len(s):
        ch = s[i]
        if ch == '\\' and i + 1 < len(s) and s[i + 1] == '|':
            cur.append('\\|')
            i += 2
            continue
        if ch == '`':
            in_code = not in_code
        if ch == '|' and not in_code:
            cells.append(''.join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append(''.join(cur))
    if cells and cells[0] == '':
        cells = cells[1:]
    if cells and cells[-1] == '':
        cells = cells[:-1]
    return [c.strip() for c in cells]


def find_tables(lines, mask):
    """표 목록. 각 표: seq, header_line, header, rows[(줄번호, 셀목록)]. 코드 블록 안은 제외."""
    tables, i, n = [], 0, len(lines)
    while i < n:
        if (not mask[i] and is_pipe(lines[i]) and i + 1 < n and not mask[i + 1]
                and spec.ALIGN_ROW.match(lines[i + 1])):
            rows, j = [], i + 2
            while j < n and not mask[j] and is_pipe(lines[j]):
                rows.append((j + 1, split_cells(lines[j])))
                j += 1
            tables.append({'seq': len(tables), 'header_line': i + 1, 'header': split_cells(lines[i]), 'rows': rows})
            i = j
        else:
            i += 1
    return tables


def map_cells(header, cells):
    """헤더→셀 dict. 헤더가 겹치면 '이름#2', 남는 셀은 _extra_1…. (모자란 셀은 있는 만큼만)"""
    names, seen = [], {}
    for h in header:
        seen[h] = seen.get(h, 0) + 1
        names.append(h if seen[h] == 1 else '%s#%d' % (h, seen[h]))
    d = dict(zip(names, cells))
    for j, v in enumerate(cells[len(names):], 1):
        d['_extra_%d' % j] = v
    return d


def setext_suspects(lines, mask):
    """"---" 바로 윗줄이 일반 글이면 그 "---" 줄 번호(setext 제목 의심)."""
    out = []
    for i, ln in enumerate(lines):
        if i == 0 or mask[i] or not DASH_ROW.match(ln):
            continue
        prev = lines[i - 1]
        if mask[i - 1] or not prev.strip():
            continue
        if (spec.HEADING.match(prev) or is_pipe(prev) or prev.lstrip().startswith('>')
                or spec.LIST_ITEM.match(prev) or HR.match(prev)):
            continue
        out.append(i + 1)
    return out


def parse_meta(lines, mask):
    """첫 "## " 전의 첫 ">" 줄을 " · "로 나눈 키:값. 못 나눈 조각(또는 겹치는 키)은 _raw 배열."""
    for i, ln in enumerate(lines):
        if mask[i]:
            continue
        m = spec.HEADING.match(ln)
        if m and len(m.group(1)) == 2:
            break
        if ln.lstrip().startswith('>'):
            meta, raw = {}, []
            for piece in [p.strip() for p in ln.lstrip()[1:].split(' · ')]:
                if not piece:
                    continue
                if ':' in piece:
                    k, v = [x.strip() for x in piece.split(':', 1)]
                    if k and k not in meta:
                        meta[k] = v
                        continue
                raw.append(piece)
            if raw:
                meta['_raw'] = raw
            return meta
    return {}


def extract_items(lines, mask, start, end):
    """줄 start..end-1(1부터)에서 항목 목록 [{sub_heading, depth, text, line}]. 코드 블록 안은 건너뛴다."""
    items, sub, cur = [], None, None
    for ln in range(start, end):
        line = lines[ln - 1]
        if mask[ln - 1] or not line.strip():
            cur = None
            continue
        hm = spec.HEADING.match(line)
        if hm:
            if len(hm.group(1)) == 3:
                sub = hm.group(2).strip()
            cur = None
            continue
        if is_pipe(line) or line.lstrip().startswith('>') or HR.match(line):
            cur = None
            continue
        lm = spec.LIST_ITEM.match(line)
        if lm:
            ws = lm.group(1)
            depth = ws.count('\t') + len(ws.replace('\t', '')) // 2
            cur = {'sub_heading': sub, 'depth': depth, 'text': line.strip(), 'line': ln}
            items.append(cur)
        elif cur is not None:
            cur['text'] += '\n' + line.strip()
        else:
            cur = {'sub_heading': sub, 'depth': 0, 'text': line.strip(), 'line': ln}
            items.append(cur)
    return items


def is_struck(text):
    """항목 전체가 ~~ ~~ 하나로 감싸져 있나(목록 기호는 제외하고 본다)."""
    m = spec.LIST_ITEM.match(text)
    body = text[m.end():] if m else text
    return bool(STRUCK.fullmatch(body))


def parse_doc(path, raw_text, collection, source_ids=frozenset()):
    """문서 1개를 행들로. raw_text 는 git 원문(디코드만 한 것).
    반환: {'doc','items','trows','facts','warnings','info'} — 행은 아직 NFC 처리 전."""
    text = nfc(raw_text)
    warnings = []
    if text != raw_text:
        warnings.append('%s: 원문이 NFC 가 아니어서 NFC 로 바꿔 저장함' % path)
    lines = split_lines(text)
    mask = fence_mask(lines)
    heads = headings(lines, mask)
    tables = find_tables(lines, mask)
    name = path.rsplit('/', 1)[-1]
    parts = path.split('/')
    doc_id = spec.make_id('doc', path)

    part = parts[1] if collection == 'guideline' and len(parts) > 2 else None
    pm = re.match(r'^([A-Z])파트', part) if part else None
    vm = re.search(r'(v\d+)$', part) if part else None
    author = None
    if collection == 'research':
        am = re.match(r'^([A-Za-z][A-Za-z0-9]*)_', name)
        author = am.group(1) if am else None
        if not am:
            warnings.append('%s:1: 파일 이름이 "이름_"으로 시작하지 않아 author 를 비움' % path)
    title = next((h[2] for h in heads if h[1] == 1), None)
    if title is None:
        warnings.append('%s:1: "# " 제목이 없어 title 을 비움' % path)
    doc = {'id': doc_id, 'repo_path': path, 'collection': collection, 'part': part,
           'part_letter': pm.group(1) if pm else None, 'part_version': vm.group(1) if vm else None,
           'author': author, 'file_name': name, 'title': title, 'meta': parse_meta(lines, mask),
           'raw_markdown': text, 'content_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
           'line_count': len(lines)}

    for ln in setext_suspects(lines, mask):
        warnings.append('%s:%d: setext 제목 의심("---" 바로 윗줄이 일반 글)' % (path, ln))
    for t in tables:
        n = len(t['header'])
        for ln, cells in t['rows']:
            if len(cells) != n:
                warnings.append('%s:%d: 표 셀 수 %d ≠ 헤더 %d' % (path, ln, len(cells), n))

    items, trows, facts = [], [], []
    info = {'tables': len(tables), 'empty_tables': [t['seq'] for t in tables if not t['rows']], 'fact_tables': []}
    h2 = [h for h in heads if h[1] == 2]

    def prev_heading(line_no, levels):
        c = [h for h in heads if h[0] < line_no and h[1] in levels]
        return c[-1][2] if c else None

    if collection == 'guideline':
        seq, core_found = 0, False
        for k, (hl, lv, ht) in enumerate(h2):
            kind = core_kind(ht)
            if not kind:
                continue
            core_found = True
            nxt = [h[0] for h in heads if h[0] > hl and h[1] <= 2]
            got = extract_items(lines, mask, hl + 1, nxt[0] if nxt else len(lines) + 1)
            if not got:
                warnings.append('%s:%d: 핵심 장 항목 0개(%s)' % (path, hl, ht))
            for it in got:
                items.append({'id': spec.make_id('item', doc_id, seq), 'doc_id': doc_id, 'section_kind': kind,
                              'section_heading': ht, 'sub_heading': it['sub_heading'], 'seq': seq,
                              'depth': it['depth'], 'text': it['text'], 'is_struck': is_struck(it['text']),
                              'labels': [m.group(1) for m in spec.LABEL.finditer(it['text'])], 'line': it['line']})
                seq += 1
        if not core_found:
            warnings.append('%s:1: 핵심 장이 없는 지침 문서' % path)
        for t in tables:
            sec = prev_heading(t['header_line'], (2,))
            kind = core_kind(sec) if sec else None
            for r, (ln, cells) in enumerate(t['rows']):
                trows.append({'id': spec.make_id('trow', doc_id, t['seq'], r), 'doc_id': doc_id,
                              'section_heading': sec, 'section_kind': kind, 'table_seq': t['seq'], 'row_no': r,
                              'header': t['header'], 'cells': map_cells(t['header'], cells),
                              'cell_count_mismatch': len(cells) != len(t['header']), 'line': ln})
    else:
        for t in tables:
            colmap = spec.RESEARCH_TABLES.get(tuple(t['header']))
            if not colmap:
                continue
            info['fact_tables'].append(t['seq'])
            sec = prev_heading(t['header_line'], (2, 3))
            for r, (ln, cells) in enumerate(t['rows']):
                f = {c: None for c in ('fact_key', 'title', 'content', 'value', 'label', 'source_raw')}
                for head, cell in zip(t['header'], cells):
                    f[colmap[head]] = cell
                    if head in spec.RESEARCH_TITLE_FROM_KEY:
                        f['title'] = cell
                key = f['fact_key']
                f.update({'id': spec.make_id('fact', doc_id, t['seq'], r), 'doc_id': doc_id,
                          'source_id': key if key and spec.SOURCE_ID.match(key) and key in source_ids else None,
                          'section_heading': sec, 'table_seq': t['seq'], 'row_no': r,
                          'urls': [m.group(2) for m in spec.LINK.finditer(f['source_raw'] or '')], 'line': ln})
                facts.append(f)
    return {'doc': doc, 'items': items, 'trows': trows, 'facts': facts, 'warnings': warnings, 'info': info}


# ------------------------------------------------------------------ csv
def parse_csv(raw_bytes):
    """자료원본목록 CSV → research_sources 행. 헤더 순서가 다르면 멈춘다."""
    text = raw_bytes.decode('utf-8-sig')
    rows = [r for r in csv.reader(io.StringIO(text, newline='')) if r]
    want = [h for h, _ in spec.CSV_COLUMNS]
    if not rows or rows[0] != want:
        raise SystemExit('CSV 헤더가 spec.CSV_COLUMNS 와 다릅니다: %s' % (rows[0] if rows else '(비어 있음)'))
    out = []
    for n, r in enumerate(rows[1:], 2):
        if len(r) != len(want):
            raise SystemExit('CSV %d번째 행의 열 수 %d ≠ %d' % (n, len(r), len(want)))
        d = {col: val for (_, col), val in zip(spec.CSV_COLUMNS, r)}
        d['url'] = d['url_raw'] if d['url_raw'].startswith(('http://', 'https://')) else None
        out.append(d)
    return out


# ------------------------------------------------------------------ 문서 조각
def load_rgh():
    """rgh.py 를 import (복사 금지). 환경변수가 spec 값과 다르면 멈춘다."""
    for k, want in (('CHUNK_SIZE', spec.CHUNK_SIZE), ('CHUNK_OVERLAP', spec.CHUNK_OVERLAP)):
        v = os.environ.get(k)
        if v is not None and int(v) != want:
            raise SystemExit('환경변수 %s=%s 가 spec(%d)과 다릅니다. 해제하고 다시 실행하세요.' % (k, v, want))
    ls = importlib.util.spec_from_file_location('rgh', RGH_PATH)
    mod = importlib.util.module_from_spec(ls)
    ls.loader.exec_module(mod)
    if (mod.CHUNK_SIZE, mod.CHUNK_OVERLAP) != (spec.CHUNK_SIZE, spec.CHUNK_OVERLAP):
        raise SystemExit('rgh.py 의 조각 설정이 spec 과 다릅니다.')
    return mod


def source_label(path):
    """조각 출처: 세부지침안이면 앞의 "세부지침안/"을 뺀 폴더 경로(루트는 "(루트)"), 나머지는 폴더 이름부터."""
    parts = path.split('/')[:-1]
    if parts and parts[0] == '세부지침안':
        parts = parts[1:]
    return '/'.join(parts) if parts else '(루트)'


def make_chunks(path, text, rgh):
    src, fname = nfc(source_label(path)), nfc(path.rsplit('/', 1)[-1])
    out = []
    for i, (heading, body) in enumerate(rgh.chunk_text(nfc(text))):
        heading, body = nfc(heading), nfc(body)
        out.append({'id': spec.chunk_id(src, fname, i, body), 'source': src, 'file': fname,
                    'heading': heading, 'seq': i, 'text': body})
    return out


# ------------------------------------------------------------------ 쓰기
def dump_jsonl(rows):
    rows = sorted(rows, key=lambda r: r['id'])
    return ''.join(json.dumps(deep_nfc(r), ensure_ascii=False, sort_keys=True) + '\n' for r in rows).encode('utf-8')


def build(only, out_base=SCHEMA_DIR):
    """--file 로 지정한 파일만 변환. out_base 아래에 schema.sql, data/, manifest.json 을 쓰고 manifest dict 를 돌려준다.
    결과는 지정한 파일 전체로 매번 새로 만든다(누적하려면 앞 파일 + 새 파일을 같이 지정)."""
    if not only:
        raise SystemExit(USAGE)
    dirty = dirty_sources()
    if dirty:
        raise SystemExit('대상 폴더에 커밋 안 된 변경이 있습니다. 먼저 정리하세요:\n' + '\n'.join(dirty[:10]))
    sha = head_sha()
    tree = list_tree()
    check_part_versions(tree)
    sel = select_files(tree, only)
    warnings = []

    sources = parse_csv(read_blob(tree_stored(tree, sel['csv']))) if sel['csv'] else []
    source_ids = frozenset(r['id'] for r in sources)

    tables = {n: [] for n in spec.LOAD_ORDER}
    tables['research_sources'] = sources
    doc_info = {}
    for p in sel['docs']:
        coll = spec.COLLECTIONS[p.split('/')[0]]
        res = parse_doc(p, read_blob(tree[p]).decode('utf-8'), coll, source_ids)
        tables['guide_docs'].append(res['doc'])
        tables['guide_items'] += res['items']
        tables['guide_table_rows'] += res['trows']
        tables['research_facts'] += res['facts']
        warnings += res['warnings']
        doc_info[p] = res['info']

    rgh = load_rgh()
    chunks = []
    for p in sel['chunk_files']:
        chunks += make_chunks(p, read_blob(tree[p]).decode('utf-8'), rgh)

    data = {}
    for name in spec.LOAD_ORDER:
        want = set(spec.column_names(name))
        for r in tables[name]:
            if set(r) != want:
                raise SystemExit('%s 행의 키가 spec 과 다릅니다: %s' % (name, sorted(set(r) ^ want)))
        data[name] = dump_jsonl(tables[name])
    data['knowledge_chunks'] = dump_jsonl(chunks)
    schema = spec.schema_sql().encode('utf-8')

    manifest = {
        'base_commit': sha,
        'scope': {'collections': spec.COLLECTIONS, 'chunk_dirs': spec.CHUNK_DIRS},
        'files': {'selected': sel['docs'], 'docs': len(sel['docs']), 'chunk_md': len(sel['chunk_md']), 'skipped': sel['skipped'],
                  'csv': sel['csv'], 'chunk_files': len(sel['chunk_files'])},
        'rows': {n: len(tables[n]) for n in spec.LOAD_ORDER} | {'knowledge_chunks': len(chunks)},
        'sha256': {n + '.jsonl': hashlib.sha256(b).hexdigest() for n, b in data.items()}
                  | {'schema.sql': hashlib.sha256(schema).hexdigest()},
        'spec_sha256': hashlib.sha256((HERE / 'spec.py').read_bytes()).hexdigest(),
        'docs': doc_info,
        'warnings': warnings,
    }
    out_base = Path(out_base)
    (out_base / 'data').mkdir(parents=True, exist_ok=True)
    for n, b in data.items():
        (out_base / 'data' / (n + '.jsonl')).write_bytes(b)
    (out_base / 'schema.sql').write_bytes(schema)
    (out_base / 'manifest.json').write_bytes(
        (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8'))
    return manifest


def tree_stored(tree, path):
    return tree[path]


USAGE = """사용법 (저장소 루트에서): 지정한 파일만 처리합니다. 옵션이 없으면 아무것도 처리하지 않습니다.
    python DB스키마/tools/build.py --file "king_sns조사.md" [--file "다음 파일.md" ...] [--sample]
  - --file 은 파일 이름(또는 저장소 기준 경로)이며 여러 번 쓸 수 있습니다.
  - 결과는 지정한 파일 전체로 매번 새로 만들어집니다. 다음 파일로 넘어갈 때는 앞 파일 + 새 파일을 같이 지정하세요.
  - kimseunghee_12_자료원본목록.csv 는 대상이 아니므로 research_sources 는 비고 source_id 는 NULL 입니다."""


def parse_files_arg(argv):
    """argv 에서 --file 값들을 모은다. 값 없는 --file 이면 사용법을 보이고 멈춘다."""
    out = []
    for i, a in enumerate(argv):
        if a == '--file':
            if i + 1 >= len(argv) or argv[i + 1].startswith('--'):
                raise SystemExit(USAGE)
            out.append(argv[i + 1])
    return out


def main():
    only = parse_files_arg(sys.argv[1:])
    if not only:
        print(USAGE)
        sys.exit(2)
    m = build(only)
    print('기준 커밋:', m['base_commit'])
    print('대상 md %d: %s' % (m['files']['docs'], ', '.join(p.rsplit('/', 1)[-1] for p in m['files']['selected'])))
    print('조각 대상 %d / csv 제외' % m['files']['chunk_files'])
    for n, c in m['rows'].items():
        print('  %-18s %d행' % (n, c))
    print('warnings: %d' % len(m['warnings']))
    if '--sample' in sys.argv:
        for n in list(m['rows']):
            lines = (SCHEMA_DIR / 'data' / (n + '.jsonl')).read_text(encoding='utf-8').splitlines()[:3]
            print('[%s 샘플]' % n)
            for l in lines:
                print('  ' + l[:160])


if __name__ == '__main__':
    main()
