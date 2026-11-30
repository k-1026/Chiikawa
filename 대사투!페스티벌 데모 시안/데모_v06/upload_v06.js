// 영상 업로드: 버튼을 누르면 이 브라우저에서 YouTube 로 바로 올린다.
// 영상과 구글 로그인 토큰은 우리 서버로 보내지 않고 저장하지도 않는다(토큰은 이 탭의 메모리에만 둔다).
// 구글 로그인 창은 클릭한 그 순간에 열어야 막히지 않으므로, upClick 은 첫 await 전에 requestAccessToken 을 부른다.
const UP_SCOPE = 'https://www.googleapis.com/auth/youtube.upload'
const UP_INIT = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'
const UP_GSI = 'https://accounts.google.com/gsi/client'
const UP_PRIVACY = [['private', '비공개', '나만 볼 수 있어요'], ['unlisted', '일부 공개', '링크를 아는 사람만 봐요'], ['public', '공개', '누구나 볼 수 있어요']]
const UP_UNSURE = '업로드가 끝났는지 확인하지 못했어요. YouTube Studio 에 같은 영상이 있는지 먼저 확인한 뒤 다시 눌러 주세요.'

function upFresh(owner) {
  return {owner, file: null, meta: null, preview: '', title: '', desc: '', descFilled: false, privacy: 'private', kids: '', synthetic: false, agree: false,
    token: '', expires: 0, busy: false, progress: 0, result: null, error: ''}
}
let UP = upFresh(null)

function upStored(key) { try { return localStorage.getItem(key + ':' + UP.owner) || '' } catch (e) { return '' } }
function upStore(key, value) { try { localStorage.setItem(key + ':' + UP.owner, value) } catch (e) {} }

// 다른 사람이 같은 브라우저에서 로그인하면 앞사람의 영상·구글 연결을 버린다.
function upSync() {
  const id = S.user ? S.user.id : null
  if (UP.owner === id) return
  upForget()
  UP = upFresh(id)
  UP.kids = upStored('up-kids')
  UP.agree = upStored('up-agree') === '1'
}
function upForget() {
  if (UP.preview && typeof URL !== 'undefined') URL.revokeObjectURL(UP.preview)
  UP = upFresh(null)
}
function upClientId() { return (S.status && S.status.features && S.status.features.google_client_id) || '' }
function upToken() { return UP.token && Date.now() < UP.expires ? UP.token : null }

function upProblem() {
  const f = UP.file, title = UP.title.trim()
  if (!f) return '올릴 영상 파일을 골라 주세요.'
  if (!String(f.type).startsWith('video/') || !f.size) return '영상 파일만 올릴 수 있어요. MP4 파일을 권해요.'
  const shape = upShapeProblem()
  if (shape) return shape
  if (!title) return '제목을 적어 주세요.'
  if (title.length > 100) return '제목은 100자까지 적을 수 있어요.'
  if (new TextEncoder().encode(UP.desc).length > 5000) return '설명이 너무 길어요(한글 약 1,600자까지).'
  if (/[<>]/.test(title + UP.desc)) return '제목과 설명에는 < > 기호를 쓸 수 없어요.'
  if (!UP_PRIVACY.some(([id]) => id === UP.privacy)) return '공개 범위를 골라 주세요.'
  if (UP.kids !== 'yes' && UP.kids !== 'no') return '어린이용 영상인지 골라 주세요. YouTube 가 꼭 묻는 항목이에요.'
  if (!UP.agree) return 'YouTube 이용 안내에 동의해 주세요.'
  return ''
}

