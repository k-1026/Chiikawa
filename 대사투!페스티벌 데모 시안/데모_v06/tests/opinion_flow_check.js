// 의견 보내기(opinion_v06.js): 위쪽 띠 단추, 보내기 창, 내가 보낸 의견의 상태, 모니터링 '받은 의견' 탭.
// 화면 도우미(el·button·api·$)는 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../opinion_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], listeners: {}, value: attrs.value || '', isConnected: true, disabled: false,
    append(...c) { this.children.push(...c.flat(Infinity).filter(x => x != null && x !== false)) },
    replaceChildren(...c) { this.children = []; this.append(...c) },
    setAttribute(k, v) { this.attrs[k] = v },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f) },
    set textContent(v) { this.children = [String(v)] }, get textContent() { return text(this) },
    set className(v) { this.attrs.class = v }, get className() { return this.attrs.class || '' }}
  n.append(...children)
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const find = (root, label) => all(root, x => x.tag === 'button' && text(x).trim().startsWith(label))[0]
const tick = async (n = 5) => { for (let i = 0; i < n; i++) await new Promise(r => setImmediate(r)) }

function world({replies = {}, fail = {}, S = {page: 'final'}} = {}) {
  const calls = [], dialog = node('dialog')
  dialog.showModal = () => { dialog.open = true }; dialog.close = () => { dialog.open = false }
  const ctx = {console, S, PAGES: [['final', '최종 기획안'], ['chat', '기획봇']], el: node, $: sel => sel === '#guide' ? dialog : null,
    p: (t, cls = '') => node('p', {class: cls}, t), feedback: () => {},
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    api: async (path, body) => { calls.push(body === undefined ? [path] : [path, body]); if (fail[path]) throw new Error(fail[path]); return typeof replies[path] === 'function' ? replies[path](body) : replies[path] || {} }}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {calls, dialog, ctx, run: c => vm.runInContext(c, ctx)}
}
const MINE = {items: [{id: 2, kind: 'wish', text: '엑셀로도 받고 싶어요', page: 'final', status: 'done', created_at: 1764600000},
  {id: 1, kind: 'error', text: '저장이 늦어요', page: 'chat', status: 'seen', created_at: 1764500000}]}
const LIST = {new: 2, items: [{id: 5, kind: 'error', text: '<script>alert(1)</script>', page: 'final · 최종 기획안', status: 'new', created_at: 1764600000, user_name: '김담당', org_name: '대구시'},
  {id: 4, kind: 'wish', text: '바라는 점', page: 'chat', status: 'seen', created_at: 1764500000, user_name: '이담당', org_name: '수성구'},
  {id: 3, kind: 'inconvenient', text: '불편해요', page: 'chat', status: 'new', created_at: 1764400000, user_name: '박담당', org_name: '동구'}]}

async function open(w) { w.run('opinionButton()').attrs.onclick(); await tick() }
const form = d => all(d, x => x.tag === 'form')[0]
const submit = async d => { form(d).listeners.submit.forEach(f => f({preventDefault() {}})); await tick() }

