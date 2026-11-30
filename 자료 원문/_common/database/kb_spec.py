# -*- coding: utf-8 -*-
"""kb v2 적재 규격: CSV 파일 ↔ 표, 적재 순서, 타입, 필수값, 허용값, 참조.

적재 스크립트(load_kb.py)와 패키지 검증(validate_package.py)이 함께 쓴다.
DDL(migrations/…_kb_tables.sql)과 같아야 한다 — 실행 검사(tools/run_db_checks.py)가 카탈로그와 대조한다.
"""
import os
import re

COMMON_DB = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(COMMON_DB)
ROOT = os.path.dirname(COMMON)                     # 자료 원문/
MIGRATIONS_DIR = os.path.join(COMMON_DB, "migrations")
CODES_DIR = os.path.join(COMMON_DB, "codes")
BUCKET = "research-originals"

INT, NUM, BOOL, DATE = "int", "numeric", "bool", "date"
APPROVAL = {"approved", "reference_only", "internal", "pending"}
GRADES = {"S", "A", "B", "D", "E", "U"}
VERDICTS = {"match": "일치", "faithful_summary": "의미를 유지한 요약", "interpretation": "해석·제안",
            "overgeneralization": "과도한 일반화", "scope_mismatch": "적용 범위 다름", "mismatch": "불일치",
            "unverifiable": "확인 불가"}
RELATIONS_KO = {"original_confirmed": "원래 출처 확인", "alternative_official": "원래 출처 불명확·대체 근거 확보",
                "user_authored": "사용자 작성 원본", "unverifiable": "원문 확인 불가"}
SHA40, SHA64 = r"[0-9a-f]{40}", r"[0-9a-f]{64}"


def T(file, table, pk, types=None, required=(), nonblank=(), enums=None, regex=None, fks=()):
    return dict(file=file, table=table, pk=tuple(pk.split(",")), types=types or {}, required=tuple(required),
                nonblank=tuple(nonblank), enums=enums or {}, regex=regex or {}, fks=tuple(fks))


# 코드표(_common/database/codes/). 모든 패키지보다 먼저 적재한다.
CODE_TABLES = [
    T("regions.csv", "kb.regions", "region", required=("region", "description"), nonblank=("region", "description")),
    T("issue_types.csv", "kb.issue_types", "issue_type", required=("issue_type", "description"),
      nonblank=("description",), regex={"issue_type": r"[a-z][a-z0-9_]*"}),
    T("rule_scopes.csv", "kb.rule_scopes", "rule_scope", required=("rule_scope", "description"),
      nonblank=("description",), regex={"rule_scope": r"[a-z][a-z0-9_]*"}),
]

