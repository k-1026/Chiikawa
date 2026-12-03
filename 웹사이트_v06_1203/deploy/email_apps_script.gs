/**
 * 대사투! 페스티벌 — 인증번호 메일 발송 (Google Apps Script 웹 앱)
 *
 * 이 파일에는 비밀 값을 적지 않는다. "프로젝트 설정 → 스크립트 속성"에 아래 두 개를 넣는다.
 *   SECRET           서버(Render)의 EMAIL_SCRIPT_SECRET 과 같은 값 (24자 이상)
 *   ALLOWED_DOMAINS  보낼 수 있는 메일 도메인. 쉼표로 구분. 예: korea.kr,daegu.go.kr
 *
 * 받는 주소와 6자리 번호만 받는다. 제목·본문은 여기서 정하므로 비밀 값이 새도 임의의 글은 보낼 수 없다.
 * 받는 주소·인증번호·비밀 값은 로그에 남기지 않는다.
 */
var SENDER_NAME = '대사투! 페스티벌';
var SUBJECT = '대사투! 페스티벌 기관 이메일 인증';
var PER_ADDRESS_SECONDS = 60;

function doPost(e) {
  try {
    var data = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    var props = PropertiesService.getScriptProperties();
    var secret = props.getProperty('SECRET') || '';
    if (secret.length < 24 || !same_(String(data.secret || ''), secret)) return reply_('denied');

    var to = String(data.to || '').trim().toLowerCase();
    var code = String(data.code || '');
    if (!/^[a-z0-9._%+-]{1,64}@[a-z0-9.-]{1,190}\.[a-z]{2,24}$/.test(to)) return reply_('bad_address');
    if (!/^\d{6}$/.test(code)) return reply_('bad_code');

    var domain = to.split('@')[1];
    var allowed = String(props.getProperty('ALLOWED_DOMAINS') || '').toLowerCase().split(',')
      .map(function (d) { return d.trim(); }).filter(function (d) { return d; });
    if (allowed.indexOf(domain) < 0) return reply_('domain_not_allowed');

    var lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      var cache = CacheService.getScriptCache();
      var key = 'sent:' + hash_(to);
      if (cache.get(key)) return reply_('too_soon');
      if (MailApp.getRemainingDailyQuota() < 1) return reply_('daily_quota');
      MailApp.sendEmail({
        to: to,
        subject: SUBJECT,
        body: '[대사투! 페스티벌] 인증번호 ' + code + ' (10분 유효)\n\n본인이 요청하지 않았다면 이 메일은 무시하세요.',
        name: SENDER_NAME
      });
      cache.put(key, '1', PER_ADDRESS_SECONDS);
    } finally {
      lock.releaseLock();
    }
    return reply_('');
  } catch (err) {
    return reply_('failed');
  }
}

function reply_(error) {
  return ContentService.createTextOutput(JSON.stringify(error ? { ok: false, error: error } : { ok: true }))
    .setMimeType(ContentService.MimeType.JSON);
}

function hash_(text) {
  return Utilities.base64Encode(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, text, Utilities.Charset.UTF_8));
}

/* 길이와 내용을 끝까지 비교한다 */
function same_(a, b) {
  var x = hash_(a), y = hash_(b), diff = x.length ^ y.length;
  for (var i = 0; i < x.length && i < y.length; i++) diff |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return diff === 0;
}
