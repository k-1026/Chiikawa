"""DB스키마/tools/spec.py — 표·열 정의와 변환 상수의 유일한 원본.

무엇을 하는 파일인가
- 기획 AI가 쓸 자료(세부지침안, local 리서치)를 Supabase daesatu 스키마에 넣기 위한 표 정의다.
- build.py(변환), check.py(점검), load.py(반영)가 모두 이 파일을 import 한다.
  표나 열을 바꿀 때는 이 파일만 고친다. 다른 파일에 열 이름을 따로 적지 않는다.
- schema_sql() 이 이 정의로 schema.sql 을 만든다. schema.sql 을 손으로 고치지 않는다.

규칙
- 표준 라이브러리만 쓴다.
- 기존 표(users, orgs, sessions, challenges, workspaces, audit, rates, attachments,
  goods_designs, goods_bg_cache, knowledge_chunks)는 여기서 만들거나 바꾸지 않는다.
  knowledge_chunks 는 데이터 파일(JSONL)의 키만 정의한다(CHUNK_KEYS).
- id 는 make_id() 로 만든다. 같은 입력이면 항상 같은 id 가 나온다.
"""
import hashlib
import re

SCHEMA = 'daesatu'

# ------------------------------------------------------------------ 대상 파일
# 항목형 표(guide_*, research_*)에 넣을 폴더 → collection 값
# [임시·1차] local 리서치만 변환. 2차에서 '세부지침안': 'guideline' 복구
COLLECTIONS = {'local 리서치': 'research'}
# 문서 조각(knowledge_chunks)에 넣을 폴더. 기존 동기화 도구와 같은 3개 폴더여야 한다.
# [임시·1차] local 리서치만. 2차에서 ['세부지침안', '대사투', 'local 리서치']로 복구
CHUNK_DIRS = ['local 리서치']
# 파일 이름에 이 글자가 있으면 제외 (기존 sync_knowledge_from_repo.py 와 같음)
SKIP_NAME = ('통합본', '묶음본', '_양식.md', '_품목시트_양식', '인수인계', 'README', '수정이력')
# 경로(저장소 기준, NFC)에 이 글자가 있으면 제외. 마스코트 디자인 시트는 기획안 작성에 쓰지 않는다.
SKIP_PATH = ('node_modules', '/output/', '/build/',
             '세부지침안/D파트v1/Mascot/', '세부지침안/D파트v1/Daegu Mascot Lifestyle/')
# .md 가 아닌데 대상인 파일
SOURCE_CSV = 'local 리서치/kimseunghee_12_자료원본목록.csv'
# 커밋 3e96ab7 기준 참고 숫자. 다르면 오류가 아니라 warnings 로 보고한다.
EXPECTED = {'세부지침안': 142, '대사투': 5, 'local 리서치': 27, 'chunks': 2607, 'csv_rows': 66}

# ------------------------------------------------------------------ 변환 상수
HEADING = re.compile(r'^(#{1,6})\s+(.+)$')
FENCE = re.compile(r'^\s*(```|~~~)')
ALIGN_ROW = re.compile(r'^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$')
LIST_ITEM = re.compile(r'^(\s*)([-*+]|\d+[.)])\s+')
LABEL = re.compile(r'\[(확인|해석|가설|추정|제안|확정|가안|미확인)([^\]]*)\](?!\()')
LINK = re.compile(r'\[([^\]]*)\]\((https?://[^)\s]+)\)')
SOURCE_ID = re.compile(r'^\d{2}-\d{2}$')
HEADING_NUMBER = re.compile(r'^\d+(\.\d+)*[.)]?\s*')

# "## " 제목에서 HEADING_NUMBER 를 떼고 공백을 모두 지운 글자가 이것으로 시작하면 그 장이다.
SECTION_KINDS = [('확정값', 'fixed'), ('미확정', 'undecided'),
                 ('매년받을입력', 'yearly_input'), ('에이전트행동규칙', 'agent_rule')]