// 유튜브 쇼츠만 올린다: 세로 또는 정사각형, 3분 이하. 쇼츠로 분류할지는 YouTube 가 정한다.
function upShapeProblem() {
  const m = UP.meta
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

function upBody() {
  return {snippet: {title: UP.title.trim(), description: UP.desc, categoryId: '22'},
    status: {privacyStatus: UP.privacy, selfDeclaredMadeForKids: UP.kids === 'yes', containsSyntheticMedia: UP.synthetic}}
}

function upSignIn() {
  const oauth = typeof google !== 'undefined' && google.accounts && google.accounts.oauth2
  if (!oauth) return Promise.reject(new Error('구글 로그인 도구를 아직 불러오지 못했어요. 잠시 후 다시 눌러 주세요. 광고 차단 기능이 있으면 꺼 주세요.'))
  return new Promise((resolve, reject) => {
    const client = oauth.initTokenClient({client_id: upClientId(), scope: UP_SCOPE,
      callback: answer => {
        if (!answer || answer.error || !answer.access_token) return reject(new Error('구글 로그인에서 동의하지 않아 올리지 않았어요.'))
        if (!oauth.hasGrantedAllScopes(answer, UP_SCOPE)) return reject(new Error('YouTube 업로드 권한을 허용하지 않아 올리지 않았어요. 다시 눌러 권한을 허용해 주세요.'))
        UP.token = answer.access_token
        UP.expires = Date.now() + (Number(answer.expires_in) || 3600) * 1000 - 60000
        resolve(UP.token)
      },
      error_callback: e => reject(new Error(e && e.type === 'popup_failed_to_open' ? '구글 로그인 창이 막혔어요. 브라우저의 팝업을 허용한 뒤 다시 눌러 주세요.' : '구글 로그인 창이 닫혀 올리지 않았어요.'))})
    client.requestAccessToken()
  })
}

async function upStartError(response) {
  let reason = ''
  try { reason = (await response.json()).error.errors[0].reason } catch (e) {}
  if (response.status === 401) { UP.token = ''; return '구글 로그인이 만료됐어요. 버튼을 다시 눌러 주세요.' }
  if (reason === 'quotaExceeded' || reason === 'uploadLimitExceeded') return 'YouTube 업로드 한도를 넘었어요. 내일 다시 시도해 주세요.'
  if (reason === 'youtubeSignupRequired') return '이 구글 계정에는 YouTube 채널이 없어요. 채널을 만든 뒤 다시 눌러 주세요.'
  return 'YouTube 가 업로드를 받지 않았어요(오류 ' + response.status + (reason ? ' · ' + reason : '') + ').'
}

async function upSend(file, body, token) {
  let start
  try {
    start = await fetch(UP_INIT, {method: 'POST', body: JSON.stringify(body), headers: {Authorization: 'Bearer ' + token,
      'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': String(file.size), 'X-Upload-Content-Type': file.type}})
  } catch (e) { throw new Error('YouTube 에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 눌러 주세요.') }
  if (!start.ok) throw new Error(await upStartError(start))
  const address = start.headers.get('Location') || ''
  if (!address.startsWith('https://www.googleapis.com/upload/youtube/')) throw new Error('YouTube 가 올릴 주소를 알려 주지 않았어요. 다시 눌러 주세요.')
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('PUT', address)
    xhr.setRequestHeader('Authorization', 'Bearer ' + token)
    xhr.setRequestHeader('Content-Type', file.type)
    xhr.upload.onprogress = e => { if (e.lengthComputable) upShowProgress(Math.round(e.loaded / e.total * 100)) }
    xhr.onerror = xhr.onabort = () => reject(new Error(UP_UNSURE))
    xhr.onload = () => {
      let video = null
      try { video = JSON.parse(xhr.responseText) } catch (e) {}
      if ((xhr.status === 200 || xhr.status === 201) && video && /^[A-Za-z0-9_-]{6,20}$/.test(video.id || '')) return resolve(video)
      reject(new Error(UP_UNSURE))
    }
    xhr.send(file)
  })
}

function upShowProgress(percent) {
  UP.progress = percent
  const bar = document.getElementById('up-progress'), text = document.getElementById('up-progress-text')
  if (bar) bar.value = percent
  if (text) text.textContent = percent < 100 ? '올리는 중… ' + percent + '%' : 'YouTube 가 받은 영상을 확인하는 중…'
}

function upRedraw() { if (S.page === 'upload') render() }

async function upClick() {
  upSync()
  if (UP.busy) return
  if (UP.result) { UP.error = '이 영상은 이미 올렸어요. 다른 영상을 올리려면 파일을 새로 골라 주세요.'; return upRedraw() }
  UP.error = upProblem()
  if (!UP.error && !upClientId()) UP.error = '구글 연결 설정 전이라 아직 올릴 수 없어요.'
  if (UP.error) return upRedraw()
  const mine = UP, file = UP.file, body = upBody()
  UP.busy = true
  UP.progress = 0
  try {
    const signIn = upToken() ? null : upSignIn()   // 클릭 직후 바로 로그인 창을 연다
    upRedraw()
    if (signIn) await signIn
    if (UP !== mine) return
    const video = await upSend(file, body, mine.token)
    mine.result = {id: video.id, privacy: (video.status && video.status.privacyStatus) || body.status.privacyStatus}
    if (UP === mine) feedback('YouTube 에 올렸어요.')
  } catch (e) {
    mine.error = e.message
  } finally {
    mine.busy = false
    upRedraw()
  }
}

