/* K08 로그인·시작 전 질문. 로그인은 모의(데모) — 실제 연동은 K08.md */
(() => {
  const { S, esc, st, src, seg, store, toast, go, render } = window.H;
  const K = window.K;
  const Q = window.SURVEY;
  const { $view, $app, auth } = K;

  /* ---------- 게이트: 로그인 → 설문 ---------- */
  window.GATE = () => {
    applyLang();
    const a = auth();
    $app.classList.toggle('gate', !a || !store.get('survey', null));
    if (!a) { $view.innerHTML = gateLogin(); return true; }
    if (!store.get('survey', null)) { $view.innerHTML = gateSurvey(); return true; }   // 로그인(또는 둘러보기) 직후 "1분만요"가 가장 먼저
    return false;
  };
  const T = (ko, en) => K.t(ko, en);
  const langBar = () => `<div class="seg" role="group" aria-label="Language / 언어"><button data-act="lang" data-l="ko" aria-pressed="${K.lang() === 'ko'}">한국어</button><button data-act="lang" data-l="en" aria-pressed="${K.lang() === 'en'}">English</button></div>`;
  K.langBar = langBar;
  const TABS = { home: ['홈', 'Home'], about: ['행사정보', 'Info'], order: ['주문', 'Order'], map: ['지도', 'Map'], dialect: ['사투리', 'Dialect'], more: ['더보기', 'More'] };
  const applyLang = () => {   // 하단 메뉴·제목줄 글자를 선택한 언어로
    document.documentElement.lang = K.lang();
    document.querySelectorAll('.tabbar button').forEach((b) => { const x = TABS[b.dataset.go]; const s = b.querySelectorAll('span')[1]; if (x && s) s.textContent = T(x[0], x[1]); });
    const sub = document.querySelector('.brand-sub'); if (sub) sub.textContent = T('2027 대구 사투리 페스티벌', '2027 Daegu Dialect Festival');
  };
  const gateLogin = () => {
    const [dk, om] = S.mascots; const FE = window.FESTIVAL_EN;
    return `<section class="card gate-card">
      ${langBar()}
      <div class="duo"><figure><img src="${dk.img}" alt="${esc(dk.alt)}"></figure><span class="and">&</span><figure><img src="${om.img}" alt="${esc(om.alt)}"></figure></div>
      <h1>대사투</h1><p class="muted">${esc(T(S.festival.fullName, FE.fullName))} · ${esc(T(S.festival.dates, FE.dates))}</p>
      <div class="message"><div class="q">“${esc(T(S.festival.message, FE.message))}”</div></div>
      <label class="fld" for="nick">${T('닉네임 (모의 로그인 — 실제 카카오·구글 연동 없음)', 'Nickname (demo login - no real Kakao/Google connection)')}</label>
      <input class="txt" id="nick" maxlength="12" placeholder="${T('예: 대구초보', 'e.g. Daegu Newbie')}">
      <button class="btn-kakao" data-act="auth" data-p="kakao">💬 ${T('카카오로 시작하기', 'Continue with Kakao')}</button>
      <button class="btn-google" data-act="auth" data-p="google">G ${T('구글로 시작하기', 'Continue with Google')}</button>
      <button class="btn ghost" data-act="browse" style="width:100%;margin-top:8px">${T('로그인 없이 둘러보기', 'Browse without logging in')}</button>
      <p class="muted" style="margin-top:12px">${T('주문·투표는 로그인 후에 해요. 구매(카카오페이)는 카카오 계정만 가능해요. 구글 계정은 열람·설문·투표가 가능하고, 구매는 현장 키오스크에서 해 주세요.', 'Ordering and voting need a login. Online purchase (KakaoPay) is for Kakao accounts only. Google accounts can browse, take the survey and vote; please buy at the on-site kiosk.')}</p>
      <p class="muted">${T('웹을 쓰지 않아도 축제에는 똑같이 참여할 수 있어요.', 'You can enjoy the festival just the same without this website.')}</p>
    </section>`;
  };
  const qHtml = (q, hide) => {
    const en = K.lang() === 'en' ? window.SURVEY_EN[q.id] : null; const ql = en ? en.q : q.q;
    const lab = (o, i) => (en ? en.opts[i] : o);
    return `<div class="card" data-q="${q.id}" ${hide ? 'hidden' : ''}><b>${q.n ? q.n + '. ' : ''}${esc(ql)}</b>
    ${q.type === 'select' ? `<select name="sv_${q.id}"><option value="">${T('선택', 'Select')}</option>${q.opts.map((o, i) => `<option value="${esc(o)}">${esc(lab(o, i))}</option>`).join('')}</select>`
      : `<div class="opts" ${q.type === 'likert' ? 'style="grid-template-columns:repeat(5,1fr)"' : ''}>${q.opts.map((o, i) => `<label><input type="${q.type === 'check' ? 'checkbox' : 'radio'}" name="sv_${q.id}" value="${esc(o)}">${esc(lab(o, i))}</label>`).join('')}</div>`}</div>`;
  };
  const gateSurvey = () => `${langBar()}<div class="page-title">${T('시작 전에 1분만요 🙌', 'One minute before you start 🙌')}</div>
    <div class="card"><p class="muted">${T('모든 질문에 답해야 시작할 수 있어요. 응답은 통계로만 쓰고 계정 정보와 따로 보관해요.', 'Please answer every question to continue. Answers are used only for statistics and stored separately from your account.')}</p></div>
    ${Q.map((q) => qHtml(q) + (q.sub ? qHtml({ ...q.sub, type: 'radio' }, true) : '')).join('')}
    <button class="btn pri" data-act="survey-go" style="width:100%">${T('제출하고 시작하기', 'Submit and start')}</button>`;
  window.surveyCard = () => store.get('survey', null) ? '' : `<button class="card shortcut" style="text-align:left;width:100%" data-go="survey"><b>시작 전에 1분만요 🙌</b> <span class="muted">방문자 설문</span></button>`;
  Object.assign(window.VIEWS, { survey: () => gateSurvey() });
  document.addEventListener('change', (e) => {   // 조건부 문항: 가족 → 자녀 나이대, 1박 이상 → 숙박 지역
    const n = e.target.name || ''; if (!n.startsWith('sv_')) return;
    const q = Q.find((x) => 'sv_' + x.id === n && x.sub); if (!q) return;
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
      [...Q, ...Q.filter((q) => q.sub).map((q) => q.sub)].forEach((q) => {
        const box = document.querySelector(`[data-q="${q.id}"]`); if (box && box.hidden) return;
        const els = [...document.querySelectorAll(`[name="sv_${q.id}"]`)];
        const v = els[0] && els[0].tagName === 'SELECT' ? els[0].value : els.filter((x) => x.checked).map((x) => x.value).join(',');
        if (v) ans[q.id] = v; else if (!missing) missing = { q, box };
      });
      if (missing) { toast(T('모든 질문에 답해 주세요.', 'Please answer every question.')); if (missing.box) missing.box.scrollIntoView({ block: 'center' }); return; }
      store.set('survey', { done: true, skipped: false, ans }); go('home');
    } else if (a === 'browse') {
      store.set('auth', { provider: 'guest', name: T('둘러보기', 'Browsing') }); render();
    } else if (a === 'relogin') {
      store.set('auth', null); render();
    } else if (a === 'logout2') {
      ['auth', 'survey', 'cart', 'orders', 'votes', 'chat', 'stayStep'].forEach((k) => store.set(k, null)); history.replaceState(null, '', '#home'); render();
    }
  });
})();
