// 굿즈 시안 화면(goods_v06.js): 실물 시안을 먼저 끝난 것부터 보여 주기, 진행 표시, 한 장만 다시 만들기.
// 화면 도우미는 app_v06.js 대신 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../goods_v06.js', 'utf8')
const choice = fs.readFileSync(__dirname + '/../ai_choice_v06.js', 'utf8')
const docs = fs.readFileSync(__dirname + '/../docs_v06.js', 'utf8')   // 공용 기다림 표시(waitBox)

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], textContent: '', isConnected: true, style: {setProperty() {}}, classList: {add() {}, remove() {}, contains: () => false},
    setAttribute(k, v) { this.attrs[k] = String(v) }, querySelectorAll: () => [], addEventListener() {}, append(...c) { this.children.push(...c) }, replaceChildren(...c) { this.children = c }}
  n.append(...children.flat(Infinity).filter(x => x != null && x !== false))
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? (n.textContent || '') + ' ' + n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const buttons = (n, label) => all(n, x => x.tag === 'button' && text(x).includes(label))
const DESIGN = (id, photo) => ({id, item: 'keyring', item_name: '아크릴 키링', concept: '사투리', selected: false, who: 'both', pose: '', pose_names: [], photo})

function world({photoMode = true} = {}) {
  const log = {api: [], loads: 0}
  const ctx = {
    console, setTimeout: () => 1, clearTimeout() {}, setInterval: () => 1, clearInterval() {}, Date, Math, matchMedia: () => ({matches: false}),
    S: {page: 'goodsdesign', user: {id: 1}, w: {plan: {concept: '사투리'}, conditions: {}}},
    el: node, p: (t, c = '') => node('p', {class: c}, t), heading: (t, d) => node('div', {}, node('h1', {}, t), d),
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    render() {}, feedback() {}, confirm: () => true, route() {}, saveFile() {}, document: {createElement: () => ({click() {}})}, URL: {createObjectURL: () => ''},
    designs: [DESIGN('a', true), DESIGN('b', false)],
  }
  ctx.api = async (path, body) => {
    log.api.push({path, body})
    if (path === '/api/goods/list') { log.loads++; return {items: {keyring: '아크릴 키링'}, groups: {}, designs: ctx.designs, enabled: true} }
    if (path === '/api/goods/design' && !body.redo) { vm.runInContext('AIC', ctx).onProgress?.({done: 1, total: 2, ids: ['n1']}); log.loadsAtProgress = log.loads; return {designs: [{id: 'n1'}, {id: 'n2'}]} }
    if (path === '/api/goods/design' && body.redo) return {designs: [{id: 'r1'}]}
    return {}
  }
  vm.createContext(ctx); vm.runInContext(choice, ctx); vm.runInContext(docs, ctx); vm.runInContext(code, ctx)
  const AIC = vm.runInContext('AIC', ctx)   // const 라 전역 속성이 아니다
  AIC.info = {allowed: true, options: [{id: 'claude', connected: true}, {id: 'gpt', connected: true, ...(photoMode ? {via: 'subscription'} : {})}], limit: 10, remaining: 10}
  AIC.picked = ['gpt']
  return {log, ctx, run: c => vm.runInContext(c, ctx)}
}

