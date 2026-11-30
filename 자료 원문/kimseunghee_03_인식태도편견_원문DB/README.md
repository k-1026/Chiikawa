# kimseunghee_03_인식태도편견 원문 DB 패키지

> **2026-11-30 안내 — kb v2 구조로 옮겼습니다.** 이 패키지의 `database/` 폴더(마이그레이션·적재·검증 코드)는 없어졌고,
> 모든 패키지가 `자료 원문/_common/` 한 곳의 코드를 씁니다. 실행 방법은 `_common/README.md`, 표·컬럼은 `_common/docs/데이터사전.md` 를 보세요.
> 아래 본문에서 `database/…` 경로와 "마이그레이션 001~005" 설명은 옛 내용입니다. CSV 는 컬럼·형식만 바꿨고 판정과 본문은 그대로입니다
> (`related_chunk_ids`·`target_chunk_ids`·`claim_ids`·`source_ids` → 연결 표 CSV).

`local 리서치/kimseunghee_03_인식태도편견.md`(main 기준 `238fbdb`, blob `3ae3904`)의 주장을 공식 원문과 대조해 Supabase `kb` 스키마에 넣고 에이전트가 검색할 수 있게 만든 패키지입니다. 확인일 2026-11-30. 마무리 직전 main(`e3239d5`)에서 MD가 바뀌지 않은 것을 다시 확인했습니다.

## 지표

| 항목 | 값 |
|---|---|
| 근거 청크가 있는 외부 주장 비율 | **15/15 (100%)** |
| 승인 청크 | **12개, 1,098자** |
| 서지·메타 정보만 담은 청크 | **0** |

자세한 결과·불일치·규칙·에이전트 연결 제안은 `docs/데이터사전.md`.

## 완료 단계

| 단계 | 상태 |
|---|---|
| ① 패키지 생성 | 완료 |
| ② 오프라인 검증 | 완료(오류 0, 경고 0, 재생성 바이트 동일) |
| ③ 테스트 DB 적재 | **미실행**(DB 없음) |
| ④ 검색 적중률 | **미실행**(오프라인 점검만: 기대 청크 18/18 존재) |
| ⑤ 에이전트 연결 | **미실행** — 앱 코드 변경 제안만 작성(docs 7절) |

## 폴더 구조

| 위치 | 내용 |
|---|---|
| `docs/데이터사전.md` | 상세 문서 |
| `data/` | 적재 CSV 11개 + `rule_tests.csv`, `search_tests.csv` |
| `json/` | MD 고정 양식, 코드값 |
| `originals/` | 보관 원문 9개(보고서 PDF 3개 약 37MB 포함) |
| `database/migrations/` | 001~005(K02와 같은 공통 마이그레이션. 005 = 규칙 적용 범위·패키지 간 같은 문장 검색 중복 제거) |
| `database/` | `load_kb.py`, `validate_package.py`, `verify_after_load.sql`, `run_search_tests.py` |
| `tools/build_dataset.py` | 생성기(ID·판정 고정, stale 자동 판정) |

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

1. 위 세 명령으로 오프라인 검증·사전 점검(PDF 대조에 `pypdf` 필요)
2. 테스트용 Supabase에 `database/migrations/` 001 → 005 적용
3. `SUPABASE_DB_URL` 설정 후 `python -I database/load_kb.py --check-db` → `--apply`
4. `database/verify_after_load.sql`, `python -I database/run_search_tests.py`
