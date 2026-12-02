// 메뉴(nav_v06.js): 위쪽은 영역, 왼쪽은 고른 영역의 단계, 본문 위에는 지금 위치(경로)를 보여 주는지 본다.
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
    areaOf: p => p === 'admin' ? 'admin' : p === 'home' ? 'home' : p === 'mywork' ? 'mywork' : ['refs', 'upload', 'insta', 'mktmine', 'mktstart', 'motion'].includes(p) ? 'mkt' : 'plan'}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  const run = c => vm.runInContext(c, ctx)
  return {routes, areas: () => run('navAreas()'), local: () => run('navLocal()'), crumb: () => run('navCrumb()')}
}
const click = b => b.attrs.onclick()
const find = (list, label) => buttons(list).find(b => text(b).includes(label))

const tests = {
  top_menu_has_only_the_areas() {
    const w = world('chat'); const areas = buttons(w.areas())
    assert.deepStrictEqual(areas.map(text), ['홈', '축제 기획 AI', 'SNS 마케팅 AI', '내 작업'])
    assert.ok(areas.every(b => cls(b, 'nav-button')))
    assert.deepStrictEqual(areas.map(b => b.attrs['aria-current']), [false, 'page', false, false])
    areas.forEach(click); assert.deepStrictEqual(w.routes, ['home', 'chat', 'mktstart', 'mywork'])
    assert.deepStrictEqual(buttons(world('mywork').areas()).map(b => b.attrs['aria-current']), [false, false, false, 'page'])
    assert.strictEqual(world('mywork').local(), null, '내 작업에는 왼쪽 단계 메뉴가 없다')
    assert.strictEqual(world('mywork').crumb(), null)
  },
  no_left_menu_on_home_or_admin() {
    assert.strictEqual(world('home').local(), null)
    assert.strictEqual(world('admin').local(), null)
  },
  left_menu_shows_only_the_planning_steps() {
    const w = world('chat'); const local = w.local()
    assert.deepStrictEqual(all({children: [...local]}, x => x.tag === 'b').map(text), ['양식 선택', '조건·기획봇', '굿즈 시안', '최종 기획안'])
    assert.ok(text({children: [...local]}).includes('내 기획안'))
    assert.ok(!text({children: [...local]}).includes('만들 것 고르기'), '다른 영역의 단계는 왼쪽에 없다')
  },
  current_done_and_locked_steps() {
    const w = world('chat', {max: 2}); const steps = buttons(w.local()).filter(b => cls(b, 'nav-step') && !cls(b, 'nav-sub'))
    const [one, two, three] = steps
    assert.ok(text(one).includes('✓'), '끝낸 단계는 ✓')
    assert.strictEqual(two.attrs['aria-current'], 'step')
    assert.strictEqual(three.attrs.disabled, true)
    assert.ok(text(three).includes('앞 단계를 마치면 열려요'))
    click(one); assert.deepStrictEqual(w.routes, ['template'])
  },
  left_menu_shows_marketing_steps_and_making_pages() {
    const w = world('insta'); const local = w.local()
    assert.deepStrictEqual(all({children: [...local]}, x => x.tag === 'b').map(text), ['만들 것 고르기', '만들기', '올리기'])
    assert.strictEqual(find(local, '트렌드 분석').attrs['aria-current'], 'step')
    assert.strictEqual(find(local, '인스타그램').attrs['aria-current'], 'page')
    click(find(local, '쇼츠·릴스 영상')); click(find(local, '내 결과물')); assert.deepStrictEqual(w.routes, ['refs', 'mktmine'])
  },
  my_plans_marked_when_open() {
    const w = world('myplans'); assert.strictEqual(find(w.local(), '내 기획안').attrs['aria-current'], 'page')
  },
  crumb_shows_where_you_are() {
    assert.strictEqual(world('home').crumb(), null)
    assert.strictEqual(text(world('chat').crumb()).replace(/\s+/g, ' ').trim(), '축제 기획 AI › 2단계 조건·기획봇 › 기획봇')
    assert.strictEqual(text(world('template').crumb()).replace(/\s+/g, ' ').trim(), '축제 기획 AI › 1단계 양식 선택')
    assert.strictEqual(text(world('insta').crumb()).replace(/\s+/g, ' ').trim(), 'SNS 마케팅 AI › 2단계 만들기 › 인스타그램')
    assert.strictEqual(text(world('mktmine').crumb()).replace(/\s+/g, ' ').trim(), 'SNS 마케팅 AI › 내 결과물')
    assert.strictEqual(text(world('myplans').crumb()).replace(/\s+/g, ' ').trim(), '축제 기획 AI › 내 기획안')
  },
  crumb_does_not_repeat_the_step_name() {
    // 단계 이름과 화면 이름이 같으면 한 번만: "4단계 최종 기획안 › 최종 기획안" 이 아니라 "4단계 최종 기획안"
    assert.strictEqual(text(world('final').crumb()).replace(/\s+/g, ' ').trim(), '축제 기획 AI › 4단계 최종 기획안')
    assert.strictEqual(text(world('plan').crumb()).replace(/\s+/g, ' ').trim(), '축제 기획 AI › 4단계 최종 기획안 › 내용 고치기')
  },
}

let failed = 0
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log('ok', name) } catch (e) { failed++; console.log('FAIL', name, e.message) }
}
process.exit(failed ? 1 : 0)
