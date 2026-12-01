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
| 의존성 | LLM 호출만 있으면 됨. 모델은 `core/llm.py`에서 교체 | `core/llm.py` |

## 처음 준비

```powershell
pip install -r requirements.txt
```

- **지금(키 없음)**: 이 PC의 Claude Code 로그인으로 돌아가요. `claude -p`를 도구·MCP·설정을 모두 끈 채 텍스트 생성기로만 쓰고, 루프와 도구는 이 폴더 코드가 처리해요.
- **나중(Gemini)**: `.env.example`을 `.env`로 복사한 뒤 `GEMINI_API_KEY`를 넣으면 자동으로 Gemini로 바뀌어요(`LLM_BACKEND=auto`). 같은 키로 AI 배경 이미지(`make_background`)도 켜져요.
- 이미지는 이 PC의 Chrome(없으면 Edge)으로 HTML을 PNG로 바꿔서 만들어요. 따로 설치할 건 없어요.

## 실행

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

## 폴더

```
이미지 에이전트/
  agent.py          실행 진입점 (단계·병렬 통제)
  core/config.py    .env 읽기, 경로·한도 설정
  core/llm.py       LLM 백엔드 (claude_cli / gemini)
  core/loop.py      에이전트 루프
  core/tools.py     도구 정의·실행, 스킬별 도구 목록
  core/render.py    HTML→PNG, AI 배경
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
