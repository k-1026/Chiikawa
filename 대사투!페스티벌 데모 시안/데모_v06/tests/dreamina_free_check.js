// '드리미나에서 직접 만들기' 화면 시험. 실행: node tests/dreamina_free_check.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const code = fs.readFileSync(path.join(__dirname, '..', 'marketing_v06.js'), 'utf8');

const node = (tag, attrs = {}, kids = []) => ({ tag, attrs, kids: kids.filter(k => k !== null && k !== ''), isConnected: true,
  append(...k) { this.kids.push(...k.filter(Boolean)); }, replaceChildren(...k) { this.kids = k.filter(Boolean); }, scrollIntoView() {} });
const text = n => typeof n === 'string' ? n : n && n.kids ? n.kids.map(text).join(' ') : '';
const all = (n, pred, out = []) => { if (n && n.kids) { if (pred(n)) out.push(n); n.kids.forEach(k => all(k, pred, out)); } return out; };
const press = (root, label) => all(root, n => n.tag === 'button' && text(n) === label)[0];

const calls = [], copied = [];
let reply;
const box = {
  console, setTimeout: () => 0, clearTimeout() {}, encodeURIComponent,
  el: (tag, attrs, ...kids) => node(tag, attrs || {}, kids),
  p: (t, cls) => node('p', { class: cls }, [t]),
  button: (label, onclick, cls, attrs = {}) => node('button', { ...attrs, class: cls, onclick }, [label]),
  heading: (a, b) => node('h1', {}, [a, b]),
  outsideLink: (label, href) => node('a', { href }, [label]),
  referenceSearch: () => node('div'),
  waitBox: (text) => node('div', { class: 'wait-box' }, [text]),   // 공용 기다림 표시(docs_v06.js)
  carCopy: t => copied.push(t),
  feedback() {}, route() {}, render() {},
  api: async (url, body) => { calls.push([url, body]); if (reply instanceof Error) throw reply; return reply; },
  S: { user: { id: 1 }, w: { marketing: { jobs: [] } }, status: { features: { video: false } }, page: 'refs' },
};
vm.createContext(box);
vm.runInContext(code + '\nthis.T={videoStudio,mktState}', box);

(async () => {
  // 영상 서비스 키가 없어도 직접 만들기는 켜져 있다
  let screen = box.T.videoStudio('shorts');
  const free = press(screen, '드리미나에서 직접 만들기');
  assert.ok(free, '직접 만들기 버튼');
  assert.ok(!free.attrs.disabled);
  assert.strictEqual(press(screen, '힉스필드로 자동 만들기 (유료)').disabled, true);

  // 링크가 없으면 서버를 부르지 않는다
  await free.attrs.onclick();
  assert.strictEqual(calls.length, 0);
  assert.ok(text(screen).includes('링크를 붙여 넣어'));

  reply = { prompt: '지시문-표식', seconds: 10, ratio: '9:16', may_differ: false,
    images: [{ name: '대키미', url: '/api/marketing/board/daekimi.png' }, { name: '외지몽', url: '/api/marketing/board/oejimong.png' }] };
  box.T.mktState().link = 'https://youtube.com/shorts/abcdefghijk';
  await free.attrs.onclick();
  assert.deepStrictEqual(JSON.parse(JSON.stringify(calls)), [['/api/marketing/free', { link: 'https://youtube.com/shorts/abcdefghijk', character: 'both' }]]);
  const links = all(screen, n => n.tag === 'a' && String(n.attrs.href).startsWith('/api/marketing/board/'));
  assert.deepStrictEqual(links.map(a => [a.attrs.href, Boolean(a.attrs.download)]), [['/api/marketing/board/daekimi.png', true], ['/api/marketing/board/oejimong.png', true]]);
  assert.strictEqual(all(screen, n => n.tag === 'textarea')[0].attrs.value ?? text(all(screen, n => n.tag === 'textarea')[0]), '지시문-표식');
  press(screen, '지시문 복사').attrs.onclick();
  assert.deepStrictEqual(copied, ['지시문-표식']);
  assert.ok(all(screen, n => n.tag === 'a' && n.attrs.href === 'https://dreamina.capcut.com').length, '드리미나 링크');
  for (const phrase of ['9:16', '10초', 'Seedance', '워터마크', '상업적', '대키미 → 외지몽']) assert.ok(text(screen).includes(phrase), phrase);

  // 다른 화면에 다녀와도 준비한 재료가 남는다
  screen = box.T.videoStudio('reels');
  assert.ok(text(screen).includes('지시문 복사'));

  // 실패하면 서버가 알려 준 말을 보여 준다
  reply = new Error('분석하지 못했어요');
  await press(screen, '드리미나에서 직접 만들기').attrs.onclick();
  assert.ok(text(screen).includes('분석하지 못했어요'));
  console.log('dreamina_free_check OK');
})().catch(e => { console.error(e.message || e); process.exit(1); });
