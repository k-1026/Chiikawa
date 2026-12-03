// carousel_v06.js 의 문구 확인·줄바꿈·게시 글 시험. (tests/test_carousel_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const ctx = {console}
vm.createContext(ctx)
vm.runInContext(fs.readFileSync(__dirname + '/../carousel_v06.js', 'utf8'), ctx)
const run = (code, vars = {}) => { Object.assign(ctx, vars); return JSON.parse(vm.runInContext('JSON.stringify(' + code + ')', ctx)) }

const input = {topic: '대구 사투리 축제', name: '대사투! 페스티벌', date: '2027-05-03', place: '두류공원', price: '1,000원', join: '', extra: ''}
const draft = (patch = {}) => {
  const roles = ['cover', 'stake', 'idea', 'idea', 'recap', 'cta']
  const d = {slides: roles.map(role => ({role, headline: '짧은 제목', body: '짧은 본문'})), caption: {text: '첫 줄', hashtags: ['#대구']}, alt: '대체 글'}
  for (const [i, change] of Object.entries(patch)) Object.assign(d.slides[i], change)
  return d
}
const problems = d => run('carProblems(d, input)', {d, input})

assert.deepStrictEqual(problems(draft()), [])
// 입력한 숫자는 모양이 달라도 쓸 수 있다
assert.deepStrictEqual(problems(draft({2: {body: '2027년 5월 3일, 1000원'}})), [])
// 입력에 없는 숫자
let found = problems(draft({3: {body: '선착순 500명'}}))
assert.strictEqual(found.length, 1); assert.match(found[0], /4번째 장.*500/)
// 게시 글과 대체 글의 숫자도 본다
assert.match(problems({...draft(), caption: {text: '9월에 만나요', hashtags: []}})[0], /게시 글.*9/)
assert.match(problems({...draft(), alt: '7마리'})[0], /대체 글.*7/)
// 빈칸
for (const blank of ['○○에서', '{{장소}}', '[장소] 안내', 'OO시']) assert.match(problems(draft({1: {body: blank}}))[0], /빈칸/, blank)
// 글자 수
assert.match(problems(draft({0: {headline: '가'.repeat(19)}}))[0], /1번째 장 제목.*18/)
assert.match(problems(draft({0: {headline: '가 나 다 라 마 바 사'}}))[0], /6어절/)
assert.match(problems(draft({1: {headline: '가'.repeat(23)}}))[0], /22/)
assert.match(problems(draft({2: {body: '가'.repeat(71)}}))[0], /70/)
assert.deepStrictEqual(problems(draft({4: {body: '가'.repeat(150)}})), [])
assert.match(problems(draft({4: {body: '가'.repeat(161)}}))[0], /160/)
assert.match(problems(draft({2: {headline: '  '}}))[0], /3번째 장 제목/)
// 게시 글: 링크, 해시태그 수, 길이
assert.match(problems({...draft(), caption: {text: 'https://a.kr', hashtags: []}})[0], /링크/)
assert.match(problems({...draft(), caption: {text: '글', hashtags: ['#a', '#b', '#c', '#d', '#e', '#f']}})[0], /5개/)
assert.match(problems({...draft(), caption: {text: '가'.repeat(2201), hashtags: []}})[0], /2200/)
assert.match(problems({...draft(), caption: {text: ' ', hashtags: []}})[0], /게시 글/)

assert.strictEqual(run('carCaption(c)', {c: {text: ' 첫 줄 ', hashtags: ['#대구', '#축제']}}), '첫 줄\n\n#대구 #축제')
assert.deepStrictEqual(run('carTags(t)', {t: '대구  #축제,#대구 '}), ['#대구', '#축제'])
// 줄바꿈: 어절 단위, 긴 낱말은 글자 단위, 줄바꿈 문자는 유지
const wrap = (text, width) => run('carWrap(s => Array.from(s).length * 10, text, width)', {text, width})
assert.deepStrictEqual(wrap('가나 다라 마바', 50), ['가나 다라', '마바'])
assert.deepStrictEqual(wrap('가나다라마바사', 30), ['가나다', '라마바', '사'])
assert.deepStrictEqual(wrap('가\n나', 50), ['가', '나'])
// 게시 글: 이미지 에이전트 결과면 그 캡션을, 아니면 문구 초안을 쓴다
assert.strictEqual(run('carPostText(c)', {c: {agentCaption: '에이전트 캡션 #대사투', draft: null}}), '에이전트 캡션 #대사투')
assert.strictEqual(run('carPostText(c)', {c: {agentCaption: null, draft: {caption: {text: '초안', hashtags: ['#대구']}}}}), '초안\n\n#대구')
// 화면에 이미지 에이전트 단추가 있고, 그 요청은 서버의 카드뉴스 에이전트로 간다
const src = fs.readFileSync(__dirname + '/../carousel_v06.js', 'utf8')
assert.ok(src.includes("'이미지 에이전트로 디자인까지 자동 만들기'")); assert.ok(src.includes("api('/api/marketing/cardnews-agent'")); assert.ok(src.includes("bgStart('instagram','카드뉴스','insta'") && src.includes("progress:()=>c.agentProgress") && src.includes("bgEnd('instagram'"), '카드뉴스는 뒤에서 만드는 중으로 보인다')
// 보내는 곳 안내: 배포 사이트는 문구 AI 하나, 시뮬레이션(내 Claude 구독)은 이미지 에이전트가 Claude·GPT 를 쓴다고 따로 알린다
ctx.aiNames = () => 'Google Gemini'
ctx.AIC = {info: {options: [{id: 'claude', connected: false}]}}
assert.match(run('carSendNote()'), /^누르면 위에 적은 내용을 AI\(Google Gemini\)에 보내요/)
ctx.AIC = {info: {options: [{id: 'claude', connected: true, via: 'subscription'}]}}
const note = run('carSendNote()')
assert.match(note, /카드뉴스 만들기.*Claude.*GPT/); assert.match(note, /다시 찍을 때는 AI 에 보내지 않아요/)   // 시뮬레이션은 버튼 하나
// 시뮬레이션: 다 만든 뒤 문구만 고쳐 다시 찍는 요청이 있고, 브라우저로 그린 카드에도 장 번호가 없다
assert.ok(src.includes("api('/api/marketing/cardnews-redraw'") && src.includes("'고친 문구로 다시 찍기'"))
assert.ok(!/fillText\(\(index\+1\)\+' \/ '\+total/.test(src), '장 번호를 그리지 않는다')
console.log('ok')