function upDisconnect() {
  const token = UP.token
  UP.token = ''
  UP.expires = 0
  if (token && typeof google !== 'undefined') google.accounts.oauth2.revoke(token, done => feedback(done && done.successful === false ? '연결 해제를 확인하지 못했어요. 구글 계정 보안 설정에서 해제해 주세요.' : '구글 연결을 해제했어요.', !!(done && done.successful === false)))
  upRedraw()
}

function upPick(file) {
  if (UP.busy) return
  if (UP.preview) URL.revokeObjectURL(UP.preview)
  UP.file = file || null
  UP.preview = file ? URL.createObjectURL(file) : ''
  UP.result = null
  UP.error = ''
  UP.meta = null
  if (file) {
    const mine = UP, url = UP.preview
    upReadMeta(url).then(meta => {
      if (UP !== mine || UP.preview !== url) return
      UP.meta = meta
      UP.error = upShapeProblem()
      upRedraw()
    })
  }
  if (file && !UP.title.trim()) UP.title = file.name.replace(/\.[^.]+$/, '').replace(/[<>]/g, '').slice(0, 100)
  upRedraw()
}

// 구글 로그인 창이 클릭에 바로 열리도록, 업로드 화면을 열 때 미리 불러온다.
function upLoadGoogle() {
  if (!upClientId() || document.querySelector('script[src="' + UP_GSI + '"]')) return
  const script = document.createElement('script')
  script.src = UP_GSI
  script.async = true
  script.onerror = () => { script.remove(); feedback('구글 로그인 도구를 불러오지 못했어요. 광고 차단 기능이나 인터넷 연결을 확인해 주세요.', true) }
  document.head.append(script)
}

function upRadios(name, options, chosen, onPick) {
  return el('div', {class: 'up-options', role: 'radiogroup'}, ...options.map(([id, label, hint]) => {
    const input = el('input', {type: 'radio', name, value: id, disabled: UP.busy, onchange: () => onPick(id)})
    input.checked = chosen === id
    return el('label', {class: 'check-label'}, input, el('span', {}, label, hint ? el('small', {class: 'muted'}, ' · ' + hint) : null))
  }))
}

function upDefaultDescription() {
  const concept = String((S.w && (S.w.plan && S.w.plan.concept || S.w.conditions && S.w.conditions.concept)) || '').replace(/[<>]/g, '').trim()
  return (concept ? concept + '\n\n' : '') + '#대구 #대구사투리 #대키미 #외지몽'
}

