# 마케팅 AI 전체 정리

기준: 2026-11-30. 대상 사이트: https://daesatu-festival-v06.vercel.app
상태가 바뀌면 이 문서를 고친다. "확인 못 함"은 시험이나 문서 확인을 하지 않았다는 뜻이다.

## 1. 한눈에

| # | 기능 | 실사이트 | 상태 | 바로 반영하려면 |
|---|---|---|---|---|
| A | 참고 영상 검색 | 켜짐 | 완성·배포됨 | 없음 |
| B | 영상 업로드(유튜브, 브라우저에서 직접) | 화면만 있고 버튼 꺼짐 | `GOOGLE_CLIENT_ID` 없음, 실제 업로드 시험 안 함. `claude/sns-publish` 코드에서는 C 로 교체함 | C 배포 때 교체 |
| C | 계정 연결 후 업로드: 유튜브·인스타 릴스·인스타 캐러셀 | 없음 | **코드·설정 안내 작성, 배포 전**, 실제 연결 시험 안 함 (5절) | 전체 검토·main 합치기 → DB → 키 → 배포 승인 → 연결 시험 (10절) |
| D | 캐러셀 자동 생성 | 없음 | 설계만 승인 | 구현 계획 작성부터 |
| E | 참고 영상 → 대키미·외지몽 영상 생성 | 없음 | 시험용 스크립트만 완성, 실제 생성 0회 | 실제 시험 → 사이트용 설계·구현 |
| F | 내 마케팅 결과물 | "준비 중" 안내만 | 저장 기능 없음 | 설계부터 |
| G | 마케팅 문구·이미지 생성 | 없음 | 구현 계획 없음 | 설계부터 |

실사이트 상태는 2026-11-30 `/api/status` 로 확인했다: `ai` 켜짐, `reference_search` 켜짐, `google_client_id` 비어 있음.

## 2. 화면 구성

상단 영역 **마케팅 AI** 의 탭 3개 (`app_v06.js` `areaHeader`).

| 탭 | 주소 | 지금 | 목표 |
|---|---|---|---|
| 새 마케팅 만들기 | `#refs` | 참고 영상 검색 | 검색 → (E) 영상 만들기, (D) 캐러셀 만들기 |
| 영상 업로드 (C 코드에서는 **SNS 업로드**) | `#upload` | 유튜브 카드(꺼짐) + 인스타 "준비 중" | 계정 연결 + 카드 3개 (C, 코드 완료·배포 전) |
| 내 마케팅 결과물 | `#mktmine` | 빈 안내 화면 | 만든 문구·이미지·영상 보관 (F) |

데모 사이트 작업 순서(2026-11-26 결정): 내용 확정 → 기능 시험 → 데모 사이트 반영 → 디자인 한 번에.

## 3. A. 참고 영상 검색 (배포됨)

- 코드: `V6/backend/youtube_v06.py`, `app_v06.js` `referenceSearch`·`videoItem`, 시험 `tests/test_youtube_v06.py`
- API: `POST /api/references {query, period, agree}` → `{videos, challenge, period}`
- 외부: YouTube Data API v3 (`search.list`, `videos.list`, `channels.list`), 키 `YOUTUBE_API_KEY`
- 규칙: 검색어 2~100자. 기간 3일·7일(기본)·2주. 한국 영상(제목 한글 등), 키워드가 제목·태그에 모두 있음, 3분 이하, 조회수 순 최대 8개. 서로 다른 채널 3곳 이상이 올린 챌린지 1개(기간에 없으면 최근 한 달)
- 한도: 1인 1시간 10번·하루 30번, 전체 하루 45번
- 화면 문구: 제목 "참고 영상 검색". 예시 단추 `대구 사투리 / 사투리 챌린지 / 지역축제 / 축제 브이로그`. 이용 안내 동의 1회. 미리보기는 YouTube 공식 플레이어. "참고용이에요. 남의 영상·음원·인물·안무를 우리 홍보물에 그대로 쓰면 안 돼요."
- 검색어·결과는 저장하지 않는다.
- 아직 알려진 점: 챌린지가 안 나오는 경우가 있었고(`96c2152` 뒤에도), 처리 방식은 정하지 않았다.
- 반영 때 고칠 문구: 화면 아래 "마케팅 AI 는 지금 참고 영상 검색만 쓸 수 있어요"와 결과물 탭의 같은 내용.

## 4. B. 지금 있는 유튜브 업로드 (`d14d639`)

