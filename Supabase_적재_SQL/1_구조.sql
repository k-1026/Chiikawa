-- kb 원문 DB — Supabase 적재용 SQL (만든 날 2026-12-01, 저장소 커밋 11ec8b5)
-- 이 파일은 `자료 원문/_common/database/migrations/` 의 마이그레이션과 `자료 원문/*_원문DB/data/*.csv` 에서 자동으로 만든 것입니다.
-- 기준은 마이그레이션 파일과 CSV 입니다. 내용을 고칠 때는 이 파일이 아니라 그쪽을 고친 뒤 다시 만드세요.
-- 다시 실행해도 안전합니다(구조는 재실행 안전, 데이터는 이미 있는 행을 건너뜀). 기존 행을 지우거나 바꾸지 않습니다.
-- 임베딩 컬럼은 비어 있습니다(적재 후 임베딩 생성 필요). 원문 파일(originals/)은 이 SQL 에 들어 있지 않습니다.

-- ===== 20261130000001_kb_tables.sql =====
-- kb 원문 DB v2 — 표·제약·인덱스·설명·표 권한 (공통 마이그레이션 1/3)
-- 대상: Supabase Postgres. 별도 스키마 kb 를 쓰고 public·daesatu 표는 건드리지 않는다.
-- 재실행 안전: 이 파일만, 앞의 일부만, 전체를 여러 번 실행해도 결과가 같다.
-- 데이터를 지우는 문장(delete·truncate·drop table·drop column·drop schema)은 없다.
-- 표 권한은 이 파일에서 처음부터 닫힌 상태로 만든다. 함수·뷰와 그 권한은 2번 파일에만 있다.
-- 앞으로 컬럼·제약을 바꿀 때는 이 파일을 고치지 말고 새 번호의 파일에서
--   alter table ... add column if not exists / 이름 있는 제약의 존재 확인 후 추가 로 처리한다.

begin;

-- 0. 사전 확인 ---------------------------------------------------------------
do $$
declare v_schema text;
begin
  -- 확장이 이미 다른 스키마에 설치돼 있으면 함수 search_path 가 맞지 않으므로 멈춘다.
  select n.nspname into v_schema from pg_extension e join pg_namespace n on n.oid = e.extnamespace where e.extname = 'pg_trgm';
  if v_schema is not null and v_schema <> 'extensions' then
    raise exception 'kb: pg_trgm 확장이 "%" 스키마에 설치돼 있습니다. extensions 스키마로 옮긴 뒤 다시 실행하세요 (alter extension pg_trgm set schema extensions).', v_schema;
  end if;
  select n.nspname into v_schema from pg_extension e join pg_namespace n on n.oid = e.extnamespace where e.extname = 'vector';
  if v_schema is not null and v_schema <> 'extensions' then
    raise exception 'kb: vector 확장이 "%" 스키마에 설치돼 있습니다. extensions 스키마로 옮긴 뒤 다시 실행하세요 (alter extension vector set schema extensions).', v_schema;
  end if;
  -- 옛 v1 구조(패키지별 마이그레이션 001~005)가 있으면 create table if not exists 가 컬럼을 고치지 못하므로 멈춘다.
  if exists (select 1 from information_schema.columns where table_schema = 'kb'
             and (table_name, column_name) in (('operating_rules','target_chunk_ids'), ('knowledge_chunks','related_chunk_ids'),
                                               ('review_issues','claim_ids'), ('review_issues','source_ids'))) then
    raise exception 'kb: 옛 v1 구조의 kb 표가 있습니다. 이 마이그레이션은 빈 DB 또는 v2 구조에만 적용합니다. 기존 데이터를 보존하는 업그레이드 마이그레이션을 먼저 만들어 적용하세요.';
  end if;
end $$;

create schema if not exists extensions;
create extension if not exists pg_trgm with schema extensions;
create extension if not exists vector with schema extensions;
create schema if not exists kb;