function uploadView() {
  upSync()
  upLoadGoogle()
  if (!UP.descFilled) { UP.descFilled = true; if (!UP.desc) UP.desc = upDefaultDescription() }
  const ready = !!upClientId()
  const file = el('input', {id: 'up-file', type: 'file', accept: 'video/*', disabled: UP.busy, onchange: e => upPick(e.target.files[0])})
  // 화면을 다시 그려도 파일 칸에 고른 파일 이름이 남게 한다
  if (UP.file && typeof DataTransfer !== 'undefined') { try { const kept = new DataTransfer(); kept.items.add(UP.file); file.files = kept.files } catch (e) {} }
  const title = el('input', {id: 'up-title', maxlength: 100, value: UP.title, disabled: UP.busy, placeholder: '영상 제목', oninput: e => { UP.title = e.target.value }})
  const desc = el('textarea', {id: 'up-desc', rows: 4, disabled: UP.busy, oninput: e => { UP.desc = e.target.value }})
  desc.value = UP.desc
  const synthetic = el('input', {type: 'checkbox', disabled: UP.busy, onchange: e => { UP.synthetic = e.target.checked }})
  synthetic.checked = UP.synthetic
  const agree = el('input', {type: 'checkbox', disabled: UP.busy, onchange: e => { UP.agree = e.target.checked; upStore('up-agree', UP.agree ? '1' : '') }})
  agree.checked = UP.agree
  const terms = el('details', {class: 'ref-terms', open: !UP.agree}, el('summary', {}, 'YouTube 업로드 이용 안내'), el('ul', {},
    el('li', {}, '이 업로드는 YouTube API 서비스를 써요. 올리면 ', outsideLink('YouTube 서비스 약관', 'https://www.youtube.com/t/terms'), '에 동의하게 돼요. Google 의 정보 처리는 ', outsideLink('Google 개인정보처리방침', 'http://www.google.com/policies/privacy'), '을 따라요.'),
    el('li', {}, '영상·제목·설명은 이 브라우저에서 YouTube 로 바로 보내요. 대사투 서버는 영상과 구글 로그인 정보를 받지도 저장하지도 않아요.'),
    el('li', {}, '요청하는 권한은 YouTube 업로드 하나예요. 로그인 정보는 이 화면을 닫거나 로그아웃하면 지워져요. 동의 취소는 아래 “구글 연결 해제”나 ', outsideLink('Google 계정 권한 설정', 'https://security.google.com/settings/security/permissions'), '에서 할 수 있어요.'),
    el('li', {}, '이 브라우저에는 어린이용 선택과 이 동의 여부만 기억해요. 문의는 대사투 운영 팀에 해 주세요.'),
    el('li', {}, '권리가 있는 영상·음악만 올려 주세요. 남의 영상이나 음원은 올리지 마세요.')),
    el('label', {class: 'check-label'}, agree, el('span', {}, 'YouTube 서비스 약관에 동의하고 위 안내를 확인했어요.')))
  const done = UP.result ? el('div', {class: 'info-box up-done', role: 'status'},
    el('strong', {}, '업로드했어요 · 공개 범위: ' + ((UP_PRIVACY.find(([id]) => id === UP.result.privacy) || [])[1] || UP.result.privacy)),
    el('div', {class: 'row'}, outsideLink('영상 보기', 'https://youtu.be/' + UP.result.id), outsideLink('YouTube Studio 에서 확인', 'https://studio.youtube.com/video/' + UP.result.id + '/edit')),
    p('YouTube 가 처리하는 동안은 영상이 바로 재생되지 않을 수 있어요.', 'hint')) : null
  const youtube = el('section', {class: 'card up-card'},
    el('h2', {}, 'YouTube Shorts'),
    ready ? null : el('div', {class: 'info-box warning'}, '구글 연결 설정 전이라 업로드 버튼이 꺼져 있어요. 운영자가 구글 클라이언트 ID 를 서버에 넣으면 켜져요.'),
    el('div', {class: 'field'}, el('label', {for: 'up-file'}, '영상 파일'), file, UP.file ? p('선택한 영상: ' + UP.file.name + ' · ' + (UP.file.size / 1048576).toFixed(1) + 'MB' + (UP.meta && !UP.meta.failed && Number.isFinite(UP.meta.seconds) ? ' · ' + UP.meta.width + '×' + UP.meta.height + ' · ' + Math.round(UP.meta.seconds) + '초' : ''), 'hint') : p('쇼츠만 올려요. 세로나 정사각형, 3분 이하 영상을 골라 주세요. 쇼츠로 보여 줄지는 YouTube 가 정해요.', 'hint')),
    UP.preview ? el('video', {class: 'up-preview', src: UP.preview, controls: true, playsinline: true, preload: 'metadata'}) : null,
    el('div', {class: 'field'}, el('label', {for: 'up-title'}, '제목'), title),
    el('div', {class: 'field'}, el('label', {for: 'up-desc'}, '설명 · 해시태그 (미리 채워 둔 내용은 고칠 수 있어요)'), desc),
    el('div', {class: 'field'}, el('label', {}, '공개 범위'), upRadios('up-privacy', UP_PRIVACY, UP.privacy, id => { UP.privacy = id })),
    el('div', {class: 'field'}, el('label', {}, '어린이용으로 만든 영상인가요?'), upRadios('up-kids', [['no', '아니요'], ['yes', '예']], UP.kids, id => { UP.kids = id; upStore('up-kids', id) })),
    el('div', {class: 'field'}, el('label', {class: 'check-label'}, synthetic, el('span', {}, 'AI 등으로 만들었고, 실제 있었던 일처럼 보이는 장면이 있어요. (캐릭터 애니메이션처럼 누가 봐도 만든 장면이면 보통 해당하지 않아요)'))),
    terms,
    UP.error ? el('div', {class: 'form-error', role: 'alert'}, UP.error) : null,
    done,
    UP.busy ? el('div', {class: 'up-progress', role: 'status'}, el('progress', {id: 'up-progress', max: 100, value: UP.progress}), el('span', {id: 'up-progress-text'}, UP.progress ? '올리는 중… ' + UP.progress + '%' : '구글 로그인과 업로드를 준비하는 중…')) : null,
    button(UP.busy ? '업로드 중…' : 'YouTube에 업로드', upClick, 'button wide up-button', {disabled: !ready || UP.busy || !!UP.result}),
    p('버튼을 누르면 위 내용 그대로 내 YouTube 채널에 바로 올라가요. 처음에는 구글 로그인 창이 열리고, 동의하면 이어서 올라가요. 업로드가 끝날 때까지 이 창을 닫지 마세요.', 'hint'),
    UP.token ? button('구글 연결 해제', upDisconnect, 'text-link') : null)
  const kind = UP.tab || 'shorts'
  const chooser = el('div', {class: 'ig-kinds', role: 'group', 'aria-label': '올릴 게시물 종류'}, ...UP_TABS.map(([id, text]) => button(text, () => { if (kind !== id) { UP.tab = id; render() } }, 'button' + (kind === id ? '' : ' secondary'), {'aria-pressed': String(kind === id)})))
  const section = kind === 'reels' ? upReels() : kind === 'carousel' ? upCarousel() : youtube
  return el('div', {}, heading('업로드', '게시물 종류마다 올리는 곳이 달라요.'), chooser, section)
}

