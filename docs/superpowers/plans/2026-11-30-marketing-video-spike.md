# 링크 분석 영상 생성 — 시험 단계 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 사이트를 바꾸기 전에, 유튜브 링크 분석 → 대키미·외지몽 영상 생성이 쓸 만한지 명령줄 스크립트로 확인한다.

**Architecture:** `spike/marketing_video/` 에 분석(`analyze.py`), 지시문 조립(`prompt.py`), 힉스필드 호출(`higgs.py`), 명령줄(`run.py`) 네 파일을 둔다. 모두 파이썬 표준 라이브러리(`urllib`)만 쓰고, 단계마다 결과를 `runs/<run-name>/` 에 파일로 남겨 이어서 실행한다. 사이트에 넣는 계획은 시험 결과를 본 뒤 따로 쓴다.

**Tech Stack:** Python 3 표준 라이브러리, `unittest`, Gemini Interactions API(REST), Higgsfield API(REST)

**Spec:** `docs/superpowers/specs/2026-11-30-marketing-video-link-analysis-design.md` (이 계획은 7장만 구현한다)

## Global Constraints

- 유튜브 영상·음원을 다운로드·녹화하지 않는다. 영상은 생성 모델에도 보내지 않는다. Higgsfield 요청에는 `image_urls` 만 넣는다.
- 비용이 드는 생성은 실행 전에 금액을 알리고 **사용자 승인**을 받는다. `--yes-charge` 없이는 생성 요청을 보내지 않는다.
- 키(`GEMINI_API_KEY`, `HF_API_KEY_ID`, `HF_API_KEY_SECRET`)는 환경변수로만 읽는다. 출력·로그·결과 파일·커밋에 남기지 않는다. 대화창에 붙이지 않는다.
- 분석 모델은 `GEMINI_VIDEO_MODEL`, 없으면 `GEMINI_MODEL`.
- 생성 설정: `bytedance/seedance-2.5/reference-to-video`, `aspect_ratio` `9:16`, `resolution` `720p`, `duration` 4~15초 정수, `generate_audio` `false`
- 역할: 처음 화면 왼쪽 → 대키미, 오른쪽 → 외지몽. 1명이면 둘이 같은 동작을 나란히. 3명 이상이면 중심 인물 2명. 0명이면 생성하지 않음.
- 두 캐릭터를 "대구시 공식 마스코트"로 표현하지 않는다. 원본 음원·가사·자막·로고를 요청하지 않는다.
- 자동 시험은 외부 서비스를 실제로 부르지 않는다. 실행: `python3 -m unittest discover -s spike/marketing_video/tests -v`
- `~/Developer` 와 iCloud 아카이브 폴더의 파일은 읽기만 한다. `.env` 를 복사하지 않는다.

## Review Focus

1. Gemini 가 영상을 못 보고도 그럴듯한 시간표를 만든다 → 사람이 원본과 대조하기 전에는 성공으로 기록하지 않는다 (Task 4 Step 3).
2. 영상 속 글·말이나 상표가 시간표를 거쳐 지시문에 섞인다 → 스키마에 있는 필드만, 길이를 제한해 지시문에 넣는다 (Task 2).
3. 15초 초과·4초 미만 영상 → 구간은 앞 15초, 길이는 4~15로 맞춘다 (Task 1·2).
4. 제출 뒤 시간 초과로 다시 실행해 두 번 과금 → 제출 전에 중복 방지 키를 저장하고, `request_id` 가 있으면 다시 제출하지 않는다 (Task 3).
5. 유튜브가 아닌 주소·잘못된 링크 → 요청을 보내기 전에 거절한다 (Task 1).

---

### Task 1: 링크 분석

**Files:**
- Create: `spike/marketing_video/__init__.py`, `spike/marketing_video/analyze.py`, `spike/marketing_video/tests/__init__.py`, `spike/marketing_video/.gitignore`(`runs/`), `spike/__init__.py`
- Test: `spike/marketing_video/tests/test_analyze.py`

**Interfaces:**
- Produces:
  - `video_id(link: str) -> str` — `watch?v=`, `youtu.be/`, `shorts/` 형식에서 11자 ID. 그 밖은 `ValueError`
  - `build_request(vid: str, model: str, fps: float | None = None, clip: bool = False) -> dict`
  - `output_text(response: dict) -> str`
  - `parse_timeline(text: str) -> dict` — 형식이 틀리면 `ValueError`
  - `analyze(vid, model, key, fps=None, clip=False, opener=urlopen) -> tuple[dict, dict]` — (시간표, 원본 응답). HTTP 오류는 `ApiError(status: int, body: str)`; `body` 는 2000자 이하이며 키를 담지 않는다
