# claude 브랜치 정리 (2026-12-04)

Claude Code 세션마다 생긴 `claude/…` 브랜치 99개를 하나씩 확인해서 **web 브랜치에 모두 모은 뒤 지웠습니다.**
지운 브랜치의 작업은 아래 표의 커밋 번호로 언제든 다시 찾아볼 수 있습니다 (`git show 커밋번호`).

## 한눈에 보기

| 구분 | 브랜치 수 | web 에 들어간 방법 |
|---|---|---|
| 1. 이미 main 에 합쳐진 작업 | 84 | web 을 최신 main(`eccc23f`)까지 올려서 그대로 포함 |
| 2. 따로 해 본 시험 작업 (마케팅 영상 자동 생성) | 2 | 파일을 web 에 새로 넣음 → `spike/marketing_video/`, `docs/superpowers/` |
| 3. 같은 내용이 이미 main 에 있는 작업 | 1 | 따로 넣지 않음 (main 의 `6445539` 와 같은 수정) |
| 4. 자기 작업 없이 `kimseunghee` 브랜치와 똑같던 것 | 12 | 넣을 것 없음 (`kimseunghee` 브랜치는 그대로 남아 있음) |

---

## 1. 이미 main 에 합쳐진 작업 (web 에 포함)

### 홈 화면 · 마스코트 영상
| 브랜치 | 마지막 커밋 | 한 일 |
|---|---|---|
| hero-videos | `bc87ddc` | PR #30 — 홈 대키미·외지몽 영상: 들어와 인사 한 번, 앉아서 기다리기 반복 |
| hero-logo | `47d04c7` | PR #32 — 모니터 양끝에서 걸어 들어오기, 천천히 앉기, 로고 키우기 |
| hero-sit-speed | `f95adae` | PR #33 — 앉는 동작 빠르기 올림 (약 2.4초 → 1.6초) |
| glass-design | `c49557f` | PR #29 — 유리 디자인(C3): 맑은 유리 단추·서리 유리 창·천천히 도는 반짝임 |
| close-dot | `d4d3d89` | PR #34 — 창 닫기 단추를 맥 창처럼 빨간 동그라미 × 로 |
| close-dot-corner | `b50ff00` | PR #36 — 빨간 × 를 맨 위 왼쪽 모서리로, 옆에 노랑·초록 동그라미(모양만) |
| race-finish | `e98e849` | PR #43 — 로딩 끝날 때 대키미·외지몽 결승선 장면 |
| ship-timing | `e1147e9` | PR #9 — 기다림 달리기: 우주선 그림 바꾸는 때 맞춤 |
| ai-agent-vercel-api-e49155 | `2df8642` | 기다림 달리기: 뒤처지면 우주선 타고 앞지르기, 넘어져도 흐려지지 않게 |
| wait-estimate | `788ae00` | PR #10 — 기다림 표시에 '보통 약 N · 남은 시간 약 M' |

### 화면 구성 · 메뉴
| 브랜치 | 마지막 커밋 | 한 일 |
|---|---|---|
| supabase-schema-validation-9b51fd | `0a62065` | 화면 구조 개편: 홈 / 축제 기획 AI / 마케팅 AI |
| session-open-issue-21fa0c 외 9개 ※ | `1954e3a` | 축제 기획 AI 를 네 단계 순서 흐름으로 |
| flow-layout | `ef77c85` | PR #18 — 넓은 화면에서 왼쪽 세로 메뉴에 사용 순서 보이기 |
| krds-rules | `2372a26` | PR #18 — KRDS 기준 글자 크기·굵기·자간·모서리, 위쪽 영역 / 왼쪽 단계 |
| layout-fixes | `e161d9f` | PR #19 — 짧은 화면 위 빈 공간 없애기, 경로 이름 중복 없애기 |
| lnb-toggle-step-lock | `56b758d` | PR #25 — 왼쪽 메뉴 접기·펴기, AI 단계 차례대로 열기, 잠긴 단계 대비 |
| usability-fixes | `c1adfd2` | PR #28 — 휴대폰 접속 안내, 이름 통일(업로드 → 올리기) |
| 2026-festival-planning-18bf49, vercel-site-deployment-issue-349c52 | `3a6f6c9` | PR #28 을 합친 시점 (따로 한 작업 없음) |
| my-work | `745c584` | PR #20 — 위쪽 메뉴 '내 작업': 기획안·굿즈 시안·영상을 한곳에 |
| plan-years | `cdfa0af` | PR #21 — 내 기획안: 맨 위 검색 + 연도 버튼 |
| goods-photos-presentation-4b998f, hero-mascot-stage, hicksfield-mcp-feasibility-be81e6, team-roles-791c24 | `5cc2e46` | PR #21 을 합친 시점 (따로 한 작업 없음) |
| feedback | `0659c80` | PR #26 — 의견 보내기 단추·창·Supabase 표, 모니터링 '받은 의견' 탭 |
| review-source-files-ai-agent-c0ef8a | `27c5f53` | 최고관리자 메뉴를 상단 '모니터링' 버튼으로 |
| agent-scope-timeline-review-6fba04 | `b6ef835` | 메뉴 이름: 03. AI 기획 → 03. 축제 기획 AI |

