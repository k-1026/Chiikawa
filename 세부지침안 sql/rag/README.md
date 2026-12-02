# RAG 임베딩 준비 (작업 2)

> 입력: king 브랜치 `자료 원문/hyunhee_D_통합표_원문DB/잡다한거/` 의 `knowledge_chunks.csv`(180개), `source_sections.csv`, `source_documents.csv`.
> 청크는 다시 자르지 않는다 — 청크 ID가 근거 연결·수치·규칙에서 참조되기 때문. 청크를 **묶은 단위**에 임베딩을 단다.

## 파일
| 파일 | 내용 |
|---|---|
| `build_embedding_units.py` | 청크 묶기(+ `--embed` 때만 API 임베딩). 기본은 묶음만, `embedding: null` |
| `embedding_units.jsonl` | 생성물 110줄 (`unit_id, source_id, source_block_id, chunk_ids[], chunk_input_hashes[], approval_status, char_count, embed_text, embed_text_hash, model, embedding`) |
| `embedding_units_load.sql` | 같은 내용의 upsert SQL (service_role 로 실행, 지우는 문장 없음) |
| `migrations/20261201000005_kb_embedding_units.sql` | `kb.embedding_units` 표, `kb.search_units()` 검색, `kb.check_embedding_units()` 검증 |
| `test_embedding_units.py` | 검증 테스트 10개 |

## 묶음 규칙
- 같은 `source_id` → 같은 `source_block_id` → 같은 `approval_status`, `order_no` 순서. 겹치기 없음.
- 승인 상태가 다른 청크는 한 묶음에 넣지 않는다 (approved / reference_only / internal 각각 따로). **pending 4개는 제외.**
- 1000자(embed_text 기준)를 넘으면 블록 안에서 나눈다.
- `embed_text` = 원문 제목 + 블록 제목 + 청크마다(`short_title` + `search_context` + `text_original`).
- `unit_id` = `EMB-<source_block_id>-<NN>` — 같은 입력이면 항상 같다 (입력 순서를 뒤집어도 같은지 테스트함).
- `chunk_input_hashes` = 청크마다 `md5(short_title || E'\n' || text_original)` — DB의 `knowledge_chunks.embedding_input_hash`와 같은 식. 적재 뒤 청크 본문이 바뀌면 검색이 그 묶음을 빼서 옛 임베딩을 쓰지 않는다.

## 실행 결과 (2026-12-01)
```
청크 180개 → 묶음 110개 (묶인 청크 176개)
길이(embed_text): 최소 69 · 25% 130 · 중간 164 · 75% 230 · 최대 888
승인 상태별 묶음: approved 65 · reference_only 40 · internal 5
묶음당 청크 수: 1개 68 · 2개 27 · 3개 9 · 4개 4 · 5개 1 · 6개 1
제외된 청크 4개: CHK-JUNG-C1~C4-001 (pending)
```
**목표 길이 500~1000자는 거의 채워지지 않는다 (109개가 500자 미만).** 원본 블록이 작기 때문(청크 중간값 44자, 블록당 평균 1.6개). 블록 경계를 넘지 않는 규칙을 지키면 이게 최대다.
비교로 절(`parent_section_id`) 단위로 묶어도 63개 중 52개가 500자 미만이라 큰 차이는 없다. 지금 규칙을 유지했다.

## 테스트
```
python -X utf8 -I output/rag/test_embedding_units.py
```
chunk_ids가 원본 CSV에 모두 있음 · 묶음 안 승인 상태가 하나 · pending 제외 · 쓸 수 있는 청크가 정확히 한 번씩 · 같은 원문·블록·원문 순서 · 길이 제한 · embed_text에 제목·원문 포함 · 해시 식이 DB와 같음 · unit_id 고유·결정적 · JSONL이 다시 만든 결과와 같음 → **10개 통과**.

## SQL (마이그레이션 5)
- 1~4번(`자료 원문/_common/database/migrations/`) 다음에 실행. 번호를 005로 붙였다 (HANDOFF·CLAUDE.md의 "003"은 001·002만 있던 때 기준 — 지금 main 패키지엔 003·004가 이미 있음).
- `kb.embedding_units`: `unit_id` PK, `chunk_ids text[]`, `source_id` FK, 원문 블록 FK(같은 원문의 블록 단계), `approval_status`(pending 불가), `embed_text`, `model`, `embedding vector(768)`, `created_at`. HNSW 코사인 인덱스.
- **차원 768**: 1번 파일의 `knowledge_chunks.embedding vector(768)`과 맞췄다. 다른 차원의 모델을 쓰면 두 곳을 함께 바꿔야 한다.
- `kb.search_units(query_embedding, include_reference, k)`: 기본 approved만, 결과에 `chunk_ids`·`usable_as_fact`·`warnings` 포함. 묶음의 청크가 하나라도 없거나, 2번 파일 `kb.v_chunk_gate`에서 막혔거나(pending·차단 규칙), 본문이 바뀌었으면 그 묶음은 빠진다. (CLAUDE.md의 "chunk_usability로 막힌 청크 제외"는 `chunk_usability`가 쓰는 같은 판정 뷰 `v_chunk_gate`로 구현.)
- `kb.check_embedding_units()`: 적재 뒤 실행, 0행이면 정상 (없는 청크·승인 상태 불일치·다른 원문/블록·중복).
- 권한: **1·2번 파일과 같은 규칙**을 따랐다 — 표는 service_role만 select·insert·update(삭제 권한 없음), anon은 아무것도 못 함, authenticated는 `search_units`(security definer)로만 읽는다.
  CLAUDE.md는 "authenticated 읽기"라고 적었지만 기존 kb 표는 모두 authenticated에게 직접 읽기를 주지 않으므로 기존 방식에 맞췄다.
- drop·delete·truncate 없음. 재실행 안전(create if not exists, create or replace).
- ⚠️ **실제 DB에서 실행해 보지 못했다.** 이 컴퓨터의 PostgreSQL 18에 pgvector가 없다. Supabase 개발 프로젝트(또는 브랜치)에서 1~5번을 순서대로 돌려 확인해야 한다.

## Supabase 적재 순서
1. 마이그레이션 1~4 적용 → `load_kb.py --apply` → Storage 업로드 → `verify_after_load.sql` (기존 순서)
2. 마이그레이션 5 적용
3. 임베딩: `EMBEDDING_API_KEY`(필요하면 `EMBEDDING_API_URL`) 환경변수를 두고
   `python -X utf8 -I output/rag/build_embedding_units.py --embed --model <모델> --sql-out units.sql` → `units.sql`을 service_role로 실행
   (모델은 768차원을 내는 것으로. OpenAI 호환 `/v1/embeddings`에 `dimensions: 768`을 보낸다. 키는 파일에 쓰지 않는다.)
4. `select * from kb.check_embedding_units();` → 0행 확인
5. **Supabase 대시보드 → Project Settings → API → Exposed schemas 에 `kb` 추가** (기본은 `public`만 API에 공개 — 추가하지 않으면 REST/RPC로 `kb.search_units`를 부를 수 없다).

## 아직 정할 것
- 임베딩 모델 (HANDOFF 미정 3번). 768차원이 아니면 1번·5번 파일의 차원을 함께 바꿔야 한다.
- 묶음이 짧은 문제를 그대로 둘지 (위 "실행 결과").
