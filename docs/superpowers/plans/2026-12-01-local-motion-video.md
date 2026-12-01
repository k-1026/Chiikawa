# 내 컴퓨터 전용 ‘동작 따라 하기’ 영상 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 내 컴퓨터의 사이트에서 마스코트 사진과 참고 영상을 넣으면, Claude Code 가 힉스필드 MCP 로 동작을 옮긴 영상을 만들어 같은 화면에 보여 준다.

**Architecture:** 파이썬 서버가 순서를 정하고, `claude -p` 는 한 번에 MCP 도구 하나만 부르는 심부름꾼이다. PreToolUse 훅이 승인한 도구·입력일 때 한 번만 허용한다(훅이 없으면 권한이 없어 실행되지 않는다). 작업과 파일은 `.runtime/motion/` 에만 둔다.

**Tech Stack:** Python 표준 라이브러리, 기존 `http.server` 서버, 바닐라 JS, Claude Code CLI 2.1.333, `unittest`

**Spec:** `docs/superpowers/specs/2026-12-01-local-motion-video-design.md`

## Global Constraints

- 경로의 `V6` 는 `대사투!페스티벌 데모 시안/데모_v06`. 테스트·서버 명령은 `V6` 에서 실행한다.
- 켜지는 조건: `LOCAL_MOTION=1` + Host `localhost:<port>`/`127.0.0.1:<port>` + 접속 IP 루프백 + 공개 요청 아님 + 최고관리자. 아니면 404.
- 도구 접두어는 `mcp__claude_ai_Higgsfield__`. 허용 도구: `balance`, `media_upload`, `media_confirm`, `media_import_url`, `motion_control`, `jobs_wait`.
- `claude -p` 환경: `HOME PATH USER LOGNAME LANG TMPDIR` + `MCP_CONNECTION_NONBLOCKING=false`, `ENABLE_TOOL_SEARCH=false`. 그 밖의 변수는 넘기지 않는다.
- 제한: 사진 PNG·JPG 10MB, 영상 MP4·MOV 50MB·15초. 기본 `720p`, `scene_control=video`.
- 예상 크레딧: 5초당 720p 7, 1080p 12(2026-12-01 가격 페이지의 ‘약’ 값).
- `motion_control` 은 자동으로도 버튼으로도 다시 보내지 않는다.
- 이 기능의 자료는 DB 에 넣지 않는다. 업로드 주소·키·도구 응답 원문을 로그에 찍지 않는다.
- 외부로 파일을 보내는 시험(Task 2, 6)과 크레딧이 드는 시험(Task 7), 패키지 설치(Task 0)는 **실행 직전에 사용자 확인**을 받는다. 결제는 사용자가 직접 한다.
- 커밋은 로컬에만 한다. push 하지 않는다.

## Review Focus

1. ‘생성’ 두 번 누름·두 탭 → `motion_control` 은 한 번만 (Task 3).
2. 생성 중 시간 초과·서버 재시작 → `unknown`, 다시 보내지 않음 (Task 3).
3. 훅이 실행되지 못하거나 입력이 바뀜 → 도구가 실행되지 않음 (Task 1).
4. 확장자만 바꾼 파일, 게시물 주소, `http://` 링크 → 힉스필드에 보내기 전에 거부 (Task 3).
5. 터널·배포 주소·일반 계정의 접속 → 404, 큰 본문을 읽지 않음 (Task 4).

---

### Task 0: 로컬 실행 준비

**Files:** Modify: `V6/.env` (Git 제외)

- [ ] **Step 1:** 사용자 확인 후 설치: `python3 -m pip install "psycopg[binary]" psycopg_pool pypdf python-docx python-hwpx pillow`
- [ ] **Step 2:** 확인: `python3 -c "import psycopg, psycopg_pool, pypdf, docx, hwpx, PIL; print('ok')"` → `ok`. Python 3.15 용 패키지가 없어 실패하면 멈추고 알린다.
- [ ] **Step 3:** `V6/.env` 에 `LOCAL_MOTION=1` 한 줄 추가. `ANTHROPIC_API_KEY` 는 사용자가 직접 넣는다(글 작성용. 영상 기능은 쓰지 않는다).
- [ ] **Step 4:** `V6/.env.example` 에 `LOCAL_MOTION=` 과 `LOCAL_MOTION_MODEL=`(비우면 `haiku`) 설명을 추가하고 커밋.

