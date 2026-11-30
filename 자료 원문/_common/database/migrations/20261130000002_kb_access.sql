-- kb 원문 DB v2 — 조회 함수·뷰와 그 권한 (공통 마이그레이션 2/3). 1번 파일 다음에 실행한다.
-- 함수·뷰·권한은 이 파일에서만 정의한다(다른 파일이 덮어쓰지 않는다).
-- 재실행 안전: 한 트랜잭션 안에서 뷰·함수를 지우고 다시 만든 뒤 권한을 설정한다.
--   문장별 자동 커밋으로 실행해도 아래 begin ~ commit 때문에 "만들어졌는데 권한이 열린" 순간이 남지 않는다.
-- 데이터 행은 건드리지 않는다. 규칙 ID 는 코드에 없고 kb.operating_rules 표를 읽는다.

begin;

drop view if exists kb.v_daesatu_export;
drop function if exists kb.search_chunks(text, extensions.vector, boolean, integer);
drop function if exists kb.chunk_context(text, boolean);
drop function if exists kb.chunk_usability(text);
drop function if exists kb.global_directives(text);
drop view if exists kb.v_chunk_gate;

-- 1. 공통 필터 ---------------------------------------------------------------
-- 검색·문맥·사용 가능 여부·내보내기가 모두 이 뷰 하나로 승인 상태와 차단·경고 규칙을 판정한다.
create view kb.v_chunk_gate with (security_invoker = true) as
select
  c.chunk_id,
  c.approval_status,
  coalesce(rr.block_rules, '{}'::text[])      as block_rules,
  coalesce(rr.fact_block_rules, '{}'::text[]) as fact_block_rules,
  coalesce(rr.warnings, '{}'::text[])         as warnings,
  rr.block_rules is not null                  as is_blocked,
  -- 확정 사실로 쓸 수 있는가: approved 이고 차단·사실 차단 규칙에 걸리지 않음
  (c.approval_status = 'approved' and rr.block_rules is null and rr.fact_block_rules is null) as usable_as_fact,
  -- 기본 조회에 보이는가 / 참고 포함 조회에 보이는가 (pending 과 차단 대상은 어느 쪽에도 보이지 않는다)
  (c.approval_status = 'approved' and rr.block_rules is null) as visible_default,
  (c.approval_status in ('approved','reference_only','internal') and rr.block_rules is null) as visible_with_reference
from kb.knowledge_chunks c
left join lateral (
  select
    array_agg(r.rule_id order by r.rule_id) filter (where r.enforcement = 'block')         as block_rules,
    array_agg(r.rule_id order by r.rule_id) filter (where r.enforcement = 'block_as_fact') as fact_block_rules,
    array_agg(r.rule_id || ': ' || coalesce(r.warning_text, r.rule_text) order by r.rule_id)
      filter (where r.enforcement in ('warn','block_as_fact'))                             as warnings
  from kb.operating_rules r
  where r.apply_mode in ('condition','targets')
    and (r.scope_md_id is null or r.scope_md_id = c.md_id)
    and case r.apply_mode
          when 'targets' then exists (select 1 from kb.rule_targets t where t.rule_id = r.rule_id and t.chunk_id = c.chunk_id)
          else case r.match_operator
                 when '=' then (case r.match_column
                                  when 'region' then c.region when 'source_grade' then c.source_grade
                                  when 'approval_status' then c.approval_status when 'info_type' then c.info_type
                                  when 'text_check' then c.text_check when 'source_id' then c.source_id end) = r.match_value
                 when '<>' then (case r.match_column
                                  when 'region' then c.region when 'source_grade' then c.source_grade
                                  when 'approval_status' then c.approval_status when 'info_type' then c.info_type
                                  when 'text_check' then c.text_check when 'source_id' then c.source_id end) <> r.match_value
               end
        end
) rr on true;

-- 2. 검색 -------------------------------------------------------------------
-- (질문 글, 질문 임베딩 기본 NULL, 참고자료 포함 여부, 개수)
-- 글자 검색: 질문 전체의 글자 유사도 + 단어 단위 일치(드문 단어에 더 큰 가중치). 임베딩이 없는 청크도 여기에 나온다.
-- 의미 검색: 질문 임베딩을 주면, 현재 본문으로 만든 임베딩(embedded_text_hash = embedding_input_hash)만 함께 쓴다.
-- 빈 질문은 결과가 없다. 질문 안의 % 와 _ 는 일반 글자로 다룬다(like 를 쓰지 않는다).
create function kb.search_chunks(
  p_query text,
  p_query_embedding extensions.vector default null,
  p_include_reference boolean default false,
  p_limit integer default 5)
