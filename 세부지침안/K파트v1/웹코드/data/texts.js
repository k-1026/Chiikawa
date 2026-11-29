/* 안내 문구 모음 — 화면에서 공통으로 쓰는 안내문은 여기 한곳에서 관리한다(한국어 ko / 영어 en).
   내용이 비었을 때 보이는 "준비 중이에요", 상태 표시, 챗봇이 모를 때 문구 등. 연도별 내용(data.js)과는 따로 둔다. */
window.TEXTS = {
  soon:       { ko: '준비 중이에요', en: 'Coming soon' },
  soonDetail: { ko: '내용이 정해지면 여기에서 알려 드려요.', en: 'We will post it here once it is decided.' },
  statusPlan: { ko: '예정', en: 'Planned' },
  statusTbd:  { ko: '추후 공개', en: 'To be announced' },
  chatFallback: {
    ko: '잘 모르겠어요 🙏 행사 정보만 답할 수 있어요. 운영·안전 부스에서 안내받을 수 있어요.',
    en: 'Sorry, I do not know that 🙏 I can only answer festival questions. Please ask at the Operations & Safety booth.',
  },
  chatOrder: {
    ko: '10미·7구 부스는 주문 탭에서 카카오페이로 결제하고 대기번호를 받아요. 현장 키오스크로 주문·결제해도 같은 줄이에요. 카카오 계정이 없거나 로그인하지 않았다면 현장 키오스크를 이용해 주세요.',
    en: 'Order at the Order tab and pay with KakaoPay to get a queue number. Kiosk orders on site join the same queue. If you have no Kakao account, please use the on-site kiosk.',
  },
  formSoon:   { ko: '신청 링크 준비 중이에요', en: 'The application link is coming soon' },
  noBooth:    { ko: '부스를 찾을 수 없어요.', en: 'Booth not found.' },
};