### Task 1: Claude 심부름 다리와 훅

**Files:**
- Create: `V6/backend/higgs_guard_v06.py`, `V6/backend/higgs_mcp_v06.py`
- Test: `V6/tests/test_higgs_mcp_v06.py`

**Interfaces — Produces:**
- `higgs_guard_v06.decide(spec: dict, event: dict, mark: Path) -> tuple[bool, str]` — `spec = {'tool': <접두어 포함 이름>, 'input': dict}`. 이름·입력이 같고 `mark` 를 `O_CREAT|O_EXCL` 로 만들 수 있으면 `(True, …)`.
- 스크립트 실행 `python higgs_guard_v06.py <spec.json>`: stdin 의 `tool_name`, `tool_input` 을 읽고 `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow"|"deny","permissionDecisionReason":…}}` 를 출력. 어떤 예외든 exit 2.
- `higgs_mcp_v06.call(tool: str, params: dict, timeout: int = 120, runner=subprocess.run) -> dict | list` — `tool` 은 접두어 없는 이름.
- `class BridgeError(RuntimeError)`: 속성 `sent: bool`. `False` = 도구가 실행되지 않은 것이 확실, `True` = 실행됐거나 알 수 없음.
- `command(guard_command: str, model: str) -> list[str]`, `clean_env(env: dict) -> dict`, `parse_stream(text: str, tool: str) -> tuple[bool, bool, object]` (부름 여부, 오류 여부, 값).

- [ ] **Step 1: 실패하는 테스트**

```python
def test_guard_allows_exact_call_once(self):
    spec = {'tool': P + 'balance', 'input': {}}
    ev = {'tool_name': P + 'balance', 'tool_input': {}}
    self.assertTrue(G.decide(spec, ev, mark)[0])
    self.assertFalse(G.decide(spec, ev, mark)[0])

def test_guard_denies_other_tool_or_changed_input(self):
    spec = {'tool': P + 'motion_control', 'input': {'params': {'resolution': '720p'}}}
    for ev in ({'tool_name': P + 'balance', 'tool_input': {}},
               {'tool_name': spec['tool'], 'tool_input': {'params': {'resolution': '1080p'}}}):
        self.assertFalse(G.decide(spec, ev, mark)[0])
    self.assertFalse(mark.exists())

def test_guard_script_exits_2_on_broken_spec(self):
    r = subprocess.run([sys.executable, GUARD, '/no/such/file'], input='{}', capture_output=True, text=True)
    self.assertEqual(r.returncode, 2)

def test_command_grants_no_tool_by_itself(self):
    cmd = M.command('x', 'haiku')
    self.assertNotIn('--allowedTools', cmd)
    self.assertEqual(cmd[cmd.index('--tools') + 1], '')
    self.assertEqual(cmd[cmd.index('--setting-sources') + 1], '')
    self.assertEqual(cmd[cmd.index('--permission-mode') + 1], 'manual')

def test_env_drops_secrets(self):
    env = M.clean_env({'HOME': '/h', 'PATH': '/p', 'ANTHROPIC_API_KEY': 'k', 'DATABASE_URL': 'd', 'GEMINI_API_KEY': 'g'})
    self.assertEqual(set(env), {'HOME', 'PATH', 'MCP_CONNECTION_NONBLOCKING', 'ENABLE_TOOL_SEARCH'})

def test_result_is_read_from_tool_result_not_model_text(self):
    # stream: tool_use balance, tool_result '{"credits":0}', result '크레딧 999'
    self.assertEqual(M.call('balance', {}, runner=fake(STREAM)), {'credits': 0})

def test_not_sent_only_when_tool_never_called(self):
    self.assertFalse(self.error(NO_TOOL_USE_STREAM).sent)
    self.assertTrue(self.error(TOOL_USE_WITHOUT_RESULT_STREAM).sent)
    self.assertTrue(self.error(runner=raises(subprocess.TimeoutExpired('claude', 1))).sent)

def test_unknown_tool_is_refused_without_running(self):
    with self.assertRaises(M.BridgeError):
        M.call('generate_video', {}, runner=must_not_run)
```

