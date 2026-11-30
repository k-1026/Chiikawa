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
