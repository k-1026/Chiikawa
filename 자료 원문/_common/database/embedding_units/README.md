# RAG 임베딩 (작업 2)

> 위치: king `자료 원문/_common/database/embedding_units/` (2026-12-02 올림). 마이그레이션 005는 `../migrations/`. 실제 임베딩은 `gemini_embed.py`(웹과 같은 방식)로 했다 — 아래 "임베딩" 장.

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
python -X utf8 -I test_embedding_units.py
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
- ✅ **시험용 Supabase 프로젝트에서 실행 확인 (2026-12-02, PostgreSQL 17.12).** 빈 프로젝트에 1~5번을 순서대로 적용하고 아래 적재 순서를 끝까지 돌렸다.
  - 1~4번 적용 → `load_kb.py --all --apply` 21개 패키지 성공 → Storage 원본 208개 업로드·대조 일치 → `verify_after_load.sql` 15개 항목 모두 기대값과 같음
  - 5번 적용 → `embedding_units_load.sql`로 묶음 110개 적재(approved 65·reference_only 40·internal 5, 임베딩은 아직 없음) → `kb.check_embedding_units()` **0행** → `kb.search_units()` 호출 정상(임베딩이 없어 결과 0건)
  - 권한: anon은 `search_units` 실행·표 읽기 모두 불가, authenticated는 `search_units` 실행만 가능 — 설계대로
  - 처음 5번 파일에는 컬럼 9개의 설명(comment)이 없어 `verify_after_load.sql`의 "comment 가 없는 kb 표·컬럼" 검사가 9로 나왔다 → 설명을 추가해 0으로 맞춤. **5번 적용 뒤에도 `verify_after_load.sql`을 다시 돌릴 것.**
- ✅ **운영 프로젝트(웹이 쓰는 DB)에 적용 (2026-12-02).** 1~4번과 원문·Storage는 이미 적재돼 있어(건수가 king 자료와 같음, 확인 SQL 15개 통과) 다시 돌리지 않았다. 5번 적용 + 묶음 110개 적재만 함 → `check_embedding_units()` 0행, 확인 SQL 15개 모두 통과, 웹이 쓰는 `kb.search_chunks` 정상. 임베딩은 아직 없음.

## Supabase 적재 순서
> 준비: `pip install "psycopg[binary]" pypdf`. 연결 문자열은 **Session pooler** 주소(Direct 주소는 IPv6 전용이라 접속 안 될 수 있음), `[YOUR-PASSWORD]`의 대괄호까지 지울 것. `SUPABASE_URL`은 `https://<ref>.supabase.co`까지만(뒤에 `/rest/v1/`을 붙이면 Storage 업로드가 404).
> Storage 업로드 중 연결이 끊기면(WinError 10054) `load_kb.py --upload-originals`를 다시 돌리면 된다(덮어쓰기). 자주 끊기면 파일마다 재시도하는 방식으로 이어서 올린다.
1. 마이그레이션 1~4 적용 → `load_kb.py --apply` → Storage 업로드 → `verify_after_load.sql` (기존 순서)
2. 마이그레이션 5 적용
3. 임베딩: `EMBEDDING_API_KEY`(필요하면 `EMBEDDING_API_URL`) 환경변수를 두고
   `python -X utf8 -I build_embedding_units.py --embed --model <모델> --sql-out units.sql` → `units.sql`을 service_role로 실행
   (모델은 768차원을 내는 것으로. OpenAI 호환 `/v1/embeddings`에 `dimensions: 768`을 보낸다. 키는 파일에 쓰지 않는다.)
4. `select * from kb.check_embedding_units();` → 0행 확인
5. **Supabase 대시보드 → Project Settings → API → Exposed schemas 에 `kb` 추가** (기본은 `public`만 API에 공개 — 추가하지 않으면 REST/RPC로 `kb.search_units`를 부를 수 없다).

## 임베딩 (운영 적용 2026-12-02)
- 모델: **`gemini-embedding-001`** — 웹(`데모_v06` `rgh.py`)이 쓰는 모델과 같다. 운영 DB의 `daesatu.knowledge_chunks` 3개를 다시 임베딩해 저장값과 유사도 1.0으로 확인.
- 방식도 웹과 같게: google-genai `embed_content`, `task_type=RETRIEVAL_DOCUMENT`, `output_dimensionality=768`, 길이 1로 정규화. 질문은 `RETRIEVAL_QUERY`로 임베딩해 `kb.search_units`에 넣는다.
  (`build_embedding_units.py --embed`의 OpenAI 호환 방식은 task_type을 못 넣어 웹과 달라지므로 쓰지 않았다.)
