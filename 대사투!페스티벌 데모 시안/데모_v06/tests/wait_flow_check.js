// 공용 기다림 표시(docs_v06.js waitBox): 달리는 대키미·외지몽, 원형 진행률(%), 가끔 한 명이 뒤처지거나 넘어졌다 다시 나타나기.
// 배포 사이트와 시뮬레이션이 같은 파일을 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../docs_v06.js', 'utf8')

function node(tag, attrs = {}, ...children) {
  const classes = new Set(String(attrs.class || '').split(' ').filter(Boolean))
  const n = {tag, attrs: {...attrs}, children: [], style: {setProperty(k, v) { this[k] = v }}, isConnected: true, textContent: '',
    classList: {add: c => { classes.add(c); n.attrs.class = [...classes].join(' ') }, remove: c => { classes.delete(c); n.attrs.class = [...classes].join(' ') }, contains: c => classes.has(c)},
    setAttribute(k, v) { this.attrs[k] = String(v) }, append(...c) { this.children.push(...c) }, replaceChildren(...c) { this.children = c },
    querySelectorAll(sel) { const cls = sel.replace('.', ''); return all(this, x => String(x.attrs.class || '').split(' ').includes(cls)) }}
  n.append(...children.flat(Infinity).filter(x => x != null && x !== false))
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? (n.textContent || '') + n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const byClass = (n, c) => all(n, x => String(x.attrs.class || '').split(' ').includes(c))

function world() {
  const timers = []
  const ctx = {console, Date, Math, el: node, p: (t, c = '') => node('p', {class: c}, t),
    button: (t, fn, kind, attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    setInterval: fn => { timers.push(fn); return timers.length }, clearInterval() {}, setTimeout: fn => { timers.push(fn); return timers.length }, clearTimeout() {},
    matchMedia: () => ({matches: false}), document: {body: node('body')}, feedback() {}, api: async () => ({}), S: {}}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  return {ctx, timers, run: c => vm.runInContext(c, ctx)}
}

const tests = {
  wait_box_shows_runners_ring_and_time() {
    const w = world()
    w.ctx.since = Date.now() - 30000
    const box = w.run("waitBox('기획안을 쓰고 있어요', since, {expect: 60})")
    const stage = byClass(box, 'run-stage')
    assert.strictEqual(stage.length, 1); assert.strictEqual(stage[0].attrs['aria-hidden'], 'true')
    assert.deepStrictEqual(byClass(stage[0], 'run-frames').map(f => all(f, x => x.tag === 'img')[0].attrs.src), ['assets_v06/run/daekimi_run_sprite.png', 'assets_v06/run/oejimong_run_sprite.png'])
    assert.deepStrictEqual(all(byClass(stage[0], 'run-ship')[0], x => x.tag === 'img').map(x => x.attrs.src), ['assets_v06/run/oejimong_ship_ride.png', 'assets_v06/run/oejimong_ship_empty.png'])   // 외지몽 우주선(공식 디자인)
    const ring = all(box, x => x.attrs.role === 'progressbar')
    assert.strictEqual(ring.length, 1)
    const now = Number(ring[0].attrs['aria-valuenow'])
    assert.ok(now > 20 && now < 95, now)                       // 30초 / 예상 60초 → 대략 절반 안팎
    assert.ok(text(box).includes(now + '%'), text(box))
    assert.ok(text(box).includes('기획안을 쓰고 있어요'))
  },
  percent_estimate_never_reaches_100_until_done() {
    const w = world()
    assert.strictEqual(w.run('waitPercent(0, 60)'), 0)
    const half = w.run('waitPercent(60, 60)'), long = w.run('waitPercent(600, 60)')
    assert.ok(half > 40 && half < 80, half)
    assert.ok(long <= 95 && long >= 90, long)                  // 예상보다 오래 걸려도 95% 에서 기다린다
    assert.ok(w.run('waitPercent(10, 60)') < w.run('waitPercent(20, 60)'))
  },
  real_progress_is_used_when_known() {
    const w = world()
    assert.strictEqual(w.run('waitPercent(5, 60, {done: 1, total: 2})'), 50)
    assert.strictEqual(w.run('waitPercent(5, 60, {done: 2, total: 2})'), 100)
  },
  one_runner_falls_behind_or_trips_then_comes_back() {
    const w = world()
    const stage = byClass(w.run("waitBox('x', Date.now(), {expect: 60})"), 'run-stage')[0]
    w.ctx.stage = stage
    const left = who => byClass(stage, 'run-' + who)[0].style.left
    // 처음 순서: 대키미가 뒤, 외지몽이 앞(오른쪽으로 달린다)
    assert.deepStrictEqual([left('daekimi'), left('oejimong')], ['30%', '56%'])
    // rand: 첫 값으로 캐릭터, 둘째 값으로 사건을 고른다
    const picked = w.run('runnerMishap(stage, (() => { const v = [0.1, 0.9]; return () => v.shift() })())')
    assert.deepStrictEqual(JSON.parse(JSON.stringify(picked)), {who: 'daekimi', event: 'trip', leader: 'oejimong'})   // 뒷사람이 넘어지면 앞사람은 그대로
    assert.ok(byClass(stage, 'run-daekimi')[0].classList.contains('is-trip'))
    assert.strictEqual(w.run('runnerMishap(stage, Math.random)'), null)                // 한 번에 한 사건만
    w.run('runnerRecover(stage)')
    assert.ok(!byClass(stage, 'run-daekimi')[0].classList.contains('is-trip'))
    // 대키미가 넘어지면(대키미가 앞이었던 경우) 외지몽이 추월해 앞서고, 대키미는 질주해 뒤에 붙는다
    w.run("runnerPlace(stage, ['oejimong', 'daekimi'])")
    const swapped = w.run('runnerMishap(stage, (() => { const v = [0.1, 0.9]; return () => v.shift() })())')
    assert.strictEqual(swapped.leader, 'oejimong')
    assert.deepStrictEqual([left('daekimi'), left('oejimong')], ['30%', '56%'])
    w.run('runnerRecover(stage)')
    // 외지몽이 뒤처지면 우주선을 타고 앞질러 가서 내린 뒤, 앞에서 서서히 처져 대키미와 속도를 맞춘다 → 외지몽이 앞
    for (const start of [['daekimi', 'oejimong'], ['oejimong', 'daekimi']]) {
      w.ctx.start = start
      w.run('runnerPlace(stage, start)')
      const ship = w.run('runnerMishap(stage, (() => { const v = [0.9, 0.1]; return () => v.shift() })())')
      assert.deepStrictEqual(JSON.parse(JSON.stringify(ship)), {who: 'oejimong', event: 'lag', leader: 'oejimong', ship: true}, String(start))
      assert.deepStrictEqual([left('daekimi'), left('oejimong')], ['30%', '56%'], String(start))
      w.run('runnerRecover(stage)')
    }
    // 대키미가 뒤처질 때는 우주선이 없다(외지몽 전용)
    w.run("runnerPlace(stage, ['oejimong', 'daekimi'])")
    const plain = w.run('runnerMishap(stage, (() => { const v = [0.1, 0.1]; return () => v.shift() })())')
    assert.deepStrictEqual(JSON.parse(JSON.stringify(plain)), {who: 'daekimi', event: 'lag', leader: 'oejimong'})
  },
  runners_never_fade_out() {
    // 뒤처지거나 넘어져도 흐려지지 않고 진한 채로 밀려났다가 돌아온다(화면 밖으로 나가서 안 보이는 것뿐)
    const w = world()
    const stage = byClass(w.run("waitBox('x', Date.now(), {expect: 60})"), 'run-stage')[0]
    const moves = []
    for (const n of [...byClass(stage, 'run-frames'), ...byClass(stage, 'run-ship')]) n.animate = frames => { moves.push(frames); return {} }
    stage.clientWidth = 800
    w.ctx.stage = stage
    for (const v of [[0.9, 0.1], [0.1, 0.9]]) {
      w.ctx.vals = v
      assert.ok(w.run('runnerMishap(stage, (() => { const v = [...vals]; return () => v.shift() })())'))
      w.run('runnerRecover(stage)')
    }
    assert.ok(moves.length >= 2)
    for (const frames of moves) for (const f of frames) assert.ok(!('opacity' in f), JSON.stringify(f))
  },
  shows_expected_and_remaining_time() {
    const w = world()
    const est = (s, e, p) => w.run('waitEstimate(' + s + ',' + e + ',' + JSON.stringify(p || null) + ')')
    assert.strictEqual(est(20, 100), ' · 보통 약 1분 40초 · 남은 시간 약 1분 20초')
    assert.strictEqual(est(40, 100, {done: 2, total: 4}), ' · 보통 약 1분 40초 · 남은 시간 약 40초')   // 실제 진행 속도로 다시 잰다
    assert.strictEqual(est(130, 100), ' · 보통 약 1분 40초 · 곧 끝나요')
    assert.strictEqual(est(10, 0), '')
    w.ctx.since = Date.now() - 20000
    const box = w.run("waitBox('x', since, {expect: 100})")
    assert.ok(text(box).includes('남은 시간 약 1분 20초'), text(box))
  },
  async ship_swaps_wait_until_the_ship_really_starts_moving() {
    // 탭이 뒤에 있으면 움직임 시작이 늦어진다. 그림 바꾸기 시계는 움직임이 시작된 뒤에야 건다
    const w = world()
    const stage = byClass(w.run("waitBox('x', Date.now(), {expect: 60})"), 'run-stage')[0]
    let start; const ready = new Promise(r => { start = r })
    for (const n of byClass(stage, 'run-frames')) n.animate = () => ({})
    byClass(stage, 'run-ship')[0].animate = () => ({ready})
    stage.clientWidth = 800; w.ctx.stage = stage
    const before = w.timers.length
    w.run("runnerPlace(stage, ['daekimi', 'oejimong'])")
    assert.ok(w.run('runnerMishap(stage, (() => { const v = [0.9, 0.1]; return () => v.shift() })())').ship)
    await new Promise(setImmediate)
    assert.strictEqual(w.timers.length, before)            // 아직 시작 전: 시계 없음
    start(); await new Promise(setImmediate)
    assert.ok(w.timers.length >= before + 5)               // 시작한 뒤: 지침·우주선·빈 우주선·끝·정리
  },
  // 결승선: 기다림이 끝나면 'FINISH!' 테이프를 대키미·외지몽 중 한 명(각각 50%)이 먼저 지나가고, 이긴 아이를 글로 보여 준다
  finish_winner_is_each_fifty_percent() {
    const w = world()
    assert.strictEqual(w.run('runnerWinner(() => 0.1)'), 'daekimi')
    assert.strictEqual(w.run('runnerWinner(() => 0.9)'), 'oejimong')
    assert.strictEqual(w.run('runnerWinner(() => 0.4999)'), 'daekimi')
    assert.strictEqual(w.run('runnerWinner(() => 0.5)'), 'oejimong')
    const n = 20000, wins = w.run(`(() => { let d = 0; for (let i = 0; i < ${n}; i++) if (runnerWinner() === 'daekimi') d++; return d })()`)
    assert.ok(Math.abs(wins / n - 0.5) < 0.02, wins / n)          // 실제 무작위로 돌려도 반반
    assert.strictEqual(w.run('runnerWinText("daekimi")'), '대키미 승리!')
    assert.strictEqual(w.run('runnerWinText("oejimong")'), '외지몽 승리!')
  },
  finish_stage_has_tape_and_winner_text() {
    const w = world()
    const g = w.run("finishStage(['daekimi', 'oejimong'], 'daekimi')")
    assert.ok(String(g.attrs.class).split(' ').includes('run-finish'))
    assert.ok(text(byClass(g, 'run-tape')[0]).includes('FINISH!'))
    const win = byClass(g, 'run-win')[0]
    assert.strictEqual(win.attrs.role, 'status'); assert.ok(text(win).includes('대키미 승리!'))
    assert.ok(byClass(g, 'run-daekimi')[0].classList.contains('is-win'))
    assert.ok(byClass(g, 'run-oejimong')[0].classList.contains('is-lose'))
    assert.deepStrictEqual([byClass(g, 'run-daekimi')[0].style.left, byClass(g, 'run-oejimong')[0].style.left], ['30%', '56%'])   // 달리던 자리 그대로(뒤, 앞)
  },
  finish_only_when_work_really_ended() {
    const w = world()
    const ok = {elapsed: 8000, sameView: true, redrawn: false, visible: true, alert: false}
    w.ctx.ok = ok
    assert.strictEqual(w.run('waitShouldFinish(ok)'), true)
    for (const [k, v] of [['elapsed', 2000], ['sameView', false], ['redrawn', true], ['visible', false], ['alert', true]]) {
      w.ctx.s = {...ok, [k]: v}
      assert.strictEqual(w.run('waitShouldFinish(s)'), false, k)   // 짧은 작업·다른 화면으로 감·같은 작업 다시 그림·안 보임·오류 → 결승 장면 없음
    }
  },
  no_mishaps_when_motion_is_reduced() {
    const w = world()
    w.ctx.matchMedia = () => ({matches: true})
    const stage = byClass(w.run("waitBox('x', Date.now(), {expect: 60})"), 'run-stage')[0]
    w.ctx.stage = stage
    assert.strictEqual(w.run('runnerMishap(stage, Math.random)'), null)
  },
}

;(async () => {
  let failed = 0
  for (const [name, test] of Object.entries(tests)) {
    try { await test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n')[0]) }
  }
  process.exit(failed ? 1 : 0)
})()