# research_facts 에 넣는 표: 헤더(앞뒤 공백 제거)가 정확히 아래 중 하나. 값은 열 → research_facts 열.
RESEARCH_TABLES = {
    ('ID', '자료', '내용', '수치', '라벨', '출처'):
        {'ID': 'fact_key', '자료': 'title', '내용': 'content', '수치': 'value', '라벨': 'label', '출처': 'source_raw'},
    ('사례', '내용', '수치', '라벨', '출처'):
        {'사례': 'fact_key', '내용': 'content', '수치': 'value', '라벨': 'label', '출처': 'source_raw'},
    ('자료', '내용', '수치', '라벨', '출처'):
        {'자료': 'title', '내용': 'content', '수치': 'value', '라벨': 'label', '출처': 'source_raw'},
    ('사례', '내용', '라벨', '출처'):
        {'사례': 'fact_key', '내용': 'content', '라벨': 'label', '출처': 'source_raw'},
    ('항목', '내용', '라벨', '출처'):
        {'항목': 'fact_key', '내용': 'content', '라벨': 'label', '출처': 'source_raw'},
}
# 사례 열은 fact_key 와 title 둘 다에 같은 값을 넣는다.
RESEARCH_TITLE_FROM_KEY = {'사례'}

# CSV 헤더 → research_sources 열. 순서와 이름이 정확히 같아야 한다.
CSV_COLUMNS = [('ID', 'id'), ('v01 ID', 'v01_id'), ('하위 키워드', 'subtopic'), ('제목', 'title'),
               ('지역 범위', 'region_scope'), ('출처 등급', 'source_grade'), ('발행일', 'published'),
               ('근거 수치', 'evidence_value'), ('검증 상태', 'verify_status'), ('라벨', 'label'),
               ('판정', 'judgement'), ('URL', 'url_raw'), ('근거 등급', 'evidence_grade'),
               ('분류(A~F)', 'category')]

# knowledge_chunks.jsonl 의 키 (embedding 은 load.py 가 반영할 때 만든다)
CHUNK_KEYS = ['id', 'source', 'file', 'heading', 'seq', 'text']
CHUNK_SIZE, CHUNK_OVERLAP = 800, 120   # rgh.py 기본값. 환경변수로 다르게 설정돼 있으면 멈춘다.

# ------------------------------------------------------------------ 표 정의
# 열: (이름, SQL 타입, NULL 허용, 설명). 순서 = JSONL 키 집합 = INSERT 순서.
# JSONL 타입 대응: text→str, int→int, boolean→bool, text[]→list[str], jsonb→dict
KINDS = "('fixed','undecided','yearly_input','agent_rule')"

