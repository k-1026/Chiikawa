/* 기본 화면(홈·행사정보·시간표·토론·지도·숙박 혜택)과 화면 이동.
   화면에 나오는 내용은 전부 data/ 파일에서 읽는다. 내용이 비면 멈추지 않고 숨기거나 "준비 중이에요"를 보여 준다. */
(() => {
  const S = window.SITE;
  const $view = document.getElementById('view');
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // localStorage는 데모 편의용 (막혀 있어도 화면은 정상 동작)
  const store = {
    get(k, d) { try { const v = localStorage.getItem('dst:' + k); return v ? JSON.parse(v) : d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem('dst:' + k, JSON.stringify(v)); } catch { /* 무시 */ } },
  };

  /* ---------- 공통 도구 ---------- */
  const lang = () => store.get('lang', 'ko') || 'ko';
  const tx = (key) => { const t = (window.TEXTS || {})[key]; return t ? ((lang() === 'en' && t.en) ? t.en : t.ko) : ''; };   // 안내 문구(data/texts.js)
  const has = (a) => Array.isArray(a) && a.length > 0;
  const feat = (k) => !(S.features && S.features[k] === false);        // 프로그램 켜고 끄기(data의 features)
  const yearOf = (f) => ((f.dates || '').match(/\d{4}/) || [f.year || ''])[0];
  const headerName = (f) => (lang() === 'en' && f.en && (f.en.headerName || (f.en.fullName && `${yearOf(f)} ${f.en.fullName}`.trim()))) || f.headerName || `${yearOf(f)} ${f.fullName || ''}`.trim();
  const soon = (extra) => `<div class="card soon" style="text-align:center"><h3>${esc(tx('soon'))}</h3><p class="muted">${esc(extra || tx('soonDetail'))}</p></div>`;
  // 상태 표시: 확정은 숨기고, 예정·미정은 방문객 말로
  const ST = { plan: ['plan', 'statusPlan'], tbd: ['tbd', 'statusTbd'] };
  const st = (k) => (ST[k] ? `<span class="st st-${ST[k][0]}">${esc(tx(ST[k][1]))}</span>` : '');
  const src = () => '';   // 출처 표시는 내부용이라 화면에 내지 않는다(데이터에는 그대로 남김)
  const kv = (label, val) => (val ? `<tr><th>${esc(label)}</th><td>${val}</td></tr>` : '');
  const lines = (s) => esc(s).replace(/\n/g, '<br>');

  const toast = (msg) => {
    const t = document.getElementById('toast');
    t.textContent = msg; t.classList.add('show');
    clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove('show'), 2200);
  };
  const seg = (name, items, cur) => `<div class="seg" role="tablist">${items.map(([k, l]) =>
    `<button role="tab" data-seg="${name}" data-k="${k}" aria-selected="${k === cur}">${l}</button>`).join('')}</div>`;
  // 바로가기가 가리키는 화면이 꺼진 프로그램이면 숨김
  const featOfGo = (go) => { const h = String(go || '').split(':')[0]; return ({ debate: 'debate', order: 'order', my: 'order', benefit: 'stay' })[h] || (go === 'about:food' ? 'food' : null); };
  const goOk = (go) => { const k = featOfGo(go); return !k || feat(k); };
  const firstDay = () => (has(S.schedule) ? S.schedule[0].key : '');

  /* ---------------- 홈 ---------------- */
  function home() {
    const f = S.festival; const D = S.debate || {};
    const [dk, om] = S.mascots || [];
    const chip = [f.fullName, f.place].filter(Boolean).map(esc).join(' · ');
    const title = String(f.heroTitle || '').split('\n');
    const sched = has(S.schedule) ? S.schedule : [];
    const shortcuts = (S.shortcuts || []).filter((s) => goOk(s.go) && !(s.auto === 'schedule' && !sched.length))
      .map((s) => (s.auto === 'schedule' ? { ...s, desc: `${sched[0].label}${sched.length > 1 ? ' ~ ' + sched[sched.length - 1].label : ''} ${lang() === 'en' ? 'schedule' : '일정'}` } : s));
    const hoursCard = (f.hours || (feat('debate') && D.dayNote))
      ? `<div class="card"><h3>🕒 ${esc(lang() === 'en' ? 'Hours' : '운영 시간')}</h3>${f.hours ? `<p>${esc(f.hours)}</p>` : ''}${feat('debate') && D.dayNote ? `<p class="muted" style="margin-top:6px">${esc(D.dayNote)}</p>` : ''}</div>` : '';
    return `
      <section class="hero">
        <div class="hero-top">
          ${chip ? `<span class="chip">${chip}</span>` : ''}
          ${f.heroTitle ? `<h1>${esc(title[0])}${title[1] ? `<br><em>${esc(title.slice(1).join(' '))}</em>` : ''}</h1>` : ''}
          ${f.heroLead ? `<p class="lead">${lines(f.heroLead)}</p>` : ''}
          ${f.dates ? `<div class="date">${esc(f.dates)}</div>` : ''}
          ${f.placeDetail ? `<div class="place">${esc(f.placeDetail)}</div>` : ''}
        </div>
        ${dk && om ? `<div class="duo">
          <figure><img src="${esc(dk.img)}" alt="${esc(dk.alt)}"><figcaption style="color:#0f6f93">${esc(dk.name)}</figcaption></figure>
          <span class="and">&</span>
          <figure><img src="${esc(om.img)}" alt="${esc(om.alt)}"><figcaption style="color:${esc(om.color)}">${esc(om.name)}</figcaption></figure>
        </div>` : ''}
      </section>

      ${f.message ? `<div class="message"><div class="q">“${esc(f.message)}”</div>${f.welcome ? `<div class="s">${esc(f.welcome)}</div>` : ''}</div>` : ''}

      ${window.homeBanner ? window.homeBanner() : ''}
      ${shortcuts.length ? `<div class="sec-h">⚡ ${esc(lang() === 'en' ? 'Shortcuts' : '바로가기')}</div>
      <div class="grid2">
        ${shortcuts.map((s) => `<button class="shortcut" data-go="${esc(s.go)}"><span class="i">${esc(s.icon)}</span><b>${esc(s.title)}</b><span>${esc(s.desc)}</span></button>`).join('')}
      </div>` : ''}

      ${has(S.mascots) ? `<div class="sec-h">👋 ${esc(S.mascots.map((m) => m.name).join(' & '))}</div>
      ${S.mascots.map((m) => `
        <div class="card mascot-card">
          <img src="${esc(m.img)}" alt="${esc(m.alt)}">
          <div>
            <div class="nm" style="color:${m.id === 'dk' ? '#0f6f93' : esc(m.color)}">${esc(m.name)}</div>
            <div class="kd muted">${esc(m.role)} · ${esc(m.kind)}</div>
            <div class="bubble">${esc(m.line)}</div>
          </div>
        </div>`).join('')}` : ''}

      ${hoursCard}
      ${has(f.footNotes) ? `<p class="foot-note">${f.footNotes.map(esc).join('<br>')}</p>` : ''}`;
  }

  /* ---------------- 행사개요 ---------------- */
  function about(sub) {
    sub = sub || 'intro';
    if (sub === 'food' && !feat('food')) sub = 'intro';
    const f = S.festival;
    let body = '';
    if (sub === 'intro') {
      const rows = kv('행사명', f.name ? `<b>${esc(f.name)}</b>${f.fullName ? ` (${esc(f.fullName)})` : ''}` : '')
        + kv('기간', esc(f.datesKo)) + kv('장소', esc(f.placeDetail)) + kv('운영', esc(f.hours)) + kv('콘셉트', esc(f.concept))
        + kv(yearOf(f), f.yearConcept && f.yearConcept.text ? `${esc(f.yearConcept.text)} ${st(f.yearConcept.status)}` : '');
      body = `
        ${rows ? `<div class="card"><table class="kv">${rows}</table></div>` : ''}
        ${f.message ? `<div class="message"><div class="q">“${esc(f.message)}”</div>${f.value ? `<div class="s">${esc(f.value)}</div>` : ''}</div>` : ''}
        ${has(S.programs) ? `<div class="card">
          <h3>🎪 ${esc(lang() === 'en' ? 'Main programs' : '3대 프로그램')}</h3>
          ${S.programs.map((p) => `<p style="margin-top:6px">${esc(p.icon)} <b style="color:var(--ink)">${esc(p.title)}</b></p>`).join('')}
          <div style="margin-top:12px"><button class="btn ghost" data-go="about:prog">프로그램 자세히 보기 →</button>${has(S.schedule) ? ` <button class="btn ghost" data-go="time">🕒 시간표</button>` : ''}</div>
        </div>` : ''}`;
      if (!rows && !f.message && !has(S.programs)) body = soon();
    } else if (sub === 'prog') {
      body = `
        ${(S.programs || []).map((p) => `
          <div class="card prog">
            <div class="pi">${esc(p.icon)}</div>
            <div><h3>${esc(p.title)}</h3><p>${esc(p.desc)}</p>
              <div class="tags">${(p.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join('')}</div></div>
          </div>`).join('')}
        ${has(S.stageExtras) ? `<div class="sec-h">🎭 ${esc(lang() === 'en' ? 'Main stage extras' : '메인무대 부대 콘텐츠')}</div>
        ${S.stageExtras.map((e) => `
          <div class="card prog">
            <div class="pi">${esc(e.icon)}</div>
            <div><h3>${esc(e.title)} ${st(e.status)}</h3>${e.when ? `<p class="muted" style="margin-bottom:4px">📅 ${esc(e.when)}</p>` : ''}<p>${esc(e.desc)}</p>
              ${e.more ? `<details class="more"><summary>더 보기</summary><p>${esc(e.more)}</p></details>` : ''}${e.form && window.formBtn ? window.formBtn(e.form) : ''}</div>
          </div>`).join('')}` : ''}
        ${S.stageNote ? `<div class="callout blue">${esc(S.stageNote)}</div>` : ''}`;
      if (!has(S.programs) && !has(S.stageExtras)) body = soon();
    } else if (sub === 'food') {
      const T = S.foodTexts || {};
      const ten = has(S.tenFoods) || T.ten, gu = has(S.sevenGu) || T.gu, flea = has(S.fleaNotes) || T.flea;
      body = `
        ${ten ? `<div class="card">
          <h3>${esc((T.ten && T.ten.title) || '')}</h3>${T.ten && T.ten.desc ? `<p>${esc(T.ten.desc)}</p>` : ''}
          ${has(S.tenFoods) ? `<div class="chips" style="margin-top:12px">${S.tenFoods.map((x) => `<span class="food-chip">${esc(x)}</span>`).join('')}</div>` : ''}
        </div>` : ''}
        ${gu ? `<div class="card">
          <h3>${esc((T.gu && T.gu.title) || '')}</h3>${T.gu && T.gu.desc ? `<p>${esc(T.gu.desc)}</p>` : ''}
          ${has(S.sevenGu) ? `<div class="chips" style="margin-top:12px">${S.sevenGu.map((x) => `<span class="gu-chip">${esc(x)}</span>`).join('')}</div>` : ''}
          ${has(S.foodNotes) ? `<ul class="dots">${S.foodNotes.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
        </div>` : ''}
        ${flea ? `<div class="card">
          <h3>${esc((T.flea && T.flea.title) || '')}</h3>${T.flea && T.flea.desc ? `<p>${esc(T.flea.desc)}</p>` : ''}
          ${has(S.fleaNotes) ? `<ul class="dots">${S.fleaNotes.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
        </div>` : ''}
        ${has(S.zones) ? `<button class="btn ghost" data-go="map">🗺 ${esc(lang() === 'en' ? 'See locations on the map' : '지도에서 위치 보기')}</button>` : ''}`;
      if (!ten && !gu && !flea) body = soon();
    }
    return `<div class="page-title">행사개요</div>
      ${seg('about', [['intro', '축제 소개'], ['prog', '프로그램'], ...(feat('food') ? [['food', '먹거리·마켓']] : [])], sub)}
      <div class="fade-in">${body}</div>`;
  }

  /* ---------------- 시간표 ---------------- */
  function time(sub) {
    if (!has(S.schedule)) return `<div class="page-title">시간표</div>${soon()}`;
    const day = S.schedule.find((d) => d.key === sub) || S.schedule[0];
    return `<div class="page-title">시간표</div>
      ${seg('time', S.schedule.map((d) => [d.key, esc(d.label)]), day.key)}
      <div class="card fade-in">
        ${day.open || day.close ? `<p class="muted" style="margin-bottom:10px">운영 ${esc(day.open)} ~ ${esc(day.close)}</p>` : ''}
        ${has(day.rows) ? `<table class="tt">
          <thead><tr><th>시간</th><th>내용</th><th>장소</th></tr></thead>
          <tbody>${day.rows.map((r) => `<tr class="${r.hl ? 'hl' : ''}"><td class="time">${esc(r.time)}</td><td>${esc(r.what)} ${r.status && r.status !== 'ok' ? st(r.status) : ''}</td><td class="where">${esc(r.where)}</td></tr>`).join('')}</tbody>
        </table>` : `<p class="muted">${esc(tx('soon'))}</p>`}
        ${day.note ? `<div class="callout">☔ ${esc(day.note)}</div>` : ''}
      </div>
      ${S.scheduleNote ? `<p class="foot-note">${esc(S.scheduleNote)}</p>` : ''}`;
  }

  /* ---------------- 토론대회 ---------------- */
  function debate(sub) {
    sub = sub || 'intro';
    if (sub === 'vote' && !feat('vote')) sub = 'intro';
    const D = S.debate || {};
    let body = '';
    if (sub === 'intro') {
      body = `
        ${D.intro || has(D.facts) ? `<div class="card">
          ${D.intro && D.intro.title ? `<h3>${esc(D.intro.title)}</h3>` : ''}${D.intro && D.intro.text ? `<p>${esc(D.intro.text)}</p>` : ''}
          ${has(D.facts) ? `<table class="kv" style="margin-top:10px">${D.facts.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('')}</table>` : ''}
        </div>` : ''}
        ${has(D.score) ? `<div class="card">
          <h3>📊 ${esc(D.scoreTitle || '')}</h3>
          <div class="bar" style="margin-top:10px">${D.score.map((s) => `<div style="width:${esc(s.value)}%;background:${esc(s.color)};${s.dark ? 'color:#fff' : ''}">${esc(s.label)} ${esc(s.value)}</div>`).join('')}</div>
          ${D.bonus ? `<p style="margin-top:8px">+ <b>${esc(D.bonus)}</b></p>` : ''}
          ${D.judgeItems || D.judges || D.tie ? `<ul class="dots">
            ${D.judgeItems ? `<li>${esc(D.judgeItems)}</li>` : ''}${D.judges ? `<li>${esc(D.judges)}</li>` : ''}${D.tie ? `<li>${esc(D.tie)}</li>` : ''}
          </ul>` : ''}
        </div>` : ''}`;
      if (!D.intro && !has(D.facts) && !has(D.score)) body = soon();
    } else if (sub === 'bracket') {
      const later = D.laterRounds;
      body = has(D.bracket) ? `
        <div class="legend"><span><i style="background:var(--dk)"></i>${esc(D.sideA || '')}</span><span><i style="background:var(--om)"></i>${esc(D.sideB || '')}</span></div>
        <div class="card">
          <h3>${esc(D.bracketTitle || '')} ${st('plan')}</h3>
          ${D.bracketSub ? `<p class="muted" style="margin-bottom:12px">${esc(D.bracketSub)}</p>` : ''}
          ${D.bracket.map(([a, b]) => `<div class="vsrow"><div class="pl dk">${esc(a)}</div><div class="vs">VS</div><div class="pl om">${esc(b)}</div></div>`).join('')}
        </div>
        ${later && has(later.matches) ? `<div class="card">
          <h3>${esc(later.title)}</h3>
          ${later.matches.map(([a, b, sa, sb]) => `<div class="vsrow"><div class="pl ${esc(sa || 'dk')}">${esc(a)}</div><div class="vs">VS</div><div class="pl ${esc(sb || 'om')}">${esc(b)}</div></div>`).join('')}
          ${later.final ? `<div class="vsrow" style="grid-template-columns:1fr"><div class="pl" style="background:#fff1c2">${esc(later.final)}</div></div>` : ''}
          ${D.bracketNote ? `<div class="callout">${esc(D.bracketNote)}</div>` : ''}
        </div>` : (D.bracketNote ? `<div class="callout">${esc(D.bracketNote)}</div>` : '')}` : soon();
    } else if (sub === 'topic') {
      const ex = has(D.topicExamples) ? D.topicExamples[0] : null;
      body = D.topicForm || ex || has(D.topicRules) || has(D.banned) ? `
        ${D.topicForm || ex ? `<div class="card">
          <h3>${esc(D.topicTitle || '')}</h3>
          ${D.topicForm ? `<p>${esc(D.topicForm)}</p>` : ''}
          ${ex ? `<div class="topic"><div class="w" style="color:#0f6f93">${esc(ex.a)}</div><div class="vs">VS</div><div class="w" style="color:var(--om)">${esc(ex.b)}</div></div>
          <p style="text-align:center;margin-top:8px"><b>${esc(ex.q)}</b></p>
          ${D.topicExampleNote ? `<p class="muted" style="text-align:center">${esc(D.topicExampleNote)}</p>` : ''}` : ''}
        </div>` : ''}
        ${has(D.topicRules) ? `<div class="card">
          <h3>📮 ${esc(D.topicRulesTitle || '')}</h3>
          <ul class="dots">${D.topicRules.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
          ${D.topicSuggestNote ? `<div class="callout red">${esc(D.topicSuggestNote)}</div>` : ''}
        </div>` : ''}
        ${has(D.banned) ? `<div class="card">
          <h3>🚫 ${esc(D.bannedTitle || '')}</h3>
          <ul class="dots banned">${D.banned.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
        </div>` : ''}` : soon();
    } else if (sub === 'vote') {
      body = window.voteView2 ? window.voteView2() : soon();
    }
    return `<div class="page-title">토론 대회</div>
      ${seg('debate', [['intro', '대회 소개'], ['bracket', '대진표'], ['topic', '논제'], ...(feat('vote') ? [['vote', '관객 투표']] : [])], sub)}
      <div class="fade-in">${body}</div>`;
  }

  /* ---------------- 지도 ---------------- */
  function map(sub) {
    if (!has(S.zones)) return `<div class="page-title">축제장 지도</div>${soon()}`;
    const z = S.zones.find((x) => x.id === sub) || S.zones.find((x) => x.id === 'main') || S.zones[0];
    return `<div class="page-title">축제장 지도</div>
      <div class="map-wrap">
        ${S.mapImage ? `<img src="${esc(S.mapImage)}" alt="${esc(S.mapAlt)}">` : ''}
        ${S.zones.map((x) => `<button class="pin ${x.id === z.id ? 'on' : ''}" style="left:${esc(x.x)}%;top:${esc(x.y)}%;--c:${esc(x.color)}" data-seg="map" data-k="${esc(x.id)}" aria-label="${esc(x.name)}">${esc(x.icon)}</button>`).join('')}
      </div>
      <div class="zone-list">${S.zones.map((x) => `<button style="--c:${esc(x.color)}" data-seg="map" data-k="${esc(x.id)}" aria-pressed="${x.id === z.id}">${esc(x.icon)} ${esc(x.name)}</button>`).join('')}</div>
      <div class="card zone-info fade-in" style="--c:${esc(z.color)}">
        <h3><span class="dot"></span>${esc(z.name)}</h3>
        <p>${esc(z.desc)}</p>
      </div>
      ${S.mapNote ? `<p class="foot-note">${esc(S.mapNote)}</p>` : ''}`;
  }

  /* ---------------- 숙박 혜택 (내용은 기획서 결과물로 채워짐) ---------------- */
  function benefit() {
    const Y = S.stay || {}; const items = Y.items || [];
    return `<div class="page-title">숙박 혜택</div>
      <div class="fade-in">${items.length
        ? `${Y.note ? `<div class="callout blue">${esc(Y.note)}</div>` : ''}${items.map((x) => `<div class="card"><h3>${esc(x.title)}</h3><p>${esc(x.desc)}</p></div>`).join('')}`
        : `<div class="card" style="text-align:center"><div style="font-size:38px">🏨</div><h3>${esc(lang() === 'en' ? 'Lodging benefits are coming soon' : '숙박 혜택 안내는 준비 중이에요')}</h3><p class="muted">${esc(lang() === 'en' ? 'We will post them here once they are decided.' : '혜택이 정해지면 여기에서 알려 드려요.')}</p></div>`}</div>`;
  }

  /* ---------------- 라우팅 ---------------- */
  const VIEWS = window.VIEWS = { home, about, time, debate, map, benefit };
  window.H = { S, esc, st, src, seg, store, toast, tx, soon, has, feat, yearOf, go: (t, k) => go(t, k), render: () => render(), setHeader };
  const TABOF = { time: 'about', debate: 'more', benefit: 'more', my: 'more', survey: 'home' };
  const FEATOF = { debate: 'debate', order: 'order', my: 'order', benefit: 'stay' };   // 꺼진 프로그램의 화면은 홈으로
  const nav = [];   // 지나온 화면 기록(뒤로 버튼용)
  function setHeader() {   // 상단 이름·탭 제목을 data에서
    const f = S.festival; const sub = document.querySelector('.brand-sub'); const nm = document.querySelector('.brand-name');
    if (sub) sub.textContent = headerName(f);
    if (nm) nm.textContent = f.name || '';
    document.title = [f.name, headerName(f)].filter(Boolean).join(' · ');
    if (window.syncChat) window.syncChat();
    document.querySelectorAll('.tabbar button').forEach((b) => { const k = FEATOF[b.dataset.go]; b.hidden = !!k && !feat(k); });
  }
  function render() {
    setHeader();
    const bb = document.querySelector('.backbtn');
    if (window.GATE && window.GATE()) { if (bb) bb.hidden = true; return; }
    if (bb) bb.hidden = nav.length === 0;
    let [tab, sub] = (location.hash.slice(1) || 'home').split(':');
    if (FEATOF[tab] && !feat(FEATOF[tab])) { tab = 'home'; sub = ''; }
    const fn = VIEWS[tab] || home;
    $view.innerHTML = fn(sub);
    document.querySelectorAll('.tabbar button').forEach((b) => {
      if (b.dataset.go === (VIEWS[tab] ? (TABOF[tab] || tab) : 'home')) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
  }
  function go(target, keepScroll) {
    const h = '#' + target; const cur = location.hash || '#home';
    if (keepScroll) { if (location.hash !== h) history.replaceState(null, '', h); }   // 같은 화면 안의 탭 전환은 뒤로 기록에 쌓지 않음
    else if (cur !== h) { nav.push(cur); if (nav.length > 30) nav.shift(); history.pushState(null, '', h); }
    render();
    if (!keepScroll) window.scrollTo({ top: 0 });
  }
  function back() {   // 이전 화면으로
    const h = nav.pop(); if (!h) return;
    history.pushState(null, '', h); render(); window.scrollTo({ top: 0 });
  }
  window.addEventListener('popstate', () => { nav.pop(); render(); });

  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-go],[data-seg],[data-act]');
    if (!el) return;
    if (el.dataset.go) return go(el.dataset.go);
    if (el.dataset.seg) return go(`${el.dataset.seg}:${el.dataset.k}`, true);
    if (el.dataset.act === 'back') back();
  });

  render();
})();