※ `1954e3a` 와 같은 브랜치: session-open-issue-21fa0c, session-open-issue-4e5553, troubleshoot-issue-63718f, supabase-schema-validation-1a4d2f · 358d70 · 37b488 · 56a9ef · 7416ec · ba20fb · c196c1

### 축제 기획 AI
| 브랜치 | 마지막 커밋 | 한 일 |
|---|---|---|
| agent-core | `09d65d1` | 07 최종 검토: 예산 합계·날짜·요일 등 숫자 자동 검사 |
| ai-agent-track-confusion-ae0661 | `be22d6d` | 시연 전 점검: AI 작성 규칙 보강, 조건 프로그램 중복 방지 |
| plan-storage | `270aeea` | K파트v1: 설문 6문항, 로그인·둘러보기 흐름 |
| festival-planning-sns-marketing-ai-eeece0 | `3cefb57` | PR #41 — 기획안 만드는 동안 SNS 결과물 함께 만들기, 진행률(%) |

### SNS 마케팅 AI (영상 · 카드뉴스 · 게시)
| 브랜치 | 마지막 커밋 | 한 일 |
|---|---|---|
| supabase-schema-validation-d4c245 | `0314e7e` | 참고 영상 검색(YouTube) 추가 |
| test-8a94dc 외 9개 ※※ | `c061df1` | 참고 영상 검색: 키워드에 맞는 한국 영상만 |
| session-not-working-20ba4e, supabase-schema-validation-647122 | `4330db5` | 참고 영상 검색: 최근 인기순, 사이트 안 미리보기 |
| sns-publish | `8126cb1` | SNS 계정 연결·게시 권한 API, 파일 조각 업로드, 유튜브 업로드 |
| genjutsu | `2f0b19d` | PR #11 — 두 캐릭터가 함께 춤추는 Genjutsu 영상 |
| many-photos | `9112763` | PR #12 — 마스코트 사진 여러 장(10MB, 10장까지) |
| burcel-simulation-ai-eval-b19a12 | `cc2460d` | PR #12 를 합친 시점 (따로 한 작업 없음) |
| add-photos | `3ab7a9a` | PR #13 — 첨부 하나씩 빼기(× 단추), '사진 모두 빼기' |
| model-choice | `6211d65` | PR #15 — 영상 생성 모델·화질 고르기 |
| relay-bucket-limit | `0d60f09` | 인스타 임시 저장소 크기 제한 없애기 |
| instagram-unified-login, agent-annual-budget-b23b2a | `5e63f9d`, `5e1e206` | 인스타 통합 로그인 연결 창 허용 |
| image-agent-cardnews | `9d8cf74` | 이미지 에이전트: 캡션 정리, Gemini 붐빌 때 다른 모델로 |
| trendy-cardnews | `0dc0522` | 트렌디 카드뉴스 양식(Claude 기획 + GPT 장면·말풍선) |
| trendy-template | `c32e04d` | 트렌디 카드뉴스: 고정 양식 위에 색·내용·캐릭터만 바꾸기 |
| trendy-polish | `b9ef050` | 트렌디 카드뉴스 다듬기: 다이컷 말풍선, 계절 소품 등 |
| poster-and-platform-labels | `7e2a105` | PR #24 — 카드뉴스/포스터 나눠 만들기, 플랫폼 이름 영어 + 로고 |
| mkt-by-sns | `e6bc30d` | PR #27 — 1단계에서 YouTube/Instagram 먼저 고르기 |
| bercel-simul-site-feedback-165574 | `afee000` | PR #39 — 쇼츠 만드는 동안 인스타 결과물 동시에 만들기 |
| motion-original-sound | `ffc5aea` | PR #40 — 마스코트 챌린지 완성 영상에 원본 영상 소리 붙이기 |
| vertical-video-pick | `c8d334b` | PR #44 — 세로 영상을 쇼츠·릴스 중 골라 올리기 |
| card-news-strategy-782e05 | `2f2efbe` | PR #45 — 카드뉴스 시뮬레이션 버튼 하나 + 문구만 고쳐 다시 찍기 |
| fix-shorts-null | `b007b35` | PR #46 — 쇼츠 카드 'null' 글자 고침, 영상 밑 올리기 단추 |
| simulation-8003-image-generation-14fbc2, sns-video-simulation-1e837f | `a387c2d` | PR #36 을 합친 시점 (따로 한 작업 없음) |
| organize-claude-branches-bfa0c7 | `fb58827` | PR #46 을 합친 시점 (이 정리 작업용) |

