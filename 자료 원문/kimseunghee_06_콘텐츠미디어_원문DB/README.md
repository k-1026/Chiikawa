# kimseunghee_06_콘텐츠미디어 원문 DB 패키지

> **2026-11-30 안내 — kb v2 구조로 옮겼습니다.** 이 패키지의 `database/` 폴더(마이그레이션·적재·검증 코드)는 없어졌고,
> 모든 패키지가 `자료 원문/_common/` 한 곳의 코드를 씁니다. 실행 방법은 `_common/README.md`, 표·컬럼은 `_common/docs/데이터사전.md` 를 보세요.
> 아래 본문에서 `database/…` 경로와 "마이그레이션 001~005" 설명은 옛 내용입니다. CSV 는 컬럼·형식만 바꿨고 판정과 본문은 그대로입니다
> (`related_chunk_ids`·`target_chunk_ids`·`claim_ids`·`source_ids` → 연결 표 CSV).

`local 리서치/kimseunghee_06_콘텐츠미디어.md`(main 기준 `c061df1`, blob `964975f`)의 주장을 공식 원문과 대조해 Supabase `kb` 스키마에 넣고 에이전트가 검색할 수 있게 만든 패키지입니다. 확인일 2026-11-30. 마무리 직전 main(`c061df1`)에서 MD가 바뀌지 않은 것을 다시 확인했습니다.

## 지표

| 항목 | 값 |
|---|---|
| 근거 청크가 있는 외부 주장 비율 | **14/14 (100%)** |
| 승인 청크 | **11개, 998자** (참고 청크 20개 1,243자) |
| 서지·메타 정보만 담은 청크 | **0** |

이 MD는 근거 대부분이 기사·칼럼이라 승인보다 참고 청크가 많습니다. 주요 판정: 06-04 원 보도자료 확인(15만 회는 1편의 일주일 수치), 상희구 연작은 2021년 10집으로 완간, 유튜브 조회수·구독자는 영상 페이지에서 직접 확인(참고용). 승인 청크 11개 중 사투리와 직접 관련된 것은 1개라, 사투리 질문에는 참고 자료 포함 검색이 필요합니다. 자세한 내용은 `docs/데이터사전.md`.

## 완료 단계

| 단계 | 상태 |
|---|---|
| ① 패키지 생성 | 완료 |
| ② 오프라인 검증 | 완료(오류 0, 경고 0, 재생성 바이트 동일, 사전 검증 스크립트 문제 0건) |
| ③ 테스트 DB 적재 | **미실행**(DB 없음) |
| ④ 검색 적중률 | **미실행**(오프라인 점검만: 기대 청크 20/20 존재) |
| ⑤ 에이전트 연결 | **미실행** — 앱 코드 변경 제안만 작성(docs 7절) |

## 폴더 구조

| 위치 | 내용 |
|---|---|
| `docs/데이터사전.md` | 상세 문서 — 시리즈 대상 목록, 지표, 불일치·미확인, 규칙, 에이전트 연결 제안, 데이터 사전 |
| `data/` | 적재 CSV 11개 + `rule_tests.csv`, `search_tests.csv` |
| `json/` | MD 고정 양식, 코드값 |
| `originals/` | 보관 원문 4개(대구문화예술진흥원·남구청·대구시 보도자료, 원본 MD). 기사·칼럼·상품 페이지는 저작권 때문에 URL과 스냅숏 SHA만 기록 |
| `database/migrations/` | 001~005(K05와 같은 kb 공통 마이그레이션) |
| `database/` | `load_kb.py`, `validate_package.py`, `verify_after_load.sql`, `run_search_tests.py`, `hwp5.py` |
| `tools/build_dataset.py` | 생성기(ID·판정 고정, stale 자동 판정) |
| `.gitattributes`, `.gitignore` | 원문 SHA-256 보호. **최상위에 둘 것** |

## 실행 순서

```powershell
python -I database/validate_package.py
```

```powershell
python -I database/load_kb.py
```

```powershell
python -I database/run_search_tests.py --offline
```

1. 위 세 명령으로 오프라인 검증·사전 점검
2. 테스트용 Supabase에 `database/migrations/` 001 → 005 적용
3. `SUPABASE_DB_URL` 설정 후 `python -I database/load_kb.py --check-db` → `--apply`
4. `database/verify_after_load.sql`, `python -I database/run_search_tests.py`