- [ ] **Step 2:** `python3 -m unittest tests.test_higgs_mcp_v06 -v` → FAIL (모듈 없음)
- [ ] **Step 3:** 구현. `command` 는 `claude -p --output-format stream-json --verbose --no-session-persistence --tools "" --setting-sources "" --permission-mode manual --model <model> --settings <JSON>`. settings 는 `{"hooks":{"PreToolUse":[{"matcher":".*","hooks":[{"type":"command","command":<guard_command>}]}]}}`, `guard_command` 는 `shlex.join([sys.executable, guard, spec_path])`. `call` 은 임시 폴더에 spec 을 쓰고 그 폴더를 cwd 로, 프롬프트는 stdin 으로 보낸다: `Call the tool <name> exactly once with exactly this JSON input, then reply DONE. Input: <json>`. 값은 `tool_use_result.structuredContent` 가 있으면 그것, 없으면 `tool_result` 글을 JSON 으로 읽는다.
- [ ] **Step 4:** 같은 명령 → PASS
- [ ] **Step 5: 실제 확인(무료, 파일 전송 없음):** `python3 -c "import sys;sys.path.insert(0,'backend');import higgs_mcp_v06 as M;print(M.call('balance',{}))"` → `credits` 가 든 dict. 이어서 settings 의 훅 명령을 `/usr/bin/false` 로 바꾼 임시 실행 → `BridgeError` 이고 잔액이 나오지 않아야 한다(**훅이 없으면 막힘** 확인). 둘 중 하나라도 다르면 멈추고 설계를 다시 정한다.
- [ ] **Step 6: Commit** `내 컴퓨터 전용: Claude 로 힉스필드 도구 하나를 부르는 다리`

### Task 2: 실제 응답 모양 기록 (무료 시도)

**Files:** Create: `V6/tests/fixtures/higgs/*.json`

- [ ] **Step 1:** 사용자에게 알리고 확인받기: 비밀 정보가 없는 시험 그림 1장(단색 PNG, `scratchpad` 에 생성)을 힉스필드에 올린다.
- [ ] **Step 2:** `media_upload {"filename":"probe.png","content_type":"image/png"}` → 받은 `upload_url` 에 PUT → `media_confirm {"type":"image","media_id":…}` → `balance`.
- [ ] **Step 3:** 응답의 주소·ID 를 가짜 값(`https://example.invalid/u`, 0 으로 채운 UUID)으로 바꿔 `media_upload.json`, `media_confirm.json`, `balance.json` 저장.
- [ ] **Step 4:** 업로드가 요금제 때문에 막히면 그 오류를 기록하고, Task 3 은 아래 ‘가정한 모양’으로 진행한 뒤 Task 7 직전에 맞춘다.
- [ ] **Step 5: Commit** `힉스필드 응답 모양 기록`

### Task 3: 작업 로직

**Files:**
- Create: `V6/backend/motion_v06.py`
- Test: `V6/tests/test_motion_v06.py`

**Interfaces:**
- Consumes: `higgs_mcp_v06.call`, `BridgeError.sent`
- Produces (`root: Path` = `.runtime/motion`, `uid: int`, 실패는 `auth_v06.Error(글, 상태코드)`):
  - `save_file(root, uid, kind: 'image'|'video', raw: bytes) -> str` (file_id)
  - `check_link(url: str) -> str`
  - `estimate(seconds: float | None, resolution: str) -> int | None` — `ceil(seconds/5*rate)`
  - `prepare(root, uid, body, call=H.call, put=http_put) -> dict` — body `{image_id, video_id | link, seconds, consent}`
  - `confirm(root, uid, body, call=H.call) -> dict` — body `{id, resolution, scene}`
  - `refresh(root, uid, body, call=H.call) -> dict`, `delete(root, uid, body) -> list`, `listing(root, uid) -> list`
  - job: `{id, state, at, seconds, image_media, video_media, balance, resolution, scene, estimate: {'720p', '1080p'}, request_id, video_url, raw}`. 화면에는 `raw`, `*_media` 를 빼고 보낸다.