- 결과: 110개 모두 채움, 길이 1.000, `check_embedding_units()` 0행, 확인 SQL 15개 통과. "치맥페스티벌 방문객 수" 같은 질문에 관련 묶음이 위에 나옴.
- **나머지 20개 패키지도 추가 (2026-12-02).** 같은 규칙으로 `build_embedding_units.py --data-dir <패키지 data 폴더>`를 돌려 묶음 705개(청크 834개 중 831개, pending 3개 제외: CHK-K01-NK05/KSPDF/KCI-001)를 만들고 운영 DB에 넣은 뒤 같은 방식으로 임베딩. 결과 파일은 `embedding_units_20packages/<패키지>.jsonl·.sql`(임베딩 없는 상태).
- **지금 운영 DB:** 묶음 **815개**(21개 패키지 전부, 원문 409개), 임베딩 815개 모두 `gemini-embedding-001`·길이 1.000, `check_embedding_units()` 0행, 확인 SQL 15개 통과, `search_chunks` 정상.
- 검색 예: "대구 사람들은 사투리를 어떻게 생각하나요" → 경북 청년층 방언 태도 논문, "팝업스토어 성공 사례" → 제주 성수동 팝업·치맥 서울 팝업, "캐릭터 굿즈 마케팅" → 수성구 '뚜비' 굿즈.
- 참고: 같은 원문이 여러 패키지에 따로 들어 있는 경우(예: KCI 『영주어문』 62가 K03·K04·KGS)가 있어 검색 결과에 비슷한 묶음이 겹쳐 나올 수 있다. 원문 ID가 패키지마다 달라 DB에서는 다른 원문으로 본다.
- **청크 표 `kb.knowledge_chunks` 1,014개도 임베딩 (2026-12-02).** 웹 `kb.search_chunks`가 쓰는 표. 입력은 `short_title + 줄바꿈 + text_original`(= `embedding_input_hash` 식), `embedding`·`embedding_model`·`embedded_text_hash`를 함께 채움 → 1,014개 모두 해시 일치. Gemini 무료 한도(모델·프로젝트당 하루 1,000건)에 걸려 키 두 개로 나눠 채움.
  - `search_chunks(질문, 질문 임베딩(RETRIEVAL_QUERY), …)`로 시험: ST-K04-01 6위→4위, ST-K04-16 8위→1위. ST-K02-15는 기대 청크(UN-003 영문 표)가 밀렸지만 1·2위가 UN-002·UN-001(제주어만 등재)이라 답 내용은 맞음.
  - 웹 `kb_pg_v06.py`는 아직 `search_chunks`에 NULL 벡터를 넘김 → 질문 임베딩을 넘기도록 바꿔야 웹에서 효과가 남.
- ⚠️ `embedding_units_load.sql`·`embedding_units_20packages/*.sql`을 **다시 실행하면 해당 묶음의 임베딩이 NULL로 덮인다**(upsert가 model·embedding도 바꿈). 다시 넣었으면 임베딩도 다시 만들 것.

## 아직 정할 것
- 묶음이 짧은 문제를 그대로 둘지 (위 "실행 결과").

## ⚠️ 줄바꿈과 청크 해시 (2026-12-02 운영 DB에서 확인)
- `build_embedding_units.py`는 CSV를 줄바꿈을 바꿔(`\r\n` → `\n`) 읽는다. 반면 `load_kb.py`는 CSV를 그대로(`\r\n` 유지) 적재한다. 그래서 **본문이 여러 줄이고 CSV에 `\r\n`으로 저장된 청크**는 묶음의 `chunk_input_hashes`와 DB의 `embedding_input_hash`가 달라져, 그 묶음이 `kb.search_units` 의미 검색에서 빠진다.
- 2026-12-02 운영 DB에서 이 때문에 묶음 90개(청크 98개)가 빠져 있었다. 청크마다 글자는 같고 줄바꿈만 다른 것을 확인한 뒤 묶음의 해시를 DB 값으로 바꿔 해결(0개).
- 같은 패키지를 다시 적재해 본문 줄바꿈이 바뀌면 청크 임베딩도 옛 것으로 표시된다(`embedded_text_hash` ≠ `embedding_input_hash`) → `gemini_embed.py chunks`로 그 청크만 다시 임베딩.
- **적재·임베딩 뒤 꼭 확인:**
  ```sql
  -- 의미 검색에서 빠진 묶음 (0이어야 함)
  select count(*) from kb.embedding_units u where exists (
    select 1 from unnest(u.chunk_ids, u.chunk_input_hashes) x(cid, h)
    join kb.knowledge_chunks k on k.chunk_id = x.cid where k.embedding_input_hash <> x.h);
  -- 옛 청크 임베딩 (0이어야 함)
  select count(*) from kb.knowledge_chunks where embedded_text_hash is distinct from embedding_input_hash;
  ```
- 이 폴더의 `*.jsonl`·`*.sql`은 줄바꿈을 바꿔 읽은 값이라, 다시 실행하면 위 문제가 다시 생길 수 있다. 다시 넣었다면 위 확인을 돌리고 어긋난 묶음의 해시를 DB 값에 맞춘다.