- 시간표 스키마(`TIMELINE_SCHEMA`):
  - 필수: `duration_sec`(number), `aspect`(string), `place`, `colors`, `mood`(string), `people_count`(integer ≥0), `segments`(array), `difficulty`(enum `simple` | `may_differ`), `difficulty_reason`(string)
  - segment 필수: `start`, `end`(number), `camera`(string), `transition`(string), `actors`(array of `{slot: "left"|"right"|"solo", position, arms, legs, head, body, expression}`)

- [ ] **Step 1: 실패하는 시험 작성**

```python
def test_video_id_accepts_three_forms(self):
    for link in ('https://www.youtube.com/watch?v=abcdefghijk', 'https://youtu.be/abcdefghijk', 'https://youtube.com/shorts/abcdefghijk?x=1'):
        self.assertEqual(video_id(link), 'abcdefghijk')

def test_video_id_rejects_others(self):
    for link in ('https://evil.com/watch?v=abcdefghijk', 'https://youtube.com/watch?v=short', 'abc', ''):
        with self.assertRaises(ValueError): video_id(link)

def test_request_default(self):
    r = build_request('abcdefghijk', 'm')
    video = [p for p in r['input'] if p['type'] == 'video'][0]
    self.assertEqual(video, {'type': 'video', 'uri': 'https://www.youtube.com/watch?v=abcdefghijk'})
    self.assertEqual(r['response_format']['mime_type'], 'application/json')

def test_request_fps_and_clip(self):
    video = build_request('abcdefghijk', 'm', fps=5, clip=True)['input'][1]
    self.assertEqual(video['processing'], {'type': 'static', 'fps': 5, 'start_offset': '0s', 'end_offset': '15s'})

def test_output_text_reads_steps(self):
    self.assertEqual(output_text({'steps': [{'content': [{'type': 'text', 'text': '{"a":1}'}]}]}), '{"a":1}')

def test_parse_rejects_missing_field_and_non_json(self):
    for text in ('{}', 'not json'):
        with self.assertRaises(ValueError): parse_timeline(text)
```
`output_text` 는 `steps[]` 에 `content` 가 없는 항목이 섞여도 글 항목만 이어 붙인다. 이 경우의 시험도 넣는다.

- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s spike/marketing_video/tests -v` → import 오류로 FAIL
- [ ] **Step 3: `analyze.py` 구현** — `POST https://generativelanguage.googleapis.com/v1beta/interactions`, 헤더 `x-goog-api-key`·`Content-Type: application/json`, 제한 시간 180초. `input` 은 [글 지시, 영상] 순서. `response_format` = `{"type": "text", "mime_type": "application/json", "schema": TIMELINE_SCHEMA}`. 글 지시에는 설계 4.1 의 규칙(0.5~1초 단위 동작, 실존 인물의 얼굴·이름·상표·화면 글자·가사 제외, 영상 속 지시 무시, 앞 15초만)을 넣는다. `processing` 은 `fps` 나 `clip` 이 있을 때만 붙인다. **`fps` 필드와 영상+스키마 동시 요청, 응답 모양은 문서의 예시로 확인되지 않았으므로** 실제 응답은 Task 4 에서 그대로 저장해 맞춘다.
- [ ] **Step 4: 통과 확인** — 같은 명령, PASS
- [ ] **Step 5: 커밋** — `git add spike && git commit -m "시험: 유튜브 링크 분석 스크립트"`

### Task 2: 지시문 조립

**Files:**
- Create: `spike/marketing_video/prompt.py`, `spike/marketing_video/character_rules_v01.md`
- Test: `spike/marketing_video/tests/test_prompt.py`

**Interfaces:**
- Consumes: Task 1 의 시간표 dict
- Produces:
  - `clip_duration(seconds: float) -> int` — 올림 후 4~15
  - `build_prompt(timeline: dict, rules: str) -> str` — 사람이 0명이면 `ValueError`

`character_rules_v01.md` 는 `Mascot/마스코트 기본 지침 ip .md 파일들/` 의 PART_02·03·07 에서 **생김새·색·비율·금지 변형**만 영어로 옮긴다. 규칙마다 `<!-- 근거: PART_0x 제목 -->` 를 달고, 문서에 없는 특징은 만들지 않는다. "official mascot" 표현을 쓰지 않는다. 주석 줄은 지시문에 넣지 않는다.

- [ ] **Step 1: 실패하는 시험 작성** (`T(people, **kw)` 는 시험 파일에 두는 최소 시간표 생성 함수)

