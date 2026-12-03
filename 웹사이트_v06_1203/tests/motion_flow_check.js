// motion_v06.js 의 화면 동작 시험. 서버·힉스필드는 부르지 않는다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
// 화면 도우미(el, button, p, api …)는 app_v06.js 대신 아래의 작은 가짜를 쓴다.
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../motion_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], isConnected: true, disabled: !!attrs.disabled, value: attrs.value ?? '', checked: !!attrs.checked,
    // 진짜 DOM 처럼 append 는 null 을 'null' 글자로 넣는다. el() 만 빈 값을 건너뛴다.
    append(...c) { this.children.push(...c.map(x => typeof x === 'object' && x !== null ? x : String(x))) },
    replaceChildren(...c) { this.children = []; this.append(...c) },
    scrollIntoView() {}}
  n.append(...children.flat(Infinity).filter(x => x != null && x !== false))
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const buttons = (n, label) => all(n, x => x.tag === 'button' && text(x).includes(label))
const click = b => b.attrs.onclick()
// 모델·화질 고르는 단추(라디오). 값은 'model|res'
const radios = v => all(v, x => x.tag === 'input' && x.attrs.type === 'radio')
const choose = async (v, value) => { await radios(v).find(r => r.attrs.value === value).attrs.onchange({target: {value, checked: true}}); await settle() }

const JOB = {id: 'j1', state: 'ready', at: 1, seconds: 6, balance: 1200, resolution: null, scene: null, estimate: {kling: {'720p': 12, '1080p': 18}, genjutsu: {'480p': 20, '720p': 42}, genjutsu_lite: {'480p': 6, '720p': 12}, seedance: {'480p': 23, '720p': 51}, seedance_flash: {'480p': 15, '720p': 36}}, request_id: null, video_url: null}

function world({role = 'owner', on = true, jobs = [], answer = {}, ok = true} = {}) {
  const log = {api: [], confirms: [], timers: 0}; let photos = 0
  const ctx = {
    console, btoa, Uint8Array,
    S: {user: {id: 1, role}, status: {features: {local_motion: on}}},
    el: node, p: (t, c = '') => node('p', {class: c}, t),
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    feedback() {}, confirm: msg => { log.confirms.push(msg); return ok },
    waitBox: (text) => node('div', {class: 'wait-box'}, text),
    setTimeout: () => ++log.timers, clearTimeout() {},
    api: async (path, body, ms) => {
      log.api.push({path, body, ms})
      if (answer[path] instanceof Error) throw answer[path]
      if (path === '/api/motion/list') return {jobs}
      if (path === '/api/motion/file') return {file_id: body.kind + '-id' + (body.kind === 'image' ? photos++ || '' : '')}
      return answer[path] || {job: {...JOB}}
    },
  }
  vm.createContext(ctx); vm.runInContext(code, ctx)
  const run = c => vm.runInContext(c, ctx)
  return {log, run, ctx, view: () => run('motionSection()')}
}
const settle = () => new Promise(r => setImmediate(r))
const file = (name, size = 3) => ({name, size, type: name.endsWith('.png') ? 'image/png' : 'video/mp4', arrayBuffer: async () => new Uint8Array([1, 2, 3]).buffer})
const paths = w => w.log.api.map(x => x.path)
const same = (a, b) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b))

// 업로드 화면(upload_v06.js·marketing_v06.js)에서 빌려 쓰는 함수의 가짜
const uploadStubs = (calls, {file, why = ''}) => ({
  UP: {}, upSync() {}, upHold: () => why, upSnapshot: () => 'same', upKeep: (...a) => calls.push(['upKeep', ...a]),
  upFill: (...a) => calls.push(['upFill', ...a]), upYoutubeBlocked: async () => false, upOpenHand: () => calls.push(['upOpenHand']),
  mktFetchVideo: async () => file, route() {},
})

