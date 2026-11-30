-- 적재 후 확인(읽기 전용). 한 문장이며 모든 행의 actual 이 expected 와 같아야 한다.
-- 사용: psql "$SUPABASE_DB_URL" -f _common/database/verify_after_load.sql   (service_role 또는 소유자 권한)
-- 패키지별 건수는 적재 스크립트 출력(적재 후 건수)과 kb.load_runs 로 확인한다.
select check_name, actual, expected
from (
  select 1 as ord, '청크가 1건 이상 있음(0 이면 적재 안 됨)' as check_name, (select (count(*) > 0)::int from kb.knowledge_chunks) as actual, 1 as expected
  union all
  select 2, 'approved 인데 등급이 S·A 가 아니거나 보관 원문 대조가 안 된 청크',
         (select count(*)::int from kb.knowledge_chunks where approval_status = 'approved'
            and not (source_grade in ('S','A') and text_check = 'verified_in_stored_original')), 0
  union all
  select 3, 'approved 청크의 원문이 보관(stored) 상태가 아님',
         (select count(*)::int from kb.knowledge_chunks c join kb.source_documents s using (source_id)
           where c.approval_status = 'approved' and s.original_status <> 'stored'), 0
  union all
  select 4, '청크 등급이 원문 문서 등급과 다름',
         (select count(*)::int from kb.knowledge_chunks c join kb.source_documents s using (source_id) where c.source_grade <> s.source_grade), 0
  union all
  select 5, '상위 절·원문 블록이 청크와 다른 원문에 속함',
         (select count(*)::int from kb.knowledge_chunks c
            join kb.source_sections p on p.section_id = c.parent_section_id
            join kb.source_sections b on b.section_id = c.source_block_id
           where p.source_id <> c.source_id or b.source_id <> c.source_id), 0
  union all
  select 6, '대상 청크가 하나도 없는 대상 지정 규칙',
         (select count(*)::int from kb.operating_rules r where r.apply_mode = 'targets'
            and not exists (select 1 from kb.rule_targets t where t.rule_id = r.rule_id)), 0
  union all
  select 7, '실제로 걸리는 청크가 0건인 차단·경고 규칙',
         (select count(*)::int from kb.operating_rules r where r.apply_mode <> 'global'
            and not exists (select 1 from kb.v_chunk_gate g
                            where r.rule_id = any (g.block_rules || g.fact_block_rules)
                               or exists (select 1 from unnest(g.warnings) w where w like r.rule_id || ':%'))), 0
  union all
  select 8, '근거 연결이 없는 주장',
         (select count(*)::int from kb.md_claims m where not exists (select 1 from kb.evidence_links e where e.claim_id = m.claim_id)), 0
  union all
  select 9, '내보내기 뷰에 approved 가 아니거나 차단된 청크',
         (select count(*)::int from kb.v_daesatu_export e join kb.knowledge_chunks c using (chunk_id)
            join kb.v_chunk_gate g using (chunk_id) where c.approval_status <> 'approved' or g.is_blocked), 0
  union all
  select 10, '본문이 바뀌어 다시 만들어야 하는 옛 임베딩',
         (select count(*)::int from kb.knowledge_chunks where embedding is not null and embedded_text_hash <> embedding_input_hash), 0
  union all
  select 11, 'anon·authenticated 가 직접 읽을 수 있는 kb 표·뷰',
         (select count(*)::int from pg_class c, (values ('anon'), ('authenticated')) r(role)
           where c.relnamespace = 'kb'::regnamespace and c.relkind in ('r','v') and has_table_privilege(r.role, c.oid, 'select')), 0
  union all
  select 12, 'RLS 가 꺼진 kb 표',
         (select count(*)::int from pg_class where relnamespace = 'kb'::regnamespace and relkind = 'r' and not relrowsecurity), 0
  union all
  select 13, 'anon 이 실행할 수 있는 kb 함수',
         (select count(*)::int from pg_proc p where p.pronamespace = 'kb'::regnamespace and has_function_privilege('anon', p.oid, 'execute')), 0
  union all
  select 14, 'comment 가 없는 kb 표·컬럼',
         (select count(*)::int from pg_attribute a join pg_class c on c.oid = a.attrelid
           where c.relnamespace = 'kb'::regnamespace and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped
             and col_description(c.oid, a.attnum) is null), 0
  union all
  select 15, '끝나지 않은 적재 기록(finished_at 없음)',
         (select count(*)::int from kb.load_runs where finished_at is null), 0
) checks
order by ord;
