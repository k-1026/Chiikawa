// SNS 게시: 파일을 3MiB 조각으로 우리 서버에 보내면, 서버가 최고관리자가 연결한 공식 계정에 게시한다.
// 확인 창에서 [게시하기]를 누르기 전에는 아무것도 보내지 않는다. 작업 번호가 같으면 서버는 두 번 게시하지 않는다.
const UP_CHUNK = 3 * 1024 * 1024
const UP_VIDEO_MAX = 100 * 1024 * 1024, UP_IMAGE_MAX = 8 * 1024 * 1024, UP_PIXEL_MAX = 16000000
const UP_POLL = 3000, UP_CHUNK_WAIT = 240000
const UP_PROVIDERS = [['youtube', 'YouTube'], ['instagram', 'Instagram']]
const UP_CARDS = {
  ytvideo: {provider: 'youtube', kind: 'video', title: 'YouTube Shorts', label: '유튜브에 올리기'},
  reel: {provider: 'instagram', kind: 'reel', title: 'Instagram Reels', label: '릴스 올리기'},
  carousel: {provider: 'instagram', kind: 'carousel', title: 'Instagram Carousel', label: '카드뉴스 올리기'}}
// 올리기 화면의 세 갈래: [화면, 단추 글자, 보여 줄 게시 카드]. 플랫폼 이름은 영어로 쓰고 앞에 로고를 붙인다.
const UP_TABS = [['shorts', 'YouTube Shorts', 'ytvideo'], ['reels', 'Instagram Reels', 'reel'], ['carousel', 'Instagram Carousel', 'carousel']]
// 플랫폼 로고: 바깥 파일 없이 그림 글(SVG)로 넣는다. 글자 앞에 붙는 장식이라 대체 글은 비운다.
const UP_LOGO = {
  youtube: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect x="1" y="4.5" width="22" height="15" rx="4.5" fill="#FF0000"/><path d="M9.8 8.4v7.2l6.2-3.6z" fill="#fff"/></svg>',
  instagram: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs><radialGradient id="ig" cx="30%" cy="107%" r="150%"><stop offset="0" stop-color="#fdf497"/><stop offset=".05" stop-color="#fdf497"/><stop offset=".45" stop-color="#fd5949"/><stop offset=".6" stop-color="#d6249f"/><stop offset=".9" stop-color="#285aeb"/></radialGradient></defs><rect x="1.5" y="1.5" width="21" height="21" rx="6" fill="url(#ig)"/><rect x="6" y="6" width="12" height="12" rx="3.6" fill="none" stroke="#fff" stroke-width="1.8"/><circle cx="12" cy="12" r="2.9" fill="none" stroke="#fff" stroke-width="1.8"/><circle cx="16.1" cy="7.9" r="1" fill="#fff"/></svg>'}
function upLogo(provider) { return el('img', {class: 'brand-logo', src: 'data:image/svg+xml,' + encodeURIComponent(UP_LOGO[provider]), alt: '', width: '18', height: '18', 'data-brand': provider}) }
const UP_KINDS = {video: '영상', reel: '릴스', carousel: '캐러셀'}
const UP_PRIVACY = [['private', '비공개', '나만 볼 수 있어요'], ['unlisted', '일부 공개', '링크를 아는 사람만 봐요'], ['public', '공개', '누구나 볼 수 있어요']]
const UP_STATES = {uploading: '올리는 중', processing: 'SNS 가 처리 중', publishing: '게시 중', done: '게시했어요', failed: '게시하지 못했어요', unknown: '결과 확인 필요'}
const UP_UNKNOWN = '게시됐는지 확인하지 못했어요. 계정에서 먼저 확인해 주세요.'
const UP_UNSURE = '게시 요청이 접수됐는지 확인하지 못했어요. 인터넷 연결을 확인해 주세요. 파일을 그대로 두고 다시 누르면 먼저 확인하므로 두 번 올라가지 않아요.'
const UP_LOST = new Error(UP_UNSURE)   // 게시 요청이 접수됐는지 모름
const UP_BUSY = '진행 중인 게시가 있어요. 끝난 뒤에 올려 주세요.'
const UP_STALE = new Error('로그인이 바뀌어 전송을 멈췄어요.')

function upCard() { return {items: [], error: '', notice: '', kept: false, unsure: false, ai: true, title: '', desc: '', descFilled: false, privacy: '', kids: '', caption: '', requestId: '', sig: '', sent: false, job: null} }
function upFresh(owner) {
  return {owner, tab: 'shorts', status: null, jobs: [], loading: false, loadError: '', root: null, timer: 0, busy: '', progress: '', percent: 0,
    agree: false, links: {}, linking: false, linkError: '', resolving: {}, cards: {ytvideo: upCard(), reel: upCard(), carousel: upCard()}}
}
let UP = upFresh(null)
let UP_SEQ = 0

// 다른 사람이 같은 브라우저에서 로그인하면 앞사람의 파일·작업을 버린다. 진행 중이던 전송은 UP 이 바뀐 것을 보고 멈춘다.
function upSync() {
  const id = S.user ? S.user.id : null
  if (UP.owner === id) return
  upForget()
  UP = upFresh(id)
  try { UP.agree = localStorage.getItem('up-agree:' + id) === '1' } catch (e) {}
}
function upForget() {
  Object.values(UP.cards).forEach(card => card.items.forEach(item => URL.revokeObjectURL(item.url)))
  clearTimeout(UP.timer)
  UP = upFresh(null)
}
function upRedraw() { if (S.page === 'upload') render() }
function upShown() { return UP_TABS.find(([id]) => id === UP.tab) || UP_TABS[0] }

function upActive(job) { return ['uploading', 'processing', 'publishing'].includes(job.state) }
function upAccount(provider) { return (UP.status && UP.status.accounts[provider]) || {} }
function upAccountName(provider) { const a = upAccount(provider); return a.connected ? a.name || a.account_id : '연결 안 됨' }
function upSignature(card, accountId) { return [accountId, ...card.items.map(item => item.key)].join('|') }
// 이 카드에서 보낸 작업이 지금 고른 파일·계정 그대로인지
function upOwnJob(key) {
  const card = UP.cards[key]
  return card.job && card.job.id === card.requestId && card.sig === upSignature(card, upAccount(UP_CARDS[key].provider).account_id) ? card.job : null
}

// 업로드 단추를 켤 수 없는 이유 한 줄. 비어 있으면 켠다.
function upReason(key) {
  const status = UP.status
  if (!status) return UP.loadError || '계정 상태를 확인하는 중이에요.'
  if (!status.enabled) return 'SNS 게시 기능이 아직 준비되지 않았어요. 최고관리자에게 문의해 주세요.'
  if (!status.can_post) return 'SNS 게시 권한이 필요해요. 최고관리자에게 요청해 주세요.'
  const account = upAccount(UP_CARDS[key].provider)
  if (!account.connected) return !account.configured ? '이 SNS 의 앱 설정이 아직 없어요. 운영자에게 알려 주세요.' : '연결된 계정이 없어요. ' + (status.is_owner ? '위 계정 연결에서 연결해 주세요.' : '최고관리자에게 계정 연결을 요청해 주세요.')
  if (account.needs_reconnect) return '계정을 다시 연결해야 해요. ' + (status.is_owner ? '위 계정 연결에서 다시 연결해 주세요.' : '최고관리자에게 요청해 주세요.')
  if (UP.busy && UP.busy !== key) return '다른 게시물을 보내는 중이에요. 끝난 뒤에 올려 주세요.'
  const own = upOwnJob(key)
  if (own && own.state === 'done') return '이미 게시했어요. 다른 게시물을 올리려면 파일을 새로 골라 주세요.'
  if (own && own.state === 'unknown') return '게시 결과를 먼저 확인해 주세요.'
  // 최고관리자의 작업 목록에는 다른 사람 것도 섞여 있어 내 것인지 알 수 없다. 겹치면 서버가 거절한다.
  if ((own && upActive(own)) || (!status.is_owner && UP.jobs.some(upActive))) return UP_BUSY
  return ''
}

// ---- 서버에서 읽기 ----
function upApply(job) {
  const at = UP.jobs.findIndex(j => j.id === job.id)
  if (at < 0) UP.jobs.unshift(job)
  else UP.jobs[at] = job
  for (const card of Object.values(UP.cards)) {
    if (!card.requestId || card.requestId !== job.id) continue
    card.job = job
    card.unsure = false
    card.items.forEach(item => { item.upload = null })   // 작업이 생기면 서버의 파일은 그 작업이 쓰고 지운다
    // 실패한 작업의 번호로 다시 보내면 서버는 그 작업을 그대로 돌려주므로 다음에는 새 번호를 쓴다
    if (job.state === 'failed') { card.requestId = ''; card.sent = false }
  }
}

async function upLoad() {
  const mine = UP
  if (mine.loading) return
  mine.loading = true
  const [status, jobs] = await Promise.allSettled([api('/api/sns/status'), api('/api/sns/jobs')])
  if (UP !== mine) return
  mine.loading = false
  if (status.status === 'fulfilled' && status.value.accounts) { mine.status = status.value; mine.loadError = '' }
  else mine.loadError = '계정 상태를 확인하지 못했어요. [새로고침]을 눌러 주세요.'
  if (jobs.status === 'fulfilled') {
    // 목록을 읽는 사이에 만든 작업은 지우지 않는다
    const listed = jobs.value.jobs || []
    mine.jobs = [...mine.jobs.filter(j => !listed.some(l => l.id === j.id) && Object.values(mine.cards).some(c => c.requestId === j.id)), ...listed]
    listed.forEach(upApply)
  }
  upRedraw()
  upPoll()
}

async function upFindJob(id) {
  try { return (await api('/api/sns/jobs/' + id)).job }
  catch (e) { if (e.status === 404) return null; throw e }
}

// 중단된 작업은 조회해야 정리되므로, 올리기 화면이 열려 있는 동안 진행 중인 작업을 3초마다 묻는다.
function upPoll() {
  const mine = UP
  if (mine.timer || S.page !== 'upload' || !mine.jobs.some(upActive)) return
  mine.timer = setTimeout(async () => {
    if (UP !== mine) return
    if (S.page !== 'upload') { mine.timer = 0; return }
    let ended = false, stop = false
    for (const old of mine.jobs.filter(upActive)) {
      try {
        const job = (await api('/api/sns/jobs/' + old.id)).job
        if (UP !== mine) return
        upApply(job)
        if (!upActive(job)) ended = true
      } catch (e) {
        if (UP !== mine) return
        if (e.status === 404) { mine.jobs = mine.jobs.filter(j => j.id !== old.id); ended = true }
        if (e.status === 401 || e.status === 403) stop = true
      }
    }
    mine.timer = 0
    if (ended) { upRedraw(); upLoad() }   // 단추 상태가 바뀌고, 계정이 '다시 연결 필요'가 됐을 수 있다
    else upShowJobs()
    if (!stop) upPoll()
  }, UP_POLL)
}

// ---- 파일 고르기 ----
function upPick(key, files) {
  const card = UP.cards[key], many = UP_CARDS[key].kind === 'carousel'
  const picked = Array.from(files || [])
  if (UP.busy || !picked.length) return
  if (!many) card.items.forEach(item => URL.revokeObjectURL(item.url))
  const added = (many ? picked : picked.slice(0, 1)).map(file => ({file, key: ++UP_SEQ, url: URL.createObjectURL(file), upload: null, width: 0, height: 0, meta: null}))
  card.items = many ? card.items.concat(added) : added
  card.job = null
  card.error = ''
  card.notice = ''
  card.kept = false
  card.unsure = false
  if (key === 'ytvideo') upProbe(added[0])
  if (key === 'ytvideo' && !card.title.trim()) card.title = picked[0].name.replace(/\.[^.]+$/, '').replace(/[<>]/g, '').slice(0, 100)
  upRedraw()
}
// 유튜브 쇼츠만 올린다: 세로 또는 정사각형, 3분 이하. 쇼츠로 분류할지는 YouTube 가 정한다.
function upShapeProblem(item) {
  const m = item.meta
  if (!m) return '영상의 크기와 길이를 확인하는 중이에요. 잠시 후 다시 눌러 주세요.'
  if (m.failed || !m.width || !m.height || !Number.isFinite(m.seconds)) return '이 브라우저에서 영상의 크기와 길이를 읽지 못했어요. MP4 파일로 바꿔 다시 골라 주세요.'
  if (m.width > m.height) return '쇼츠는 세로나 정사각형 영상만 올릴 수 있어요. 이 영상은 가로 영상이에요.'
  if (m.seconds > 180) return '쇼츠는 3분 이하만 올릴 수 있어요.'
  return ''
}
function upReadMeta(url) {
  return new Promise(resolve => {
    const probe = document.createElement('video')
    probe.preload = 'metadata'
    probe.onloadedmetadata = () => resolve({width: probe.videoWidth, height: probe.videoHeight, seconds: probe.duration})
    probe.onerror = () => resolve({failed: true})
    probe.src = url
  })
}
function upProbe(item) {
  const mine = UP
  upReadMeta(item.url).then(meta => {
    // 그 사이에 다른 파일을 골랐거나 로그인이 바뀌었으면 버린다
    if (UP !== mine || mine.cards.ytvideo.items[0] !== item) return
    item.meta = meta
    mine.cards.ytvideo.error = upShapeProblem(item)
    upRedraw()
  })
}

// ---- 마케팅 화면에서 만든 결과물을 게시 카드에 넣기 ----
// 카드를 지금 바꾸면 안 되는 이유. 비어 있으면 넣어도 된다.
function upHold(key) {
  if (UP.busy) return '게시물을 보내는 중이에요. 끝난 뒤에 눌러 주세요.'
  const dialog = $('#guide')
  if (dialog && dialog.open) return '열려 있는 창을 닫은 뒤에 눌러 주세요.'
  if (UP.cards[key].unsure) return '앞서 보낸 게시 요청을 확인하지 못한 카드예요. 올리기 화면에서 파일을 그대로 두고 올리기 단추를 다시 눌러 먼저 확인해 주세요.'
  const job = UP.cards[key].job
  if (job && job.state === 'unknown') return '이 게시 카드의 결과를 먼저 확인해 주세요. 올리기 화면에서 확인한 뒤에 눌러 주세요.'
  if (job && upActive(job)) return '이 게시 카드의 게시가 아직 끝나지 않았어요. 올리기 화면에서 끝난 것을 확인한 뒤에 눌러 주세요.'
  return ''
}
// 카드의 파일을 통째로 바꾸고 그 화면을 연다. 넣기만 하고 보내지 않는다. 만든 결과물은 AI 를 쓴 것이라 AI 표시를 켠다.
// files 가 비어 있으면(영상을 가져오지 못함) 앞서 고른 파일을 새 글과 섞어 올리지 않도록 카드를 비운다.
function upFill(key, files, fields, notice = '') {
  const card = UP.cards[key]
  card.items.forEach(item => URL.revokeObjectURL(item.url))
  card.items = []
  card.job = null
  card.error = ''
  Object.assign(card, fields, {ai: true})
  upPick(key, files)
  card.notice = notice
  card.kept = false
  UP.tab = UP_TABS.find(tab => tab[2] === key)[0]
  route('upload')
  const section = document.getElementById('up-card-' + key)
  if (section && section.scrollIntoView) section.scrollIntoView({block: 'start'})
}
// 카드를 손으로 바꿨는지 비교하는 값. 설명의 기본값은 화면을 처음 열 때 채워지므로 먼저 채운다.
function upSnapshot(key) {
  upDefaults()
  const card = UP.cards[key]
  return JSON.stringify([card.items.map(item => item.key), card.title, card.desc, card.caption, card.ai])
}
// 손으로 바꾼 카드는 그대로 두고, 완성 영상을 받는 방법만 카드에 보여 준다.
function upKeep(key, url) {
  Object.assign(UP.cards[key], {notice: url, kept: true})
  upRedraw()
}
// 유튜브에 게시할 수 없다고 알고 있거나 아직 모르면 새로 묻는다. 한 번도 읽지 못했으면 '모름'이라 막지 않는다.
async function upYoutubeBlocked() {
  const mine = UP
  if (upCanPost('youtube')) return false
  try {
    const status = await api('/api/sns/status', undefined, 10000)
    if (UP === mine && status.accounts) mine.status = status
  } catch (e) {}
  return !!mine.status && !upCanPost('youtube')
}
function upOpenHand() {
  UP.tab = 'shorts'
  route('upload')
  const section = document.getElementById('up-hand-youtube')
  if (section && section.scrollIntoView) section.scrollIntoView({block: 'start'})
}
function upMove(key, index, step) {
  const items = UP.cards[key].items, to = index + step
  if (UP.busy || to < 0 || to >= items.length) return
  ;[items[index], items[to]] = [items[to], items[index]]
  upRedraw()
}
function upRemove(key, index) {
  if (UP.busy) return
  UP.cards[key].items.splice(index, 1).forEach(item => URL.revokeObjectURL(item.url))
  upRedraw()
}

// ---- 항목 검사 (서버와 같은 제한. 글자 수는 서버처럼 코드 포인트로 센다) ----
function upMediaProblem(key) {
  const items = UP.cards[key].items
  if (UP_CARDS[key].kind !== 'carousel') {
    if (!items.length) return '올릴 MP4 영상 파일을 골라 주세요.'
    const f = items[0].file
    if (!f.size || !(f.type === 'video/mp4' || (!f.type && /\.mp4$/i.test(f.name)))) return 'MP4 영상 파일만 올릴 수 있어요.'
    if (f.size > UP_VIDEO_MAX) return '영상은 100MB 이하만 올릴 수 있어요.'
    return key === 'ytvideo' ? upShapeProblem(items[0]) : ''
  }
  if (items.length < 2 || items.length > 10) return '이미지는 2장부터 10장까지 올릴 수 있어요. 지금 ' + items.length + '장이에요.'
  for (const [i, {file, width, height}] of items.entries()) {
    const at = (i + 1) + '번 이미지: '
    if (!file.size || !['image/jpeg', 'image/png'].includes(file.type)) return at + 'JPEG 또는 PNG 파일만 올릴 수 있어요.'
    if (file.size > UP_IMAGE_MAX) return at + '이미지는 8MB 이하만 올릴 수 있어요.'
    if (width && width * 5 !== height * 4) return at + '4:5 비율(권장 1080×1350)만 올릴 수 있어요.'
    if (width * height > UP_PIXEL_MAX) return at + '화소 수가 너무 많아요. 1080×1350 크기로 올려 주세요.'
  }
  return ''
}

function upProblem(key) {
  const card = UP.cards[key], media = upMediaProblem(key)
  if (media) return media
  if (key !== 'ytvideo') {
    if ([...card.caption].length > 2200 || /\p{Cs}/u.test(card.caption)) return '게시 문구는 2200자 이하로 입력해 주세요.'
    const count = mark => (card.caption.match(new RegExp(mark + '(?=[\\p{L}\\p{N}_])', 'gu')) || []).length
    return count('#') > 30 || count('@') > 20 ? '게시 문구의 해시태그(#)는 30개, 계정 태그(@)는 20개까지 넣을 수 있어요.' : ''
  }
  const title = card.title.trim()
  if (!title || [...title].length > 100 || /[<>\p{Cs}]/u.test(title)) return '제목은 1~100자로, < > 기호 없이 입력해 주세요.'
  if (new TextEncoder().encode(card.desc).length > 5000 || /[<>\p{Cs}]/u.test(card.desc)) return '설명은 < > 기호 없이 5000바이트(한글 약 1,600자) 이하로 입력해 주세요.'
  if (!UP_PRIVACY.some(([id]) => id === card.privacy)) return '공개 범위를 골라 주세요.'
  if (card.kids !== 'yes' && card.kids !== 'no') return '아동용 영상인지 골라 주세요.'
  return UP.agree ? '' : 'YouTube 이용 안내에 동의해 주세요.'
}

// ---- 게시 ----
function upClick(key) {
  upSync()
  const card = UP.cards[key]
  if (UP.busy || upReason(key)) return upRedraw()
  card.error = upProblem(key)
  if (card.error) return upRedraw()
  // 확인 창에 보여 준 내용과 계정 그대로 보낸다. 그 사이에 연결 계정이 바뀌면 서버가 거절한다.
  const fields = key === 'ytvideo'
    ? {title: card.title.trim(), description: card.desc, privacy: card.privacy, kids: card.kids === 'yes', ai: card.ai}
    : {caption: card.caption, ai: card.ai}
  upConfirm(UP, {key, accountId: upAccount(UP_CARDS[key].provider).account_id, name: upAccountName(UP_CARDS[key].provider), items: card.items.slice(), fields})
  upRedraw()
}

function upConfirm(mine, shot) {
  const dialog = $('#guide'), spec = UP_CARDS[shot.key], close = () => dialog.close()
  let used = false
  const send = () => {
    if (used) return
    used = true
    close()
    return upPublish(mine, shot)
  }
  const what = [UP_PROVIDERS.find(([id]) => id === spec.provider)[1], UP_KINDS[spec.kind]]
  if (spec.kind === 'carousel') what.push(shot.items.length + '장')
  if (shot.fields.privacy) what.push('공개 범위: ' + UP_PRIVACY.find(([id]) => id === shot.fields.privacy)[1])
  dialog.replaceChildren(el('div', {class: 'guide-head'}, el('h2', {id: 'guide-title'}, shot.name + ' 계정에 게시합니다'), button('닫기', close, 'button subtle')),
    p(what.join(' · ')), el('div', {class: 'info-box warning'}, '공개된 게시물은 되돌리기 어려워요. 계정과 내용을 확인해 주세요.'),
    el('div', {class: 'row'}, button('취소', close, 'button secondary'), button('게시하기', send, 'button')))
  dialog.showModal()
}

async function upPublish(mine, shot) {
  if (UP !== mine || mine.busy) return
  const card = mine.cards[shot.key], spec = UP_CARDS[shot.key]
  const guard = () => { if (UP !== mine) throw UP_STALE }
  mine.busy = shot.key
  card.error = ''
  card.unsure = false
  upProgress(0, '보낼 준비를 하는 중…')
  upRedraw()
  try {
    // 같은 파일·계정의 재시도는 같은 번호, 하나라도 바뀌면 새 번호
    const sig = upSignature({items: shot.items}, shot.accountId)
    if (card.sig !== sig || !card.requestId) { card.requestId = crypto.randomUUID(); card.sig = sig; card.sent = false; card.job = null }
    const requestId = card.requestId
    if (card.sent) {   // 앞서 보낸 요청이 접수됐으면 아무것도 다시 보내지 않는다
      const found = await upFindJob(requestId).catch(() => { throw UP_LOST })
      guard()
      if (found) return upApply(found)
    }
    const total = shot.items.reduce((sum, item) => sum + item.file.size, 0), ids = []
    let before = 0
    for (const item of shot.items) {
      ids.push(await upSendFile(item, spec.kind === 'carousel' ? 'image' : 'video', guard, sent => {
        const percent = Math.round((before + sent) / total * 100)
        upProgress(percent, '서버로 보내는 중… ' + percent + '% · 끝날 때까지 이 창을 닫지 마세요.')
      }))
      before += item.file.size
    }
    upProgress(100, '게시를 요청하는 중…')
    card.sent = true
    let job
    try {
      job = (await api('/api/sns/publish', {request_id: requestId, confirmed: true, provider: spec.provider, kind: spec.kind, account_id: shot.accountId, file_ids: ids, ...shot.fields})).job
    } catch (e) {
      guard()
      // 답을 못 받았거나 거절됐다. 작업이 생겼는지 먼저 확인한다
      job = await upFindJob(requestId).catch(() => { throw UP_LOST })
      guard()
      if (!job) {
        if (e.status === 404) shot.items.forEach(item => { item.upload = null })   // 서버에서 파일이 사라졌다
        throw e
      }
    }
    guard()
    upApply(job)
  } catch (e) {
    if (UP !== mine) return
    card.error = e.message
    card.unsure = e === UP_LOST   // 다시 확인하려다 또 못 읽으면 같은 오류라 그대로 남는다
    if (S.page !== 'upload' || upShown()[2] !== shot.key) feedback(spec.title + ': ' + e.message, true)   // 그 카드가 안 보이면 따로 알린다
    upLoad()   // 연결 계정이 바뀌었거나 막는 작업이 있을 수 있다
  } finally {
    if (UP === mine) { mine.busy = ''; upRedraw(); upPoll() }
  }
}

// 파일 하나를 보내고 서버의 파일 ID 를 돌려준다. 보내다 만 파일은 이어 보낸다. 다 보낸 파일은 마지막 조각을 다시 보내
// 서버에 남아 있는지 확인하고(서버는 같은 조각을 두 번 받아도 된다), 사라졌으면 새로 올린다.
async function upSendFile(item, kind, guard, onSent) {
  const size = item.file.size, last = Math.floor((size - 1) / UP_CHUNK) * UP_CHUNK
  for (;;) {
    const reused = !!item.upload
    try {
      if (!item.upload) {
        const made = await api('/api/sns/files', {kind, size})
        guard()
        item.upload = {id: made.id, at: 0}
      }
      const upload = item.upload
      for (let offset = upload.at; offset < size; offset += UP_CHUNK) {
        await upChunk(upload.id, offset, item.file.slice(offset, offset + UP_CHUNK))
        guard()
        upload.at = Math.min(offset + UP_CHUNK, last)
        onSent(Math.min(offset + UP_CHUNK, size))
      }
      return upload.id
    } catch (e) {
      if ([400, 404, 409, 413, 415].includes(e.status)) item.upload = null
      if (!(reused && (e.status === 404 || e.status === 409))) throw e
    }
  }
}

async function upChunk(id, offset, piece) {
  const controller = new AbortController(), timer = setTimeout(() => controller.abort(), UP_CHUNK_WAIT)
  let response, answer
  try {
    response = await fetch('/api/sns/files/' + id + '?offset=' + offset, {method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: {'Content-Type': 'application/octet-stream', 'X-CSRF-Token': S.csrf}, body: piece, signal: controller.signal})
    answer = await response.json()
  } catch (e) {
    const error = new Error('파일을 보내지 못했어요. 인터넷 연결을 확인하고 다시 눌러 주세요.')
    if (response && !response.ok) error.status = response.status
    throw error
  } finally {
    clearTimeout(timer)
  }
  if (!response.ok) throw Object.assign(new Error(answer.error || '파일을 보내지 못했어요. 다시 눌러 주세요.'), {status: response.status})
  return answer
}

function upProgress(percent, text) {
  UP.percent = percent
  UP.progress = text
  const bar = document.getElementById('up-progress'), label = document.getElementById('up-progress-text')
  if (bar) bar.value = percent
  if (label) label.textContent = text
}

async function upResolve(id) {
  const mine = UP
  if (mine.resolving[id]) return
  mine.resolving[id] = true
  try {
    const job = (await api('/api/sns/jobs/' + id + '/resolve', {not_posted: true})).job
    if (UP !== mine) return
    upApply(job)
    Object.values(mine.cards).forEach(card => { card.error = '' })
  } catch (e) {
    if (UP !== mine) return
    feedback(e.message, true)
    upLoad()
  } finally {
    delete mine.resolving[id]
    upRedraw()
  }
}

// ---- 계정 연결 (최고관리자) ----
function upSafeAuth(url) { return typeof url === 'string' && (url.startsWith('https://accounts.google.com/o/oauth2/') || url.startsWith('https://www.instagram.com/oauth/') || url.startsWith('https://www.facebook.com/dialog/oauth?')) }   // 새 Meta 앱(통합 로그인)은 facebook.com 에서 승인

async function upLink(action) {
  const mine = UP
  if (mine.linking) return
  mine.linking = true
  mine.linkError = ''
  upRedraw()
  try { await action(mine) }
  catch (e) { if (UP === mine) mine.linkError = e.message }
  finally { if (UP === mine) { mine.linking = false; upRedraw() } }
}
function upConnect(provider) {
  if (UP.linking) return
  // 새 창은 클릭한 그 순간에 열어야 막히지 않는다. 빈 창을 먼저 열고 주소를 나중에 넣는다.
  const popup = window.open('', '_blank')
  if (!popup) { UP.linkError = '새 창이 막혔어요. 브라우저의 팝업을 허용한 뒤 다시 눌러 주세요.'; return upRedraw() }
  return upLink(async mine => {
    try {
      const answer = await api('/api/sns/connect/start', {provider})
      if (UP !== mine || !upSafeAuth(answer.url)) throw new Error('연결 주소를 확인하지 못했어요. 다시 눌러 주세요.')
      popup.opener = null
      popup.location.replace(answer.url)
      mine.links[provider] = answer.state
    } catch (e) {
      popup.close()
      throw e
    }
  })
}
function upFinish(provider) {
  return upLink(async mine => {
    let answer
    try { answer = await api('/api/sns/connect/finish', {state: mine.links[provider]}) }
    catch (e) { delete mine.links[provider]; throw e }
    if (UP !== mine) return
    if (answer.pending) throw new Error('아직 승인을 받지 못했어요. 새 창에서 승인을 마친 뒤 [연결 확인]을 다시 눌러 주세요.')
    delete mine.links[provider]
    mine.status = answer
    feedback('계정을 연결했어요.')
  })
}
function upDisconnect(provider) {
  if (!confirm(upAccountName(provider) + ' 계정 연결을 해제할까요? 해제하면 다시 연결할 때까지 게시할 수 없어요.')) return
  return upLink(async mine => {
    const answer = await api('/api/sns/disconnect', {provider})
    if (UP !== mine) return
    mine.status = answer
    delete mine.links[provider]
    feedback('계정 연결을 해제했어요.')
  })
}

// ---- 화면 ----
function upSafeLink(url) { return /^https:\/\/(youtu\.be|(www\.)?instagram\.com)\//.test(url || '') }

function upJobView(job) {
  const spec = Object.values(UP_CARDS).find(c => c.provider === job.provider && c.kind === job.kind)
  return el('div', {class: 'info-box' + (job.state === 'failed' || job.state === 'unknown' ? ' warning' : ''), role: 'status'},
    el('strong', {}, (spec ? spec.title : job.provider) + ' · ' + (UP_STATES[job.state] || job.state)),
    el('small', {class: 'muted'}, ' ' + new Date(job.created_at * 1000).toLocaleString('ko-KR')),
    job.state === 'unknown' ? p(UP_UNKNOWN) : job.note ? p(job.note) : null,
    job.state === 'done' && upSafeLink(job.link) ? outsideLink('게시물 보기', job.link) : null,
    job.state === 'unknown' ? button('올라가지 않은 것을 확인했어요', () => upResolve(job.id), 'button secondary small') : null)
}
function upRecentList() { return UP.jobs.length ? UP.jobs.map(upJobView) : [p(UP.loading ? '최근 작업을 불러오는 중이에요.' : '표시할 게시 작업이 없어요.', 'hint')] }
// 진행 상태만 바뀔 때는 화면 전체를 다시 그리지 않는다(입력 중인 칸과 미리보기를 지킨다).
function upShowJobs() {
  const recent = document.getElementById('up-recent')
  if (recent) recent.replaceChildren(...upRecentList())
  for (const [key, card] of Object.entries(UP.cards)) {
    const box = document.getElementById('up-state-' + key)
    if (box && card.job) box.replaceChildren(upJobView(card.job))
  }
}

function upAccounts() {
  const status = UP.status
  const rows = !status ? [p(UP.loadError || '계정 상태를 확인하는 중이에요.', 'hint')] : UP_PROVIDERS.map(([provider, label]) => {
    const account = upAccount(provider)
    const owner = status.is_owner
    return el('div', {class: 'row', id: 'up-account-' + provider}, el('strong', {}, upLogo(provider), label), el('span', {}, upAccountName(provider)),
      account.needs_reconnect ? el('span', {class: 'pill warn'}, '다시 연결 필요') : null,
      owner ? button('계정 연결', () => upConnect(provider), 'button secondary small', {disabled: UP.linking || !status.enabled || !account.configured}) : null,
      owner && UP.links[provider] ? button('연결 확인', () => upFinish(provider), 'button small', {disabled: UP.linking}) : null,
      owner && account.connected ? button('연결 해제', () => upDisconnect(provider), 'button secondary small', {disabled: UP.linking}) : null)
  })
  return el('section', {class: 'card up-card'}, el('h2', {}, '계정 연결'), ...rows,
    status && status.is_owner ? p('[계정 연결]을 누르면 새 창이 열려요. 승인을 마치고 창을 닫은 뒤 [연결 확인]을 눌러 주세요.', 'hint') : p('계정 연결과 해제는 최고관리자만 할 수 있어요.', 'hint'),
    UP.linkError ? el('div', {class: 'form-error', role: 'alert'}, UP.linkError) : null)
}

function upCheck(checked, onChange, label) {
  const input = el('input', {type: 'checkbox', disabled: !!UP.busy, onchange: e => onChange(e.target.checked)})
  input.checked = checked
  return el('label', {class: 'check-label'}, input, el('span', {}, label))
}
function upRadios(name, options, chosen, onPick) {
  return el('div', {class: 'up-options', role: 'radiogroup'}, ...options.map(([id, label, hint]) => {
    const input = el('input', {type: 'radio', name, value: id, disabled: !!UP.busy, onchange: () => onPick(id)})
    input.checked = chosen === id
    return el('label', {class: 'check-label'}, input, el('span', {}, label, hint ? el('small', {class: 'muted'}, ' · ' + hint) : null))
  }))
}
function upArea(id, label, value, onInput) {
  const area = el('textarea', {id, rows: 4, disabled: !!UP.busy, oninput: e => onInput(e.target.value)})
  area.value = value
  return el('div', {class: 'field'}, el('label', {for: id}, label), area)
}
function upSize(file) { return (file.size / 1048576).toFixed(1) + 'MB' }

function upMedia(key) {
  const card = UP.cards[key], many = UP_CARDS[key].kind === 'carousel', id = 'up-file-' + key
  const input = el('input', {id, type: 'file', accept: many ? 'image/jpeg,image/png' : 'video/mp4,.mp4', multiple: many, disabled: !!UP.busy,
    onchange: e => upPick(key, e.target.files)})
  // 화면을 다시 그려도 파일 칸에 고른 영상 이름이 남게 한다
  if (!many && card.items.length && typeof DataTransfer !== 'undefined') { try { const kept = new DataTransfer(); kept.items.add(card.items[0].file); input.files = kept.files } catch (e) {} }
  const field = el('div', {class: 'field'}, el('label', {for: id}, many ? '이미지 파일 (JPEG·PNG, 4:5 비율, 8MB 이하, 2~10장)' : 'MP4 영상 파일 (100MB 이하)'), input)
  const shorts = key === 'ytvideo'
  const shape = m => shorts && m && !m.failed && Number.isFinite(m.seconds) ? ' · ' + m.width + '×' + m.height + ' · ' + Math.round(m.seconds) + '초' : ''
  if (!many) return [field, shorts && !card.items.length ? p('쇼츠만 올려요. 세로나 정사각형, 3분 이하 영상을 골라 주세요. 쇼츠로 보여 줄지는 YouTube 가 정해요.', 'hint') : null,
    ...card.items.flatMap(item => [p('선택한 영상: ' + item.file.name + ' · ' + upSize(item.file) + shape(item.meta), 'hint'),
      el('video', {class: 'up-preview', src: item.url, controls: true, playsinline: true, preload: 'metadata'})])]
  return [field, ...card.items.map((item, i) => el('div', {class: 'field'},
    el('div', {class: 'row'}, el('img', {src: item.url, alt: (i + 1) + '번 이미지 미리보기', width: 80, onload: e => { item.width = e.target.naturalWidth; item.height = e.target.naturalHeight }}),
      el('span', {}, (i + 1) + '. ' + item.file.name + ' · ' + upSize(item.file)),
      button('×', () => upRemove(key, i), 'attachment-remove', {type: 'button', title: '이 이미지 빼기', disabled: !!UP.busy, 'aria-label': (i + 1) + '번 이미지 빼기'})),
    el('div', {class: 'row'}, button('위로', () => upMove(key, i, -1), 'button secondary small', {disabled: !!UP.busy || i === 0, 'aria-label': (i + 1) + '번 이미지 위로'}),
      button('아래로', () => upMove(key, i, 1), 'button secondary small', {disabled: !!UP.busy || i === card.items.length - 1, 'aria-label': (i + 1) + '번 이미지 아래로'}))))]
}

function upYoutubeFields(card) {
  const title = el('input', {id: 'up-title', maxlength: 200, value: card.title, disabled: !!UP.busy, placeholder: '영상 제목', oninput: e => { card.title = e.target.value }})
  return [el('div', {class: 'field'}, el('label', {for: 'up-title'}, '제목 (100자까지)'), title),
    upArea('up-desc', '설명 · 해시태그 (미리 채워 둔 내용은 고칠 수 있어요)', card.desc, v => { card.desc = v }),
    el('div', {class: 'field'}, el('label', {}, '공개 범위'), upRadios('up-privacy', UP_PRIVACY, card.privacy, id => { card.privacy = id })),
    el('div', {class: 'field'}, el('label', {}, '아동용으로 만든 영상인가요?'), upRadios('up-kids', [['no', '아니요'], ['yes', '예']], card.kids, id => { card.kids = id }))]
}

function upTerms() {
  return el('details', {class: 'ref-terms', open: !UP.agree}, el('summary', {}, 'YouTube 업로드 이용 안내'), el('ul', {},
    el('li', {}, '이 업로드는 YouTube API 서비스를 써요. 올리면 ', outsideLink('YouTube 서비스 약관', 'https://www.youtube.com/t/terms'), '에 동의하게 돼요. Google 의 정보 처리는 ', outsideLink('Google 개인정보처리방침', 'http://www.google.com/policies/privacy'), '을 따라요.'),
    el('li', {}, '영상·제목·설명은 대사투 서버를 거쳐 YouTube 로 보내요. 서버에 잠시 둔 영상 파일은 게시 작업이 끝나면 지우고, 게시에 쓰지 않은 파일도 시간이 지나면 지워요. 서버에는 게시한 사람·상태·링크 같은 작업 기록이 남아요.'),
    el('li', {}, '올라가는 곳은 최고관리자가 연결한 축제 공식 채널이에요. 서버는 영상 업로드와 채널 확인에 쓰는 Google 권한 정보를 암호화해 보관해요. 연결 해제는 최고관리자가 위 “연결 해제”나 ', outsideLink('Google 계정 권한 설정', 'https://security.google.com/settings/security/permissions'), '에서 할 수 있어요.'),
    el('li', {}, '이 브라우저에는 이 동의 여부만 기억해요. 문의는 대사투 운영 팀에 해 주세요.'),
    el('li', {}, '권리가 있는 영상·음악만 올려 주세요. 남의 영상이나 음원은 올리지 마세요.')),
    upCheck(UP.agree, on => { UP.agree = on; try { localStorage.setItem('up-agree:' + UP.owner, on ? '1' : '') } catch (e) {} }, 'YouTube 서비스 약관에 동의하고 위 안내를 확인했어요.'))
}

function upFetchNotice(url, kept) {
  return el('div', {class: 'info-box warning', role: 'alert'},
    p((kept ? '직접 바꾼 내용은 그대로 뒀어요. 완성 영상을 쓰려면 ' : '영상을 바로 가져오지 못했어요. ') + '[영상 내려받기]로 저장한 뒤(새 창에서 영상이 열리면 그 창에서 저장해 주세요) 아래 파일 칸에서 골라 주세요.'),
    el('a', {class: 'button secondary small', href: url, target: '_blank', rel: 'noopener noreferrer', referrerpolicy: 'no-referrer', download: 'daesatu-video.mp4'}, '영상 내려받기'))
}

// ---- 인스타그램: 만든 결과물과 직접 올리는 방법 ----
function upCanPost(provider) {
  const status = UP.status, account = upAccount(provider)
  return !!(status && status.enabled && status.can_post && account.connected && !account.needs_reconnect)
}
// 사이트가 게시할 수 없을 때(계정 연결 전, SNS 기능 꺼짐, 권한 없음)에는 직접 올리는 순서를 보여 준다.
function upByHand(steps) {
  if (upCanPost('instagram')) return [p('게시 카드에 넣으면 연결된 계정에 게시할 수 있어요. 내려받아 직접 올려도 돼요.', 'hint')]
  return [p((UP.status ? '지금은 이 화면에서 인스타그램에 게시할 수 없어요. 이유는 아래 게시 카드에 있어요.' : '계정 상태를 아직 확인하지 못했어요.') + ' 아래 순서대로 직접 올려 주세요.', 'hint'),
    el('ol', {class: 'area-flow'}, ...steps.map(t => el('li', {}, t))), p(outsideLink('인스타그램 열기', 'https://www.instagram.com/'))]
}
// 유튜브에 게시할 수 없다고 확인된 때만 보여 준다. 상태를 아직 모를 때는 보여 주지 않는다.
function upYoutubeByHand() {
  if (!UP.status || upCanPost('youtube')) return null
  const done = mktJobs().filter(j => j.state === 'completed')
  return el('section', {class: 'card up-card', id: 'up-hand-youtube'}, el('h2', {}, '직접 올리는 방법'),
    p('지금은 이 화면에서 유튜브에 게시할 수 없어요. 이유는 아래 게시 카드에 있어요. 영상을 내려받아 YouTube Studio 에서 직접 올려 주세요. AI 로 만든 영상이라는 표시를 켜 주세요.', 'hint'),
    ...done.map(job => el('div', {class: 'row'}, el('span', {}, job.festival_name + ' · ' + mktName(job.character)),
      el('a', {class: 'button secondary small', href: job.video_url, target: '_blank', rel: 'noopener noreferrer', referrerpolicy: 'no-referrer', download: 'daesatu-shorts.mp4'}, '영상 내려받기'))),
    p(outsideLink('YouTube Studio 열기', 'https://studio.youtube.com/')))
}
function upReelsMaterials() {
  const done = mktJobs().filter(j => j.state === 'completed')
  const items = done.map(job => el('div', {class: 'up-item'}, el('strong', {}, job.festival_name + ' · ' + mktName(job.character)),
    el('video', {class: 'up-preview', src: job.video_url, controls: true, playsinline: true, preload: 'metadata', referrerpolicy: 'no-referrer'}),
    el('div', {class: 'row'}, button('릴스 카드에 넣기', () => mktToUpload(job, 'reel'), 'button'),
      el('a', {class: 'button secondary', href: job.video_url, target: '_blank', rel: 'noopener noreferrer', download: 'daesatu-reels.mp4'}, '영상 내려받기'), button('게시 글 복사', () => carCopy(mktReelCaption(job))))))
  return el('section', {class: 'card up-card'}, el('h2', {}, '완성한 마스코트 영상'),
    ...upByHand(['영상을 내려받아요.', '게시 글을 복사해요.', '인스타그램에서 릴스로 올리고, AI 로 만든 영상이라는 표시를 켜요.']),
    ...(items.length ? items : [p('아직 완성한 영상이 없어요. 가지고 있는 MP4 는 아래 게시 카드에서 직접 골라도 돼요.', 'hint'), el('div', {class: 'row'}, button('릴스 만들러 가기', () => { mktState().insta = 'reels'; route('insta') }, 'button'))]))
}
function upCarouselMaterials() {
  const c = carState()
  const body = c.files.length ? [el('div', {class: 'car-grid'}, ...c.files.map((f, i) => el('figure', {}, f.canvas, el('figcaption', {}, el('a', {class: 'button secondary small', href: f.url, download: f.name}, (i + 1) + '번 내려받기'))))),
    el('div', {class: 'row'}, button('게시 카드에 이미지 넣기', carToUpload, 'button'), button('전부 내려받기', () => carSaveAll(c.files)), button('게시 글 복사', () => carCopy(carCaption(c.draft.caption))), button('대체 글 복사', () => carCopy(c.draft.alt)))]
    : [p('아직 만든 캐러셀이 없어요. 캐러셀은 저장되지 않아서 새로고침하면 다시 만들어야 해요. 가지고 있는 이미지는 아래 게시 카드에서 직접 골라도 돼요.', 'hint'), el('div', {class: 'row'}, button('캐러셀 만들러 가기', () => { mktState().insta = 'carousel'; route('insta') }, 'button'))]
  return el('section', {class: 'card up-card'}, el('h2', {}, '만든 캐러셀 이미지'),
    ...upByHand(['이미지를 모두 내려받아요.', '게시 글을 복사해요.', '인스타그램 새 게시물에서 여러 장을 번호 순서대로 고르고, 4:5 비율로 올리고, AI 를 썼다는 표시를 켜요.']), ...body)
}

function upCardView(key) {
  const spec = UP_CARDS[key], card = UP.cards[key], reason = upReason(key), sending = UP.busy === key
  const bar = el('progress', {id: 'up-progress', max: 100, value: UP.percent})
  return el('section', {class: 'card up-card', id: 'up-card-' + key}, el('h2', {}, spec.title),
    p('대상 계정: ' + (UP.status ? upAccountName(spec.provider) : '확인 중'), 'hint'),
    reason && !sending ? el('div', {class: 'info-box warning'}, reason) : null,
    card.notice ? upFetchNotice(card.notice, card.kept) : null,
    ...upMedia(key),
    ...(key === 'ytvideo' ? upYoutubeFields(card) : [upArea('up-caption-' + key, '게시 문구 (2200자, # 30개·@ 20개까지)', card.caption, v => { card.caption = v })]),
    el('div', {class: 'field'}, upCheck(card.ai, on => { card.ai = on }, 'AI 사용 표시 (AI 로 만들었거나 고친 내용이 있어요)')),
    p('영상·음원·글꼴·인물을 쓸 권리가 있는지 확인하세요.', 'hint'),
    key === 'ytvideo' ? upTerms() : p('게시하면 파일과 게시 문구가 대사투 서버를 거쳐 인스타그램으로 가요. 인스타그램이 파일을 가져갈 수 있게 잠깐 로그인 없이 열리는 임시 주소를 만들어요. 서버의 파일은 게시 작업이 끝나면 지우고, 게시에 쓰지 않은 파일도 시간이 지나면 지워요. 서버에는 게시한 사람·상태·링크 같은 작업 기록이 남아요.', 'hint'),
    card.error ? el('div', {class: 'form-error', role: 'alert'}, card.error) : null,
    el('div', {id: 'up-state-' + key}, card.job ? upJobView(card.job) : null),
    sending ? el('div', {class: 'up-progress', role: 'status'}, bar, el('span', {id: 'up-progress-text'}, UP.progress)) : null,
    button(sending ? '보내는 중…' : spec.label, () => upClick(key), 'button wide up-button', {id: 'up-go-' + key, disabled: !!reason || !!UP.busy}))
}

function upDefaultDescription() {
  const concept = String((S.w && (S.w.plan && S.w.plan.concept || S.w.conditions && S.w.conditions.concept)) || '').replace(/[<>]/g, '').trim()
  return (concept ? concept + '\n\n' : '') + '#대구 #대구사투리 #대키미 #외지몽'
}

function upDefaults() {
  const youtube = UP.cards.ytvideo
  if (!youtube.descFilled) { youtube.descFilled = true; youtube.desc = upDefaultDescription() }
}

function uploadView() {
  upSync()
  upDefaults()
  const opening = !(UP.root && UP.root.isConnected)   // 다른 화면에서 들어왔으면 앞서 그린 화면은 떨어져 있다
  // 한 번에 한 종류만 보여 준다. 고른 파일·입력·진행 상태는 UP 에 있어서 화면을 바꿔도 남는다.
  const [tab, , key] = upShown()
  const chooser = el('div', {class: 'ig-kinds', role: 'group', 'aria-label': '올릴 게시물 종류'}, ...UP_TABS.map(([id, text, card]) =>
    button([upLogo(UP_CARDS[card].provider), text + (UP.busy === card ? ' · 보내는 중' : '')], () => { if (UP.tab !== id) { UP.tab = id; render() } }, 'button' + (tab === id ? '' : ' secondary'), {'aria-pressed': String(tab === id)})))
  const root = el('div', {}, heading('올리기', '게시물 종류를 골라요. 계정이 연결돼 있으면 확인 창을 거쳐 축제 공식 계정에 게시해요.', [button('새로고침', () => { upLoad(); spLoad(null) }, 'button secondary')]),
    upAccounts(), chooser, tab === 'reels' ? upReelsMaterials() : tab === 'carousel' ? upCarouselMaterials() : upYoutubeByHand(), upCardView(key),
    el('section', {class: 'card up-card'}, el('h2', {}, '최근 작업'), el('div', {id: 'up-recent'}, ...upRecentList())), snsPostedCard(opening ? 'force' : false))
  UP.root = root
  if (opening) upLoad()
  return root
}

window.addEventListener('beforeunload', e => { if (UP.busy) { e.preventDefault(); e.returnValue = '' } })

/* 올린 게시물: 이 사이트에서 YouTube·Instagram 에 올라간 게시물만 모아 보여 준다(실패·확인 필요 작업은 '최근 작업'에).
   최고관리자는 모든 사람의 게시물을, 나머지는 본인 것만 본다. 올리기 화면과 내 결과물 화면에 함께 둔다. */
const SP = {filter: 'all', posts: null, titles: true, error: '', loading: false, at: 0}
const SP_KIND = {'youtube/video': 'Shorts', 'instagram/reel': 'Reels', 'instagram/carousel': '카드뉴스'}
const SP_FILTERS = [['all', '전체'], ['youtube', 'YouTube'], ['instagram', 'Instagram']]
async function spLoad(box) {
  if (SP.loading) return
  SP.loading = true; SP.error = ''
  try { const r = await api('/api/sns/posted'); SP.posts = r.posts || []; SP.titles = r.titles !== false; SP.at = Date.now() }
  catch (e) { SP.error = '올린 게시물을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.'; if (!SP.posts) SP.posts = [] }
  finally { SP.loading = false }
  spPaint(box)
}
// 화면에 붙어 있는 목록만 새로 그린다(다른 화면으로 옮겼으면 그대로 둔다)
function spPaint(box) { const now = box && box.isConnected ? box : typeof document !== 'undefined' ? document.querySelector?.('.sp-card') : null; if (now && now.isConnected) now.replaceWith(snsPostedCard(false)) }
function spRow(post) {
  const when = new Date(post.created_at * 1000).toLocaleString('ko-KR', {dateStyle: 'medium', timeStyle: 'short'})
  const name = post.title || (SP.titles ? '(제목 없음)' : '(제목은 기록되지 않았어요)')
  return el('li', {class: 'sp-row'},
    el('span', {class: 'sp-where'}, upLogo(post.provider), SP_KIND[post.provider + '/' + post.kind] || post.kind),
    el('div', {class: 'sp-main'}, el('strong', {}, name), el('small', {class: 'muted'}, when + (post.by ? ' · 올린 사람 ' + post.by : ''))),
    upSafeLink(post.link) ? outsideLink('게시물 보기', post.link) : el('small', {class: 'muted'}, '링크 없음'))
}
// load: 처음이거나 1분이 지났으면 불러온다. 'force' 면 늘 다시 불러온다(새로고침).
function snsPostedCard(load = true) {
  const posts = SP.posts || []
  const shown = posts.filter(x => SP.filter === 'all' || x.provider === SP.filter)
  const count = id => id === 'all' ? posts.length : posts.filter(x => x.provider === id).length
  const box = el('section', {class: 'card up-card sp-card'},
    el('h2', {}, '올린 게시물'),
    p('이 사이트에서 YouTube·Instagram 에 올린 게시물이에요. 올리다 멈춘 작업은 올리기 화면의 \'최근 작업\'에서 확인해요.', 'hint'),
    el('div', {class: 'row sp-filters', role: 'group', 'aria-label': '플랫폼 고르기'}, ...SP_FILTERS.map(([id, text]) =>
      button((id === 'all' ? [] : [upLogo(id)]).concat(text + ' ' + count(id)), () => { SP.filter = id; spPaint(box) },
        'button small' + (SP.filter === id ? '' : ' secondary'), {'aria-pressed': String(SP.filter === id), 'data-sp': id}))),
    SP.error ? el('div', {class: 'info-box warning', role: 'status'}, SP.error) : null,
    SP.posts === null ? p('올린 게시물을 불러오는 중이에요.', 'hint')
      : shown.length ? el('ul', {class: 'sp-list'}, ...shown.map(spRow))
      : p(posts.length ? '이 플랫폼에 올린 게시물이 없어요.' : '아직 올린 게시물이 없어요.', 'hint'))
  if (load === 'force' || (load && (SP.posts === null || Date.now() - SP.at > 60000))) spLoad(box)
  return box
}
