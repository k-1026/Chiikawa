# 이미지 에이전트 (직접 구현)

카드뉴스·이미지와 인스타그램 문구를 만드는 에이전트예요.
[instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill)의 스킬 13개를 그대로 가져와서 **③ 직접 구현** 방식으로 돌려요. Claude Code나 SDK 없이, 루프부터 내 파이썬 코드가 맡아요.

| 구분 | 이 폴더에서 하는 방식 | 파일 |
| --- | --- | --- |
| 루프 구현 | LLM 호출 → 도구 요청 해석 → 실행 → 결과 재주입 → 반복을 직접 작성 | `core/loop.py` |
| 실행의 출발점 | 내 Python 코드 | `agent.py` |
| 서브에이전트 지침 | 스킬별 `SKILL.md`를 코드가 읽어 시스템 프롬프트에 넣음 | `core/loop.py` `build_system` |
| 도구 목록 | 에이전트마다 쓸 수 있는 도구를 코드로 정의하고, 요청이 오면 직접 해석·실행 | `core/tools.py` `SKILL_TOOLS` |
| 대화(컨텍스트) | 에이전트마다 독립된 `messages` 리스트를 만들고 유지 | `Agent.messages` |
| 동시 실행 | 같은 단계의 에이전트를 스레드로 명시적으로 병렬 실행 | `agent.py` `run_parallel` |
| 실행 흐름 통제 | 단계 한도·형식 오류 한도·종료 조건(`final`)을 코드가 결정 | `.env` `MAX_STEPS` 등 |
| 내부 동작 가시성 | 모든 LLM 응답·도구 호출·결과를 기록 | `outputs/.../transcript.jsonl` |
| 의존성 | LLM 호출만 있으면 됨. 모델은 `core/llm.py`에서 교체(openai / gemini / claude_cli) | `core/llm.py` |

## 처음 준비

```powershell
pip install -r requirements.txt
```