- 응답에서 값 찾기: 중첩 dict·list 를 훑는다. 가정한 모양 — 업로드: `upload_url` 이 있는 dict 의 `media_id` 또는 `id`; 가져오기: `media_id`; 생성: `job_id` 또는 `results[0].id`; 상태: `status` 와 `.mp4` 로 끝나는 `https` 주소. Task 2·7 에서 실제 응답에 맞춘다.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_rejects_bad_files(self):
    for kind, raw in (('image', b'not a png'), ('video', b'\x89PNG\r\n\x1a\n0000'), ('video', b'')):
        with self.assertRaises(Error): M.save_file(root, 1, kind, raw)
    with self.assertRaises(Error): M.save_file(root, 1, 'image', PNG + b'0' * (10 * 1024 * 1024))

def test_links(self):
    self.assertEqual(M.check_link('https://cdn.example.com/a/dance.MP4?x=1'), 'https://cdn.example.com/a/dance.MP4?x=1')
    for bad in ('http://cdn.example.com/a.mp4', 'https://youtube.com/shorts/abc', 'https://youtu.be/a.mp4',
                'https://www.instagram.com/reel/x/', 'https://www.tiktok.com/@a/video/1', 'https://localhost/a.mp4', 'https://127.0.0.1/a.mp4'):
        with self.assertRaises(Error): M.check_link(bad)

def test_estimate(self):
    self.assertEqual((M.estimate(5, '720p'), M.estimate(15, '720p'), M.estimate(6, '1080p'), M.estimate(None, '720p')), (7, 21, 15, None))

def test_prepare_needs_consent_and_never_generates(self):
    with self.assertRaises(Error): M.prepare(root, 1, dict(BODY, consent=False), call, put)
    self.assertEqual(call.tools, [])
    job = M.prepare(root, 1, BODY, call, put)
    self.assertEqual(job['state'], 'ready'); self.assertNotIn('motion_control', call.tools)

def test_over_15_seconds_is_refused_before_upload(self): ...  # seconds=15.5 → Error, call.tools == []

def test_other_users_file_is_not_usable(self): ...  # uid 2 가 uid 1 의 file_id → Error 404

def test_confirm_saves_submitting_before_calling(self):
    # call 안에서 파일을 읽어 state == 'submitting' 확인. 입력은 정확히:
    # {'params': {'image_id': IMG, 'motion_video_id': VID, 'resolution': '720p', 'scene_control': 'video'}}

def test_two_confirms_send_once(self):
    # 같은 작업을 스레드 두 개로 confirm (call 은 Event 로 멈춰 둠) → motion_control 1회, 나머지 Error 409

def test_running_job_blocks_another_generation(self): ...  # Error 409, call 추가 없음

def test_timeout_becomes_unknown_and_is_never_resent(self):
    # BridgeError(sent=True) → state 'unknown'; 다시 confirm → Error 409, motion_control 총 1회

def test_refused_before_sending_returns_to_ready(self): ...  # BridgeError(sent=False) → 'ready', Error 503

def test_result_without_job_id_is_unknown_and_keeps_raw(self): ...

def test_leftover_submitting_after_restart_becomes_unknown(self): ...  # 파일에 submitting, 처리 중 목록 비어 있음 → listing 에서 unknown

def test_refresh_completed_stores_https_video_url(self): ...  # 'completed' + .mp4 → completed; http 주소면 running 유지