브라우저에서 Google 로그인 후 YouTube 로 직접 전송. 서버에는 `GOOGLE_CLIENT_ID` 만 있다. 확인한 두 사이트(`daesatu-festival-v06`, `daesatu-festival-web`) 모두 이 값이 비어 있다.
**2026-11-30 결정: "로그인 된 상태로 업로드를 누르면 해당 계정에 게시, 유튜브·인스타 둘 다" → C 로 교체한다.**
`claude/sns-publish` 에서는 이 방식과 `GOOGLE_CLIENT_ID` 를 없앴다(`2b8ea89`). 위 내용은 아직 배포돼 있는 코드 기준이다.

## 5. C. 계정 연결 후 업로드 (코드 완료, 배포·연결 시험 전)

- 설계: `docs/superpowers/specs/2026-11-30-marketing-sns-publish-design.md`
- 계획: `docs/superpowers/plans/2026-11-30-marketing-sns-publish.md` (8단계, 경로·시험·값 상세)
- 설정 안내(설정 순서·운영 제한·끄는 법): `V6/deploy/SNS_연결_설정안내.md`
- 코드: `V6/backend/sns_*_v06.py`, `V6/upload_v06.js`
- API: `GET /api/sns/status`·`/api/sns/jobs`·`/api/sns/jobs/<id>`, `POST /api/sns/connect/start`·`/connect/finish`·`/disconnect`·`/posters`·`/files`·`/files/<id>?offset=`·`/publish`·`/jobs/<id>/resolve`. 로그인 없는 경로는 `GET /sns/callback/<youtube|instagram>`, 임시 파일 주소 `GET·HEAD /sns/media/<이름>`
- 브랜치: `claude/sns-publish` (로컬, 푸시 안 함, 기준 `2ee7b8f`)

흐름: 최고관리자가 공식 계정을 한 번 연결 → 최고관리자와 게시 권한을 받은 사용자가 파일 선택 → 업로드 → "○○ 계정에 게시합니다" 확인 → 게시 → 상태·링크.

| 카드 | 파일 | 입력 |
|---|---|---|
| 유튜브 영상 | MP4 100MiB 이하 | 제목(1~100자), 설명(5000바이트), 공개 범위(기본 선택 없음), 아동용(기본 선택 없음), AI 표시(기본 켜짐), YouTube 이용 안내 동의 |
| 인스타 릴스 | MP4 100MiB 이하 | 게시 문구(2200자, 태그 30개, @ 20개), AI 표시 |
| 인스타 캐러셀 | JPEG/PNG 2~10장, 장당 8MiB 이하, 4:5 | 순서, 게시 문구, AI 표시 |

결과를 알 수 없으면 "결과 확인 필요"로 두고 자동으로 다시 올리지 않는다. 동시에 진행하는 게시는 1인 1건, 서버 2건.

### 구현 진행
| 단계 | 내용 | 상태 |
|---|---|---|
| 1 | 저장·토큰 암호화·게시 권한, `007_sns.sql` | 완료·검토 통과 (`85891e9`). 실제 PostgreSQL 시험 안 함 |
| 2 | 계정 연결·토큰 갱신 | 완료·검토 통과 (`0e4307c`). 실제 Google·Meta 호출 시험 안 함 |
| 3 | 연결·권한 서버 경로 | 완료·검토 통과 (`5e8ab56`) |
| 4 | 파일 조각 받기·임시 공개 주소 | 완료·검토 통과 (`937ea48`, `df6d2c3`). Render 실제 메모리 확인 안 함 |
| 5 | 게시 작업·유튜브 업로드 | 완료·검토 통과 (`8126cb1`). 실제 유튜브·PostgreSQL 시험 안 함 |
| 6 | 인스타그램 릴스·캐러셀 | 완료·검토 통과 (`49c1e5e`). 실제 인스타그램 호출 시험 안 함 |
| 7 | 업로드 화면 교체 | 완료·검토 통과 (`2b8ea89`). 가짜 서버 자동 시험, 실제 연결·게시 안 함 |
| 8 | 설정 안내·실제 연결 시험 | 설정 안내 작성함. **실제 연결 시험 안 함** |

## 6. D. 캐러셀 자동 생성 (설계 5절만 있음)