※※ `c061df1` 와 같은 브랜치: test-8a94dc, test-9e1729, test-c948ec, adoring-goodall-857f6f, confident-bose-dfe234, interesting-bartik-9f2628, claudecode-terminal-install-12f3c0, claudecode-terminal-install-4b4351, supabase-schema-validation-118bf0 · c430bb · c79541

### 자료 · 세부지침안 · 제출 자료
| 브랜치 | 마지막 커밋 | 한 일 |
|---|---|---|
| daegu-mascot-guidelines-commit-418edd | `91c9062` | 세부지침안/D파트v1: Mascot 폴더 추가 |
| daegu-alladeul-brand-site-3033e8 | `9d934b2` | 삭제 사고 복구 + 웹페이지 결과물을 제출 자료 폴더로 이동 |
| cj-olivenetworks-webpage-link-ff3bfc | `28de1f5` | 웹페이지 결과물에 영상·이미지 모음 구글드라이브 링크 |
| keen-kirch-61ffc5 | `5c36337` | 최종 피칭 발표자료 PDF 새 버전으로 교체 |
| marketing-video-image-ai-api-140240 | `5c34d74` | I파트v1: 파일명 규칙 I0N 으로 |
| insta-planner-side-panel-f1bbcb | `70852d0` | 캐릭터 정보 |

---

## 2. 따로 해 본 시험 작업 → web 에 파일로 새로 넣음

`kimseunghee` 브랜치 위에서 시험한 것이라 main 과 줄기가 달라 그대로 합칠 수 없어서, **파일만 web 에 옮겨 넣었습니다.** 사이트 코드에는 영향이 없습니다.

| 브랜치 | 마지막 커밋 | 한 일 | web 에서 위치 |
|---|---|---|---|
| marketing-ai-auto-video-df2314 | `422536d` | 설계: 마케팅 AI 참고 영상 → 대키미·외지몽 영상 생성 | `docs/superpowers/specs/2026-11-30-marketing-video-higgsfield-design.md` |
| marketing-ai-auto-video-8aa4cc | `af447de` | 시험: 유튜브 링크 분석 → 지시문 조립 → 힉스필드 생성 호출 | `spike/marketing_video/`, `docs/superpowers/plans/2026-11-30-marketing-video-spike.md` |

## 3. 같은 내용이 이미 main 에 있는 작업

| 브랜치 | 마지막 커밋 | 한 일 | 비고 |
|---|---|---|---|
| simulation-2026-planning-29f1ee | `729e3e1` | 내 구독으로 쓰는 Claude·GPT 는 하루 횟수를 세지 않기 | main 의 `6445539` 가 같은 수정(시험 하나 더 있음)이라 따로 넣지 않음 |

## 4. 자기 작업 없이 `kimseunghee` 브랜치와 똑같던 브랜치

아래 12개는 만들어만 지고 커밋이 없어서 `kimseunghee` 브랜치(`db95a41`)와 내용이 똑같았습니다. `kimseunghee` 브랜치는 지우지 않고 그대로 두었습니다.

ai-agent-generation-tool-0fdf7f, ai-agent-generation-tool-95fef0, ai-agent-generation-tool-d90bf4, ai-agent-vercel-api-4325b5, branch-checkout-failure-7483b9, jolly-wu-8cecb9, llm-image-generation-tool-954d60, marketing-ai-auto-video-badb2a, marketing-ai-auto-video-c7143b, marketing-ai-auto-video-e03ba2, modest-tu-df9380, reverent-margulis-1e7e56

(위 12개 + 2번 표의 시험 브랜치 2개가 처음 갈라진 곳도 같은 `db95a41` 입니다.)