const tests = {
  // 완성 영상은 새 업로드 화면의 '유튜브 쇼츠' 게시 카드에 넣는다 (upload_v06.js 의 upHold·upFill)
  async finished_video_goes_into_shorts_card() {
    const w = world(), calls = []
    Object.assign(w.ctx, uploadStubs(calls, {file: {name: 'daesatu-mascot-challenge.mp4'}}))
    await w.run('moToUpload({video_url: "https://example.test/v.mp4"})')
    const filled = calls.filter(c => c[0] === 'upFill')
    assert.strictEqual(filled.length, 1)
    assert.strictEqual(filled[0][1], 'ytvideo')
    same(filled[0][2], [{name: 'daesatu-mascot-challenge.mp4'}])
    same(filled[0][3], {title: '대사투 마스코트 챌린지', desc: '#대구 #대사투 #대키미 #외지몽', descFilled: true})
    assert.strictEqual(filled[0][4], '')
  },
  async unfetched_video_leaves_download_link() {
    const w = world(), calls = []
    Object.assign(w.ctx, uploadStubs(calls, {file: null}))
    await w.run('moToUpload({video_url: "https://example.test/v.mp4"})')
    const filled = calls.filter(c => c[0] === 'upFill')
    same(filled[0][2], [])
    assert.strictEqual(filled[0][4], 'https://example.test/v.mp4')
  },
  async busy_upload_card_is_not_overwritten() {
    const w = world(), calls = []
    Object.assign(w.ctx, uploadStubs(calls, {file: {name: 'x'}, why: '게시물을 보내는 중이에요.'}))
    await w.run('moToUpload({video_url: "https://example.test/v.mp4"})')
    same(calls.map(c => c[0]), [])
  },
  async hidden_when_off_or_not_owner() {
    assert.strictEqual(world({on: false}).view(), null)
    assert.strictEqual(world({role: 'manager'}).view(), null)
    const w = world(); const v = w.view()
    assert.ok(text(v).includes('마스코트 챌린지 영상 (쇼츠·릴스 시연)'))
    await settle(); assert.deepStrictEqual(paths(w), ['/api/motion/list'])
  },
  async prepare_is_disabled_until_consent() {
    const w = world(); const v = w.view()
    const [prep] = buttons(v, '준비하기'); assert.strictEqual(prep.disabled, true)
    const [box] = all(v, x => x.tag === 'input' && x.attrs.type === 'checkbox')
    assert.ok(text(all(v, x => x.tag === 'label' && x.children.includes(box))[0]).includes('파일이 힉스필드로 전송되는 것에 동의해요'))
    box.attrs.onchange({target: {checked: true}}); assert.strictEqual(prep.disabled, false)
  },
  async long_video_sends_nothing() {
    const w = world(); w.view(); await settle(); w.log.api.length = 0
    w.ctx.img = file('m.png'); w.ctx.vid = file('d.mp4')
    w.run('Object.assign(moState(), {consent: true, images: [img], video: vid, seconds: 15.5, width: 1080, height: 1920})')
    await w.run('moPrepare()')
    assert.deepStrictEqual(w.log.api, []); assert.ok(w.run('MO.error').includes('15초'))
  },
  async prepare_uploads_then_prepares() {
    const w = world(); w.view(); await settle(); w.log.api.length = 0
    w.ctx.img = file('m.png'); w.ctx.vid = file('d.mp4')
    w.run('Object.assign(moState(), {consent: true, images: [img], video: vid, seconds: 6, width: 1080, height: 1920})')
    await w.run('moPrepare()')
    assert.deepStrictEqual(paths(w), ['/api/motion/file', '/api/motion/file', '/api/motion/prepare'])
    same(w.log.api[0].body, {kind: 'image', data: 'AQID'})
    same(w.log.api[2].body, {image_ids: ['image-id'], video_id: 'video-id', seconds: 6, width: 1080, height: 1920, consent: true})
    assert.ok(w.log.api.every(x => x.ms === 300000))
    assert.strictEqual(w.run('MO.jobs[0].id'), 'j1')
  },
  async landscape_files_are_cropped_and_sent() {
    for (const [w0, h0] of [[1280, 720], [1920, 1080], [1080, 1350]]) {
      const w = world(); w.view(); await settle(); w.log.api.length = 0
      w.ctx.img = file('m.png'); w.ctx.vid = file('d.mp4'); w.ctx.dims = {width: w0, height: h0}
      w.run('Object.assign(moState(), {consent: true, images: [img], video: vid, seconds: 6}, dims)')
      await w.run('moPrepare()')
      assert.ok(paths(w).includes('/api/motion/prepare'), String([w0, h0]))   // 가운데를 잘라 9:16 으로 보낸다
      assert.strictEqual(w.log.api[w.log.api.length - 1].body.width, w0, String([w0, h0]))
    }
  },
  async unreadable_size_is_refused() {
    const w = world(); w.view(); await settle(); w.log.api.length = 0
    w.ctx.img = file('m.png'); w.ctx.vid = file('d.mp4')
    w.run('Object.assign(moState(), {consent: true, images: [img], video: vid, seconds: 6, width: null, height: null})')
    await w.run('moPrepare()')
    assert.deepStrictEqual(w.log.api, []); assert.ok(w.run('MO.error').includes('화면 크기'))
  },
  async link_must_be_vertical() {
    for (const [w0, h0, ok] of [[1280, 720, false], [null, null, false], [720, 1280, true]]) {
      const w = world(); w.view(); await settle(); w.log.api.length = 0
      w.ctx.img = file('m.png'); w.ctx.dims = {width: w0, height: h0}
      w.run('Object.assign(moState(), {consent: true, images: [img], link: "https://cdn.example.com/a.mp4"}, dims)')
      await w.run('moPrepare()')
      assert.strictEqual(paths(w).includes('/api/motion/prepare'), ok, String([w0, h0]))
      if (!ok) assert.ok(w.run('MO.error').includes('링크'), String([w0, h0]))
    }
  },
  async link_is_sent_instead_of_a_video_file() {
    const w = world(); w.view(); await settle(); w.log.api.length = 0
    w.ctx.img = file('m.png')
    w.run('Object.assign(moState(), {consent: true, images: [img], link: " https://cdn.example.com/a.mp4 ", width: 720, height: 1280})')
    await w.run('moPrepare()')
    assert.deepStrictEqual(paths(w), ['/api/motion/file', '/api/motion/prepare'])
    same(w.log.api[1].body, {image_ids: ['image-id'], link: 'https://cdn.example.com/a.mp4', width: 720, height: 1280, consent: true})
  },
  async two_photos_are_sent_together() {
    const w = world(); w.view(); await settle(); w.log.api.length = 0
    w.ctx.a = file('a.png'); w.ctx.b = file('b.png'); w.ctx.vid = file('d.mp4')
    w.run('Object.assign(moState(), {consent: true, images: [a, b], video: vid, seconds: 5, width: 1080, height: 1920})')
    await w.run('moPrepare()')
    assert.deepStrictEqual(paths(w), ['/api/motion/file', '/api/motion/file', '/api/motion/file', '/api/motion/prepare'])
    same(w.log.api[3].body.image_ids, ['image-id', 'image-id1'])
  },
  async photos_over_10mb_in_total_send_nothing() {
    const w = world(); w.view(); await settle(); w.log.api.length = 0
    w.ctx.a = file('a.png', 6 * 1048576); w.ctx.b = file('b.png', 6 * 1048576); w.ctx.vid = file('d.mp4')
    w.run('Object.assign(moState(), {consent: true, images: [a, b], video: vid, seconds: 5, width: 1080, height: 1920})')
    await w.run('moPrepare()')
    assert.deepStrictEqual(w.log.api, []); assert.ok(w.run('MO.error').includes('합쳐 10MB'), w.run('MO.error'))
  },
  async photo_picker_takes_several_files() {
    const w = world(); const v = w.view(); await settle()
    const [input] = all(v, x => x.attrs && x.attrs.id === 'f-mo-image'); assert.strictEqual(input.attrs.multiple, true)
    await input.attrs.onchange({target: {files: [file('a.png', 1048576), file('b.png', 2 * 1048576)]}}); await settle()
    assert.strictEqual(w.run('MO.images.length'), 2)
    assert.ok(text(w.view()).includes('사진 2장 (합계 3.0MB): a.png, b.png'), text(w.view()))
  },
  async picking_one_photo_at_a_time_adds_them() {
    const w = world(); w.view(); await settle()
    const pick = async f => { const [input] = all(w.view(), x => x.attrs && x.attrs.id === 'f-mo-image'); await input.attrs.onchange({target: {files: [f], value: 'x'}}); await settle() }
    await pick(file('a.png', 1048576)); await pick(file('b.png', 1048576)); await pick(file('a.png', 1048576))   // 같은 사진은 한 번만
    assert.strictEqual(w.run('MO.images.map(f => f.name).join()'), 'a.png,b.png')
    await pick(file('big.png', 9 * 1048576))   // 합계가 넘으면 더하지 않고 알려 준다
    assert.strictEqual(w.run('MO.images.map(f => f.name).join()'), 'a.png,b.png'); assert.ok(w.run('MO.error').includes('합쳐 10MB'))
    await click(buttons(w.view(), '사진 모두 빼기')[0]); await settle()
    assert.strictEqual(w.run('MO.images.length'), 0)
  },
  async each_photo_has_its_own_remove_button() {
    const w = world(); w.view(); await settle()
    w.ctx.a = file('a.png', 1048576); w.ctx.b = file('b.png', 1048576); w.run('moState().images = [a, b]')
    const x = all(w.view(), n => n.tag === 'button' && n.attrs['aria-label'] === 'a.png 빼기')
    assert.strictEqual(x.length, 1); assert.strictEqual(text(x[0]), '×')
    await click(x[0]); await settle()
    assert.strictEqual(w.run('MO.images.map(f => f.name).join()'), 'b.png')
  },
  async several_photos_offer_only_two_character_mode() {
    const w = world({jobs: [{...JOB, images: 2}]}); const v = w.view(); await settle()
    assert.ok(!radios(v).some(r => r.attrs.value.startsWith('kling|')))
    assert.strictEqual(radios(v).length, 8)
  },
  async ready_card_shows_balance_and_estimate() {
    const w = world({jobs: [JOB]}); const v = w.view(); await settle()
    assert.ok(text(v).includes('지금 크레딧 1200 · 고른 모델 예상 약 20'), text(v))
    // 모델마다 화질별 크레딧을 숫자와 힉스필드 크레딧 아이콘으로 보여 준다(기본은 두 캐릭터 함께 480p)
    same(radios(v).map(r => r.attrs.value), ['genjutsu|480p', 'genjutsu|720p', 'genjutsu_lite|480p', 'genjutsu_lite|720p', 'kling|720p', 'kling|1080p',
      'seedance|480p', 'seedance|720p', 'seedance_flash|480p', 'seedance_flash|720p'])
    assert.strictEqual(radios(v).find(r => r.attrs.checked).attrs.value, 'genjutsu|480p')
    const costs = all(v, x => x.attrs.class === 'mo-cost')
    same(costs.map(c => text(c).trim()), ['20', '42', '6', '12', '12', '18', '23', '51', '15', '36'])
    assert.ok(costs.every(c => all(c, x => x.attrs.class === 'hf-credit').length === 1))
    assert.ok(!/토큰|✨/.test(text(v)))
    // 고르는 칸 위에 아이콘 설명
    const [legend] = all(v, x => x.attrs.class === 'mo-legend')
    assert.ok(all(legend, x => x.attrs.class === 'hf-credit').length === 1 && text(legend).includes('힉스필드 크레딧'), text(legend))
    for (const name of ['Genjutsu', 'Genjutsu Lite', 'Kling 3.0', 'Seedance 2.5', 'Seedance 2.5 Flash']) assert.ok(text(v).includes(name), name)
    // 9:16 을 지키려고 배경은 참고 영상으로 고정한다(고르는 칸 없음)
    assert.ok(text(v).includes('세로 9:16'))
    assert.ok(!/\bnull\b|undefined/.test(text(v)), text(v))
  },
  async request_box_says_when_the_model_ignores_it() {
    const w = world({jobs: [JOB]}); const v = w.view(); await settle()
    const [box] = all(v, x => x.tag === 'textarea'); assert.strictEqual(box.attrs.id, 'f-mo-prompt-j1'); assert.strictEqual(box.attrs.maxlength, 500)
    assert.ok(text(v).includes('지금 고른 모델은 요청사항을 쓰지 않아요'))
    await choose(w.view(), 'seedance|480p')
    assert.ok(!text(w.view()).includes('지금 고른 모델은 요청사항을 쓰지 않아요'))
  },
  async seedance_sends_the_request_text() {
    const w = world({jobs: [JOB], answer: {'/api/motion/confirm': {job: {...JOB, state: 'running', request_id: 'r'}}}}); w.view(); await settle()
    await choose(w.view(), 'seedance_flash|720p')
    all(w.view(), x => x.tag === 'textarea')[0].attrs.oninput({target: {value: '밤 축제 배경으로'}})
    assert.ok(text(w.view()).includes('고른 모델 예상 약 36'))
    await click(buttons(w.view(), '영상 만들기')[0]); await settle()
    same(w.log.api.find(x => x.path === '/api/motion/confirm').body, {id: 'j1', model: 'seedance_flash', resolution: '720p', scene: 'video', prompt: '밤 축제 배경으로'})
    assert.ok(w.log.confirms[0].includes('(Seedance 2.5 Flash) · 720p · 예상 약 36크레딧') && w.log.confirms[0].includes('밤 축제 배경으로'), w.log.confirms[0])
  },
  async request_text_is_not_sent_to_models_that_ignore_it() {
    const w = world({jobs: [JOB], answer: {'/api/motion/confirm': {job: {...JOB, state: 'running', request_id: 'r'}}}}); w.view(); await settle()
    all(w.view(), x => x.tag === 'textarea')[0].attrs.oninput({target: {value: '밤 배경'}})
    await click(buttons(w.view(), '영상 만들기')[0]); await settle()
    same(w.log.api.find(x => x.path === '/api/motion/confirm').body, {id: 'j1', model: 'genjutsu', resolution: '480p', scene: 'video'})
  },
  async cancelling_the_question_sends_nothing() {
    const w = world({jobs: [JOB], ok: false}); w.view(); await settle()
    await click(buttons(w.view(), '영상 만들기')[0]); await settle()
    assert.strictEqual(w.log.confirms.length, 1); assert.ok(!paths(w).includes('/api/motion/confirm'))
  },
  async making_sends_once_even_with_two_clicks() {
    const w = world({jobs: [JOB], answer: {'/api/motion/confirm': {job: {...JOB, state: 'running', request_id: 'r'}}}}); w.view(); await settle()
    const [make] = buttons(w.view(), '영상 만들기')
    await Promise.all([click(make), click(make)]); await settle()
    const sent = w.log.api.filter(x => x.path === '/api/motion/confirm')
    assert.strictEqual(sent.length, 1); same(sent[0].body, {id: 'j1', model: 'genjutsu', resolution: '480p', scene: 'video'})
    assert.ok(w.log.confirms[0].includes('두 캐릭터 함께 (Genjutsu) · 480p · 예상 약 20크레딧'), w.log.confirms[0])
    assert.strictEqual(w.run('MO.jobs[0].state'), 'running'); assert.ok(w.log.timers > 0)   // 만드는 중이면 상태를 다시 묻는다
  },
  async choosing_one_character_sends_kling() {
    const w = world({jobs: [JOB], answer: {'/api/motion/confirm': {job: {...JOB, state: 'running', request_id: 'r'}}}}); const v = w.view(); await settle()
    await choose(v, 'kling|1080p')
    assert.ok(text(w.view()).includes('고른 모델 예상 약 18'))
    await click(buttons(w.view(), '영상 만들기')[0]); await settle()
    same(w.log.api.find(x => x.path === '/api/motion/confirm').body, {id: 'j1', model: 'kling', resolution: '1080p', scene: 'video'})
  },
  async unknown_card_has_no_way_to_send_again() {
    const w = world({jobs: [{...JOB, state: 'unknown'}]}); w.view(); await settle(); const v = w.view()
    assert.ok(text(v).includes('접수됐는지 알 수 없어요. 힉스필드의 생성 내역을 먼저 확인하세요. 다시 만들면 크레딧이 두 번 나갈 수 있어요.'))
    assert.deepStrictEqual(buttons(v, '영상 만들기'), []); assert.deepStrictEqual(buttons(v, '다시'), [])
  },
  async completed_card_plays_the_video() {
    const url = 'https://cdn.example.com/out.mp4'
    const w = world({jobs: [{...JOB, state: 'completed', video_url: url}]}); w.view(); await settle()
    const [video] = all(w.view(), x => x.tag === 'video'); assert.strictEqual(video.attrs.src, url)
    assert.strictEqual(buttons(w.view(), '유튜브에 올리기').length, 1)
  },
  async error_is_shown_and_list_reloaded() {
    const w = world({jobs: [JOB], answer: {'/api/motion/confirm': new Error('만들고 있는 영상이 있어요.')}}); w.view(); await settle()
    await click(buttons(w.view(), '영상 만들기')[0]); await settle()
    assert.ok(text(w.view()).includes('만들고 있는 영상이 있어요.')); assert.strictEqual(paths(w).filter(x => x === '/api/motion/list').length, 2)
  },
}

;(async () => {
  let failed = 0
  for (const [name, test] of Object.entries(tests)) {
    try { await test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n')[0]) }
  }
  process.exit(failed ? 1 : 0)
})()
