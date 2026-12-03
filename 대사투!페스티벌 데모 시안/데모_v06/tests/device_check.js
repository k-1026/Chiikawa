// 휴대폰 접속 막기(device_v06.js): 휴대폰이면 안내 화면만, 태블릿·컴퓨터는 그대로. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../device_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, hidden: false, children: [], classList: {added: [], add(c) { this.added.push(c) }},
    append(...c) { this.children.push(...c.flat(Infinity).filter(x => x != null && x !== false)) },
    replaceChildren(...c) { this.children = []; this.append(...c) }, setAttribute(k, v) { this.attrs[k] = v }}
  n.append(...children)
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const UA = {
  iphone: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1',
  galaxy: 'Mozilla/5.0 (Linux; Android 14; SM-S921N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36',
  galaxyTab: 'Mozilla/5.0 (Linux; Android 14; SM-X710) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36',
  ipad: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15',
  windows: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36',
}
function world() {
  const parts = {'#sidebar': node('aside'), '#lnb': node('aside'), '#layout': node('div'), '#main': node('main'), '#session-info': node('div')}
  const ctx = {console, el: node, p: (t, c = '') => node('p', {class: c}, t), $: s => parts[s], location: {origin: 'https://daesatu.example'},
    navigator: {userAgent: UA.windows}}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {parts, run: c => vm.runInContext(c, ctx), ctx}
}

const tests = {
  phones_are_found() {
    const w = world(), is = nav => { w.ctx.__nav = nav; return w.run('isPhone(__nav)') }
    assert.strictEqual(is({userAgent: UA.iphone}), true, '아이폰')
    assert.strictEqual(is({userAgent: UA.galaxy}), true, '갤럭시 폰')
    assert.strictEqual(is({userAgent: UA.galaxyTab}), false, '갤럭시 탭은 쓸 수 있다')
    assert.strictEqual(is({userAgent: UA.ipad, maxTouchPoints: 5}), false, '아이패드는 쓸 수 있다')
    assert.strictEqual(is({userAgent: UA.windows}), false, '컴퓨터')
    assert.strictEqual(is({userAgent: UA.windows, userAgentData: {mobile: true}}), true, '브라우저가 휴대폰이라고 알려 주면 그대로 따른다')
    assert.strictEqual(is({userAgent: UA.galaxy, userAgentData: {mobile: false}}), false)
    assert.strictEqual(w.run('isPhone()'), false, '기본값은 지금 브라우저')
  },
  phone_screen_says_use_a_computer() {
    const w = world(); w.run('phoneScreen()')
    const t = text(w.parts['#main'])
    assert.ok(t.includes('컴퓨터에서 접속해 주세요'), t)
    assert.ok(t.includes('업무용') && t.includes('태블릿'), t)
    assert.ok(t.includes('https://daesatu.example'), '접속할 주소를 알려 준다')
    assert.ok(w.parts['#sidebar'].hidden && w.parts['#lnb'].hidden, '메뉴는 숨긴다')
    assert.deepStrictEqual(w.parts['#session-info'].children, [], '로그인 단추도 없다')
    assert.strictEqual(w.parts['#main'].attrs['aria-busy'], 'false')
  },
}
let bad = 0
for (const [name, fn] of Object.entries(tests)) { try { fn(); console.log('ok', name) } catch (e) { bad++; console.log('FAIL', name, '\n', e.message) } }
process.exit(bad ? 1 : 0)