-- 1. 코드표(허용값을 데이터로 관리. 값은 _common/database/codes/*.csv 에서 적재) ------
create table if not exists kb.regions (
  region      text primary key check (btrim(region) <> ''),
  description text not null check (btrim(description) <> '')
);
create table if not exists kb.issue_types (
  issue_type  text primary key check (issue_type ~ '^[a-z][a-z0-9_]*$'),
  description text not null check (btrim(description) <> '')
);
create table if not exists kb.rule_scopes (
  rule_scope  text primary key check (rule_scope ~ '^[a-z][a-z0-9_]*$'),
  description text not null check (btrim(description) <> '')
);

-- 2. 원문 문서 ---------------------------------------------------------------
create table if not exists kb.source_documents (
  source_id             text primary key check (btrim(source_id) <> ''),
  title                 text not null check (btrim(title) <> ''),
  publisher             text not null check (btrim(publisher) <> ''),
  doc_type              text not null check (doc_type in ('user_authored','official_web','official_attachment','open_data',
                                                          'statistics','law','press_release','news')),
  source_grade          text not null check (source_grade in ('S','A','B','D','E','U')),
  official_url          text,
  direct_attachment_url text,
  published_date        date,
  published_date_basis  text,
  effective_period      text,
  version_label         text,
  accessed_at           date,
  retrieval_method      text not null check (btrim(retrieval_method) <> ''),
  original_status       text not null check (original_status in ('stored','url_only_copyright','not_retrieved')),
  original_file_path    text,
  original_sha256       text check (original_sha256 ~ '^[0-9a-f]{64}$'),
  storage_object_path   text,
  approval_status       text not null check (approval_status in ('approved','reference_only','internal','pending')),
  rights_note           text,
  revision_check        text,
  notes                 text,
  loaded_at             timestamptz not null default now(),
  constraint source_documents_stored_chk check (original_status <> 'stored' or (original_file_path is not null and original_sha256 is not null)),
  constraint source_documents_id_grade_uq unique (source_id, source_grade)
);

-- 3. MD 문서 -----------------------------------------------------------------
create table if not exists kb.md_documents (
  md_id            text primary key check (btrim(md_id) <> ''),
  repo_path        text not null check (btrim(repo_path) <> ''),
  git_branch       text not null check (btrim(git_branch) <> ''),
  last_commit_sha  text not null check (last_commit_sha ~ '^[0-9a-f]{40}$'),
  branch_head_sha  text check (branch_head_sha ~ '^[0-9a-f]{40}$'),
  git_blob_sha     text check (git_blob_sha ~ '^[0-9a-f]{40}$'),
  file_sha256      text check (file_sha256 ~ '^[0-9a-f]{64}$'),
  title            text not null check (btrim(title) <> ''),
  written_date     date,
  md_version       text,
  source_id        text references kb.source_documents(source_id),
  notes            text,
  loaded_at        timestamptz not null default now()
);
create index if not exists md_documents_source_idx on kb.md_documents(source_id);

-- 4. 원문 계층: 문서(document) → 절(section) → 블록(block) --------------------
create table if not exists kb.source_sections (
  section_id         text primary key check (btrim(section_id) <> ''),
  source_id          text not null references kb.source_documents(source_id),
  parent_section_id  text,
  level              text not null check (level in ('document','section','block')),
  order_no           integer not null,
  title              text not null check (btrim(title) <> ''),
  block_type         text check (block_type in ('list','paragraph','card','table','table_row','footer','sentence','meta',
                                                'md_text','footnote','article','rule','example')),
  locator            text,
  constraint source_sections_root_chk check ((level = 'document') = (parent_section_id is null)),
  constraint source_sections_id_source_uq unique (section_id, source_id),
  -- 부모 절은 같은 원문에 속해야 한다.
  constraint source_sections_parent_same_source_fk foreign key (parent_section_id, source_id)
    references kb.source_sections(section_id, source_id)
);
create index if not exists source_sections_source_idx on kb.source_sections(source_id);
create index if not exists source_sections_parent_idx on kb.source_sections(parent_section_id, source_id);

-- 5. 최소 의미 청크 -----------------------------------------------------------
create table if not exists kb.knowledge_chunks (
  chunk_id              text primary key check (btrim(chunk_id) <> ''),
  source_id             text not null,
  md_id                 text references kb.md_documents(md_id),
  parent_section_id     text not null,
  source_block_id       text not null,
  order_no              integer not null,
  info_type             text not null check (info_type in ('fact','rule','condition','exception','figure','procedure','example')),
  region                text not null references kb.regions(region),
  short_title           text not null check (btrim(short_title) <> ''),
  text_original         text not null check (btrim(text_original) <> ''),
  text_is_excerpt       boolean not null,
  text_format           text not null check (text_format in ('text','lines')),
  search_context        text,
  summary               text,
  author_interpretation text,
  applies_to            text,
  condition_text        text,
  period_text           text,
  locator               text not null check (btrim(locator) <> ''),
  source_grade          text not null check (source_grade in ('S','A','B','D','E','U')),
  text_check            text not null check (text_check in ('verified_in_stored_original','verified_in_snapshot_not_stored',
                                                            'reported_by_aside_not_stored','not_found_in_original','not_checked')),
  verification_status   text not null check (verification_status in ('verified','aside_reported','unverified')),
  approval_status       text not null check (approval_status in ('approved','reference_only','internal','pending')),
  version               text not null check (btrim(version) <> ''),
  char_count            integer not null check (char_count > 0),
  -- 임베딩: 적재 때는 비워 둔다. 앱의 임베딩 단계가 embedding·embedding_model·embedded_text_hash 를 함께 채운다.
  embedding             extensions.vector(768),
  embedding_model       text,
  embedded_text_hash    text,
  -- 임베딩 입력(제목 + 줄바꿈 + 원문)의 현재 해시. 본문이나 제목이 바뀌면 값이 바뀌어 옛 임베딩이 검색에서 빠진다.
  embedding_input_hash  text generated always as (md5(short_title || E'\n' || text_original)) stored,
  search_text           text generated always as (short_title || ' ' || text_original || ' ' || coalesce(search_context,'')) stored,
  loaded_at             timestamptz not null default now(),
  -- 청크의 등급은 원문 문서의 등급과 같아야 한다(원문 등급이 바뀌면 함께 바뀐다).
  constraint knowledge_chunks_source_grade_fk foreign key (source_id, source_grade)
    references kb.source_documents(source_id, source_grade) on update cascade,
  -- 상위 절과 원문 블록은 청크와 같은 원문에 속해야 한다.
  constraint knowledge_chunks_parent_same_source_fk foreign key (parent_section_id, source_id)
    references kb.source_sections(section_id, source_id),
  constraint knowledge_chunks_block_same_source_fk foreign key (source_block_id, source_id)
    references kb.source_sections(section_id, source_id),
  -- 승인 조건: 공식 등급(S·A)이고 보관 원문에서 글자 그대로 확인한 것만 approved.
  constraint knowledge_chunks_approved_chk check (approval_status <> 'approved'
    or (source_grade in ('S','A') and text_check = 'verified_in_stored_original')),
  constraint knowledge_chunks_embedding_chk check (
    (embedding is null and embedding_model is null and embedded_text_hash is null)
    or (embedding is not null and btrim(embedding_model) <> '' and embedded_text_hash ~ '^[0-9a-f]{32}$'))
);
create index if not exists knowledge_chunks_source_idx on kb.knowledge_chunks(source_id, source_grade);
create index if not exists knowledge_chunks_md_idx on kb.knowledge_chunks(md_id);
create index if not exists knowledge_chunks_parent_idx on kb.knowledge_chunks(parent_section_id, source_id);
create index if not exists knowledge_chunks_block_idx on kb.knowledge_chunks(source_block_id, source_id);
create index if not exists knowledge_chunks_region_idx on kb.knowledge_chunks(region);
create index if not exists knowledge_chunks_trgm_idx on kb.knowledge_chunks using gin (search_text extensions.gin_trgm_ops);

create table if not exists kb.chunk_links (
  link_id        text primary key check (btrim(link_id) <> ''),
  from_chunk_id  text not null references kb.knowledge_chunks(chunk_id),
  to_chunk_id    text not null references kb.knowledge_chunks(chunk_id),
  relation       text not null check (relation in ('must_read_with','conflicts_with','exception_of','rule_about')),
  constraint chunk_links_uq unique (from_chunk_id, to_chunk_id, relation),
  constraint chunk_links_not_self_chk check (from_chunk_id <> to_chunk_id)
);
create index if not exists chunk_links_to_idx on kb.chunk_links(to_chunk_id);

-- 6. MD 주장과 근거 -----------------------------------------------------------
create table if not exists kb.md_claims (
  claim_id            text primary key check (btrim(claim_id) <> ''),
  md_id               text not null references kb.md_documents(md_id),
  md_section          text not null,
  row_key             text not null,
  claim_type          text not null check (claim_type in ('fact','figure','rule','quote','proposal','status','condition')),
  is_external         boolean not null,
  claim_text          text not null check (btrim(claim_text) <> ''),
  md_stated_grade     text,
  md_stated_source    text,
  overall_verdict     text not null,
  overall_verdict_ko  text not null,
  evidence_count      integer not null check (evidence_count >= 0),
  stale               boolean not null default false,
  constraint md_claims_verdict_chk check ((overall_verdict, overall_verdict_ko) in (
    ('match','일치'), ('faithful_summary','의미를 유지한 요약'), ('interpretation','해석·제안'),
    ('overgeneralization','과도한 일반화'), ('scope_mismatch','적용 범위 다름'), ('mismatch','불일치'), ('unverifiable','확인 불가')))
);
create index if not exists md_claims_md_idx on kb.md_claims(md_id);

create table if not exists kb.evidence_links (
  link_id                text primary key check (btrim(link_id) <> ''),
  claim_id               text not null references kb.md_claims(claim_id),
  md_id                  text not null references kb.md_documents(md_id),
  md_path                text not null,
  md_commit_sha          text not null check (md_commit_sha ~ '^[0-9a-f]{40}$'),
  md_section             text,
  md_row_key             text,
  claim_text             text,
  source_id              text not null references kb.source_documents(source_id),
  chunk_id               text references kb.knowledge_chunks(chunk_id),
  source_title           text,
  publisher              text,
  official_url           text,
  direct_attachment_url  text,
  published_date         date,
  effective_period       text,
  accessed_at            date,
  original_file_path     text,
  original_sha256        text check (original_sha256 ~ '^[0-9a-f]{64}$'),
  locator                text,
  excerpt                text,
  source_relation        text not null,
  source_relation_ko     text not null,
  verdict                text not null,
  verdict_ko             text not null,
  review_note            text,
  constraint evidence_links_relation_chk check ((source_relation, source_relation_ko) in (
    ('original_confirmed','원래 출처 확인'), ('alternative_official','원래 출처 불명확·대체 근거 확보'),
    ('user_authored','사용자 작성 원본'), ('unverifiable','원문 확인 불가'))),
  constraint evidence_links_verdict_chk check ((verdict, verdict_ko) in (
    ('match','일치'), ('faithful_summary','의미를 유지한 요약'), ('interpretation','해석·제안'),
    ('overgeneralization','과도한 일반화'), ('scope_mismatch','적용 범위 다름'), ('mismatch','불일치'), ('unverifiable','확인 불가')))
);
create index if not exists evidence_links_claim_idx on kb.evidence_links(claim_id);
create index if not exists evidence_links_md_idx on kb.evidence_links(md_id);
create index if not exists evidence_links_source_idx on kb.evidence_links(source_id);
create index if not exists evidence_links_chunk_idx on kb.evidence_links(chunk_id);

-- 7. 업무용 정형 데이터 --------------------------------------------------------
create table if not exists kb.domain_figures (
  record_id       text primary key check (btrim(record_id) <> ''),
  domain          text not null check (domain in ('statistic','budget','program','operation','price','spec')),
  subject         text not null check (btrim(subject) <> ''),
  metric          text not null check (btrim(metric) <> ''),
  value_numeric   numeric,
  value_text      text,
  unit            text,
  currency        text check (currency in ('KRW')),
  vat_basis       text check (vat_basis in ('not_stated','included','excluded','not_applicable')),
  quantity_basis  text,
  base_year       integer check (base_year between 1000 and 2999),
  period_start    date,
  period_end      date,
  value_status    text not null check (value_status in ('reported','not_available','unconfirmed','not_applicable','actual_zero')),
  source_id       text references kb.source_documents(source_id),
  chunk_id        text references kb.knowledge_chunks(chunk_id),
  claim_id        text references kb.md_claims(claim_id),
  note            text,
  approval_status text not null check (approval_status in ('approved','reference_only','internal','pending')),
  constraint domain_figures_zero_chk check (value_status <> 'actual_zero' or value_numeric = 0),
  constraint domain_figures_unconfirmed_chk check (value_status not in ('unconfirmed','not_available') or value_numeric is null)
);
create index if not exists domain_figures_source_idx on kb.domain_figures(source_id);
create index if not exists domain_figures_chunk_idx on kb.domain_figures(chunk_id);
create index if not exists domain_figures_claim_idx on kb.domain_figures(claim_id);

create table if not exists kb.domain_places (
  place_id        text primary key check (btrim(place_id) <> ''),
  list_name       text not null check (btrim(list_name) <> ''),
  list_order      integer not null,
  name            text not null check (btrim(name) <> ''),
  place_kind      text not null check (place_kind in ('food','landmark','bus_stop','shopping','lodging','venue','other')),
  district        text,
  source_id       text not null references kb.source_documents(source_id),
  chunk_id        text not null references kb.knowledge_chunks(chunk_id),
  approval_status text not null check (approval_status in ('approved','reference_only','internal','pending')),
  note            text
);
create index if not exists domain_places_source_idx on kb.domain_places(source_id);
create index if not exists domain_places_chunk_idx on kb.domain_places(chunk_id);

-- 8. 운영 규칙(검색 성공 여부와 무관하게 서버에서 적용) ---------------------------
create table if not exists kb.operating_rules (
  rule_id          text primary key check (btrim(rule_id) <> ''),
  rule_scope       text not null references kb.rule_scopes(rule_scope),
  rule_text        text not null check (btrim(rule_text) <> ''),
  enforcement      text not null check (enforcement in ('block','block_as_fact','warn','directive')),
  -- 적용 방식: condition(컬럼·연산자·값) / targets(kb.rule_targets 에 대상 청크) / global(항상 적용하는 답변 지시)
  apply_mode       text not null check (apply_mode in ('condition','targets','global')),
  -- 적용 범위: package(scope_md_id 의 MD 패키지 청크에만) / kb(kb 전체)
  applies_scope    text not null check (applies_scope in ('package','kb')),
  scope_md_id      text references kb.md_documents(md_id),
  condition_text   text,
  match_column     text check (match_column in ('region','source_grade','approval_status','info_type','text_check','source_id')),
  match_operator   text check (match_operator in ('=','<>')),
  match_value      text,
  warning_text     text,
  rule_source_id   text references kb.source_documents(source_id),
  rule_chunk_id    text references kb.knowledge_chunks(chunk_id),
  approval_status  text not null check (approval_status in ('approved','reference_only','internal','pending')),
  constraint operating_rules_scope_chk check ((applies_scope = 'package') = (scope_md_id is not null)),
  constraint operating_rules_condition_chk check (
    (apply_mode = 'condition' and match_column is not null and match_operator is not null and btrim(match_value) <> '')
    or (apply_mode <> 'condition' and match_column is null and match_operator is null and match_value is null)),
  -- 전역 지시는 directive, 조건·대상 규칙은 차단·경고 중 하나.
  constraint operating_rules_mode_chk check ((apply_mode = 'global') = (enforcement = 'directive'))
);
create index if not exists operating_rules_scope_idx on kb.operating_rules(rule_scope);
create index if not exists operating_rules_md_idx on kb.operating_rules(scope_md_id);
create index if not exists operating_rules_source_idx on kb.operating_rules(rule_source_id);
create index if not exists operating_rules_chunk_idx on kb.operating_rules(rule_chunk_id);

create table if not exists kb.rule_targets (
  rule_id   text not null references kb.operating_rules(rule_id),
  chunk_id  text not null references kb.knowledge_chunks(chunk_id),
  primary key (rule_id, chunk_id)
);
create index if not exists rule_targets_chunk_idx on kb.rule_targets(chunk_id);

-- 9. 검토 목록 ---------------------------------------------------------------
create table if not exists kb.review_issues (
  issue_id     text primary key check (btrim(issue_id) <> ''),
  issue_type   text not null references kb.issue_types(issue_type),
  description  text not null check (btrim(description) <> ''),
  next_action  text
);
create index if not exists review_issues_type_idx on kb.review_issues(issue_type);

create table if not exists kb.review_issue_claims (
  issue_id  text not null references kb.review_issues(issue_id),
  claim_id  text not null references kb.md_claims(claim_id),
  primary key (issue_id, claim_id)
);
create index if not exists review_issue_claims_claim_idx on kb.review_issue_claims(claim_id);

create table if not exists kb.review_issue_sources (
  issue_id   text not null references kb.review_issues(issue_id),
  source_id  text not null references kb.source_documents(source_id),
  primary key (issue_id, source_id)
);
create index if not exists review_issue_sources_source_idx on kb.review_issue_sources(source_id);

-- 10. 적재 기록 --------------------------------------------------------------
create table if not exists kb.load_runs (
  run_id        uuid primary key default gen_random_uuid(),
  started_at    timestamptz not null default now(),
  finished_at   timestamptz,
  package_name  text not null check (btrim(package_name) <> ''),
  mode          text not null check (mode in ('apply','apply_partial')),
  counts_before jsonb,
  counts_after  jsonb,
  error_rows    integer check (error_rows >= 0),
  note          text
);

-- 11. v2 구조 확인: 표가 이미 있었는데 컬럼이 다르면(create table if not exists 는 고치지 못함) 멈춘다 ----
do $$
declare v_missing text;
begin
  select string_agg(x.t || '.' || x.c, ', ') into v_missing
  from (values ('knowledge_chunks','region'), ('knowledge_chunks','embedding'), ('knowledge_chunks','embedding_model'),
               ('knowledge_chunks','embedded_text_hash'), ('knowledge_chunks','embedding_input_hash'),
               ('operating_rules','apply_mode'), ('operating_rules','applies_scope'), ('md_claims','stale'),
               ('rule_targets','chunk_id'), ('review_issue_claims','claim_id'), ('review_issue_sources','source_id')) as x(t, c)
  where not exists (select 1 from information_schema.columns i
                    where i.table_schema = 'kb' and i.table_name = x.t and i.column_name = x.c);
  if v_missing is not null then
    raise exception 'kb: 기존 표에 v2 컬럼이 없습니다(%). 업그레이드 마이그레이션이 필요합니다.', v_missing;
  end if;
end $$;

-- 12. 권한: 처음부터 닫힌 상태 -------------------------------------------------
-- 모든 표에 RLS 를 켜고 정책은 만들지 않는다. anon·authenticated·PUBLIC 은 표를 직접 읽거나 쓸 수 없다.
-- 조회는 2번 파일의 함수로만 한다. 적재·내보내기는 service_role 만 한다(행 삭제 권한은 주지 않는다).
alter table kb.regions              enable row level security;
alter table kb.issue_types          enable row level security;
alter table kb.rule_scopes          enable row level security;
alter table kb.source_documents     enable row level security;
alter table kb.md_documents         enable row level security;
alter table kb.source_sections      enable row level security;
alter table kb.knowledge_chunks     enable row level security;
alter table kb.chunk_links          enable row level security;
alter table kb.md_claims            enable row level security;
alter table kb.evidence_links       enable row level security;
alter table kb.domain_figures       enable row level security;
alter table kb.domain_places        enable row level security;
alter table kb.operating_rules      enable row level security;
alter table kb.rule_targets         enable row level security;
alter table kb.review_issues        enable row level security;
alter table kb.review_issue_claims  enable row level security;
alter table kb.review_issue_sources enable row level security;
alter table kb.load_runs            enable row level security;

revoke all on schema kb from public, anon;
grant usage on schema kb to authenticated, service_role;
revoke all on kb.regions, kb.issue_types, kb.rule_scopes, kb.source_documents, kb.md_documents, kb.source_sections,
              kb.knowledge_chunks, kb.chunk_links, kb.md_claims, kb.evidence_links, kb.domain_figures, kb.domain_places,
              kb.operating_rules, kb.rule_targets, kb.review_issues, kb.review_issue_claims, kb.review_issue_sources,
              kb.load_runs
  from public, anon, authenticated;
grant select, insert, update
  on kb.regions, kb.issue_types, kb.rule_scopes, kb.source_documents, kb.md_documents, kb.source_sections,
     kb.knowledge_chunks, kb.chunk_links, kb.md_claims, kb.evidence_links, kb.domain_figures, kb.domain_places,
     kb.operating_rules, kb.rule_targets, kb.review_issues, kb.review_issue_claims, kb.review_issue_sources,
     kb.load_runs
  to service_role;

commit;

-- ===== 20261130000002_kb_access.sql =====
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

-- ===== 20261130000003_kb_comments_storage.sql =====
-- kb 원문 DB v2 — 표·컬럼 설명과 원문 보관 버킷 (공통 마이그레이션 3/3). 1·2번 파일 다음에 실행한다.
-- 뷰·함수의 설명은 그것을 만드는 2번 파일에 있다(2번만 다시 실행해도 설명이 남도록).
-- 재실행 안전: comment 는 같은 값으로 다시 쓰이고, 버킷은 이미 있으면 그대로 둔다. 데이터를 지우지 않는다.

begin;

comment on table kb.regions is '지역 코드표. 청크가 다루는 지역의 허용값';
comment on column kb.regions.region is '지역 코드(예: 대구, 경북, 전국, 미상)';
comment on column kb.regions.description is '지역 코드 설명';

comment on table kb.issue_types is '검토 목록 유형 코드표';
comment on column kb.issue_types.issue_type is '검토 유형 코드(영문 소문자)';
comment on column kb.issue_types.description is '검토 유형 설명';

comment on table kb.rule_scopes is '운영 규칙 주제 코드표';
comment on column kb.rule_scopes.rule_scope is '규칙 주제 코드(영문 소문자)';
comment on column kb.rule_scopes.description is '규칙 주제 설명';

comment on table kb.source_documents is '원문 문서 한 건(공식 페이지·첨부·법령·보도자료·기사·사용자 작성 MD)';
comment on column kb.source_documents.source_id is '원문 ID';
comment on column kb.source_documents.title is '원문 제목';
comment on column kb.source_documents.publisher is '발행기관';
comment on column kb.source_documents.doc_type is '문서 종류';
comment on column kb.source_documents.source_grade is '출처 등급: S·A 공식(A 에 공공데이터·통계·학술 자료 포함), B 언론, D 기업·개인 누리집, E AI 생성, U 사용자 작성';
comment on column kb.source_documents.official_url is '공식 URL';
comment on column kb.source_documents.direct_attachment_url is '첨부 파일 직접 URL';
comment on column kb.source_documents.published_date is '발행일. 알 수 없으면 NULL';
comment on column kb.source_documents.published_date_basis is '발행일을 정한 근거';
comment on column kb.source_documents.effective_period is '적용 기간(원문 표기)';
comment on column kb.source_documents.version_label is '원문 버전 표기';
comment on column kb.source_documents.accessed_at is '원문을 확인한 날짜';
comment on column kb.source_documents.retrieval_method is '원문을 받은 방법(curl, aside + curl 등)';
comment on column kb.source_documents.original_status is '원문 보관 상태: stored(파일 보관) / url_only_copyright(저작권 때문에 URL만) / not_retrieved(받지 못함)';
comment on column kb.source_documents.original_file_path is '패키지 안의 원문 파일 경로';
comment on column kb.source_documents.original_sha256 is '원문 파일 SHA-256';
comment on column kb.source_documents.storage_object_path is 'Storage 버킷 안의 경로';
comment on column kb.source_documents.approval_status is '승인 상태: approved(확정 사실로 사용) / reference_only(참고용) / internal(팀 내부 작성) / pending(사용 금지)';
comment on column kb.source_documents.rights_note is '저작권·이용 조건 메모';
comment on column kb.source_documents.revision_check is '정정·개정 확인 결과';
comment on column kb.source_documents.notes is '비고';
comment on column kb.source_documents.loaded_at is '처음 적재한 시각';

comment on table kb.md_documents is '대조 대상 리서치 MD 문서와 기준 버전';
comment on column kb.md_documents.md_id is 'MD 문서 ID';
comment on column kb.md_documents.repo_path is '저장소 안의 MD 경로';
comment on column kb.md_documents.git_branch is '기준 브랜치';
comment on column kb.md_documents.last_commit_sha is 'MD 를 마지막으로 바꾼 커밋 SHA(판정 기준 버전)';
comment on column kb.md_documents.branch_head_sha is '확인 당시 브랜치 끝 커밋 SHA';
comment on column kb.md_documents.git_blob_sha is 'MD 파일의 git blob SHA';
comment on column kb.md_documents.file_sha256 is 'MD 파일 SHA-256';
comment on column kb.md_documents.title is 'MD 제목';
comment on column kb.md_documents.written_date is 'MD 작성일';
comment on column kb.md_documents.md_version is 'MD 버전 표기';
comment on column kb.md_documents.source_id is '이 MD 를 원문으로 등록한 source_documents 행';
comment on column kb.md_documents.notes is '비고';
comment on column kb.md_documents.loaded_at is '처음 적재한 시각';

comment on table kb.source_sections is '원문 계층: 문서 → 절 → 블록';
comment on column kb.source_sections.section_id is '절·블록 ID';
comment on column kb.source_sections.source_id is '속한 원문';
comment on column kb.source_sections.parent_section_id is '부모 절(같은 원문). 문서 단계는 NULL';
comment on column kb.source_sections.level is '계층 단계: document / section / block';
comment on column kb.source_sections.order_no is '같은 부모 안의 순서';
comment on column kb.source_sections.title is '절·블록 제목';
comment on column kb.source_sections.block_type is '블록 종류(문장·표·목록 등). 문서·절 단계는 NULL';
comment on column kb.source_sections.locator is '원문 안의 위치';

comment on table kb.knowledge_chunks is '검색용 최소 의미 청크. 사실·규칙·조건·수치 하나가 한 행';
comment on column kb.knowledge_chunks.chunk_id is '청크 ID';
comment on column kb.knowledge_chunks.source_id is '근거 원문';
comment on column kb.knowledge_chunks.md_id is '이 청크를 만든 MD 패키지';
comment on column kb.knowledge_chunks.parent_section_id is '상위 절(같은 원문)';
comment on column kb.knowledge_chunks.source_block_id is '원문 블록(같은 원문)';
comment on column kb.knowledge_chunks.order_no is '원문 안의 순서';
comment on column kb.knowledge_chunks.info_type is '정보 유형: fact / rule / condition / exception / figure / procedure / example';
comment on column kb.knowledge_chunks.region is '원문이 다루는 지역(코드표 kb.regions). 알 수 없으면 미상';
comment on column kb.knowledge_chunks.short_title is '짧은 제목(원문 아님)';
comment on column kb.knowledge_chunks.text_original is '원문 본문(공백만 정리). 답변에 인용하는 글';
comment on column kb.knowledge_chunks.text_is_excerpt is '언론 기사 등의 짧은 발췌인지';
comment on column kb.knowledge_chunks.text_format is 'text(문장) / lines(줄마다 원문 항목)';
comment on column kb.knowledge_chunks.search_context is '검색 보조 설명(원문 아님)';
comment on column kb.knowledge_chunks.summary is '요약(원문 아님)';
comment on column kb.knowledge_chunks.author_interpretation is '작성자 해석(원문 아님)';
comment on column kb.knowledge_chunks.applies_to is '적용 대상';
comment on column kb.knowledge_chunks.condition_text is '조건';
comment on column kb.knowledge_chunks.period_text is '기간·시점';
comment on column kb.knowledge_chunks.locator is '원문 위치(쪽·절·조·표 등)';
comment on column kb.knowledge_chunks.source_grade is '출처 등급(원문 문서의 등급과 같음)';
comment on column kb.knowledge_chunks.text_check is '본문 대조 결과: verified_in_stored_original(보관 원문에서 확인) 등';
comment on column kb.knowledge_chunks.verification_status is '검증 상태: verified / aside_reported / unverified';
comment on column kb.knowledge_chunks.approval_status is '승인 상태: approved(확정 사실로 사용) / reference_only(참고용) / internal(팀 내부 작성) / pending(사용 금지)';
comment on column kb.knowledge_chunks.version is '청크 버전';
comment on column kb.knowledge_chunks.char_count is '본문 글자 수';
comment on column kb.knowledge_chunks.embedding is '본문 임베딩(768차원). 적재 때는 NULL — 적재 후 임베딩 생성 필요';
comment on column kb.knowledge_chunks.embedding_model is '임베딩을 만든 모델 이름';
comment on column kb.knowledge_chunks.embedded_text_hash is '임베딩을 만들 때의 embedding_input_hash 값';
comment on column kb.knowledge_chunks.embedding_input_hash is '현재 임베딩 입력(제목 + 줄바꿈 + 본문)의 md5. embedded_text_hash 와 다르면 옛 임베딩이라 검색에 쓰지 않는다';
comment on column kb.knowledge_chunks.search_text is '글자 검색용 합친 글(제목 + 본문 + 검색 보조 설명)';
comment on column kb.knowledge_chunks.loaded_at is '처음 적재한 시각';

comment on table kb.chunk_links is '청크 사이의 관계(함께 읽기·충돌·예외·규칙)';
comment on column kb.chunk_links.link_id is '연결 ID';
comment on column kb.chunk_links.from_chunk_id is '출발 청크';
comment on column kb.chunk_links.to_chunk_id is '연결된 청크';
comment on column kb.chunk_links.relation is '관계: must_read_with / conflicts_with / exception_of / rule_about';

comment on table kb.md_claims is 'MD 에서 뽑은 주장(외부 사실·수치·규칙·인용, 작성자 제안)';
comment on column kb.md_claims.claim_id is '주장 ID';
comment on column kb.md_claims.md_id is '주장이 있는 MD';
comment on column kb.md_claims.md_section is 'MD 절';
comment on column kb.md_claims.row_key is 'MD 안의 행·항목 표시';
comment on column kb.md_claims.claim_type is '주장 유형';
comment on column kb.md_claims.is_external is '외부 사실인지(false 는 작성자 기획·제안)';
comment on column kb.md_claims.claim_text is '주장 문장';
comment on column kb.md_claims.md_stated_grade is 'MD 에 적힌 등급 표기(원문 그대로)';
comment on column kb.md_claims.md_stated_source is 'MD 에 적힌 출처 표기';
comment on column kb.md_claims.overall_verdict is '대표 대조 결과 코드';
comment on column kb.md_claims.overall_verdict_ko is '대표 대조 결과(한글)';
comment on column kb.md_claims.evidence_count is '연결된 근거 수';
comment on column kb.md_claims.stale is '기준 MD 가 바뀌어 다시 판정해야 하는지';

comment on table kb.evidence_links is '주장과 원문 근거의 연결과 대조 결과';
comment on column kb.evidence_links.link_id is '근거 연결 ID';
comment on column kb.evidence_links.claim_id is '주장';
comment on column kb.evidence_links.md_id is 'MD 문서';
comment on column kb.evidence_links.md_path is 'MD 경로';
comment on column kb.evidence_links.md_commit_sha is '판정 기준 커밋 SHA';
comment on column kb.evidence_links.md_section is 'MD 절';
comment on column kb.evidence_links.md_row_key is 'MD 행 표시';
comment on column kb.evidence_links.claim_text is '주장 문장';
comment on column kb.evidence_links.source_id is '근거 원문';
comment on column kb.evidence_links.chunk_id is '근거 청크. 근거를 찾지 못했으면 NULL';
comment on column kb.evidence_links.source_title is '원문 제목';
comment on column kb.evidence_links.publisher is '발행기관';
comment on column kb.evidence_links.official_url is '공식 URL';
comment on column kb.evidence_links.direct_attachment_url is '첨부 URL';
comment on column kb.evidence_links.published_date is '발행일';
comment on column kb.evidence_links.effective_period is '적용 기간';
comment on column kb.evidence_links.accessed_at is '확인일';
comment on column kb.evidence_links.original_file_path is '원문 파일 경로';
comment on column kb.evidence_links.original_sha256 is '원문 파일 SHA-256';
comment on column kb.evidence_links.locator is '근거 위치';
comment on column kb.evidence_links.excerpt is '짧은 발췌(청크 본문과 같음)';
comment on column kb.evidence_links.source_relation is '출처 관계 코드';
comment on column kb.evidence_links.source_relation_ko is '출처 관계(한글)';
comment on column kb.evidence_links.verdict is '대조 결과 코드';
comment on column kb.evidence_links.verdict_ko is '대조 결과(한글)';
comment on column kb.evidence_links.review_note is '검토 메모';

comment on table kb.domain_figures is '업무용 수치(통계·예산·가격·규격·기간)';
comment on column kb.domain_figures.record_id is '수치 레코드 ID';
comment on column kb.domain_figures.domain is '분야: statistic / budget / program / operation / price / spec';
comment on column kb.domain_figures.subject is '대상';
comment on column kb.domain_figures.metric is '항목';
comment on column kb.domain_figures.value_numeric is '숫자 값. 어림값·미확인은 NULL';
comment on column kb.domain_figures.value_text is '원문 표기 그대로';
comment on column kb.domain_figures.unit is '단위(자유 입력)';
comment on column kb.domain_figures.currency is '통화. 금액이 아니면 NULL';
comment on column kb.domain_figures.vat_basis is '부가세 기준. not_stated 는 원문에 표기 없음';
comment on column kb.domain_figures.quantity_basis is '수량 기준';
comment on column kb.domain_figures.base_year is '기준 연도';
comment on column kb.domain_figures.period_start is '기간 시작';
comment on column kb.domain_figures.period_end is '기간 끝';
comment on column kb.domain_figures.value_status is '값 상태: reported / not_available / unconfirmed / not_applicable / actual_zero';
comment on column kb.domain_figures.source_id is '근거 원문';
comment on column kb.domain_figures.chunk_id is '근거 청크';
comment on column kb.domain_figures.claim_id is '관련 주장';
comment on column kb.domain_figures.note is '비고';
comment on column kb.domain_figures.approval_status is '승인 상태: approved(확정 사실로 사용) / reference_only(참고용) / internal(팀 내부 작성) / pending(사용 금지)';

comment on table kb.domain_places is '장소 목록(명소·음식·정류장 등)';
comment on column kb.domain_places.place_id is '장소 ID';
comment on column kb.domain_places.list_name is '목록 이름';
comment on column kb.domain_places.list_order is '목록 안의 순서';
comment on column kb.domain_places.name is '장소 이름';
comment on column kb.domain_places.place_kind is '장소 종류';
comment on column kb.domain_places.district is '구·군';
comment on column kb.domain_places.source_id is '근거 원문';
comment on column kb.domain_places.chunk_id is '근거 청크';
comment on column kb.domain_places.approval_status is '승인 상태: approved(확정 사실로 사용) / reference_only(참고용) / internal(팀 내부 작성) / pending(사용 금지)';
comment on column kb.domain_places.note is '비고';

comment on table kb.operating_rules is '운영 규칙. 검색 결과와 무관하게 서버가 적용한다';
comment on column kb.operating_rules.rule_id is '규칙 ID';
comment on column kb.operating_rules.rule_scope is '규칙 주제(코드표 kb.rule_scopes)';
comment on column kb.operating_rules.rule_text is '규칙 문장';
comment on column kb.operating_rules.enforcement is '동작: block(조회에서 제외) / block_as_fact(확정 사실로 사용 금지) / warn(경고 표시) / directive(전역 지시)';
comment on column kb.operating_rules.apply_mode is '적용 방식: condition(조건) / targets(대상 청크, kb.rule_targets) / global(항상 적용)';
comment on column kb.operating_rules.applies_scope is '적용 범위: package(scope_md_id 패키지) / kb(전체)';
comment on column kb.operating_rules.scope_md_id is '적용 범위가 package 일 때 그 MD';
comment on column kb.operating_rules.condition_text is '조건 설명(사람이 읽는 글)';
comment on column kb.operating_rules.match_column is '조건 컬럼';
comment on column kb.operating_rules.match_operator is '조건 연산자(= 또는 <>)';
comment on column kb.operating_rules.match_value is '조건 값';
comment on column kb.operating_rules.warning_text is '결과에 붙일 경고 문구. 없으면 rule_text';
comment on column kb.operating_rules.rule_source_id is '규칙의 근거 원문';
comment on column kb.operating_rules.rule_chunk_id is '규칙의 근거 청크';
comment on column kb.operating_rules.approval_status is '승인 상태: approved(확정 사실로 사용) / reference_only(참고용) / internal(팀 내부 작성) / pending(사용 금지)';

comment on table kb.rule_targets is '규칙이 적용되는 대상 청크';
comment on column kb.rule_targets.rule_id is '규칙';
comment on column kb.rule_targets.chunk_id is '대상 청크';

comment on table kb.review_issues is '사람이 확인해야 하는 검토 목록';
comment on column kb.review_issues.issue_id is '검토 항목 ID';
comment on column kb.review_issues.issue_type is '검토 유형(코드표 kb.issue_types)';
comment on column kb.review_issues.description is '내용';
comment on column kb.review_issues.next_action is '다음에 할 일';

comment on table kb.review_issue_claims is '검토 항목과 관련 주장의 연결';
comment on column kb.review_issue_claims.issue_id is '검토 항목';
comment on column kb.review_issue_claims.claim_id is '관련 주장';

comment on table kb.review_issue_sources is '검토 항목과 관련 원문의 연결';
comment on column kb.review_issue_sources.issue_id is '검토 항목';
comment on column kb.review_issue_sources.source_id is '관련 원문';

comment on table kb.load_runs is '적재 실행 기록';
comment on column kb.load_runs.run_id is '실행 ID';
comment on column kb.load_runs.started_at is '시작 시각';
comment on column kb.load_runs.finished_at is '끝난 시각';
comment on column kb.load_runs.package_name is '적재한 패키지 이름';
comment on column kb.load_runs.mode is 'apply(전체) / apply_partial(오류 행 제외)';
comment on column kb.load_runs.counts_before is '적재 전 표별 건수';
comment on column kb.load_runs.counts_after is '적재 후 표별 건수';
comment on column kb.load_runs.error_rows is '제외한 오류 행 수';
comment on column kb.load_runs.note is '비고';

-- 원문 보관 버킷(비공개). Supabase Storage 가 있을 때만 만든다. 이미 있으면 그대로 둔다.
do $$
begin
  if to_regclass('storage.buckets') is not null then
    insert into storage.buckets (id, name, public)
    values ('research-originals', 'research-originals', false)
    on conflict (id) do nothing;
  end if;
end $$;

commit;

-- ===== 20261130000004_kb_strict_checks.sql =====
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