def test_delete_refuses_active_job(self): ...  # submitting(처리 중)·running → 409
```

- [ ] **Step 2:** `python3 -m unittest tests.test_motion_v06 -v` → FAIL
- [ ] **Step 3:** 구현. 파일 판별: PNG `\x89PNG\r\n\x1a\n`, JPG `\xff\xd8\xff`, MP4·MOV 는 `raw[4:8]==b'ftyp'`. 파일 이름은 `secrets.token_hex(16)+확장자`, 저장 위치 `root/<uid>/`, 권한 0600. 작업은 `root/<uid>/jobs.json`(임시 파일에 쓰고 `os.replace`). 상태 변경은 모듈 `threading.Lock` 안에서 하고, `call` 은 잠금 밖에서 부른다. 도구 입력은 정확히 이 모양이다: `media_upload` `{'filename':…,'content_type':…}`, `media_confirm` `{'type':'image'|'video','media_id':…}`, `media_import_url` `{'url':…,'type':'video'}`, `balance` `{}`, `jobs_wait` `{'jobs':[{'index':0,'job_id':…}],'timeout_seconds':0}`. 링크 준비 테스트(`test_link_is_imported_not_downloaded`: `media_import_url` 1회, `put` 은 사진 1회뿐)도 추가한다. 실패 상태: `failed, nsfw, ip_detected, canceled`.
- [ ] **Step 4:** 같은 명령 → PASS
- [ ] **Step 5: Commit** `동작 따라 하기 작업 흐름`

### Task 4: 서버 연결

**Files:**
- Modify: `V6/backend/server_v06.py` (`clean_env` 키 목록, `/api/status`, `do_POST` 본문 제한, `post`)
- Test: `V6/tests/test_motion_http_v06.py` (`test_http_v06.py` 의 서버 띄우기·`call` 방식)

**Interfaces:**
- Produces: `server_v06.motion_allowed(env: dict, host: str, port: int, client_ip: str, public: bool) -> bool`; `/api/status` 의 `features.local_motion: bool`; `POST /api/motion/{file,list,prepare,confirm,refresh,delete}`. `file` body `{kind, data: base64}` → `{file_id}`; `list|delete` → `{jobs}`; `prepare|confirm|refresh` → `{job}`.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_motion_allowed(self):
    on = {'LOCAL_MOTION': '1'}
    self.assertTrue(server.motion_allowed(on, 'localhost:8002', 8002, '127.0.0.1', False))
    for env, host, ip, public in (({}, 'localhost:8002', '127.0.0.1', False), (on, 'x.vercel.app', '127.0.0.1', False),
                                  (on, 'localhost:8002', '10.0.0.5', False), (on, 'localhost:8002', '127.0.0.1', True)):
        self.assertFalse(server.motion_allowed(env, host, 8002, ip, public))

def test_routes_are_404_when_off_or_not_owner(self): ...   # LOCAL_MOTION 없음, 일반 로그인 사용자 각각 404
def test_big_body_is_rejected_for_non_owner(self): ...     # /api/motion/file 에 1.3MB → 404 또는 413, motion_v06.save_file 호출 0
def test_status_flag(self): ...                            # 켜면 True, 끄면 False
```

- [ ] **Step 2:** `python3 -m unittest tests.test_motion_http_v06 -v` → FAIL
- [ ] **Step 3:** 구현. `do_POST` 에서 `/api/motion/` 은 **본문을 읽기 전에** `motion_allowed` 와 `u and u['role']=='owner'` 를 확인(아니면 404). `/api/motion/file` 만 본문 70MB, 나머지는 기존 제한. `root = STORE.path.parent/'motion'`. `clean_env` 목록에 `LOCAL_MOTION`, `LOCAL_MOTION_MODEL` 추가. `STORE.event` 를 부르지 않는다.
- [ ] **Step 4:** 새 테스트와 `python3 -m unittest tests.test_http_v06 tests.test_marketing_v06` → PASS
- [ ] **Step 5: Commit** `동작 따라 하기 API (내 컴퓨터·최고관리자 전용)`

### Task 5: 화면

**Files:**
- Create: `V6/motion_v06.js`, `V6/tests/motion_flow_check.js`
- Modify: `V6/index_v06.html`(`marketing_v06.js` 다음에 script), `V6/marketing_v06.js:68`(`videoStudio` 끝에 `motionSection()` 추가), `V6/backend/server_v06.py`(정적 파일 목록), `V6/tools/package_vercel.py:9`(`PUBLIC_FILES`)

