// 내 작업(mywork_v06.js): 내가 만든 기획안·굿즈 시안·영상을 최근 순서로 한곳에 모아 보여 주는지 본다.
// 화면 도우미는 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../mywork_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], append(...c) { this.children.push(...c.flat(Infinity).filter(x => x != null && x !== false)) }, replaceChildren(...c) { this.children = []; this.append(...c) }, isConnected: true}
  n.append(...children)
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const cls = (b, c) => String(b.attrs.class || '').split(' ').includes(c)

const DAY = 86400
const PLANS = {plans: [
  {id: 'p1', title: '2027 대구 여름 축제', mine: true, versions: [{id: 'v1', number: 1, state: 'saved', updated_at: 10 * DAY, final: false}, {id: 'v2', number: 2, state: 'draft', updated_at: 30 * DAY, final: false}]},
  {id: 'p2', title: '다른 사람 기획안', mine: false, versions: [{id: 'v9', number: 1, state: 'saved', updated_at: 40 * DAY, final: true}]}]}
const GOODS = {designs: [{id: 'g1', item_name: '키링', concept: '여름밤', selected: true, created_at: 20 * DAY}]}
const JOBS = [{id: 'j1', state: 'completed', character: 'daekimi', festival_name: '대구 여름 축제', at: 25 * DAY, video_url: 'https://example.test/v.mp4'},
  {id: 'j2', state: 'in_progress', character: 'both', festival_name: '', at: 5 * DAY}]

const MOTION = [{id: 'm1', state: 'completed', at: 28 * DAY, seconds: 8.2, video_url: 'https://example.test/m.mp4'}, {id: 'm2', state: 'failed', at: 2 * DAY}]
function world({current = false, plans = PLANS, goods = GOODS, jobs = JOBS, goodsFails = false, motion = null} = {}) {
  const routes = [], opened = []
  const ctx = {console, Promise, Date, S: {page: 'mywork', user: {id: 1}, w: {marketing: {jobs}}}, el: node, routes, opened,
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    p: (t, c) => node('p', {class: c}, t), heading: (t, d) => node('header', {}, node('h1', {}, t), node('p', {}, d)),
    route: p => routes.push(p), openVersion: (v, mine) => opened.push([v.id, mine]), entryPage: () => 'chat', flowStep: () => 3,
    hasWork: () => current, mktMotionOn: () => motion !== null, mktName: id => ({daekimi: '대키미', both: '둘 다'})[id] || id, feedback: () => {},
    api: url => url === '/api/plans' ? Promise.resolve(plans) : url === '/api/goods/list' ? (goodsFails ? Promise.reject(new Error('x')) : Promise.resolve(goods)) : url === '/api/motion/list' && motion !== null ? Promise.resolve({jobs: motion}) : Promise.reject(new Error(url))}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {ctx, routes, opened, run: c => vm.runInContext(c, ctx)}
}
const settle = () => new Promise(r => setImmediate(r))
const rows = view => all(view, x => cls(x, 'work-row'))

const tests = {
  async challenge_videos_are_listed_on_my_computer() {
    // 내 컴퓨터(시뮬레이션)에서 만든 마스코트 챌린지 영상도 영상 목록에 함께 보인다
    const w = world({motion: MOTION}); const view = w.run('myWork()'); await settle(); await settle()
    const t = text(view)
    assert.ok(t.includes('영상 4'), t)
    assert.ok(t.includes('마스코트 챌린지 영상'), t)
    const items = w.ctx.workItems({plans: [], goods: [], jobs: [], motion: MOTION, current: null})
    assert.strictEqual(JSON.stringify(items.map(i => [i.kind, i.act])), JSON.stringify([['video', 'motion'], ['video', 'motion']]))
    const acts = w.ctx.workActions(items[0], true); acts[0].attrs.onclick(); assert.strictEqual(w.routes.join(), 'motion')
    assert.ok(acts.some(a => a.attrs.href === 'https://example.test/m.mp4'), '완성된 영상은 내려받기')
  },
  async no_challenge_list_on_the_deployed_site() {
    const w = world(); const view = w.run('myWork()'); await settle(); await settle()
    assert.ok(!text(view).includes('마스코트 챌린지 영상'))
  },
  async only_my_work_newest_first() {
    const w = world(); const items = w.ctx.workItems({plans: PLANS.plans, goods: GOODS.designs, jobs: JOBS, current: null})
    assert.deepStrictEqual([...items].map(i => i.kind), ['plan', 'video', 'goods', 'video'], '최근 순서(기획 30일 > 영상 25일 > 굿즈 20일 > 영상 5일)')
    assert.ok(!items.some(i => i.title.includes('다른 사람')), '남이 담당한 기획안은 빼요')
    assert.ok(items[0].title.includes('v2'), '기획안은 가장 최근 버전')
  },
  async work_in_progress_comes_first() {
    const w = world({current: true}); const items = w.ctx.workItems({plans: PLANS.plans, goods: [], jobs: [], current: w.ctx.currentWork()})
    assert.strictEqual(items[0].act, 'continue'); assert.ok(items[0].sub.includes('3단계'))
  },
  async screen_lists_rows_with_one_dark_button() {
    const w = world({current: true}); const view = w.run('myWork()'); await settle(); await settle()
    const list = rows(view); assert.strictEqual(list.length, 5)
    const dark = all(view, x => x.tag === 'button' && cls(x, 'button') && !cls(x, 'secondary'))
    assert.deepStrictEqual(dark.map(text), ['이어하기'], '진한 버튼은 맨 위 이어하기 하나')
    dark[0].attrs.onclick(); assert.deepStrictEqual(w.routes, ['chat'])
  },
  async filter_by_kind_with_counts() {
    const w = world(); const view = w.run('myWork()'); await settle(); await settle()
    const tabs = all(view, x => cls(x, 'work-filter')).flatMap(t => all(t, x => x.tag === 'button'))
    assert.deepStrictEqual(tabs.map(text), ['전체 4', '기획안 1', '굿즈 시안 1', '영상 2'])
    tabs[3].attrs.onclick(); assert.strictEqual(rows(view).length, 2); assert.ok(rows(view).every(r => text(r).includes('영상')))
  },
  async actions_open_the_right_place() {
    const w = world(); const view = w.run('myWork()'); await settle(); await settle()
    const find = label => all(view, x => x.tag === 'button' && text(x) === label)
    find('이어서 작성')[0].attrs.onclick(); assert.deepStrictEqual(w.opened, [['v2', true]])
    find('버전 보기')[0].attrs.onclick(); find('보기').forEach(b => b.attrs.onclick())
    assert.deepStrictEqual(w.routes, ['myplans', 'mktmine', 'goodsdesign', 'mktmine'])
    const down = all(view, x => x.tag === 'a' && text(x) === '내려받기'); assert.strictEqual(down.length, 1, '완성된 영상만 내려받기')
  },
  async empty_and_goods_failure() {
    const w = world({plans: {plans: []}, goodsFails: true, jobs: []}); const view = w.run('myWork()'); await settle(); await settle()
    assert.ok(text(view).includes('아직 만든 것이 없어요'))
  },
}

;(async () => {
  let failed = 0
  for (const [name, fn] of Object.entries(tests)) {
    try { await fn(); console.log('ok', name) } catch (e) { failed++; console.log('FAIL', name, e.message) }
  }
  process.exit(failed ? 1 : 0)
})()
