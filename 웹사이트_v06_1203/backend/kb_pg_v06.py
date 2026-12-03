"""지침 문서 검색을 컴퓨터의 rag_index 파일 대신 Supabase(pgvector)에서 한다.
rgh.retrieve(client, question, k) 와 같은 값 [(chunk dict, score)] 을 돌려주므로 기존 도구 코드를 바꾸지 않고 끼워 넣는다.
작업 지침(knowledge_chunks)을 찾은 뒤, 조사 근거(kb 스키마)의 검색 결과를 뒤에 더한다.
kb 는 팀이 채운 임베딩(kb.embedding_units)으로 뜻 검색(kb.search_units)을 먼저 하고, 찾은 게 없으면 글자 검색
(kb.search_chunks)을 한다. 둘 다 approved 만 읽는다. 질문 임베딩은 지침 검색에 만든 것을 그대로 쓴다(추가 호출 없음).
kb 를 못 읽으면 지침 결과만 돌려준다.
같은 자료가 여러 패키지에 사본으로 들어 있어 KB_K 칸을 한 자료가 다 차지할 수 있으므로, 넉넉히(KB_FETCH) 받아
같은 자료(제목 비교 규칙은 _source_keys)는 점수가 가장 높은 하나만 남기고 KB_K 개를 쓴다."""
import re

KB_K = 3
KB_FETCH = KB_K * 8
_PUNCT = re.compile(r'[\s\'"`‘’“”·…,.!?<>《》〈〉「」『』\[\]\-]')


def _source_keys(title, fallback):
    """같은 자료인지 비교할 열쇠들. 하나라도 겹치면 같은 자료로 본다.
    - 괄호부터 끝까지 뗀다: '논문(KCI 상세, …)' = '논문(KCI 논문 상세)'
      (단, 뗀 앞부분이 아주 짧고 괄호가 제목 끝이 아니면 떼지 않는다: '대구10미(味)데이, …' ≠ '대구 10미')
    - 띄어쓰기·따옴표 모양·문장부호는 무시한다: "의리 지킨데이" = '의리 지킨데이'
    - 'A — B' 꼴이면 B 도 열쇠로 쓴다: '우리의 삶을 담은 진짜 말 — 국립한글박물관, …' = '국립한글박물관, …'
    제목이 비면 fallback(행 id)으로 따로 센다."""
    title = title or ''
    base = re.sub(r'\s*\(.*$', '', title).strip()
    if len(_PUNCT.sub('', base)) < 8 and not re.search(r'\([^()]*\)\s*$', title):
        base = title
    keys = {_PUNCT.sub('', base)}
    if ' — ' in base:
        tail = _PUNCT.sub('', base.split(' — ')[-1])
        if len(tail) >= 6:
            keys.add(tail)
    return {k for k in keys if k} or {fallback}


def _dedup(rows, id_col):
    """점수 순으로 온 rows 에서 같은 자료는 첫 번째만 남겨 KB_K 개까지 돌려준다.
    후보 안에 다른 자료가 모자라면 KB_K 개보다 적게 돌려준다(같은 자료 사본으로 칸을 채우지 않는다)."""
    seen, out = set(), []
    for r in rows:
        keys = _source_keys(r['source_title'], r[id_col])
        if keys & seen:
            continue
        seen |= keys
        out.append(r)
        if len(out) == KB_K:
            break
    return out


INFO_TYPE_KO = {'fact': '사실', 'figure': '수치', 'condition': '조건', 'rule': '규칙', 'example': '사례',
                'procedure': '절차', 'exception': '예외'}
# 지역만 보면 어색해 보이는 값(예: 제목은 '경북'인데 지역은 '대구')도 판단 근거가 같이 보이도록, 청크의 판단 칸을 모두 붙인다.
CONTEXT_FIELDS = (('applies_to', '적용 범위'), ('period_text', '기준 시점'), ('condition_text', '조건'))
INFO_SQL = ('SELECT c.chunk_id,c.region,c.locator,c.applies_to,c.period_text,c.condition_text,c.info_type,c.source_grade,'
            's.publisher,s.official_url FROM kb.knowledge_chunks c '
            'LEFT JOIN kb.source_documents s ON s.source_id = c.source_id WHERE c.chunk_id = ANY(?)')


def _context(rows):
    """청크들의 적용 범위·기준 시점·조건·정보 종류·근거 등급을 '[이름: 값]' 줄로. 값이 여럿이면 ' / ' 로 잇는다."""
    def vals(col):
        return list(dict.fromkeys(r.get(col) for r in rows if r.get(col)))
    lines = ['[%s: %s]' % (ko, ' / '.join(vals(col))) for col, ko in CONTEXT_FIELDS if vals(col)]
    kinds = [INFO_TYPE_KO.get(v, v) for v in vals('info_type')]
    grades = vals('source_grade')
    if kinds or grades:
        lines.append('[%s]' % ' · '.join(p for p in ('정보 종류: ' + '·'.join(kinds) if kinds else '',
                                                    '근거 등급: ' + '·'.join(grades) if grades else '') if p))
    return lines


