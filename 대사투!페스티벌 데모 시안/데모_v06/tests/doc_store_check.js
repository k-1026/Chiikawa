// docs_v06.js 의 동작 시험. 가짜 서버와 가짜 저장소를 쓴다. (tests/test_doc_cache_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../docs_v06.js', 'utf8')

// 서버: 내용(fields.v)이 같으면 같은 지문. 브라우저가 같은 지문을 갖고 있으면 파일을 다시 보내지 않는다.
function server(log, {fail = false, cuts = 0} = {}) {
  return async (url, o) => {
    const body = JSON.parse(o.body); log.calls.push({url, body})
    await new Promise(r => setImmediate(r))
    // 중간 연결이 오래 걸린 요청을 끊는 경우: JSON 이 아닌 502
    if (log.calls.length <= cuts) return {ok: false, status: 502, headers: {get: () => null}, json: async () => { throw new Error('html') }}
    if (fail) return {ok: false, status: 503, headers: {get: () => null}, json: async () => ({error: '문서 변환에 실패했습니다.'})}
    const key = url.split('fmt=')[1] + ':' + body.fields.v + ':' + body.part
    const same = body.have === key
    if (!same) log.made.push(key)
    return {ok: true, status: 200, headers: {get: n => ({'x-doc-key': key, 'x-doc-same': same ? '1' : null})[n.toLowerCase()] ?? null},
      blob: async () => same ? 'EMPTY' : 'FILE ' + key}
  }
}
function world(disk = new Map(), opts) {
  const log = {calls: [], made: []}
  const ctx = {fetch: server(log, opts), S: {csrf: 'c', user: {id: 7}}, console, setImmediate}
  vm.createContext(ctx); vm.runInContext(code, ctx)
  // 새로고침 뒤에도 남는 저장소를 흉내 낸다.
  ctx.fakeDisk = {get: async k => disk.get(k), set: async (k, v) => void disk.set(k, v), keys: async () => [...disk.keys()], del: async k => void disk.delete(k)}
  vm.runInContext('DOC.disk = fakeDisk', ctx)
  const get = (fmt, v, part = 'full') => { ctx.a = [fmt, {fields: {v}, part}]; return vm.runInContext('planFile(a[0], a[1])', ctx) }
  return {ctx, log, disk, get, run: c => vm.runInContext(c, ctx)}
}

const tests = {
  async reopening_returns_the_saved_file_even_after_a_reload() {
    const first = world()
    assert.strictEqual((await first.get('pdf', 1)).blob, 'FILE pdf:1:full')
    const reloaded = world(first.disk)
    const again = await reloaded.get('pdf', 1)
    assert.deepStrictEqual([again.blob, again.saved, reloaded.log.made.length], ['FILE pdf:1:full', true, 0])
  },
  async changed_content_makes_a_new_file_and_replaces_the_old_one() {
    const w = world(); await w.get('pdf', 1)
    const next = await w.get('pdf', 2)
    assert.deepStrictEqual([next.blob, next.saved, w.disk.size], ['FILE pdf:2:full', false, 1])
  },
  async formats_and_parts_are_kept_separately() {
    const w = world(); await w.get('pdf', 1); await w.get('docx', 1); await w.get('pdf', 1, 'summary')
    assert.strictEqual(w.disk.size, 3)
  },
  async two_clicks_while_making_send_one_request() {
    const w = world(); const [a, b] = await Promise.all([w.get('pdf', 1), w.get('pdf', 1)])
    assert.deepStrictEqual([a.blob, b.blob, w.log.calls.length], ['FILE pdf:1:full', 'FILE pdf:1:full', 1])
  },
  async another_user_never_gets_the_saved_file() {
    const w = world(); await w.get('pdf', 1); w.ctx.S.user = {id: 8}
    const other = await w.get('pdf', 1)
    assert.deepStrictEqual([other.saved, w.log.calls[1].body.have, [...w.disk.keys()].every(k => k.startsWith('8|'))], [false, undefined, true])
  },
  async logout_clears_everything() {
    const w = world(); await w.get('pdf', 1); await w.run('docForget()')
    assert.strictEqual(w.disk.size, 0)
  },
  async a_broken_store_still_gives_the_file() {
    const w = world(); w.run('DOC.disk = {get: async () => { throw new Error("no") }, set: async () => { throw new Error("no") }, keys: async () => { throw new Error("no") }, del: async () => {}}')
    assert.strictEqual((await w.get('pdf', 1)).blob, 'FILE pdf:1:full')
  },
  async a_cut_connection_is_waited_for_again() {
    const w = world(new Map(), {cuts: 1})
    assert.deepStrictEqual([(await w.get('pdf', 1)).blob, w.log.calls.length], ['FILE pdf:1:full', 2])
  },
  async it_gives_up_after_three_cut_connections() {
    const w = world(new Map(), {cuts: 9})
    await assert.rejects(w.get('pdf', 1), /문서를 만들지 못했습니다/); assert.strictEqual(w.log.calls.length, 3)
  },
  async errors_are_reported_and_can_be_retried() {
    const w = world(new Map(), {fail: true})
    await assert.rejects(w.get('pdf', 1), /문서 변환에 실패/)
    await assert.rejects(w.get('pdf', 1)); assert.strictEqual(w.log.calls.length, 2)
  },
}
;(async () => { let bad = 0; for (const [n, t] of Object.entries(tests)) { try { await t(); console.log('ok', n) } catch (e) { bad++; console.log('FAIL', n, e.message) } } process.exit(bad ? 1 : 0) })()
