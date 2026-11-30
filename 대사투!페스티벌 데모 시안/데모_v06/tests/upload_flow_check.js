// upload_v06.js 의 동작 시험. 실제 Google·YouTube 는 부르지 않는다. (tests/test_upload_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../upload_v06.js', 'utf8')

function world({token = {access_token: 'TOKEN', expires_in: 3599}, granted = true, popupError = null, initStatus = 200, putStatus = 201, putBody = {id: 'abc123def45', status: {privacyStatus: 'private'}}, location = 'https://www.googleapis.com/upload/youtube/v3/videos?upload_id=1'} = {}) {
  const log = {popups: 0, fetches: [], puts: [], revoked: []}
  class XHR {
    constructor() { this.headers = {}; this.upload = {} }
    open(m, u) { this.method = m; this.url = u }
    setRequestHeader(k, v) { this.headers[k] = v }
    send(body) { log.puts.push({method: this.method, url: this.url, headers: this.headers, body}); setImmediate(() => { this.upload.onprogress && this.upload.onprogress({lengthComputable: true, loaded: 5, total: 10}); this.status = putStatus; this.responseText = JSON.stringify(putBody); this.onload() }) }
  }
  const google = {accounts: {oauth2: {
    initTokenClient: cfg => { log.config = cfg; const client = {requestAccessToken() { log.popups++; setImmediate(() => popupError ? cfg.error_callback({type: popupError}) : client.callback(token)) }, callback: cfg.callback}; return client },
    hasGrantedAllScopes: () => granted,
    revoke: (t, done) => { log.revoked.push(t); done({successful: true}) }}}}
  const fetch = async (url, o) => { log.fetches.push({url, ...o}); return {status: initStatus, ok: initStatus < 300, headers: {get: k => k.toLowerCase() === 'location' ? location : null}, json: async () => ({error: {errors: [{reason: initStatus === 403 ? 'quotaExceeded' : 'x'}]}})} }
  const ctx = {google, fetch, XMLHttpRequest: XHR, TextEncoder, setImmediate, console, S: {status: {features: {google_client_id: '1-a.apps.googleusercontent.com'}}, user: {id: 7}, w: {}}, render() {}, feedback() {}, localStorage: {getItem: () => null, setItem() {}}, document: {getElementById: () => null, querySelector: () => null}, window: {addEventListener() {}}}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  const run = c => vm.runInContext(c, ctx)
  const file = {name: '대키미_춤.mp4', size: 10, type: 'video/mp4'}
  ctx.testFile = file
  run('upSync(); UP.file = testFile; UP.title = "대키미 춤"; UP.desc = "설명"; UP.kids = "no"; UP.agree = true; UP.meta = {width: 1080, height: 1920, seconds: 20}')
  return {log, run, file}
}

