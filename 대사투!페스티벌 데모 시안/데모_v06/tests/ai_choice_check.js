// AI 선택 버튼의 규칙과 작업 결과 확인 반복 시험. 실행: node tests/ai_choice_check.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const code = fs.readFileSync(path.join(__dirname, '..', 'ai_choice_v06.js'), 'utf8');
const box = { console, setTimeout, clearTimeout };
vm.createContext(box);
vm.runInContext(code + '\nthis.T={AIC,aiToggle,aiBody,aiWait,aiForget,aiKeepUsable}', box);
const { AIC, aiToggle, aiBody, aiWait, aiForget, aiKeepUsable } = box.T;
const same = (a, b) => assert.deepStrictEqual(JSON.parse(JSON.stringify(a)), b);

(async () => {
  // 기본은 무료. 유료는 둘 다 고를 수 있고, 무료를 누르면 모두 해제된다.
  same(AIC.picked, []);
  same(aiToggle([], 'claude'), ['claude']);
  same(aiToggle(['claude'], 'gpt'), ['claude', 'gpt']);
  same(aiToggle(['claude', 'gpt'], 'claude'), ['gpt']);
  same(aiToggle(['gpt'], 'gpt'), []);
  same(aiToggle(['claude', 'gpt'], 'free'), []);

  // 고른 값은 결과를 만드는 요청에만 붙는다
  same(aiBody('/api/chat', { question: 'q' }), { question: 'q' });
  AIC.picked = ['gpt', 'claude'];
  for (const route of ['/api/chat', '/api/chat/edit', '/api/plan', '/api/plan/narrative', '/api/marketing/carousel'])
    same(aiBody(route, { a: 1 }), { a: 1, ai: ['gpt', 'claude'] });
  same(aiBody('/api/workspace', { a: 1 }), { a: 1 });
  assert.strictEqual(aiBody('/api/chat', undefined), undefined);

  // 연결이 끊기거나 허용이 풀린 모델은 선택에서 빠진다
  const options = [{ id: 'claude', connected: false }, { id: 'gpt', connected: true }];
  same(aiKeepUsable(['gpt', 'claude'], { options, allowed: true }), ['gpt']);
  same(aiKeepUsable(['gpt'], { options, allowed: false }), []);

  // 로그아웃하면 선택이 남지 않는다
  aiForget();
  same(AIC.picked, []);

  // 작업 결과 확인: 진행 중 → 완료, 잠깐 끊겨도 이어 확인
  const replies = [{ state: 'running' }, new Error('network'), { state: 'done', result: { ok: 1 } }];
  const get = async url => { assert.strictEqual(url, '/api/jobs/abc'); const r = replies.shift(); if (r instanceof Error) throw r; return r; };
  same(await aiWait('abc', { get, sleep: async () => {} }), { ok: 1 });

  // 서버가 알려 준 실패는 그 말 그대로
  await assert.rejects(aiWait('abc', { get: async () => ({ state: 'error', error: '한도', status: 429 }), sleep: async () => {} }),
    e => e.message === '한도' && e.status === 429);
  // 작업을 찾지 못하면(404) 바로 멈춘다
  let calls = 0;
  await assert.rejects(aiWait('abc', { get: async () => { calls++; const e = new Error('없음'); e.status = 404; throw e; }, sleep: async () => {} }), /없음/);
  assert.strictEqual(calls, 1);
  // 계속 끊기거나 너무 오래 걸리면 멈춘다
  calls = 0;
  await assert.rejects(aiWait('abc', { get: async () => { calls++; throw new Error('network'); }, sleep: async () => {} }), /확인하지 못했/);
  assert.strictEqual(calls, 20);
  let time = 0;
  await assert.rejects(aiWait('abc', { get: async () => ({ state: 'running' }), sleep: async ms => { time += ms; }, now: () => time }), /너무 오래/);
  // 왼쪽 아래 선택 창: 접혀 있다가 화살표를 누르면 열리고, 다시 누르면 숨는다
  const node = (attrs = {}, kids = []) => ({ attrs, kids, hidden: false, isConnected: true,
    replaceChildren(...next) { this.kids = next; }, querySelector() { return null; } });
  box.el = (tag, attrs, ...kids) => node(attrs, kids);
  box.p = (text, cls) => node({ class: cls }, [text]);
  box.button = (label, onclick, cls, attrs = {}) => node({ ...attrs, class: cls, onclick }, [label]);
  box.api = async () => ({ options: [{ id: 'claude', connected: true }, { id: 'gpt', connected: true }], allowed: true, limit: 10, remaining: 10 });
  const text = n => typeof n === 'string' ? n : n && n.kids ? n.kids.map(text).join(' ') : '';
  const find = (n, label) => !n || !n.kids ? null : n.attrs && n.attrs.onclick && text(n).includes(label) ? n : n.kids.map(k => find(k, label)).find(Boolean) || null;
  const { aiDock, aiDockHide, aiWatch, aiDone, aiPick } = vm.runInContext('({aiDock,aiDockHide,aiWatch,aiDone,aiPick})', box);
  const host = node();
  host.hidden = true;
  aiDock(host);
  await new Promise(r => setImmediate(r));
  const toggle = () => find(host, 'AI 선택');
  assert.strictEqual(host.hidden, false);
  assert.ok(text(host).includes('무료 API'));
  assert.strictEqual(toggle().attrs['aria-expanded'], 'false');
  assert.strictEqual(find(host, 'Claude'), null);          // 접힌 상태에는 선택 버튼이 없다
  assert.ok(text(toggle()).includes('▲'));
  toggle().attrs.onclick();
  assert.strictEqual(toggle().attrs['aria-expanded'], 'true');
  assert.ok(text(toggle()).includes('▼'));
  find(host, 'Claude').attrs.onclick();
  find(host, 'GPT').attrs.onclick();
  same(AIC.picked, ['claude', 'gpt']);
  toggle().attrs.onclick();
  assert.strictEqual(find(host, '역할 바꾸기'), null);
  assert.ok(text(toggle()).includes('Claude → GPT (유료)'));   // 접어도 유료를 고른 것은 보인다

  // 검토 결과가 오면 놓치지 않게 창을 연다
  aiDone({ ai_notes: ['GPT 검토를 마치지 못했어요.'] });
  assert.strictEqual(toggle().attrs['aria-expanded'], 'true');
  assert.ok(text(host).includes('지난 작업: GPT 검토를 마치지 못했어요.'));

  // 화면의 안내 문구는 선택이 바뀌면 따라 바뀐다
  const seen = [];
  aiWatch(node(), () => seen.push(AIC.picked.length));
  aiPick('free');
  same(seen, [2, 0]);

  // 로그인 전 화면과 로그아웃에서는 숨기고, 다시 로그인하면 접힌 상태로 시작한다
  aiDockHide(host);
  assert.strictEqual(host.hidden, true);
  aiForget();
  aiDock(host);
  assert.strictEqual(toggle().attrs['aria-expanded'], 'false');
  console.log('ai_choice_check OK');
})().catch(e => { console.error(e); process.exit(1); });