returns table (
  chunk_id text, short_title text, text_original text, search_context text, info_type text, region text,
  source_id text, source_title text, publisher text, version_label text, locator text, official_url text,
  parent_section_id text, section_title text, relations jsonb, source_grade text, approval_status text,
  usable_as_fact boolean, warnings text[], same_text_chunk_ids text[], match_type text, score real)
language sql stable security definer set search_path = kb, extensions, pg_temp
as $$
  with q as (
    select lower(btrim(coalesce(p_query, ''))) as qtext
  ), tok as (
    select distinct btrim(t, '?!.,''"()[]{}~·:;…') as token
    from q, regexp_split_to_table(q.qtext, '\s+') as t
  ), tokens as (
    select token from tok where length(token) >= 2
  ), vis as (
    select c.chunk_id, c.short_title, c.text_original, c.search_context, c.info_type, c.region, c.source_id,
           c.locator, c.parent_section_id, c.source_grade, c.approval_status, c.order_no,
           lower(c.search_text) as stext,                                  -- 제목 + 원문 + 검색 보조 설명
           lower(c.short_title || ' ' || c.text_original) as otext,        -- 제목 + 원문
           lower(c.short_title) as ttext,                                  -- 제목
           g.usable_as_fact, g.warnings,
           case when p_query_embedding is not null and c.embedding is not null
                     and c.embedded_text_hash = c.embedding_input_hash
                then (1 - (c.embedding <=> p_query_embedding))::real end as sem
    from kb.knowledge_chunks c
    join kb.v_chunk_gate g on g.chunk_id = c.chunk_id
    where case when coalesce(p_include_reference, false) then g.visible_with_reference else g.visible_default end
      and (select qtext from q) <> ''
  ), tscore as (
    select v.chunk_id, t.token,
           -- 단어가 제목·원문에 그대로 있으면 1, 검색 보조 설명에만 있으면 0.85, 없으면 글자 유사도
           case when strpos(v.otext, t.token) > 0 then 1.0::real
                when strpos(v.stext, t.token) > 0 then 0.85::real
                else word_similarity(t.token, v.stext) end as s
    from vis v cross join tokens t
  ), idf as (
    -- 드문 단어일수록 큰 가중치. 어떤 청크에도 없는 단어도 분모에 남아 점수를 낮춘다.
    select ts.token, ln(1 + (select count(*) from vis)::real / (1 + count(*) filter (where ts.s >= 0.5)))::real as w
    from tscore ts group by ts.token
  ), wscore as (
    select ts.chunk_id, (sum(i.w * ts.s) / nullif(sum(i.w), 0))::real as s
    from tscore ts join idf i using (token) group by ts.chunk_id
  ), scored as (
    select v.*,
           -- 질문 전체가 그대로 있는 곳에 따라: 제목 1, 원문 0.97, 검색 보조 설명에만 0.9
           greatest(case when strpos(v.ttext, (select qtext from q)) > 0 then 1.0::real
                         when strpos(v.otext, (select qtext from q)) > 0 then 0.97::real
                         when strpos(v.stext, (select qtext from q)) > 0 then 0.9::real else 0::real end,
                    -- 그대로 있지 않으면 단어 일치와 글자 유사도를 합친 점수(최대 0.85 — 그대로 있는 경우보다 항상 아래)
                    0.85::real * (0.6::real * coalesce(w.s, 0) + 0.4::real * word_similarity((select qtext from q), v.stext)))::real as txt
    from vis v left join wscore w using (chunk_id)
  ), hits as (
    select s.*,
           case when s.sem is null then s.txt else (0.5::real * s.txt + 0.5::real * s.sem)::real end as score,
           case when s.sem is null then 'text' when s.txt >= 0.1 then 'text+semantic' else 'semantic' end as match_type,
           md5(regexp_replace(s.text_original, '\s', '', 'g')) as text_key
    from scored s
    -- 글자 검색 기준: 0.1 이상이면서 가장 높은 글자 점수의 35% 이상(질문이 어려울수록 기준도 낮아진다). 의미 검색은 0.5 이상.
    where (s.txt >= 0.1 and s.txt >= 0.35::real * (select max(x.txt) from scored x)) or coalesce(s.sem, 0) >= 0.5
  ), ranked as (
    -- 공백을 뺀 본문이 같은 청크(여러 패키지가 같은 원문 문장을 가진 경우)는 점수가 가장 높은 하나만 돌려준다.
    -- 합쳐지는 청크의 경고는 모두 모으고, 하나라도 확정 사실로 못 쓰면 false 로 둔다.
    select h.*,
           row_number() over (partition by h.text_key order by h.score desc, h.order_no, h.chunk_id) as rn,
           array_agg(h.chunk_id) over (partition by h.text_key) as same_ids,
           bool_and(h.usable_as_fact) over (partition by h.text_key) as all_usable,
           (select coalesce(array_agg(distinct w order by w), '{}'::text[])
              from hits h2 cross join lateral unnest(h2.warnings) as w
             where h2.text_key = h.text_key) as all_warnings
    from hits h
  )
  select r.chunk_id, r.short_title, r.text_original, r.search_context, r.info_type, r.region,
         r.source_id, s.title, s.publisher, s.version_label, r.locator, s.official_url,
         r.parent_section_id, sec.title,
         coalesce((select jsonb_agg(jsonb_build_object('relation', l.relation, 'chunk_id', l.to_chunk_id)
                                    order by l.relation, l.to_chunk_id)
                     from kb.chunk_links l join kb.v_chunk_gate g2 on g2.chunk_id = l.to_chunk_id
                    where l.from_chunk_id = r.chunk_id
                      and case when coalesce(p_include_reference, false) then g2.visible_with_reference else g2.visible_default end),
                  '[]'::jsonb),
         r.source_grade, r.approval_status, r.all_usable, r.all_warnings,
         array_remove(r.same_ids, r.chunk_id), r.match_type, r.score
  from ranked r
  join kb.source_documents s on s.source_id = r.source_id
  join kb.source_sections sec on sec.section_id = r.parent_section_id
  where r.rn = 1
  order by r.score desc, r.order_no, r.chunk_id      -- 점수가 같으면 원문에서 먼저 나오는 청크부터
  limit greatest(1, least(coalesce(p_limit, 5), 50));
