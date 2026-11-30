// upload_v06.js(와 app_v06.js 의 게시 권한 단추)의 동작 시험. 서버·SNS 는 가짜다. (tests/test_upload_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../upload_v06.js', 'utf8')
const app = fs.readFileSync(__dirname + '/../app_v06.js', 'utf8')
const MB = 1024 * 1024

// 화면 흉내: el() 이 만드는 나무만 있으면 된다
function el(tag, attrs = {}, ...children) {
  const n = {tag, attrs, children: [], isConnected: false, disabled: !!attrs.disabled, value: attrs.value || '', checked: false,
    append(...more) { this.children.push(...more.flat(Infinity).filter(c => c != null && c !== false)) },
    replaceChildren(...more) { this.children = []; this.append(...more) }}
  n.append(...children)
  return n
}
const button = (text, fn, kind, attrs = {}) => el('button', {onclick: fn, class: kind, ...attrs}, text)
const p = (text, cls = '') => el('p', {class: cls}, text)
const textOf = n => typeof n !== 'object' ? String(n) : n.children.map(textOf).join(' ')
const all = (n, test, out = []) => { if (n && typeof n === 'object') { if (test(n)) out.push(n); n.children.forEach(c => all(c, test, out)) } return out }
const flush = async () => { for (let i = 0; i < 30; i++) await new Promise(setImmediate) }
const fail = (message, status) => Object.assign(new Error(message), status ? {status} : {})

function status({enabled = true, canPost = true, owner = false, youtube = {}, instagram = {}} = {}) {
  const account = (id, name, more) => ({configured: true, connected: true, name, account_id: id, needs_reconnect: false, ...more})
  return {enabled, can_post: canPost, is_owner: owner, accounts: {youtube: account('UC-1', '대사투 공식 채널', youtube), instagram: account('IG-1', 'daesatu_fest', instagram)}}
}
const job = (id, state, more = {}) => ({id, provider: 'youtube', kind: 'video', state, link: '', note: '', created_at: 1000, updated_at: 1000, ...more})

function file(name, size, type) { return {name, size, type, slice(a, b) { return {name, from: a, to: Math.min(b, size)} }} }
const video = (size = 10, name = '대키미_춤.mp4') => file(name, size, 'video/mp4')
const image = i => file('card' + i + '.png', 100 + i, 'image/png')

