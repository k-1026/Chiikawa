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
