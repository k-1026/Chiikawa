// SNS 마케팅 AI 의 단계 흐름(marketing_v06.js). 축제 기획 AI 처럼 번호 단계가 보이는지 본다.
// 화면 도우미는 app_v06.js 대신 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../marketing_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], append(...c) { this.children.push(...c) }}
  n.append(...children.flat(Infinity).filter(x => x != null && x !== false))
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const buttons = n => all(n, x => x.tag === 'button')

function world({local = false, role = 'owner'} = {}) {
  const routes = []
  const ctx = {console, S: {user: {id: 1, role}, status: {features: {local_motion: local}}, w: {}},
    el: node, p: (t, c = '') => node('p', {class: c}, t), heading: (t, d) => node('div', {class: 'page-heading'}, node('h1', {}, t), node('p', {}, d)),
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    areaTabs: (label, items) => node('div', {class: 'area-tabs', 'aria-label': label}, ...items.map(([t, on, target]) => node('button', {'aria-selected': String(on), onclick: () => routes.push(target)}, t))),
    route: page => routes.push(page), feedback() {}, motionSection: () => node('div', {class: 'motion-studio'}, '마스코트 챌린지 영상 (쇼츠·릴스 시연)')}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {routes, run: c => vm.runInContext(c, ctx)}
}
const click = b => b.attrs.onclick()

const tests = {
  name_is_sns_marketing_ai() {
    const w = world(); const [tabs] = w.run('mktHeader("mktstart")')
    assert.strictEqual(tabs.attrs['aria-label'], 'SNS 마케팅 AI')
    assert.deepStrictEqual(buttons(tabs).map(text), ['새로 만들기', '내 결과물'])
  },
  numbered_steps_like_festival_planning() {
    const w = world(); const [, steps] = w.run('mktHeader("refs")')
    assert.ok(steps.attrs.class.split(' ').includes('plan-steps'))
    const labels = all(steps, x => x.tag === 'b').map(text)
    assert.deepStrictEqual(labels, ['만들 것 고르기', '만들기', '올리기'])
    const current = buttons(steps).filter(b => b.attrs['aria-current'] === 'step').map(text)
    assert.ok(current.length === 1 && current[0].includes('만들기'), current)
  },
  making_step_shows_its_pages() {
    const w = world(); const parts = w.run('mktHeader("insta")')
    assert.deepStrictEqual(buttons(parts[2]).map(text), ['쇼츠·릴스 영상', '인스타그램'])
    assert.strictEqual(w.run('mktHeader("mktstart")').length, 2)   // 고르기 단계에는 아래 줄이 없다
  },
  results_page_has_no_step_bar() {
    const w = world(); assert.strictEqual(w.run('mktHeader("mktmine")').length, 1)
  },
  motion_only_on_my_computer_for_owner() {
    for (const [local, role, shown] of [[true, 'owner', true], [false, 'owner', false], [true, 'manager', false]]) {
      const w = world({local, role})
      assert.strictEqual(text(w.run('mktStart()')).includes('마스코트 챌린지 영상'), shown, String([local, role]))
      assert.strictEqual(text(w.run('mktStart()')).includes('쇼츠·릴스 시연'), shown, String([local, role]))
      assert.ok(!text(w.run('mktStart()')).includes('동작 따라 하기'))
      if (shown) assert.ok(text(w.run('mktStart()')).includes('기관'), '배포 사이트는 기관 비용으로 만든다는 설명')
      assert.strictEqual(buttons(w.run('mktHeader("refs")')[2]).map(text).includes('마스코트 챌린지 영상'), shown, String([local, role]))
    }
  },
  start_cards_route_to_each_maker() {
    const w = world({local: true})
    for (const b of buttons(w.run('mktStart()'))) click(b)
    assert.deepStrictEqual(w.routes, ['refs', 'insta', 'motion'])
  },
  motion_page_falls_back_when_off() {
    assert.ok(text(world({local: true}).run('mktMotionPage()')).includes('쇼츠·릴스 시연'))
    const off = world(); assert.ok(text(off.run('mktMotionPage()')).includes('내 컴퓨터의 시뮬레이션 사이트에서만'))
  },
}

let failed = 0
for (const [name, test] of Object.entries(tests)) {
  try { test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n')[0]) }
}
process.exit(failed ? 1 : 0)