const tests = {
  async button_sits_in_top_bar() {
    const w = world({replies: {'/api/feedback/mine': {items: []}}})
    const b = w.run('opinionButton()')
    assert.strictEqual(text(b), '의견 보내기')
    await open(w)
    assert.ok(w.dialog.open, '창이 열려야 해요')
    assert.ok(text(w.dialog).includes('아직 보낸 의견이 없어요'))
  },
  async dialog_has_three_kinds_and_text() {
    const w = world({replies: {'/api/feedback/mine': {items: []}}}); await open(w)
    const chips = all(w.dialog, x => x.tag === 'button' && 'aria-pressed' in x.attrs)
    assert.deepStrictEqual(chips.map(text), ['불편해요', '오류가 나요', '바라는 점'])
    assert.strictEqual(chips[0].attrs['aria-pressed'], 'true')
    const area = all(w.dialog, x => x.tag === 'textarea')[0]
    assert.strictEqual(String(area.attrs.maxlength), '1000')
    assert.ok(text(w.dialog).includes('최종 기획안'), '보던 화면을 알려 줘요')
  },
  async sending_posts_kind_text_page() {
    const w = world({replies: {'/api/feedback/mine': {items: []}, '/api/feedback': {item: {}}}}); await open(w)
    find(w.dialog, '오류가 나요').attrs.onclick()
    assert.strictEqual(find(w.dialog, '오류가 나요').attrs['aria-pressed'], 'true')
    all(w.dialog, x => x.tag === 'textarea')[0].value = '  저장이 안 돼요 '
    await submit(w.dialog)
    assert.deepStrictEqual(JSON.parse(JSON.stringify(w.calls.find(c => c[0] === '/api/feedback'))), ['/api/feedback', {kind: 'error', text: '저장이 안 돼요', page: 'final · 최종 기획안'}])
    assert.strictEqual(w.calls.filter(c => c[0] === '/api/feedback/mine').length, 2, '보낸 뒤 목록을 다시 불러와요')
    assert.ok(text(w.dialog).includes('보냈어요'))
    assert.strictEqual(all(w.dialog, x => x.tag === 'textarea')[0].value, '')
  },
  async empty_text_is_not_sent() {
    const w = world({replies: {'/api/feedback/mine': {items: []}}}); await open(w)
    await submit(w.dialog)
    assert.ok(!w.calls.some(c => c[0] === '/api/feedback'))
    assert.ok(text(w.dialog).includes('내용을 적어 주세요'))
  },
  async my_list_shows_status_words() {
    const w = world({replies: {'/api/feedback/mine': MINE}}); await open(w)
    const t = text(w.dialog)
    assert.ok(t.includes('반영함') && t.includes('확인함'), t)
    assert.ok(t.indexOf('엑셀로도') < t.indexOf('저장이 늦어요'))
  },
  async off_message_when_503() {
    const w = world({fail: {'/api/feedback/mine': '의견 보내기는 아직 준비 중이에요.'}}); await open(w)
    assert.ok(text(w.dialog).includes('아직 준비 중'))
  },
  async admin_tab_lists_newest_with_count() {
    const w = world({replies: {'/api/admin/feedback': LIST}}), box = node('section')
    await w.run('opinionAdmin')(box)
    const t = text(box)
    assert.ok(t.includes('새 의견 2개'), t)
    assert.ok(t.indexOf('김담당') < t.indexOf('이담당') && t.indexOf('이담당') < t.indexOf('박담당'))
    assert.ok(t.includes('대구시') && t.includes('최종 기획안'))
  },
  async admin_filters_by_status() {
    const w = world({replies: {'/api/admin/feedback': LIST}}), box = node('section')
    await w.run('opinionAdmin')(box)
    assert.deepStrictEqual(all(box, x => x.tag === 'button' && 'aria-pressed' in x.attrs).map(b => text(b).trim()), ['전체 3', '새 의견 2', '확인함 1', '반영함 0'])
    find(box, '확인함 1').attrs.onclick(); await tick()
    const rows = all(box, x => x.tag === 'tr').slice(1)
    assert.strictEqual(rows.length, 1)
    assert.ok(text(rows[0]).includes('이담당'))
  },
  async admin_changes_status() {
    const w = world({replies: {'/api/admin/feedback': LIST, '/api/admin/feedback/5': {ok: true}}}), box = node('section')
    await w.run('opinionAdmin')(box)
    const row = all(box, x => x.tag === 'tr')[1]
    assert.ok(!find(row, '새 의견'), '지금 상태 단추는 없어요')
    find(row, '반영함').attrs.onclick(); await tick()
    assert.deepStrictEqual(JSON.parse(JSON.stringify(w.calls.find(c => c[0] === '/api/admin/feedback/5'))), ['/api/admin/feedback/5', {status: 'done'}])
    assert.strictEqual(w.calls.filter(c => c[0] === '/api/admin/feedback').length, 2, '바꾼 뒤 다시 불러와요')
  },
  async text_is_plain() {
    const w = world({replies: {'/api/admin/feedback': LIST}}), box = node('section')
    await w.run('opinionAdmin')(box)
    assert.ok(all(box, x => x.children.includes('<script>alert(1)</script>')).length, '내용은 글자 그대로 넣어요')
  },
}

;(async () => {
  let bad = 0
  for (const [name, fn] of Object.entries(tests)) {
    try { await fn(); console.log('ok', name) } catch (e) { bad++; console.log('FAIL', name, '\n', e.message) }
  }
  process.exit(bad ? 1 : 0)
})()
