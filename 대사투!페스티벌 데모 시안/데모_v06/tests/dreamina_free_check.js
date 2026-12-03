// 쇼츠·릴스 영상 만들기 화면 시험('무료로 만들기 (드리미나에서 직접)' 포함). tests/test_motion_screen_v06.py 가 node 로 실행한다.
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const code = fs.readFileSync(path.join(__dirname, '..', 'marketing_v06.js'), 'utf8');

const node = (tag, attrs = {}, kids = []) => ({ tag, attrs, kids: kids.filter(k => k !== null && k !== ''), isConnected: true,
  append(...k) { this.kids.push(...k.filter(Boolean)); }, replaceChildren(...k) { this.kids = k.filter(Boolean); }, scrollIntoView() {} });
const text = n => typeof n === 'string' ? n : n && n.kids ? n.kids.map(text).join(' ') : '';
const all = (n, pred, out = []) => { if (n && n.kids) { if (pred(n)) out.push(n); n.kids.forEach(k => all(k, pred, out)); } return out; };
const press = (root, label) => all(root, n => n.tag === 'button' && text(n) === label)[0];

const FREE = '무료로 만들기 (드리미나에서 직접)';
const calls = [], copied = [];
let reply;
const box = {
  console, setTimeout: () => 0, clearTimeout() {}, encodeURIComponent,
  el: (tag, attrs, ...kids) => node(tag, attrs || {}, kids),
  p: (t, cls) => node('p', { class: cls }, [t]),
  button: (label, onclick, cls, attrs = {}) => node('button', { ...attrs, class: cls, onclick }, [label]),
  heading: (a, b) => node('h1', {}, [a, b]),
  outsideLink: (label, href) => node('a', { href }, [label]),
  referenceSearch: () => node('div', { class: 'ref-search-fake' }),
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
  const free = press(screen, FREE);
  assert.ok(free, '직접 만들기 버튼');
  assert.ok(!free.attrs.disabled);
  assert.strictEqual(press(screen, '자동으로 만들기 (유료 · 준비 중)').disabled, true, '연결 전에는 준비 중이라고 알려 준다');

  // 찾기 → 링크 → 캐릭터 → 만들기 순서. 제목은 메뉴 이름과 같다
  const order = screen.kids.map(k => k.tag === 'h1' ? 'title' : k.attrs.class === 'ref-search-fake' ? 'search' : all(k, n => n.attrs.id === 'f-mkt-link').length ? 'form' : null).filter(Boolean);
  assert.deepStrictEqual(order, ['title', 'search', 'form']);
  assert.ok(text(screen.kids[0]).startsWith('쇼츠 영상 만들기'), text(screen.kids[0]));
  assert.ok(text(box.T.videoStudio('reels').kids[0]).startsWith('릴스 영상 만들기'));
  assert.deepStrictEqual(all(screen, n => n.tag === 'label').map(text).filter(t => /^\d\./.test(t)).map(t => t.slice(0, 2)), ['2.', '3.']);

  // 관리자용 연결 안내는 최고관리자에게만, 방법 설명은 접어 둔다
  assert.ok(!/운영자|키를 서버/.test(text(screen)), '일반 사용자에게 서버 설정 이야기를 하지 않는다');
  box.S.user.role = 'owner';
  assert.ok(text(box.T.videoStudio('shorts')).includes('최고관리자'), '최고관리자에게는 연결 안내');
  box.S.user.role = 'manager';
  const guide = all(screen, n => n.tag === 'details')[0];
  assert.ok(guide && !guide.attrs.open && text(guide).includes('무료로 만들기') && text(guide).includes('자동으로 만들기'), '두 방법의 차이는 접어 둔다');
  box.S.status.features.video = true;
  assert.ok(press(box.T.videoStudio('shorts'), '자동으로 만들기 (유료)'), '연결되면 유료 단추 이름');
  box.S.status.features.video = false;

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

  // 쇼츠와 릴스는 따로 돈다: 릴스 화면에는 쇼츠에서 준비한 재료가 섞이지 않는다
  assert.ok(!text(box.T.videoStudio('reels')).includes('지시문 복사'));
  // 다른 화면에 다녀와도 준비한 재료가 남는다
  screen = box.T.videoStudio('shorts');
  assert.ok(text(screen).includes('지시문 복사'));

  // 실패하면 서버가 알려 준 말을 보여 준다
  reply = new Error('분석하지 못했어요');
  await press(screen, FREE).attrs.onclick();
  assert.ok(text(screen).includes('분석하지 못했어요'));
  console.log('dreamina_free_check OK');
})().catch(e => { console.error(e.message || e); process.exit(1); });
