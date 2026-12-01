// 사용법 안내와 화면 문구가 지금의 네 단계 흐름과 같은지 시험. 실행: node tests/flow_guide_check.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const root = path.join(__dirname, '..');
const read = name => fs.readFileSync(path.join(root, name), 'utf8');

// 1) 화면 이름에 예전 8단계 번호(04. 06. 등)가 남아 있지 않다
const OLD = /0[1-8]\.? ?(서비스 진입|조건 선택|축제 기획 AI|AI 초안|기획 결과|굿즈 시안|기획안 편집|기획안 작성|최종 검토|제출·저장|저장 및 활용)/;
const shown = ['app_v06.js', 'journey_v06.js', 'backend/plan_form_v06.py', 'backend/workflow_v06.py', 'backend/guided_agent_v06.py', 'backend/goods_doc_v06.py'];
const left = [];
for (const name of shown) read(name).split('\n').forEach((line, i) => {
  const text = line.replace(/^\s*(\/\/|#|""").*$/, '');          // 코드 설명 줄은 화면에 나오지 않는다
  const found = text.match(new RegExp(OLD, 'g'));
  if (found) left.push(name + ':' + (i + 1) + ' ' + found.join(', '));
});
assert.deepStrictEqual(left, []);

// 2) 사용법 안내는 위쪽 진행 표시와 같은 네 단계이고, 번호도 1~4 다
const steps = vm.runInNewContext(read('app_v06.js').match(/const PLAN_STEPS=\[[\s\S]*?\]\}\];/)[0] + 'PLAN_STEPS');
const node = (attrs = {}, kids = []) => ({ attrs, kids });
const text = n => typeof n === 'string' ? n : n && n.kids ? n.kids.map(text).join(' ') : '';
const all = (n, cls, out = []) => { if (n && n.kids) { if (n.attrs && String(n.attrs.class).split(' ').includes(cls)) out.push(n); n.kids.forEach(k => all(k, cls, out)); } return out; };
let routed = null;
const dialog = { kids: [], replaceChildren(...k) { this.kids = k; }, showModal() {}, close() {} };
const box = {
  el: (tag, attrs, ...kids) => node(attrs || {}, kids),
  p: (t, cls) => node({ class: cls || '' }, [t]),
  button: (label, onclick, cls = 'button', attrs = {}) => node({ ...attrs, class: cls, onclick }, [label]),
  $: () => dialog,
};
vm.createContext(box);
vm.runInContext(read('journey_v06.js') + '\nthis.T={guide}', box);
box.route = page => { routed = page; };
box.entryPage = () => 'template';
box.canPlan = () => false;
box.T.guide(false);
const tabs = all(dialog, 'manual-tab').map(text);
assert.deepStrictEqual(tabs, Array.from(steps, (s, i) => (i + 1) + ' ' + s.label));

// 3) 끝까지 넘기면 '1 / 4' 부터 '4 / 4' 까지이고, 마지막 버튼은 지금 열 수 있는 단계로 보낸다
const find = (n, label) => !n || !n.kids ? null : n.attrs && n.attrs.onclick && text(n) === label ? n : n.kids.map(k => find(k, label)).find(Boolean) || null;
for (let i = 1; i < 4; i++) {
  assert.ok(text(dialog).includes(i + ' / 4'), i + ' / 4');
  find(dialog, '다음 단계').attrs.onclick();
}
assert.ok(text(dialog).includes('4 / 4'));
find(dialog, '시작해 보기').attrs.onclick();
assert.strictEqual(routed, 'template');
console.log('flow_guide_check OK');
