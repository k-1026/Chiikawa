# 유튜브·인스타그램 계정 연결과 업로드 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 축제 공식 유튜브·인스타그램 계정을 한 번 연결해 두면, 권한 있는 사용자가 파일을 넣고 업로드 버튼을 눌러 그 계정에 게시(유튜브 영상, 인스타 릴스, 인스타 캐러셀)할 수 있게 한다.

**Architecture:** 서버가 OAuth 로 연결하고 토큰을 암호화해 저장한다. 브라우저는 파일을 3MiB 조각으로 서버에 보내고, 서버의 백그라운드 작업이 유튜브에는 이어 올리기로 전송하고 인스타그램에는 임시 공개 주소를 주어 게시한다. 화면은 작업 상태를 조회한다. 기존 `d14d639` 의 브라우저 직접 업로드는 바꾼다.

**Tech Stack:** Python 3.12 표준 `http.server`, SQLite/Supabase(PostgreSQL), `cryptography`(Fernet), Pillow, `urllib`, 바닐라 JS, node `vm` 화면 시험

**Spec:** `docs/superpowers/specs/2026-11-30-marketing-sns-publish-design.md` (1~4·6·7·9·10절. 5절 캐러셀 생성은 별도 계획)

## 시작 전

- 기준: `origin/main` `2ee7b8f`. **여기서 새 워크트리·브랜치**를 만든다(superpowers:using-git-worktrees). 그 뒤 커밋이 있으면 아래 파일의 변경을 먼저 읽는다. `~/Developer` 체크아웃은 직접 고치지 않는다.
- 설계·계획 문서 두 개를 새 브랜치로 복사해 첫 커밋으로 넣는다.
- 아래 경로의 `V6/` 는 `대사투!페스티벌 데모 시안/데모_v06/` 이다.
- 시험 환경: 이 컴퓨터에는 PIL·docx·hwpx 가 없어 `2ee7b8f` 에서 169개 중 실패 1·오류 7 이다. 스크래치패드의 venv 에 `Dockerfile.v06` 의 pip 목록과 `cryptography` 를 설치해 기준을 다시 잰다. **설치(패키지 내려받기)는 사용자에게 먼저 확인한다.**
- 전체 시험 명령(V6 에서): `<venv>/bin/python -m unittest discover -s tests`

## Global Constraints

