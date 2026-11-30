-- kb 규칙 적용 범위·검색 중복 제거(001~004 다음). 여러 번 실행해도 됨. 데이터 행은 지우지 않는다.
-- 1) operating_rules.scope_md_id: 값이 있으면 그 MD 패키지의 청크에만 규칙을 적용한다(비어 있으면 kb 전체 — 이전 규칙과 같은 동작).
--    여러 패키지가 같은 kb 표를 쓰므로 조건 규칙(region <> '대구' 등)이 다른 패키지 청크에 겹쳐 걸리는 것을 막는다.
-- 2) search_chunks: 공백을 뺀 본문이 같은 청크(패키지끼리 같은 원문 문장)는 점수가 가장 높은 것 하나만 돌려주고,
--    나머지 ID는 same_text_chunk_ids 에 담는다.
-- 3) v_daesatu_export: 같은 본문은 한 번만 내보낸다(chunk_id 가 가장 앞인 것).

alter table kb.operating_rules add column if not exists scope_md_id text;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'operating_rules_scope_md_fk') then
    alter table kb.operating_rules add constraint operating_rules_scope_md_fk
      foreign key (scope_md_id) references kb.md_documents(md_id);
  end if;
end $$;

-- 규칙 ID 는 코드에 없다. 범위 → (대상 목록 또는 조건) 순으로 본다.
create or replace function kb.rule_matches(r kb.operating_rules, c kb.knowledge_chunks)
returns boolean language sql immutable as $$
  select
    (r.scope_md_id is null or c.md_id = r.scope_md_id)
    and (
      (r.target_chunk_ids is not null and c.chunk_id = any (string_to_array(r.target_chunk_ids, ';')))
      or (r.match_column is not null and (
           case r.match_column
             when 'region'          then coalesce(c.region, '')
             when 'source_grade'    then c.source_grade
             when 'approval_status' then c.approval_status
             when 'info_type'       then c.info_type
             when 'text_check'      then c.text_check
             when 'source_id'       then c.source_id
           end
           is not null
           and case r.match_operator
                 when '=' then (case r.match_column
                                  when 'region' then coalesce(c.region, '') when 'source_grade' then c.source_grade
                                  when 'approval_status' then c.approval_status when 'info_type' then c.info_type
                                  when 'text_check' then c.text_check when 'source_id' then c.source_id end) = r.match_value
                 when '<>' then (case r.match_column
                                  when 'region' then coalesce(c.region, '') when 'source_grade' then c.source_grade
                                  when 'approval_status' then c.approval_status when 'info_type' then c.info_type
                                  when 'text_check' then c.text_check when 'source_id' then c.source_id end) <> r.match_value
               end)));
$$;

drop function if exists kb.search_chunks(text, boolean, integer);
create function kb.search_chunks(p_query text, p_include_reference boolean default false, p_limit integer default 20)
returns table (
  chunk_id text, source_id text, source_title text, version_label text, locator text, official_url text,
  parent_section_id text, section_title text, related_chunk_ids text, info_type text, short_title text,
  text_original text, search_context text, region text, approval_status text, usable_as_fact boolean,
  source_grade text, warnings text[], same_text_chunk_ids text[], score real
)
language sql stable security definer set search_path = kb, extensions, pg_temp as $$
  with hits as (
    select a.chunk_id, a.source_id, a.source_title, a.version_label, a.locator, a.official_url,
           a.parent_section_id, a.section_title, a.related_chunk_ids, a.info_type, a.short_title,
           a.text_original, a.search_context, c.region, a.approval_status,
           a.approval_status = 'approved' and not exists (select 1 from kb.operating_rules r
               where r.enforcement = 'block_as_fact' and kb.rule_matches(r, c)) as usable_as_fact,
           a.source_grade,
           coalesce((select array_agg(r.rule_id || ': ' || coalesce(r.warning_text, r.rule_text) order by r.rule_id)
                     from kb.operating_rules r where r.enforcement in ('warn','block_as_fact') and kb.rule_matches(r, c)), '{}') as warnings,
           md5(regexp_replace(c.text_original, '\s', '', 'g')) as text_key,
           greatest(similarity(c.search_text, p_query), word_similarity(p_query, c.search_text)) as score
    from kb.agent_chunks a
    join kb.knowledge_chunks c using (chunk_id)
    where (a.approval_status = 'approved' or (p_include_reference and a.approval_status in ('reference_only','internal')))
      and not exists (select 1 from kb.operating_rules r where r.enforcement = 'block' and kb.rule_matches(r, c))
      and (c.search_text ilike '%' || p_query || '%' or word_similarity(p_query, c.search_text) > 0.2)
  ), ranked as (
    select h.*,
           row_number() over (partition by h.text_key order by h.score desc, h.chunk_id) as rn,
           array_agg(h.chunk_id) over (partition by h.text_key) as same_ids
    from hits h
  )
  select chunk_id, source_id, source_title, version_label, locator, official_url, parent_section_id, section_title,
         related_chunk_ids, info_type, short_title, text_original, search_context, region, approval_status,
         usable_as_fact, source_grade, warnings, array_remove(same_ids, chunk_id), score
  from ranked
  where rn = 1
  order by score desc, chunk_id
  limit greatest(1, least(p_limit, 100));
$$;

revoke execute on function kb.search_chunks(text, boolean, integer) from public, anon;
grant execute on function kb.search_chunks(text, boolean, integer) to authenticated, service_role;

create or replace view kb.v_daesatu_export with (security_invoker = true) as
select distinct on (md5(regexp_replace(c.text_original, '\s', '', 'g')))
       'kb:' || c.chunk_id as id,
       'kb/' || coalesce(c.region, '지역 미상') || '/' || s.source_id as source,
       s.title as file,
       c.short_title as heading,
       c.order_no as seq,
       c.text_original || E'\n[출처] ' || s.title || ' / ' || s.publisher
         || coalesce(' / ' || s.official_url, '') || ' / ' || c.locator as text
from kb.knowledge_chunks c join kb.source_documents s using (source_id)
where c.approval_status = 'approved'
order by md5(regexp_replace(c.text_original, '\s', '', 'g')), c.chunk_id;
revoke all on kb.v_daesatu_export from public, anon, authenticated;
grant select on kb.v_daesatu_export to service_role;
