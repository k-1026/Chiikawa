-- build.py 가 tools/spec.py 로 만든 파일. 손으로 고치지 말 것.
CREATE TABLE IF NOT EXISTS daesatu."guide_docs" (
  "id" text NOT NULL PRIMARY KEY,
  "repo_path" text NOT NULL,
  "collection" text NOT NULL,
  "part" text,
  "part_letter" text,
  "part_version" text,
  "author" text,
  "file_name" text NOT NULL,
  "title" text,
  "meta" jsonb NOT NULL,
  "raw_markdown" text NOT NULL,
  "content_sha256" text NOT NULL,
  "line_count" int NOT NULL,
  CONSTRAINT guide_docs_chk1 CHECK (collection IN ('guideline','research')),
  CONSTRAINT guide_docs_uq_repo_path UNIQUE ("repo_path")
);
ALTER TABLE daesatu."guide_docs" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON daesatu."guide_docs" FROM PUBLIC, anon, authenticated;
COMMENT ON TABLE daesatu."guide_docs" IS '문서 1개 = 1행. 두 폴더의 대상 md 전부.';
CREATE TABLE IF NOT EXISTS daesatu."research_sources" (
  "id" text NOT NULL PRIMARY KEY,
  "v01_id" text,
  "subtopic" text,
  "title" text,
  "region_scope" text,
  "source_grade" text,
  "published" text,
  "evidence_value" text,
  "verify_status" text,
  "label" text,
  "judgement" text,
  "url_raw" text,
  "evidence_grade" text NOT NULL,
  "category" text NOT NULL,
  "url" text,
  CONSTRAINT research_sources_chk1 CHECK (evidence_grade IN ('사용 가능','조건부','보류','제외')),
  CONSTRAINT research_sources_chk2 CHECK (category IN ('A','B','C','D','E','F'))
);
ALTER TABLE daesatu."research_sources" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON daesatu."research_sources" FROM PUBLIC, anon, authenticated;
COMMENT ON TABLE daesatu."research_sources" IS 'kimseunghee_12_자료원본목록.csv 1행 = 1행. 셀 값은 그대로("-"도 그대로).';
CREATE TABLE IF NOT EXISTS daesatu."guide_items" (
  "id" text NOT NULL PRIMARY KEY,
  "doc_id" text NOT NULL,
  "section_kind" text NOT NULL,
  "section_heading" text NOT NULL,
  "sub_heading" text,
  "seq" int NOT NULL,
  "depth" int NOT NULL,
  "text" text NOT NULL,
  "is_struck" boolean NOT NULL,
  "labels" text[] NOT NULL,
  "line" int NOT NULL,
  CONSTRAINT guide_items_chk1 CHECK (section_kind IN ('fixed','undecided','yearly_input','agent_rule')),
  CONSTRAINT guide_items_uq_doc_id_seq UNIQUE ("doc_id", "seq"),
  CONSTRAINT guide_items_fk_doc_id FOREIGN KEY ("doc_id") REFERENCES daesatu."guide_docs"(id) ON DELETE CASCADE
);
ALTER TABLE daesatu."guide_items" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON daesatu."guide_items" FROM PUBLIC, anon, authenticated;
CREATE INDEX IF NOT EXISTS guide_items_doc_id_idx ON daesatu."guide_items"("doc_id");
COMMENT ON TABLE daesatu."guide_items" IS '세부지침 핵심 장 4개(확정 값/미확정/매년 받을 입력/에이전트 행동 규칙)의 항목 1개 = 1행.';
CREATE TABLE IF NOT EXISTS daesatu."guide_table_rows" (
  "id" text NOT NULL PRIMARY KEY,
  "doc_id" text NOT NULL,
  "section_heading" text,
  "section_kind" text,
  "table_seq" int NOT NULL,
  "row_no" int NOT NULL,
  "header" text[] NOT NULL,
  "cells" jsonb NOT NULL,
  "cell_count_mismatch" boolean NOT NULL,
  "line" int NOT NULL,
  CONSTRAINT guide_table_rows_chk1 CHECK (section_kind IS NULL OR section_kind IN ('fixed','undecided','yearly_input','agent_rule')),
  CONSTRAINT guide_table_rows_uq_doc_id_table_seq_row_no UNIQUE ("doc_id", "table_seq", "row_no"),
  CONSTRAINT guide_table_rows_fk_doc_id FOREIGN KEY ("doc_id") REFERENCES daesatu."guide_docs"(id) ON DELETE CASCADE
);
ALTER TABLE daesatu."guide_table_rows" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON daesatu."guide_table_rows" FROM PUBLIC, anon, authenticated;
CREATE INDEX IF NOT EXISTS guide_table_rows_doc_id_idx ON daesatu."guide_table_rows"("doc_id");
COMMENT ON TABLE daesatu."guide_table_rows" IS '세부지침 문서 속 표의 데이터 행 1개 = 1행.';
CREATE TABLE IF NOT EXISTS daesatu."research_facts" (
  "id" text NOT NULL PRIMARY KEY,
  "doc_id" text NOT NULL,
  "source_id" text,
  "section_heading" text,
  "table_seq" int NOT NULL,
  "row_no" int NOT NULL,
  "fact_key" text,
  "title" text,
  "content" text,
  "value" text,
  "label" text,
  "source_raw" text,
  "urls" text[] NOT NULL,
  "line" int NOT NULL,
  CONSTRAINT research_facts_uq_doc_id_table_seq_row_no UNIQUE ("doc_id", "table_seq", "row_no"),
  CONSTRAINT research_facts_fk_doc_id FOREIGN KEY ("doc_id") REFERENCES daesatu."guide_docs"(id) ON DELETE CASCADE,
  CONSTRAINT research_facts_fk_source_id FOREIGN KEY ("source_id") REFERENCES daesatu."research_sources"(id) ON DELETE SET NULL
);
ALTER TABLE daesatu."research_facts" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON daesatu."research_facts" FROM PUBLIC, anon, authenticated;
CREATE INDEX IF NOT EXISTS research_facts_doc_id_idx ON daesatu."research_facts"("doc_id");
CREATE INDEX IF NOT EXISTS research_facts_source_id_idx ON daesatu."research_facts"("source_id");
COMMENT ON TABLE daesatu."research_facts" IS '리서치 md 표(RESEARCH_TABLES 헤더)의 근거 행 1개 = 1행.';