# 패키지 표. 순서 = FK 의존 순서 = 적재 순서.
# fks: (컬럼들, 대상 파일, 대상 컬럼들)  — 대상 파일이 "codes:<파일>" 이면 공통 코드표.
TABLES = [
    T("source_documents.csv", "kb.source_documents", "source_id",
      types={"published_date": DATE, "accessed_at": DATE},
      required=("source_id", "title", "publisher", "doc_type", "source_grade", "retrieval_method", "original_status",
                "approval_status"),
      nonblank=("source_id", "title", "publisher", "retrieval_method"),
      enums={"doc_type": {"user_authored", "official_web", "official_attachment", "open_data", "statistics", "law",
                          "press_release", "news"},
             "source_grade": GRADES, "original_status": {"stored", "url_only_copyright", "not_retrieved"},
             "approval_status": APPROVAL},
      regex={"original_sha256": SHA64}),
    T("md_documents.csv", "kb.md_documents", "md_id", types={"written_date": DATE},
      required=("md_id", "repo_path", "git_branch", "last_commit_sha", "title"),
      nonblank=("md_id", "repo_path", "git_branch", "title"),
      regex={"last_commit_sha": SHA40, "branch_head_sha": SHA40, "git_blob_sha": SHA40, "file_sha256": SHA64},
      fks=[(("source_id",), "source_documents.csv", ("source_id",))]),
    T("source_sections.csv", "kb.source_sections", "section_id", types={"order_no": INT},
      required=("section_id", "source_id", "level", "order_no", "title"), nonblank=("section_id", "title"),
      enums={"level": {"document", "section", "block"},
             "block_type": {"list", "paragraph", "card", "table", "table_row", "footer", "sentence", "meta", "md_text",
                            "footnote", "article", "rule", "example"}},
      fks=[(("source_id",), "source_documents.csv", ("source_id",)),
           (("parent_section_id", "source_id"), "source_sections.csv", ("section_id", "source_id"))]),
    T("knowledge_chunks.csv", "kb.knowledge_chunks", "chunk_id",
      types={"order_no": INT, "char_count": INT, "text_is_excerpt": BOOL},
      required=("chunk_id", "source_id", "parent_section_id", "source_block_id", "order_no", "info_type", "region",
                "short_title", "text_original", "text_is_excerpt", "text_format", "locator", "source_grade",
                "text_check", "verification_status", "approval_status", "version", "char_count"),
      nonblank=("chunk_id", "short_title", "text_original", "locator", "region", "version"),
      enums={"info_type": {"fact", "rule", "condition", "exception", "figure", "procedure", "example"},
             "text_format": {"text", "lines"}, "source_grade": GRADES,
             "text_check": {"verified_in_stored_original", "verified_in_snapshot_not_stored",
                            "reported_by_aside_not_stored", "not_found_in_original", "not_checked"},
             "verification_status": {"verified", "aside_reported", "unverified"}, "approval_status": APPROVAL},
      fks=[(("source_id", "source_grade"), "source_documents.csv", ("source_id", "source_grade")),
           (("md_id",), "md_documents.csv", ("md_id",)),
           (("parent_section_id", "source_id"), "source_sections.csv", ("section_id", "source_id")),
           (("source_block_id", "source_id"), "source_sections.csv", ("section_id", "source_id")),
           (("region",), "codes:regions.csv", ("region",))]),
    T("chunk_links.csv", "kb.chunk_links", "link_id",
      required=("link_id", "from_chunk_id", "to_chunk_id", "relation"), nonblank=("link_id",),
      enums={"relation": {"must_read_with", "conflicts_with", "exception_of", "rule_about"}},
      fks=[(("from_chunk_id",), "knowledge_chunks.csv", ("chunk_id",)),
           (("to_chunk_id",), "knowledge_chunks.csv", ("chunk_id",))]),
    T("md_claims.csv", "kb.md_claims", "claim_id", types={"is_external": BOOL, "evidence_count": INT, "stale": BOOL},
      required=("claim_id", "md_id", "md_section", "row_key", "claim_type", "is_external", "claim_text",
                "overall_verdict", "overall_verdict_ko", "evidence_count", "stale"),
      nonblank=("claim_id", "claim_text"),
      enums={"claim_type": {"fact", "figure", "rule", "quote", "proposal", "status", "condition"},
             "overall_verdict": set(VERDICTS)},
      fks=[(("md_id",), "md_documents.csv", ("md_id",))]),
    T("evidence_links.csv", "kb.evidence_links", "link_id", types={"published_date": DATE, "accessed_at": DATE},
      required=("link_id", "claim_id", "md_id", "md_path", "md_commit_sha", "source_id", "source_relation",
                "source_relation_ko", "verdict", "verdict_ko"),
      nonblank=("link_id",),
      enums={"source_relation": set(RELATIONS_KO), "verdict": set(VERDICTS)},
      regex={"md_commit_sha": SHA40, "original_sha256": SHA64},
      fks=[(("claim_id",), "md_claims.csv", ("claim_id",)), (("md_id",), "md_documents.csv", ("md_id",)),
           (("source_id",), "source_documents.csv", ("source_id",)),
           (("chunk_id",), "knowledge_chunks.csv", ("chunk_id",))]),
    T("domain_figures.csv", "kb.domain_figures", "record_id",
      types={"value_numeric": NUM, "base_year": INT, "period_start": DATE, "period_end": DATE},
      required=("record_id", "domain", "subject", "metric", "value_status", "approval_status"),
      nonblank=("record_id", "subject", "metric"),
      enums={"domain": {"statistic", "budget", "program", "operation", "price", "spec"}, "currency": {"KRW"},
             "vat_basis": {"not_stated", "included", "excluded", "not_applicable"},
             "value_status": {"reported", "not_available", "unconfirmed", "not_applicable", "actual_zero"},
             "approval_status": APPROVAL},
      fks=[(("source_id",), "source_documents.csv", ("source_id",)),
           (("chunk_id",), "knowledge_chunks.csv", ("chunk_id",)), (("claim_id",), "md_claims.csv", ("claim_id",))]),
    T("domain_places.csv", "kb.domain_places", "place_id", types={"list_order": INT},
      required=("place_id", "list_name", "list_order", "name", "place_kind", "source_id", "chunk_id", "approval_status"),
      nonblank=("place_id", "list_name", "name"),
      enums={"place_kind": {"food", "landmark", "bus_stop", "shopping", "lodging", "venue", "other"},
             "approval_status": APPROVAL},
      fks=[(("source_id",), "source_documents.csv", ("source_id",)),
           (("chunk_id",), "knowledge_chunks.csv", ("chunk_id",))]),
    T("operating_rules.csv", "kb.operating_rules", "rule_id",
      required=("rule_id", "rule_scope", "rule_text", "enforcement", "apply_mode", "applies_scope", "approval_status"),
      nonblank=("rule_id", "rule_text"),
      enums={"enforcement": {"block", "block_as_fact", "warn", "directive"},
             "apply_mode": {"condition", "targets", "global"}, "applies_scope": {"package", "kb"},
             "match_column": {"region", "source_grade", "approval_status", "info_type", "text_check", "source_id"},
             "match_operator": {"=", "<>"}, "approval_status": APPROVAL},
      fks=[(("rule_scope",), "codes:rule_scopes.csv", ("rule_scope",)),
           (("scope_md_id",), "md_documents.csv", ("md_id",)),
           (("rule_source_id",), "source_documents.csv", ("source_id",)),
           (("rule_chunk_id",), "knowledge_chunks.csv", ("chunk_id",))]),
    T("rule_targets.csv", "kb.rule_targets", "rule_id,chunk_id", required=("rule_id", "chunk_id"),
      fks=[(("rule_id",), "operating_rules.csv", ("rule_id",)), (("chunk_id",), "knowledge_chunks.csv", ("chunk_id",))]),
    T("review_issues.csv", "kb.review_issues", "issue_id", required=("issue_id", "issue_type", "description"),
      nonblank=("issue_id", "description"),
      fks=[(("issue_type",), "codes:issue_types.csv", ("issue_type",))]),
    T("review_issue_claims.csv", "kb.review_issue_claims", "issue_id,claim_id", required=("issue_id", "claim_id"),
      fks=[(("issue_id",), "review_issues.csv", ("issue_id",)), (("claim_id",), "md_claims.csv", ("claim_id",))]),
    T("review_issue_sources.csv", "kb.review_issue_sources", "issue_id,source_id", required=("issue_id", "source_id"),
      fks=[(("issue_id",), "review_issues.csv", ("issue_id",)),
           (("source_id",), "source_documents.csv", ("source_id",))]),
]
# 적재하지 않는 테스트 파일(패키지 data/ 에 있으면 검증만 한다)
TEST_FILES = {"rule_tests.csv": "test_id", "search_tests.csv": "test_id"}
# 자기 참조: 부모가 먼저 들어가도록 정렬
SELF_PARENT = {"kb.source_sections": "parent_section_id"}
# DB 가 채우는 컬럼(CSV 에 없어야 한다)
DB_ONLY_COLUMNS = {"loaded_at", "embedding", "embedding_model", "embedded_text_hash", "embedding_input_hash", "search_text",
                   "parent_level", "block_level", "match_region", "match_source_id"}
