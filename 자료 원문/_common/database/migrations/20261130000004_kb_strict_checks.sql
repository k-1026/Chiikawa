-- kb 원문 DB v2 — 제약 보강 (공통 마이그레이션 4). 1~3번 파일 다음에 실행한다.
-- 독립 검증(2026-11-30, 커밋 5deaf94 대상)에서 나온 허점을 막는다. 있는 제약은 그대로 두고 더한다.
--   1) 글자 컬럼에 공백류(스페이스·탭·줄바꿈·U+00A0·U+3000)만 있는 값을 거부한다(빈 문자열 포함). 값이 없으면 NULL 로 둔다.
--   2) 계층의 단계를 강제한다: 블록의 부모는 절, 절의 부모는 문서, 청크의 상위 절은 절 단계, 원문 블록은 블록 단계.
--      (자기 자신을 부모로 두는 것도 단계가 달라야 하므로 함께 막힌다)
--   3) 조건 규칙의 match_value 가 그 컬럼의 허용값인지 확인한다(지역·원문 ID 는 FK).
--   4) 임베딩·모델명·해시는 셋 다 있거나 셋 다 없어야 한다.
-- 재실행 안전: 컬럼은 add column if not exists, 제약은 이름으로 존재를 확인한 뒤 더한다. 데이터를 지우지 않는다.

begin;

-- 1. 공백만 있는 값 거부 --------------------------------------------------------
-- kb 의 모든 표에서 직접 값을 넣는 text 컬럼마다 "<표>_<컬럼>_not_blank" 제약을 단다.
do $$
declare r record;
begin
  for r in
    select c.relname as t, a.attname as col
    from pg_attribute a join pg_class c on c.oid = a.attrelid
    where c.relnamespace = 'kb'::regnamespace and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped
      and a.atttypid = 'text'::regtype and a.attgenerated = ''
    order by 1, 2
  loop
    if not exists (select 1 from pg_constraint k where k.conrelid = format('kb.%I', r.t)::regclass
                     and k.conname = left(r.t || '_' || r.col, 53) || '_not_blank') then
      execute format('alter table kb.%I add constraint %I check (%I is null or %I !~ ''^[\s 　]*$'')',
                     r.t, left(r.t || '_' || r.col, 53) || '_not_blank', r.col, r.col);
    end if;
  end loop;
end $$;

-- 2. 계층 단계 ----------------------------------------------------------------
-- 부모가 가져야 하는 단계(블록 → 절, 절 → 문서). 문서는 부모가 없다.
alter table kb.source_sections add column if not exists parent_level text
  generated always as (case level when 'block' then 'section' when 'section' then 'document' end) stored;
alter table kb.knowledge_chunks add column if not exists parent_level text generated always as ('section') stored;
alter table kb.knowledge_chunks add column if not exists block_level text generated always as ('block') stored;

do $$
begin
  if not exists (select 1 from pg_constraint where conrelid = 'kb.source_sections'::regclass and conname = 'source_sections_id_source_level_uq') then
    alter table kb.source_sections add constraint source_sections_id_source_level_uq unique (section_id, source_id, level);
  end if;
  if not exists (select 1 from pg_constraint where conrelid = 'kb.source_sections'::regclass and conname = 'source_sections_parent_level_fk') then
    alter table kb.source_sections add constraint source_sections_parent_level_fk
      foreign key (parent_section_id, source_id, parent_level) references kb.source_sections(section_id, source_id, level);
  end if;
  if not exists (select 1 from pg_constraint where conrelid = 'kb.knowledge_chunks'::regclass and conname = 'knowledge_chunks_parent_level_fk') then
    alter table kb.knowledge_chunks add constraint knowledge_chunks_parent_level_fk
      foreign key (parent_section_id, source_id, parent_level) references kb.source_sections(section_id, source_id, level);
  end if;
  if not exists (select 1 from pg_constraint where conrelid = 'kb.knowledge_chunks'::regclass and conname = 'knowledge_chunks_block_level_fk') then
    alter table kb.knowledge_chunks add constraint knowledge_chunks_block_level_fk
      foreign key (source_block_id, source_id, block_level) references kb.source_sections(section_id, source_id, level);
  end if;