const tests = {
  async my_chatgpt_is_not_called_paid() {
    const w = world()
    const t = text(w.run('goodsDesign()'))
    assert.ok(t.includes('내 ChatGPT 계정'), t); assert.ok(!t.includes('GPT(유료)'), t)
  },
  async gpt_limit_reason_is_shown_when_quick_draft_stays() {
    const w = world(); const said = []
    w.ctx.feedback = m => said.push(m)
    const api = w.ctx.api
    w.ctx.api = async (path, body) => path === '/api/goods/design' ? {designs: [{id: 'n1', quick: true, gpt_error: 'ChatGPT 그림 사용 한도가 찼어요. 약 19분 뒤 다시 만들 수 있어요.'}]} : api(path, body)
    await w.run('goodsMake()')
    assert.ok(said.some(m => m.includes('19분')), said.join(' | '))
  },
  async progress_loads_finished_design_right_away() {
    const w = world()
    await w.run('goodsLoad()'); const before = w.log.loads
    await w.run('goodsMake()')
    assert.strictEqual(w.log.loadsAtProgress, before + 1)   // 첫 시안이 끝나자마자 목록을 다시 읽는다
    assert.strictEqual(w.run('AIC.onProgress'), null)        // 끝나면 진행 알림을 끊는다
  },
  async progress_panel_shows_steps_and_count() {
    const w = world()
    w.run("GOODS.busy = true; GOODS.progress = {done: 1, total: 2}; GOODS.started = Date.now() - 20000")
    const t = text(w.run('goodsDesign()'))
    assert.ok(t.includes('1/2'), t); assert.ok(t.includes('공식 시트'), t); assert.ok(/\d+초/.test(t), t)
  },
  async runners_play_while_waiting() {
    const w = world()
    w.run("GOODS.busy = true; GOODS.progress = {done: 0, total: 2}; GOODS.started = Date.now()")
    const view = w.run('goodsDesign()')
    const stage = all(view, x => (x.attrs.class || '').split(' ').includes('run-stage'))
    assert.strictEqual(stage.length, 1)
    assert.strictEqual(stage[0].attrs['aria-hidden'], 'true')          // 꾸밈이라 화면 읽기 프로그램은 건너뛴다
    const srcs = all(stage[0], x => (x.attrs.class || '').split(' ').includes('run-frames')).map(f => all(f, x => x.tag === 'img')[0].attrs.src)   // 달리기 그림(우주선 그림은 따로)
    assert.deepStrictEqual(srcs, ['assets_v06/run/daekimi_run_sprite.png', 'assets_v06/run/oejimong_run_sprite.png'])   // 6동작 달리기 그림
    const frames = all(stage[0], x => (x.attrs.class || '').split(' ').includes('run-frames'))
    assert.strictEqual(frames.length, 2)                                // 한 칸씩 넘기는 창
    w.run('GOODS.busy = false')
    assert.strictEqual(all(w.run('goodsDesign()'), x => (x.attrs.class || '').includes('run-stage')).length, 0)
  },
  async runners_also_while_redoing_one() {
    const w = world(); await w.run('goodsLoad()')
    w.run("GOODS.redoing = 'a'; GOODS.started = Date.now()")
    const t = text(w.run('goodsDesign()'))
    assert.ok(t.includes('다시 만드는 중'), t)
    assert.strictEqual(all(w.run('goodsDesign()'), x => (x.attrs.class || '').includes('run-stage')).length, 1)
  },
  async redo_only_for_photo_designs() {
    const w = world(); await w.run('goodsLoad()')
    const view = w.run('goodsDesign()')
    const redo = buttons(view, '이 시안만 다시 만들기')
    assert.strictEqual(redo.length, 1)                      // 실물 시안(a)에만 있다
    await redo[0].attrs.onclick()
    const sent = w.log.api.filter(x => x.path === '/api/goods/design')
    assert.strictEqual(sent.length, 1); assert.strictEqual(sent[0].body.redo, 'a')
  },
  async free_mode_also_shows_the_wait_panel() {
    const w = world({photoMode: false})          // 배포 사이트(기관 API·무료 그림)에서도 같은 기다림 표시
    w.run("GOODS.busy = true; GOODS.started = Date.now()")
    const view = w.run('goodsDesign()')
    assert.strictEqual(all(view, x => (x.attrs.class || '').includes('run-stage')).length, 1)
    assert.strictEqual(all(view, x => x.attrs.role === 'progressbar').length, 1)
  },
  async no_redo_without_photo_mode() {
    const w = world({photoMode: false}); await w.run('goodsLoad()')
    assert.strictEqual(buttons(w.run('goodsDesign()'), '이 시안만 다시 만들기').length, 0)
  },
}

;(async () => {
  let failed = 0
  for (const [name, test] of Object.entries(tests)) {
    try { await test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n')[0]) }
  }
  process.exit(failed ? 1 : 0)
})()
