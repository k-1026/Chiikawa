/* 휴대폰 접속 막기: 공공기관·축제 기획 업체의 업무용 서비스라 휴대폰에서는 안내 화면만 보여 준다.
   태블릿과 컴퓨터는 그대로 쓴다(컴퓨터에서 창을 좁게 써도 막지 않는다). 화면 폭이 아니라 기기 종류로 가린다.
   브라우저가 알려 주는 값(userAgentData.mobile)이 있으면 그것을, 없으면 사용자 에이전트 글자를 본다. */
function isPhone(nav=navigator){const d=nav&&nav.userAgentData;if(d&&typeof d.mobile==='boolean')return d.mobile;
 return /iPhone|iPod|Windows Phone|Android.+Mobile|Mobile.+Firefox|Opera Mini/i.test(String(nav&&nav.userAgent||''))}
function phoneScreen(){$('#sidebar').hidden=true;$('#lnb').hidden=true;$('#layout').classList.add('public');$('#session-info').replaceChildren();
 const main=$('#main');main.setAttribute('aria-busy','false');
 main.replaceChildren(el('section',{class:'card phone-block'},el('h1',{},'컴퓨터에서 접속해 주세요'),
  p('대사투! 페스티벌은 공공기관과 축제 기획 업체가 쓰는 업무용 서비스라 휴대폰에서는 쓸 수 없어요.'),
  p('PC·노트북이나 태블릿에서 아래 주소로 접속해 주세요.','hint'),el('p',{class:'phone-address'},location.origin)))}