- SNS 는 `youtube`, `instagram` 두 곳. 게시 종류는 `youtube/video`, `instagram/reel`, `instagram/carousel`.
- 연결·해제·권한 지정은 최고관리자만. 게시는 최고관리자와 최고관리자가 켠 승인 사용자만. 기본은 꺼짐.
- 영상 MP4 100MiB 이하. 이미지 JPEG/PNG, 8MiB 이하, 비율 4:5. 캐러셀 2~10장. 조각 3MiB.
- 유튜브 공개 범위와 아동용 여부는 **기본 선택 없음**. `privacyStatus` 는 항상 보낸다. AI 표시는 **기본 켜짐**.
- 게시 전 "○○ 계정에 게시합니다" 확인을 받는다. 확인 없는 요청은 서버가 거절한다.
- 결과를 모르면 `unknown`. **자동으로 다시 보내지 않는다.** `done` 은 SNS 가 ID 를 돌려줬거나 게시됨을 확인했을 때만.
- 토큰·앱 비밀값·인가 코드·임시 파일 주소·바깥 요청 URL 은 화면 응답·감사 기록·로그·오류 문구에 남기지 않는다. (임시 파일 주소는 인스타그램에 보내는 요청에만 담는다.)
- 바깥 요청은 자동 이동(redirect)을 따라가지 않는다.
- 환경변수: `SNS_TOKEN_KEY`, `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `IG_APP_ID`, `IG_APP_SECRET`. `SNS_TOKEN_KEY` 가 없거나 형식이 틀리면 SNS 기능 전체가 꺼진다. 나머지는 해당 SNS 만 끈다.
- 자동 시험은 외부 서비스를 부르지 않는다. 실제 게시 시험은 사용자 승인 후, 유튜브는 비공개, 인스타그램은 시험 계정으로.
- `main` 은 Render 자동 배포다. **푸시·병합은 사용자 승인 후**, 그리고 `007_sns.sql` 실행 후.
- 화면 디자인 다듬기는 하지 않는다. 문구는 쉬운 한국어 존댓말(기존 화면 말투).

## Review Focus

1. 업로드 버튼을 두 번 누르거나 새로고침 후 같은 파일을 다시 올림 → 게시는 한 번 (Task 5)
2. 게시 도중 서버가 다시 시작됨 → "실패"가 아니라 "결과 확인 필요" (Task 5)
3. 확인 창을 띄운 사이 연결 계정이 바뀜 → 새 계정에 올리지 않고 거절 (Task 5)
4. 작업이 도는 동안 게시 권한이 꺼지거나 사용자가 정지됨 → 게시하지 않음 (Task 5·6)
5. 연결 토큰이 만료·철회됨 → "다시 연결" 안내, 원인 모를 오류로 끝내지 않음 (Task 2)

## File Structure

| 파일 | 책임 |
|---|---|
| `V6/backend/sns_store_v06.py` (새) | 표, 토큰 암호화, 계정·권한·state·작업 저장 |
| `V6/backend/sns_http_v06.py` (새) | 바깥 HTTP 호출 하나(자동 이동 없음, 시험에서 바꿔 끼움) |
| `V6/backend/sns_connect_v06.py` (새) | Google·Instagram OAuth, 갱신, 해제 |
| `V6/backend/sns_media_v06.py` (새) | 조각 받기, 파일 검사·변환, 임시 공개 주소, 삭제 |
| `V6/backend/sns_publish_v06.py` (새) | 작업 흐름, 유튜브·인스타그램 게시 |
| `V6/backend/sns_api_v06.py` (새) | HTTP 경로 처리 |
| `V6/backend/server_v06.py` | 경로 연결, CSP, `clean_env` |
| `V6/upload_v06.js` (다시 씀) · `V6/app_v06.js` | 업로드 화면 · 게시 권한 단추 |
| `V6/supabase/007_sns.sql` (새) | 비공개 스키마 표 + RLS |

---

### Task 1: 저장·암호화·게시 권한

**Files:**
- Create: `V6/backend/sns_store_v06.py`, `V6/supabase/007_sns.sql`, `V6/tests/test_sns_store_v06.py`
- Modify: `Dockerfile.v06`(pip 에 `cryptography`)

**Interfaces:**
- Consumes: `auth_v06.Store`(`db()`, `user(id)`, `require_access(u)`, `require_owner(u)`, `event()`), `auth_v06.Error`, `now`, `digest`
- Produces: `class Sns(store, env=None, clock=now)`
  - `enabled() -> bool`
  - `save_account(provider, account_id, name, tokens: dict, expires_at: int, by: int)`, `account(provider) -> dict | None`(`tokens` 는 복호화한 dict), `public_account(provider) -> dict`(`connected, name, account_id, needs_reconnect, expires_at`), `update_tokens(provider, tokens, expires_at)`, `mark_reconnect(provider)`, `delete_account(provider)`
  - `set_poster(owner: dict, user_id: int, allowed: bool)`, `can_post(user) -> bool`, `require_poster(user)`
  - `create_state(provider, user_id, session_digest) -> str`, `put_code(provider, state, code) -> bool`, `take_state(state, user_id, session_digest) -> tuple[str, str] | None`
  - `create_job(job_id, user_id, provider, kind, account_id, fingerprint, instance) -> tuple[dict, bool]`, `job(job_id) -> dict | None`, `jobs(user_id: int | None, limit=20) -> list[dict]`, `move(job_id, expect: tuple, state: str, **fields) -> bool`, `touch(job_id)`
  - `ACTIVE = ('uploading','processing','publishing')`

표(SQLite 는 `__init__` 에서 만들고, PostgreSQL 은 어댑터가 `CREATE TABLE` 을 건너뛰므로 `007_sns.sql` 로 만든다. 서버 시작 때는 이 표를 읽지 않는다. `INSERT OR REPLACE` 는 새 표에 쓰지 않고 DELETE 후 INSERT 한다.)

```
sns_accounts(provider TEXT PK, account_id, name, secret, expires_at, refreshed_at, connected_by, connected_at, needs_reconnect DEFAULT 0)
sns_posters(user_id INTEGER PK, granted_by, granted_at)
sns_states(state TEXT PK, provider, user_id, session, code TEXT DEFAULT '', expires_at)
sns_jobs(id TEXT PK, user_id, provider, kind, account_id, state, fingerprint, remote_id DEFAULT '', link DEFAULT '', note DEFAULT '', instance, created_at, updated_at)
```

`007_sns.sql` 은 `006_plans.sql` 형식(`daesatu` 스키마, 정수는 BIGINT, RLS, `REVOKE ALL ... FROM PUBLIC, anon, authenticated`), 사용자 표에 외래키 없음.

- [ ] **Step 1: 실패하는 시험** — `test_sns_store_v06.py`. 공통 준비: `Store(tmp/'db.sqlite3')`, `Sns(store, env={'SNS_TOKEN_KEY': Fernet.generate_key().decode()})`, `provision_manager` 로 사용자.
  - `test_disabled_without_valid_key`: env `{}` 와 `{'SNS_TOKEN_KEY':'abc'}` → `enabled()` False, `save_account` 는 `Error` status 503
  - `test_tokens_are_encrypted_at_rest`: 저장 후 `sns_accounts.secret` 에 `'AT-secret'`, `'RT-secret'` 이 없음. `account()['tokens']` 는 원래 값. `public_account()` 를 `json.dumps` 한 글에 두 값이 없음
  - `test_wrong_key_means_reconnect`: 다른 키로 만든 `Sns` 의 `account()` → `needs_reconnect` True, `tokens == {}`
  - `test_only_owner_grants_and_manager_needs_grant`: manager 는 `can_post` False, manager 가 `set_poster` → `Error` 403, 최고관리자가 켜면 True, 사용자 `status='suspended'` 면 다시 False
  - `test_state_is_single_use_and_bound`: `take_state` 는 코드가 오기 전 `None`(state 유지). `put_code` 는 다른 provider → False, 두 번째 호출 → False. 다른 user_id 나 session 으로 `take_state` → `Error` 400. 성공 뒤 다시 → `Error` 400. clock 을 601초 뒤로 → `put_code` False. DB 에 state 원문과 code 평문이 없음
  - `test_job_dedupe`: 같은 `job_id` → `(기존, False)`. 같은 사용자 아닌 사람이 같은 id → `Error` 409. 다른 id·같은 fingerprint 가 `ACTIVE` 또는 `unknown` → `Error` 409. 기존이 `done`/`failed` 면 새로 생성
  - `test_move_is_compare_and_set`: `move(id, ('uploading',), 'publishing')` True, 같은 호출 다시 False
  - `test_sql_private`: `007_sns.sql` 에 네 표의 `ENABLE ROW LEVEL SECURITY` 와 `REVOKE ALL`
- [ ] **Step 2:** `<venv>/bin/python -m unittest discover -s tests -p 'test_sns_store*' -v` → import 실패
- [ ] **Step 3:** 구현. `create_job` 은 `db.execute('BEGIN IMMEDIATE')` 안에서 조회와 삽입. `state` 는 `digest()` 로 저장, `code` 는 암호화, 만료 600초. `can_post` 는 `require_access` 가 통과하고 (`role=='owner'` 또는 `sns_posters` 에 있음).
- [ ] **Step 4:** 같은 명령 → 통과
- [ ] **Step 5:** `git add` 해당 파일 → `git commit -m "SNS: 계정·권한·작업 저장과 토큰 암호화"`

### Task 2: OAuth 연결·갱신

**Files:**
- Create: `V6/backend/sns_http_v06.py`, `V6/backend/sns_connect_v06.py`, `V6/tests/sns_fakes.py`, `V6/tests/test_sns_connect_v06.py`

**Interfaces:**
- Consumes: Task 1 `Sns`
- Produces:
  - `sns_http_v06`: `Resp(status: int, headers: dict, body: bytes)`(헤더 이름은 소문자, `.json() -> dict`, 실패 시 `{}`), `class NetError(Exception)`(문구에 URL 없음), `call(method, url, headers=None, data=None, timeout=30) -> Resp`(3xx·4xx·5xx 도 `Resp` 로 돌려줌, `data` 는 bytes 또는 파일 객체)
  - `sns_fakes.FakeHttp(*replies)`: `__call__` 이 `calls` 에 기록하고 다음 reply 를 돌려줌(`NetError` 인스턴스면 raise)
  - `class Connect(sns, http=sns_http_v06.call, env=None, clock=now)`: `configured(provider) -> bool`, `authorize_url(provider, state, redirect_uri) -> str`, `finish(provider, code, redirect_uri, by: int)`, `access_token(provider) -> str`, `disconnect(provider)`
  - `class Reconnect(Error)` status 409, 문구 `"계정 연결이 만료됐어요. 최고관리자가 다시 연결해 주세요."`

공식 문서에서 확인한 값(구현 중 원문과 다르면 원문을 따르고 보고):

| | 값 |
|---|---|
| Google 승인 | `https://accounts.google.com/o/oauth2/v2/auth` — `client_id, redirect_uri, response_type=code, scope`(공백 구분: `…/auth/youtube.upload …/auth/youtube.readonly`), `access_type=offline, prompt=consent select_account, state` |
| Google 토큰 | `POST https://oauth2.googleapis.com/token` form: 교환 `code, client_id, client_secret, redirect_uri, grant_type=authorization_code` / 갱신 `client_id, client_secret, refresh_token, grant_type=refresh_token`. 만료·철회 오류 `invalid_grant` |
| Google 해제 | `POST https://oauth2.googleapis.com/revoke?token=…` |
| 채널 | `GET https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true` (Bearer) → `items[0].id`, `items[0].snippet.title` |
| IG 승인 | `https://www.instagram.com/oauth/authorize` — `client_id, redirect_uri, response_type=code, scope=instagram_business_basic,instagram_business_content_publish, state, enable_fb_login=false, force_reauth=true` |
| IG 단기 토큰 | `POST https://api.instagram.com/oauth/access_token` form: `client_id, client_secret, grant_type=authorization_code, redirect_uri, code` → `{"data":[{access_token,user_id,permissions}]}` |
| IG 장기 토큰 | `GET https://graph.instagram.com/access_token?grant_type=ig_exchange_token&client_secret=…&access_token=…` → `access_token, expires_in` |
| IG 갱신 | `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=…` (발급 24시간 뒤, 만료 전) |
| IG 계정 | `GET https://graph.instagram.com/v27.0/me?fields=user_id,username&access_token=…` |

