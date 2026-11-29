/* K08 로그인·시작 전 질문. 로그인은 모의(데모) — 실제 연동은 K08.md */
(() => {
  const { S, esc, st, src, seg, store, toast, go, render } = window.H;
  const K = window.K;
  const { $view, $app, auth } = K;

  /* ---------- 게이트: 로그인 → 설문 ---------- */
  /* 흐름: ① 처음 로그인(카카오·구글) → 설문(처음 한 번) → 이용  ② 둘러보기(설문 없음) → 주문·투표를 누르면 로그인 → 설문(처음 한 번) → 누르던 화면으로 */
  const needLogin = (h) => /^#(order|my)/.test(h) || h === '#debate:vote';
  // 설문 문항: 방문일 보기는 시간표에서 만들고, 보기가 없는 문항은 뺌. 문항이 하나도 없으면 설문을 건너뜀
  const DAYEN = { 월: 'Mon', 화: 'Tue', 수: 'Wed', 목: 'Thu', 금: 'Fri', 토: 'Sat', 일: 'Sun' };
  const enDay = (l) => String(l).replace(/[월화수목금토일]/g, (c) => DAYEN[c]);
  const qs = () => (window.SURVEY || []).map((q) => (q.fromSchedule
    ? { ...q, opts: (S.schedule || []).map((d) => d.label), optsEn: (S.schedule || []).map((d) => d.labelEn || enDay(d.label)) } : q))
    .filter((q) => q.opts && q.opts.length);
  const surveyOn = () => window.H.feat('survey') && qs().length > 0;
  window.GATE = () => {
    applyLang();
    const a = auth(); const guest = !!a && a.provider === 'guest';
    const surveyDone = !!store.get('survey', null) || !surveyOn();
    const wantLogin = guest && needLogin(location.hash);
    $app.classList.toggle('gate', !a || wantLogin || (!!a && !guest && !surveyDone));
    if (!a) { $view.innerHTML = gateLogin(false); return true; }
    if (wantLogin) { $view.innerHTML = gateLogin(true); return true; }
    if (!guest && !surveyDone) { $view.innerHTML = gateSurvey(); return true; }
    return false;
  };
  const T = (ko, en) => K.t(ko, en);
  const TABS = { home: ['홈', 'Home'], about: ['행사정보', 'Info'], order: ['주문', 'Order'], map: ['지도', 'Map'], dialect: ['사투리', 'Dialect'], more: ['더보기', 'More'] };
  const applyLang = () => {   // 하단 메뉴·제목줄 글자를 선택한 언어로
    document.documentElement.lang = K.lang();
    const bk = document.querySelector('.backbtn'); if (bk) bk.textContent = T('← 뒤로', '← Back');
    document.querySelectorAll('#langbar button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.l === K.lang())));   // 한/영 버튼은 항상 맨 위에 있음
    document.querySelectorAll('.tabbar button').forEach((b) => { const x = TABS[b.dataset.go]; const s = b.querySelectorAll('span')[1]; if (x && s) s.textContent = T(x[0], x[1]); });
    window.H.setHeader();
  };
  const gateLogin = (req) => {
    const [dk, om] = S.mascots || []; const FE = S.festival.en || {};
    return `<section class="card gate-card">
      ${dk && om ? `<div class="duo"><figure><img src="${dk.img}" alt="${esc(dk.alt)}"></figure><span class="and">&</span><figure><img src="${om.img}" alt="${esc(om.alt)}"></figure></div>` : ''}
      <h1>${esc(S.festival.name || '')}</h1><p class="muted">${[T(S.festival.fullName, FE.fullName), S.festival.dates].filter(Boolean).map(esc).join(' · ')}</p>
      ${S.festival.message ? `<div class="message"><div class="q">“${esc(T(S.festival.message, FE.message))}”</div></div>` : ''}
      ${req ? `<div class="callout"><b>${location.hash === '#debate:vote' ? T('투표하려면 로그인이 필요해요.', 'Please log in to vote.') : T('주문하려면 로그인이 필요해요.', 'Please log in to order.')}</b><br>${T('로그인한 뒤 처음 한 번 설문에 답하면 하던 화면으로 돌아와요.', 'After logging in, answer a short survey (first time only) and you will return to where you were.')}</div>` : ''}
      <label class="fld" for="nick">${T('닉네임 (모의 로그인 — 실제 카카오·구글 연동 없음)', 'Nickname (demo login - no real Kakao/Google connection)')}</label>
      <input class="txt" id="nick" maxlength="12" placeholder="${T('예: 대구초보', 'e.g. Daegu Newbie')}">
      <button class="btn-kakao" data-act="auth" data-p="kakao">💬 ${T('카카오로 시작하기', 'Continue with Kakao')}</button>
      <button class="btn-google" data-act="auth" data-p="google">G ${T('구글로 시작하기', 'Continue with Google')}</button>
      ${req ? `<button class="btn ghost" data-go="home" style="width:100%;margin-top:8px">${T('← 둘러보기로 돌아가기', '← Back to browsing')}</button>` : `<button class="btn ghost" data-act="browse" style="width:100%;margin-top:8px">${T('로그인 없이 둘러보기', 'Browse without logging in')}</button>`}
      <p class="muted" style="margin-top:12px">${T('주문·투표는 로그인 후에 해요. 구매(카카오페이)는 카카오 계정만 가능해요. 구글 계정은 열람·설문·투표가 가능하고, 구매는 현장 키오스크에서 해 주세요.', 'Ordering and voting need a login. Online purchase (KakaoPay) is for Kakao accounts only. Google accounts can browse, take the survey and vote; please buy at the on-site kiosk.')}</p>
      <p class="muted">${T('웹을 쓰지 않아도 축제에는 똑같이 참여할 수 있어요.', 'You can enjoy the festival just the same without this website.')}</p>
    </section>`;
  };
  const qHtml = (q, hide) => {
    const en = K.lang() === 'en' ? (window.SURVEY_EN || {})[q.id] : null; const ql = en && en.q ? en.q : q.q;
    const lab = (o, i) => (K.lang() === 'en' ? ((en && en.opts && en.opts[i]) || (q.optsEn && q.optsEn[i]) || o) : o);
    return `<div class="card" data-q="${q.id}" ${hide ? 'hidden' : ''}><b>${q.n ? q.n + '. ' : ''}${esc(ql)}</b>
    ${q.type === 'select' ? `<select name="sv_${q.id}"><option value="">${T('선택', 'Select')}</option>${q.opts.map((o, i) => `<option value="${esc(o)}">${esc(lab(o, i))}</option>`).join('')}</select>`
      : `<div class="opts" ${q.type === 'likert' ? 'style="grid-template-columns:repeat(5,1fr)"' : ''}>${q.opts.map((o, i) => `<label><input type="${q.type === 'check' ? 'checkbox' : 'radio'}" name="sv_${q.id}" value="${esc(o)}">${esc(lab(o, i))}</label>`).join('')}</div>`}</div>`;
  };
  const gateSurvey = () => `<div class="page-title">${T('시작 전에 1분만요 🙌', 'One minute before you start 🙌')}</div>
    <div class="card"><p class="muted">${T('모든 질문에 답해야 시작할 수 있어요. 응답은 통계로만 쓰고 계정 정보와 따로 보관해요.', 'Please answer every question to continue. Answers are used only for statistics and stored separately from your account.')}</p></div>
    ${qs().map((q, i) => qHtml({ ...q, n: i + 1 }) + (q.sub ? qHtml({ ...q.sub, type: 'radio' }, true) : '')).join('')}
    <button class="btn pri" data-act="survey-go" style="width:100%">${T('제출하고 시작하기', 'Submit and start')}</button>`;
  window.surveyCard = () => '';   // 둘러보기에는 설문이 없음(로그인할 때 처음 한 번만 물음)
  Object.assign(window.VIEWS, { survey: () => (surveyOn() ? gateSurvey() : window.H.soon()) });
  document.addEventListener('change', (e) => {   // 조건부 문항(보기에 따라 아래 문항이 열림)
    const n = e.target.name || ''; if (!n.startsWith('sv_')) return;
    const q = qs().find((x) => 'sv_' + x.id === n && x.sub); if (!q) return;
    const on = [].concat(q.sub.when).includes(e.target.value);
    const box = document.querySelector(`[data-q="${q.sub.id}"]`); if (box) box.hidden = !on;
  });
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-act]'); if (!el) return; const a = el.dataset.act;
    if (a === 'auth') {
      const nick = (document.getElementById('nick').value.trim()) || T('방문객', 'Visitor');
      store.set('auth', { provider: el.dataset.p, name: nick }); toast(T(`${el.dataset.p === 'kakao' ? '카카오' : '구글'} 로그인(모의) 완료`, `${el.dataset.p === 'kakao' ? 'Kakao' : 'Google'} login (demo) complete`)); render();
    } else if (a === 'lang') {
      store.set('lang', el.dataset.l); render();
    } else if (a === 'survey-go') {
      const ans = {}; let missing = null;
      [...qs(), ...qs().filter((q) => q.sub).map((q) => q.sub)].forEach((q) => {
        const box = document.querySelector(`[data-q="${q.id}"]`); if (box && box.hidden) return;
        const els = [...document.querySelectorAll(`[name="sv_${q.id}"]`)];
        const v = els[0] && els[0].tagName === 'SELECT' ? els[0].value : els.filter((x) => x.checked).map((x) => x.value).join(',');
        if (v) ans[q.id] = v; else if (!missing) missing = { q, box };
      });
      if (missing) { toast(T('모든 질문에 답해 주세요.', 'Please answer every question.')); if (missing.box) missing.box.scrollIntoView({ block: 'center' }); return; }
      store.set('survey', { done: true, skipped: false, ans }); render(); window.scrollTo(0, 0);
    } else if (a === 'browse') {
      store.set('auth', { provider: 'guest', name: T('둘러보기', 'Browsing') }); render();
    } else if (a === 'relogin') {
      store.set('auth', null); render();
    } else if (a === 'logout2') {
      ['auth', 'survey', 'cart', 'orders', 'votes', 'chat', 'stayStep'].forEach((k) => store.set(k, null)); history.replaceState(null, '', '#home'); render();
    }
  });
})();