**Interfaces:**
- Consumes: Task 4 의 API, `app_v06.js` 의 `el, p, button, api, S, feedback`
- Produces: `motionSection() -> Element | null`. `S.status.features.local_motion` 과 `S.user.role==='owner'` 가 아니면 `null`.

- [ ] **Step 1:** `tests/upload_flow_check.js` 의 방식으로 검사 작성: 꺼짐·일반 계정이면 `null`; 확인란 전에는 ‘준비하기’ 비활성; 15초 초과 영상은 요청을 보내지 않음; ‘영상 만들기’는 확인 창에서 취소하면 `/api/motion/confirm` 을 부르지 않음; `unknown` 카드에는 다시 보내는 버튼이 없음; `completed` 카드에 `video` 요소.
- [ ] **Step 2:** `node tests/motion_flow_check.js` → FAIL
- [ ] **Step 3:** 구현. 제목 `동작 따라 하기 (내 컴퓨터 전용)`. 확인란 문구 `직접 찍었거나 사용 허락을 받은 영상이에요. 파일이 힉스필드로 전송되는 것에 동의해요.` 비용 줄 `지금 크레딧 N · 예상 약 M (5초당 720p 7 · 1080p 12 기준, 실제와 다를 수 있어요)`. 배경 선택 `참고 영상 배경`(기본)/`마스코트 사진 배경`. `unknown` 문구 `접수됐는지 알 수 없어요. 힉스필드의 생성 내역을 먼저 확인하세요. 다시 만들면 크레딧이 두 번 나갈 수 있어요.` 영상 길이는 `<video>` 의 `loadedmetadata` 로 읽고, `api()` 제한 시간은 300000ms, `running` 이면 15초마다 `refresh`.
- [ ] **Step 4:** `node tests/motion_flow_check.js && node tests/upload_flow_check.js && python3 -m unittest tests.test_vercel_package_v06` → 모두 통과
- [ ] **Step 5: Commit** `동작 따라 하기 화면`

### Task 6: 결제 전 확인

- [ ] **Step 1:** 전체: `python3 -m unittest discover -s tests` 와 `for f in tests/*_check.js; do node "$f" || exit 1; done`. 이 작업 전부터 실패하던 항목은 따로 적는다.
- [ ] **Step 2:** 화면 확인은 DB 를 비우고 임시 저장소로: `DATABASE_URL= LOCAL_MOTION=1 python3 -u backend/server_v06.py --port 8791 --data <scratchpad>/run/accounts.sqlite3`. 시험용 최고관리자를 만들어 칸이 보이는지, `DATABASE_URL= ` 실행에서 `LOCAL_MOTION` 을 빼면 안 보이는지 확인.
- [ ] **Step 3:** 사용자 확인 후, 시험 사진과 직접 만든 3초 시험 영상으로 ‘준비하기’까지. 잔액이 화면에 나오고 생성 내역에 새 항목이 없어야 한다.
- [ ] **Step 4:** 결과 보고: 통과 / 막힘 / 확인 못 함. **여기서 멈추고** 결제 여부는 사용자가 정한다.

### Task 7: 결제 후 1회 시험 (사용자가 결제한 뒤)

- [ ] **Step 1:** `balance` 로 결제한 계정이 MCP 에 연결됐는지 확인.
- [ ] **Step 2:** 사용자 확인 후, 5초 이하·한 사람 전신 영상으로 720p **1회**.
- [ ] **Step 3:** 실제 응답을 가짜 값으로 바꿔 fixtures 에 저장. 파서가 틀렸으면 저장된 `raw` 로 실패 테스트를 먼저 만들고 고친다. **다시 생성하지 않고** 같은 작업 ID 로 확인한다.
- [ ] **Step 4:** 웹 재생, 차감 크레딧(전후 잔액), 소리, 동작·분위기·마스코트 유지를 사용자와 확인하고 설계 문서의 ‘아직 모르는 것’을 갱신. 커밋.
