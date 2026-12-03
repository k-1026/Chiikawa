// SNS 마케팅 AI 의 단계 흐름(marketing_v06.js). 축제 기획 AI 처럼 번호 단계가 보이는지 본다.
// 화면 도우미는 app_v06.js 대신 작은 가짜를 쓴다. (tests/test_motion_screen_v06.py 가 node 로 실행한다)
const fs = require('fs'), vm = require('vm'), assert = require('assert')
const code = fs.readFileSync(__dirname + '/../marketing_v06.js', 'utf8')
const navCode = fs.readFileSync(__dirname + '/../nav_v06.js', 'utf8')   // 잠금 안내(stepGo 등)는 메뉴와 같은 것을 쓴다

function node(tag, attrs = {}, ...children) {
  const n = {tag, attrs: {...attrs}, children: [], append(...c) { this.children.push(...c) }, replaceChildren(...c) { this.children = c.flat(Infinity).filter(x => x != null && x !== false) }}
  n.append(...children.flat(Infinity).filter(x => x != null && x !== false))
  return n
}
const text = n => n == null ? '' : typeof n === 'object' ? n.children.map(text).join(' ') : String(n)
const all = (n, pred, out = []) => { if (n && typeof n === 'object') { if (pred(n)) out.push(n); n.children.forEach(c => all(c, pred, out)) } return out }
const buttons = n => all(n, x => x.tag === 'button')

function world({local = false, role = 'owner', jobs, car, up, motion = []} = {}) {
  const routes = [], said = []
  const ctx = {console, setTimeout, clearTimeout, snsPostedCard: () => null, S: {user: {id: 1, role}, status: {features: {local_motion: local}}, w: jobs ? {marketing: {jobs}} : {}, ...(car ? {car: {user: 1, files: car}} : {})},
    ...(up ? {UP: {cards: {ytvideo: {items: up}, reel: {items: []}, carousel: {items: []}}}} : {}),
    el: node, p: (t, c = '') => node('p', {class: c}, t), heading: (t, d) => node('div', {class: 'page-heading'}, node('h1', {}, t), node('p', {}, d)),
    button: (t, fn, kind = 'button secondary', attrs = {}) => node('button', {class: kind, onclick: fn, ...attrs}, t),
    areaTabs: (label, items) => node('div', {class: 'area-tabs', 'aria-label': label}, ...items.map(([t, on, target]) => node('button', {'aria-selected': String(on), onclick: () => routes.push(target)}, t))),
    render: () => {}, api: url => url === '/api/motion/list' ? Promise.resolve({jobs: motion}) : Promise.reject(new Error(url)), route: page => routes.push(page), feedback: (...a) => said.push(a), motionSection: () => node('div', {class: 'motion-studio'}, '마스코트 챌린지 영상 (쇼츠·릴스 시연)')}
  vm.createContext(ctx); vm.runInContext(code, ctx); vm.runInContext(navCode, ctx)
  return {routes, said, ctx, run: c => vm.runInContext(c, ctx)}
}
const click = b => b.attrs.onclick()
const press = (view, label) => { const b = buttons(view).find(x => text(x).trim() === label); assert.ok(b, label + ' 단추가 없어요: ' + buttons(view).map(text)); return click(b) }
const pickSns = (w, name) => { press(w.run('mktStart()'), name + ' 고르기 →'); return w.run('mktStart()') }

