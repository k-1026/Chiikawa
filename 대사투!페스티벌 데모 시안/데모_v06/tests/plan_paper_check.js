// 최종 기획안 A4 미리보기의 쪽 나누기 시험. 실행: node tests/plan_paper_check.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const box = { console };
vm.createContext(box);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'plan_paper_v06.js'), 'utf8') + '\nthis.T={paperPaginate}', box);

// 가짜 화면: 쪽 높이는 100. 표는 머리줄 높이(head)와 줄 높이(rows)를 가진다.
const height = n => n.rows ? n.head + n.rows.reduce((a, b) => a + b, 0) : n.h;
const io = {
  newPage: () => [],
  items: page => page.length,
  add: (page, n) => page.push(n),
  pop: page => page.pop(),
  last: page => page[page.length - 1],
  fits: page => page.reduce((a, n) => a + height(n), 0) <= 100,
  kind: n => n.kind || 'block',
  keep: n => !!n.keep,
  rows: n => n.rows.slice(),
  shell: n => ({ id: n.id, kind: 'table', head: n.head, rows: [] }),
  addRow: (t, r) => t.rows.push(r),
  popRow: t => t.rows.pop(),
  rowCount: t => t.rows.length,
};
const run = nodes => box.T.paperPaginate(nodes, io).map(page => Array.from(page, n => n.rows ? n.id + ':' + n.rows.join('+') : n.id));
const same = (nodes, want) => assert.deepStrictEqual(JSON.parse(JSON.stringify(run(nodes))), want);
const b = (id, h, kind) => ({ id, h, kind });

same([b('a', 60), b('b', 40), b('c', 1)], [['a', 'b'], ['c']]);
// 장 제목(새 쪽)과 쪽 나눔 표시. 빈 쪽은 만들지 않는다.
same([b('cover', 50), { kind: 'break' }, { kind: 'break' }, b('toc', 10), b('ch', 10, 'newpage'), b('x', 10)], [['cover'], ['toc'], ['ch', 'x']]);
same([b('ch', 10, 'newpage'), b('x', 10)], [['ch', 'x']]);
// 제목이 쪽 맨 아래에 혼자 남지 않는다
same([b('a', 80), b('h2', 10, 'head'), b('h3', 5, 'head'), b('p', 30)], [['a'], ['h2', 'h3', 'p']]);
// 긴 표는 줄 단위로 나누고 머리줄을 되풀이한다
same([b('a', 50), { id: 't', kind: 'table', head: 10, rows: [20, 20, 30, 40] }], [['a', 't:20+20'], ['t:30+40']]);
// 한 줄도 못 들어가면 제목까지 함께 다음 쪽으로
same([b('a', 80), b('h', 10, 'head'), { id: 't', kind: 'table', head: 10, rows: [20, 20] }], [['a'], ['h', 't:20+20']]);
// 나누지 않는 표(keep)는 다음 쪽에 통째로
same([b('a', 50), { id: 't', kind: 'table', keep: true, head: 10, rows: [25, 25] }], [['a'], ['t:25+25']]);
// 한 쪽보다 큰 것은 그대로 두고 계속 진행한다
same([b('big', 150), b('a', 10)], [['big'], ['a']]);
same([b('h', 10, 'head'), b('big', 150), b('a', 10)], [['h', 'big'], ['a']]);
same([{ id: 't', kind: 'table', head: 10, rows: [200, 20] }], [['t:200'], ['t:20']]);
console.log('plan_paper_check OK');