IG 응답은 `data` 배열로 감싼 모양과 평평한 모양을 둘 다 읽는다.

- [ ] **Step 1: 실패하는 시험**
  - `test_authorize_urls`: 두 provider 의 호스트·경로와 위 파라미터가 `parse_qs` 로 정확히 일치. `client_secret` 문자열이 URL 에 없음
  - `test_google_finish_saves_channel`: 교환→채널 조회 reply. 계정 `account_id=='UC1'`, `name=='대사투 공식'`, tokens 에 access·refresh
  - `test_google_finish_rejects`: refresh_token 없음 / `scope` 에 youtube.upload 없음 / `items` 가 빈 배열 → 각각 `Error` 400, 계정 저장 안 됨. 채널 없음 문구에 `"채널"`
  - `test_instagram_finish_both_shapes`: `data` 배열형과 평평한 형 모두 저장, `expires_at == clock()+expires_in`, 저장 토큰은 장기 토큰. `permissions` 에 `instagram_business_content_publish` 없으면 400
  - `test_access_token_refreshes`: Google 은 남은 시간 < 120초면 갱신, 충분하면 호출 0회. IG 는 남은 시간 < 30일이고 `refreshed_at` 이 24시간 넘었을 때만 갱신
  - `test_revoked_token_asks_reconnect`: Google `400 {"error":"invalid_grant"}` → `Reconnect`, `public_account()['needs_reconnect']` True. IG 는 만료 시각이 지났으면 호출 없이 같은 결과, 갱신이 401/400 이면 같은 결과
  - `test_temporary_failure_keeps_connection`: 갱신 중 `NetError`/500 → `Error` 503, `needs_reconnect` False. 단 IG 에서 기존 토큰이 아직 유효하면 갱신 실패에도 기존 토큰을 돌려줌
  - `test_disconnect`: Google 은 revoke 호출 후 삭제, revoke 가 `NetError` 여도 삭제. IG 는 호출 없이 삭제
  - `test_errors_hide_secrets`: 모든 오류 `str(e)` 에 `client_secret` 값, code, 토큰, `'http'` 가 없음
  - `test_http_does_not_follow_redirect`: 127.0.0.1 임시 서버가 302 → `call` 의 status 302, 대상 경로는 요청되지 않음