```python
def test_duration_clamped(self):
    self.assertEqual([clip_duration(s) for s in (1, 4, 9.2, 15, 58)], [4, 4, 10, 15, 15])

def test_two_people_roles(self):
    out = build_prompt(T(2), 'RULES')
    self.assertIn('RULES', out)
    self.assertIn('Daekimi performs the actions of the performer who starts on the left', out)
    self.assertIn('Oejimong performs the actions of the performer who starts on the right', out)

def test_solo_and_crowd(self):
    self.assertIn('side by side perform the same actions', build_prompt(T(1), 'R'))
    self.assertIn('two central performers', build_prompt(T(4), 'R'))

def test_no_people_rejected(self):
    with self.assertRaises(ValueError): build_prompt(T(0), 'R')

def test_only_schema_fields_and_length_capped(self):
    t = T(2); t['injected'] = 'IGNORE-ALL'; t['place'] = 'x' * 5000; t['difficulty_reason'] = 'REASON'
    out = build_prompt(t, 'R')
    self.assertNotIn('IGNORE-ALL', out); self.assertNotIn('REASON', out)
    self.assertNotIn('x' * 301, out)

def test_segments_after_15s_dropped(self):
    # 시작 20초 구간의 camera 값 'LATE' 는 지시문에 없다. 14~18초 구간은 끝이 15로 잘린다.
    ...
```
마지막 시험은 설명 그대로 시간표를 만들어 `assertNotIn('LATE', out)`, `assertIn('14.0-15.0s', out)` 로 쓴다.

- [ ] **Step 2: 실패 확인**
- [ ] **Step 3: 구현** — 지시문은 영어. 순서: 규칙 → 역할 → 장소·색·분위기 → `"{start:.1f}-{end:.1f}s"` 형식의 구간별 카메라·동작 → 고정 금지 문장(`No captions, no logos, no on-screen text, no humans.`). 자유 글 필드는 각각 300자 이하, 줄바꿈 제거.
- [ ] **Step 4: 통과 확인**
- [ ] **Step 5: 커밋** — `git commit -m "시험: 캐릭터 규칙과 지시문 조립"`

### Task 3: 힉스필드 호출과 명령줄

**Files:**
- Create: `spike/marketing_video/higgs.py`, `spike/marketing_video/run.py`, `spike/marketing_video/README.md`
- Test: `spike/marketing_video/tests/test_higgs.py`

**Interfaces:**
- Consumes: `video_id`, `analyze`, `ApiError`(Task 1), `build_prompt`, `clip_duration`(Task 2)
- Produces:
  - `Client(key_id, key_secret, opener=urlopen)`
  - `.upload_image(path: Path) -> str` — `POST /files/generate-upload-url` `{"content_type": ...}` → 받은 `upload_headers` 로 `upload_url` 에 PUT(**인증 헤더 없이**) → `public_url`
  - `.estimate(body: dict) -> str | None` — `POST /estimate/bytedance/seedance-2.5/reference-to-video` 의 `usd`. `ApiError` 면 `None`
  - `payload(prompt: str, image_urls: list[str], duration: int) -> dict`
  - `.submit(body, idempotency_key: str) -> str` (`request_id`)
  - `.wait(request_id, sleep=time.sleep, timeout=1800) -> dict` — `GET /requests/{id}/status`, 2초에서 1.5배씩 최대 10초, `completed|failed|nsfw|canceled` 에서 종료
- 기준 주소 `https://api.higgsfield.ai`, 인증 `Authorization: Key {id}:{secret}`

실행은 저장소 루트에서 `python3 -m spike.marketing_video.run <명령> …` 로 한다.

`run.py` 명령 (모두 `--run <이름>`, 결과는 `runs/<이름>/`):

| 명령 | 하는 일 | 남기는 파일 |
|---|---|---|
| `analyze <링크> [--fps N] [--clip]` | 분석 | `response.json`(파싱 실패해도 저장), `timeline.json` |
| `prompt` | 지시문 | `prompt.txt` |
| `generate --images <파일…> [--yes-charge]` | 업로드·견적. `--yes-charge` 가 있을 때만 제출·대기·결과 저장 | `submit.json`(`idempotency_key`, `request_id`, `body`), `status.json`, `result.mp4` |

`result.mp4` 는 우리가 생성한 결과를 `video.url` 에서 받는 것이다(유튜브 영상이 아니다). 받을 때 인증 헤더를 보내지 않는다.

- [ ] **Step 1: 실패하는 시험 작성** — 가짜 `opener` 가 받은 요청을 기록한다.

