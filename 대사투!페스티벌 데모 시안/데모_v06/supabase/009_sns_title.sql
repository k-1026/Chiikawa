-- 올린 게시물 목록: 게시 작업에 목록에 보일 이름(유튜브 제목, 인스타그램 문구 첫 줄)을 더한다.
-- Supabase SQL Editor 에서 한 번 실행한다. 칸을 더하기만 하며 기존 데이터는 바꾸지 않는다.
-- 실행하기 전에도 게시와 '올린 게시물' 목록은 동작한다(제목만 비어 보인다).

ALTER TABLE daesatu."sns_jobs" ADD COLUMN IF NOT EXISTS "title" TEXT NOT NULL DEFAULT '';