# 조건 규칙(match_column)별 허용 값. region·source_id 는 코드표·원문 표를 본다.
MATCH_VALUES = {"source_grade": GRADES, "approval_status": APPROVAL,
                "info_type": {"fact", "rule", "condition", "exception", "figure", "procedure", "example"},
                "text_check": {"verified_in_stored_original", "verified_in_snapshot_not_stored",
                               "reported_by_aside_not_stored", "not_found_in_original", "not_checked"}}


def data_dir(pkg):
    """패키지의 CSV 폴더. 기본은 data/. 없으면 knowledge_chunks.csv 가 있는 하위 폴더."""
    d = os.path.join(pkg, "data")
    if os.path.isfile(os.path.join(d, "knowledge_chunks.csv")):
        return d
    for name in sorted(os.listdir(pkg)):
        d = os.path.join(pkg, name)
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, "knowledge_chunks.csv")):
            return d
    raise FileNotFoundError(f"knowledge_chunks.csv 가 있는 폴더를 찾지 못함: {pkg}")


def list_packages(root=ROOT):
    return [os.path.join(root, n) for n in sorted(os.listdir(root))
            if n.endswith("_원문DB") and os.path.isdir(os.path.join(root, n))]


def is_local_db_url(url):
    """임시 DB 실행 검사용: 접속 주소가 이 컴퓨터인지."""
    m = re.match(r"^postgres(?:ql)?://(?:[^@/]*@)?(\[[^\]]+\]|[^:/?]+)", url or "")
    return bool(m) and m.group(1).strip("[]").lower() in ("localhost", "127.0.0.1", "::1")
