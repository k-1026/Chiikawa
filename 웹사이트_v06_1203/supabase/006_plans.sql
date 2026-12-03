-- 기획안 저장 구조: 기관 → 연도 → 기획안 → 버전, 기관·연도별 최종 선정 1개.
-- Supabase SQL Editor 에서 한 번 실행한다. 새 표만 만들며 기존 표·데이터는 바꾸지 않는다.
-- 계정(users)을 지워도 기획안이 함께 지워지지 않도록 사용자와는 외래키를 걸지 않는다.

CREATE TABLE IF NOT EXISTS daesatu."plans" (
  "id" TEXT PRIMARY KEY,
  "org_id" TEXT NOT NULL,
  "year" BIGINT NOT NULL,
  "title" TEXT NOT NULL,
  "author_id" BIGINT NOT NULL,
  "owner_id" BIGINT NOT NULL,
  "created_at" BIGINT NOT NULL,
  "updated_at" BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS daesatu."plan_versions" (
  "id" TEXT PRIMARY KEY,
  "plan_id" TEXT NOT NULL REFERENCES daesatu."plans"("id") ON DELETE RESTRICT,
  "number" BIGINT NOT NULL,
  "state" TEXT NOT NULL CHECK ("state" IN ('draft','saved')),
  "data" TEXT NOT NULL,
  "parent_id" TEXT,
  "change_note" TEXT NOT NULL DEFAULT '',
  "created_by" BIGINT NOT NULL,
  "created_at" BIGINT NOT NULL,
  "updated_at" BIGINT NOT NULL,
  UNIQUE ("plan_id", "number")
);

CREATE TABLE IF NOT EXISTS daesatu."plan_finals" (
  "org_id" TEXT NOT NULL,
  "year" BIGINT NOT NULL,
  "version_id" TEXT NOT NULL REFERENCES daesatu."plan_versions"("id") ON DELETE RESTRICT,
  "set_by" BIGINT NOT NULL,
  "set_at" BIGINT NOT NULL,
  PRIMARY KEY ("org_id", "year")
);

CREATE INDEX IF NOT EXISTS plans_org ON daesatu.plans(org_id, year);

ALTER TABLE daesatu."plans" ENABLE ROW LEVEL SECURITY;
ALTER TABLE daesatu."plan_versions" ENABLE ROW LEVEL SECURITY;
ALTER TABLE daesatu."plan_finals" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON daesatu."plans", daesatu."plan_versions", daesatu."plan_finals" FROM PUBLIC, anon, authenticated;