const tests = {
  youtube_video_is_shown_as_background_work() {
    assert.ok(code.includes("bgStart(W.bg,W.label+' 분석',bgPage,'중'"), '무료로 만들기(드리미나)도 뒤에서 만드는 중으로 보인다')
    assert.ok(code.includes("bgStart(W.bg,W.label,bgPage,'만드는 중'") && code.includes("bgEnd(W.bg,"), '영상 만들기는 뒤에서 만드는 중으로 보인다')
    assert.ok(code.includes("shorts:{bg:'youtube'") && code.includes("reels:{bg:'reels'"), '쇼츠와 릴스는 따로 표시한다')
  },
  async video_status_is_checked_on_other_screens_while_background_chip_runs() {
    // 인스타그램 화면에 있어도 유튜브 영상이 완성되면 '완료' 표시로 바꾼다
    const w = world({jobs: [{id: 'a', state: 'in_progress'}]}), ended = []
    w.run('S.page = "home"'); w.ctx.bgRunning = k => k === 'youtube'; w.ctx.bgEnd = (...a) => ended.push(a)
    w.ctx.api = async () => ({marketing: {jobs: [{id: 'a', state: 'completed'}]}}); w.run('mktRefresh = () => {}')
    w.run('mktPoll(0)'); await new Promise(r => setTimeout(r, 20))
    assert.strictEqual(ended.length, 1, '완성되면 표시를 완료로'); assert.strictEqual(ended[0][3], true)
  },
  async my_results_show_challenge_videos_on_my_computer() {
    // 내 컴퓨터(시뮬레이션)에서 만든 마스코트 챌린지 영상이 '내 결과물'에도 보인다
    const motion = [{id: 'm1', state: 'completed', at: 1796214209, video_url: 'https://example.test/m.mp4'}, {id: 'm2', state: 'failed', at: 1796206811}]
    const w = world({local: true, motion}); const view = w.run('marketingResults()')
    await new Promise(r => setTimeout(r, 0)); await new Promise(r => setTimeout(r, 0))
    const t = text(view)
    assert.ok(t.includes('마스코트 챌린지 영상'), t)
    assert.ok(!t.includes('아직 만든 영상이 없어요'), '영상이 있으면 비었다고 하지 않는다: ' + t)
    assert.ok(all(view, n => n.tag === 'video' && n.attrs.src === 'https://example.test/m.mp4').length === 1, '완성 영상은 바로 보여 준다')
    press(view, '챌린지 영상 화면으로'); assert.strictEqual(w.routes.join(), 'motion')
  },
  async my_results_without_motion_stay_as_before() {
    const w = world(); const view = w.run('marketingResults()'); await new Promise(r => setTimeout(r, 0))
    assert.ok(text(view).includes('아직 만든 영상이 없어요')); assert.ok(!text(view).includes('챌린지'))
  },
  steps_open_one_after_another() {
    const w = world(); assert.strictEqual(w.run('mktFlowStep()'), 1, '처음에는 1단계만')
    press(pickSns(w, 'YouTube'), '쇼츠 영상 만들기 →')
    assert.deepStrictEqual(w.routes, ['refs']); assert.strictEqual(w.run('mktFlowStep()'), 2, '만들 것을 고르면 만들기가 열린다')
    assert.strictEqual(world({jobs: [{id: 'a', state: 'in_progress'}]}).run('mktFlowStep()'), 2, '만드는 중인 영상이 있으면 2단계')
    assert.strictEqual(world({jobs: [{id: 'a', state: 'completed'}]}).run('mktFlowStep()'), 3, '완성한 영상이 있으면 올리기가 열린다')
    assert.strictEqual(world({car: [{name: '1.jpg'}]}).run('mktFlowStep()'), 3, '만든 카드뉴스가 있으면 올리기가 열린다')
    assert.strictEqual(world({up: [{key: 'x'}]}).run('mktFlowStep()'), 3, '게시 카드에 넣은 것이 있으면 올리기가 열린다')
  },
  locked_steps_show_a_short_red_notice() {
    const w = world(); const [, bar] = w.run('mktHeader("mktstart")'); const steps = buttons(bar)
    assert.deepStrictEqual(steps.map(b => b.attrs['aria-disabled'] || 'false'), ['false', 'true', 'true'])
    click(steps[1]); click(steps[2])
    assert.deepStrictEqual(w.routes, [])
    assert.deepStrictEqual(w.said.map(a => a[0]), ['1단계에서 만들 것을 먼저 골라 주세요.', '1단계에서 만들 것을 먼저 골라 주세요.'])
    assert.ok(w.said.every(([, bad, ms, small]) => bad === true && ms <= 2000 && small === true))
    const made = world({jobs: [{id: 'a', state: 'completed'}]}); click(buttons(made.run('mktHeader("refs")')[1])[2])
    assert.deepStrictEqual(made.routes, ['upload'])
  },
  name_is_sns_marketing_ai() {
    const w = world(); const [tabs] = w.run('mktHeader("mktstart")')
    assert.strictEqual(tabs.attrs['aria-label'], 'SNS 마케팅 AI')
    assert.deepStrictEqual(buttons(tabs).map(text), ['새로 만들기', '내 결과물'])
  },
  numbered_steps_like_festival_planning() {
    const w = world(); const [, steps] = w.run('mktHeader("refs")')
    assert.ok(steps.attrs.class.split(' ').includes('plan-steps'))
    const labels = all(steps, x => x.tag === 'b').map(text)
    assert.deepStrictEqual(labels, ['만들 것 고르기', '만들기', '올리기'])
    const current = buttons(steps).filter(b => b.attrs['aria-current'] === 'step').map(text)
    assert.ok(current.length === 1 && current[0].includes('만들기'), current)
  },
  making_step_shows_its_pages() {
    const w = world(); const parts = w.run('mktHeader("insta")')
    assert.deepStrictEqual(buttons(parts[2]).map(text), ['쇼츠·릴스 영상', '인스타그램'])
    assert.strictEqual(w.run('mktHeader("mktstart")').length, 2)   // 고르기 단계에는 아래 줄이 없다
  },
  steps_follow_the_chosen_sns() {
    const plain = v => JSON.parse(JSON.stringify(v)), hints = w => plain(w.run('mktSteps()').map(x => x.hint)), pages = w => plain(w.run('mktSteps()')[1].pages.map(([id, label]) => id + ':' + label))
    const none = world()
    assert.deepStrictEqual(pages(none), ['refs:쇼츠·릴스 영상', 'insta:인스타그램'], '고르기 전에는 모두(포스터는 인스타그램 안)')
    assert.strictEqual(hints(none)[2], '올리기 · 내려받기')
    const yt = world(); pickSns(yt, 'YouTube')
    assert.deepStrictEqual(pages(yt), ['refs:쇼츠 영상'])
    assert.deepStrictEqual(hints(yt), ['YouTube 고름', '트렌드 분석 · AI 제작', 'YouTube에 올리기 · 내려받기'])
    const ig = world(); pickSns(ig, 'Instagram')
    assert.deepStrictEqual(pages(ig), ['insta:릴스·카드뉴스·포스터'])
    assert.deepStrictEqual(hints(ig), ['Instagram 고름', '트렌드 분석 · AI 제작', 'Instagram에 올리기 · 내려받기'])
    const local = world({local: true}); pickSns(local, 'YouTube')
    assert.deepStrictEqual(pages(local), ['refs:쇼츠 영상', 'motion:마스코트 챌린지 영상'])
    assert.strictEqual(ig.run('mktStepOf("refs")'), 2, '다른 SNS 의 만드는 화면도 여전히 2단계로 잠겨요')
    assert.ok(plain(buttons(ig.run('mktHeader("refs")')[2]).map(text)).includes('쇼츠·릴스 영상'), '그 화면에 들어가 있으면 모두 보여요')
    const bar = buttons(ig.run('mktHeader("insta")')[2]).map(text)
    assert.deepStrictEqual(bar, ['릴스·카드뉴스·포스터'], '본문 위 작은 줄도 같아요')
  },
  results_page_has_no_step_bar() {
    const w = world(); assert.strictEqual(w.run('mktHeader("mktmine")').length, 1)
  },
  motion_only_on_my_computer_for_owner() {
    for (const [local, role, shown] of [[true, 'owner', true], [false, 'owner', false], [true, 'manager', false]]) {
      const w = world({local, role})
      for (const sns of ['YouTube', 'Instagram']) {
        w.run('mktState().sns = null'); const view = pickSns(w, sns)
        assert.strictEqual(text(view).includes('마스코트 챌린지 영상'), shown, String([local, role, sns]))
        assert.strictEqual(text(view).includes('쇼츠·릴스 시연'), shown, String([local, role, sns]))
        assert.ok(!text(view).includes('동작 따라 하기'))
        if (shown) assert.ok(text(view).includes('기관'), '배포 사이트는 기관 비용으로 만든다는 설명')
      }
      assert.strictEqual(buttons(w.run('mktHeader("refs")')[2]).map(text).includes('마스코트 챌린지 영상'), shown, String([local, role]))
    }
  },
  sns_comes_first() {
    const w = world(); const start = w.run('mktStart()')
    assert.deepStrictEqual(buttons(start).map(b => text(b).trim()), ['YouTube 고르기 →', 'Instagram 고르기 →'])
    assert.ok(text(start).includes('어디에 올릴'), text(start))
    pickSns(w, 'Instagram')
    assert.deepStrictEqual(w.routes, [], 'SNS 만 고르면 같은 화면에서 다음 고르기')
    assert.strictEqual(w.run('mktFlowStep()'), 1, 'SNS 만 고르면 아직 1단계')
  },
  youtube_offers_shorts() {
    const w = world(); const view = pickSns(w, 'YouTube'); const labels = buttons(view).map(b => text(b).trim())
    assert.ok(labels.includes('쇼츠 영상 만들기 →') && labels.includes('← SNS 다시 고르기'), labels)
    assert.ok(!labels.some(l => l.includes('카드뉴스') || l.includes('포스터') || l.includes('릴스')), labels)
    assert.ok(text(view).includes('YouTube'))
  },
  instagram_offers_reels_card_news_poster() {
    const w = world(); const view = pickSns(w, 'Instagram'); const labels = buttons(view).map(b => text(b).trim())
    assert.ok(!labels.includes('쇼츠 영상 만들기 →'), labels)
    press(view, '릴스 영상 만들기 →'); assert.strictEqual(w.run('mktState().insta'), 'reels')
    press(view, '카드뉴스(캐러셀) 만들기 →'); assert.strictEqual(w.run('mktState().insta'), 'carousel')
    press(view, '포스터 만들기 →'); assert.strictEqual(w.run('mktState().insta'), 'poster')
    assert.deepStrictEqual(w.routes, ['insta', 'insta', 'insta'], '포스터도 인스타그램 화면 안에서 만든다')
  },
  back_to_sns_choice() {
    const w = world(); press(pickSns(w, 'YouTube'), '← SNS 다시 고르기')
    assert.strictEqual(w.run('mktState().sns'), null)
    assert.ok(buttons(w.run('mktStart()')).some(b => text(b).trim() === 'Instagram 고르기 →'))
  },
  upload_tab_follows_the_choice() {
    for (const [sns, label, tab] of [['YouTube', '쇼츠 영상 만들기 →', 'shorts'], ['Instagram', '릴스 영상 만들기 →', 'reels'], ['Instagram', '카드뉴스(캐러셀) 만들기 →', 'carousel']]) {
      const w = world({up: []}); press(pickSns(w, sns), label)
      assert.strictEqual(w.run('UP.tab'), tab, label)
    }
  },
  motion_card_routes_to_motion() {
    const w = world({local: true}); press(pickSns(w, 'YouTube'), '챌린지 영상 만들기 →')
    assert.deepStrictEqual(w.routes, ['motion'])
  },
  instagram_chooser_names_reels_card_news_poster() {
    const w = world(); w.run('carouselStudio = () => el("div", {}, el("h1", {}, "카드뉴스 만들기"), el("section", {}, "본문")); videoStudio = () => el("div", {}, el("h1", {}, "릴스 영상 만들기"), el("section", {}, "본문")); posterStudio = () => el("div", {}, el("h1", {}, "포스터 만들기"), el("section", {}, "본문"))')
    const view = w.run('instagramStudio()')
    assert.deepStrictEqual(buttons(view).map(b => text(b).trim()), ['릴스 영상', '카드뉴스', '포스터'])
    assert.strictEqual(view.children[0].tag, 'h1', '제목이 맨 위')
    assert.ok(text(view.children[1]).includes('다른 것 만들기'), '바꾸기 단추는 제목 바로 아래, 작게')
    w.run('mktState().insta = "poster"'); assert.strictEqual(text(w.run('instagramStudio()').children[0]), '포스터 만들기')
  },
  async poster_studio_makes_a_poster_in_the_background() {
    const w = world(), calls = [], bg = []
    w.ctx.bgStart = (...a) => bg.push(['start', ...a]); w.ctx.bgEnd = (...a) => bg.push(['end', ...a])
    let finish; w.ctx.api = (path, body, ms, opts) => { calls.push({path, body: JSON.parse(JSON.stringify(body)), opts}); return new Promise(r => { finish = r }) }
    const v = w.run('posterStudio()')
    assert.ok(!text(v).includes('준비 중'), '이제 바로 만들 수 있다')
    const make = buttons(v).find(b => text(b).trim() === '포스터 만들기'); assert.ok(make && !make.attrs.disabled)
    click(make); assert.strictEqual(calls.length, 0, '내용이 없으면 보내지 않는다')
    assert.ok(text(w.run('posterStudio()')).includes('알리고 싶은 내용'), '무엇을 적을지 알려 준다')
    const field = id => all(w.run('posterStudio()'), x => x.attrs.id === id)[0]
    field('f-poster-topic').attrs.oninput({target: {value: '사투리 퀴즈 무대'}}); field('f-poster-date').attrs.oninput({target: {value: '10월 3일'}})
    assert.strictEqual(w.run('mktState().poster.topic'), '사투리 퀴즈 무대', '적은 내용은 다른 화면에 다녀와도 남는다')
    click(buttons(w.run('posterStudio()')).find(b => text(b).trim() === '포스터 만들기'))
    assert.strictEqual(calls[0].path, '/api/marketing/poster-agent')
    assert.strictEqual(calls[0].body.topic, '사투리 퀴즈 무대'); assert.strictEqual(calls[0].body.date, '10월 3일')
    assert.strictEqual(typeof calls[0].opts.onProgress, 'function', '진행 단계를 받는다')
    assert.deepStrictEqual(JSON.parse(JSON.stringify(bg[0].slice(0, 4))), ['start', 'poster', '포스터', 'insta'], '다른 화면에 가도 뒤에서 만드는 중으로 보인다')
    assert.strictEqual(typeof bg[0][5].progress, 'function', '아래 표시도 진행 단계로 %를 보인다')
    calls[0].opts.onProgress({done: 3, total: 5}); assert.ok(text(w.run('posterStudio()')).includes('3/5'))
    finish({poster: {name: 'daesatu-poster.png', data: 'QUJD'}}); await new Promise(r => setTimeout(r, 0))
    const done = w.run('posterStudio()')
    assert.ok(all(done, n => n.tag === 'img' && n.attrs.src === 'data:image/png;base64,QUJD').length === 1, '만든 포스터를 보여 준다')
    assert.ok(all(done, n => n.tag === 'a' && 'download' in n.attrs && text(n).includes('내려받기')).length === 1, '내려받기')
    assert.strictEqual(bg[1][0], 'end'); assert.strictEqual(bg[1][4], true)
  },
  async poster_error_is_shown() {
    const w = world(), bg = []; w.ctx.bgStart = () => {}; w.ctx.bgEnd = (...a) => bg.push(a)
    w.ctx.api = () => Promise.reject(new Error('포스터를 만들지 못했어요.'))
    w.run('mktState().poster = {topic: "축제"}'); click(buttons(w.run('posterStudio()')).find(b => text(b).trim() === '포스터 만들기'))
    await new Promise(r => setTimeout(r, 0))
    assert.ok(text(w.run('posterStudio()')).includes('포스터를 만들지 못했어요.')); assert.strictEqual(bg[0][3], false)
  },
  motion_page_falls_back_when_off() {
    assert.ok(text(world({local: true}).run('mktMotionPage()')).includes('쇼츠·릴스 시연'))
    const off = world(); assert.ok(text(off.run('mktMotionPage()')).includes('내 컴퓨터의 시뮬레이션 사이트에서만'))
  },
  async ready_video_offers_models_without_prices_and_resends() {
    const w = world(); const sent = []
    w.run('globalThis.__sent=[]; api=async(path,body)=>{__sent.push({path,body});return {marketing:{jobs:[]}}}; mktRefresh=()=>{}; mktPoll=()=>{}; outsideLink=(t)=>el("a",{},t)')
    w.run(`globalThis.__job={id:'j1',state:'ready',at:1,seconds:10,character:'both',festival_name:'축제',video_id:'abcdefghijk',usd:'2.65',model:'seedance_2_5',resolution:'720p',
      prices:{seedance_2_5:{'480p':'1.18','720p':'2.65','1080p':'6.52'},seedance_2_0:{'480p':'0.81','720p':'1.74','1080p':'4.30'}}}`)
    const draw = () => w.run('mktJob(__job,()=>{})')
    let card = draw()
    const radios = all(card, x => x.tag === 'input' && x.attrs.type === 'radio')
    assert.deepStrictEqual(radios.map(r => r.attrs.value), ['seedance_2_5|480p', 'seedance_2_5|720p', 'seedance_2_5|1080p', 'seedance_2_0|480p', 'seedance_2_0|720p', 'seedance_2_0|1080p'])
    assert.strictEqual(radios.find(r => r.attrs.checked).attrs.value, 'seedance_2_5|720p')
    assert.deepStrictEqual(all(card, x => x.attrs.class === 'mo-cost'), [])
    assert.ok(!/\$|예상 비용|달러/.test(text(card)), text(card))
    radios.find(r => r.attrs.value === 'seedance_2_0|480p').attrs.onchange({target: {value: 'seedance_2_0|480p', checked: true}})
    card = draw()
    await click(buttons(card).find(b => text(b).includes('영상 만들기')))
    assert.strictEqual(JSON.stringify(w.run('__sent')[0]), JSON.stringify({path: '/api/marketing/confirm', body: {id: 'j1', model: 'seedance_2_0', resolution: '480p'}}))
  },
}

let failed = 0
;(async () => {
  for (const [name, test] of Object.entries(tests)) {
    try { await test(); console.log('ok  ', name) } catch (e) { failed++; console.log('FAIL', name, e.message.split('\n')[0]) }
  }
  process.exit(failed ? 1 : 0)
})()