- **지금(키 없음)**: 이 PC의 Claude Code 로그인으로 돌아가요. `claude -p`를 도구·MCP·설정을 모두 끈 채 텍스트 생성기로만 쓰고, 루프와 도구는 이 폴더 코드가 처리해요.
- **Gemini 키(무료)**: [Google AI Studio](https://aistudio.google.com/apikey)에서 키를 받은 뒤 **`API키_등록.bat`을 더블클릭**하세요(`python agent.py setup`과 같아요). 키를 확인하고 `.env`에 저장해요. 글은 무료 모델 `gemini-3.8-flash`로 쓰고, 그 모델을 못 쓰면 다른 무료 모델로 알아서 바꿔요.
- **OpenAI 키(선택, 유료)**: `OPENAI_API_KEY`를 넣어도 돼요. 두 키가 다 있으면 OpenAI가 우선이에요.
- 이미지는 이 PC의 Chrome(없으면 Edge)으로 HTML을 PNG로 바꿔서 만들어요. 따로 설치할 건 없어요.
- **아트 판(art) 방식 (기본)**: 나노 바나나가 구도 가이드대로 장면·그림체·글자 없는 빈 간판까지 그린 '틀'을 만들고, 코드가 그 위 정해진 자리에 정보 글자와 원본 캐릭터 PNG를 얹어요. 시안 3개는 구도(sky_sign·giant_object·diagonal·stage·side_column·window)와 그림체(clay3d·flat_vector·paper_cut·risograph·watercolor·retro_comic·night_neon)가 모두 다르게 나와요. 제목 '대사투 페스티벌'만 AI 레터링으로 그리고, 다시 읽어서 틀리면 코드 제목으로 바꿔요. 시안은 나노 바나나 2 Lite 저해상도, 고른 안은 **시안 그림을 참고로 같은 구도 그대로** 나노 바나나 2 고화질(2K)로 다시 그려요. 레퍼런스 조사는 기본으로 꺼져 있어요(`USE_REFERENCES=on`으로 켬).
- AI 배경 그림: (art 가 아닌 레이아웃) 추천 시안 배경은 나노 바나나 2 Lite → 무료 그림 순으로 빠르게 만들고(`AI_IMAGE_ORDER_DRAFT`), 시안을 고르면 **최종본 한 장만 같은 장면을 나노 바나나 2(유료)로 고화질로 다시 그려요**. 나노 바나나 2 한도를 다 쓰면 나노 바나나 2.1 → 2 Lite → 1세대(`GEMINI_IMAGE_FALLBACK_MODELS`) → 캔바 → OpenAI 이미지 → 무료 [Pollinations](https://pollinations.ai) 순서로 넘어가요(`AI_IMAGE_ORDER`로 순서 변경, 키 없는 모델은 건너뜀). 자동 개선(improve)은 배경을 다시 그리지 않아요. Pollinations는 키 없이 45초에 1장·워터마크이고, enter.pollinations.ai에서 무료로 가입한 뒤 `POLLINATIONS_API_KEY`를 넣으면 이 제한이 풀려요. `inputs/`에 직접 넣은 그림도 배경으로 써요.

## 실행

```powershell
python agent.py setup
```

```powershell
python agent.py list
```

```powershell
python agent.py cardnews "봄맞이 플리마켓 참가자 모집 카드뉴스 ..."
```

```powershell
python agent.py run ig-carousel --file inputs/요청.txt
```

```powershell
python agent.py parallel ig-reel,ig-caption "텀블러 펀딩 오픈 알림"
```

`cardnews`는 이 순서로 돌아요.
1. `ig-carousel`: 슬라이드 문구를 쓰고 1080x1350 PNG로 렌더링해요.
2. `ig-caption`과 `ig-story`를 **동시에** 실행해요. 1단계 결과로 캡션과 스토리를 써요.
3. 결과를 `summary.md`로 묶어요.

결과는 `outputs/<날짜시각>_<이름>/`에 저장돼요. 이미지는 `slides_png/`에 있고, 실행 기록은 `transcript.jsonl`, 실제로 넣은 지침은 `system_prompt.md`에서 볼 수 있어요.

## 디자인 스튜디오 (레퍼런스 → 추천안 3개 → 고르기)

```powershell
python agent.py design poster --file inputs\요청.txt
```

```powershell
python agent.py pick latest 2 "색은 1안처럼"
```

1. 레퍼런스 조사: LLM이 검색어를 만들면, 코드가 무료 검색(DuckDuckGo)으로 후보를 모으고 페이지의 대표 이미지를 읽어요. LLM은 그중 6~9개를 골라요.
2. 추천안 3개: designer 에이전트가 **기본 양식**(`design/base.css`, `core/design.py`) 위에서 layout·theme·content만 정해요. 코드가 렌더링하고 자동 점검을 돌려서, 문제가 있으면 디자이너에게 되돌려 보내요(최대 2번).
3. `board.html` 추천 보드가 열리고 여기서 멈춰요. `--auto`를 주면 1안으로 끝까지 진행해요.
4. `pick 번호 "추가 요청"`을 실행하면 최종본이 `3_final_N안/design/final.png`에 저장돼요.

형식: `poster`(A3 2480×3508) · `card`(1080×1350) · `story`(1080×1920) · `square`(1080×1080)

### 2차 업그레이드 (2026-12-01)

- **자세 라이브러리**(`design/assets/mascots/`, `core/library.py`): D파트 자세 시트에서 24자세를 잘라 감정 태그를 붙였어요. `python agent.py build-poses`로 다시 만들 수 있어요.
- **새 자세 만들기**(`core/newpose.py`, `design/mascot_spec/`): 시트에 없는 자세는 `python agent.py new-pose 대키미 "두 손으로 별을 들고 웃음"`.
  D파트 성체 스펙시트 v04·재현조정값·금지사항·표정자세 시트의 고정값(`character_lock.json`)과 승인 기준 그림 4장(`mascot_spec/refs/`)으로 그리고,
  코드 점검(흰 배경·전신·한 명) + AI 눈 점검(안테나 2개·귀·주둥이/리본·배 무늬·패드 개수와 색·손가락·이빨·글자)을 통과할 때까지 이유를 붙여 다시 그려요(기본 3번).
  통과하면 `design/assets/mascots/custom.json`에 `daekimi_new_NN` 식으로 추가(상태: AI 생성 — 사람 확인 필요). `--dry-run`은 요금 없이 프롬프트만 보여 줘요.
- **캐릭터 연출**: `role`(hero·reaction·peek), `flip`, `tilt`(±10도), `scale`을 쓸 수 있어요. 빼꼼(peek)은 아래쪽만 최대 30% 잘리고 머리와 더듬이는 항상 보여요(D01).
- **손맛 그래픽**: 손글씨 메모·말풍선, 테이프, 도장, 찢은 종이, 스티커 칩, 뱃지·흩뿌림형 프로그램이 있어요.
- **글꼴**: Google Fonts OFL 6종을 `design/fonts/`에 넣었어요(라이선스 파일 포함).
- **브랜드 팩**(`design/brands/daesatu.json`): 요청에 "대사투"가 있으면 자동으로 적용돼요.
- **AI 눈 검수**(`core/review.py`): Gemini가 렌더링한 PNG를 직접 보고 5개 항목을 채점해요. 미달이면 디자이너에게 되돌려 보내요.
- **사투리 점검**(`core/dialect.py`): J파트 자료집으로 ID를 대조해요. "-노" 말끝과 ⚠️ 단어는 보드에 사람 확인 표시가 붙어요.
- **cardnews**: ig-carousel은 문구만 쓰고, 디자인은 추천 보드를 거쳐요. 캡션과 스토리는 동시에 만들어요.

## 폴더

```
이미지 에이전트/
  agent.py          실행 진입점 (단계·병렬 통제)
  core/config.py    .env 읽기, 경로·한도 설정
  core/llm.py       LLM 백엔드 (openai / gemini / claude_cli)
  core/loop.py      에이전트 루프
  core/tools.py     도구 정의·실행, 스킬별 도구 목록
  core/render.py    HTML→PNG, 레이아웃 자동 점검, AI 배경
  core/design.py    기본 양식 조립기 (레이아웃 + 테마 + 내용)
  core/studio.py    레퍼런스 조사 → 추천안 → 보드 → 최종 제작 흐름
  core/research.py  무료 웹 검색·페이지 정보
  core/cutout.py    흰 배경 캐릭터 누끼
  design/base.css   기본 양식 (부품·레이아웃·질감·장식)
  skills_local/     우리가 만든 에이전트 지침 (poster, designer, research)
  upstream/         원본 스킬 (수정하지 않음, MIT, 커밋 d03c56b)
  data/             원본의 ~/.claude/instagram/ 자리 (voice.md 등)
  inputs/           요청서·참고 자료를 넣는 곳
  outputs/          실행 결과 (git 제외)
```

## 원본과 다른 점 (혼자 돌아가게 하려고 바꾼 것)

- 원본 스킬은 사용자 승인을 기다리는 지점이 있어요. 여기서는 에이전트가 스스로 가정하고 진행한 뒤, 그 가정을 결과의 '가정' 항목에 적어요.
- 결과물은 한국어로 나와요. `SKILL.md` 원문은 그대로 두고, 운영 규칙에서 언어만 지정해요.
- `python3 xxx.py` 명령은 같은 이름의 도구로 연결했어요(humanize, detect, caption_lint, hookscore, beats, swipe).
- 휴머나이저 상투어 목록(`slop.json`)과 훅 점수는 영어 기준이에요. 한국어에서는 보이지 않는 문자·문장부호 정리 정도로만 작동하니 점수는 참고만 하세요.
- `ig-viral`은 로그인 없이 볼 수 있는 웹페이지만 가져올 수 있어요(`fetch_url`). 인스타그램 내부 수치는 직접 붙여 넣어야 해요.
- 처음에 `data/voice.md`(원본 `upstream/templates/voice.md` 참고)를 채워 두면 모든 에이전트가 그 말투를 따라요.
- 게시는 하지 않아요. 파일만 만들어요.
