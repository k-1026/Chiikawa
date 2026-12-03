// 내 기획안(myplans_v06.js): 맨 위 검색, 연도 버튼(최근 4년 + 이전 연도 목록), 고른 연도의 기획안만 보여 주는지 본다.
// 화면 도우미는 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../myplans_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], value: attrs.value, append(...c) { this.children.push(...c.flat(Infinity).filter(x => x != null && x !== false)) }, replaceChildren(...c) { this.children = []; this.append(...c) }, isConnected: true, focus() {}}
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

// 버전 나란히 비교: 어디가 어떻게 다른지 위에 짧게 모아 보여 주고, 칸 안에서는 다른 문장만 색으로 표시한다
const plain = v => JSON.parse(JSON.stringify(v))
Object.assign(tests, {
  compare_diff_finds_changed_sentences() {
    const w = world()
    const ops = plain(w.ctx.cmpDiff('가는 좋다. 나는 크다. 다는 작다.', '가는 좋다. 라는 새롭다. 다는 작다. 마는 끝.'))
    assert.deepStrictEqual(ops.map(o => o.t + ':' + o.s), ['same:가는 좋다.', 'del:나는 크다.', 'add:라는 새롭다.', 'same:다는 작다.', 'add:마는 끝.'])
  },
  compare_brief_is_short_and_says_what_changed() {
    const w = world(), brief = r => w.ctx.cmpBrief({label: '칸', ...r})
    assert.strictEqual(brief({left: '10월 3일', right: '10월 4~5일'}), '10월 3일 → 10월 4~5일', '짧은 칸은 바뀐 값 그대로')
    assert.ok(brief({left: '', right: '새 내용'}).startsWith('오른쪽에만 있어요'))
    assert.ok(brief({left: '옛 내용', right: ''}).startsWith('왼쪽에만 있어요'))
    const long = brief({left: '가는 좋다. 나는 크다. 다는 작다. 사는 길다.', right: '가는 좋다. 라는 새롭다. 다는 작다. 사는 길다. 마는 끝.'})
    assert.ok(long.includes('바뀐 문장 1') && long.includes('새 문장 1'), long)
    assert.ok(long.includes('라는 새롭다'), '처음 바뀐 곳을 짧게 보여 준다: ' + long)
    assert.ok(brief({left: 'x'.repeat(300), right: 'y'.repeat(300)}).length < 140, '길어도 한 줄로 줄인다')
    assert.strictEqual(w.ctx.cmpParts('2026 대사투! 페스티벌 개요. 둘째.').length, 2, "'대사투!' 에서 문장을 자르지 않는다")
  },
  async compare_view_lists_differences_on_top_and_marks_them_inside() {
    const v1 = {period: '10월 3일', venue: '두류공원', narr: {intro: '가는 좋다. 하나. 둘. 셋. 넷. 나는 크다.'}}
    const v2 = {period: '10월 4~5일', venue: '두류공원', narr: {intro: '가는 좋다. 하나. 둘. 셋. 넷. 라는 새롭다.'}}
    const w = world(); Object.assign(w.ctx, {LABELS: {period: '축제 기간', venue: '장소'}, NARR_BASE: [['intro', '개요']], planDate: () => '', render: () => {}, route: () => {}})
    w.ctx.api = (url, body) => Promise.resolve({plan: body.version_id === 'v1' ? v1 : v2})
    w.run(`S.template = {tables: {}, sections: [{fields: ['period', 'venue']}]}; S.compare = {plan: {id: 'p', title: '기획', versions: [{id: 'v1', number: 1, state: 'saved'}, {id: 'v2', number: 2, state: 'saved'}]}, left: 'v1', right: 'v2', only: false, cache: {}}`)
    const view = w.run('compareView()'); await settle(); await settle()
    const summary = all(view, x => cls(x, 'cmp-summary'))[0]; assert.ok(summary, '위에 다른 곳 요약')
    const items = all(summary, x => x.tag === 'button').map(text)
    assert.strictEqual(items.length, 2, '달라진 칸만: ' + items)
    assert.ok(items[0].includes('축제 기간') && items[0].includes('10월 3일 → 10월 4~5일'), items[0])
    assert.ok(items[1].includes('개요'), items[1])
    const del = all(view, x => cls(x, 'cmp-del')).map(text), add = all(view, x => cls(x, 'cmp-add')).map(text)
    assert.ok(del.includes('나는 크다.') && add.includes('라는 새롭다.'), '칸 안에서 다른 문장을 표시: ' + del + ' / ' + add)
    assert.ok(all(view, x => cls(x, 'cmp-fold')).some(x => text(x).includes('같은 문장 3개')), '같은 문장이 길게 이어지면 줄인다')
    w.run('S.w = {source: {plan_id: "p"}, plan: {}}; S.compare.right = "work"; S.w.plan = ' + JSON.stringify(v2))
    const ed = w.run('compareView()'); await settle(); await settle()
    assert.ok(all(ed, x => cls(x, 'cmp-add')).map(text).includes('라는 새롭다.'), '고칠 수 있을 때도 먼저 색 표시')
    const open = all(ed, x => x.tag === 'button' && text(x) === '이 칸 고치기'); assert.strictEqual(open.length, 2)
    const holder = all(ed, x => x.children.includes(open[0]))[0], ta = () => all(holder, x => x.tag === 'textarea')
    assert.strictEqual(ta().length, 0)
    open[0].attrs.onclick()
    assert.strictEqual(ta().length, 1, '누르면 고치는 칸이 열린다')
    let scrolled = 0; const row = all(view, x => x.attrs.id === 'cmp-row-period')[0]; row.scrollIntoView = () => scrolled++
    w.ctx.document = {getElementById: id => all(view, x => x.attrs.id === id)[0]}
    all(summary, x => x.tag === 'button')[0].attrs.onclick(); assert.strictEqual(scrolled, 1, '요약을 누르면 그 칸으로 간다')
  },
})

;(async () => {
  let failed = 0
  for (const [name, fn] of Object.entries(tests)) {
    try { await fn(); console.log('ok', name) } catch (e) { failed++; console.log('FAIL', name, e.message) }
  }
  process.exit(failed ? 1 : 0)
})()