def _hit(key, title, heading, region, fact, warnings, body, where, score, context=()):
    lines = ['[조사 자료 · 지역: %s · 확정 사실로 사용: %s · 질문과 관련 없으면 쓰지 않는다]' % (region, '예' if fact else '아니오')]
    lines += list(context)
    lines += ['[주의: %s]' % w for w in (warnings or [])]
    lines.append(body)
    lines.append('[출처] ' + ' / '.join(v for v in where if v))
    return ({'id': 'kb:' + key, 'source': 'kb', 'file': title, 'heading': heading, 'seq': 0, 'text': '\n'.join(lines)}, score)


def _meaning_hits(db, vec):
    """뜻 검색. [(hit, chunk_ids)]"""
    units = db.execute('SELECT unit_id,source_title,block_title,chunk_ids,usable_as_fact,warnings,embed_text,similarity '
                       'FROM kb.search_units(?::extensions.vector, false, ?::integer)', (vec, KB_FETCH)).fetchall()
    units = _dedup(units, 'unit_id')
    if not units:
        return []
    ids = sorted({c for u in units for c in (u['chunk_ids'] or [])})
    info = {r['chunk_id']: r for r in db.execute(INFO_SQL, (ids,)).fetchall()}
    out = []
    for u in units:
        rows = [info[c] for c in (u['chunk_ids'] or []) if c in info]
        regions = list(dict.fromkeys(r['region'] for r in rows if r['region'])) or ['미상']
        first = rows[0] if rows else {}
        where = [first.get('publisher') or u['source_title'], first.get('official_url'),
                 ', '.join(dict.fromkeys(r['locator'] for r in rows if r['locator']))]
        out.append((_hit(u['unit_id'], u['source_title'], u['block_title'], '·'.join(regions), u['usable_as_fact'],
                         u['warnings'], u['embed_text'], where, float(u['similarity']), _context(rows)),
                    list(u['chunk_ids'] or [])))
    return out


def _text_hits(db, question):
    rows = db.execute(
        'SELECT chunk_id,short_title,text_original,source_title,publisher,official_url,locator,region,'
        'usable_as_fact,warnings,score '
        'FROM kb.search_chunks(?::text, NULL::extensions.vector, false, ?::integer)',
        (question, KB_FETCH)).fetchall()
    rows = _dedup(rows, 'chunk_id')
    if not rows:
        return []
    info = {r['chunk_id']: r for r in db.execute(INFO_SQL, ([r['chunk_id'] for r in rows],)).fetchall()}
    return [(_hit(r['chunk_id'], r['source_title'], r['short_title'], r['region'], r['usable_as_fact'], r['warnings'],
                  r['text_original'], [r['publisher'] or r['source_title'], r['official_url'], r['locator']], float(r['score']),
                  _context([info[r['chunk_id']]] if r['chunk_id'] in info else [])),
             [r['chunk_id']]) for r in rows]


def _research_hits(store, question, vec=None):
    """kb 의 approved 자료 [(chunk dict, score)]. 지역·주의 문구·출처와 지켜야 할 답변 지시를 본문에 붙인다."""
    with store.db() as db:
        found = (_meaning_hits(db, vec) if vec else []) or _text_hits(db, question)
        if not found:
            return []
        rules = db.execute(
            'SELECT DISTINCT d.rule_id,d.rule_text FROM kb.knowledge_chunks c, '
            'LATERAL kb.global_directives(c.md_id) d WHERE c.chunk_id = ANY(?) ORDER BY d.rule_id',
            (sorted({c for _, ids in found for c in ids}),)).fetchall()
    hits = [hit for hit, _ in found]
    if rules:
        hits[-1][0]['text'] += '\n[조사 자료를 쓸 때 지킬 것]\n' + '\n'.join('- ' + r['rule_text'] for r in rules)
    return hits


def install(store):
    """store.pg 가 있을 때만 rgh.retrieve 를 DB 검색으로 바꾼다. 바꿨으면 True."""
    if not getattr(store, 'pg', None):
        return False
    import rgh  # docs/rgh.py (embed_texts 재사용)

    def retrieve(client, question, k):
        q = rgh.embed_texts(client, [question], 'RETRIEVAL_QUERY')[0]
        vec = '[' + ','.join('%.7g' % float(x) for x in q) + ']'
        with store.db() as db:
            rows = db.execute(
                'SELECT id,source,file,heading,seq,text,1-(embedding <=> %s::extensions.vector) AS score '
                'FROM knowledge_chunks ORDER BY embedding <=> %s::extensions.vector LIMIT %s'.replace('%s', '?'),
                (vec, vec, int(k))).fetchall()
        hits = [({'id': r['id'], 'source': r['source'], 'file': r['file'], 'heading': r['heading'], 'seq': r['seq'], 'text': r['text']}, float(r['score'])) for r in rows]
        try:  # 따로 연결해서 읽는다: kb 쪽 오류가 지침 검색을 막지 않게 한다
            return hits + _research_hits(store, question, vec)
        except Exception as e:
            print('kb search skipped: ' + type(e).__name__, flush=True)
            return hits

    rgh.retrieve = retrieve
    return True