end $$;
create index if not exists source_sections_parent_level_idx on kb.source_sections(parent_section_id, source_id, parent_level);
create index if not exists knowledge_chunks_parent_level_idx on kb.knowledge_chunks(parent_section_id, source_id, parent_level);
create index if not exists knowledge_chunks_block_level_idx on kb.knowledge_chunks(source_block_id, source_id, block_level);

-- 3. 조건 규칙의 값 -------------------------------------------------------------
alter table kb.operating_rules add column if not exists match_region text
  generated always as (case when match_column = 'region' then match_value end) stored;
alter table kb.operating_rules add column if not exists match_source_id text
  generated always as (case when match_column = 'source_id' then match_value end) stored;
do $$
begin
  if not exists (select 1 from pg_constraint where conrelid = 'kb.operating_rules'::regclass and conname = 'operating_rules_match_region_fk') then
    alter table kb.operating_rules add constraint operating_rules_match_region_fk
      foreign key (match_region) references kb.regions(region);
  end if;
  if not exists (select 1 from pg_constraint where conrelid = 'kb.operating_rules'::regclass and conname = 'operating_rules_match_source_fk') then
    alter table kb.operating_rules add constraint operating_rules_match_source_fk
      foreign key (match_source_id) references kb.source_documents(source_id);
  end if;
  if not exists (select 1 from pg_constraint where conrelid = 'kb.operating_rules'::regclass and conname = 'operating_rules_match_value_chk') then
    alter table kb.operating_rules add constraint operating_rules_match_value_chk check (
      match_column is null
      or match_column in ('region', 'source_id')
      or (match_column = 'source_grade'    and match_value in ('S','A','B','D','E','U'))
      or (match_column = 'approval_status' and match_value in ('approved','reference_only','internal','pending'))
      or (match_column = 'info_type'       and match_value in ('fact','rule','condition','exception','figure','procedure','example'))
      or (match_column = 'text_check'      and match_value in ('verified_in_stored_original','verified_in_snapshot_not_stored',
                                                               'reported_by_aside_not_stored','not_found_in_original','not_checked')));
  end if;
end $$;
create index if not exists operating_rules_match_region_idx on kb.operating_rules(match_region);
create index if not exists operating_rules_match_source_idx on kb.operating_rules(match_source_id);

-- 4. 임베딩: 셋 다 있거나 셋 다 없거나 --------------------------------------------
do $$
begin
  if not exists (select 1 from pg_constraint where conrelid = 'kb.knowledge_chunks'::regclass and conname = 'knowledge_chunks_embedding_all_or_none_chk') then
    alter table kb.knowledge_chunks add constraint knowledge_chunks_embedding_all_or_none_chk check (
      (embedding is null) = (embedding_model is null) and (embedding is null) = (embedded_text_hash is null));
  end if;
end $$;

-- 5. 새 컬럼 설명 ---------------------------------------------------------------
comment on column kb.source_sections.parent_level is '부모가 가져야 하는 단계(블록 → section, 절 → document). DB 가 계산';
comment on column kb.knowledge_chunks.parent_level is '상위 절이 가져야 하는 단계(항상 section). DB 가 계산';
comment on column kb.knowledge_chunks.block_level is '원문 블록이 가져야 하는 단계(항상 block). DB 가 계산';
comment on column kb.operating_rules.match_region is '조건 컬럼이 region 일 때의 조건 값(코드표 FK 용). DB 가 계산';
comment on column kb.operating_rules.match_source_id is '조건 컬럼이 source_id 일 때의 조건 값(원문 FK 용). DB 가 계산';

commit;