$$;

-- 3. 문맥 조회: 자기 자신 + 연결 청크 + 같은 블록 ---------------------------------
-- 검색과 같은 필터를 쓴다. 기준 청크가 보이지 않으면(없는 ID, pending, 차단, 기본 조회에서의 참고·내부) 아무것도 돌려주지 않는다.
create function kb.chunk_context(p_chunk_id text, p_include_reference boolean default false)
returns table (
  relations text, chunk_id text, short_title text, text_original text, info_type text, region text,
  source_id text, source_title text, version_label text, locator text, official_url text,
  parent_section_id text, source_grade text, approval_status text, usable_as_fact boolean, warnings text[])
language sql stable security definer set search_path = kb, pg_temp
as $$
  with base as (
    select c.chunk_id, c.source_block_id
    from kb.knowledge_chunks c join kb.v_chunk_gate g on g.chunk_id = c.chunk_id
    where c.chunk_id = p_chunk_id
      and case when coalesce(p_include_reference, false) then g.visible_with_reference else g.visible_default end
  ), rel as (
    select b.chunk_id, 'self'::text as relation, 0 as ord from base b
    union all
    select l.to_chunk_id, l.relation, 1 from kb.chunk_links l join base b on b.chunk_id = l.from_chunk_id
    union all
    select c.chunk_id, 'same_block', 2 from kb.knowledge_chunks c join base b on b.source_block_id = c.source_block_id
     where c.chunk_id <> b.chunk_id
  )
  select string_agg(distinct r.relation, ',' order by r.relation), c.chunk_id, c.short_title, c.text_original,
         c.info_type, c.region, c.source_id, s.title, s.version_label, c.locator, s.official_url,
         c.parent_section_id, c.source_grade, c.approval_status, g.usable_as_fact, g.warnings
  from rel r
  join kb.knowledge_chunks c on c.chunk_id = r.chunk_id
  join kb.v_chunk_gate g on g.chunk_id = c.chunk_id
  join kb.source_documents s on s.source_id = c.source_id
  where case when coalesce(p_include_reference, false) then g.visible_with_reference else g.visible_default end
  group by c.chunk_id, c.short_title, c.text_original, c.info_type, c.region, c.source_id, s.title, s.version_label,
           c.locator, s.official_url, c.parent_section_id, c.source_grade, c.approval_status, g.usable_as_fact, g.warnings
  order by min(r.ord), c.chunk_id;
