/* 공용 도구: 기능 파일들이 함께 쓰는 K 네임스페이스. 기능 코드이므로 에이전트가 고치지 않는다 */
(() => {
  const { store } = window.H;
  const B = window.BOOTHS;
  window.K = {
    $view: document.getElementById('view'),
    $app: document.getElementById('app'),
    won: (n) => n.toLocaleString('ko-KR') + '원',
    auth: () => store.get('auth', null),
    boothOf: (id) => B.find((b) => b.id === id),
  };
  // 언어: 'ko' | 'en'. t(한국어, 영어)는 영어 선택 시 영어를 돌려주고, 영어가 없으면 한국어를 돌려준다
  window.K.lang = () => store.get('lang', 'ko') || 'ko';
  window.K.t = (ko, en) => (window.K.lang() === 'en' && en != null ? en : ko);
})();
