# kimseunghee_07_AI디지털데이터 원문 DB 패키지

`local 리서치/kimseunghee_07_AI디지털데이터.md`(main 기준 `629db73`, blob `4f72f66`)의 주장을 공식 원문과 대조해 Supabase `kb` 스키마에 넣고 에이전트가 검색할 수 있게 만든 패키지입니다. 확인일 2026-11-30. 마무리 직전 main(`629db73`)에서 MD가 바뀌지 않은 것을 다시 확인했습니다.

## 지표

| 항목 | 값 |
|---|---|
| 근거 청크가 있는 외부 주장 비율 | **19/19 (100%)** |
| 승인 청크 | **34개, 2,084자** |
| 서지·메타 정보만 담은 청크 | **0** |

주요 판정: AI허브 경상도 방언 데이터에 대구 화자가 포함된다는 것은 설명서 예시로 확인(비율은 없음), 이용정책에 "AI 학습용으로만 사용" 조건이 있음, 사투리 변환 무료 웹 서비스 2건 확인(MD는 '찾지 못함'), CES 2026 수상작은 사투리 모델이 아님. 자세한 내용은 `docs/데이터사전.md`.

## 완료 단계

| 단계 | 상태 |
|---|---|
| ① 패키지 생성 | 완료 |
| ② 오프라인 검증 | 완료(오류 0, 경고 0, 재생성 바이트 동일) |
| ③ 테스트 DB 적재 | **미실행**(DB 없음) |
| ④ 검색 적중률 | **미실행**(오프라인 점검만: 기대 청크 20/20 존재) |
| ⑤ 에이전트 연결 | **미실행** — 앱 코드 변경 제안만 작성(docs 7절) |

## 폴더 구조

| 위치 | 내용 |
|---|---|
| `docs/데이터사전.md` | 상세 문서 — 시리즈 대상 목록, 지표, 불일치·미확인, 규칙, 에이전트 연결 제안, 데이터 사전 |
| `data/` | 적재 CSV 11개 + `rule_tests.csv`, `search_tests.csv` |
| `json/` | MD 고정 양식(데이터셋 확인 항목 포함), 코드값 |
| `originals/` | 보관 원문 8개(AI허브 페이지 2·이용정책·설명서 PDF·설명서 HWP, 과기정통부 보도자료 HWPX, 국립국어원 말뭉치 설명 PDF, 원본 MD). 기사·기업 누리집은 URL과 스냅숏 SHA만 기록 |
| `database/migrations/` | 001~005(K06과 같은 kb 공통 마이그레이션) |
| `database/` | `load_kb.py`, `validate_package.py`, `verify_after_load.sql`, `run_search_tests.py`, `hwp5.py`(hwp 글자 추출) |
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

1. 위 세 명령으로 오프라인 검증·사전 점검(PDF 대조에 `pypdf` 필요)
2. 테스트용 Supabase에 `database/migrations/` 001 → 005 적용
3. `SUPABASE_DB_URL` 설정 후 `python -I database/load_kb.py --check-db` → `--apply`
4. `database/verify_after_load.sql`, `python -I database/run_search_tests.py`