$$;

-- 4. 사용 가능 여부: 본문·제목은 돌려주지 않고 판정(ID·규칙 ID·경고 문구)만 알려 준다 ----------
create function kb.chunk_usability(p_chunk_id text)
returns table (chunk_id text, usable_as_fact boolean, usable_as_reference boolean, blocking_rules text[], warnings text[])
language sql stable security definer set search_path = kb, pg_temp
as $$
  select g.chunk_id, g.usable_as_fact, g.visible_with_reference, g.block_rules || g.fact_block_rules, g.warnings
  from kb.v_chunk_gate g
  where g.chunk_id = p_chunk_id;
$$;

-- 5. 전역 지시: 검색 결과와 무관하게 에이전트가 매 답변 전에 시스템 지침에 넣어야 하는 규칙 ------
-- p_md_id 를 주면 kb 전체 지시 + 그 MD 패키지의 지시만, 주지 않으면 모든 전역 지시를 돌려준다.
create function kb.global_directives(p_md_id text default null)
returns table (rule_id text, rule_text text, rule_scope text, applies_scope text, scope_md_id text)
language sql stable security definer set search_path = kb, pg_temp
as $$
  select r.rule_id, r.rule_text, r.rule_scope, r.applies_scope, r.scope_md_id
  from kb.operating_rules r
  where r.apply_mode = 'global'
    and (p_md_id is null or r.scope_md_id is null or r.scope_md_id = p_md_id)
  order by r.rule_id;
$$;

-- 6. 내보내기 뷰: 에이전트 표(daesatu.knowledge_chunks)로 옮길 때 쓴다 -----------------
-- approved 이고 차단되지 않은 청크만. 같은 본문은 한 번만(chunk_id 가 가장 앞인 것) 내보내고 경고는 모두 모은다.
-- 임베딩은 담지 않는다 — 적재 후 앱의 임베딩 단계가 필요하다.
create view kb.v_daesatu_export with (security_invoker = true) as
with ok as (
  select c.chunk_id, c.source_id, c.short_title, c.order_no, c.text_original, c.region, c.locator, c.source_grade,
         g.usable_as_fact, g.warnings, md5(regexp_replace(c.text_original, '\s', '', 'g')) as text_key
  from kb.knowledge_chunks c join kb.v_chunk_gate g on g.chunk_id = c.chunk_id
  where g.visible_default
), grp as (
  select o.text_key, min(o.chunk_id) as chunk_id, bool_and(o.usable_as_fact) as usable_as_fact,
         array_agg(o.chunk_id order by o.chunk_id) as all_ids,
         (select coalesce(array_agg(distinct w order by w), '{}'::text[])
            from ok o2 cross join lateral unnest(o2.warnings) as w where o2.text_key = o.text_key) as warnings
  from ok o group by o.text_key
)
select 'kb:' || o.chunk_id as id,
       'kb/' || o.region || '/' || s.source_id as source,
       s.title as file,
       o.short_title as heading,
       o.order_no as seq,
       o.text_original || E'\n[출처] ' || s.title || ' / ' || s.publisher
         || coalesce(' / ' || s.official_url, '') || ' / ' || o.locator as text,
       o.chunk_id,
       o.region,
       g.warnings,
       g.usable_as_fact,
       s.source_id,
       s.title as source_title,
       s.publisher,
       s.official_url,
       s.version_label,
       o.locator,
       o.source_grade,
       array_remove(g.all_ids, o.chunk_id) as same_text_chunk_ids
from grp g
join ok o on o.chunk_id = g.chunk_id
join kb.source_documents s on s.source_id = o.source_id;