- [ ] **Step 2:** `-p 'test_sns_connect*'` → 실패
- [ ] **Step 3:** 두 모듈과 `sns_fakes.py` 구현. 자동 이동 차단은 `HTTPRedirectHandler.redirect_request` 가 `None` 을 돌려주게 하고 `HTTPError` 를 `Resp` 로 바꾼다.
- [ ] **Step 4:** 통과 확인
- [ ] **Step 5:** `git commit -m "SNS: 유튜브·인스타그램 계정 연결과 토큰 갱신"`

### Task 3: 서버 경로 — 상태·연결·권한

**Files:**
- Create: `V6/backend/sns_api_v06.py`, `V6/tests/test_sns_http_v06.py`
- Modify: `V6/backend/server_v06.py`(`clean_env` 키 5개 추가, `get`/`post` 연결, `/api/admin/users` 에 `sns_poster`)

**Interfaces:**
- Consumes: Task 1·2
- Produces: `sns_api_v06.App(store, env=None, http=sns_http_v06.call)` — 속성 `sns, connect`(Task 4·5 가 `files, publisher` 추가). `get(handler, path, user, session) -> bool`, `post(handler, path, body, user) -> bool`, `callback(handler, path) -> bool`. `server_v06.sns_app()` 은 현재 `STORE` 에 대한 `App` 하나를 돌려줌

| 경로 | 권한 | 동작·응답 |
|---|---|---|
| `GET /api/sns/status` | 승인 사용자 | `{enabled, can_post, is_owner, accounts:{youtube,instagram}}` 각 `{configured, connected, name, account_id, needs_reconnect}`, 최고관리자에게만 `expires_at` |
| `POST /api/sns/connect/start {provider}` | 최고관리자 | `{url, state}` |
| `GET /sns/callback/{youtube,instagram}` | 없음 | state·code 가 맞으면 `put_code`. 항상 고정 HTML(성공 "원래 화면에서 [연결 확인]을 눌러 주세요", 실패 "연결하지 못했어요"). 요청 값을 화면에 넣지 않음. `Set-Cookie` 없음. `identity()` 보다 먼저 처리 |
| `POST /api/sns/connect/finish {state}` | 최고관리자 | 코드 전이면 `{pending:true}`, 아니면 교환 후 status |
| `POST /api/sns/disconnect {provider}` | 최고관리자 | 삭제 후 status |
| `POST /api/sns/posters {user_id, allowed}` | 최고관리자 | `{ok:true}` |

리디렉션 주소: `(public_origin() or 'http://localhost:<port>') + '/sns/callback/<provider>'`. 감사 기록: `sns_connect`, `sns_disconnect`, `sns_poster`(detail 은 provider 또는 on/off).

- [ ] **Step 1: 실패하는 시험** — `test_http_v06.HttpTests` 방식으로 서버를 띄우고 `App` 에 `FakeHttp` 주입
  - `test_status_requires_login`(401) / `test_manager_cannot_connect_or_grant`(403)
  - `test_connect_round_trip`: owner start → 쿠키 없는 별도 클라이언트로 callback → 200, `Set-Cookie` 헤더 없음 → finish → `accounts.youtube.name`. 응답들과 audit detail 에 code·토큰 없음
  - `test_callback_never_reflects_input`: `?state=<script>&code=x`, `?error=access_denied` → 200, 본문에 `<script>` 없음, 저장 없음
  - `test_finish_needs_same_session`: owner 가 다시 로그인한 새 세션의 finish → 400
  - `test_key_missing_disables`: `SNS_TOKEN_KEY` 없음 → status `enabled:false`, start 503
  - `test_grant_shows_in_user_list`
