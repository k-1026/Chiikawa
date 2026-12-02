"""지침 문서 검색을 컴퓨터의 rag_index 파일 대신 Supabase(pgvector)에서 한다.
rgh.retrieve(client, question, k) 와 같은 값 [(chunk dict, score)] 을 돌려주므로 기존 도구 코드를 바꾸지 않고 끼워 넣는다.
작업 지침(knowledge_chunks)을 찾은 뒤, 조사 근거(kb 스키마)의 검색 결과를 뒤에 더한다.
kb 는 아직 임베딩이 없어 글자 검색 함수 kb.search_chunks 를 읽기만 한다. kb 를 못 읽으면 지침 결과만 돌려준다."""
KB_K = 3


def _research_hits(store, question):
    """kb 의 approved 자료 [(chunk dict, score)]. 지역·주의 문구·출처와 지켜야 할 답변 지시를 본문에 붙인다."""
    with store.db() as db:
        rows = db.execute(
            'SELECT chunk_id,short_title,text_original,source_title,publisher,official_url,locator,region,'
            'usable_as_fact,warnings,score '
            'FROM kb.search_chunks(?::text, NULL::extensions.vector, false, ?::integer)',
            (question, KB_K)).fetchall()
        if not rows:
            return []
        rules = db.execute(
            'SELECT DISTINCT d.rule_id,d.rule_text FROM kb.knowledge_chunks c, '
            'LATERAL kb.global_directives(c.md_id) d WHERE c.chunk_id = ANY(?) ORDER BY d.rule_id',
            ([r['chunk_id'] for r in rows],)).fetchall()
    hits = []
    for r in rows:
        lines = ['[조사 자료 · 지역: %s · 확정 사실로 사용: %s · 질문과 관련 없으면 쓰지 않는다]'
                 % (r['region'], '예' if r['usable_as_fact'] else '아니오')]
        lines += ['[주의: %s]' % w for w in (r['warnings'] or [])]
        lines.append(r['text_original'])
        where = [r['publisher'] or r['source_title'], r['official_url'], r['locator']]
        lines.append('[출처] ' + ' / '.join(v for v in where if v))
        chunk = {'id': 'kb:' + r['chunk_id'], 'source': 'kb', 'file': r['source_title'],
                 'heading': r['short_title'], 'seq': 0, 'text': '\n'.join(lines)}
        hits.append((chunk, float(r['score'])))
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
            return hits + _research_hits(store, question)
        except Exception as e:
            print('kb search skipped: ' + type(e).__name__, flush=True)
            return hits

    rgh.retrieve = retrieve
    return True
