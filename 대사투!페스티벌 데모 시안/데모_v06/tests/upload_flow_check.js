// upload_v06.js(와 app_v06.js 의 게시 권한 단추)의 동작 시험. 서버·SNS 는 가짜다. (tests/test_upload_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../upload_v06.js', 'utf8')
const app = fs.readFileSync(__dirname + '/../app_v06.js', 'utf8')
const marketing = fs.readFileSync(__dirname + '/../marketing_v06.js', 'utf8')
const carousel = fs.readFileSync(__dirname + '/../carousel_v06.js', 'utf8')
const MB = 1024 * 1024

// 화면 흉내: el() 이 만드는 나무만 있으면 된다
function el(tag, attrs = {}, ...children) {
  const n = {tag, attrs, children: [], isConnected: false, disabled: !!attrs.disabled, value: attrs.value || '', checked: false,
    // 진짜 DOM 처럼 append 는 null·false 를 글자('null')로 넣는다. el() 만 빈 값을 건너뛴다.
    append(...more) { this.children.push(...more.flat(Infinity).map(c => typeof c === 'object' && c !== null ? c : String(c))) },
    replaceChildren(...more) { this.children = []; this.append(...more) }}
  n.append(...children.flat(Infinity).filter(c => c != null && c !== false))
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
class FakeFile { constructor(parts, name, {type = ''} = {}) { Object.assign(this, {parts, name, type, size: parts[0].size}) } slice(a, b) { return {name: this.name, from: a, to: Math.min(b, this.size)} } }
const SHORTS = {width: 1080, height: 1920, seconds: 20}
const VIDEO_URL = 'https://cdn.example.net/out/mascot.mp4'
const mascot = (more = {}) => ({id: 'm1', state: 'completed', festival_name: '두류 <사투리> 축제', character: 'both', seconds: 10, at: 1000, video_id: 'abc123def45', video_url: VIDEO_URL, expires_at: null, ...more})

async function world(opts = {}) {
  const log = {api: [], chunks: [], revoked: [], timers: [], feedback: [], opened: [], confirms: [], listeners: {}, probes: [], videoFetches: []}
  const server = {status: status(opts), jobs: [], files: new Map(), made: 0, publish: null, chunk: null, finish: null, connect: null, uuid: 0}
  const dialog = el('dialog'); dialog.open = false
  dialog.showModal = () => { dialog.open = true }; dialog.close = () => { dialog.open = false }
  let root = null
  const api = async (path, body) => {
    log.api.push({path, body: body && JSON.parse(JSON.stringify(body))})
    if (server.override) { const answer = server.override(path, body); if (answer !== undefined) return answer }
    if (path === '/api/sns/status') return JSON.parse(JSON.stringify(server.status))
    if (path === '/api/sns/jobs') return {jobs: server.jobs.map(j => ({...j}))}
    if (path === '/api/sns/posted') return {posts: (server.posted || []).map(x => ({...x})), titles: true}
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
    if (url.startsWith('https://')) {   // 완성한 마스코트 영상(다른 주소)
      log.videoFetches.push({url, ...o})
      const answer = server.video ? await server.video() : {ok: true, blob: {size: 10, type: 'video/mp4'}}
      if (answer === 'refused') throw new TypeError('Failed to fetch')
      return {ok: answer.ok, status: answer.ok ? 200 : 403, blob: async () => answer.blob}
    }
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
  const createElement = tag => {
    if (tag === 'canvas') return {tag: 'canvas', attrs: {}, children: [], setAttribute() {}, toBlob(done) { done({size: 200 + (server.canvases = (server.canvases || 0) + 1), type: 'image/jpeg'}) }}
    assert.strictEqual(tag, 'video')
    const probe = {videoWidth: 0, videoHeight: 0, duration: 0, set src(url) { this.url = url; log.probes.push(this) }}
    return probe
  }
  const ctx = {api, fetch, el, button, p, TextEncoder, console, AbortController, File: FakeFile,
    heading: (title, desc, actions = []) => el('div', {}, el('h1', {}, title), p(desc), actions),
    outsideLink: (label, url) => el('a', {href: url}, label),
    feedback: (text, bad) => log.feedback.push({text, bad}),
    S: {user: {id: 7}, csrf: 'CSRF-1', page: 'upload', w: {marketing: {jobs: []}}},
    route: page => { ctx.S.page = page; ctx.render() },
    $: s => s === '#guide' ? dialog : null,
    confirm: text => { log.confirms.push(text); return opts.confirm !== false },
    crypto: {randomUUID: () => '00000000-0000-4000-8000-' + String(++server.uuid).padStart(12, '0')},
    URL: {createObjectURL: f => 'blob:' + f.name, revokeObjectURL: u => log.revoked.push(u)},
    setTimeout: (fn, ms) => { log.timers.push({fn, ms}); return log.timers.length }, clearTimeout: id => { if (log.timers[id - 1]) log.timers[id - 1].cleared = true },
    localStorage: {getItem: () => null, setItem() {}},
    document: {createElement, getElementById: id => root && all(root, n => n.attrs.id === id)[0] || null},
    window: {addEventListener: (name, fn) => { log.listeners[name] = fn }, open: () => { if (opts.blocked) return null; const w = popup(); w.location.owner = w; log.popup = w; return w }}}
  ctx.render = () => {
    const next = ctx.S.page === 'upload' ? vm.runInContext('uploadView()', ctx) : null
    if (root) root.isConnected = false
    root = next
    if (root) root.isConnected = true
  }
  vm.createContext(ctx); [code, marketing, carousel].forEach(source => vm.runInContext(source, ctx))
  const run = c => vm.runInContext(c, ctx)
  const w = {log, server, ctx, run, dialog,
    screen: () => textOf(root),
    nodes: test => all(root, test),
    go: key => root && all(root, n => n.attrs.id === 'up-go-' + key)[0],
    // 게시물 종류 단추를 눌러 그 카드가 있는 화면으로 간다
    async view(key) { const label = {ytvideo: 'YouTube Shorts', reel: 'Instagram Reels', carousel: 'Instagram Carousel'}[key]; const [b] = all(root, n => n.tag === 'button' && textOf(n).trim().startsWith(label) && 'aria-pressed' in n.attrs); assert.ok(b, '화면 단추 없음: ' + label); b.attrs.onclick(); await flush() },
    // 브라우저가 고른 영상의 크기·길이를 읽어 낸 것처럼 한다
    async read(meta = SHORTS) { for (const probe of log.probes.splice(0)) { if (meta.failed) probe.onerror(); else { Object.assign(probe, {videoWidth: meta.width, videoHeight: meta.height, duration: meta.seconds}); probe.onloadedmetadata() } } await flush() },
    card: key => run('UP.cards["' + key + '"]'),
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
  w.ctx.meta = {...SHORTS}
  w.run('UP.cards.ytvideo.items[0].meta = meta')   // 크기·길이는 이미 읽은 상태
  w.run('Object.assign(UP.cards.ytvideo, {title: " 대키미 춤 ", desc: "설명", privacy: "private", kids: "no"}); UP.agree = true')
}

const tests = {
  async opening_the_screen_looks_up_status_and_jobs() {
    const w = await world()
    assert.deepStrictEqual(w.log.api.map(c => c.path).sort(), ['/api/sns/jobs', '/api/sns/posted', '/api/sns/status'])
    w.ctx.render(); await flush()
    assert.strictEqual(w.log.api.length, 3, '같은 화면을 다시 그릴 때는 다시 묻지 않는다')
    w.leave(); await w.enter()
    assert.strictEqual(w.log.api.filter(c => c.path === '/api/sns/jobs').length, 2)
    assert.ok(w.screen().includes('대사투 공식 채널') && w.screen().includes('daesatu_fest'))
    for (const name of ['YouTube Shorts', '계정 연결', '최근 작업']) assert.ok(w.screen().includes(name), name)
  },
  async posted_list_shows_titles_links_and_filters() {
    const w = await world({owner: true})
    w.ctx.render()   // 가짜 화면은 붙어 있는 표시가 없어 불러온 뒤 다시 그린다
    // 처음에는 비어 있다
    assert.ok(w.screen().includes('올린 게시물') && w.screen().includes('아직 올린 게시물이 없어요'))
    w.server.posted = [
      {id: 'a', provider: 'youtube', kind: 'video', title: '대구 사투리 챌린지', link: 'https://youtu.be/abc', created_at: 2000, by: '김담당'},
      {id: 'b', provider: 'instagram', kind: 'reel', title: '', link: 'https://www.instagram.com/reel/xyz/', created_at: 1500, by: '이담당'},
      {id: 'c', provider: 'instagram', kind: 'carousel', title: '카드뉴스 첫 줄', link: 'javascript:alert(1)', created_at: 1000}]
    w.leave(); await w.enter(); w.ctx.render()
    const screen = w.screen()
    for (const text of ['대구 사투리 챌린지', '(제목 없음)', '카드뉴스 첫 줄', '올린 사람 김담당', 'Shorts', 'Reels', '카드뉴스', 'YouTube 1', 'Instagram 2', '전체 3']) assert.ok(screen.includes(text), text)
    const links = w.nodes(n => n.tag === 'a' && textOf(n).includes('게시물 보기')).map(n => n.attrs.href)
    assert.deepStrictEqual(links, ['https://youtu.be/abc', 'https://www.instagram.com/reel/xyz/'], '안전한 주소만 링크로 만든다')
    const [insta] = w.nodes(n => n.attrs['data-sp'] === 'instagram')
    w.run("SP.filter = 'instagram'"); const card = w.run('snsPostedCard(false)')
    assert.ok(!textOf(card).includes('대구 사투리 챌린지') && textOf(card).includes('카드뉴스 첫 줄'))
    assert.ok(insta, 'Instagram 거르기 단추')
    w.run("SP.filter = 'all'")
  },

  async platform_choices_are_english_with_their_logo_first() {
    const w = await world()
    const choices = w.nodes(n => n.tag === 'button' && 'aria-pressed' in n.attrs && !('data-sp' in n.attrs) && n.children[0] && n.children[0].tag === 'img')
    assert.deepStrictEqual(choices.map(b => textOf(b).trim()), ['YouTube Shorts', 'Instagram Reels', 'Instagram Carousel'])
    assert.deepStrictEqual(choices.map(b => b.children[0].attrs['data-brand']), ['youtube', 'instagram', 'instagram'])
    for (const b of choices) assert.ok(b.children[0].attrs.src.startsWith('data:image/svg+xml') && b.children[0].attrs.alt === '', '로고는 글자 앞의 장식')
    for (const provider of ['youtube', 'instagram']) {
      const [row] = w.nodes(n => n.attrs.id === 'up-account-' + provider); const name = row.children[0]
      assert.strictEqual(name.children[0].attrs['data-brand'], provider); assert.strictEqual(textOf(name).trim(), {youtube: 'YouTube', instagram: 'Instagram'}[provider])
    }
    assert.ok(!/유튜브 쇼츠|인스타 릴스|인스타 캐러셀/.test(w.screen()))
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
  // ---- 유튜브는 쇼츠만 ----
  async only_shorts_shaped_videos_are_sent() {
    for (const meta of ['{width: 1920, height: 1080, seconds: 20}', '{width: 1080, height: 1920, seconds: 180.5}', '{width: 0, height: 0, seconds: 20}', '{width: 1080, height: 1920, seconds: Infinity}', '{failed: true}', 'null']) {
      const w = await world(); readyYoutube(w); w.run('UP.cards.ytvideo.items[0].meta = ' + meta); await w.upload('ytvideo')
      assert.ok(!w.dialog.open, meta); assert.strictEqual(w.posts().length + w.log.chunks.length, 0, meta); assert.ok(w.run('UP.cards.ytvideo.error'), meta)
    }
    for (const meta of ['{width: 1080, height: 1080, seconds: 180}', '{width: 720, height: 1280, seconds: 3}']) {
      const w = await world(); readyYoutube(w); w.run('UP.cards.ytvideo.items[0].meta = ' + meta); await w.publish('ytvideo')
      assert.strictEqual(w.published().length, 1, meta)
    }
  },
  async each_carousel_image_has_an_x_to_remove_it() {
    const w = await world(); await w.view('carousel'); w.pick('carousel', [image(1), image(2)]); w.ctx.render(); await flush()
    const xs = w.nodes(n => n.tag === 'button' && n.attrs['aria-label'] === '1번 이미지 빼기')
    assert.strictEqual(xs.length, 1); assert.strictEqual(textOf(xs[0]), '×')
    await xs[0].attrs.onclick(); await flush(); w.ctx.render(); await flush()
    assert.ok(!w.screen().includes('card1.png') && w.screen().includes('1. card2.png'), w.screen())
  },
  async the_picked_video_is_read_and_the_shorts_reason_is_shown() {
    const w = await world(); assert.ok(w.screen().includes('YouTube Shorts') && w.screen().includes('쇼츠만 올려요. 세로나 정사각형, 3분 이하'))
    readyYoutube(w); w.log.probes.length = 0
    w.pick('ytvideo', [video()]); await w.upload('ytvideo')
    assert.ok(!w.dialog.open); assert.strictEqual(w.card('ytvideo').error, '영상의 크기와 길이를 확인하는 중이에요. 잠시 후 다시 눌러 주세요.')
    await w.read({width: 1920, height: 1080, seconds: 20})
    assert.ok(w.screen().includes('쇼츠는 세로나 정사각형 영상만 올릴 수 있어요. 이 영상은 가로 영상이에요.') && w.screen().includes('1920×1080 · 20초'))
    w.pick('ytvideo', [video()]); await w.read({width: 1080, height: 1920, seconds: 200})
    assert.strictEqual(w.card('ytvideo').error, '쇼츠는 3분 이하만 올릴 수 있어요.')
    w.pick('ytvideo', [video()]); await w.read({failed: true})
    assert.strictEqual(w.card('ytvideo').error, '이 브라우저에서 영상의 크기와 길이를 읽지 못했어요. MP4 파일로 바꿔 다시 골라 주세요.')
    await w.upload('ytvideo'); assert.ok(!w.dialog.open); assert.strictEqual(w.posts().length, 0)
    // 먼저 고른 파일의 결과가 늦게 와도 지금 파일에 쓰지 않는다
    w.pick('ytvideo', [video(10, 'old.mp4')]); const [old] = w.log.probes.splice(0); w.pick('ytvideo', [video(10, 'new.mp4')])
    Object.assign(old, {videoWidth: 1080, videoHeight: 1920, duration: 5}); old.onloadedmetadata(); await flush()
    await w.upload('ytvideo'); assert.ok(!w.dialog.open && w.card('ytvideo').error.includes('확인하는 중'))
    await w.read(); assert.strictEqual(w.card('ytvideo').error, ''); await w.publish('ytvideo'); assert.strictEqual(w.published().length, 1)
  },
  async the_shorts_rule_is_not_applied_to_reels() {
    const w = await world(); w.pick('reel', [video()]); assert.strictEqual(w.log.probes.length, 0)
    await w.upload('reel'); assert.ok(w.dialog.open, w.card('reel').error)
  },
  // ---- 세 화면 ----
  async one_view_at_a_time_and_account_connection_stays() {
    const w = await world({owner: true})
    assert.ok(w.screen().includes('업로드') && !w.screen().includes('SNS 업로드'))
    for (const key of ['ytvideo', 'reel', 'carousel']) {
      await w.view(key)
      assert.deepStrictEqual(['ytvideo', 'reel', 'carousel'].filter(k => w.go(k)), [key])
      assert.strictEqual(w.nodes(n => n.attrs['aria-pressed'] === 'true' && !('data-sp' in n.attrs)).length, 1)
      assert.strictEqual(w.buttons('연결 해제').length, 2, key); assert.ok(w.screen().includes('계정 연결') && w.screen().includes('최근 작업'))
    }
    assert.strictEqual(w.log.api.length, 3, '화면을 바꿀 때는 서버에 다시 묻지 않는다')
  },
  async switching_views_keeps_each_cards_state() {
    const w = await world(); readyYoutube(w)
    await w.view('carousel'); w.pick('carousel', [image(1), image(2)]); w.run('UP.cards.carousel.caption = "축제 안내"')
    await w.view('reel'); w.run('UP.cards.reel.ai = false')
    await w.view('ytvideo')
    assert.strictEqual(w.nodes(n => n.attrs.id === 'up-title')[0].attrs.value, ' 대키미 춤 ')
    assert.ok(w.screen().includes('대키미_춤.mp4'))
    await w.view('carousel'); assert.ok(w.screen().includes('1. card1.png') && w.screen().includes('2. card2.png'))
    assert.strictEqual(w.nodes(n => n.attrs.id === 'up-caption-carousel').length, 1)
    assert.strictEqual(w.card('reel').ai, false); assert.deepStrictEqual(w.log.revoked, [])
  },
  async switching_views_does_not_break_an_upload_in_progress() {
    const w = await world(); readyYoutube(w, 7 * MB); const seen = []
    w.server.chunk = (id, offset) => {
      if (offset !== 3 * MB) return null
      w.run('UP.tab = "reels"'); w.ctx.render()
      seen.push(w.go('reel').disabled, w.screen().includes('다른 게시물을 보내는 중'), !w.nodes(n => n.attrs.id === 'up-progress').length, w.screen().includes('YouTube Shorts · 보내는 중'))
      w.run('UP.tab = "shorts"'); w.ctx.render()
      seen.push(w.go('ytvideo').disabled, w.nodes(n => n.attrs.id === 'up-progress')[0].attrs.value)
    }
    await w.publish('ytvideo')
    assert.deepStrictEqual(seen, [true, true, true, true, true, 43])
    assert.strictEqual(w.published().length, 1); assert.strictEqual(w.log.chunks.length, 3)
    await w.view('carousel'); w.server.jobs[0].state = 'done'; assert.strictEqual(await w.tick(), 1, '다른 화면에서도 작업 상태를 묻는다')
    await w.view('ytvideo'); assert.ok(w.screen().includes('게시했어요'))
  },
  async an_open_confirmation_survives_redraws() {
    const w = await world({owner: true}); w.leave(); w.server.jobs = [job('J'.repeat(36), 'processing')]; await w.enter(); readyYoutube(w)
    await w.upload('ytvideo'); assert.ok(w.dialog.open)
    w.server.jobs[0].state = 'done'; await w.tick(); w.ctx.render(); await flush()
    assert.ok(w.dialog.open); await w.click('게시하기', w.dialog); assert.strictEqual(w.published().length, 1)
  },
  async a_failure_on_a_hidden_card_is_announced() {
    const w = await world(); readyYoutube(w)
    w.server.chunk = () => { w.run('UP.tab = "carousel"'); w.ctx.render(); return 'network' }
    await w.publish('ytvideo')
    assert.ok(w.log.feedback.some(f => f.bad && f.text.includes('YouTube Shorts') && f.text.includes('파일을 보내지 못했어요')))
  },
  // ---- 완성한 마스코트 영상을 게시 카드로 ----
  async a_finished_mascot_video_goes_into_the_shorts_card() {
    const w = await world(); await w.view('carousel'); w.leave(); w.ctx.job = mascot()
    await w.run('mktToUpload(job)'); await flush()
    assert.deepStrictEqual(w.log.videoFetches.map(c => [c.url, c.referrerPolicy]), [[VIDEO_URL, 'no-referrer']])
    assert.strictEqual(w.ctx.S.page, 'upload'); assert.strictEqual(w.run('UP.tab'), 'shorts'); assert.ok(w.go('ytvideo'))
    const card = w.card('ytvideo')
    assert.deepStrictEqual([card.items.length, card.items[0].file.name, card.items[0].file.type, card.title, card.desc, card.ai, card.descFilled],
      [1, 'daesatu-shorts.mp4', 'video/mp4', '두류 사투리 축제', '두류 사투리 축제\n\n#대구 #대구사투리 #대키미 #외지몽', true, true])
    assert.strictEqual(w.posts().length + w.log.chunks.length, 0, '넣기만 하고 보내지 않는다')
    assert.ok(w.log.feedback.some(f => !f.bad && f.text.includes('넣었어요')))
    await w.read(); w.run('Object.assign(UP.cards.ytvideo, {privacy: "private", kids: "no"}); UP.agree = true'); await w.publish('ytvideo')
    assert.strictEqual(w.published()[0].body.ai, true)
  },
  async a_finished_mascot_video_goes_into_the_reel_card() {
    const w = await world(); w.ctx.S.w.marketing.jobs = [mascot(), mascot({id: 'm2', state: 'queued'})]
    await w.view('reel'); w.run('UP.cards.reel.ai = false')
    assert.strictEqual(w.nodes(n => n.tag === 'video' && n.attrs.src === VIDEO_URL).length, 1, '완성한 영상만')
    assert.strictEqual(w.nodes(n => n.tag === 'a' && n.attrs.href === VIDEO_URL && textOf(n) === '영상 내려받기').length, 1)
    assert.strictEqual(w.buttons('게시 글 복사').length, 1)
    await w.click('릴스 카드에 넣기')
    const card = w.card('reel')
    assert.deepStrictEqual([card.items[0].file.name, card.items[0].file.type, card.caption, card.ai, w.run('UP.tab')],
      ['daesatu-reels.mp4', 'video/mp4', '두류 <사투리> 축제\n\n#대구 #대구사투리 #대키미 #외지몽', true, 'reels'])
    assert.strictEqual(w.log.probes.length, 0); assert.strictEqual(w.card('ytvideo').items.length, 0); assert.strictEqual(w.posts().length, 0)
    await w.publish('reel'); assert.strictEqual(w.published()[0].body.kind, 'reel')
  },
  async a_refused_video_fetch_shows_the_manual_way() {
    for (const answer of ['refused', {ok: false, blob: null}, {ok: true, blob: {size: 0, type: 'video/mp4'}}, {ok: true, blob: {size: 50, type: 'text/html'}}]) {
      for (const [key, tab] of [['ytvideo', 'shorts'], ['reel', 'reels']]) {
        const w = await world(); readyYoutube(w); w.pick('reel', [video()]); w.leave(); w.ctx.job = mascot(); w.server.video = () => answer
        await w.run('mktToUpload(job, "' + key + '")'); await flush()
        const note = JSON.stringify(answer) + ' ' + key
        assert.strictEqual(w.ctx.S.page, 'upload', note); assert.strictEqual(w.run('UP.tab'), tab, note)
        assert.strictEqual(w.card(key).items.length, 0, '앞서 고른 다른 영상을 새 제목으로 올리지 않는다 ' + note)
        assert.ok(w.screen().includes('영상을 바로 가져오지 못했어요') && w.screen().includes('파일 칸에서 골라'), note)
        assert.ok(w.nodes(n => n.tag === 'a' && n.attrs.href === VIDEO_URL && textOf(n) === '영상 내려받기').length >= 1, note)
        assert.ok(w.log.feedback.some(f => f.bad && f.text.includes('내려받')), note)
        assert.ok((key === 'ytvideo' ? w.card(key).title : w.card(key).caption).includes('축제'), note)
        w.pick(key, [video()]); assert.ok(!w.screen().includes('영상을 바로 가져오지 못했어요'), '파일을 고르면 안내를 치운다')
      }
    }
  },
  async a_slow_video_fetch_is_given_up_and_says_so() {
    const w = await world(); w.leave(); w.ctx.job = mascot(); let release
    w.server.video = () => new Promise(done => { release = done })
    const running = w.run('mktToUpload(job)'); await flush()
    assert.ok(w.log.feedback.some(f => f.text.includes('가져오는 중')))
    const again = w.run('mktToUpload(job)'); await again; assert.ok(w.log.feedback.at(-1).bad, '두 번 눌러도 조용히 넘기지 않는다'); assert.strictEqual(w.log.videoFetches.length, 1)
    const limit = w.log.timers.find(t => t.ms === 60000); assert.ok(limit); limit.fn(); assert.ok(w.log.videoFetches[0].signal.aborted)
    release('refused'); await running; await flush()
    assert.ok(w.screen().includes('영상을 바로 가져오지 못했어요'))
  },
  async a_busy_card_is_left_alone() {
    const untouched = (w, key, name) => { assert.strictEqual(w.card(key).items[0].file.name, name); assert.deepStrictEqual(w.log.revoked, []); assert.ok(w.log.feedback.at(-1).bad, '이유를 알린다') }
    // 보내는 중
    const w = await world(); readyYoutube(w); w.ctx.job = mascot()
    w.server.chunk = () => { w.run('mktToUpload(job); mktToUpload(job, "reel")') }
    await w.publish('ytvideo')
    assert.strictEqual(w.log.videoFetches.length, 0); assert.strictEqual(w.card('ytvideo').items[0].file.name, '대키미_춤.mp4'); assert.strictEqual(w.card('reel').items.length, 0)
    assert.ok(w.log.feedback.some(f => f.bad && f.text.includes('끝난 뒤')))
    // 게시 작업이 끝나지 않았거나 결과를 모름
    for (const state of ['uploading', 'unknown']) {
      w.server.jobs[0].state = state; w.run('UP.cards.ytvideo.job.state = "' + state + '"')
      await w.run('mktToUpload(job)'); assert.strictEqual(w.log.videoFetches.length, 0, state); untouched(w, 'ytvideo', '대키미_춤.mp4')
    }
    await w.run('mktToUpload(job, "reel")'); await flush(); assert.strictEqual(w.card('reel').items.length, 1, '다른 카드는 쓸 수 있다')
    // 확인 창이 떠 있음
    const x = await world(); readyYoutube(x); x.ctx.job = mascot(); await x.upload('ytvideo')
    await x.run('mktToUpload(job)'); assert.strictEqual(x.log.videoFetches.length, 0); untouched(x, 'ytvideo', '대키미_춤.mp4'); assert.ok(x.dialog.open)
    // 가져오는 사이에 확인 창이 열림
    const y = await world(); readyYoutube(y); y.ctx.job = mascot(); let release
    y.server.video = () => new Promise(done => { release = done })
    const running = y.run('mktToUpload(job)'); await flush(); await y.upload('ytvideo'); release({ok: true, blob: {size: 10, type: 'video/mp4'}}); await running; await flush()
    untouched(y, 'ytvideo', '대키미_춤.mp4'); assert.strictEqual(y.card('ytvideo').title, ' 대키미 춤 '); assert.ok(y.dialog.open)
    // 가져오는 사이에 다른 사람이 로그인
    const z = await world(); z.ctx.job = mascot(); z.server.video = () => new Promise(done => { release = done })
    const late = z.run('mktToUpload(job)'); await flush(); z.run('upForget()'); z.ctx.S.user = {id: 8}; z.ctx.S.w = {marketing: {jobs: []}}; z.ctx.render(); await flush()
    release({ok: true, blob: {size: 10, type: 'video/mp4'}}); await late; await flush()
    assert.strictEqual(z.run('UP.cards.ytvideo.items.length + UP.cards.ytvideo.title'), '0')
  },
  async a_card_with_an_unconfirmed_request_is_left_alone() {
    const w = await world(); readyYoutube(w); w.ctx.job = mascot(); let offline = false
    w.server.publish = body => { w.server.jobs.unshift(job(body.request_id, 'publishing')); offline = true; throw new TypeError('Failed to fetch') }
    w.server.override = path => { if (offline && path !== '/api/sns/publish') throw new TypeError('Failed to fetch') }
    await w.publish('ytvideo'); assert.ok(w.card('ytvideo').error.includes('확인하지 못했어요'))
    await w.run('mktToUpload(job)'); await flush()
    assert.strictEqual(w.log.videoFetches.length, 0); assert.strictEqual(w.card('ytvideo').items[0].file.name, '대키미_춤.mp4')
    assert.ok(w.log.feedback.at(-1).bad && w.log.feedback.at(-1).text.includes('확인'))
    // 서버에서 작업을 찾으면 보통의 진행 중 카드가 되고, 끝나면 다시 쓸 수 있다
    offline = false; w.server.override = null; await w.click('새로고침'); w.server.jobs[0].state = 'done'; await w.tick()
    await w.run('mktToUpload(job)'); await flush(); assert.strictEqual(w.card('ytvideo').items[0].file.name, 'daesatu-shorts.mp4')
    // 서버가 분명히 거절한 것은 확인하지 못한 요청이 아니다
    const x = await world(); readyYoutube(x); x.ctx.job = mascot(); x.server.publish = () => { throw fail('진행 중인 게시가 있어요.', 429) }
    await x.publish('ytvideo'); await x.run('mktToUpload(job)'); await flush(); assert.strictEqual(x.card('ytvideo').items[0].file.name, 'daesatu-shorts.mp4')
  },
  async input_made_during_the_fetch_is_kept() {
    const mine = {title: '내가 쓴 제목', caption: '내가 쓴 글'}
    const changes = [
      ['ytvideo', w => { w.pick('ytvideo', [video(10, '내영상.mp4')]); w.run('UP.cards.ytvideo.title = "내가 쓴 제목"') }],
      ['ytvideo', w => w.run('UP.cards.ytvideo.desc = "내가 쓴 설명"')],
      ['reel', w => w.run('UP.cards.reel.caption = "내가 쓴 글"')],
      ['reel', w => w.run('UP.cards.reel.ai = false')],
      ['reel', w => w.pick('reel', [video(10, '내영상.mp4')])]]
    for (const answer of [{ok: true, blob: {size: 10, type: 'video/mp4'}}, 'refused']) {
      for (const [i, [key, change]] of changes.entries()) {
        const note = i + ' ' + JSON.stringify(answer)
        const w = await world(); w.leave(); w.ctx.job = mascot(); let release
        w.server.video = () => new Promise(done => { release = done })
        const running = w.run('mktToUpload(job, "' + key + '")'); await flush()
        await w.enter(); change(w)
        const state = () => JSON.stringify([Array.from(w.card(key).items, x => x.file.name), w.card(key).title, w.card(key).desc, w.card(key).caption, w.card(key).ai])
        const before = state(); release(answer); await running; await flush()
        assert.strictEqual(state(), before, note); assert.deepStrictEqual(w.log.revoked, [], note)
        assert.ok(w.log.feedback.at(-1).bad && w.log.feedback.at(-1).text.includes('그대로 뒀어요') && w.log.feedback.at(-1).text.includes('영상 내려받기'), note)
        await w.view(key)
        assert.ok(w.screen().includes('그대로 뒀어요'), note)
        assert.ok(w.nodes(n => n.tag === 'a' && n.attrs.href === VIDEO_URL && textOf(n) === '영상 내려받기').length >= 1, note)
        w.pick(key, [video()]); assert.ok(!w.screen().includes('그대로 뒀어요'), '파일을 고르면 안내를 치운다 ' + note)
      }
    }
  },
  async opening_the_upload_screen_during_the_fetch_is_not_a_change() {
    const w = await world(); w.run('upForget()'); w.ctx.S.page = 'insta'; w.ctx.job = mascot(); let release
    w.server.video = () => new Promise(done => { release = done })
    const running = w.run('mktToUpload(job)'); await flush(); await w.enter()
    release({ok: true, blob: {size: 10, type: 'video/mp4'}}); await running; await flush()
    assert.deepStrictEqual([w.card('ytvideo').items.length, w.card('ytvideo').title], [1, '두류 사투리 축제'])
  },
  async another_user_without_logout_hears_nothing_about_the_fetch() {
    for (const answer of [{ok: true, blob: {size: 10, type: 'video/mp4'}}, 'refused']) {
      for (const redrawn of [false, true]) {
        const w = await world(); w.leave(); w.ctx.job = mascot(); let release
        w.server.video = () => new Promise(done => { release = done })
        const running = w.run('mktToUpload(job)'); await flush()
        w.ctx.S.user = {id: 8}
        if (redrawn) w.run('mktState()')
        const said = w.log.feedback.length
        release(answer); await running; await flush()
        assert.deepStrictEqual([w.ctx.S.page, w.log.feedback.length, w.card('ytvideo').items.length, w.card('ytvideo').title], ['home', said, 0, ''], JSON.stringify(answer) + redrawn)
      }
    }
  },
  async shorts_that_cannot_be_posted_show_the_manual_way_without_waiting() {
    const closed = [{enabled: false}, {canPost: false}, {youtube: {connected: false, name: '', account_id: ''}}, {youtube: {needs_reconnect: true}}]
    const links = (w, href) => w.nodes(n => n.tag === 'a' && n.attrs.href === href)
    for (const opts of closed) {
      for (const loaded of [true, false]) {
        const note = JSON.stringify(opts) + loaded
        const w = await world(opts); if (!loaded) w.run('upForget()')
        w.ctx.S.w.marketing.jobs = [mascot()]; await w.view('carousel'); w.leave(); w.ctx.job = mascot()
        if (!loaded) w.run('upForget()')
        w.server.video = () => 'refused'
        await w.run('mktToUpload(job)'); await flush()
        assert.strictEqual(w.log.videoFetches.length, 0, note)
        assert.deepStrictEqual([w.ctx.S.page, w.run('UP.tab'), w.card('ytvideo').items.length, w.card('ytvideo').title, w.run('S.mkt.busy')], ['upload', 'shorts', 0, '', ''], note)
        assert.ok(w.screen().includes('직접 올려 주세요'), note)
        assert.strictEqual(links(w, VIDEO_URL).filter(n => textOf(n) === '영상 내려받기' && n.attrs.rel === 'noopener noreferrer').length, 1, note)
        assert.strictEqual(links(w, 'https://studio.youtube.com/').length, 1, note)
        assert.ok(w.log.feedback.at(-1).bad && w.log.feedback.at(-1).text.includes('직접'), note)
      }
    }
  },
  async an_unknown_or_outdated_status_does_not_block_shorts() {
    const studio = w => w.nodes(n => n.tag === 'a' && n.attrs.href === 'https://studio.youtube.com/').length
    // 상태를 읽지 못하면 '게시할 수 없음'으로 보지 않는다
    const w = await world(); w.run('upForget()'); w.ctx.job = mascot()
    w.server.override = path => { if (path === '/api/sns/status') throw fail('x') }
    await w.run('mktToUpload(job)'); await flush()
    assert.strictEqual(w.log.videoFetches.length, 1); assert.strictEqual(w.card('ytvideo').items.length, 1); assert.strictEqual(studio(w), 0)
    // 앞서 연결 전이었어도 지금 연결됐으면 가져온다
    const x = await world({youtube: {connected: false}}); assert.strictEqual(studio(x), 1)
    x.server.status = status(); x.ctx.job = mascot(); await x.run('mktToUpload(job)'); await flush()
    assert.strictEqual(x.card('ytvideo').items.length, 1); assert.strictEqual(studio(x), 0)
    // 게시할 수 있는 상태에는 수동 안내가 없다
    const y = await world(); assert.strictEqual(studio(y), 0)
    // 릴스는 유튜브 상태와 상관없이 카드에 넣는다
    const z = await world({youtube: {connected: false}}); z.ctx.job = mascot(); await z.run('mktToUpload(job, "reel")'); await flush()
    assert.strictEqual(z.card('reel').items.length, 1)
  },
  async marketing_job_cards_offer_the_publishing_cards() {
    const w = await world(); w.ctx.job = mascot()
    const labels = where => { w.ctx.where = where; const card = w.run('mktJob(job, () => {}, where)'); return {card, text: textOf(card), buttons: all(card, n => n.tag === 'button').map(textOf)} }
    const shorts = labels('shorts'), reels = labels('reels'), both = labels('all')
    // 쇼츠와 릴스는 둘 다 세로 영상이라 어디서 만들었든 올릴 곳을 고를 수 있다. 만든 곳의 플랫폼이 앞(주 단추)에 온다
    const places = ['유튜브 쇼츠로 올리기', '인스타 릴스로 올리기', '둘 다 올리기']
    for (const x of [shorts, reels]) assert.ok(places.every(t => x.buttons.includes(t)), x.buttons.join())
    // 내 결과물(all): 영상 바로 밑에 유튜브·인스타그램 단추(로고 포함)만 둔다
    const sns = both.buttons.map(t => t.trim())
    assert.deepStrictEqual(sns.slice(0, 2), ['YouTube Shorts에 올리기', 'Instagram Reels에 올리기'], sns.join())
    assert.ok(!places.some(t => sns.includes(t)), '같은 단추를 두 번 두지 않는다')
    const kids = both.card.children, at = kids.findIndex(n => n.tag === 'video')
    assert.ok(at >= 0 && String(kids[at + 1].attrs.class).includes('vid-sns'), '단추는 영상 바로 밑')
    assert.strictEqual(all(kids[at + 1], n => n.tag === 'img' && n.attrs['data-brand']).map(n => n.attrs['data-brand']).join(), 'youtube,instagram', '플랫폼 로고')
    assert.ok(shorts.buttons.indexOf('유튜브 쇼츠로 올리기') < shorts.buttons.indexOf('인스타 릴스로 올리기'))
    assert.ok(reels.buttons.indexOf('인스타 릴스로 올리기') < reels.buttons.indexOf('유튜브 쇼츠로 올리기') && reels.buttons.includes('릴스 게시 글 복사'))
    assert.ok(shorts.text.includes('어디에 올릴까요?'))
    assert.ok(!/\bnull\b/.test(shorts.text), '쇼츠 카드에 빈 값이 글자(null)로 보이지 않는다')
    assert.ok(reels.text.includes('올리기 화면에서 연결된 인스타그램 계정에 게시') && reels.text.includes('연결 전이면'))
    const [go] = all(reels.card, n => n.tag === 'button' && textOf(n) === '인스타 릴스로 올리기'); w.leave(); await go.attrs.onclick(); await flush()
    assert.strictEqual(w.card('reel').items.length, 1); assert.strictEqual(w.run('UP.tab'), 'reels')
  },
  // 쇼츠 화면에서 만든 영상도 인스타 릴스로, 또는 둘 다 한 번에 넣을 수 있다
  async shorts_video_can_go_to_reels_or_both() {
    const w = await world(); w.ctx.job = mascot(); w.ctx.where = 'shorts'
    const card = w.run('mktJob(job, () => {}, where)')
    const [both] = all(card, n => n.tag === 'button' && textOf(n) === '둘 다 올리기'); w.leave(); await both.attrs.onclick(); await flush()
    assert.strictEqual(w.card('ytvideo').items.length, 1, '유튜브 쇼츠 카드'); assert.strictEqual(w.card('reel').items.length, 1, '인스타 릴스 카드')
    assert.ok(w.log.feedback.at(-1).text.includes('모두 넣었어요') && !w.log.feedback.at(-1).bad, JSON.stringify(w.log.feedback.at(-1)))
  },
  // 내 결과물의 마스코트 챌린지 영상(시뮬레이션)도 영상 밑 단추로 고른 SNS 에 넣는다
  async my_results_motion_video_has_sns_buttons() {
    const w = await world(), put = []; w.ctx.moToUpload = (j, t) => { put.push([j.id, t]); return true }
    const card = w.run('mktMotionCard({id: "j1", state: "completed", video_url: "https://example.test/v.mp4", at: 1})')
    const kids = card.children, at = kids.findIndex(n => n.tag === 'video')
    assert.ok(at >= 0 && String(kids[at + 1].attrs.class).includes('vid-sns'), '단추는 영상 바로 밑')
    for (const b of all(kids[at + 1], n => n.tag === 'button')) await b.attrs.onclick()
    assert.deepStrictEqual(put, [['j1', 'ytvideo'], ['j1', 'reel']])
    const making = w.run('mktMotionCard({id: "j2", state: "running", at: 1})')
    assert.strictEqual(all(making, n => n.tag === 'button').length, 0, '완성 전에는 올리기 단추가 없다')
  },
  // 내 결과물의 영상 밑 단추: 누른 SNS 의 게시 카드에 넣고 그 올리기 탭으로 간다
  async my_results_buttons_go_to_matching_sns() {
    for (const [label, key, tab] of [['YouTube Shorts에 올리기', 'ytvideo', 'shorts'], ['Instagram Reels에 올리기', 'reel', 'reels']]) {
      const w = await world(); w.ctx.job = mascot()
      const card = w.run('mktJob(job, () => {}, "all")')
      const [go] = all(card, n => n.tag === 'button' && textOf(n).trim() === label); w.leave(); await go.attrs.onclick(); await flush()
      assert.strictEqual(w.card(key).items.length, 1, label); assert.strictEqual(w.run('UP.tab'), tab, label)
    }
  },
  // ---- 만든 캐러셀을 게시 카드로 ----
  async generated_carousel_images_go_into_the_card_in_order_as_jpeg() {
    const w = await world(); await w.view('carousel'); assert.ok(w.screen().includes('아직 만든 캐러셀이 없어요'))
    w.pick('carousel', [image(1), image(2)]); w.run('UP.cards.carousel.ai = false; UP.cards.carousel.caption = "예전 글"')
    w.run('carDraw = () => {}; carLoadArt = async () => []')
    await w.run('(async () => { const c = carState(); c.draft = {slides: ["cover", "stake", "idea", "idea", "recap", "cta"].map(role => ({role, headline: "제목", body: "본문"})), caption: {text: " 첫 줄 ", hashtags: ["#대구"]}, alt: "대체"}; c.files = await carRender(c) })()')
    w.ctx.render()
    for (const label of ['전부 내려받기', '게시 글 복사', '대체 글 복사']) assert.strictEqual(w.buttons(label).length, 1, label)
    assert.strictEqual(w.nodes(n => n.tag === 'a' && /^\d번 내려받기$/.test(textOf(n))).length, 6)
    await w.click('게시 카드에 이미지 넣기')
    const card = w.card('carousel'), names = [1, 2, 3, 4, 5, 6].map(i => 'daesatu-insta-0' + i + '.jpg')
    assert.deepStrictEqual(Array.from(card.items, i => i.file.name), names, '붙이지 않고 번호 순서로 바꿔 넣는다')
    assert.ok(card.items.every(i => i.file.type === 'image/jpeg' && i.width === 1080 && i.height === 1350))
    assert.deepStrictEqual(Array.from(card.items, i => i.file.size), [201, 202, 203, 204, 205, 206])
    assert.deepStrictEqual([card.caption, card.ai], ['첫 줄\n\n#대구', true]); assert.deepStrictEqual(w.log.revoked, ['blob:card1.png', 'blob:card2.png'])
    assert.strictEqual(w.posts().length, 0); assert.strictEqual(w.run('UP.tab'), 'carousel')
    await w.upload('carousel'); assert.ok(w.dialog.open && textOf(w.dialog).includes('6장'), card.error); assert.strictEqual(w.posts().length, 0)
    // 확인 창이 떠 있거나 보내는 중이면 건드리지 않는다
    const kept = card.items.slice(); w.run('carToUpload()'); assert.deepStrictEqual(card.items.slice(), kept); assert.ok(w.log.feedback.at(-1).bad)
    await w.click('게시하기', w.dialog)
    assert.deepStrictEqual(w.log.chunks.map(c => c.name), names); assert.strictEqual(w.published()[0].body.ai, true)
    w.run('carToUpload()'); assert.deepStrictEqual(card.items.slice(), kept, '게시가 끝나기 전'); assert.ok(w.log.feedback.at(-1).bad)
  },
  async generated_images_still_meet_the_server_limits() {
    for (const [change, part] of [['c.files = c.files.slice(0, 1)', '2장부터 10장'], ['c.files = Array.from({length: 11}, () => c.files[0])', '2장부터 10장'],
      ['c.files[1] = {...c.files[1], blob: {size: 8 * 1048576 + 1}}', '8MB'], ['c.draft.caption.text = "가".repeat(2201)', '2200자']]) {
      const w = await world()
      w.run('{ const c = carState(); c.draft = {caption: {text: "글", hashtags: []}, alt: ""}; c.files = [1, 2].map(i => ({name: i + ".jpg", url: "u" + i, blob: {size: 9}})); ' + change + ' }')
      w.run('carToUpload()'); await w.upload('carousel')
      assert.ok(!w.dialog.open && w.card('carousel').error.includes(part), change + ' / ' + w.card('carousel').error); assert.strictEqual(w.posts().length, 0)
    }
  },
  // ---- 인스타그램에 게시할 수 없을 때 ----
  async manual_instagram_steps_stay_when_the_site_cannot_post() {
    const off = {connected: false, name: '', account_id: ''}
    for (const [opts, manual] of [[{enabled: false, canPost: false, youtube: off, instagram: off}, true], [{instagram: off}, true], [{instagram: {needs_reconnect: true}}, true], [{canPost: false}, true], [{}, false]]) {
      const w = await world(opts); w.ctx.S.w.marketing.jobs = [mascot()]
      w.run('carState().files = [{name: "1.jpg", url: "u", blob: {size: 1}, canvas: {tag: "canvas", attrs: {}, children: []}}]; carState().draft = {caption: {text: "글", hashtags: []}, alt: "대체"}')
      for (const key of ['reel', 'carousel']) {
        await w.view(key)
        const note = JSON.stringify(opts) + ' ' + key
        assert.strictEqual(w.screen().includes('아래 순서대로 직접 올려'), manual, note)
        assert.strictEqual(w.nodes(n => n.tag === 'a' && n.attrs.href === 'https://www.instagram.com/').length, manual ? 1 : 0, note)
        assert.ok(w.buttons('게시 글 복사').length === 1 && w.nodes(n => n.tag === 'a' && textOf(n).includes('내려받기')).length >= 1, note)
        assert.ok(w.go(key), note); assert.strictEqual(w.go(key).disabled, manual, note)
        assert.ok(!w.screen().includes('준비 중') && !w.screen().includes('올리지는 않아요'), note)
      }
    }
  },
  async the_screens_no_longer_say_the_site_cannot_upload_to_instagram() {
    for (const [name, source] of [['upload', code], ['marketing', marketing], ['carousel', carousel], ['app', app]])
      for (const gone of ['자동 업로드 준비 중', '사이트가 직접 올리지 않아요', '사이트가 인스타그램에 올리지는 않아요', '아직 사이트가 인스타그램에']) assert.ok(!source.includes(gone), name + ' ' + gone)
    assert.ok(app.includes("['upload','올리기']") && !app.includes('SNS 업로드') && !code.includes('SNS 업로드') && !marketing.includes('SNS 업로드'))
  },
  async nothing_is_sent_until_confirmed() {
    const w = await world(); readyYoutube(w)
    await w.upload('ytvideo')
    assert.ok(w.dialog.open)
    const text = textOf(w.dialog)
    for (const part of ['대사투 공식 채널 계정에 게시합니다', 'YouTube', '영상', '비공개']) assert.ok(text.includes(part), part)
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
    assert.ok(w.screen().includes('영상·음원·글꼴·인물을 쓸 권리가 있는지 확인하세요.'))
    const links = w.nodes(n => n.tag === 'a').map(n => n.attrs.href)
    assert.ok(links.includes('https://www.youtube.com/t/terms') && links.includes('http://www.google.com/policies/privacy'))
    for (const key of ['ytvideo', 'reel', 'carousel']) {
      await w.view(key)
      assert.strictEqual(w.nodes(n => n.attrs.type === 'checkbox' && n.checked).length, 1, 'AI 표시 하나만 켜짐 ' + key)
    }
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
    const w = await world(); await w.view('carousel'); w.pick('carousel', [image(1), image(2)]); w.pick('carousel', [image(3), image(4)])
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
    const w = await world(); await w.view('carousel'); w.pick('carousel', [image(1), image(2)])
    w.nodes(n => n.tag === 'img' && !n.attrs['data-brand'])[0].attrs.onload({target: {naturalWidth: 1200, naturalHeight: 1200}})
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
    w.pick('ytvideo', [video(11, 'other.mp4')]); await w.read(); await w.publish('ytvideo')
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
      for (const key of ['ytvideo', 'reel', 'carousel']) {
        await w.view(key)
        assert.ok(w.go(key).disabled, reason + ' ' + key)
        assert.ok(w.screen().includes(reason), reason + ' ' + key)
      }
      assert.strictEqual(w.buttons('계정 연결').length + w.buttons('연결 해제').length, 0)
      readyYoutube(w); await w.upload('ytvideo'); assert.ok(!w.dialog.open); assert.strictEqual(w.posts().length, 0)
    }
    const ok = await world()
    for (const key of ['ytvideo', 'reel', 'carousel']) { await ok.view(key); assert.ok(!ok.go(key).disabled, key) }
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
  async instagram_unified_login_opens_the_facebook_dialog() {
    // 새 Meta 앱은 통합 로그인만 돼서 인스타 연결 창이 facebook.com/dialog/oauth 로 열린다
    const w = await world({owner: true, instagram: {connected: false, name: '', account_id: ''}})
    const fb = 'https://www.facebook.com/dialog/oauth?client_id=1&config_id=2&state=S'
    w.server.connect = () => ({url: fb, state: 'S'}); await w.click('계정 연결', w.nodes(n => n.attrs.id === 'up-account-instagram')[0])
    assert.deepStrictEqual(w.log.opened, [{url: fb, opener: null}])
    for (const url of ['http://www.facebook.com/dialog/oauth?x', 'https://www.facebook.com.evil.example/dialog/oauth?x', 'https://www.facebook.com/other?x']) {
      const v = await world({owner: true}); v.server.connect = () => ({url, state: 'S'})
      await v.click('계정 연결', v.nodes(n => n.attrs.id === 'up-account-instagram')[0])
      assert.strictEqual(v.log.opened.length, 0, url)
    }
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
