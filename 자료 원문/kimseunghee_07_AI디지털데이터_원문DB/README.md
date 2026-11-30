# kimseunghee_07_AI디지털데이터 원문 DB 패키지

`local 리서치/kimseunghee_07_AI디지털데이터.md`(main `629db73`, blob `4f72f66`, 마지막 변경 커밋 `5f61dc4`)의 주장을 공식 원문과 대조해
Supabase `kb` 스키마에 넣을 수 있게 만든 패키지입니다. 2026-11-30 에 kb v2 구조로 갱신했습니다(ID 는 v1 과 같음).
마치기 직전 `git fetch` 로 다시 확인했을 때 main 은 `96c2152` 로 바뀌어 있었지만 이 MD 의 blob 은 `4f72f66` 그대로였습니다(stale 주장 0).

## 지표

| 항목 | 값 |
|---|---|
| 근거 청크가 있는 외부 주장 비율 | **19/19 (100%)** |
| 승인 청크 | **34개, 2,165자** (전체 50개: 승인 34·참고 13·내부 3, 보류 0) |
| 지역별 승인 청크 | 경상 13, 전국 12, 강원·경상 8, 대구 1 |
| 서지·메타 정보만 담은 청크 | **0** |
| 원문 | 18건(보관 8, 저작권 때문에 URL·스냅숏 해시만 10). 원문 미확인 0, OCR 대상 0 |
| 규칙 | 차단·경고 5 + 전역 지시 2 |

## 단계별 상태

| 단계 | 상태 |
|---|---|
| ① 패키지 생성 | 함 |
| ② 오프라인 검증 | 함(오류 0, 품질 오류 0, 경고 0) |
| ③ 임시 DB 실행 검사 | 함 — PGlite 흉내 환경. 결과 `../_common/check_results/점수표.md` |
| ④ 실제 Supabase 테스트 적재 | **안 함** |
| ⑤ 실제 임베딩 검색 적중률 | **안 함**(임베딩 컬럼은 비어 있음 — 적재 후 임베딩 생성 필요) |
| ⑥ 에이전트 연결 | **안 됨** — 앱 변경 제안만 `../_common/docs/에이전트_연결.md` |

## 폴더 구조

| 위치 | 내용 |
|---|---|
| `docs/패키지_상세.md` | 대상 목록, 지표, 불일치·미확인 목록, 규칙, 파일별 대상 표, 검색 점검, 이전 대비 변경 |
| `data/` | 표마다 CSV 하나(연결 표 포함 14개) + `rule_tests.csv`, `search_tests.csv` |
| `json/` | MD 고정 양식, 코드값 |
| `originals/` | 보관 원문 8개. 기사·기업 누리집은 URL 과 스냅숏 SHA 만 기록 |
| `tools/build_dataset.py` | 생성기(재실행해도 ID·판정 동일). CSV 를 고칠 때는 이 파일을 고쳐 다시 만든다 |
| `../_common/` | 모든 패키지가 함께 쓰는 마이그레이션·적재·검증 코드와 실행 검사 |

## 실행 순서 (`자료 원문/` 에서)

```powershell
python -I kimseunghee_07_AI디지털데이터_원문DB/tools/build_dataset.py
```

```powershell
python -I _common/database/validate_package.py kimseunghee_07_AI디지털데이터_원문DB
```

```powershell
python -I _common/tools/run_db_checks.py
```

실제 DB 적재 순서와 환경변수는 `../_common/README.md` 에 있습니다.
