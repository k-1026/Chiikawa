// 왼쪽 메뉴(nav_v06.js): 영역 아래에 그 영역의 단계가 순서대로 보이는지 본다.
// 화면 도우미와 단계 정보는 app_v06.js·marketing_v06.js 대신 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../nav_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], append(...c) { this.children.push(...c) }}
  n.append(...children.flat(Infinity).filter(x => x != null && x !== false))
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const buttons = list => [...list].flatMap(n => all(n, x => x.tag === 'button'))
const cls = (b, c) => String(b.attrs.class || '').split(' ').includes(c)

const PLAN_STEPS = [{label: '양식 선택', hint: '기본 / 우리 기관 양식', pages: [['template', '양식 선택']]},
  {label: '조건·기획봇', hint: '조건 저장 후 대화', pages: [['chat', '기획봇'], ['conditions', '조건']]},
  {label: '굿즈 시안', hint: '품목 고르고 시안 선택', pages: [['goodsdesign', '굿즈 시안']]},
  {label: '최종 기획안', hint: '미리보기·수정·저장', pages: [['final', '최종 기획안'], ['plan', '내용 고치기']]}]
const MKT = [{label: '만들 것 고르기', hint: '영상 · 캐러셀', pages: [['mktstart', '만들 것 고르기']]},
  {label: '만들기', hint: '트렌드 분석 · AI 제작', pages: [['refs', '쇼츠·릴스 영상'], ['insta', '인스타그램']]},
  {label: '올리기', hint: '유튜브 업로드 · 내려받기', pages: [['upload', '업로드']]}]

function world(page, {max = 2, done = false} = {}) {
  const routes = []
  const stepOf = p => PLAN_STEPS.findIndex(s => s.pages.some(([id]) => id === p)) + 1
  const ctx = {console, S: {page}, el: node, route: p => routes.push(p),
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    PLAN_STEPS, stepOf, flowStep: () => max, flowDone: () => done, entryPage: () => 'chat', mktSteps: () => MKT,
    areaOf: p => p === 'home' ? 'home' : ['refs', 'upload', 'insta', 'mktmine', 'mktstart', 'motion'].includes(p) ? 'mkt' : 'plan'}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {routes, nav: () => vm.runInContext('navFlow()', ctx)}
}
const click = b => b.attrs.onclick()
const find = (list, label) => buttons(list).find(b => text(b).includes(label))

const tests = {
  areas_stay_as_before() {
    const w = world('chat'); const areas = buttons(w.nav()).filter(b => cls(b, 'nav-button'))
    assert.deepStrictEqual(areas.map(text), ['홈', '축제 기획 AI', 'SNS 마케팅 AI'])
    assert.deepStrictEqual(areas.map(b => b.attrs['aria-current']), [false, 'page', false])
    areas.forEach(click); assert.deepStrictEqual(w.routes, ['home', 'chat', 'mktstart'])
  },
  plan_steps_in_order_under_planning() {
    const w = world('chat'); const [, plan] = w.nav()
    assert.deepStrictEqual(all(plan, x => x.tag === 'b').map(text), ['양식 선택', '조건·기획봇', '굿즈 시안', '최종 기획안'])
    assert.ok(text(plan).includes('내 기획안'))
  },
  current_done_and_locked_steps() {
    const w = world('chat', {max: 2}); const steps = buttons(w.nav()).filter(b => cls(b, 'nav-step') && !cls(b, 'nav-sub'))
    const [one, two, three] = steps
    assert.ok(text(one).includes('✓'), '끝낸 단계는 ✓')
    assert.strictEqual(two.attrs['aria-current'], 'step')
    assert.strictEqual(three.attrs.disabled, true)
    assert.ok(text(three).includes('앞 단계를 마치면 열려요'))
    click(one); assert.deepStrictEqual(w.routes, ['template'])
  },
  marketing_steps_and_making_pages() {
    const w = world('insta'); const [, , mkt] = w.nav()
    assert.deepStrictEqual(all(mkt, x => x.tag === 'b').map(text), ['만들 것 고르기', '만들기', '올리기'])
    const making = find([mkt], '트렌드 분석'); assert.strictEqual(making.attrs['aria-current'], 'step')
    const insta = find([mkt], '인스타그램'); assert.strictEqual(insta.attrs['aria-current'], 'page')
    click(find([mkt], '쇼츠·릴스 영상')); click(find([mkt], '내 결과물')); assert.deepStrictEqual(w.routes, ['refs', 'mktmine'])
  },
  my_plans_marked_when_open() {
    const w = world('myplans'); assert.strictEqual(find(w.nav(), '내 기획안').attrs['aria-current'], 'page')
  },
}

let failed = 0
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log('ok', name) } catch (e) { failed++; console.log('FAIL', name, e.message) }
}
process.exit(failed ? 1 : 0)