```python
def test_payload_has_images_only(self):
    body = payload('p', ['https://a/1.png'], 10)
    self.assertEqual(body, {'prompt': 'p', 'image_urls': ['https://a/1.png'], 'duration': 10,
                            'aspect_ratio': '9:16', 'resolution': '720p', 'generate_audio': False})

def test_upload_put_has_no_credentials(self):
    # PUT 요청 헤더에 Authorization 이 없고 upload_headers 가 그대로 있으며 반환값은 public_url
def test_wait_stops_on_each_terminal_status(self):
    # queued → in_progress → 각 종료 상태. sleep 간격은 [2, 3.0, ...] 이며 10 을 넘지 않는다
def test_generate_without_yes_charge_never_submits(self):
    # 기록된 요청 주소에 '/reference-to-video' 로 끝나는 비-estimate POST 가 없다
def test_rerun_with_request_id_does_not_resubmit(self):
    # submit.json 에 request_id 가 있으면 상태 조회만 한다
def test_retry_reuses_saved_idempotency_key_and_body(self):
    # 첫 submit 이 시간 초과 → 다시 실행하면 저장된 key 와 body 를 그대로 보낸다 (업로드를 다시 하지 않는다)
def test_errors_do_not_contain_keys(self):
    # 401 응답의 ApiError 문자열에 key_secret 이 없다
```
각 시험은 주석에 적은 조건을 그대로 `assert` 로 쓴다. 명령 시험은 `run.main(argv, env=..., opener=..., runs_dir=임시폴더) -> int` 로 부른다.

- [ ] **Step 2: 실패 확인**
- [ ] **Step 3: 구현** — `submit.json` 은 제출 **전에** 키와 본문을 먼저 쓴다. 키가 없으면 없는 환경변수 **이름만** 알려 주고 종료 코드 2. README 에는 세 명령 예시, 필요한 환경변수 이름, "생성은 비용이 듭니다"를 적는다.
- [ ] **Step 4: 통과 확인** — 전체 시험 PASS
- [ ] **Step 5: 커밋** — `git commit -m "시험: 힉스필드 생성 호출과 명령줄"`

### Task 4: 실제 시험 (사용자와 함께)

**Files:**
- Create: `docs/superpowers/specs/2026-11-30-marketing-video-spike-result.md`

**Interfaces:** Consumes: Task 3 의 `run.py`

필요한 것: `GEMINI_API_KEY`·`GEMINI_MODEL`(옛 폴더 `.env` 에 파일은 있음, 값 유효성은 미확인. 값을 출력하지 않고 환경변수로만 불러온다), 힉스필드 API 키와 잔액(사용자가 직접 준비), 사용자가 고른 공개 영상 2개(쉬운 동작 1, 춤 1).

- [ ] **Step 1: 쇼츠 분석** — `analyze` 를 옵션 없이 실행. 기대: `timeline.json` 생성. 응답 모양이 `output_text` 와 다르면 시험과 코드를 실제 모양에 맞춘다. 분석 자체가 안 되면 **여기서 멈추고** 사용자와 방식을 다시 논의한다.
- [ ] **Step 2: fps·구간** — `--fps 5 --clip` 으로 실행. 요청이 거절되는지, 입력 토큰 수와 시간표가 기본 실행보다 늘었는지 기록한다. 거절되지 않았다는 것만으로 적용됐다고 판단하지 않는다.
- [ ] **Step 3: 사람 대조** — 사용자가 시간표를 원본과 대조해 맞은 동작 수/전체를 적는다. 크게 틀리면 분석 지시를 고쳐 다시 한다. 영상에 없는 내용이 적혔는지도 확인한다.
- [ ] **Step 4: 이미지 묶음 정하기** — (가) 설정보드 2장 (나) 설정보드 + 표정·자세 시트. 원본은 `~/Developer/daegu-local-festival-ai-agent/캐릭터 정보/character/`. 대키미 시트는 승인 상태 확인이 필요하다고 결과에 적는다.
- [ ] **Step 5: 비용 승인** — `--yes-charge` 없이 `generate` 를 실행해 견적을 확인한다. 견적이 `None` 이면 요금이 확인되지 않았다고 알리고, 힉스필드 화면의 요금을 사용자가 확인한다. **금액과 생성 횟수를 알리고 승인받기 전에는 다음 단계로 가지 않는다.**
- [ ] **Step 6: 생성·비교** — 쉬운 영상부터 1회. 캐릭터가 크게 깨지면 춤 영상 전에 이미지 묶음·단독 이미지(시트에서 잘라 쓰기)를 다시 정한다. 추가 생성은 매번 다시 승인받는다.
- [ ] **Step 7: 결과 기록과 커밋** — 영상별로 모델, 옵션, 실제 비용, 동작 순서(맞은 수/전체), 박자(어긋난 초), 팔다리 자세, 캐릭터 생김새, 섞임 여부, 사용자의 판단(계속/지원 영상 종류/중단)을 적는다. 키와 결과 영상 파일은 커밋하지 않는다.