TABLES = {
    'guide_docs': {
        'about': '문서 1개 = 1행. 두 폴더의 대상 md 전부.',
        'id_parts': ['doc', 'repo_path'],
        'columns': [
            ('id', 'text', False, 'make_id("doc", repo_path)'),
            ('repo_path', 'text', False, '저장소 기준 경로, NFC. 예: 세부지침안/A파트v6/A02_토론대회구조논제.md'),
            ('collection', 'text', False, "'guideline'(세부지침안) 또는 'research'(local 리서치)"),
            ('part', 'text', True, '세부지침안 바로 아래 폴더 이름(예: A파트v6, P파트, Y.지도). 루트 파일·research 는 NULL'),
            ('part_letter', 'text', True, 'part 가 ^([A-Z])파트 이면 그 글자'),
            ('part_version', 'text', True, 'part 끝의 v숫자(예: v6)'),
            ('author', 'text', True, 'research 만: 파일 이름이 "이름_"으로 시작하면 그 이름'),
            ('file_name', 'text', False, '파일 이름'),
            ('title', 'text', True, '첫 번째 "# " 제목'),
            ('meta', 'jsonb', False, '첫 "## " 전의 첫 ">" 줄을 " · "로 나눈 키:값. 못 나눈 조각은 _raw 배열'),
            ('raw_markdown', 'text', False, '원문 그대로'),
            ('content_sha256', 'text', False, 'raw_markdown 의 UTF-8 sha256'),
            ('line_count', 'int', False, '줄 수'),
        ],
        'checks': ["collection IN ('guideline','research')"],
        'unique': [['repo_path']],
        'fks': [],
    },
    'guide_items': {
        'about': '세부지침 핵심 장 4개(확정 값/미확정/매년 받을 입력/에이전트 행동 규칙)의 항목 1개 = 1행.',
        'id_parts': ['item', 'doc_id', 'seq'],
        'columns': [
            ('id', 'text', False, 'make_id("item", doc_id, seq)'),
            ('doc_id', 'text', False, 'guide_docs.id (collection=guideline 문서만)'),
            ('section_kind', 'text', False, 'SECTION_KINDS 의 값'),
            ('section_heading', 'text', False, '원래 "## " 제목 글자 그대로'),
            ('sub_heading', 'text', True, '그 장 안에서 가장 가까운 "### " 제목'),
            ('seq', 'int', False, '문서 안 항목 순번(0부터)'),
            ('depth', 'int', False, '목록 들여쓰기 깊이(공백 2칸 = 1, 탭 = 1)'),
            ('text', 'text', False, '항목 원문. 이어지는 줄은 \\n 으로 붙임'),
            ('is_struck', 'boolean', False, '항목 전체가 ~~ ~~ 로 감싸져 있으면 true'),
            ('labels', 'text[]', False, 'LABEL 로 뽑은 첫 묶음(예: 확인). 없으면 []'),
            ('line', 'int', False, '원문에서 항목이 시작하는 줄 번호(1부터)'),
        ],
        'checks': ['section_kind IN ' + KINDS],
        'unique': [['doc_id', 'seq']],
        'fks': [('doc_id', 'guide_docs', 'CASCADE')],
    },
    'guide_table_rows': {
        'about': '세부지침 문서 속 표의 데이터 행 1개 = 1행.',
        'id_parts': ['trow', 'doc_id', 'table_seq', 'row_no'],
        'columns': [
            ('id', 'text', False, 'make_id("trow", doc_id, table_seq, row_no)'),
            ('doc_id', 'text', False, 'guide_docs.id (collection=guideline 문서만)'),
            ('section_heading', 'text', True, '표가 속한 가장 가까운 "## " 제목'),
            ('section_kind', 'text', True, '그 제목이 핵심 장이면 그 값'),
            ('table_seq', 'int', False, '문서 안 표 순번(0부터)'),
            ('row_no', 'int', False, '표 안 데이터 행 순번(0부터)'),
            ('header', 'text[]', False, '헤더 셀'),
            ('cells', 'jsonb', False, '헤더→셀. 헤더가 겹치면 "이름#2". 남는 셀은 _extra_1…'),
            ('cell_count_mismatch', 'boolean', False, '셀 수가 헤더 수와 다르면 true'),
            ('line', 'int', False, '원문 줄 번호'),
        ],
        'checks': ['section_kind IS NULL OR section_kind IN ' + KINDS],
        'unique': [['doc_id', 'table_seq', 'row_no']],
        'fks': [('doc_id', 'guide_docs', 'CASCADE')],
    },
    'research_sources': {
        'about': 'kimseunghee_12_자료원본목록.csv 1행 = 1행. 셀 값은 그대로("-"도 그대로).',
        'id_parts': None,   # CSV 의 ID 를 그대로 쓴다
        'columns': [(col, 'text', col not in ('id', 'evidence_grade', 'category'), 'CSV 열: ' + head)
                    for head, col in CSV_COLUMNS] + [
            ('url', 'text', True, 'url_raw 가 http:// 또는 https:// 로 시작하면 같은 값, 아니면 NULL'),
        ],
        'checks': ["evidence_grade IN ('사용 가능','조건부','보류','제외')",
                   "category IN ('A','B','C','D','E','F')"],
        'unique': [],
        'fks': [],
    },
    'research_facts': {
        'about': '리서치 md 표(RESEARCH_TABLES 헤더)의 근거 행 1개 = 1행.',
        'id_parts': ['fact', 'doc_id', 'table_seq', 'row_no'],
        'columns': [
            ('id', 'text', False, 'make_id("fact", doc_id, table_seq, row_no)'),
            ('doc_id', 'text', False, 'guide_docs.id (collection=research 문서만)'),
            ('source_id', 'text', True, 'fact_key 가 SOURCE_ID 형식이고 research_sources 에 있으면 그 값'),
            ('section_heading', 'text', True, '표가 속한 가장 가까운 "## " 또는 "### " 제목'),
            ('table_seq', 'int', False, '문서 안 표 순번(0부터, 모든 표 기준)'),
            ('row_no', 'int', False, '표 안 데이터 행 순번(0부터)'),
            ('fact_key', 'text', True, 'ID / 사례 / 항목 열 값'),
            ('title', 'text', True, '자료 열 값 (사례 표는 사례 열 값)'),
            ('content', 'text', True, '내용'),
            ('value', 'text', True, '수치'),
            ('label', 'text', True, '라벨'),
            ('source_raw', 'text', True, '출처 셀 원문'),
            ('urls', 'text[]', False, '출처 셀의 LINK 주소 목록'),
            ('line', 'int', False, '원문 줄 번호'),
        ],
        'checks': [],
        'unique': [['doc_id', 'table_seq', 'row_no']],
        'fks': [('doc_id', 'guide_docs', 'CASCADE'), ('source_id', 'research_sources', 'SET NULL')],
    },
}
# 반영 순서(부모 → 자식). 지울 때는 반대 순서.
LOAD_ORDER = ['guide_docs', 'research_sources', 'guide_items', 'guide_table_rows', 'research_facts']