async function world(opts = {}) {
  const log = {api: [], chunks: [], revoked: [], timers: [], feedback: [], opened: [], confirms: [], listeners: {}}
  const server = {status: status(opts), jobs: [], files: new Map(), made: 0, publish: null, chunk: null, finish: null, connect: null, uuid: 0}
  const dialog = el('dialog'); dialog.open = false
  dialog.showModal = () => { dialog.open = true }; dialog.close = () => { dialog.open = false }
  let root = null
  const api = async (path, body) => {
    log.api.push({path, body: body && JSON.parse(JSON.stringify(body))})
    if (server.override) { const answer = server.override(path, body); if (answer !== undefined) return answer }
    if (path === '/api/sns/status') return JSON.parse(JSON.stringify(server.status))
    if (path === '/api/sns/jobs') return {jobs: server.jobs.map(j => ({...j}))}
    if (path === '/api/sns/files') { const id = String(++server.made).padStart(32, '0'); server.files.set(id, {size: body.size, kind: body.kind}); return {id, chunk: 3 * MB} }
    if (path === '/api/sns/publish') {
      if (server.publish) return server.publish(body)
      const made = job(body.request_id, 'uploading', {provider: body.provider, kind: body.kind}); server.jobs.unshift(made); return {job: {...made}}
    }
    if (path === '/api/sns/connect/start') return server.connect ? server.connect() : {url: 'https://accounts.google.com/o/oauth2/v2/auth?x=1', state: 'STATE-1'}
    if (path === '/api/sns/connect/finish') return server.finish ? server.finish() : server.status
    if (path === '/api/sns/disconnect') return status({owner: true, youtube: {connected: false, name: '', account_id: ''}})
    const one = path.match(/^\/api\/sns\/jobs\/([^/]+)(\/resolve)?$/)
    if (one) {
      const found = server.jobs.find(j => j.id === one[1])
      if (!found) throw fail('게시 작업을 찾을 수 없어요.', 404)
      if (one[2]) Object.assign(found, {state: 'failed', note: '담당자가 올라가지 않았음을 확인했어요.'})
      return {job: {...found}}
    }
    throw fail('요청한 기능을 찾을 수 없습니다.', 404)
  }
  const fetch = async (url, o) => {
    const [, id, offset] = url.match(/^\/api\/sns\/files\/([0-9a-f]{32})\?offset=(\d+)$/)
    log.chunks.push({id, offset: Number(offset), from: o.body.from, to: o.body.to, name: o.body.name, headers: o.headers, method: o.method})
    const answer = server.chunk && server.chunk(id, Number(offset))
    if (answer === 'network') throw new TypeError('Failed to fetch')
    if (answer) return {ok: false, status: answer[0], json: async () => ({error: answer[1]})}
    const record = server.files.get(id)
    if (!record) return {ok: false, status: 404, json: async () => ({error: '파일을 찾을 수 없어요. 파일을 다시 올려 주세요.'})}
    return {ok: true, status: 200, json: async () => ({received: o.body.to, ready: o.body.to === record.size})}
  }
  const popup = () => ({opener: 'app', closed: false, location: {replace(url) { log.opened.push({url, opener: this.owner.opener}) }}, close() { this.closed = true }})
  const ctx = {api, fetch, el, button, p, TextEncoder, console, AbortController,
    heading: (title, desc, actions = []) => el('div', {}, el('h1', {}, title), p(desc), actions),
    outsideLink: (label, url) => el('a', {href: url}, label),
    feedback: (text, bad) => log.feedback.push({text, bad}),
    S: {user: {id: 7}, csrf: 'CSRF-1', page: 'upload', w: {}},
    $: s => s === '#guide' ? dialog : null,
    confirm: text => { log.confirms.push(text); return opts.confirm !== false },
    crypto: {randomUUID: () => '00000000-0000-4000-8000-' + String(++server.uuid).padStart(12, '0')},
    URL: {createObjectURL: f => 'blob:' + f.name, revokeObjectURL: u => log.revoked.push(u)},
    setTimeout: (fn, ms) => { log.timers.push({fn, ms}); return log.timers.length }, clearTimeout: id => { if (log.timers[id - 1]) log.timers[id - 1].cleared = true },
    localStorage: {getItem: () => null, setItem() {}},
    document: {getElementById: id => root && all(root, n => n.attrs.id === id)[0] || null},
    window: {addEventListener: (name, fn) => { log.listeners[name] = fn }, open: () => { if (opts.blocked) return null; const w = popup(); w.location.owner = w; log.popup = w; return w }}}
  ctx.render = () => {
    const next = ctx.S.page === 'upload' ? vm.runInContext('uploadView()', ctx) : null
    if (root) root.isConnected = false
    root = next
    if (root) root.isConnected = true
  }
  vm.createContext(ctx); vm.runInContext(code, ctx)
  const run = c => vm.runInContext(c, ctx)
  const w = {log, server, ctx, run, dialog,
    screen: () => textOf(root),
    nodes: test => all(root, test),
    go: key => root && all(root, n => n.attrs.id === 'up-go-' + key)[0],
    buttons: (label, within) => all(within || root, n => n.tag === 'button' && textOf(n) === label),
    async click(label, within) { const [b] = w.buttons(label, within); assert.ok(b, '단추 없음: ' + label); assert.ok(!b.disabled, '꺼진 단추: ' + label); await b.attrs.onclick(); await flush() },
    leave() { ctx.S.page = 'home'; ctx.render() },
    async enter() { ctx.S.page = 'upload'; ctx.render(); await flush() },
    pick(key, files) { ctx.picked = files; run('upPick("' + key + '", picked)') },
    async upload(key) { await run('upClick("' + key + '")'); await flush() },
    async publish(key) { await w.upload(key); assert.ok(dialog.open, '확인 창이 열리지 않음: ' + run('UP.cards["' + key + '"].error + " / " + upReason("' + key + '")')); await w.click('게시하기', dialog) },
    async tick() { const due = log.timers.filter(t => !t.cleared && !t.ran && t.ms === 3000); due.forEach(t => { t.ran = true; t.fn() }); await flush(); return due.length },
    posts: () => log.api.filter(c => c.body !== undefined && c.path.startsWith('/api/sns/')),
    published: () => log.api.filter(c => c.path === '/api/sns/publish')}
  await w.enter()
  return w
}

function readyYoutube(w, size) {
  w.pick('ytvideo', [video(size)])
  w.run('Object.assign(UP.cards.ytvideo, {title: " 대키미 춤 ", desc: "설명", privacy: "private", kids: "no"}); UP.agree = true')
}

