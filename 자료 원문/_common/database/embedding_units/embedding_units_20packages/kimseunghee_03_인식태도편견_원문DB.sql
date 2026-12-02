-- build_embedding_units.py 가 만든 데이터. service_role 로 실행. 지우지 않고 upsert 만 한다.
begin;
insert into kb.embedding_units (unit_id, source_id, source_block_id, chunk_ids, chunk_input_hashes,
  approval_status, embed_text, char_count, embed_text_hash, model, embedding) values
('EMB-BLK-K03-KCI-59-01-01-01', 'SRC-K03-KCI-59', 'BLK-K03-KCI-59-01-01', array['CHK-K03-KCI59-001']::text[], array['c49effe5c3cdffcefcdc3574f71bee01']::text[], 'approved', '전북 지역 대학생의 방언 태도와 표준어 태도(KCI 상세)
연구 방법

전북 대학생 37명 대면 설문(KCI)
하영우·이향원(2025) 『동남어문논집』 59 KCI 초록 — 교보 초록과 같은 문장
전북 지역에서 나고 자란 국어/언어 전공 대학생 37명을 대상으로 대면 설문조사를 실시하였으며', 162, 'c7886a5beecf4f1b0fc5267799d8f0ef', null, null),
('EMB-BLK-K03-KCI-YJ62-01-01-01', 'SRC-K03-KCI-YJ62', 'BLK-K03-KCI-YJ62-01-01', array['CHK-K03-YJ62-001']::text[], array['65a1182151b8dbcb9879b85c0bdc85c7']::text[], 'approved', '경북 지역 청년층의 방언 태도와 표준어 사용(KCI 상세, 『영주어문』 62)
연구 방법

청년층 방언 연구의 실제 표본(대구 대학생 38명)
이향원·하영우(2026) 『영주어문』 62: 표본은 대구 대학생 38명. 매일신문은 ''경북 20대''로 보도
이를 위해 대구 지역 20대 대학생 38명을 대상으로 본인 및 동일 세대의 언어 인식과 부모 세대와의 차이에 대한 설문 조사를 실시하였다.', 217, 'e21a789a802e4b83eaef3fad8949ac10', null, null),
('EMB-BLK-K03-KYOBO-59-01-01-01', 'SRC-K03-KYOBO-59', 'BLK-K03-KYOBO-59-01-01', array['CHK-K03-KY59-001']::text[], array['0ae7889bf497ffec40d52e6299ba60c0']::text[], 'approved', '전북 지역 대학생의 방언 태도와 표준어 태도(『동남어문논집』 59, pp.151-176)
연구 방법

전북 대학생 37명 대면 설문
하영우·이향원(2025) 『동남어문논집』 59: 전북 출신 대학생 37명 — 경상 방언 아님
전북 지역에서 나고 자란 국어/언어 전공 대학생 37명을 대상으로 대면 설문조사를 실시하였으며, 본인의 방언과 표준어 태도를 비롯하여 동일 세대와 부모 세대의 방언 사용에 대한 인식도 함께 살펴보았다.', 238, '310d67967860732836ea9c45775bad3a', null, null),
('EMB-BLK-K03-LAW-KUKEO-01-01-01', 'SRC-K03-LAW-KUKEO', 'BLK-K03-LAW-KUKEO-01-01', array['CHK-K03-LAW-001']::text[], array['6b3db57a330fadccc1be70363a865683']::text[], 'approved', '국어기본법(본문 전체, 현행)
제4조(국가와 지방자치단체의 책무)

국가·지자체의 지역어 보전 노력 의무
국어기본법 제4조 제1항(서정목 칼럼이 인용한 조문)
① 국가와 지방자치단체는 변화하는 언어 사용 환경에 능동적으로 대응하고, 국민의 국어능력 향상과 지역어 보전 등 국어의 발전과 보전을 위하여 노력하여야 한다.', 177, '19ef1c87162c12843355039a7b238366', null, null),
('EMB-BLK-K03-MD-01-01-01', 'SRC-K03-MD', 'BLK-K03-MD-01-01', array['CHK-K03-MD-001']::text[], array['edc19c3d04069a2c8e0c7144ef2d5647']::text[], 'internal', '03. 사회적 인식·태도·편견 (kimseunghee_03_인식태도편견.md)
3. 판정

SNS 반응 일반화 금지
작성자 규칙
SNS·네티즌 반응은 전체 시민 의견으로 일반화하지 않음', 103, '9a00e7a5cb606cb3fd3aa0efcca0e43c', null, null),
('EMB-BLK-K03-MD-02-01-01', 'SRC-K03-MD', 'BLK-K03-MD-02-01', array['CHK-K03-MD-002','CHK-K03-MD-004']::text[], array['388282ca66ba321df02cb2d6407f74ee','e82b0b4deb339cf20289bbc4fd02b9fa']::text[], 'internal', '03. 사회적 인식·태도·편견 (kimseunghee_03_인식태도편견.md)
2. 교차검증·불일치

두 조사를 섞지 않음
작성자 규칙: 국민의 언어 의식 조사(5,000명)와 국어 사용 실태 조사(3,000명) 구분
**서로 다른 조사로 확인** — 두 조사를 섞지 않음

방언을 정치 프레임으로 읽는 논란 반복
작성자 해석
서로 다른 사안(2024 앵커 발언, 2026 ''무섭노'')이지만 같은 구조(방언을 정치 프레임으로 읽는 논란)', 244, '429d1fa711c6e168f204d176e371354f', null, null),
('EMB-BLK-K03-MD-03-01-01', 'SRC-K03-MD', 'BLK-K03-MD-03-01', array['CHK-K03-MD-003']::text[], array['bdb15037631a013c5e22e57884621ca1']::text[], 'internal', '03. 사회적 인식·태도·편견 (kimseunghee_03_인식태도편견.md)
4. 부족한 점

타지역 2030 호감도 설문 미확보
작성자: 미확보 자료
타지역 20·30대의 대구 사투리 호감도·선호 설문', 114, '4c3aa8d44da006390f18afbc49081eb6', null, null),
('EMB-BLK-K03-NEWS-AJU-20240508-01-01-01', 'SRC-K03-NEWS-AJU-20240508', 'BLK-K03-NEWS-AJU-20240508-01-01', array['CHK-K03-AJU-001']::text[], array['ca363bcb0370b3bc4968eb8833ba8f35']::text[], 'reference_only', '[서정목 칼럼] 사투리에 대한 편견
칼럼 본문

앵커 발언 지역 비하 논란(칼럼 전언)
서정목 칼럼(③ 비공식) 전언 — 방송사·앵커·날짜 없음
조국 대표의 부산 사투리에 대해 어느 앵커가 일본어냐고 물은 것을 두고 지역 비하 발언이라는 비판을 받고 사과했다고 한다.', 149, 'f8d27a1db723bc377336fda72886e011', null, null),
('EMB-BLK-K03-NEWS-DAUM-20260725-01-01-01', 'SRC-K03-NEWS-DAUM-20260725', 'BLK-K03-NEWS-DAUM-20260725-01-01', array['CHK-K03-DAUM-001','CHK-K03-DAUM-002','CHK-K03-DAUM-003']::text[], array['6167cc276c44d9b1345991ecc8867cde','24229eacc2543a8e77c64029a469e1c6','4e59bc0ece747c4b73f6d823b7f45869']::text[], 'reference_only', '"사투리가 사상·계층 구분의 잣대로 여겨져선 안 돼"(중앙SUNDAY, 다음 전재)
인터뷰

정승철 교수: 사투리에 옳고 그름 없음
제8대 한국방언학회장, 2026-07-17 인터뷰(전문가 의견)
지난 17일 만난 정승철 서울대 교수는 “사투리에는 옳고 그름도, 불편과 편견도 없어야 한다.

서울말 표준어 체계의 형성
정승철 교수 설명(기사 인용) — 역사적 사실 진술이나 출처는 기사
조선총독부 칙령으로 서울말이 공식 표준어가 됐고, 해방 후 1946년 조선어학회가 표준어를 심사할 때도 서울·경기 출신 위원들에게만 최종 결정권을 줬다.

''~노'' 논란을 혐오 낙인으로 비판
정승철 교수 발언
혐오 낙인을 방언 전체에 찍었고, 이는 촌극을 넘어선 언어적 인질극입니다.', 375, '3415e53da5ff4d4cf7c772188ed57408', null, null),
('EMB-BLK-K03-NEWS-IM-20240308-01-01-01', 'SRC-K03-NEWS-IM-20240308', 'BLK-K03-NEWS-IM-20240308-01-01', array['CHK-K03-IM0308-001','CHK-K03-IM0308-002']::text[], array['166b4779edfb3e5c8c03315de0443517','47512b9b2b79a6564eeaef792042d2a1']::text[], 'reference_only', '[주말&] "내 니 좋아했다꼬" 미디어 속 사투리 붐…발연기 논란에 유튜브 강의까지
기사 본문

어색한 사투리 연기에 대한 지적
매일신문 2024-03-08(MD 날짜 03-06은 URL 숫자)
사투리 연기를 하고자 한다면 제대로 연습해서 써주면 하는 바람이 있다.

유튜브 사투리 강의 인기
기사 문장(사투리 문체)
요새 유튜브에서는 경상도 사투리를 제대로 짚어주는 사투리 강의도 인기입니더.', 220, '4c2053e88634d30c0ca7d2b77e40acde', null, null),
('EMB-BLK-K03-NEWS-IM-20260323-01-01-01', 'SRC-K03-NEWS-IM-20260323', 'BLK-K03-NEWS-IM-20260323-01-01', array['CHK-K03-IM0323-001']::text[], array['d686278dfe5f70296c851a01e6466020']::text[], 'reference_only', '[데이터로 보는 세상] ''의리 지킨데이'' 경북 청년 사투리 자부심
부제

기사: 방언 보존 필요 83.6%
기사 표현 ''경북 20대'' — 논문 초록의 표본은 대구 대학생 38명
경북 20대 83.6%, 방언 보존의 필요성 찬성', 126, '6e8372cab7477097df65d42b80c69a8f', null, null),
('EMB-BLK-K03-NEWS-IM-20260323-01-02-01', 'SRC-K03-NEWS-IM-20260323', 'BLK-K03-NEWS-IM-20260323-01-02', array['CHK-K03-IM0323-002']::text[], array['8e7c8685f3b4556bb9a3ab31a6d06dbc']::text[], 'reference_only', '[데이터로 보는 세상] ''의리 지킨데이'' 경북 청년 사투리 자부심
연구 인용 문단

기사: 방언 사용 자가평가 70.4점
기사 표현 ''경북 20대''. 논문 본문 미확보로 수치 원문 미대조
경북 20대의 방언 사용량 자가 평가 점수는 70.4점으로, 전북 지역 20대 37.8점에 비해 두 배 가량 높았', 168, '068a48fa965189482633eda3eb2ad0f2', null, null),
('EMB-BLK-K03-NEWS-JJAN-20250227-01-01-01', 'SRC-K03-NEWS-JJAN-20250227', 'BLK-K03-NEWS-JJAN-20250227-01-01', array['CHK-K03-JJAN-001']::text[], array['5a74a3375c5e23eb91f448df087fab02']::text[], 'reference_only', '정겨운 우리 말 지역 방언, 문화적 자산인가 유물인가?
도입 문단

기사: 젊은 세대 방언 사용 급감
전북일보 — 근거 보고서는 2022 국어 사용 실태 조사
특히 젊은 세대 사이에서 방언사용이 급격히 줄어들면서, 우리말 속에 깃든 다양성이 위기를 맞고 있다.', 145, 'e9ef574aab8562d06968549e1b4fb7d5', null, null),
('EMB-BLK-K03-NEWS-KHAN-20260710-01-01-01', 'SRC-K03-NEWS-KHAN-20260710', 'BLK-K03-NEWS-KHAN-20260710-01-01', array['CHK-K03-KHAN-001']::text[], array['2d2e0b094c5d62a8265da3ec98ffbe63']::text[], 'reference_only', '리센느 원이 ''무섭노'' 논란…조수진 사과, 김현지 PD는 침묵
사과 문단

''무섭노'' 논란 — 조수진 공개 사과
2026년 7월 ''무섭노'' 논란: 조수진(노무현재단 이사)이 7월 9일 사과
조수진은 9일 SNS를 통해 자신의 발언을 정정하며 “온라인 대화 속 생략이 많은 젊은 세대의 언어에 대한 제 이해가 부족했던 것 같다”며 원이에게 공개 사과했다.', 197, 'bee828d33d3884e980b67a44a4724fa9', null, null),
('EMB-BLK-K03-NEWS-KHAN-20260710-01-02-01', 'SRC-K03-NEWS-KHAN-20260710', 'BLK-K03-NEWS-KHAN-20260710-01-02', array['CHK-K03-KHAN-002']::text[], array['4d8bb80fd1141f1da9be9c5d11d6b895']::text[], 'reference_only', '리센느 원이 ''무섭노'' 논란…조수진 사과, 김현지 PD는 침묵
PD 문단

''무섭노'' 논란 — 김현지 PD SNS 비공개
MBC경남 김현지 PD
최초로 문제를 제기한 김 PD는 논란이 커지자 SNS 계정을 비공개로 전환했으며, 현재까지 이번 논란과 관련한 별도의 입장이나 사과는 내놓지 않은 상태다.', 167, '40d40f3a146cbcacd2d61c79b0cc6bf4', null, null),
('EMB-BLK-K03-NEWS-KHAN-20260710-01-03-01', 'SRC-K03-NEWS-KHAN-20260710', 'BLK-K03-NEWS-KHAN-20260710-01-03', array['CHK-K03-KHAN-003']::text[], array['4bb8347ef060ae548b110e46539bbe40']::text[], 'reference_only', '리센느 원이 ''무섭노'' 논란…조수진 사과, 김현지 PD는 침묵
전문가 문단

언어학자: ''무섭노''는 경상도 방언
언어학자 설명 — 비하 표현이 아니라 방언 감탄형
신지영 교수는 YTN 라디오에서 “‘무섭네’에 해당하는 경상도 방언”이라고 설명했고, TBC 방송에 출연한 경북대 국어국문학과 김덕호 교수 역시 젊은 세대의 방언 사용 방식이라는 취지로 설명했다.', 200, '4e96e2e3f5ca3755512b968c46a420d0', null, null),
('EMB-BLK-K03-NEWS-NOCUT-20260205-01-01-01', 'SRC-K03-NEWS-NOCUT-20260205', 'BLK-K03-NEWS-NOCUT-20260205-01-01', array['CHK-K03-NOCUT-001']::text[], array['81f2ee40bc249984e155387f17521641']::text[], 'reference_only', '"드라마 미쳤다" "얼굴 맛집"…국민 70%가 다르게 쓴다
도입 문단

기사: 2025 국어 사용 실태 조사 3천명
노컷뉴스 — 국민의 언어 의식 조사(5,000명)와 다른 조사
국립국어원은 5일 전국 15~69세 남녀 3천명을 대상으로 실시한 ''2025년 국어 사용 실태 조사'' 결과를 발표했습니다.', 168, '0cd8ca27f8361051db2bd528dd6a8a7d', null, null),
('EMB-BLK-K03-NEWS-NSIS-20260127-01-01-01', 'SRC-K03-NEWS-NSIS-20260127', 'BLK-K03-NEWS-NSIS-20260127-01-01', array['CHK-K03-NSIS-001']::text[], array['c4709449b04384e78e8bb2bf34d82302']::text[], 'reference_only', '국민 80% "국어에서 가장 중요한 건 말하기"…
방언 문단

기사: 방언 유지 59.2%
뉴시스 보도(원 보고서는 CHK-K03-R25-002)
지역 방언의 유지·존속 필요성에 대해 ''유지해야 한다''는 응답은 59.2%로 과반을 기록했다.', 134, 'a3f0ef06e397f68462531c44a0099a4d', null, null),
('EMB-BLK-K03-NIKL-PRESS-01-01-01', 'SRC-K03-NIKL-PRESS', 'BLK-K03-NIKL-PRESS-01-01', array['CHK-K03-PR-001']::text[], array['cd878ab083119d4b3c1fc957832412f1']::text[], 'approved', '변화하는 언어 환경 속, 현재 우리 국민의 언어 의식은?(보도자료)
조사 개요

조사 대상 5,000명
국립국어원 2025 국민의 언어 의식 조사 표본
이번 조사는 전국 만 20세 이상 69세 이하 남녀 5,000명을 대상으로 진행되었다.', 133, 'b6dfc690c5fb360306456befbbe477f3', null, null),
('EMB-BLK-K03-NIKL-PRESS-01-02-01', 'SRC-K03-NIKL-PRESS', 'BLK-K03-NIKL-PRESS-01-02', array['CHK-K03-PR-002']::text[], array['cd422b99cfe4aa54598b6e201d61ba1a']::text[], 'approved', '변화하는 언어 환경 속, 현재 우리 국민의 언어 의식은?(보도자료)
지역 방언 문단

2020년 대비 약 8.3%p 증가
방언 유지 찬성 응답이 2020년보다 약 8.3%p 늘어남
이는 지난 2020년 조사에 비해 약 8.3%p 증가한 결과로, 지역 방언을 유지해야 한다는 인식이 5년 전에 비해 높아진 것으로 풀이된다.', 179, 'e19e5479d394ada93ce24cf086ac3559', null, null),
('EMB-BLK-K03-NIKL-REPORT-2025-01-01-01', 'SRC-K03-NIKL-REPORT-2025', 'BLK-K03-NIKL-REPORT-2025-01-01', array['CHK-K03-R25-001']::text[], array['3d028a03a7283e8d998e3ab4e373ab8b']::text[], 'approved', '2025년 국민의 언어 의식 조사 결과 보고서(PDF)
조사 개요

국민의 언어 의식 조사는 2005년부터 5년마다
국민의 언어 의식 조사: 2005년 첫 조사 뒤 5년마다, 2025년이 5회차
Since the first survey in 2005, it has been conducted every five years, and the 2025 survey represents the fifth wave.', 227, '9879d77e7064b531a64538ae426fecac', null, null),
('EMB-BLK-K03-NIKL-REPORT-2025-01-02-01', 'SRC-K03-NIKL-REPORT-2025', 'BLK-K03-NIKL-REPORT-2025-01-02', array['CHK-K03-R25-002','CHK-K03-R25-003']::text[], array['a20ef4586bce38ea1d1cf9f1a40256f5','84b8e34348b4cc3bf262167c91f5873d']::text[], 'approved', '2025년 국민의 언어 의식 조사 결과 보고서(PDF)
주요 결과

지역 방언 유지·보존 찬성 59.2%
2025 국민의 언어 의식 조사: 지역 방언을 유지·존속해야 한다 59.2%(전국, 대구 분리 아님)
A total of 59.2% of respondents believe that regional dialects should be maintained and preserved.

방언 복수 표준어 인정 긍정 47.7%
2025 국민의 언어 의식 조사: 널리 쓰이는 방언형을 복수 표준어로 인정하는 데 긍정 47.7%
In addition, 47.7% view positively the idea of recognizing widely used dialectal forms as multiple standard variants.', 410, '0a655d2f89d422f4a2352611d0706cba', null, null),
('EMB-BLK-K03-NIKL-USE2022-01-01-01', 'SRC-K03-NIKL-USE2022', 'BLK-K03-NIKL-USE2022-01-01', array['CHK-K03-U22-001']::text[], array['8f277dd3dff56010abf98aea42dd75d7']::text[], 'approved', '2022년 국어 사용 실태 조사 결과 보고서(PDF)
조사 개요

2022 국어 사용 실태 조사 표본(2,000명)
2022 국어 사용 실태 조사: 전국 20~69세 2,000명 가구방문
전국에 거주하는 만 20세 이상 만 69세 이하의 성인 남녀 2,000명을 대상으로 가구방문 조사 방법을 활용해 수행하였다.', 174, 'd77e1b3050cf4586c6ff65ee83027929', null, null),
('EMB-BLK-K03-NIKL-USE2022-02-01-01', 'SRC-K03-NIKL-USE2022', 'BLK-K03-NIKL-USE2022-02-01', array['CHK-K03-U22-002']::text[], array['dac9237d315438e6bca42956a187d276']::text[], 'approved', '2022년 국어 사용 실태 조사 결과 보고서(PDF)
표준형의 확산

연령이 낮고 학력이 높을수록 지역어형 사용 감소
국립국어원 2022 국어 사용 실태 조사: 젊고 학력이 높을수록 사투리(지역어형) 사용이 줄고 표준어가 늘어남
기존 연구들에서 확인할 수 있었던 표준어화가 상당한 속도로 진행되고 있음을 객관적인 수치를 통하여 확인할 수 있었는데, 특히 응답자의 연령이 낮고 학력이 높을수록 지역어형의 사용이 감소하고 표준어의 사용 비율이 증가하는 경향을 보임.', 258, '3429ad77319671c684907cc5c47c351a', null, null),
('EMB-BLK-K03-NIKL-USE2025-01-01-01', 'SRC-K03-NIKL-USE2025', 'BLK-K03-NIKL-USE2025-01-01', array['CHK-K03-U25-001']::text[], array['a7b3eff12e98e851b8ca896c8ee25a94']::text[], 'approved', '2025년 국어 사용 실태 조사(의미) 결과 보고서(PDF)
조사 개요

2025 국어 사용 실태 조사 표본(3,000명, 15~69세)
2025 국어 사용 실태 조사(의미): 15~69세 3,000명 — 국민의 언어 의식 조사(20~69세 5,000명)와 다른 조사, 방언 유지 문항 없음
Using face-to-face household interviews, the survey targeted a nationwide sample of 3,000 adults aged 15 to 69.', 274, '804631402d29f4daa5fba3d144f9cd12', null, null)
on conflict (unit_id) do update set source_id = excluded.source_id, source_block_id = excluded.source_block_id,
  chunk_ids = excluded.chunk_ids, chunk_input_hashes = excluded.chunk_input_hashes,
  approval_status = excluded.approval_status, embed_text = excluded.embed_text, char_count = excluded.char_count,
  embed_text_hash = excluded.embed_text_hash, model = excluded.model, embedding = excluded.embedding;
commit;
