// 내 기획안(myplans_v06.js): 맨 위 검색, 연도 버튼(최근 4년 + 이전 연도 목록), 고른 연도의 기획안만 보여 주는지 본다.
// 화면 도우미는 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../myplans_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], value: attrs.value, append(...c) { this.children.push(...c.flat(Infinity).filter(x => x != null && x !== false)) }, replaceChildren(...c) { this.children = []; this.append(...c) }, isConnected: true}
  n.append(...children)
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join('') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const cls = (b, c) => String(b.attrs.class || '').split(' ').includes(c)

const plan = (id, year, title, owner, {final = false, note = '', org = 'daegu'} = {}) =>
  ({id, year, title, org_id: org, owner_name: owner, author_name: owner, mine: true, owner_active: true, versions: [{id: id + 'v', number: 1, state: 'saved', note, final}]})
const PLANS = [plan('a', 2027, '2027 대구 여름 축제', '김승희'), plan('b', 2027, '2027 치맥 연계안', '박지민', {note: '상권 연계 추가'}),
  plan('c', 2026, '2026 대구 여름 축제', '김승희', {final: true}), plan('d', 2025, '2025 수성못 야간 축제', '이하늘'),
  plan('e', 2024, '2024 치맥 홍보안', '박지민', {final: true}), plan('f', 2023, '2023 동성로 축제', '김승희'), plan('g', 2022, '2022 대구 여름 축제', '이하늘')]

function world(data = {plans: PLANS}) {
  const ctx = {console, Promise, S: {w: {source: null}, status: {orgs: [{id: 'daegu', name: '대구시청'}, {id: 'dgfca', name: '진흥원'}]}}, el: node,
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    p: (t, c) => node('p', {class: c}, t), heading: (t, d) => node('header', {}, node('h1', {}, t), node('p', {}, d)),
    planCard: pl => node('section', {class: 'card plan-card', 'data-id': pl.id}, pl.title), saveVersion: () => {}, newWork: () => {}, feedback: () => {},
    isAgency: () => !!data.agency, agencyPanel: () => node('section', {class: 'card agency-panel'}, '외주업체 초대'),
    api: url => url === '/api/plans' ? Promise.resolve(data) : Promise.reject(new Error(url))}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {ctx, run: c => vm.runInContext(c, ctx)}
}
const settle = () => new Promise(r => setImmediate(r))
const shown = v => all(v, x => cls(x, 'plan-card')).map(x => x.attrs['data-id'])
const yearButtons = v => all(v, x => cls(x, 'plan-years')).flatMap(t => all(t, x => x.tag === 'button'))
const older = v => all(v, x => x.tag === 'select' && cls(x, 'plan-older'))[0]
const search = v => all(v, x => x.tag === 'input' && cls(x, 'plan-search'))[0]
const type = (v, q) => { const s = search(v); s.value = q; s.attrs.oninput({target: s}) }
async function open(w) { const v = w.run('myPlans()'); await settle(); await settle(); return v }

const tests = {
  async years_newest_first_with_counts_and_star() {
    const w = world(); const ys = [...w.ctx.planYears(PLANS, '')].map(y => [y.year, y.count, y.final])
    assert.deepStrictEqual(ys, [[2027, 2, false], [2026, 1, true], [2025, 1, false], [2024, 1, true], [2023, 1, false], [2022, 1, false]])
  },
  async latest_year_first_and_four_buttons() {
    const v = await open(world())
    assert.deepStrictEqual(yearButtons(v).map(text), ['2027 (2)', '2026 (1) ★', '2025 (1)', '2024 (1) ★'])
    assert.strictEqual(yearButtons(v)[0].attrs['aria-selected'], 'true')
    assert.deepStrictEqual(shown(v), ['a', 'b'], '처음에는 가장 최근 연도만')
    assert.deepStrictEqual(all(older(v), x => x.tag === 'option').map(text), ['이전 연도 (2)', '2023 (1)', '2022 (1)'])
  },
  async pick_a_year_or_an_older_year() {
    const v = await open(world())
    yearButtons(v)[1].attrs.onclick(); assert.deepStrictEqual(shown(v), ['c'])
    const s = older(v); s.value = '2022'; s.attrs.onchange({target: s}); assert.deepStrictEqual(shown(v), ['g'])
  },
  async search_moves_to_a_year_with_results() {
    const v = await open(world()); yearButtons(v)[1].attrs.onclick()   // 2026 을 보고 있다가
    type(v, '치맥')
    assert.deepStrictEqual(yearButtons(v).map(text), ['2027 (1)', '2026 (0) ★', '2025 (0)', '2024 (1) ★'])
    assert.deepStrictEqual(shown(v), ['b'], '결과가 있는 가장 최근 연도로 옮긴다')
    assert.ok(cls(yearButtons(v)[1], 'is-empty'), '결과 없는 연도는 흐리게')
    assert.ok(text(v).includes('"치맥" 찾은 결과 2개'))
  },
  async search_matches_owner_and_version_note() {
    const w = world(); assert.ok(w.ctx.planMatch(PLANS[1], '상권'), '버전 메모'); assert.ok(w.ctx.planMatch(PLANS[3], '이하늘'), '담당자')
    assert.ok(!w.ctx.planMatch(PLANS[0], '치맥'))
    const v = await open(w); type(v, '이하늘'); assert.deepStrictEqual(shown(v), ['d'])
    type(v, ''); assert.deepStrictEqual(shown(v), ['d'], '검색을 지우면 보던 연도 그대로')
  },
  async no_result_and_empty() {
    const v = await open(world()); type(v, '없는말'); assert.deepStrictEqual(shown(v), []); assert.ok(text(v).includes('찾은 기획안이 없어요'))
    const e = await open(world({plans: []})); assert.ok(text(e).includes('저장한 기획안이 아직 없어요')); assert.strictEqual(yearButtons(e).length, 0)
  },
  async owner_sees_org_groups_inside_the_year() {
    const plans = [plan('x', 2027, '시청안', '가', {org: 'daegu'}), plan('y', 2027, '진흥원안', '나', {org: 'dgfca'})]
    const v = await open(world({plans, people: []}))
    assert.deepStrictEqual(all(v, x => x.tag === 'h2').map(text).filter(t => t !== '지금 작업 중인 내용'), ['대구시청', '진흥원'])
  },
}

;(async () => {
  let failed = 0
  for (const [name, fn] of Object.entries(tests)) {
    try { await fn(); console.log('ok', name) } catch (e) { failed++; console.log('FAIL', name, e.message) }
  }
  process.exit(failed ? 1 : 0)
})()
