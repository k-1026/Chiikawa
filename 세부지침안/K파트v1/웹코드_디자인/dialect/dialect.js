/* K11 사투리 사전·번역기·능력고사 + 챗봇 팝업(오른쪽 아래 원 버튼). 챗봇은 규칙 기반 모의 — 실제 AI는 K11.md */
(() => {
  const { S, esc, st, src, seg, store, toast, go, render } = window.H;
  const K = window.K;
  const D = window.DICT;
  const { auth } = K;

  // 사전 설명에 섞인 내부 메모(출처·검수 메모, 파트 표시, 경고)는 방문객에게 보이지 않게 다듬는다. 데이터 원본은 그대로 둔다.
  const clean = (x) => String(x == null ? '' : x).replace(/\*\*/g, '')
    .replace(/\s*\([^()]*\s—\s[^()]*\)/g, '')
    .replace(/\s*\([^()]*(블로그|신문|참고|짝이 되는)[^()]*\)/g, '')
    .replace(/\s+—\s.*$/, '').replace(/\([^()]*$/, '').trim();
  const dictCard = (e) => `<div class="dentry"><b>${esc(e.w)}</b> <span class="muted">${esc(clean(e.pos))} · ${esc(clean(e.region))}</span>
    <div>${esc(clean(e.mean))}</div>${e.ex ? `<div class="muted">예) ${esc(clean(e.ex))}</div>` : ''}${clean(e.ctx) ? `<div class="muted">${esc(clean(e.ctx))}</div>` : ''}</div>`;
  function dialectView(sub) {
    sub = sub || 'dict'; if (sub === 'bot' || (sub === 'quiz' && !window.H.feat('quiz'))) sub = 'dict';   // 챗봇은 탭이 아니라 오른쪽 아래 원 버튼 팝업으로 옮김
    let body = '';
    if (sub === 'dict') {
      body = `<input type="search" id="dq" placeholder="사투리·표준어 검색 (예: 부추, 억수로)"><div class="dwrap" id="dlist" style="margin-top:10px">${D.map(dictCard).join('')}</div>
        <p class="foot-note">사투리 사전 ${D.length}개 (대구·경북 기준). 뜻은 확인이 끝난 값만 보여요.</p>`;
    } else if (sub === 'trans') {
      body = `<div class="card"><b>표준어 ↔ 사투리 번역기</b><p class="muted">사전에 있는 단어만 바꿔요. 표기는 “표준어(사투리)” 순서예요.</p>
        <textarea id="tin" rows="3" placeholder="예: 부추전이 모두 흔하다"></textarea>
        <div class="row" style="gap:8px;margin-top:8px"><button class="btn pri" data-act="tr" data-d="s2d">표준어 → 사투리</button><button class="btn ghost" data-act="tr" data-d="d2s">사투리 → 표준어</button></div>
        <div class="outbox" id="tout">결과가 여기에 나와요.</div></div>`;
    } else if (sub === 'quiz') {
      body = quizView();
    } else {
      body = '';
    }
    return `<div class="page-title">사투리</div>${seg('dialect', [['dict', '사전'], ['trans', '번역기'], ...(window.H.feat('quiz') ? [['quiz', '능력고사']] : [])], sub)}<div class="fade-in">${body}</div>`;
  }
  /* 온라인 사투리 능력고사: 10문항 4지선다(하 5·중 4·상 1), 문항은 data/quiz.js 에서 무작위. 계정·스탬프와 무관하고 점수는 저장하지 않아요 */
  let QZ = null;
  const MIX = [['하', 5], ['중', 4], ['상', 1]];   // 한 번에 내는 난이도별 문제 수 (쉬운 것부터)
  const pickQuiz = () => {
    const shuffle = (a) => a.map((x) => [Math.random(), x]).sort((p, q) => p[0] - q[0]).map((p) => p[1]);
    return MIX.flatMap(([lv, n]) => shuffle((window.QUIZ || []).filter((q) => q.lv === lv)).slice(0, n));
  };
  const quizView = () => {
    const QS = window.QUIZ;
    if (!QZ) return `<div class="card" style="text-align:center"><div style="font-size:42px">📝</div><h3>대구 사투리 능력고사</h3>
      <p>사투리 뜻을 맞히는 <b>10문제</b>예요. 몰라도 괜찮아요. 틀려도 해설이 알려 줘요!</p>
      <button class="btn pri" data-act="quiz-start">시작하기</button></div>`;
    if (QZ.i >= QZ.qs.length) {
      const n = QZ.score, msg = n >= 9 ? '대구 토박이급이에요! 🐱' : n >= 6 ? '꽤 잘 알아요! 외지몽도 놀랄 실력 🐶' : '괜찮아요, 오늘 하나 배웠으면 된 거예요 🌱';
      return `<div class="card" style="text-align:center"><div style="font-size:38px">🎉</div><h3>${n} / ${QZ.qs.length}</h3><p>${msg}</p>
        <div class="row" style="gap:8px;justify-content:center"><button class="btn pri" data-act="quiz-start">다시 풀기</button><button class="btn ghost" data-seg="dialect" data-k="dict">사전 보러 가기</button></div></div>`;
    }
    const q = QZ.qs[QZ.i], done = QZ.pick !== null;
    return `<div class="card"><span class="badge">${QZ.i + 1} / ${QZ.qs.length}</span>${q.lv ? ` <span class="badge">난이도 ${esc(q.lv)}</span>` : ''} <b style="display:block;margin-top:8px">${esc(q.q)}</b>
      <div class="opts">${q.o.map((o, k) => `<button class="btn ghost" style="text-align:left;${done && k === q.a ? 'border-color:#16a34a;background:#e3f7ea;' : ''}${done && k === QZ.pick && k !== q.a ? 'border-color:var(--red);background:#fdeaea;' : ''}" data-act="quiz-pick" data-k="${k}" ${done ? 'disabled' : ''}>${'①②③④'[k]} ${esc(o)}</button>`).join('')}</div>
      ${done ? `<div class="callout ${QZ.pick === q.a ? 'blue' : 'red'}">${QZ.pick === q.a ? '정답! ' : '아쉬워요. 정답은 ' + '①②③④'[q.a] + '번. '}${esc(q.why)}</div>
        <button class="btn pri" data-act="quiz-next" style="width:100%;margin-top:8px">${QZ.i + 1 === QZ.qs.length ? '결과 보기' : '다음 문제'}</button>` : ''}</div>`;
  };
  const translate = (text, dir) => {
    const pairs = D.filter((e) => e.std && e.std.length <= 7 && !/[~]/.test(e.std)).map((e) => dir === 's2d' ? [e.std, e.dia] : [e.dia, e.std]).sort((a, b) => b[0].length - a[0].length);
    let out = text, hit = 0;
    pairs.forEach(([from, to]) => { if (out.includes(from)) { out = out.split(from).join(`\u0001${from}\u0002${to}\u0003`); hit++; } });
    out = out.replace(/\u0001([^\u0002]*)\u0002([^\u0003]*)\u0003/g, dir === 's2d' ? '$1($2)' : '$2($1)');
    return hit ? out : '바꿀 단어를 찾지 못했어요. 사전에 있는 단어로 써 보세요.';
  };
  const D_hit = (s) => D.find((e) => s.includes(e.w) || (e.std.length > 1 && s.includes(e.std.replace(/\s/g, ''))));
  const bot = (q) => {
    const s = q.replace(/\s/g, ''); const f = S.festival; const { feat, has, tx } = window.H;
    const sched = S.schedule || []; const D = S.debate || {};
    const hit = D_hit(s);
    // 1) 담당자가 data에 더한 답변을 먼저 확인
    for (const c of (S.chatAnswers || [])) {
      if (c && c.answer && (c.keywords || []).some((k) => k && s.includes(String(k).replace(/\s/g, '')))) return c.answer;
    }
    // 2) 축제 정보(data)로 만든 기본 답변 — 날짜·장소·시간은 코드에 적지 않고 data 값에서 가져옴
    if (/개장|시간|몇시|폐막|운영/.test(s) && f.hours) return `운영 시간: ${f.hours}`;
    if (/토론|결승|투표/.test(s) && feat('debate')) {
      const fact = (D.facts || []).find(([k]) => /일정/.test(k));
      const row = sched.flatMap((d) => (d.rows || []).filter((r) => /토론/.test(r.what)).map((r) => `${d.label} ${r.time} ${r.what}`))[0];
      const ans = (fact && `${fact[1]}`) || row || D.dayNote;
      if (ans) return `토론 대회: ${ans}${feat('vote') ? ' 투표는 로그인 후 경기마다 1표예요.' : ''}`;
    }
    if (/일정|날짜|언제|며칠|기간/.test(s) && (f.datesKo || f.dates)) return `${f.datesKo || f.dates}${has(sched) ? '\n' + sched.map((d) => `${d.label} ${d.open}~${d.close}`).join('\n') : ''}`;
    if (/주문|결제|대기|웨이팅/.test(s) && feat('order')) return tx('chatOrder');
    if (/스탬프|쿠폰/.test(s)) { const z = (S.zones || []).find((x) => x.id === 'ops'); if (z && z.desc) return `${z.name}: ${z.desc}`; }
    if (/숙박|호텔|대구로페이/.test(s) && feat('stay')) { const Y = S.stay || {}; return has(Y.items) ? Y.items.map((x) => `${x.title}: ${x.desc}`).join('\n') : (Y.note || '숙박 혜택 안내는 준비 중이에요.'); }
    if (/위치|어디|지도|화장실|출입/.test(s) && (f.placeDetail || f.place)) { const g = (S.zones || []).find((x) => x.id === 'gate'); return `${f.placeDetail || f.place}${g && g.desc ? '\n' + g.name + ': ' + g.desc : ''}`; }
    if (hit) return `“${hit.w}” = ${clean(hit.mean)}${hit.ex ? `\n예) ${clean(hit.ex)}` : ''}`;
    return tx('chatFallback');
  };
  Object.assign(window.VIEWS, { dialect: dialectView });

  document.addEventListener('input', (e) => {
    if (e.target.id !== 'dq') return;
    const v = e.target.value.trim().replace(/\s/g, '');
    document.getElementById('dlist').innerHTML = D.filter((x) => !v || x.w.includes(v) || x.std.replace(/\s/g, '').includes(v) || x.mean.replace(/\s/g, '').includes(v)).map(dictCard).join('') || '<div class="card">검색 결과가 없어요.</div>';
  });
  /* ---------- 챗봇 팝업: 모든 화면(입구 제외) 오른쪽 아래 작은 원 버튼 → 누르면 팝업 대화 ---------- */
  const T = (ko, en) => K.t(ko, en);
  const fab = document.createElement('button');
  fab.id = 'chatfab'; fab.setAttribute('data-act', 'chat-open'); fab.textContent = '💬';
  const pop = document.createElement('div');
  pop.id = 'chatpop'; pop.hidden = true; pop.setAttribute('role', 'dialog');
  document.body.append(fab, pop);
  const chatOn = () => window.H.feat('chatbot');
  window.syncChat = () => { if (!chatOn()) pop.hidden = true; fab.hidden = !chatOn() || !pop.hidden; };   // features.chatbot가 false면 원 버튼·팝업을 숨김(화면을 그릴 때마다 확인)
  window.syncChat();
  const greet = () => T('안녕! 대키미예요 🐱 일정·위치·주문·사투리 뜻 등 행사 정보를 물어보세요.', 'Hi! I am Daekimi 🐱 Ask me about the festival (schedule, places, ordering, dialect). Answers are in Korean for now.');
  const drawChat = () => {
    const log = (store.get('chat', null) || [{ b: greet() }]);
    fab.setAttribute('aria-label', T('챗봇 열기', 'Open chatbot')); pop.setAttribute('aria-label', T('AI 챗봇', 'AI chatbot'));
    pop.innerHTML = `<div class="chathead"><b>${T('AI 챗봇', 'AI chatbot')}</b><button data-act="chat-close" aria-label="${T('닫기', 'Close')}">✕</button></div>
      <div class="chat" id="chat">${log.map((m) => m.u ? `<div class="u">${esc(m.u)}</div>` : `<div class="b">${esc(m.b)}</div>`).join('')}</div>
      <div class="chips">${['개장 시간', ...(window.H.feat('debate') ? ['토론 언제 해요?'] : []), ...(window.H.feat('order') ? ['주문 어떻게 해요?'] : []), ...(window.H.feat('stay') ? ['숙박 혜택'] : []), '억수로 뜻'].map((x) => `<button class="food-chip" data-act="ask" data-q="${x}">${x}</button>`).join('')}</div>
      <div class="chatrow"><input class="txt" id="cin" placeholder="${T('질문을 입력하세요', 'Type your question')}"><button class="btn pri" data-act="ask-send">${T('보내기', 'Send')}</button></div>`;
    const c = document.getElementById('chat'); if (c) c.scrollTop = c.scrollHeight;
  };
  const openChat = () => { drawChat(); pop.hidden = false; fab.hidden = true; const i = document.getElementById('cin'); if (i) i.focus(); };
  const closeChat = () => { pop.hidden = true; window.syncChat(); };
  const say = (q) => {
    const log = (store.get('chat', null) || [{ b: greet() }]);
    log.push({ u: q }, { b: bot(q) }); store.set('chat', log); drawChat();
    const i = document.getElementById('cin'); if (i) i.focus();
  };
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-act]'); if (!el) return; const a = el.dataset.act;
    if (a === 'quiz-start') {
      QZ = { qs: pickQuiz(), i: 0, score: 0, pick: null }; render();
    } else if (a === 'quiz-pick') {
      QZ.pick = Number(el.dataset.k); if (QZ.pick === QZ.qs[QZ.i].a) QZ.score++; render();
    } else if (a === 'quiz-next') {
      QZ.i++; QZ.pick = null; render();
    } else if (a === 'tr') {
      const t = document.getElementById('tin').value.trim(); if (!t) return toast('문장을 입력해 주세요');
      document.getElementById('tout').textContent = translate(t, el.dataset.d);
    } else if (a === 'chat-open') openChat();
    else if (a === 'chat-close') closeChat();
    else if (a === 'ask') say(el.dataset.q);
    else if (a === 'ask-send') { const i = document.getElementById('cin'); if (i.value.trim()) say(i.value.trim()); }
    else if (a === 'lang') setTimeout(() => { fab.setAttribute('aria-label', T('챗봇 열기', 'Open chatbot')); if (!pop.hidden) drawChat(); }, 0);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.target.id === 'cin') document.querySelector('[data-act="ask-send"]').click();
    if (e.key === 'Escape' && !pop.hidden) closeChat();
  });
})();