const tests = {
  async opening_the_screen_looks_up_status_and_jobs() {
    const w = await world()
    assert.deepStrictEqual(w.log.api.map(c => c.path).sort(), ['/api/sns/jobs', '/api/sns/status'])
    w.ctx.render(); await flush()
    assert.strictEqual(w.log.api.length, 2, '같은 화면을 다시 그릴 때는 다시 묻지 않는다')
    w.leave(); await w.enter()
    assert.strictEqual(w.log.api.filter(c => c.path === '/api/sns/jobs').length, 2)
    assert.ok(w.screen().includes('대사투 공식 채널') && w.screen().includes('daesatu_fest'))
    for (const name of ['유튜브 영상', '인스타그램 릴스', '인스타그램 캐러셀', '계정 연결', '최근 작업']) assert.ok(w.screen().includes(name), name)
  },
  async a_job_in_progress_is_polled_until_it_ends() {
    const w = await world(); w.leave(); w.server.jobs = [job('J'.repeat(36), 'processing')]; await w.enter()
    assert.ok(w.screen().includes('SNS 가 처리 중'))
    assert.strictEqual(await w.tick(), 1)
    w.server.jobs[0].state = 'publishing'; await w.tick(); assert.ok(w.screen().includes('게시 중'))
    Object.assign(w.server.jobs[0], {state: 'done', link: 'https://youtu.be/abc123'}); await w.tick()
    assert.ok(w.screen().includes('게시했어요'))
    assert.deepStrictEqual(w.nodes(n => n.tag === 'a' && n.attrs.href === 'https://youtu.be/abc123').length > 0, true)
    assert.strictEqual(await w.tick(), 0, '끝난 작업은 더 묻지 않는다')
  },
  async polling_stops_when_the_screen_is_left() {
    const w = await world(); w.leave(); w.server.jobs = [job('J'.repeat(36), 'processing')]; await w.enter()
    w.leave(); const before = w.log.api.length; await w.tick(); await w.tick()
    assert.strictEqual(w.log.api.length, before)
    await w.enter(); assert.strictEqual(await w.tick(), 1, '다시 열면 이어서 묻는다')
  },
  async nothing_is_sent_until_confirmed() {
    const w = await world(); readyYoutube(w)
    await w.upload('ytvideo')
    assert.ok(w.dialog.open)
    const text = textOf(w.dialog)
    for (const part of ['대사투 공식 채널 계정에 게시합니다', '유튜브', '영상', '비공개']) assert.ok(text.includes(part), part)
    assert.strictEqual(w.posts().length + w.log.chunks.length, 0)
    await w.click('취소', w.dialog)
    assert.ok(!w.dialog.open)
    assert.strictEqual(w.posts().length + w.log.chunks.length, 0)
    await w.publish('ytvideo')
    assert.deepStrictEqual(w.posts().map(c => c.path), ['/api/sns/files', '/api/sns/publish'])
    const body = w.published()[0].body
    assert.deepStrictEqual(body, {request_id: '00000000-0000-4000-8000-000000000001', confirmed: true, provider: 'youtube', kind: 'video', account_id: 'UC-1',
      file_ids: ['1'.padStart(32, '0')], title: '대키미 춤', description: '설명', privacy: 'private', kids: false, ai: true})
  },
  async the_account_shown_in_the_confirmation_is_the_one_sent() {
    const w = await world(); readyYoutube(w); await w.upload('ytvideo')
    w.run('UP.status.accounts.youtube.account_id = "UC-2"')   // 확인 창을 띄운 사이 연결 계정이 바뀜
    w.server.publish = () => { throw fail('연결 계정이 바뀌었어요. 화면을 새로고침해 계정을 확인해 주세요.', 409) }
    await w.click('게시하기', w.dialog)
    assert.strictEqual(w.published()[0].body.account_id, 'UC-1')
    assert.ok(w.screen().includes('연결 계정이 바뀌었어요'))
    assert.strictEqual(w.log.api.filter(c => c.path === '/api/sns/status').length, 2, '계정 이름을 다시 읽는다')
  },
  async required_choices_have_no_default() {
    const w = await world()
    assert.deepStrictEqual(w.run('[UP.cards.ytvideo.privacy, UP.cards.ytvideo.kids, UP.cards.ytvideo.ai, UP.cards.reel.ai, UP.cards.carousel.ai].join("|")'), '||true|true|true')
    assert.strictEqual(w.nodes(n => n.attrs.type === 'radio' && n.checked).length, 0)
    assert.strictEqual(w.nodes(n => n.attrs.type === 'checkbox' && n.checked).length, 3, 'AI 표시 세 개만 켜짐')
    assert.ok(w.screen().includes('영상·음원·글꼴·인물을 쓸 권리가 있는지 확인하세요.'))
    const links = w.nodes(n => n.tag === 'a').map(n => n.attrs.href)
    assert.ok(links.includes('https://www.youtube.com/t/terms') && links.includes('http://www.google.com/policies/privacy'))
  },
  async the_same_limits_as_the_server_stop_the_upload() {
    const w = await world()
    const bad = ['UP.cards.ytvideo.items = []', 'UP.cards.ytvideo.title = "  "', 'UP.cards.ytvideo.title = "가".repeat(101)', 'UP.cards.ytvideo.title = "<춤>"',
      'UP.cards.ytvideo.desc = "가".repeat(1667)', 'UP.cards.ytvideo.desc = "a>b"', 'UP.cards.ytvideo.privacy = ""', 'UP.cards.ytvideo.kids = ""', 'UP.agree = false',
      'UP.cards.ytvideo.items[0].file = {name: "a.mov", size: 3, type: "video/quicktime"}', 'UP.cards.ytvideo.items[0].file = {name: "a.mp4", size: 100 * 1048576 + 1, type: "video/mp4"}',
      'UP.cards.ytvideo.items[0].file = {name: "a.mp4", size: 0, type: "video/mp4"}']
    for (const change of bad) {
      readyYoutube(w); w.run(change); await w.upload('ytvideo')
      assert.ok(!w.dialog.open && w.run('UP.cards.ytvideo.error'), change)
    }
    readyYoutube(w, 100 * MB); w.run('UP.cards.ytvideo.title = "😀".repeat(100); UP.cards.ytvideo.desc = "가".repeat(1666)'); await w.upload('ytvideo')
    assert.ok(w.dialog.open, '서버처럼 글자(코드 포인트) 수로 센다: ' + w.run('UP.cards.ytvideo.error'))
    w.dialog.close()
    for (const [caption, ok] of [['가'.repeat(2201), false], ['😀'.repeat(2200), true], ['#태그 '.repeat(31), false], ['#태그 '.repeat(30), true], ['@a '.repeat(21), false], ['@a '.repeat(20) + '# @ <3', true]]) {
      w.pick('reel', [video()]); w.ctx.text = caption; w.run('UP.cards.reel.caption = text'); w.dialog.open = false; await w.upload('reel')
      assert.strictEqual(w.dialog.open, ok, caption.slice(0, 20) + ' ' + caption.length)
    }
    assert.strictEqual(w.posts().length, 0)
  },
  async carousel_order_is_what_user_arranged() {
    const w = await world(); w.pick('carousel', [image(1), image(2)]); w.pick('carousel', [image(3), image(4)])
    w.run('upMove("carousel", 2, -1)'); w.run('upMove("carousel", 0, 1)'); w.run('upRemove("carousel", 3)'); w.run('upMove("carousel", 0, -1)')
    assert.deepStrictEqual(w.log.revoked, ['blob:card4.png'])
    const text = w.screen()
    assert.ok(text.indexOf('1. card3.png') >= 0 && text.indexOf('1. card3.png') < text.indexOf('2. card1.png') && text.indexOf('2. card1.png') < text.indexOf('3. card2.png'), text)
    w.run('UP.cards.carousel.caption = "축제 안내"')
    await w.publish('carousel')
    assert.deepStrictEqual(w.log.chunks.map(c => c.name), ['card3.png', 'card1.png', 'card2.png'])
    assert.deepStrictEqual(w.published()[0].body, {request_id: '00000000-0000-4000-8000-000000000001', confirmed: true, provider: 'instagram', kind: 'carousel', account_id: 'IG-1',
      file_ids: [1, 2, 3].map(n => String(n).padStart(32, '0')), caption: '축제 안내', ai: true})
  },
  async one_or_eleven_carousel_images_are_blocked() {
    for (const count of [0, 1, 11]) {
      const w = await world(); w.pick('carousel', Array.from({length: count}, (_, i) => image(i))); await w.upload('carousel')
      assert.ok(!w.dialog.open && w.run('UP.cards.carousel.error').includes('2장부터 10장'), String(count))
      assert.strictEqual(w.posts().length, 0)
    }
    for (const count of [2, 10]) { const w = await world(); w.pick('carousel', Array.from({length: count}, (_, i) => image(i))); await w.upload('carousel'); assert.ok(w.dialog.open, String(count)) }
    for (const change of ['UP.cards.carousel.items[1].file = {name: "a.gif", size: 3, type: "image/gif"}', 'UP.cards.carousel.items[1].file = {name: "a.png", size: 8 * 1048576 + 1, type: "image/png"}',
      'Object.assign(UP.cards.carousel.items[1], {width: 1080, height: 1080})', 'Object.assign(UP.cards.carousel.items[1], {width: 4000, height: 5000})']) {
      const w = await world(); w.pick('carousel', [image(1), image(2)]); w.run(change); await w.upload('carousel')
      assert.ok(!w.dialog.open && w.run('UP.cards.carousel.error').includes('2번'), change)
    }
    const w = await world(); w.pick('carousel', [image(1), image(2)])
    w.nodes(n => n.tag === 'img')[0].attrs.onload({target: {naturalWidth: 1200, naturalHeight: 1200}})
    await w.upload('carousel'); assert.ok(w.run('UP.cards.carousel.error').includes('4:5'), '미리보기에서 읽은 크기로 확인한다')
  },
  async chunks_cover_the_file_in_order() {
    const w = await world(); readyYoutube(w, 7 * MB); await w.publish('ytvideo')
    assert.deepStrictEqual(w.log.chunks.map(c => [c.offset, c.from, c.to]), [[0, 0, 3145728], [3145728, 3145728, 6291456], [6291456, 6291456, 7 * MB]])
    for (const c of w.log.chunks) assert.deepStrictEqual([c.method, c.headers['X-CSRF-Token'], c.headers['Content-Type']], ['POST', 'CSRF-1', 'application/octet-stream'])
    assert.deepStrictEqual(w.posts()[0].body, {kind: 'video', size: 7 * MB})
    assert.strictEqual(w.published().length, 1)
  },
  async leaving_during_the_transfer_warns() {
    const w = await world(); readyYoutube(w); let warned
    w.server.chunk = () => { const e = {preventDefault() { warned = true }}; w.log.listeners.beforeunload(e) }
    await w.publish('ytvideo'); assert.ok(warned)
    warned = false; w.log.listeners.beforeunload({preventDefault() { warned = true }}); assert.ok(!warned, '서버가 맡은 뒤에는 닫아도 된다')
  },
  async a_broken_transfer_resumes_the_same_file() {
    const w = await world(); readyYoutube(w, 7 * MB)
    w.server.chunk = (id, offset) => offset === 3 * MB ? 'network' : null
    await w.publish('ytvideo')
    assert.strictEqual(w.published().length, 0); assert.ok(w.run('UP.cards.ytvideo.error')); assert.strictEqual(w.run('UP.busy'), '')
    w.server.chunk = null; w.log.chunks.length = 0; await w.publish('ytvideo')
    assert.deepStrictEqual(w.log.chunks.map(c => c.offset), [3 * MB, 6 * MB])
    assert.strictEqual(w.server.made, 1); assert.strictEqual(w.published().length, 1)
  },
  async a_rejected_file_is_uploaded_afresh_next_time() {
    const w = await world(); readyYoutube(w)
    w.server.chunk = () => [400, 'MP4 영상 파일만 올릴 수 있어요.']; await w.publish('ytvideo')
    assert.ok(w.screen().includes('MP4 영상 파일만')); w.server.chunk = null; await w.publish('ytvideo')
    assert.strictEqual(w.server.made, 2); assert.strictEqual(w.published().length, 1)
  },
  async double_click_publishes_once() {
    const w = await world(); readyYoutube(w)
    await Promise.all([w.upload('ytvideo'), w.upload('ytvideo')])
    const [go] = w.buttons('게시하기', w.dialog)
    const both = [go.attrs.onclick(), go.attrs.onclick()]
    await w.run('upClick("ytvideo")'); await Promise.all(both); await flush()
    assert.strictEqual(w.published().length, 1); assert.strictEqual(w.server.made, 1)
    await w.upload('ytvideo'); assert.ok(!w.dialog.open); assert.ok(w.go('ytvideo').disabled, '진행 중')
    w.server.jobs[0].state = 'done'; await w.tick()
    await w.upload('ytvideo'); assert.ok(!w.dialog.open); assert.ok(w.go('ytvideo').disabled); assert.ok(w.screen().includes('이미 게시했어요'))
    readyYoutube(w); w.ctx.render(); assert.ok(!w.go('ytvideo').disabled, '파일을 새로 고르면 다시 올릴 수 있다')
  },
  async retry_reuses_request_id() {
    const w = await world(); readyYoutube(w)
    w.server.publish = () => { throw fail('진행 중인 게시가 있어요. 끝난 뒤에 다시 올려 주세요.', 429) }
    await w.publish('ytvideo'); w.run('UP.cards.ytvideo.title = "고친 제목"'); w.log.chunks.length = 0; await w.publish('ytvideo')
    const ids = w.published().map(c => c.body.request_id)
    assert.strictEqual(ids[0], ids[1])
    assert.deepStrictEqual(w.published().map(c => c.body.file_ids[0]), [w.published()[0].body.file_ids[0], w.published()[0].body.file_ids[0]], '거절된 게시의 파일을 다시 쓴다')
    assert.strictEqual(w.server.made, 1)
    assert.strictEqual(w.log.chunks.length, 1, '남아 있는지 마지막 조각만 다시 보내 확인')
    // 파일이 바뀌면 새 번호
    w.pick('ytvideo', [video(11, 'other.mp4')]); await w.publish('ytvideo')
    assert.notStrictEqual(w.published()[2].body.request_id, ids[0])
    // 계정이 바뀌면 새 번호
    w.run('UP.status.accounts.youtube.account_id = "UC-9"'); await w.publish('ytvideo')
    assert.notStrictEqual(w.published()[3].body.request_id, w.published()[2].body.request_id)
  },
  async files_gone_from_the_server_are_uploaded_again() {
    const w = await world(); w.pick('carousel', [image(1), image(2)])
    w.server.publish = () => { throw fail('인스타그램 업로드는 공개 주소가 있는 서버에서만 할 수 있어요.', 503) }
    await w.publish('carousel'); w.server.files.clear(); w.server.publish = null   // 만료·재시작으로 사라짐
    await w.publish('carousel')
    assert.strictEqual(w.server.made, 4); assert.deepStrictEqual(w.published()[1].body.file_ids, [3, 4].map(n => String(n).padStart(32, '0')))
    assert.strictEqual(w.published()[0].body.request_id, w.published()[1].body.request_id)
    const x = await world(); readyYoutube(x); let once = true
    x.server.publish = () => { if (once) { once = false; throw fail('파일을 찾을 수 없어요. 파일을 다시 올려 주세요.', 404) } return {job: job(x.published()[0].body.request_id, 'uploading')} }
    await x.publish('ytvideo'); await x.publish('ytvideo'); assert.strictEqual(x.server.made, 2)
  },
  async a_failed_job_gets_a_new_request_id_and_new_files() {
    const w = await world(); readyYoutube(w); await w.publish('ytvideo')
    Object.assign(w.server.jobs[0], {state: 'failed', note: '유튜브 업로드 한도를 넘었어요.'}); await w.tick()
    assert.ok(w.screen().includes('유튜브 업로드 한도를 넘었어요.') && !w.go('ytvideo').disabled)
    await w.publish('ytvideo')
    const [a, b] = w.published().map(c => c.body)
    assert.notStrictEqual(a.request_id, b.request_id, '같은 번호면 서버는 실패한 작업을 그대로 돌려준다')
    assert.notStrictEqual(a.file_ids[0], b.file_ids[0])
  },
  async a_lost_publish_answer_is_looked_up_before_anything_is_resent() {
    const w = await world(); readyYoutube(w)
    w.server.publish = body => { w.server.jobs.unshift(job(body.request_id, 'uploading')); throw fail('응답이 너무 오래 걸려 멈췄습니다.') }
    await w.publish('ytvideo')
    assert.strictEqual(w.published().length, 1); assert.ok(w.screen().includes('올리는 중')); assert.ok(w.go('ytvideo').disabled)
    // 조회까지 실패하면, 다음에 누를 때 먼저 조회하고 있으면 아무것도 보내지 않는다
    const x = await world(); readyYoutube(x); let offline = false
    x.server.publish = body => { x.server.jobs.unshift(job(body.request_id, 'publishing')); offline = true; throw new TypeError('Failed to fetch') }
    x.server.override = path => { if (offline && path !== '/api/sns/publish') throw new TypeError('Failed to fetch') }
    await x.publish('ytvideo')
    assert.ok(x.run('UP.cards.ytvideo.error').includes('확인하지 못했어요'))
    offline = false; x.server.override = null; const sent = x.posts().length, chunks = x.log.chunks.length
    x.run('UP.jobs = []; UP.cards.ytvideo.job = null'); await x.publish('ytvideo')
    assert.strictEqual(x.posts().length, sent); assert.strictEqual(x.log.chunks.length, chunks); assert.ok(x.screen().includes('게시 중'))
  },
  async unknown_offers_manual_check_not_resend() {
    const w = await world(); readyYoutube(w); await w.publish('ytvideo')
    w.server.jobs[0].state = 'unknown'; await w.tick()
    assert.ok(w.screen().includes('게시됐는지 확인하지 못했어요. 계정에서 먼저 확인해 주세요.'))
    assert.ok(w.go('ytvideo').disabled)
    const sent = w.posts().length; await w.upload('ytvideo'); assert.ok(!w.dialog.open); assert.strictEqual(w.posts().length, sent)
    await w.tick(); assert.strictEqual(w.posts().length, sent, '자동으로 다시 보내지 않는다')
    const [check] = w.buttons('올라가지 않은 것을 확인했어요')
    await Promise.all([check.attrs.onclick(), check.attrs.onclick()]); await flush()
    assert.deepStrictEqual(w.posts().slice(sent), [{path: '/api/sns/jobs/' + w.server.jobs[0].id + '/resolve', body: {not_posted: true}}])
    assert.ok(!w.go('ytvideo').disabled)
    assert.strictEqual(w.buttons('올라가지 않은 것을 확인했어요').length, 0)
  },
  async non_poster_sees_disabled_buttons() {
    for (const [opts, reason] of [[{canPost: false}, '게시 권한이 필요해요'], [{enabled: false, canPost: false}, '아직 준비되지 않았어요'],
      [{youtube: {connected: false, name: '', account_id: ''}, instagram: {connected: false, name: '', account_id: ''}}, '연결된 계정이 없어요'],
      [{youtube: {needs_reconnect: true}, instagram: {needs_reconnect: true}}, '다시 연결'],
      [{youtube: {connected: false, configured: false}, instagram: {connected: false, configured: false}}, '앱 설정이 아직 없어요']]) {
      const w = await world(opts)
      for (const key of ['ytvideo', 'reel', 'carousel']) assert.ok(w.go(key).disabled, reason + ' ' + key)
      assert.ok(w.screen().includes(reason), reason)
      assert.strictEqual(w.buttons('계정 연결').length + w.buttons('연결 해제').length, 0)
      readyYoutube(w); await w.upload('ytvideo'); assert.ok(!w.dialog.open); assert.strictEqual(w.posts().length, 0)
    }
    const ok = await world()
    for (const key of ['ytvideo', 'reel', 'carousel']) assert.ok(!ok.go(key).disabled)
  },
  async a_server_without_sns_shows_a_disabled_screen() {
    const w = await world(); w.leave(); w.run('upForget()'); w.server.override = () => { throw fail('요청한 기능을 찾을 수 없습니다.', 404) }; await w.enter()
    assert.ok(w.go('ytvideo').disabled && w.screen().includes('상태를 확인하지 못했어요'))
    w.server.override = null; await w.click('새로고침'); assert.ok(!w.go('ytvideo').disabled)
  },
  async connect_buttons_are_for_the_owner_only() {
    const member = await world()
    for (const label of ['계정 연결', '연결 확인', '연결 해제']) assert.strictEqual(member.buttons(label).length, 0, label)
    const w = await world({owner: true, youtube: {connected: false, name: '', account_id: ''}})
    assert.strictEqual(w.buttons('계정 연결').length, 2); assert.strictEqual(w.buttons('연결 확인').length, 0); assert.strictEqual(w.buttons('연결 해제').length, 1)
    await w.click('계정 연결', w.nodes(n => n.attrs.id === 'up-account-youtube')[0])
    assert.deepStrictEqual(w.log.opened, [{url: 'https://accounts.google.com/o/oauth2/v2/auth?x=1', opener: null}])
    assert.deepStrictEqual(w.posts().at(-1), {path: '/api/sns/connect/start', body: {provider: 'youtube'}})
    assert.ok(!w.screen().includes('STATE-1'))
    w.server.finish = () => ({pending: true}); await w.click('연결 확인'); assert.strictEqual(w.buttons('연결 확인').length, 1)
    w.server.finish = () => status({owner: true}); await w.click('연결 확인')
    assert.deepStrictEqual(w.posts().at(-1), {path: '/api/sns/connect/finish', body: {state: 'STATE-1'}})
    assert.strictEqual(w.buttons('연결 확인').length, 0); assert.ok(w.screen().includes('대사투 공식 채널'))
    await w.click('연결 해제', w.nodes(n => n.attrs.id === 'up-account-youtube')[0])
    assert.strictEqual(w.log.confirms.length, 1); assert.deepStrictEqual(w.posts().at(-1), {path: '/api/sns/disconnect', body: {provider: 'youtube'}})
    const off = await world({owner: true, enabled: false, canPost: false})
    assert.ok(off.buttons('계정 연결').every(b => b.disabled))
  },
  async connect_never_opens_a_strange_address_and_survives_a_blocked_window() {
    const w = await world({owner: true})
    for (const url of ['http://accounts.google.com/o/oauth2/v2/auth', 'https://evil.example/o/oauth2/', 'javascript:alert(1)']) {
      w.server.connect = () => ({url, state: 'S'}); await w.click('계정 연결', w.nodes(n => n.attrs.id === 'up-account-youtube')[0])
      assert.strictEqual(w.log.opened.length, 0, url); assert.ok(w.log.popup.closed); assert.strictEqual(w.buttons('연결 확인').length, 0)
    }
    const x = await world({owner: true, blocked: true}); await x.click('계정 연결', x.nodes(n => n.attrs.id === 'up-account-youtube')[0])
    assert.strictEqual(x.posts().length, 0); assert.ok(x.screen().includes('팝업'))
    const no = await world({owner: true, confirm: false}); await no.click('연결 해제', no.nodes(n => n.attrs.id === 'up-account-youtube')[0])
    assert.strictEqual(no.posts().length, 0)
  },
  async server_text_stays_text_and_only_sns_links_are_links() {
    const w = await world(); w.leave()
    w.server.jobs = ['javascript:alert(1)', 'https://evil.example/x', 'https://youtu.be.evil.example/x', 'http://youtu.be/x', 'https://www.instagram.com/p/ok/']
      .map((link, i) => job(String(i).repeat(36), 'done', {link, note: '<img src=x onerror=alert(1)>'}))
    await w.enter()
    assert.deepStrictEqual(w.nodes(n => n.tag === 'a' && textOf(n) === '게시물 보기').map(n => n.attrs.href), ['https://www.instagram.com/p/ok/'])
    assert.ok(w.screen().includes('<img src=x'))
    assert.ok(!/innerHTML|insertAdjacentHTML|console\./.test(code))
  },
  async owner_is_not_blocked_by_other_peoples_jobs_but_a_member_is_by_their_own() {
    for (const owner of [true, false]) {
      const w = await world({owner}); w.leave(); w.server.jobs = [job('J'.repeat(36), 'uploading')]; await w.enter()
      assert.strictEqual(w.go('ytvideo').disabled, !owner)
    }
  },
  async user_change_forgets_files() {
    const w = await world(); readyYoutube(w); w.pick('carousel', [image(1), image(2)])
    w.ctx.S.user = {id: 8}; w.ctx.render(); await flush()
    assert.deepStrictEqual(w.log.revoked.sort(), ['blob:card1.png', 'blob:card2.png', 'blob:대키미_춤.mp4'])
    assert.strictEqual(w.run('UP.cards.ytvideo.items.length + UP.cards.carousel.items.length'), 0)
    assert.strictEqual(w.run('UP.cards.ytvideo.privacy + UP.cards.ytvideo.title'), '')
    const x = await world(); readyYoutube(x, 7 * MB)
    x.server.chunk = (id, offset) => { if (offset === 0) { x.run('upForget()'); x.ctx.S.user = {id: 8}; x.ctx.S.csrf = 'CSRF-2' } }
    await x.publish('ytvideo')
    assert.strictEqual(x.log.chunks.length, 1, '앞사람의 전송은 멈춘다'); assert.strictEqual(x.published().length, 0)
    const y = await world(); readyYoutube(y); await y.upload('ytvideo'); y.run('upForget()'); await y.click('게시하기', y.dialog)
    assert.strictEqual(y.posts().length, 0)
  },
  async poster_button_only_for_approved_non_owners_and_never_when_sns_is_off() {
    const source = app.slice(app.indexOf('function admin(){'), app.indexOf('async function testDomainBox'))
    const users = [{id: 1, role: 'owner', status: 'approved', sns_poster: true}, {id: 2, role: 'user', status: 'approved', sns_poster: false},
      {id: 3, role: 'user', status: 'approved', sns_poster: true}, {id: 4, role: 'user', status: 'pending', sns_poster: false}, {id: 5, role: 'user', status: 'suspended', sns_poster: false}]
      .map(u => ({name: 'n' + u.id, verified: 1, ...u}))
    async function show(snsStatus) {
      const calls = []
      const ctx = {el, button, p, heading: () => el('div'), STATUS: {}, S: {adminTab: 'users'}, render() {}, feedback() {}, viewUser() {}, decision() {},
        api: async (path, body) => { calls.push({path, body}); if (path === '/api/admin/users') return {users}; if (path === '/api/sns/status') return snsStatus(); return {ok: true} }}
      vm.createContext(ctx); vm.runInContext(source, ctx)
      // content 는 화면에 붙어 있다고 친다
      const make = ctx.el; ctx.el = (...a) => Object.assign(make(...a), {isConnected: true})
      const box = vm.runInContext('admin()', ctx); await flush()
      return {box, calls, labels: all(box, n => n.tag === 'button' && textOf(n).startsWith('게시 권한')).map(textOf)}
    }
    const on = await show(() => ({enabled: true}))
    assert.deepStrictEqual(on.labels, ['게시 권한 켜기', '게시 권한 끄기'])
    const buttons = all(on.box, n => n.tag === 'button' && textOf(n).startsWith('게시 권한'))
    const target = {disabled: false}; await Promise.all([buttons[0].attrs.onclick({currentTarget: target}), buttons[0].attrs.onclick({currentTarget: target})]); await flush()
    await buttons[1].attrs.onclick({currentTarget: {disabled: false}}); await flush()
    assert.deepStrictEqual(JSON.parse(JSON.stringify(on.calls.filter(c => c.path === '/api/sns/posters').map(c => c.body))), [{user_id: 2, allowed: true}, {user_id: 3, allowed: false}])
    for (const answer of [() => ({enabled: false}), () => { throw fail('x', 404) }]) {
      const off = await show(answer)
      assert.deepStrictEqual(off.labels, []); assert.ok(textOf(off.box).includes('n2') && textOf(off.box).includes('업무 자료 보기'))
      assert.ok(textOf(off.box).includes('게시 권한 단추'))
    }
    for (const name of ['sns_connect', 'sns_disconnect', 'sns_poster', 'sns_publish_request', 'sns_publish_done', 'sns_publish_failed', 'sns_publish_unknown'])
      assert.ok(app.includes(name + ":'"), name)
  },
}

;(async () => {
  let failed = 0
  for (const [name, test] of Object.entries(tests)) {
    try { await test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n').slice(0, 4).join(' | ')) }
  }
  console.log(Object.keys(tests).length - failed + '/' + Object.keys(tests).length)
  process.exit(failed ? 1 : 0)
})()