- [ ] **Step 2:** 실패 확인 → **Step 3:** 구현 → **Step 4:** 새 시험과 `test_http_v06` 통과
- [ ] **Step 5:** `git commit -m "SNS: 계정 연결·게시 권한 API"`

### Task 4: 파일 받기와 임시 공개 주소

**Files:**
- Create: `V6/backend/sns_media_v06.py`, `V6/tests/test_sns_media_v06.py`
- Modify: `V6/backend/sns_api_v06.py`, `V6/backend/server_v06.py`

**Interfaces:**
- Produces: `CHUNK=3*1024*1024`, `VIDEO_MAX=100*1024*1024`, `IMAGE_MAX=8*1024*1024`, `TOTAL_MAX=300*1024*1024`; `class Files(root=None, clock=now)`:
  - `create(user_id, kind: 'video'|'image', size) -> dict`(`{id, chunk}`)
  - `append(user_id, file_id, offset, data: bytes) -> dict`(`{received, ready}`)
  - `take(user_id, ids: list, kind) -> list[dict]`(`id, path, size, sha256, mime`; 완성된 본인 파일만, 가져간 파일은 잠겨 다시 take 불가)
  - `unlock(ids)`, `delete(ids)`(임시 주소도 폐기), `expose(file_id) -> str`(token + `.mp4`/`.jpg`), `resolve(name) -> tuple[Path, str] | None`, `sweep()`
- 경로: `POST /api/sns/files {kind,size}`(게시 권한, `STORE.limit('snsfile:<uid>', 40, 3600)`) · `POST /api/sns/files/<id>?offset=N` (`Content-Type: application/octet-stream`, `1 ≤ Content-Length ≤ CHUNK`) · `GET|HEAD /sns/media/<name>`(로그인 없음, Range 지원, `do_HEAD` 는 이 경로만)

`do_POST` 는 조각 경로만 JSON 검사 대신 octet-stream 을 받는다. **Host·Origin·CSRF·게시 권한 검사를 본문 읽기 전에** 그대로 한다. 파일 목록은 메모리, 본문은 `tempfile.gettempdir()/daesatu_sns`(0o700)에 두고 `Files` 가 만들어질 때 비운다. 파일 이름은 서버가 만든 ID 만 쓴다. `create` 는 먼저 `sweep()` 를 부른다(24시간 지난 파일 삭제). 영상·임시 공개 파일은 조각 단위로 읽고 써서 전체를 메모리에 올리지 않는다.

- [ ] **Step 1: 실패하는 시험**
  - `test_chunks_assemble_and_hash`: 두 조각 → `ready`, sha256 일치
  - `test_offset_rules`: 건너뛴 offset → `Error` 409(문구에 받은 크기). 마지막 조각 재전송(offset+len == received) → 같은 `received`, 파일 안 늘어남. 선언 크기 초과 → 413
  - `test_limits`: video `VIDEO_MAX+1`, image `IMAGE_MAX+1`, size 0/음수/문자열 → 거절. 합계 `TOTAL_MAX` 초과 → 429. 사용자당 대기 11개 초과 → 429
  - `test_video_must_be_mp4`: `bytes[4:8] != b'ftyp'` → 완성 때 400, 파일 삭제
  - `test_image_normalised`: 2160×2700 PNG(투명) → 1080×1350 JPEG, 투명은 흰색. EXIF 회전 반영 후 비율 판단
  - `test_image_rejections`: 1080×1080, GIF, 확장자만 이미지인 글, 4천만 화소 초과 → 400(문구에 `1080×1350` 또는 `JPEG`)
  - `test_other_users_file`: 다른 사용자의 id 로 append/take → 404
  - `test_public_url_lifecycle`: `expose` 이름은 40자 이상, `resolve` 성공, `delete` 후 `None`, `resolve('../x')` → `None`
  - `test_sweep_removes_old`: 24시간 지난 파일 삭제
  - HTTP: CSRF 없는 조각 → 403, 권한 없는 사용자 → 403, `CHUNK+1` → 413, `/sns/media/<name>` GET 200 · `Range: bytes=0-3` → 206 4바이트 · HEAD 200 본문 없음 · 모르는 이름 404
- [ ] **Step 2~4:** 실패 → 구현 → 통과
- [ ] **Step 5:** `git commit -m "SNS: 파일 조각 업로드와 임시 공개 주소"`

### Task 5: 게시 작업과 유튜브

**Files:**
- Create: `V6/backend/sns_publish_v06.py`, `V6/tests/test_sns_publish_v06.py`
- Modify: `V6/backend/sns_api_v06.py`

