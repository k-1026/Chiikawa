# 웹사이트 v06 보관본 (2026-12-03)

- main 브랜치 `f2161d8` 의 `대사투!페스티벌 데모 시안/데모_v06` 을 복사한 보관본에, 같은 날 받은 피드백 반영(`web` 브랜치 `fa9bfa1`)과 외주업체 기능 제거(`cac7723`)까지 더한 상태예요.
- 실제로 고치고 배포하는 곳은 main(그리고 웹 작업용 `web` 브랜치)이에요. 이 폴더를 고쳐도 사이트는 바뀌지 않아요.
- 같은 날 `claude/` 로 시작하던 웹 작업 브랜치 26개를 정리했어요. 내용은 모두 main 에 합쳐져 있었고, 하나로 모은 `web` 브랜치를 남기고 지웠어요.
- 비밀값(.env)·데이터베이스 파일은 들어 있지 않아요.

## 12/03 피드백 반영 (`web` `fa9bfa1`, 버셀·시뮬 사이트 공통)
- 영상 만들기: 모델·화질을 입력칸 아래에서 먼저 고르고 한 번 누르면 바로 만들어요. 기다림이 두 번이던 것을 한 번으로 줄였고, 비용 숫자는 보여 주지 않아요.
- 우리 기관 양식: 기관 양식 파일을 올리면 목차를 읽어 기획안을 그 목차 순서·제목으로 만들어요. 시연용 예시 양식 `assets_v06/예시_기관양식_가상구.docx` (가상 기관).
- 버전 나란히 비교: 내 기획안에서 두 버전을 양쪽에 띄워 달라진 칸을 보고, 오른쪽에서 바로 고쳐 저장해요.
- 외주업체 기능 제거 (`web` `cac7723`): 외주업체 초대·가입, 외주 명단·계약 종료, 기획안 맡기기를 웹에서 뺐어요. 예전에 만든 외주 계정이 있어도 계약 종료·직원 전용·기획안 범위 제한은 그대로 지켜요. DB 표는 그대로 둬서 되돌리기 쉬워요.
- 실사이트 반영은 `web` → `main` PR 을 합친 뒤예요.

지운 브랜치(이름 · 마지막 커밋):
- claude/add-photos 3ab7a9a
- claude/ai-agent-vercel-api-e49155 2df8642
- claude/feedback 0659c80
- claude/flow-layout ef77c85
- claude/genjutsu 2f0b19d
- claude/glass-design c49557f
- claude/hero-videos bc87ddc
- claude/ig-auth-url 5e63f9d
- claude/image-agent-cardnews 9d8cf74
- claude/instagram-unified-login 62a1ad3
- claude/krds-rules 2372a26
- claude/layout-fixes e161d9f
- claude/lnb-toggle-step-lock 56b758d
- claude/many-photos 9112763
- claude/mkt-by-sns e6bc30d
- claude/model-choice 6211d65
- claude/my-work 745c584
- claude/plan-years cdfa0af
- claude/poster-and-platform-labels 7e2a105
- claude/relay-bucket-limit 0d60f09
- claude/ship-timing e1147e9
- claude/trendy-cardnews 0dc0522
- claude/trendy-polish b9ef050
- claude/trendy-template c32e04d
- claude/usability-fixes c1adfd2
- claude/wait-estimate 788ae00
