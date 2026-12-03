// 메뉴(nav_v06.js): 위쪽은 영역, 왼쪽은 고른 영역의 단계, 본문 위에는 지금 위치(경로)를 보여 주는지 본다.
// 화면 도우미와 단계 정보는 app_v06.js·marketing_v06.js 대신 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../nav_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], isConnected: true, append(...c) { this.children.push(...c) },
    replaceChildren(...c) { this.children = c.flat(Infinity).filter(x => x != null && x !== false) }}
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

// 접기 단추가 바꾸는 바깥 틀(#layout)과 왼쪽 메뉴의 단추 가짜
function fakeDom() {
  const classes = new Set(), toggle = {attrs: {}, textContent: '', setAttribute(k, v) { this.attrs[k] = v }}
  const layout = {classList: {toggle(c, on) { on ? classes.add(c) : classes.delete(c) }, contains: c => classes.has(c)}}
  const bg = {hidden: true, children: [], replaceChildren(...c) { this.children = c.flat(Infinity).filter(x => x != null && x !== false) }}
  return {layout, toggle, bg, $: sel => sel === '#layout' ? layout : sel === '#lnb .lnb-toggle' ? toggle : sel === '#bg-work' ? bg : null}
}
function world(page, {max = 2, done = false, mktMax = 3, S = {}, narrow = false} = {}) {
  const routes = [], said = [], dom = fakeDom()
  const stepOf = p => PLAN_STEPS.findIndex(s => s.pages.some(([id]) => id === p)) + 1
  const ctx = {console, matchMedia: q => ({matches: narrow && /max-width/.test(q)}), S: {page, ...S}, el: node, route: p => routes.push(p), $: dom.$, feedback: (...a) => said.push(a), mktFlowStep: () => mktMax,
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    p: (t, c) => node('p', {class: c}, t), waitEstimate: (s, expect) => expect ? ' · 보통 ' + expect + '초' : '',
    PLAN_STEPS, stepOf, flowStep: () => max, flowDone: () => done, entryPage: () => 'chat', newWork: () => routes.push('NEW'), mktSteps: () => MKT,
    areaOf: p => p === 'admin' ? 'admin' : p === 'home' ? 'home' : p === 'mywork' ? 'mywork' : ['refs', 'upload', 'insta', 'mktmine', 'mktstart', 'motion'].includes(p) ? 'mkt' : 'plan'}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  const run = c => vm.runInContext(c, ctx)
  return {routes, said, dom, run, ctx, areas: () => run('navAreas()'), local: () => run('navLocal()'), crumb: () => run('navCrumb()')}
}
const click = b => b.attrs.onclick()
const find = (list, label) => buttons(list).find(b => text(b).includes(label))