**Interfaces:**
- Consumes: `Sns`, `Connect.access(provider) -> (account_id, token)`, `Files.take/delete/unlock`. **전송 직전에 `access()` 로 받은 `account_id` 가 작업의 `account_id` 와 같은지 비교하고, 그 id 와 그 토큰으로만 보낸다.** `access_token()` 과 `account()` 를 따로 읽지 않는다 (Task 6 도 같음)
- Produces: `class Publisher(sns, connect, files, http, origin: Callable[[], str], sleep=time.sleep, spawn=<daemon thread>, instance=<token_hex(8)>)`: `submit(user, body) -> dict`, `status(user, job_id) -> dict`, `recent(user) -> list`, `resolve(user, job_id) -> dict`. 공개 작업 모양 `{id, provider, kind, state, link, note, created_at, updated_at}`
- 경로: `POST /api/sns/publish` → `{job}` · `GET /api/sns/jobs` → `{jobs}` · `GET /api/sns/jobs/<id>` → `{job}` · `POST /api/sns/jobs/<id>/resolve {not_posted:true}`

`body`: `{request_id(^[A-Za-z0-9_-]{16,64}$), provider, kind, file_ids, account_id, confirmed: true, ai: bool, title, description, privacy, kids, caption}`

검사 순서: 게시 권한 → request_id 가 본인의 기존 작업이면 그대로 반환 → `confirmed is True` → 연결됨 → `account_id` 일치(아니면 409 `"연결 계정이 바뀌었어요. 화면을 새로고침해 계정을 확인해 주세요."`) → 항목 → 파일 `take` → `create_job`(fingerprint = sha256(provider, account_id, 파일 sha256 순서대로)). `create_job` 이 거절하면 `unlock`. 사용자당 동시 진행 1개, 서버 전체 2개(429).
유튜브 항목: 제목 1~100자, 설명 UTF-8 5000바이트 이하, 둘 다 `<>` 없음, `privacy ∈ {private, unlisted, public}`, `kids` 는 bool(빠지면 거절), `ai` bool.

유튜브 흐름(`uploading`):
1. `POST https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status`, 헤더 `Authorization, Content-Type: application/json; charset=UTF-8, X-Upload-Content-Length, X-Upload-Content-Type: video/mp4`, 본문 `{snippet:{title,description,categoryId:'22'}, status:{privacyStatus, selfDeclaredMadeForKids, containsSyntheticMedia}}`
2. `Location` 은 `https://www.googleapis.com/upload/youtube/` 로 시작해야 함
3. **권한 재확인(`can_post`, 계정 동일) 후** `move(('uploading',),'publishing')`. 실패하면 보내지 않음
4. 파일 객체를 `PUT`(`Authorization, Content-Length, Content-Type: video/mp4`)
5. 200/201 + 올바른 `id` → `done`, `link=https://youtu.be/<id>`, `note` 에 응답의 실제 `privacyStatus`
6. 4xx → `failed`. `NetError`·5xx·그 밖 → 상태 조회 `PUT` (`Content-Length: 0`, `Content-Range: bytes */<크기>`): 200/201+id → `done`, 308 → `failed`("끝까지 보내지 못했어요"; 이 세션은 이어 보내지 않음), 나머지 → `unknown`

중단 판정(`status`/`recent` 에서): `ACTIVE` 이고 `instance` 가 다르고 `updated_at` 이 900초 넘게 지남 → `uploading` 은 `failed`("서버가 다시 시작됐어요. 파일을 다시 올려 주세요."), `processing`·`publishing` 은 `unknown`.
끝난 작업(`done/failed/unknown`)의 파일은 삭제. 작업 안의 예기치 못한 예외: `publishing` 이면 `unknown`, 아니면 `failed`. 감사 기록: `sns_publish_request`, `sns_publish_<state>`(detail = `provider/kind` + 오류 분류만).

- [ ] **Step 1: 실패하는 시험** (`spawn=lambda f: f()`, `FakeHttp`)
  - `test_youtube_success`: 호출 2회, 본문·헤더 위와 일치, `done`, 링크, 파일 삭제
  - `test_rejects_without_sending`: confirmed 없음 / privacy 빠짐 / kids 빠짐 / 제목 101자 / `<` / 권한 없음 → HTTP 호출 0회
  - `test_same_request_id_posts_once`, `test_same_file_while_active_or_unknown_is_409`
  - `test_account_changed_is_409`
  - `test_permission_revoked_before_send`: initiate reply 처리 중 권한을 끔 → PUT 없음, `failed`
  - `test_bad_location_not_used`
  - `test_quota_message`: initiate 403 `quotaExceeded` → `failed`, note 에 `"한도"`
  - `test_put_unknown_outcomes`: (`NetError`→상태조회 200+id → done) (500→308 → failed) (`NetError`→`NetError` → unknown, PUT 본문 전송은 1회)
  - `test_interrupted_after_restart`: 다른 instance + 901초 → publishing→unknown, uploading→failed. 900초 이내면 그대로
  - `test_resolve`: 본인 또는 최고관리자만, `unknown` 만, `not_posted is True` → `failed`. 그 뒤 같은 파일 새 작업 가능
  - `test_jobs_privacy`: 남의 작업 조회 404, 최고관리자는 가능. 응답에 `fingerprint, instance, account_id` 없음
  - `test_reconnect_error_is_visible`: `access_token` 이 `Reconnect` → `failed`, note 가 그 문구
- [ ] **Step 2~4:** 실패 → 구현 → 통과
- [ ] **Step 5:** `git commit -m "SNS: 게시 작업과 유튜브 업로드"`

