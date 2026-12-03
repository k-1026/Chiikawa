# _common — kb 원문 DB 공통 코드

`자료 원문/` 아래 모든 `*_원문DB` 패키지가 함께 쓰는 마이그레이션·적재·검증 코드입니다.
패키지에는 데이터(`data/`)·원문(`originals/`)·문서·생성기만 두고, DB 구조와 코드는 여기 한 곳에만 둡니다.

## 폴더 구조

| 위치 | 내용 |
|---|---|
| `database/migrations/` | 마이그레이션 4개(표·제약·표 권한 → 조회 함수·뷰와 그 권한 → 설명·보관 버킷 → 제약 보강). **이 폴더에만 있음** |
| `database/codes/` | 코드표 CSV(지역, 검토 유형, 규칙 주제). 새 값이 필요하면 여기에 행을 추가 |
| `database/load_kb.py` | 적재 스크립트(기본은 사전 점검, `--apply` 로 적재) |
| `database/validate_package.py` | 패키지 오프라인 검증(일관성 경고: 다른 패키지의 같은 원문·같은 본문 청크 값 차이, 제목 지역 ≠ 지역 칸인데 적용 범위 없음, 기준 시점 없는 수치) |
| `database/verify_after_load.sql` | 적재 후 확인 SQL(모든 행의 actual = expected) |
| `database/check_consistency.sql` | 적재 후 일관성 점검 목록(읽기 전용, 0건이 목표 — 사람이 정리) |
| `database/kb_spec.py`, `kb_text.py`, `hwp5.py` | 적재 규격, 원문 글자 추출 |
| `tools/run_db_checks.py` | 임시 DB 실행 검사(채점표 항목을 실제로 실행해 점수표 작성) |
| `tools/pglite_server.mjs`, `package.json` | 임시 DB(내장 PGlite) |
| `tools/convert_to_v2.py` | 패키지 CSV 를 v2 형식으로 바꾸는 변환기(생성기가 마지막에 부름) |
| `docs/데이터사전.md` | 표·컬럼·타입·NULL·설명(카탈로그에서 생성) |
| `docs/에이전트_연결.md` | 호출 방법, 역할, 스키마 노출 설정, 경고 전달, 실행하지 않은 단계 |
| `docs/변환_보고.md` | 기존 패키지를 v2 로 바꾼 내용과 사람이 정해야 하는 목록 |
| `check_results/` | 마지막 실행 검사 결과(점수표, 검사 자체 시험, 적재 로그) |

## 처음 한 번

```powershell
pip install "psycopg[binary]" pypdf
```

```powershell
npm install --prefix _common/tools
```

## 실행 순서 (`자료 원문/` 에서)

1. 패키지 만들기·고치기: `python -I <패키지>/tools/build_dataset.py` — CSV 는 손으로 고치지 않고 생성기를 고쳐 다시 만듭니다.
2. 오프라인 검증:

```powershell
python -I _common/database/validate_package.py --all
```

3. 임시 DB 실행 검사(실제 DB 에 접속하지 않음. 127.0.0.1 의 메모리 DB 만 씀):

```powershell
python -I _common/tools/run_db_checks.py
```

```powershell
python -I _common/tools/run_db_checks.py --self-test
```

4. 실제 DB 적재(테스트용 Supabase 부터). 이 저장소에서는 **실행하지 않았습니다.**
   1. `database/migrations/` 의 파일 4개를 이름 순서대로 적용
   2. 환경변수 `SUPABASE_DB_URL`(필요하면 `KB_DB_ROLE=service_role`) 설정
   3. `python -I _common/database/load_kb.py --all --check-db` → `--all --apply`
   4. `_common/database/verify_after_load.sql` 실행 → 이어서 `_common/database/check_consistency.sql` 로 일관성 목록 확인
   5. 원문 파일: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` 설정 후 `--all --upload-originals` → `--all --verify-storage`
   6. 임베딩 생성(앱 쪽 단계 — `docs/에이전트_연결.md` 4절). 임베딩 컬럼은 비어 있습니다.

적재 순서(FK 의존 순서): 코드표 3개 → source_documents → md_documents → source_sections → knowledge_chunks → chunk_links → md_claims
→ evidence_links → domain_figures → domain_places → operating_rules → rule_targets → review_issues → review_issue_claims → review_issue_sources.
패키지마다 한 트랜잭션이고, 같은 ID 는 갱신(upsert)합니다. 어떤 행도 지우지 않으며, 패키지에서 빠졌는데 DB 에 남은 행은 알려 주기만 합니다.
형식이 잘못된 행은 `<패키지>/load_errors/` 에 남깁니다. 비밀값은 환경변수로만 받습니다.

## 값 규칙

- CSV 는 UTF-8, 영문 컬럼명, 한 행 한 레코드. 빈 칸은 NULL. 날짜 `YYYY-MM-DD`, 참/거짓 `true`/`false`.
- 상태: `approved`(등급 S·A + 보관 원문 글자 대조 — DB 제약으로 강제) / `reference_only` / `internal` / `pending`.
- 여러 ID 를 `;` 로 이어 쓰지 않습니다. 연결은 연결 표 CSV 로 둡니다.
- 규칙은 적용 방식이 하나 있어야 합니다: 조건(`match_*`) / 대상 청크(`rule_targets.csv`) / 전역 지시(`enforcement = directive`).
- 지역(`region`)은 필수이고 `database/codes/regions.csv` 에 있는 값만 씁니다. 알 수 없으면 `미상`.
- 원문 대조에서 허용하는 정규화: 공백 제거, HTML 태그 제거·문자 참조 해제, 유니코드 NFC.

## 마이그레이션 적용 이력 확인(2026-11-30)

저장소 기록(각 패키지 README 의 단계 표, 커밋 메시지)에는 옛 마이그레이션(패키지별 001~005)을 **어떤 DB 에도 적용한 기록이 없습니다**
(모두 "Postgres 가 없어 실행해 보지 않음" 또는 "미실행"). 그래서 v2 는 빈 DB 에 처음 적용하는 구조로 정리했습니다.
만약 옛 구조가 적용된 DB 가 있다면 1번 파일이 알아볼 수 있는 오류 메시지로 멈춥니다(기존 표를 고치거나 지우지 않음).
그 경우 데이터를 보존하는 업그레이드 마이그레이션을 따로 만들어야 합니다.

## 앞으로 구조를 바꿀 때

- 있는 파일을 고치지 말고 새 번호의 파일을 추가합니다(`alter table … add column if not exists`, 이름 있는 제약은 존재 확인 후 추가).
- 함수·뷰와 그 권한·설명은 2번 파일에서만 정의합니다. 표 권한은 1번 파일에서 처음부터 닫혀 있습니다.
- 바꾼 뒤에는 `run_db_checks.py --write-dictionary` 로 데이터 사전을 다시 만들고 전체 검사를 처음부터 실행합니다.