const tests = {
  async one_click_signs_in_then_uploads_without_a_second_click() {
    const w = world(); await w.run('upClick()')
    assert.strictEqual(w.log.popups, 1)
    assert.strictEqual(w.log.config.scope, 'https://www.googleapis.com/auth/youtube.upload')
    const [init] = w.log.fetches
    assert.ok(init.url.startsWith('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'))
    assert.strictEqual(init.headers.Authorization, 'Bearer TOKEN')
    assert.strictEqual(init.headers['X-Upload-Content-Length'], '10')
    assert.strictEqual(init.headers['X-Upload-Content-Type'], 'video/mp4')
    const body = JSON.parse(init.body)
    assert.deepStrictEqual([body.snippet.title, body.snippet.description, body.status.privacyStatus, body.status.selfDeclaredMadeForKids, body.status.containsSyntheticMedia], ['대키미 춤', '설명', 'private', false, false])
    assert.strictEqual(w.log.puts.length, 1); assert.strictEqual(w.log.puts[0].body, w.file)
    assert.deepStrictEqual(w.run('[UP.result.id, UP.result.privacy, UP.busy, UP.error]').join('|'), 'abc123def45|private|false|')
  },
  async a_second_upload_reuses_the_sign_in() {
    const w = world(); await w.run('upClick()'); w.run('UP.result = null'); await w.run('upClick()')
    assert.strictEqual(w.log.popups, 1); assert.strictEqual(w.log.puts.length, 2)
  },
  async the_same_video_is_not_sent_twice_by_accident() {
    const w = world(); await Promise.all([w.run('upClick()'), w.run('upClick()')]); await w.run('upClick()')
    assert.strictEqual(w.log.puts.length, 1)
  },
  async nothing_is_sent_until_required_choices_are_made() {
    for (const change of ['UP.file = null', 'UP.title = "  "', 'UP.title = "가".repeat(101)', 'UP.title = "<춤>"', 'UP.desc = "가".repeat(1700)', 'UP.kids = ""', 'UP.agree = false', 'UP.file = {name: "a.png", size: 3, type: "image/png"}', 'UP.privacy = ""']) {
      const w = world(); w.run(change); await w.run('upClick()')
      assert.strictEqual(w.log.popups + w.log.fetches.length, 0, change); assert.ok(w.run('UP.error'), change)
    }
  },
  async only_shorts_shaped_videos_are_sent() {
    for (const meta of ['{width: 1920, height: 1080, seconds: 20}', '{width: 1080, height: 1920, seconds: 180.5}', '{width: 0, height: 0, seconds: 20}', '{width: 1080, height: 1920, seconds: Infinity}', '{failed: true}', 'null']) {
      const w = world(); w.run('UP.meta = ' + meta); await w.run('upClick()')
      assert.strictEqual(w.log.popups + w.log.fetches.length, 0, meta); assert.ok(w.run('UP.error'), meta)
    }
    for (const meta of ['{width: 1080, height: 1080, seconds: 180}', '{width: 720, height: 1280, seconds: 3}']) {
      const w = world(); w.run('UP.meta = ' + meta); await w.run('upClick()')
      assert.strictEqual(w.log.puts.length, 1, meta)
    }
  },
  async closing_or_blocking_the_google_window_sends_nothing() {
    for (const opts of [{popupError: 'popup_closed'}, {popupError: 'popup_failed_to_open'}, {token: {error: 'access_denied'}}, {granted: false}]) {
      const w = world(opts); await w.run('upClick()')
      assert.strictEqual(w.log.fetches.length, 0); assert.ok(w.run('UP.error')); assert.strictEqual(w.run('UP.busy'), false)
    }
  },
  async youtube_errors_are_explained_and_retry_is_possible() {
    const quota = world({initStatus: 403}); await quota.run('upClick()')
    assert.ok(quota.run('UP.error').includes('한도')); assert.strictEqual(quota.log.puts.length, 0); assert.strictEqual(quota.run('UP.busy'), false)
    const expired = world({initStatus: 401}); await expired.run('upClick()'); await expired.run('upClick()')
    assert.strictEqual(expired.log.popups, 2)
    const broken = world({putStatus: 500, putBody: {}}); await broken.run('upClick()')
    assert.ok(broken.run('UP.error').includes('Studio'))   // 올라갔을 수도 있으니 확인하고 다시 누르게 한다
  },
  async the_upload_address_must_be_googles() {
    const w = world({location: 'https://evil.example/x'}); await w.run('upClick()')
    assert.strictEqual(w.log.puts.length, 0); assert.ok(w.run('UP.error'))
  },
  async disconnect_and_user_change_forget_the_sign_in() {
    const w = world(); await w.run('upClick()'); w.run('upDisconnect()')
    assert.deepStrictEqual(w.log.revoked, ['TOKEN']); assert.strictEqual(w.run('upToken()'), null)
    const x = world(); await x.run('upClick()'); x.run('S.user = {id: 8}; upSync()')
    assert.strictEqual(x.run('upToken()'), null); assert.strictEqual(x.run('UP.file'), null)
  },
}

;(async () => {
  let failed = 0
  for (const [name, test] of Object.entries(tests)) {
    try { await test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n')[0]) }
  }
  process.exit(failed ? 1 : 0)
})()