### Task 6: 인스타그램 릴스·캐러셀

**Files:**
- Modify: `V6/backend/sns_publish_v06.py`, `V6/tests/test_sns_publish_v06.py`

**Interfaces:**
- Consumes: `Files.expose`, `origin()`, Task 5 의 작업 흐름. 새 공개 함수 없음

항목: `caption` 2200자 이하, `#` 태그 30개·`@` 태그 20개 이하. `reel` 은 video 1개, `carousel` 은 image 2~10개. `origin()` 이 빈 값이면 거절(503 `"인스타그램 업로드는 공개 주소가 있는 서버에서만 할 수 있어요."`). 파일 주소 `origin() + '/sns/media/' + expose(id)`.
호스트 `https://graph.instagram.com/v27.0`. POST 는 JSON 본문 + `Authorization: Bearer`. GET 은 `access_token` 쿼리.
- 릴스: `POST /<account_id>/media {media_type:'REELS', video_url, caption, is_ai_generated}`
- 캐러셀: 이미지마다 `{image_url, is_carousel_item:true}`(caption·is_ai_generated 없음) → 각각 `FINISHED` 확인 → `{media_type:'CAROUSEL', children:'id1,id2', caption, is_ai_generated}`
- 상태: `GET /<container>?fields=status_code`, 대기 `[10,60,60,60,60,60]` 초(`sleep` 주입, 매번 `touch`). `ERROR`/`EXPIRED`/시간 초과 → `failed`. 조회의 `NetError`·5xx 는 다음 차례에 다시 조회
- `processing` → **권한·계정 재확인** → `move(('processing',),'publishing')` → `POST /<account_id>/media_publish {creation_id}`
- 게시 응답: 200+`id` → `done` 후 `GET /<id>?fields=permalink`(실패해도 `done`, 링크만 비움). 4xx → `failed`. `NetError`·5xx·id 없음 → 컨테이너 상태 조회: `PUBLISHED` → `done`, 그 외·조회 실패 → `unknown`. **`media_publish` 는 작업당 최대 1회**
- 오류 note 는 고정 문구 + 숫자 `code/subcode` 만(Meta 원문 메시지는 넣지 않음). 컨테이너 `ERROR` 문구에는 영상 규격 안내(MP4/MOV, H.264/HEVC, 23~60fps, 가로 1920 이하, 3초~15분)

- [ ] **Step 1: 실패하는 시험**
  - `test_reel_success`(요청 순서·본문, permalink, 끝난 뒤 `resolve(name)` 이 None)
  - `test_carousel_order_and_ai_flag`: `children` 이 고른 순서, `is_ai_generated` 는 부모에만
  - `test_carousel_count`: 1장·11장 거절, 호출 0회 / `test_caption_limits` / `test_no_public_origin`
  - `test_processing_error_and_timeout`: `media_publish` 호출 없음, `failed`, 파일 삭제
  - `test_permission_revoked_during_processing`: `sleep` 안에서 권한 끔 → `media_publish` 없음
  - `test_publish_unknown_outcomes`: (`NetError`→`PUBLISHED` → done) (500→`FINISHED` → unknown) (`NetError`→`NetError` → unknown). 각각 `media_publish` 1회
  - `test_no_secret_in_job_or_audit`: 토큰과 임시 주소가 작업 응답·audit 에 없음
- [ ] **Step 2~4:** 실패 → 구현 → 통과
- [ ] **Step 5:** `git commit -m "SNS: 인스타그램 릴스·캐러셀 게시"`

### Task 7: 업로드 화면 교체

**Files:**
- Rewrite: `V6/upload_v06.js`, `V6/tests/upload_flow_check.js`, `V6/tests/test_upload_v06.py`
- Modify: `V6/app_v06.js`(`admin()` 사용자 줄에 "게시 권한 켜기/끄기" 단추(최고관리자 줄 제외), 기록 이름표 `sns_*`), `V6/backend/server_v06.py`(CSP 의 `accounts.google.com`·`www.googleapis.com` 제거, `img-src` 에 `blob:` 추가, `google_client_id`·`CLIENT_ID`·`GOOGLE_CLIENT_ID` 제거), `render.yaml`(`GOOGLE_CLIENT_ID` → 환경변수 5개 `sync: false`), `V6/.env.example`

**Interfaces:**
- Consumes: Task 3~6 의 API. `app_v06.js` 의 `el, button, p, heading, api, feedback, render, route, outsideLink, S`, `$('#guide')` 대화상자
- Produces: 전역 `uploadView()`, `upForget()`(이름 유지: `logout` 이 부름)

