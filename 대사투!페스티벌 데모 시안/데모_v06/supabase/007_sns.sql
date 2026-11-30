-- SNS 게시: 연결 계정(토큰은 서버가 암호화한 값), 게시 권한, 계정 연결용 일회용 state, 게시 작업.
-- Supabase SQL Editor 에서 한 번 실행한다. 새 표만 만들며 기존 표·데이터는 바꾸지 않는다.
-- 실행하기 전에는 서버의 SNS 기능만 꺼져 있다. 사용자 표와는 외래키를 걸지 않는다.

CREATE TABLE IF NOT EXISTS daesatu."sns_accounts" (
  "provider" TEXT PRIMARY KEY,
  "account_id" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "secret" TEXT NOT NULL,
  "expires_at" BIGINT NOT NULL,
  "refreshed_at" BIGINT NOT NULL,
  "connected_by" BIGINT NOT NULL,
  "connected_at" BIGINT NOT NULL,
  "needs_reconnect" BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS daesatu."sns_posters" (
  "user_id" BIGINT PRIMARY KEY,
  "granted_by" BIGINT NOT NULL,
  "granted_at" BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS daesatu."sns_states" (
  "state" TEXT PRIMARY KEY,
  "provider" TEXT NOT NULL,
  "user_id" BIGINT NOT NULL,
  "session" TEXT NOT NULL,
  "code" TEXT NOT NULL DEFAULT '',
  "expires_at" BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS daesatu."sns_jobs" (
  "id" TEXT PRIMARY KEY,
  "user_id" BIGINT NOT NULL,
  "provider" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "account_id" TEXT NOT NULL,
  "state" TEXT NOT NULL,
  "fingerprint" TEXT NOT NULL,
  "remote_id" TEXT NOT NULL DEFAULT '',
  "link" TEXT NOT NULL DEFAULT '',
  "note" TEXT NOT NULL DEFAULT '',
  "instance" TEXT NOT NULL,
  "created_at" BIGINT NOT NULL,
  "updated_at" BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS sns_jobs_fingerprint ON daesatu.sns_jobs(fingerprint);
CREATE INDEX IF NOT EXISTS sns_jobs_user ON daesatu.sns_jobs(user_id, created_at);

ALTER TABLE daesatu."sns_accounts" ENABLE ROW LEVEL SECURITY;
ALTER TABLE daesatu."sns_posters" ENABLE ROW LEVEL SECURITY;
ALTER TABLE daesatu."sns_states" ENABLE ROW LEVEL SECURITY;
ALTER TABLE daesatu."sns_jobs" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON daesatu."sns_accounts", daesatu."sns_posters", daesatu."sns_states", daesatu."sns_jobs" FROM PUBLIC, anon, authenticated;
