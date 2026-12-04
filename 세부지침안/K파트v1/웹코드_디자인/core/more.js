/* 신청 링크(구글 폼)·토론 투표·더보기 */
(() => {
  const { S, esc, st, src, seg, store, toast, go, render } = window.H;
  const K = window.K;
  const { auth } = K;

  const { tx, has, feat } = window.H;
  window.formBtn = (k) => {
    const F = (S.forms || {})[k]; if (!F || !feat('forms')) return '';
    return `<div class="callout blue" style="margin-top:10px"><b>${esc(F.label)}</b>${F.period ? `<br><span class="muted">${esc(F.period)}</span>` : ''}
      ${has(F.notes) ? `<ul class="dots">${F.notes.map((n) => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
      ${F.url ? `<a class="btn pri" href="${esc(F.url)}" target="_blank" rel="noopener">${esc(K.t('구글 폼으로 이동', 'Open the form'))}</a>` : `<span class="badge">${esc(tx('formSoon'))}</span>`}</div>`;
  };
  window.voteView2 = () => {
    const a = auth(); const votes = (store.get('votes', {}) || {}); const D = S.debate || {};
    if (a.provider === 'guest') return `<div class="card"><b>투표는 로그인 후에 할 수 있어요</b><p class="muted">카카오 또는 구글 계정으로 로그인하면 경기마다 1표예요.</p><button class="btn-kakao" data-act="relogin">로그인하러 가기</button></div>`;
    if (!has(D.bracket)) return window.H.soon();
    return `<div class="card"><b>${esc(a.name)}</b>님 (${a.provider === 'kakao' ? '카카오' : '구글'} 계정) <span class="st st-plan">모의</span>
      ${D.voteNote ? `<p class="muted" style="margin-top:6px">${esc(D.voteNote)}</p>` : ''}</div>
      ${D.bracket.map(([x, y], i) => { const v = votes[i];
        const seed = (D.demoVotes && D.demoVotes[i]) || [0, 0];
        const [p, q] = seed.map((n, j) => n + (v === j ? 1 : 0)); const pa = p + q ? Math.round(p / (p + q) * 100) : 50;
        return `<div class="vote-match"><div class="lbl">${esc(D.roundLabel || '')} ${i + 1}경기</div><div class="vote-opts">
          <button class="dk" data-act="vote2" data-m="${i}" data-c="0" aria-pressed="${v === 0}" ${v !== undefined ? 'disabled' : ''}>${esc(x)}</button>
          <button class="om" data-act="vote2" data-m="${i}" data-c="1" aria-pressed="${v === 1}" ${v !== undefined ? 'disabled' : ''}>${esc(y)}</button></div>
          ${v !== undefined ? `<div class="res"><div class="bar"><div style="width:${pa}%;background:var(--dk)">${pa}%</div><div style="width:${100 - pa}%;background:#7fd3a0">${100 - pa}%</div></div></div>` : ''}</div>`; }).join('')}
      `;
  };
  const moreView = () => { const a = auth(); return `<div class="page-title">더보기</div>
    <div class="grid2">
      ${feat('debate') ? '<button class="shortcut" data-go="debate"><span class="i">🎤</span><b>토론 대회·투표</b><span>대진표·논제·관객 투표</span></button>' : ''}
      ${feat('stay') ? '<button class="shortcut" data-go="benefit"><span class="i">🏨</span><b>숙박 혜택</b><span>숙박 관련 혜택</span></button>' : ''}
      ${feat('order') ? '<button class="shortcut" data-go="order:my"><span class="i">🧾</span><b>내 주문·대기</b><span>대기번호 확인</span></button>' : ''}
      ${has(S.schedule) ? `<button class="shortcut" data-go="time"><span class="i">🕒</span><b>시간표</b><span>${esc(S.schedule.map((d) => d.label).join(' · '))}</span></button>` : ''}
    </div>
    <div class="card"><b>${esc(a.name)}</b> · ${a.provider === 'kakao' ? '카카오 계정' : a.provider === 'google' ? '구글 계정' : '로그인 안 함(둘러보기)'}
      ${window.K.lang() === 'en' ? '<p class="muted">Login, survey and menu names are in English. Other pages are still in Korean (translation in progress).</p>' : '<p class="muted">English: login, survey and menu names first; other pages are in progress.</p>'}
      <p class="muted">문의 번호: 준비 중이에요. 정해지면 여기에 표시돼요.</p>
      <button class="btn ghost" data-act="logout2">로그아웃 (모의 데이터 초기화)</button></div>`; };

  Object.assign(window.VIEWS, { more: moreView });

  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-act]'); if (!el) return;
    if (el.dataset.act === 'vote2') {
      const votes = (store.get('votes', {}) || {}); if (votes[el.dataset.m] !== undefined) return;
      votes[el.dataset.m] = Number(el.dataset.c); store.set('votes', votes); render(); toast('투표했어요!');
    }
  });
  render();
})();

/* 단어·문장 끊김 방지: 가운뎃점(·)·괄호·따옴표 앞뒤에서 줄이 바뀌지 않게 붙임표(U+2060)를 넣는다. 보이지 않는 글자다. */
(function () {
  var J = '⁠';
  function fix(t) {
    return t.replace(/⁠/g, '')
      .replace(/(\S)([·()\[\]“”‘’])/g, '$1' + J + '$2')
      .replace(/([A-Za-z0-9])-(?=[A-Za-z0-9])/g, '$1\u2011')
      .replace(/([·(\[“‘])(?=\S)/g, '$1' + J);
  }
  function scan(root) {
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n, list = [];
    while ((n = w.nextNode())) {
      var p = n.parentNode;
      if (!p || /^(SCRIPT|STYLE|TEXTAREA)$/.test(p.nodeName)) continue;
      if (/[·()\[\]“”‘’]|[A-Za-z0-9]-[A-Za-z0-9]/.test(n.nodeValue)) list.push(n);
    }
    list.forEach(function (x) { var v = fix(x.nodeValue); if (v !== x.nodeValue) x.nodeValue = v; });
  }
  var busy = false;
  function run() {
    if (busy) return; busy = true;
    setTimeout(function () {
      scan(document.getElementById('app')); scan(document.getElementById('chatpop')); scan(document.getElementById('toast'));
      busy = false;
    }, 0);
  }
  new MutationObserver(run).observe(document.body, { childList: true, subtree: true, characterData: true });
  run();
})();
