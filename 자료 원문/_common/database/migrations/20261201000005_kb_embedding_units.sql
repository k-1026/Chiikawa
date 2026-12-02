-- kb 원문 DB v2 — 임베딩 묶음(embedding_units)과 묶음 검색 함수 (공통 마이그레이션 5). 1~4번 파일 다음에 실행한다.
-- 청크(kb.knowledge_chunks)는 그대로 두고, 같은 원문 블록·같은 승인 상태의 청크를 묶은 단위에 임베딩을 단다.
-- 데이터는 output/rag/build_embedding_units.py 가 만든 upsert SQL(또는 JSONL)로 service_role 이 넣는다.
-- 재실행 안전: create ... if not exists, 제약은 이름으로 존재 확인 뒤 추가, 함수는 create or replace.
-- 데이터를 지우는 문장(delete·truncate·drop)은 없다.
-- 권한은 1·2번 파일과 같은 규칙: 표는 service_role 만 읽기·쓰기(삭제 권한 없음), anon 은 아무것도 못 함,
--   로그인 사용자(authenticated)는 security definer 검색 함수로만 읽는다.
-- 차원 768: 1번 파일 kb.knowledge_chunks.embedding 과 같은 값. 다른 모델을 쓰면 두 곳을 함께 바꾼다.

begin;

create schema if not exists extensions;
create extension if not exists vector with schema extensions;

-- 1. 표 ----------------------------------------------------------------------
create table if not exists kb.embedding_units (
  unit_id             text primary key check (unit_id ~ '^EMB-.+-[0-9]{2}$'),
  source_id           text not null references kb.source_documents(source_id),
  source_block_id     text not null,
  chunk_ids           text[] not null check (cardinality(chunk_ids) >= 1),
  -- 청크마다 md5(short_title || E'\n' || text_original) — knowledge_chunks.embedding_input_hash 와 같은 식, chunk_ids 와 같은 순서
  chunk_input_hashes  text[] not null,
  approval_status     text not null check (approval_status in ('approved','reference_only','internal')),  -- pending 은 묶지 않음
  embed_text          text not null check (btrim(embed_text) <> ''),
  char_count          integer not null check (char_count > 0),
  embed_text_hash     text not null check (embed_text_hash ~ '^[0-9a-f]{32}$'),
  model               text,
  embedding           extensions.vector(768),
  created_at          timestamptz not null default now(),
  -- 원문 블록은 같은 원문의 블록 단계여야 한다(4번 파일의 (section_id, source_id, level) 고유키).
  block_level         text generated always as ('block') stored,
  constraint embedding_units_block_fk foreign key (source_block_id, source_id, block_level)
    references kb.source_sections(section_id, source_id, level),
  constraint embedding_units_hashes_len_chk check (cardinality(chunk_input_hashes) = cardinality(chunk_ids)),
  constraint embedding_units_model_chk check ((embedding is null) = (model is null)),
  constraint embedding_units_model_not_blank check (model is null or btrim(model) <> '')
);

create index if not exists embedding_units_source_idx on kb.embedding_units(source_id);
create index if not exists embedding_units_chunks_idx on kb.embedding_units using gin (chunk_ids);
create index if not exists embedding_units_hnsw_idx on kb.embedding_units
  using hnsw (embedding extensions.vector_cosine_ops) where embedding is not null;

comment on table kb.embedding_units is '임베딩 묶음: 같은 원문 블록·같은 승인 상태의 청크를 order_no 순으로 묶은 단위(청크는 다시 자르지 않음)';
comment on column kb.embedding_units.chunk_ids is '묶음에 든 청크 ID(원문 순서). 답변 근거는 이 청크들로 단다';
comment on column kb.embedding_units.chunk_input_hashes is '묶을 때의 청크 입력 해시. 지금 청크와 다르면 검색에서 빠진다';
comment on column kb.embedding_units.embed_text is '임베딩 입력: 원문 제목 + 블록 제목 + 청크별(제목 + 검색 보조 설명 + 원문)';
comment on column kb.embedding_units.unit_id is '묶음 ID: EMB-<원문 블록 ID>-<두 자리 번호>. 같은 입력이면 항상 같은 값';
comment on column kb.embedding_units.source_id is '묶음이 나온 원문 (kb.source_documents)';
comment on column kb.embedding_units.source_block_id is '묶음이 나온 원문 블록 (kb.source_sections, 블록 단계)';
comment on column kb.embedding_units.approval_status is '묶음 안 청크의 승인 상태 (approved / reference_only / internal, pending 은 묶지 않음)';
comment on column kb.embedding_units.char_count is 'embed_text 글자 수';
comment on column kb.embedding_units.embed_text_hash is 'embed_text 의 md5. 임베딩 입력이 바뀌었는지 확인용';
comment on column kb.embedding_units.embedding is '임베딩 벡터(768차원). 모델을 정해 만들기 전에는 NULL';
comment on column kb.embedding_units.created_at is '행을 만든 시각';
comment on column kb.embedding_units.block_level is '외래키용 고정값 block (source_block_id 가 블록 단계인지 확인)';
comment on column kb.embedding_units.model is '임베딩 모델 이름(레코드마다 기록). 임베딩이 없으면 NULL';

alter table kb.embedding_units enable row level security;

