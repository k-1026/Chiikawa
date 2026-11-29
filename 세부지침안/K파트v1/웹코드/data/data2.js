/* K07 추가 데이터 — 부스·메뉴·설문·챗봇. 가격·업소는 전부 "예시"(미확정). 연도별로 이 파일을 갱신 */
(() => {
  const S = window.SITE;
  S.meta = { basis: 'K파트v1 (K00~K07) · P V14 · A파트v6 · H파트 · J-1', updated: '2026-11-25 로컬 시험판' };
  S.shortcuts = [
    { icon: '🍢', title: '주문하기', desc: '10미·7구 부스 온라인 주문', go: 'order' },
    { icon: '📖', title: '사투리 사전', desc: '사전·번역기·AI 챗봇', go: 'dialect' },
    { icon: '🎤', title: '토론 대회·투표', desc: '일요일 본선·결승, 관객 투표', go: 'debate' },
    { icon: '🕒', title: '시간표', desc: '금·토·일 일정', go: 'time:sun' },
    { icon: '🗺', title: '지도', desc: '구역·부스 위치', go: 'map' },
    { icon: '🏨', title: '숙박 혜택', desc: '숙박 관련 혜택 안내', go: 'benefit' },
  ];
  // [메뉴명(표준어+사투리 병기), 가격]
  const ten = [
    ['따로국밥(육개장)', [['따로국밥', 9000], ['선지 추가', 2000]]],
    ['찜갈비', [['찜갈비 小', 18000], ['찜갈비 中', 28000]]],
    ['막창', [['막창 1인분', 12000], ['막창 모둠', 22000]]],
    ['무침회', [['무침회', 13000], ['국수 사리', 2000]]],
    ['납작만두', [['납작만두 1인', 6000], ['납작만두 + 당면', 8000]]],
    ['누른국수', [['누른국수', 7000], ['누른국수 + 만두', 10000]]],
    ['야끼우동', [['야끼우동', 8000]]],
    ['뭉티기', [['뭉티기(뭉텅 썬 생고기)', 15000], ['뭉티기 모둠', 25000]]],
    ['복어불고기', [['복어불고기', 16000]]],
    ['논메기매운탕', [['논메기매운탕 小', 20000], ['공기밥', 1000]]],
  ];
  const gu = [
    ['중구', [['부추전(정구지 지지미)', 9000], ['막걸리 한 잔', 3000]]],
    ['동구', [['동구 한상 도시락', 11000]]],
    ['서구', [['서구 비빔국수', 7000], ['수제비(수지비)', 7000]]],
    ['남구', [['남구 닭똥집', 11000]]],
    ['북구', [['북구 분식 세트', 8000]]],
    ['수성구', [['수성구 디저트 세트', 9000]]],
    ['달서구', [['달서구 두부(조피) 요리', 10000], ['달서구 멸치(미리치) 국수', 7000]]],
  ];
  let k = 0;
  const mk = (kind, pre, arr, zone) => arr.map(([n, menus], i) => ({
    id: pre + (i + 1), kind, zone,
    name: kind === 'ten' ? n + ' 부스' : n + ' 맛집 (후보)',
    base: [2, 5, 0, 3, 1, 4, 2][(k++) % 7],       // 현재 대기 팀 수(예시)
    menus: menus.map(([m, p], j) => ({ id: pre + (i + 1) + 'm' + j, name: m, price: p, soldout: false })),
  }));
  window.BOOTHS = [...mk('ten', 't', ten, 'ten'), ...mk('gu7', 'g', gu, 'gu7')];
  window.BOOTHS.find((b) => b.id === 't3').menus[1].soldout = true; // 품절 표시 예시

  // I-4 ① 사전 설문 필수 8항목 (문장·보기는 I-4·F-7·J·K 확정 전 임시)
  window.SURVEY = [
    { id: 'sido', n: 1, q: '어느 지역에서 오세요? (시·도)', type: 'select', opts: ['대구', '경북', '서울', '경기', '인천', '부산', '울산', '경남', '대전', '세종', '충북', '충남', '광주', '전북', '전남', '강원', '제주', '해외'] },
    { id: 'age', n: 2, q: '연령대는요?', type: 'radio', opts: ['10대 미만', '10대', '20대', '30대', '40대', '50대', '60대 이상'] },
    { id: 'with', n: 3, q: '누구와 함께 오세요?', type: 'radio', opts: ['혼자', '친구', '연인', '가족'],
      sub: { when: '가족', id: 'kid', q: '자녀 나이대는요?', opts: ['영유아(0~6세)', '초등(7~12세)', '중·고등(13~18세)', '성인 자녀', '자녀 없음'] } },
    { id: 'route', n: 4, q: '축제를 어떻게 알게 되셨어요?', type: 'radio', opts: ['인스타그램', '유튜브', '지인 추천', '포스터·현수막', '검색', '기타'], note: '보기는 F-7 홍보 채널 목록으로 교체 예정' },
    { id: 'days', n: 5, q: '방문 예정일을 모두 골라 주세요', type: 'check', opts: ['금 8/20', '토 8/21', '일 8/22'] },
    { id: 'stay', n: 6, q: '숙박 계획이 있나요?', type: 'radio', opts: ['당일', '1박', '2박 이상'],
      sub: { when: ['1박', '2박 이상'], id: 'stayArea', q: '숙박 예정 지역은요?', opts: ['대구 중구', '대구 동구', '대구 서구', '대구 남구', '대구 북구', '대구 수성구', '대구 달서구', '대구 달성군', '대구 밖', '아직 미정'] } },
    { id: 'dia', n: 7, q: '“대구 사투리는 친근하게 느껴진다.” (1 전혀 아니다 ~ 5 매우 그렇다)', type: 'likert', opts: ['1', '2', '3', '4', '5'], note: '사후 설문과 같은 문장 — J·K와 확정 전 임시' },
    { id: 'contact', n: 8, q: '축제 뒤 짧은 설문(사후 설문)을 보내 드려도 될까요? (선택)', type: 'radio', opts: ['동의 - 이메일', '동의하지 않아요'] },
  ];
  // 설문 영어 번역(값은 한국어 원문으로 저장하고 화면 글자만 바꿈)
  window.SURVEY_EN = {
    sido: { q: 'Where are you coming from? (province/city)', opts: ['Daegu', 'North Gyeongsang', 'Seoul', 'Gyeonggi', 'Incheon', 'Busan', 'Ulsan', 'South Gyeongsang', 'Daejeon', 'Sejong', 'North Chungcheong', 'South Chungcheong', 'Gwangju', 'North Jeolla', 'South Jeolla', 'Gangwon', 'Jeju', 'Overseas'] },
    age: { q: 'What is your age group?', opts: ['Under 10', '10s', '20s', '30s', '40s', '50s', '60s or older'] },
    with: { q: 'Who are you coming with?', opts: ['Alone', 'Friends', 'Partner', 'Family'] },
    kid: { q: 'How old are your children?', opts: ['Infant (0-6)', 'Elementary (7-12)', 'Middle/High school (13-18)', 'Adult child', 'No children'] },
    route: { q: 'How did you hear about the festival?', opts: ['Instagram', 'YouTube', 'Word of mouth', 'Poster/Banner', 'Search', 'Other'] },
    days: { q: 'Which days will you visit? (select all that apply)', opts: ['Fri 8/20', 'Sat 8/21', 'Sun 8/22'] },
    stay: { q: 'Are you planning to stay overnight?', opts: ['Day trip', '1 night', '2+ nights'] },
    stayArea: { q: 'Where will you stay?', opts: ['Daegu Jung-gu', 'Daegu Dong-gu', 'Daegu Seo-gu', 'Daegu Nam-gu', 'Daegu Buk-gu', 'Daegu Suseong-gu', 'Daegu Dalseo-gu', 'Daegu Dalseong-gun', 'Outside Daegu', 'Not decided yet'] },
    dia: { q: '"Daegu dialect feels friendly." (1 Strongly disagree - 5 Strongly agree)', opts: ['1', '2', '3', '4', '5'] },
    contact: { q: 'May we send you a short survey after the festival? (optional)', opts: ['Yes - by email', 'No'] },
  };
  // 로그인·입구 화면 영어
  window.FESTIVAL_EN = { fullName: 'Daegu Dialect Festival', dates: 'Aug 20 (Fri) - Aug 22 (Sun), 2027', message: 'Different words, still friends.' };

  // 사전 신청·사연 접수 (구글 폼 링크로 연결). url이 비어 있으면 "링크 준비 중"으로 보임 — 폼 확정 후 채움
  S.forms = {
    golden: { label: '골든벨 사전 신청', url: 'https://docs.google.com/forms/d/e/1FAIpQLScVxo9K2zC3wB_1Vtj9Emv6dv7uy64S909D2walouaaq0DO6w/viewform', period: '신청 기간 D-120 ~ D-75 (2027. 4/22 ~ 6/6)', notes: ['선발되면 카카오톡으로 언제까지 어디로 오시면 되는지 연락드려요.', '정원(무대 앞 의자석)보다 많으면 선착순이에요.', '나이 제한 없음. 만 14세 미만은 보호자 연락처·촬영 동의 항목이 있어요.'] },
    radio: { label: '라디오 사연 보내기', url: 'https://docs.google.com/forms/d/e/1FAIpQLSdWywWwxwWe9X08ubrjjuhpLoP76vRpXXtY5RsJAPY6_7YwzQ/viewform', period: '접수 기간 미정', notes: ['실명·전화번호 같은 개인정보는 쓰지 마세요.', '특정 지역을 깎아내리는 사연은 읽지 않아요.', '사투리 썰·에피소드면 뭐든 좋아요.'] },
  };
  const gb = S.stageExtras.find((e) => e.title === '사투리 골든벨'); if (gb) gb.form = 'golden';
  S.stageExtras.splice(1, 0, { icon: '📻', title: '사투리 라디오', when: '날짜·시간 미정', status: 'tbd', form: 'radio',
    desc: '사투리에 얽힌 사연·썰을 보내면 라디오처럼 읽어 줘요. 말하기·듣기·이야기를 한 번에 즐겨요.',
    more: 'E파트 후보 단계예요. 사연은 개인정보를 지우고 J파트 검수를 거쳐 낭독해요.' });

})();