const UP_TABS = [['shorts', '유튜브 쇼츠'], ['reels', '인스타 릴스'], ['carousel', '인스타 캐러셀']]

/* 인스타그램은 아직 계정을 연결하지 않아, 사이트가 올리지 않고 직접 올릴 때 필요한 것만 모아 보여 준다. */
function upInstagram(title, steps, ...children) {
  return el('section', {class: 'card up-card'}, el('h2', {}, title), el('span', {class: 'pill warn'}, '자동 업로드 준비 중'),
    p('아직 사이트가 인스타그램에 올리지는 않아요. 아래 순서대로 직접 올려 주세요.', 'hint'), el('ol', {class: 'area-flow'}, ...steps.map(t => el('li', {}, t))), ...children,
    p(outsideLink('인스타그램 열기', 'https://www.instagram.com/')))
}
function upReels() {
  const done = mktJobs().filter(j => j.state === 'completed')
  const cards = done.map(job => el('div', {class: 'up-item'}, el('strong', {}, job.festival_name + ' · ' + mktName(job.character)),
    el('video', {class: 'up-preview', src: job.video_url, controls: true, playsinline: true, preload: 'metadata', referrerpolicy: 'no-referrer'}),
    el('div', {class: 'row'}, el('a', {class: 'button', href: job.video_url, target: '_blank', rel: 'noopener noreferrer', download: 'daesatu-reels.mp4'}, '영상 내려받기'), button('게시 글 복사', () => carCopy(mktReelCaption(job))))))
  return upInstagram('인스타 릴스', ['영상을 내려받아요.', '게시 글을 복사해요.', '인스타그램에서 릴스로 올리고, AI 로 만든 영상이라는 표시를 켜요.'],
    ...(cards.length ? cards : [p('아직 완성한 영상이 없어요.', 'hint'), el('div', {class: 'row'}, button('릴스 만들러 가기', () => { mktState().insta = 'reels'; route('insta') }, 'button'))]))
}
function upCarousel() {
  const c = carState()
  const body = c.files.length ? [el('div', {class: 'car-grid'}, ...c.files.map((f, i) => el('figure', {}, f.canvas, el('figcaption', {}, el('a', {class: 'button secondary small', href: f.url, download: f.name}, (i + 1) + '번 내려받기'))))),
    el('div', {class: 'row'}, button('전부 내려받기', () => carSaveAll(c.files), 'button'), button('게시 글 복사', () => carCopy(carCaption(c.draft.caption))), button('대체 글 복사', () => carCopy(c.draft.alt)))]
    : [p('아직 만든 캐러셀이 없어요. 캐러셀은 저장되지 않아서 새로고침하면 다시 만들어야 해요.', 'hint'), el('div', {class: 'row'}, button('캐러셀 만들러 가기', () => { mktState().insta = 'carousel'; route('insta') }, 'button'))]
  return upInstagram('인스타 캐러셀', ['이미지를 모두 내려받아요.', '게시 글을 복사해요.', '인스타그램 새 게시물에서 여러 장을 번호 순서대로 고르고, 4:5 비율로 올려요.'], ...body)
}

window.addEventListener('beforeunload', e => { if (UP.busy) { e.preventDefault(); e.returnValue = '' } })
