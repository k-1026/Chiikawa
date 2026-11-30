-- 적재 후 확인용(읽기 전용). service_role/postgres 로 Supabase SQL Editor 나 psql 에서 실행.
-- kb 스키마를 여러 패키지가 함께 쓰므로 건수는 이 패키지(K06) 행만 센다. 기대값은 README 표와 같아야 한다.

-- 1. 표별 건수
select 'source_documents' t, count(*) from kb.source_documents where source_id like 'SRC-K06-%' union all
select 'md_documents', count(*) from kb.md_documents where md_id = 'MD-K06' union all
select 'source_sections', count(*) from kb.source_sections where section_id like 'SEC-K06-%' or section_id like 'BLK-K06-%' union all
select 'knowledge_chunks', count(*) from kb.knowledge_chunks where chunk_id like 'CHK-K06-%' union all
select 'chunk_links', count(*) from kb.chunk_links where from_chunk_id like 'CHK-K06-%' union all
select 'md_claims', count(*) from kb.md_claims where md_id = 'MD-K06' union all
select 'evidence_links', count(*) from kb.evidence_links where md_id = 'MD-K06' union all
select 'domain_figures', count(*) from kb.domain_figures where record_id like 'FIG-K06-%' union all
select 'operating_rules', count(*) from kb.operating_rules where rule_id like 'RULE-K06-%' union all
select 'review_issues', count(*) from kb.review_issues where issue_id like 'ISS-K06-%';

-- 2. 참조 끊김(모두 0이어야 함)
select 'chunk→source' chk, count(*) from kb.knowledge_chunks c left join kb.source_documents s using (source_id) where s.source_id is null
union all select 'chunk→block', count(*) from kb.knowledge_chunks c left join kb.source_sections b on b.section_id = c.source_block_id where b.section_id is null
union all select 'evidence→claim', count(*) from kb.evidence_links e left join kb.md_claims m using (claim_id) where m.claim_id is null
union all select 'evidence→chunk', count(*) from kb.evidence_links e left join kb.knowledge_chunks c using (chunk_id) where e.chunk_id is not null and c.chunk_id is null
union all select 'figure→chunk', count(*) from kb.domain_figures f left join kb.knowledge_chunks c using (chunk_id) where f.chunk_id is not null and c.chunk_id is null
union all select 'claim without evidence', count(*) from kb.md_claims m where not exists (select 1 from kb.evidence_links e where e.claim_id = m.claim_id);

-- 3. 승인 규칙 위반(0이어야 함): 승인 청크는 S/A 원문 보관 + 글자 대조 완료
select count(*) as approved_rule_violations
from kb.knowledge_chunks
where approval_status = 'approved'
  and (source_grade not in ('S','A') or text_check <> 'verified_in_stored_original');

-- 4. 상태별 분포
select approval_status, text_check, count(*) from kb.knowledge_chunks group by 1, 2 order by 1, 2;
select overall_verdict_ko, count(*) from kb.md_claims group by 1 order by 2 desc;

-- 5. 원문 보관 경로(Storage 대조는 load_kb.py --verify-storage)
select source_id, original_file_path, storage_object_path, original_sha256
from kb.source_documents where original_status = 'stored' and source_id like 'SRC-K06-%' order by 1;

-- 6. 에이전트 함수·규칙 동작(rule_tests.csv 와 같은 쌍)
select * from kb.chunk_usability('CHK-K06-KY-001');     -- RULE-K06-001 경고(경남·부산) + RULE-K06-003
select * from kb.chunk_usability('CHK-K06-NG-002');     -- RULE-K06-004 경고만(대구 공식 자료)
select * from kb.chunk_usability('CHK-K06-IM0308-001'); -- RULE-K06-002 사실 차단 + RULE-K06-001·005 경고
select chunk_id, warnings from kb.search_chunks('웹드라마 조회수', false, 10);  -- CHK-K06-DG-004 에 RULE-K06-004 경고
select * from kb.chunk_context('CHK-K06-DG-001');       -- 연결 청크가 relations 한 칸으로 한 번씩
select count(*) from kb.v_daesatu_export where id like 'kb:CHK-K06-%';  -- 에이전트 표로 내보낼 승인 청크 수

-- 7. 권한(003·004): authenticated 는 표 직접 조회 거부, 함수만 실행
--   set role authenticated; select count(*) from kb.knowledge_chunks;           → permission denied 기대
--   set role authenticated; select count(*) from kb.search_chunks('풀리밍');      → 결과 기대
--   reset role;

-- 8. 005: 규칙 적용 범위와 같은 문장 중복 제거
select rule_id from kb.operating_rules where rule_id like 'RULE-K06-%' and scope_md_id is distinct from 'MD-K06';  -- 0행이어야 함
select chunk_id, same_text_chunk_ids from kb.search_chunks('사투리 강의', true, 10);  -- CHK-K03-IM0308-002/CHK-K06-IM0308-002 는 같은 문장 — 하나만, 나머지는 same_text_chunk_ids
select * from kb.chunk_usability('CHK-K00-NIKLP-001');  -- K00 청크에 RULE-K06-* 경고가 없어야 함