화면(설계 4절 순서):
- 맨 위 **계정 연결**: 연결 이름·"다시 연결 필요". 최고관리자에게만 [계정 연결](새 창으로 `url`; 창은 클릭 즉시 빈 창을 먼저 연 뒤 주소를 넣고 `opener=null`) → [연결 확인](`connect/finish`) → [연결 해제](확인 후)
- 카드 3개: **유튜브 영상**, **인스타그램 릴스**, **인스타그램 캐러셀**(이미지 여러 장, 위/아래로 순서 바꾸기·빼기, 번호 표시). 각 카드에 대상 계정 이름, 미리보기, AI 표시 체크(기본 켜짐), 권리 확인 안내. 유튜브는 기존 이용 안내(약관·Google 개인정보처리방침 링크)를 서버 경유에 맞는 문구로 고쳐 유지하고, 공개 범위·아동용은 선택 없음
- 업로드 클릭 → 항목 검사(서버와 같은 글자 수·태그 수·파일 제한) → 확인 창 `"<계정 이름> 계정에 게시합니다"` + SNS·종류·(유튜브)공개 범위 → [게시하기]를 눌러야 전송
- 전송: 파일마다 `/api/sns/files` → `file.slice` 를 3MiB 씩 `fetch`(헤더 `X-CSRF-Token: S.csrf`) → `/api/sns/publish` → 3초 간격 `jobs/<id>` 조회. 진행률 표시, 전송 중 `beforeunload` 경고
- 상태 문구: `uploading` 올리는 중 · `processing` SNS 가 처리 중 · `publishing` 게시 중 · `done` 게시했어요(링크) · `failed` note · `unknown` "게시됐는지 확인하지 못했어요. 계정에서 먼저 확인해 주세요." + [올라가지 않은 것을 확인했어요]
- 화면을 다시 열면 `/api/sns/jobs` 로 최근 작업을 보여 준다
- 권한 없음 / 미연결 / 기능 꺼짐: 버튼 비활성 + 이유 한 줄
- `request_id` 는 `crypto.randomUUID()`; 같은 선택 내용의 재시도에는 같은 값, 파일·계정이 바뀌면 새 값

- [ ] **Step 1: 실패하는 시험** — 기존 `world()` 방식의 가짜 `fetch`/`api`
  - `nothing_is_sent_until_confirmed`(확인 전 `/api/sns/` POST 0회, 취소해도 0회)
  - `required_choices_have_no_default`(유튜브 privacy·kids 초기값 `''`, `ai` 초기값 true)
  - `chunks_cover_the_file_in_order`(7MiB → offset 0, 3145728, 6291456)
  - `double_click_publishes_once`
  - `retry_reuses_request_id`
  - `carousel_order_is_what_user_arranged`, 1장·11장 차단
  - `unknown_offers_manual_check_not_resend`
  - `non_poster_sees_disabled_buttons`, 연결 단추는 owner 에게만
  - `user_change_forgets_files`
  - Python: 화면·서버에 `accounts.google.com/gsi`, `GOOGLE_CLIENT_ID` 가 없음. `render.yaml` 에 환경변수 5개
- [ ] **Step 2~4:** 실패 → 구현 → 전체 시험 통과(기준 대비 새 실패 0)
- [ ] **Step 5:** 로컬 서버를 임시 데이터 경로(`--data <scratchpad>/db.sqlite3`)로 띄워 앱 내 브라우저에서 업로드 화면의 비활성 상태와 콘솔 오류 0 확인
- [ ] **Step 6:** `git commit -m "SNS: 연결된 계정으로 올리는 업로드 화면"`

### Task 8: 설정 안내와 실제 연결 시험 (사용자와 함께)

**Files:**
- Create: `V6/deploy/SNS_연결_설정안내.md`
- Modify: `V6/README_v06.md`(업로드 설명 갱신)

- [ ] **Step 1:** 안내 문서 작성. 순서:
  1. Supabase SQL Editor 에서 `007_sns.sql` 실행
  2. 키 만들기: `python3 -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"` → Render `SNS_TOKEN_KEY`
  3. Google Cloud: YouTube Data API v3 사용 설정, **웹 애플리케이션** OAuth 클라이언트, 리디렉션 `https://daesatu-festival-api.onrender.com/sns/callback/youtube`, 동의 화면 게시 상태 Production(Testing 이면 갱신 토큰이 7일 뒤 만료)
  4. Meta 개발자 앱: Instagram 로그인 방식, 리디렉션 `…/sns/callback/instagram`, 프로페셔널 계정(시험용 먼저)을 앱에 추가. 역할·Live 모드 조건은 문서로 확인하지 못했으므로 화면 안내를 따르고 결과를 문서에 적음
  5. Render 에 나머지 4개 값 직접 입력(대화창·Git 금지)
- [ ] **Step 2:** 전체 시험 → 커밋 → **전체 브랜치 검토**
- [ ] **Step 3 (사용자 승인 후):** 병합·푸시(자동 배포). 001~006 이 적용된 실서버에서 로그인·기획안 화면이 그대로인지 확인
- [ ] **Step 4:** 시험 계정 연결(사용자가 로그인). 확인: 새 창 → 연결 확인 흐름, 3MiB 조각이 Vercel 중계를 통과(막히면 `CHUNK` 와 화면의 조각 크기를 1MiB 로 낮춤)
- [ ] **Step 5 (게시마다 승인):** 유튜브 비공개 1건 → 릴스 1건 → 캐러셀 2장 1건(시험 계정). 100MiB 가까운 파일이 Render 무료 서버에서 되는지 확인. 결과와 안 된 것을 안내 문서에 기록
- [ ] **Step 6:** 공식 계정으로 다시 연결(사용자). 공식 계정에는 시험 게시물을 올리지 않음