- 흐름: 주제·알릴 내용 입력 → Gemini 가 장별 문구 → 담당자 수정·승인 → 이미지 제작 → 미리보기 → 게시 화면(C)
- 규칙(출처 https://github.com/Jakeschincariol/instagram-agent-skill, MIT): 6~10장, 표지(6어절 이하)→왜 봐야 하는지→장마다 핵심 하나→요약→행동 하나, 제목 3~7어절, 본문 25어절 이하, 1080×1350, 표지 바깥 120px 비움, 글자 32px 이상, 강조색 하나, 장 번호·계정 이름, 표지 대체 글
- 날짜·장소·금액·참여 방법은 입력값이나 선택한 최종 기획안에 있는 것만 쓴다. 빈칸이 있으면 승인 불가
- 캐릭터는 새로 그리지 않고 `assets_v06` 의 준비된 이미지를 배치. 어느 이미지를 쓸지 구현 전 사용자 확인
- 제작: HTML 틀 → 서버 Chromium 스크린샷 → Pillow JPEG. MIT 고지 남김
- 게시는 최대 10장(C 와 같음)이라 생성 6~10장과 맞는다

## 7. E. 참고 영상 → 대키미·외지몽 마케팅 영상

목표: 참고 영상의 **구성·분위기·동작**을 두 캐릭터에 적용한 영상을 한 번의 클릭으로.
**현재 방식(2026-11-30 결정): 링크 분석.** 유튜브 영상·음원은 내려받거나 녹화하지 않고, 영상은 생성 모델에도 보내지 않는다. Gemini 가 링크를 분석 → 지시문 → 힉스필드 Seedance 2.5 reference-to-video.

- 설계: `docs/superpowers/specs/2026-11-30-marketing-video-link-analysis-design.md`
- 계획: `docs/superpowers/plans/2026-11-30-marketing-video-spike.md`
- 코드: `spike/marketing_video/` (analyze·prompt·higgs·run, 캐릭터 규칙 `character_rules_v01.md`), 자동 시험 111개 통과, 실제 API 호출 0회
- **위치: 브랜치 `claude/marketing-ai-auto-video-8aa4cc` (`af447de`). 이 컴퓨터에만 있고 푸시하지 않았다. `claude/sns-publish` 에는 들어 있지 않다.**

실행(키는 환경변수 `GEMINI_API_KEY`, `HF_API_KEY_ID`, `HF_API_KEY_SECRET`):
```
python3 -m spike.marketing_video.run analyze <유튜브주소> --run 이름
python3 -m spike.marketing_video.run prompt --run 이름
python3 -m spike.marketing_video.run generate --run 이름 --daekimi <png…> --oejimong <png…> --yes-charge
```
생성 값: 9:16, 720p, 4~15초, 소리 없음. 결과는 7일 보관. 단가는 확인 못 함(카탈로그 기준 15초 약 $1.77). 생성마다 금액을 알리고 승인받는다.

남은 것: 공개 영상 2개(쉬운 동작·춤)로 실제 시험, 힉스필드 API 키·잔액. 확인 못 함: 실제 응답 모양, 쇼츠 분석 지원, 동작·캐릭터 정확도, 지시문 길이 한도(예시 약 3만 자), Google 의 분석 요청 보관, 검색 결과 영상의 AI 분석에 관한 YouTube 정책.
캐릭터 확인 필요: 대키미 설정보드 "머쓱함" 칸의 처진 귀(PART_07 규칙 7 과 충돌), 일부 칸의 흰 주둥이, 두 캐릭터 상대 키 규칙 없음, 대키미 자세 시트 승인 상태.
사이트 반영은 시험 통과 뒤 설계·구현이 따로 필요하다.

**이전 안(쓰지 않음):** MP4 를 직접 올려 따라 하는 방식 설계 `…-marketing-video-higgsfield-design.md` (`422536d`, 브랜치 `claude/marketing-ai-auto-video-df2314`). 촬영이 번거로워 링크 분석으로 바꿨다. 그 문서의 비용 보호 제안(관리자만, 1인 동시 1건, 전체 하루 3건)은 사이트 설계 때 다시 검토할 만하다.

## 8. 앞선 방향 결정 (2026-11-26, 지금과 비교)

- 대표 기능: 마스코트(대키미·외지몽)+대구 사투리 AI 마케팅. 의상·소품 이미지, 춤·밈 영상
- 그때 결정: **3D 모델+리깅** 우선, 마스코트는 반드시 춤춰야 함. 11-30 의 링크 분석·영상 생성 방식과 방향이 다르다 → **사용자 확인 필요**
- 유료·토큰이 많이 드는 작업은 사용자마다 자기 계정 연동(팀 공용 키 대신하지 않음). E 의 사이트 설계 때 다시 확인 필요
- 오타가 있어도 맥락으로 의도를 추정
- 그때 SNS 는 유튜브·틱톡·인스타·쓰레드 → **11-30 에 유튜브·인스타 2개로 확정**

## 9. 필요한 API 와 환경변수

| 용도 | API | 환경변수(Render) | 상태 |
|---|---|---|---|
| 참고 영상 검색 | YouTube Data API v3 | `YOUTUBE_API_KEY` | 설정됨 |
| 기획 AI·(D)문구 | Gemini | `GEMINI_API_KEY`, `GEMINI_MODEL` | AI 기능 켜짐 |
| 토큰 암호화 | — | `SNS_TOKEN_KEY` | 필요 |
| SNS 리디렉션·임시 파일 주소 | — | `PUBLIC_ORIGIN` | `render.yaml` 에 값 있음. Render 화면의 값은 확인 필요(끝에 `/` 없이) |
| 유튜브 연결·업로드 | Google OAuth(웹 애플리케이션) + YouTube Data API v3 | `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` | 필요 |
| 인스타 연결·게시 | Instagram API with Instagram Login | `IG_APP_ID`, `IG_APP_SECRET` | 필요 |
| (B) 옛 업로드 | Google Identity Services | `GOOGLE_CLIENT_ID` | C 코드에서 없앰(`2b8ea89`). C 배포 뒤에는 쓰지 않음 |
| (E) 영상 분석 | Gemini 영상 분석 | `GEMINI_API_KEY`, `GEMINI_VIDEO_MODEL` | 시험 때 필요 |
| (E) 영상 생성 | Higgsfield API | `HF_API_KEY_ID`, `HF_API_KEY_SECRET` | 필요, 유료 |

키는 대화창·Git 에 넣지 않고 Render 환경변수에 직접 넣는다.

## 10. C 를 실사이트에 반영하는 순서

값과 화면 순서는 `V6/deploy/SNS_연결_설정안내.md` 를 따른다.

1. 전체 브랜치 검토, 전체 시험 통과. **`origin/main` 합치기가 필요하다:** 2026-11-30 에 로컬에 받아 둔 `origin/main`(`c7a4f57`)은 기준 `2ee7b8f` 뒤로 2개 커밋이 더 있고, 시험 병합에서 `backend/server_v06.py`, `tests/upload_flow_check.js`, `upload_v06.js` 3개 파일이 충돌한다. 합친 뒤 전체 시험을 다시 한다
2. Supabase SQL Editor 에서 `V6/supabase/007_sns.sql` 실행
3. `SNS_TOKEN_KEY` 를 만들어 Render 에 입력
4. Google Cloud OAuth 클라이언트(리디렉션 `https://daesatu-festival-api.onrender.com/sns/callback/youtube`, 동의 화면 Production. Testing 이면 갱신 토큰 7일 만료)
5. Meta 개발자 앱(리디렉션 `https://daesatu-festival-api.onrender.com/sns/callback/instagram`), 프로페셔널 계정(시험용 먼저) 추가
6. Render 에 나머지 4개 값 입력, `PUBLIC_ORIGIN` 확인
7. **승인 후** `main` 푸시 (Render·Vercel 자동 배포). 로그인·기획안·관리 화면이 그대로인지 확인
8. 시험 계정 연결 → 3MiB 조각 전송이 Vercel 중계를 통과하는지 확인
9. 게시 시험(건마다 승인): 유튜브 비공개 → 릴스 → 캐러셀, 큰 파일
10. 공식 계정 연결. 공식 계정에는 시험 게시물을 올리지 않는다

2번 전에 배포해도 기존 기능은 동작하고 SNS 기능만 꺼지도록 만들었다(자동 시험 기준, 실서버 확인 안 함).

## 11. 확인하지 못한 것·정할 것

- 인스타 앱 역할·Live 모드 조건, `youtube.upload` 검증 요건과 할당량
- `007_sns.sql` 의 실제 PostgreSQL 실행, 실제 Google·Meta 호출
- Vercel 중계의 3MiB 조각 전송, Render 무료 서버(Python 3.12)에서 100MiB 처리
- 인스타그램이 `is_ai_generated` 를 받아들이고 AI 표시가 보이는지
- 8절의 3D 방향과 사용자별 계정 연동 원칙을 지금도 유지하는지
- 챌린지 미표시 처리
- F·G 의 범위
- 초기 로컬 시안(`마케팅AI/로컬시안/`)과 11-26 설계·시험표(`2026-11-26-marketing-ai-usage-design.md`, `…-content-checklist.md`): 2026-11-30 에 저장소 폴더와 iCloud 아카이브의 `대외활동` 폴더에서 `로컬시안`·`마케팅AI` 이름의 폴더와, 저장소 `docs`·작업 폴더(깊이 제한)의 `*marketing*.md` 를 찾았으나 없었다. 다른 위치는 확인하지 않았다

## 12. 관련 자료

- 캐릭터: `캐릭터 정보/character/*설정보드.png`, `마스코트 기본 지침 ip .md 파일들/PART_07·PART_08`
- 방문객용 모바일 웹은 마케팅 AI 와 별개 작업이다(별도 대화에서 진행).
- `V6/` = `대사투!페스티벌 데모 시안/데모_v06/`. 최신 코드는 `origin/main`.
