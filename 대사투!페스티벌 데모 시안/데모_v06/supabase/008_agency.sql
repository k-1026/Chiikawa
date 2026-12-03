-- 외주업체 계정: 기관 직원이 초대 링크를 만들고, 외주 담당자는 맡긴 기획안만 본다. 계약 종료일이 지나면 막힌다.
-- Supabase SQL Editor 에서 한 번 실행한다. 열·표를 더하기만 하며 기존 데이터는 바꾸지 않는다(이전 코드도 그대로 동작).
-- 초대 코드는 원문이 아니라 SHA-256 값만 저장한다.

ALTER TABLE daesatu."users" ADD COLUMN IF NOT EXISTS "agency" TEXT NOT NULL DEFAULT '';
ALTER TABLE daesatu."users" ADD COLUMN IF NOT EXISTS "access_until" BIGINT NOT NULL DEFAULT 0;
ALTER TABLE daesatu."users" ADD COLUMN IF NOT EXISTS "invited_by" BIGINT NOT NULL DEFAULT 0;
ALTER TABLE daesatu."plans" ADD COLUMN IF NOT EXISTS "delegated_by" BIGINT NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS daesatu."invites" (
  "code" TEXT PRIMARY KEY,
  "org_id" TEXT NOT NULL,
  "agency" TEXT NOT NULL,
  "access_until" BIGINT NOT NULL,
  "created_by" BIGINT NOT NULL,
  "created_at" BIGINT NOT NULL,
  "expires_at" BIGINT NOT NULL,
  "used_by" BIGINT NOT NULL DEFAULT 0
);

ALTER TABLE daesatu."invites" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON daesatu."invites" FROM PUBLIC, anon, authenticated;