def make_id(*parts):
    """같은 입력이면 같은 id. 예: make_id('doc', '세부지침안/A파트v6/A02_….md')"""
    return hashlib.sha1('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:16]


def chunk_id(source, file, seq, text):
    """knowledge_chunks id. 데모_v06/tools/sync_knowledge_from_repo.py 의 make_chunks 와 반드시 같아야 한다."""
    return hashlib.sha1(('%s|%s|%d|%s' % (source, file, seq, text)).encode('utf-8')).hexdigest()[:20]


def column_names(table):
    return [c[0] for c in TABLES[table]['columns']]


def schema_sql():
    """TABLES 로 schema.sql 내용을 만든다. 다시 실행해도 안전하다(IF NOT EXISTS)."""
    out = ['-- build.py 가 tools/spec.py 로 만든 파일. 손으로 고치지 말 것.']
    for name in LOAD_ORDER:
        t = TABLES[name]
        lines = []
        for col, typ, nullable, _ in t['columns']:
            lines.append('  "%s" %s%s%s' % (col, typ, '' if nullable else ' NOT NULL',
                                            ' PRIMARY KEY' if col == 'id' else ''))
        for i, chk in enumerate(t['checks']):
            lines.append('  CONSTRAINT %s_chk%d CHECK (%s)' % (name, i + 1, chk))
        for cols in t['unique']:
            lines.append('  CONSTRAINT %s_uq_%s UNIQUE (%s)' % (name, '_'.join(cols), ', '.join('"%s"' % c for c in cols)))
        for col, ref, action in t['fks']:
            lines.append('  CONSTRAINT %s_fk_%s FOREIGN KEY ("%s") REFERENCES %s."%s"(id) ON DELETE %s'
                         % (name, col, col, SCHEMA, ref, action))
        out.append('CREATE TABLE IF NOT EXISTS %s."%s" (\n%s\n);' % (SCHEMA, name, ',\n'.join(lines)))
        out.append('ALTER TABLE %s."%s" ENABLE ROW LEVEL SECURITY;' % (SCHEMA, name))
        out.append('REVOKE ALL ON %s."%s" FROM PUBLIC, anon, authenticated;' % (SCHEMA, name))
        for col, _, _ in t['fks']:
            out.append('CREATE INDEX IF NOT EXISTS %s_%s_idx ON %s."%s"("%s");' % (name, col, SCHEMA, name, col))
        out.append('COMMENT ON TABLE %s."%s" IS \'%s\';' % (SCHEMA, name, t['about'].replace("'", "''")))
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    print(schema_sql())
