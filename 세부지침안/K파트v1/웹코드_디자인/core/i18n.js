/* 영어 전체 전환: 영문 버튼을 누르면 화면의 한국어 글자를 data/en.js 의 영어 문장으로 바꿔 보여 준다.
   - 화면 코드는 그대로 두고, 화면에 나온 글자(와 placeholder·aria-label·alt·title)만 바꾼다.
   - 한국어로 돌아가면 원래 글자로 되돌린다. 사투리 낱말(예: 단디)은 사투리 그대로 둔다(영어 표에 없으면 그대로).
   - 표에 없는 글자는 한국어로 남고, 콘솔 경고 대신 window.EN_MISSING 에 모아 둔다(번역 누락 점검용). */
(function () {
  var HAN = /[ㄱ-ㆎ가-힣]/;
  var STRIP = /[⁠‑]/g;
  var EN = window.EN || {}, RE = window.EN_RE || [];
  var missing = window.EN_MISSING = {};
  var isEn = function () { try { return (JSON.parse(localStorage.getItem('dst:lang')) || 'ko') === 'en'; } catch (e) { return false; } };
  var norm = function (s) { return s.replace(STRIP, '').replace(/\s+/g, ' ').trim(); };

  function lookup(key) {
    if (EN[key] != null) return EN[key];
    for (var i = 0; i < RE.length; i++) { var m = key.match(RE[i][0]); if (m) { var r = typeof RE[i][1] === 'function' ? RE[i][1].apply(null, m) : key.replace(RE[i][0], RE[i][1]); if (r != null) return r; } }
    // 구분 기호(·, —, /, 쉼표)로 이어진 글은 조각별로 바꿔 본다
    var parts = key.split(/(\s·\s|\s—\s|\s\/\s)/);
    if (parts.length > 1) {
      var out = parts.map(function (p, i) { if (i % 2) return p; var t = lookup(p); return t == null && HAN.test(p) ? null : (t == null ? p : t); });
      if (out.indexOf(null) < 0) return out.join('');
    }
    return null;
  }
  function tr(text) {   // 한국어 글자 -> 영어 (없으면 null)
    if (/\n/.test(text.trim())) {   // 줄이 여러 개인 글(챗봇 답변 등)은 줄마다 바꿔 본다
      var ls = text.split('\n'), ok = true;
      var outl = ls.map(function (l) { if (!norm(l) || !HAN.test(l)) return l; var t = trLine(l); if (t == null) ok = false; return t; });
      if (ok) return outl.join('\n');
    }
    return trLine(text);
  }
  function trLine(text) {
    var key = norm(text); if (!key || !HAN.test(key)) return null;
    var en = lookup(key);
    if (en == null) { missing[key] = 1; return null; }
    var lead = (text.match(/^\s*/) || [''])[0], tail = (text.match(/\s*$/) || [''])[0];
    return lead + en + tail;
  }

  window.EN_T = function (k) { var v = lookup(norm(k)); return v == null ? k : v; };   // 규칙에서 안쪽 글자를 바꿀 때 쓴다

  var orig = new WeakMap();   // 글자 마디 -> {ko, en}
  var ATTRS = ['placeholder', 'aria-label', 'alt', 'title'];
  var origAttr = new WeakMap();

  function doNode(n) {
    var v = n.nodeValue;
    var o = orig.get(n);
    if (o && (v === o.en || norm(v) === norm(o.en))) return;   // 이미 영어로 바꾼 글자
    if (!HAN.test(v)) return;
    var en = tr(v);
    if (en != null && en !== v) { orig.set(n, { ko: v, en: en }); n.nodeValue = en; }
  }
  function doAttrs(el) {
    ATTRS.forEach(function (a) {
      var v = el.getAttribute(a); if (!v || !HAN.test(v)) return;
      var o = origAttr.get(el) || {}; if (o[a] && o[a].en === v) return;
      var en = tr(v); if (en != null) { o[a] = { ko: v, en: en }; origAttr.set(el, o); el.setAttribute(a, en); }
    });
  }
  function walk(root) {
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n;
    while ((n = w.nextNode())) { var p = n.parentNode; if (p && /^(SCRIPT|STYLE|TEXTAREA)$/.test(p.nodeName)) continue; doNode(n); }
    root.querySelectorAll && root.querySelectorAll('[placeholder],[aria-label],[alt],[title]').forEach(doAttrs);
    root.nodeType === 1 && doAttrs(root);
  }
  function revert(root) {   // 한국어로 되돌림
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n;
    while ((n = w.nextNode())) { var o = orig.get(n); if (o && n.nodeValue === o.en) { n.nodeValue = o.ko; } orig.delete(n); }
    root.querySelectorAll('[placeholder],[aria-label],[alt],[title]').forEach(function (el) {
      var o = origAttr.get(el); if (!o) return;
      Object.keys(o).forEach(function (a) { if (el.getAttribute(a) === o[a].en) el.setAttribute(a, o[a].ko); }); origAttr.delete(el);
    });
  }
  var busy = false;
  function run() {
    if (busy) return; busy = true;
    setTimeout(function () {
      busy = false;
      ['app', 'chatpop', 'toast'].forEach(function (id) { var r = document.getElementById(id); if (r) { if (isEn()) walk(r); else revert(r); } });
      if (isEn() && document.title) { var t = tr(document.title); if (t != null) document.title = t; }
    }, 0);
  }
  window.EN_APPLY = run;
  new MutationObserver(run).observe(document.body, { childList: true, subtree: true, characterData: true });
  document.addEventListener('click', function (e) { if (e.target.closest('[data-act=lang]')) { setTimeout(run, 30); setTimeout(run, 200); } });
  run();
})();