-- 7. 설명(뷰·함수를 다시 만들 때마다 함께 다시 단다) --------------------------------
comment on view kb.v_chunk_gate is '청크별 승인 상태·차단·경고 판정. 모든 조회 함수와 내보내기 뷰가 함께 쓰는 필터';
comment on view kb.v_daesatu_export is '에이전트 표로 옮기는 내보내기 뷰. approved 이고 차단되지 않은 청크만, 같은 본문은 한 번만';
comment on function kb.search_chunks(text, extensions.vector, boolean, integer) is '청크 검색(글자 검색 + 선택적 의미 검색). 기본은 approved 만';
comment on function kb.chunk_context(text, boolean) is '청크의 연결 청크·같은 블록 청크 조회. 검색과 같은 필터';
comment on function kb.chunk_usability(text) is '청크를 사실·참고로 쓸 수 있는지와 걸린 규칙. 본문은 돌려주지 않음';
comment on function kb.global_directives(text) is '검색 결과와 무관하게 항상 지켜야 하는 답변 지시 목록';
comment on column kb.v_chunk_gate.chunk_id is '청크 ID';
comment on column kb.v_chunk_gate.approval_status is '승인 상태';
comment on column kb.v_chunk_gate.block_rules is '이 청크를 차단하는 규칙 ID 목록(없으면 빈 배열)';
comment on column kb.v_chunk_gate.fact_block_rules is '이 청크를 확정 사실로 쓰지 못하게 하는 규칙 ID 목록';
comment on column kb.v_chunk_gate.warnings is '답변과 함께 전달할 경고 문구 목록(규칙 ID: 문구)';
comment on column kb.v_chunk_gate.is_blocked is '차단 규칙에 걸렸는지';
comment on column kb.v_chunk_gate.usable_as_fact is '확정 사실로 쓸 수 있는지(approved 이고 차단·사실 차단 규칙에 걸리지 않음)';
comment on column kb.v_chunk_gate.visible_default is '기본 조회에 보이는지(approved 이고 차단되지 않음)';
comment on column kb.v_chunk_gate.visible_with_reference is '참고 포함 조회에 보이는지(approved·reference_only·internal 이고 차단되지 않음)';
comment on column kb.v_daesatu_export.id is '에이전트 표의 행 ID(kb: + 청크 ID)';
comment on column kb.v_daesatu_export.source is '에이전트 표의 출처 칸(kb/지역/원문 ID)';
comment on column kb.v_daesatu_export.file is '원문 제목(에이전트 표의 file 칸)';
comment on column kb.v_daesatu_export.heading is '청크 제목(에이전트 표의 heading 칸)';
comment on column kb.v_daesatu_export.seq is '원문 안에서의 순서';
comment on column kb.v_daesatu_export.text is '청크 본문 뒤에 [출처] 줄을 붙인 글';
comment on column kb.v_daesatu_export.chunk_id is '청크 ID';
comment on column kb.v_daesatu_export.region is '지역 코드';
comment on column kb.v_daesatu_export.warnings is '답변과 함께 전달할 경고 문구 목록(본문이 같은 청크의 경고를 모두 모음)';
comment on column kb.v_daesatu_export.usable_as_fact is '확정 사실로 쓸 수 있는지(본문이 같은 청크 중 하나라도 못 쓰면 false)';
comment on column kb.v_daesatu_export.source_id is '원문 ID';
comment on column kb.v_daesatu_export.source_title is '원문 제목';
comment on column kb.v_daesatu_export.publisher is '발행 기관';
comment on column kb.v_daesatu_export.official_url is '원문 주소';
comment on column kb.v_daesatu_export.version_label is '원문 버전 표시';
comment on column kb.v_daesatu_export.locator is '원문 안의 위치';
comment on column kb.v_daesatu_export.source_grade is '출처 등급';
comment on column kb.v_daesatu_export.same_text_chunk_ids is '본문이 같아 이 행으로 합쳐진 다른 청크 ID 목록';

-- 8. 권한 -------------------------------------------------------------------
-- 함수: PUBLIC·anon 은 실행할 수 없다. 로그인 사용자(authenticated)와 service_role 만 실행한다.
-- 뷰: anon·authenticated 는 읽을 수 없다. service_role 만 읽는다.
revoke all on function kb.search_chunks(text, extensions.vector, boolean, integer) from public, anon;
revoke all on function kb.chunk_context(text, boolean) from public, anon;
revoke all on function kb.chunk_usability(text) from public, anon;
revoke all on function kb.global_directives(text) from public, anon;
grant execute on function kb.search_chunks(text, extensions.vector, boolean, integer) to authenticated, service_role;
grant execute on function kb.chunk_context(text, boolean) to authenticated, service_role;
grant execute on function kb.chunk_usability(text) to authenticated, service_role;
grant execute on function kb.global_directives(text) to authenticated, service_role;

revoke all on kb.v_chunk_gate, kb.v_daesatu_export from public, anon, authenticated;
grant select on kb.v_chunk_gate, kb.v_daesatu_export to service_role;

commit;
