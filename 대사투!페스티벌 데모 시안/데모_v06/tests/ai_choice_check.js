// AI 선택 버튼의 규칙과 작업 결과 확인 반복 시험. 실행: node tests/ai_choice_check.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const code = fs.readFileSync(path.join(__dirname, '..', 'ai_choice_v06.js'), 'utf8');
const box = { console, setTimeout, clearTimeout };
vm.createContext(box);
vm.runInContext(code + '\nthis.T={AIC,AI_ROWS,aiSet,aiSummary,aiBody,aiWait,aiForget,aiKeepUsable}', box);
const { AIC, AI_ROWS, aiSet, aiSummary, aiBody, aiWait, aiForget, aiKeepUsable } = box.T;
const same = (a, b) => assert.deepStrictEqual(JSON.parse(JSON.stringify(a)), b);

(async () => {
  // 기본은 기존 API. 작업별 두 줄이고, 줄마다 따로 켜고 끈다(Claude+GPT, GPT+API, Claude+API 를 모두 만들 수 있다).
  same(AIC.picked, []);
  same(AI_ROWS.map(r => [r.id, r.label]), [['claude', '기획 글'], ['gpt', '마케팅·굿즈 이미지']]);
  same(aiSet([], 'gpt', true), ['gpt']);
  same(aiSet(['gpt'], 'claude', true), ['claude', 'gpt']);
  same(aiSet(['claude', 'gpt'], 'claude', false), ['gpt']);
  same(aiSet(['gpt'], 'gpt', true), ['gpt']);
  same(aiSet(['gpt'], 'gpt', false), []);

  // 접힌 상태에서 보이는 요약
  assert.strictEqual(aiSummary([]), '무료 API');
  assert.strictEqual(aiSummary(['claude', 'gpt']), 'Claude + GPT (유료)');
  assert.strictEqual(aiSummary(['gpt']), 'GPT + API (유료 포함)');
  assert.strictEqual(aiSummary(['claude']), 'Claude + API (유료 포함)');

  // 고른 값은 결과를 만드는 요청에만 붙는다
  // 기획봇 대화·기획안·설명 글은 무료여도 언제나 뒤에서 처리해 달라고(background) 보낸다
  same(aiBody('/api/chat', { question: 'q' }), { question: 'q', background: true });
  same(aiBody('/api/marketing/carousel', { a: 1 }), { a: 1 });
  AIC.picked = ['claude', 'gpt'];
  for (const route of ['/api/chat', '/api/chat/edit', '/api/plan', '/api/plan/narrative'])
    same(aiBody(route, { a: 1 }), { a: 1, background: true, ai: ['claude', 'gpt'] });
  for (const route of ['/api/marketing/carousel', '/api/goods/design'])
    same(aiBody(route, { a: 1 }), { a: 1, ai: ['claude', 'gpt'] });
  same(aiBody('/api/workspace', { a: 1 }), { a: 1 });
  same(aiBody('/api/goods/recommend', { a: 1 }), { a: 1 });
  assert.strictEqual(aiBody('/api/chat', undefined), undefined);

  // 한쪽이라도 못 쓰게 되면 다른 구성으로 몰래 바꾸지 않고 선택을 해제한다
  const options = [{ id: 'claude', connected: false }, { id: 'gpt', connected: true }];
  same(aiKeepUsable(['claude', 'gpt'], { options, allowed: true }), []);
  same(aiKeepUsable(['gpt'], { options, allowed: true }), ['gpt']);
  same(aiKeepUsable(['gpt'], { options, allowed: false }), []);

  // 로그아웃하면 선택이 남지 않는다
  aiForget();
  same(AIC.picked, []);

  // 작업 결과 확인: 진행 중 → 완료, 잠깐 끊겨도 이어 확인
  const replies = [{ state: 'running' }, new Error('network'), { state: 'done', result: { ok: 1 } }];
  const get = async url => { assert.strictEqual(url, '/api/jobs/abc'); const r = replies.shift(); if (r instanceof Error) throw r; return r; };
  same(await aiWait('abc', { get, sleep: async () => {} }), { ok: 1 });
  { // 두 작업이 같이 돌아도 진행 상황은 각자 받는다
    const seen = { a: [], b: [] }, steps = id => { let n = 0; return async () => (++n < 2 ? { state: 'running', progress: { id } } : { state: 'done', result: id }) }
    const [x, y] = await Promise.all([aiWait('a', { get: steps('a'), sleep: async () => {}, onProgress: p => seen.a.push(p.id) }), aiWait('b', { get: steps('b'), sleep: async () => {}, onProgress: p => seen.b.push(p.id) })])
    same([x, y, seen.a, seen.b], ['a', 'b', ['a'], ['b']])
  }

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
  const { aiDock, aiDockHide, aiWatch, aiDone, aiPick, aiNames } = vm.runInContext('({aiDock,aiDockHide,aiWatch,aiDone,aiPick,aiNames})', box);
  // 같은 글의 '무료 API' 버튼이 줄마다 있으므로 id 로 찾는다
  const byId = (n, id) => !n || !n.kids ? null : n.attrs && n.attrs.id === id ? n : n.kids.map(k => byId(k, id)).find(Boolean) || null;
  const opt = (row, kind) => byId(host, 'ai-opt-' + row + '-' + kind);
  const pressed = (row, kind) => opt(row, kind).attrs['aria-pressed'];
  let loads = 0, claudeConnected = true, claudeVia = null, gptConnected = true, gptVia = null;
  box.api = async () => { loads++; return { options: [{ id: 'claude', connected: claudeConnected, ...(claudeVia ? { via: claudeVia } : {}) }, { id: 'gpt', connected: gptConnected, ...(gptVia ? { via: gptVia } : {}) }], allowed: true, limit: 10, remaining: 10 }; };
  const settle = () => new Promise(r => setImmediate(r));
  const host = node();
  host.hidden = true;
  aiDock(host);
  await settle();
  const toggle = () => find(host, 'AI 선택');
  assert.strictEqual(host.hidden, false);
  assert.ok(text(host).includes('무료 API'));
  assert.strictEqual(toggle().attrs['aria-expanded'], 'false');
  assert.strictEqual(opt('claude', 'paid'), null);          // 접힌 상태에는 선택 버튼이 없다
  assert.ok(text(toggle()).includes('▲'));
  toggle().attrs.onclick();
  assert.strictEqual(toggle().attrs['aria-expanded'], 'true');
  assert.ok(text(toggle()).includes('▼'));
  for (const label of ['기획 글', '마케팅·굿즈 이미지']) assert.ok(text(host).includes(label), label);
  assert.ok(!text(host).includes('구독'));                    // API 키 연결이라 '구독'이라고 부르지 않는다
  same(['claude', 'gpt'].map(r => [text(opt(r, 'free')), text(opt(r, 'paid'))]), [['무료 API', 'Claude'], ['무료 API', 'GPT']]);
  same(['claude', 'gpt'].map(r => [pressed(r, 'free'), pressed(r, 'paid')]), [['true', 'false'], ['true', 'false']]);
  opt('claude', 'paid').attrs.onclick();
  opt('gpt', 'paid').attrs.onclick();
  same(AIC.picked, ['claude', 'gpt']);
  opt('gpt', 'paid').attrs.onclick();                       // 켠 것을 다시 눌러도 그대로
  same(AIC.picked, ['claude', 'gpt']);
  opt('gpt', 'free').attrs.onclick();
  same(AIC.picked, ['claude']);
  same([pressed('gpt', 'free'), pressed('gpt', 'paid')], ['true', 'false']);
  assert.ok(text(host).includes('남은 횟수'));
  toggle().attrs.onclick();
  assert.strictEqual(opt('gpt', 'paid'), null);
  assert.ok(text(toggle()).includes('Claude + API (유료 포함)'));   // 접어도 유료를 고른 것은 보인다

  // 유료 작업이 끝나면 남은 횟수를 다시 읽는다
  const before = loads;
  aiDone();
  await settle();
  assert.strictEqual(loads, before + 1);

  // 화면의 안내 문구는 선택이 바뀌면 따라 바뀐다(마케팅 문구는 GPT 만 바꾼다)
  const seen = [];
  aiWatch(node(), () => seen.push(aiNames()));
  aiPick('gpt', true);
  aiPick('gpt', false);
  same(seen, ['Google Gemini', 'OpenAI GPT', 'Google Gemini']);

  // 연결 안 된 AI 는 누를 수 없고 이유가 보인다. 선택된 것처럼 보이지 않는다. 다른 줄은 그대로 쓸 수 있다.
  claudeConnected = false;
  aiDone();
  await settle();
  toggle().attrs.onclick();
  same(AIC.picked, []);
  assert.strictEqual(opt('claude', 'paid').attrs.disabled, true);
  assert.strictEqual(pressed('claude', 'paid'), 'false');
  assert.strictEqual(pressed('claude', 'free'), 'true');
  // Claude 는 본인 계정 연동이 필요하다고 안내한다(배포 사이트). 연결 안 됨 이라고만 하지 않는다.
  assert.ok(text(host).includes('기관 비용'), text(host));            // 배포 사이트: 기관 API 키(기관 비용)로 쓸 수 있다
  assert.ok(text(host).includes('시뮬레이션'), text(host));

  // 시뮬레이션: 내 Claude 구독으로 연결되면 고를 수 있고, 구독을 쓴다고 보인다
  claudeConnected = true; claudeVia = 'subscription';
  aiDone();
  await settle();
  assert.strictEqual(opt('claude', 'paid').attrs.disabled, false);
  assert.ok(text(opt('claude', 'paid')).includes('내 구독'), text(opt('claude', 'paid')));
  aiPick('claude', true);
  assert.ok(text(host).includes('내 Claude 구독') && text(host).includes('무료 시연'), text(host));
  assert.ok(!text(toggle()).includes('유료'), text(toggle()));
  aiPick('claude', false);
  claudeConnected = false; claudeVia = null;
  aiDone();
  await settle();

  // GPT: 배포 사이트에서는 계정 연동 안내, 시뮬레이션에서는 내 ChatGPT 계정으로 굿즈 시안 그림만
  gptConnected = false;
  aiDone();
  await settle();
  assert.strictEqual(opt('gpt', 'paid').attrs.disabled, true);
  assert.ok(text(host).includes('GPT') && text(host).includes('기관 비용'), text(host));
  gptConnected = true; gptVia = 'subscription';
  aiDone();
  await settle();
  assert.ok(text(opt('gpt', 'paid')).includes('내 계정'), text(opt('gpt', 'paid')));
  aiPick('gpt', true);
  assert.ok(text(host).includes('굿즈 시안 그림'), text(host));
  // 내 계정으로만 쓰면 '유료·기관 비용'으로 보이지 않고, 마케팅 문구는 그대로 무료 API(Gemini)로 간다
  assert.ok(!text(host).includes('유료 API(기관 비용)'), text(host));
  assert.ok(!text(toggle()).includes('유료'), text(toggle()));
  assert.strictEqual(aiNames(), 'Google Gemini');
  aiPick('gpt', false);
  gptVia = null;
  aiDone();
  await settle();
  assert.strictEqual(opt('gpt', 'paid').attrs.disabled, false);

  // 로그인 전 화면과 로그아웃에서는 숨기고, 다시 로그인하면 접힌 상태로 시작한다
  aiDockHide(host);
  assert.strictEqual(host.hidden, true);
  aiForget();
  aiDock(host);
  assert.strictEqual(toggle().attrs['aria-expanded'], 'false');

  // 내 컴퓨터 전용 구독 연결: API 가 아니라 구독이라고 알리고, GPT 는 굿즈 이미지만 맡는다
  aiForget();
  box.api = async () => ({ local: true, options: [{ id: 'claude', connected: true }, { id: 'gpt', connected: false }], allowed: true, limit: 10, remaining: 9 });
  aiDock(host);
  await settle();
  toggle().attrs.onclick();
  assert.ok(text(host).includes('Codex 설치 필요'));
  assert.ok(text(host).includes('굿즈 시안 이미지'));
  assert.ok(!text(host).includes('마케팅·굿즈 이미지'));
  opt('claude', 'paid').attrs.onclick();
  assert.ok(text(host).includes('이 컴퓨터의 구독 사용'));
  assert.ok(!text(host).includes('유료 API'));
  assert.ok(text(toggle()).includes('Claude + API (내 구독 포함)'));
  assert.ok(text(host).includes('남은 횟수 9 / 10'));
  // 서버가 횟수 제한 없음(unlimited)이라고 알리면 남은 횟수 대신 그렇게 보인다
  aiForget();
  box.api = async () => ({ local: true, unlimited: ['claude', 'gpt'], options: [{ id: 'claude', connected: true }, { id: 'gpt', connected: true }], allowed: true, limit: 10, remaining: 0 });
  aiDock(host);
  await settle();
  toggle().attrs.onclick();
  opt('claude', 'paid').attrs.onclick();
  assert.ok(text(host).includes('횟수 제한 없음'));
  assert.ok(!text(host).includes('남은 횟수'));
  AIC.picked = ['claude', 'gpt'];
  assert.strictEqual(vm.runInContext('aiNames()', box), 'Google Gemini');
  console.log('ai_choice_check OK');
})().catch(e => { console.error(e); process.exit(1); });