-- 2. 묶음 검색 ------------------------------------------------------------------
-- (질문 임베딩, 참고자료 포함 여부, 개수). 기본은 approved 묶음만.
-- 묶음의 모든 청크가 (1) 지금 DB에 있고 (2) 2번 파일 kb.v_chunk_gate 에서 보이며(차단·pending 아님)
--   (3) 묶을 때와 본문·제목이 같을 때만 돌려준다. 하나라도 어긋나면 그 묶음은 빠진다.
-- 사실로 쓸 수 있는지·경고는 청크별 판정을 모은다(하나라도 못 쓰면 false).
create or replace function kb.search_units(
  p_query_embedding extensions.vector,
  p_include_reference boolean default false,
  p_k integer default 5)
returns table (
  unit_id text, source_id text, source_title text, source_block_id text, block_title text,
  chunk_ids text[], approval_status text, usable_as_fact boolean, warnings text[],
  embed_text text, model text, similarity real)
language sql stable security definer set search_path = kb, extensions, pg_temp
as $$
  with cand as (
    select u.*
    from kb.embedding_units u
    where p_query_embedding is not null
      and u.embedding is not null
      and u.approval_status = any (case when coalesce(p_include_reference, false)
                                        then array['approved','reference_only','internal']
                                        else array['approved'] end)
  ), chk as (
    select c.unit_id,
           count(k.chunk_id) = cardinality(c.chunk_ids)                                   as all_exist,
           bool_and(coalesce(case when coalesce(p_include_reference, false)
                                  then g.visible_with_reference else g.visible_default end, false)) as all_visible,
           bool_and(coalesce(k.embedding_input_hash = c.chunk_input_hashes[x.ord], false)) as all_current,
           bool_and(coalesce(g.usable_as_fact, false))                                    as usable,
           (select coalesce(array_agg(distinct w order by w), '{}'::text[])
              from kb.v_chunk_gate g2 cross join lateral unnest(g2.warnings) w
             where g2.chunk_id = any (c.chunk_ids))                                       as warns
    from cand c
    cross join lateral unnest(c.chunk_ids) with ordinality as x(chunk_id, ord)
    left join kb.knowledge_chunks k on k.chunk_id = x.chunk_id
    left join kb.v_chunk_gate g on g.chunk_id = x.chunk_id
    group by c.unit_id, c.chunk_ids
  )
  select c.unit_id, c.source_id, s.title, c.source_block_id, sec.title,
         c.chunk_ids, c.approval_status, h.usable, h.warns,
         c.embed_text, c.model, (1 - (c.embedding <=> p_query_embedding))::real as similarity
  from cand c
  join chk h on h.unit_id = c.unit_id
  join kb.source_documents s on s.source_id = c.source_id
  join kb.source_sections sec on sec.section_id = c.source_block_id
  where h.all_exist and h.all_visible and h.all_current
  order by c.embedding <=> p_query_embedding, c.unit_id
  limit greatest(1, least(coalesce(p_k, 5), 50));
$$;

comment on function kb.search_units(extensions.vector, boolean, integer) is
  '임베딩 묶음 의미 검색. 기본 approved 만, 결과에 chunk_ids 포함. 막힌·pending·본문이 바뀐 청크가 든 묶음은 제외';

-- 3. 적재 검증용 함수(service_role 전용): chunk_ids 가 모두 있는지, 묶음 안 승인 상태가 청크와 같은지 ---------
create or replace function kb.check_embedding_units()
returns table (unit_id text, problem text)
language sql stable security definer set search_path = kb, pg_temp
as $$
  select u.unit_id, 'missing chunk: ' || x.chunk_id
  from kb.embedding_units u cross join lateral unnest(u.chunk_ids) x(chunk_id)
  where not exists (select 1 from kb.knowledge_chunks k where k.chunk_id = x.chunk_id)
  union all
  select u.unit_id, 'status mismatch: ' || k.chunk_id || ' is ' || k.approval_status
  from kb.embedding_units u cross join lateral unnest(u.chunk_ids) x(chunk_id)
  join kb.knowledge_chunks k on k.chunk_id = x.chunk_id
  where k.approval_status <> u.approval_status
  union all
  select u.unit_id, 'other source/block: ' || k.chunk_id
  from kb.embedding_units u cross join lateral unnest(u.chunk_ids) x(chunk_id)
  join kb.knowledge_chunks k on k.chunk_id = x.chunk_id
  where k.source_id <> u.source_id or k.source_block_id <> u.source_block_id
  union all
  select k.chunk_id, 'chunk in more than one unit'
  from kb.embedding_units u cross join lateral unnest(u.chunk_ids) x(chunk_id)
  join kb.knowledge_chunks k on k.chunk_id = x.chunk_id
  group by k.chunk_id having count(*) > 1;
$$;

comment on function kb.check_embedding_units() is '적재 뒤 검증: 결과가 0행이면 정상';

-- 4. 권한 ----------------------------------------------------------------------
revoke all on kb.embedding_units from public, anon, authenticated;
grant select, insert, update on kb.embedding_units to service_role;

revoke all on function kb.search_units(extensions.vector, boolean, integer) from public, anon;
grant execute on function kb.search_units(extensions.vector, boolean, integer) to authenticated, service_role;

revoke all on function kb.check_embedding_units() from public, anon, authenticated;
grant execute on function kb.check_embedding_units() to service_role;

commit;