// 진짜 진행률 계산(docs_v06.js 의 waitPercent)
const WAIT_PERCENT = (fs.readFileSync(__dirname + '/../docs_v06.js', 'utf8').match(/function waitPercent[\s\S]*?\n\s*return Math\.min\(95[^\n]*/) || [''])[0]
const tests = {
  // 시연 때 쇼츠와 캐러셀을 번갈아 만들 때, 아래 표시와 '옆에서 만들고 있는 작업'에 몇 %인지 보인다
  background_work_shows_percent() {
    const w = world('insta'); w.run(WAIT_PERCENT)
    const now = Date.now()
    w.run(`bgStart('motion', '마스코트 챌린지 영상', 'motion', '만드는 중', {expect: 300, since: ${now - 150000}})`)
    w.run("var prog = {done: 3, total: 4}; bgStart('instagram', '카드뉴스', 'insta', '만드는 중', {expect: 780, progress: () => prog})")
    w.run("bgStart('poster', '포스터', 'insta')")   // 예상 시간도 진행도 모르면 %를 붙이지 않는다
    const chips = w.dom.bg.children.map(text)
    const pct = Number((chips[0].match(/(\d+)%/) || [])[1])
    assert.ok(pct > 40 && pct < 95, '보낸 지 2분 30초면 그만큼 찬다: ' + chips[0])
    assert.ok(chips[1].includes('카드뉴스 만드는 중 75%'), '실제 진행 단계를 알면 그것으로: ' + chips[1])
    assert.ok(!/%/.test(chips[2]), chips[2])
    const side = w.run("bgSide(['poster'])")
    assert.ok(text(side).includes('카드뉴스 만드는 중 75%') && /마스코트 챌린지 영상 만드는 중 \d+%/.test(text(side)), text(side))
    w.run("prog.done = 4")
    assert.ok(w.run("bgChipText(BG.get('instagram'))").includes('100%'), '진행이 바뀌면 % 도 바뀐다')
    assert.strictEqual(typeof w.run("BG.get('instagram').chip"), 'object', '1초마다 글자만 고칠 수 있게 단추 글자를 기억한다')
    w.run("bgEnd('instagram', '', 'insta')")
    assert.ok(!/%/.test(text(side).split('카드뉴스')[1] || ''), '끝나면 %를 지운다')
  },
  background_work_shows_on_every_screen_and_marks_when_done() {
    // 유튜브 영상을 만드는 동안 다른 화면에 가도 작게 보이고, 끝나면 '완료'로 바뀐다. 누르면 그 화면으로 간다.
    const w = world('insta'), chips = () => w.dom.bg.children.map(text).join(' | ')
    w.run("bgStart('youtube', '유튜브 영상', 'refs')"); w.run("bgStart('instagram', '카드뉴스', 'insta')")
    assert.strictEqual(w.dom.bg.hidden, false); assert.ok(/유튜브 영상.*만드는 중/.test(chips()) && /카드뉴스.*만드는 중/.test(chips()), chips())
    w.run("bgEnd('youtube', '유튜브 영상이 완성됐어요.', 'refs')")
    assert.ok(w.said.some(a => a[0] === '유튜브 영상이 완성됐어요.'), '다른 화면에 있으면 끝났다고 알려 준다')
    assert.ok(/유튜브 영상.*완료/.test(chips()), chips())
    w.run("bgEnd('instagram', '카드뉴스를 만들지 못했어요.', 'insta', false)")
    assert.strictEqual(w.said.length, 1, '그 화면에 있으면 화면이 직접 보여 주므로 또 알리지 않는다')
    assert.ok(!chips().includes('카드뉴스'), '지금 보는 화면의 작업은 결과가 화면에 보이니 표시를 치운다: ' + chips())
    assert.strictEqual(w.run("bgRunning('instagram')"), false)
    const done = w.dom.bg.children.find(c => text(c).includes('유튜브')); done.attrs.onclick()
    assert.strictEqual(w.routes.join(), 'refs', '완료 표시를 누르면 그 화면으로 간다')
    assert.strictEqual(w.dom.bg.hidden, true, '누른 완료 표시는 사라진다')
    w.run("bgStart('youtube', '유튜브 영상 분석', 'refs', '중')"); assert.ok(chips().includes('유튜브 영상 분석 중') && !chips().includes('만드는'), chips())
  },
  side_panel_shows_earlier_work_while_making_something_else() {
    // 쇼츠를 만드는 동안 인스타그램 화면 위쪽에 '옆에서 만들고 있는 작업'으로 진행 상태가 보인다. 지금 화면의 작업은 빼고 보인다.
    const w = world('insta')
    const side = w.run("bgSide(['instagram'])")
    assert.strictEqual(side.hidden, true, '돌고 있는 작업이 없으면 숨긴다')
    w.run("bgStart('youtube', '유튜브 쇼츠 영상', 'refs', '만드는 중', {expect: 300, detail: () => '순서를 기다리는 중'})"); w.run("bgStart('instagram', '카드뉴스', 'insta')")
    assert.strictEqual(side.hidden, false)
    assert.ok(text(side).includes('옆에서 만들고 있는 작업') && text(side).includes('유튜브 쇼츠 영상 만드는 중 · 순서를 기다리는 중'), text(side))
    assert.ok(/초 지났어요/.test(text(side)) && text(side).includes('보통 300초'), '지난 시간과 보통 걸리는 시간')
    assert.ok(!text(side).includes('카드뉴스'), '지금 화면에서 크게 보이는 작업은 빼고 보인다')
    find(side.children.flatMap(c => c.children || []), '그 화면 보기').attrs.onclick()
    assert.strictEqual(w.routes.join(), 'refs', '누르면 그 작업 화면으로 간다')
    w.run("bgEnd('youtube', '유튜브 쇼츠 영상이 완성됐어요.', 'refs')")
    assert.ok(text(side).includes('유튜브 쇼츠 영상 완료'), text(side))
  },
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
    assert.strictEqual(three.attrs['aria-disabled'], 'true', '잠긴 단계도 누를 수는 있어야 안내가 뜬다')
    assert.ok(!three.attrs.disabled)
    assert.ok(text(three).includes('앞 단계를 마치면 열려요'))
    click(one); assert.deepStrictEqual(w.routes, ['template'])
  },
  skipping_a_planning_step_shows_a_short_red_notice() {
    const w = world('chat', {max: 2}); const three = buttons(w.local()).filter(b => cls(b, 'nav-step') && !cls(b, 'nav-sub'))[2]
    click(three)
    assert.deepStrictEqual(w.routes, [], '잠긴 단계로는 가지 않는다')
    assert.strictEqual(w.said.length, 1)
    const [msg, bad, ms, small] = w.said[0]
    assert.strictEqual(msg, '2단계 ‘조건·기획봇’부터 마쳐 주세요.')
    assert.strictEqual(bad, true, '붉은 안내'); assert.ok(ms >= 1000 && ms <= 1300, '1초 남짓 뒤에 사라진다'); assert.strictEqual(small, true, '작은 안내')
  },
  marketing_steps_open_one_after_another() {
    const steps = w => buttons(w.local()).filter(b => cls(b, 'nav-step') && !cls(b, 'nav-sub'))
    const first = world('mktstart', {mktMax: 1})
    assert.deepStrictEqual(steps(first).map(b => b.attrs['aria-disabled'] || 'false'), ['false', 'true', 'true'])
    click(steps(first)[1]); click(find(first.local(), '인스타그램')); click(steps(first)[2])
    assert.deepStrictEqual(first.routes, [], '만들 것을 고르기 전에는 만들기·올리기로 못 간다')
    assert.deepStrictEqual(first.said.map(a => a[0]), Array(3).fill('1단계에서 만들 것을 먼저 골라 주세요.'), '아직 할 차례인 단계를 알려 준다')
    assert.ok(first.said.every(a => a[1] === true && a[2] <= 2000))
    const making = world('refs', {mktMax: 2})
    assert.deepStrictEqual(steps(making).map(b => b.attrs['aria-disabled'] || 'false'), ['false', 'false', 'true'])
    click(find(making.local(), '인스타그램')); assert.deepStrictEqual(making.routes, ['insta'])
    assert.deepStrictEqual(steps(world('upload', {mktMax: 3})).map(b => b.attrs['aria-disabled'] || 'false'), ['false', 'false', 'false'])
  },
  skipped_page_is_sent_back_with_a_notice() {
    assert.strictEqual(world('chat', {max: 2}).run('stepGate("chat")'), null)
    assert.deepStrictEqual(JSON.parse(JSON.stringify(world('final', {max: 2}).run('stepGate("final")'))), {page: 'chat', msg: '2단계 ‘조건·기획봇’부터 마쳐 주세요.'})
    assert.deepStrictEqual(JSON.parse(JSON.stringify(world('upload', {mktMax: 1}).run('stepGate("upload")'))), {page: 'mktstart', msg: '1단계에서 만들 것을 먼저 골라 주세요.'})
    assert.deepStrictEqual(JSON.parse(JSON.stringify(world('upload', {mktMax: 2}).run('stepGate("upload")'))), {page: 'refs', msg: '2단계에서 먼저 만들어 주세요.'})
    assert.strictEqual(world('mktmine', {mktMax: 1}).run('stepGate("mktmine")'), null, '내 결과물은 언제나 볼 수 있다')
    assert.strictEqual(world('home').run('stepGate("home")'), null)
  },
  left_menu_can_fold_with_an_arrow() {
    const w = world('chat'); const t = buttons(w.local()).find(b => cls(b, 'lnb-toggle'))
    assert.ok(t, '왼쪽 메뉴에 접기 단추가 있다')
    assert.strictEqual(t.attrs['aria-expanded'], 'true', '처음에는 펴져 있다')
    assert.strictEqual(t.attrs['aria-label'], '왼쪽 메뉴 접기')
    click(t)
    assert.ok(w.dom.layout.classList.contains('lnb-closed'))
    assert.strictEqual(w.dom.toggle.attrs['aria-expanded'], 'false'); assert.strictEqual(w.dom.toggle.attrs['aria-label'], '왼쪽 메뉴 펴기')
    assert.strictEqual(w.run('S.lnbClosed'), true)
    click(t); assert.ok(!w.dom.layout.classList.contains('lnb-closed')); assert.strictEqual(w.dom.toggle.attrs['aria-expanded'], 'true')
  },
  narrow_menu_folds_after_you_pick() {
    const w = world('chat', {narrow: true, max: 4})
    click(buttons(w.local()).find(b => text(b).includes('굿즈 시안')))
    assert.deepStrictEqual(w.routes, ['goodsdesign'])
    assert.strictEqual(w.run('S.lnbClosed'), true, '좁은 화면에서는 고르면 메뉴가 접혀 본문이 보인다')
    const wide = world('chat', {max: 4})
    click(buttons(wide.local()).find(b => text(b).includes('굿즈 시안')))
    assert.ok(!wide.run('S.lnbClosed'), '넓은 화면에서는 그대로 펴져 있다')
    const locked = world('chat', {narrow: true, max: 2})
    click(buttons(locked.local()).find(b => text(b).includes('굿즈 시안')))
    assert.ok(!locked.run('S.lnbClosed'), '잠긴 단계를 누르면 안내만 나오고 메뉴는 그대로')
  },
  left_menu_opens_again_when_you_come_in() {
    const w = world('chat', {S: {lnbClosed: true, lnbArea: 'plan'}})
    assert.strictEqual(w.run('navLnbClosed()'), true, '같은 영역 안에서는 접은 그대로')
    w.run('S.page="refs"'); assert.strictEqual(w.run('navLnbClosed()'), false, '다른 영역으로 들어오면 다시 펴진다')
    const fresh = world('chat'); assert.strictEqual(fresh.run('navLnbClosed()'), false, '처음 들어오면 펴져 있다')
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
  new_plan_tab_really_starts_a_new_plan() {
    // '새 기획 만들기' 탭은 이름대로 새 기획을 시작한다(지우기 전 확인은 newWork 가 한다). 하던 작업은 '축제 기획 AI' 메뉴로 이어 간다.
    for (const page of ['myplans', 'chat', 'final']) {
      const w = world(page); const [[label, on, go], [label2, on2, go2]] = w.run('planTabs(S.page)')
      assert.strictEqual(label, '새 기획 만들기'); assert.strictEqual(on, page !== 'myplans')
      assert.strictEqual(typeof go, 'function'); go(); assert.deepStrictEqual(w.routes, ['NEW'])
      assert.deepStrictEqual([label2, on2, go2], ['내 기획안', page === 'myplans', 'myplans'])
    }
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
