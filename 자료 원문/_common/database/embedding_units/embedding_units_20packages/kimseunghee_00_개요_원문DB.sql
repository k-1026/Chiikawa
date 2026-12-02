-- build_embedding_units.py 가 만든 데이터. service_role 로 실행. 지우지 않고 upsert 만 한다.
begin;
insert into kb.embedding_units (unit_id, source_id, source_block_id, chunk_ids, chunk_input_hashes,
  approval_status, embed_text, char_count, embed_text_hash, model, embedding) values
('EMB-BLK-K00-AIHUB-119-01-01-01', 'SRC-K00-AIHUB-119', 'BLK-K00-AIHUB-119-01-01', array['CHK-K00-AIHUB-001','CHK-K00-AIHUB-002']::text[], array['2070d4b656fcc9f30cac952c5f63a7a9','44a348896dbb93fec7cd050ee30adad5']::text[], 'approved', '한국어 방언 발화(경상도)
데이터 개요

경상도 방언 발화 데이터 규모
AI Hub 한국어 방언 발화(경상도): 화자 2,000명 이상(10~60대), 3,000시간 이상(하한값). 대구만 따로 나뉘지 않음
2000명 이상의 10대 ~ 60대 의 연령별 화자가 발화한 3000 시간 이상의 음성 데이터

전사 어절 데이터 규모
방언-표준어 대응쌍 포함 전사 어절 50만 건 이상(하한값)
50 만건 이상 어절 데이터 셋', 234, 'b789018a9adc6537be5442876f4c8c9d', null, null),
('EMB-BLK-K00-AIHUB-119-01-02-01', 'SRC-K00-AIHUB-119', 'BLK-K00-AIHUB-119-01-02', array['CHK-K00-AIHUB-003']::text[], array['a24654ea3024afc988864da21356511b']::text[], 'approved', '한국어 방언 발화(경상도)
메타 정보

구축·갱신 시기
2020 구축, 2026-07 갱신
구축년도 : 2020
갱신년월 : 2026-07', 77, '9dd83c1cc97ec9ea77b9876fe2b30adc', null, null),
('EMB-BLK-K00-DGP-257024-01-01-01', 'SRC-K00-DGP-257024', 'BLK-K00-DGP-257024-01-01', array['CHK-K00-DGP257024-001']::text[], array['af3f5f244cafbacc833f855486d6f37a']::text[], 'approved', '''앞산 전망대'' 새단장 11월부터 개방
앞산 전망대 문단

앞산 전망대 키오스크 사투리 퀴즈
2022-10-31 대구시 발표: 새단장한 앞산 전망대(2022년 11월부터 개방)에 사투리 퀴즈 키오스크
또한 앞산 전망대에서는 키오스크를 통한 대구 사투리퀴즈 등 콘텐츠 체험을 비롯해', 156, '3a5f4d3e399b96240447d943c023b350', null, null),
('EMB-BLK-K00-DGP-258646-01-01-01', 'SRC-K00-DGP-258646', 'BLK-K00-DGP-258646-01-01', array['CHK-K00-DGP258646-001']::text[], array['71b67535d6a6a7bc7d650965c0c238fb']::text[], 'approved', '대구굴기 시민정신의 힘으로! 대구시민주간 개최
프로그램 문단

2023 시민주간 사투리 프로그램(보도자료)
2023 대구시민주간 프로그램(대구 사투리 전시·공연)
▲사투리, 이쁘다 아이가가 운영된다', 110, '358d9ff9b35d2478bbbe6b3228ed108f', null, null),
('EMB-BLK-K00-KCI-PAPER-01-01-01', 'SRC-K00-KCI-PAPER', 'BLK-K00-KCI-PAPER-01-01', array['CHK-K00-KCI-001']::text[], array['01c5c4e963e50e40d75ad5aedc514536']::text[], 'approved', '경북 지역 청년층의 방언 태도와 표준어 사용(KCI 논문 상세)
초록(국문)

논문 조사 대상
논문 표본은 ''대구 지역 20대 대학생 38명'' — 기사·MD의 ''경북 20대(경북 표본)''와 다름
이를 위해 대구 지역 20대 대학생 38명을 대상으로 본인 및 동일 세대의 언어 인식과 부모 세대와의 차이에 대한 설문 조사를 실시하였다.', 186, '7726bcb348910ab4e647d44ea7423695', null, null),
('EMB-BLK-K00-KCI-PAPER-01-02-01', 'SRC-K00-KCI-PAPER', 'BLK-K00-KCI-PAPER-01-02', array['CHK-K00-KCI-002']::text[], array['4c600d27a1431aa10a8d9ff1534a5f5a']::text[], 'approved', '경북 지역 청년층의 방언 태도와 표준어 사용(KCI 논문 상세)
서지 정보

논문 서지
『영주어문』 62권 161~193쪽(2026)
2026, vol.62,pp. 161-193 (33 pages)
발행기관 :영주어문학회', 123, 'fbc1a023b366c1b72f31be4390a0b933', null, null),
('EMB-BLK-K00-MD-01-01-01', 'SRC-K00-MD', 'BLK-K00-MD-01-01', array['CHK-K00-MD-001']::text[], array['4b342b4a94e8968ae286904019c72c04']::text[], 'internal', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)
머리말

조사 기간·기준일
작성자 규칙: 2022-01~2026-10 자료, 예외는 기간 예외 절
자료 기준일: 2026-10-31 / 조사 기간: 2022-01 ~ 2026-10 (예외는 아래 참조)', 151, '428fe80a6fa86d682c589a9b58addada', null, null),
('EMB-BLK-K00-MD-02-01-01', 'SRC-K00-MD', 'BLK-K00-MD-02-01', array['CHK-K00-MD-002','CHK-K00-MD-003','CHK-K00-MD-004','CHK-K00-MD-005']::text[], array['0acac124ace2078c5975d61e5f81183b','eff2a8d701915387deb76eedd9688763','ecce9d652ca44cb514dc8be015526b11','8a31502147465b7050bf4c530e8f6c77']::text[], 'internal', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)
출처 등급

① 공식 등급
작성자 등급 ①: 공식·학술
| **① 공식** | 공공기관·지자체 원문/보도자료/통계, 학술논문·학회지·학술기관 보고서 | 가장 먼저 조사. 표에서 맨 위 |

② 기사 등급
작성자 등급 ②: 기사 수치는 원자료 확인 전 ''요약 기반''
| **② 기사** | 언론 보도 | 공식 자료로 확인되지 않는 내용만 보충. 수치는 원자료 확인 전까지 "요약 기반" |

③ 비공식 등급
작성자 등급 ③: 반응·참고용만
| **③ 비공식** | 전문가 칼럼, 기업·민간 발표, 민간 출판, 블로그·SNS | 반응·참고용으로만 사용. 링크 필수 |

독립 근거 계산
작성자 규칙: 같은 원출처 중복 계산 금지
같은 필자·같은 기사·같은 원출처는 독립 근거 1건으로 셈', 421, '32b4ab81b17c2f242f61c6a25e00fada', null, null),
('EMB-BLK-K00-MD-03-01-01', 'SRC-K00-MD', 'BLK-K00-MD-03-01', array['CHK-K00-MD-006','CHK-K00-MD-007']::text[], array['b15ad2149a3ade268262b7e511db24a5','84aa2b00f32c018911bc74b1f5aa3965']::text[], 'internal', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)
라벨

지역 라벨 일반화 금지
작성자 규칙: 경북·전국·해외 자료를 대구 사실로 쓰지 않음
B~D 자료는 대구의 사실로 일반화하지 않음

원문 확인과 요약 기반 구분
작성자 규칙: 요약 기반은 인용 전 원문 대조
**"요약 기반"**은 검색 결과 요약으로만 확인한 항목 (인용 전 원문 대조 필요)', 205, '439db0fd42a388cefbd4f606059e70ed', null, null),
('EMB-BLK-K00-MD-04-01-01', 'SRC-K00-MD', 'BLK-K00-MD-04-01', array['CHK-K00-MD-008','CHK-K00-MD-009']::text[], array['d6b1fc83fc606564e11873d83a247182','e43e61f336985e0d91f7c81081e79874']::text[], 'internal', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)
기간 예외

기간 예외 범위
작성자 규칙: 과거 연구 예외 허용 범위
지침 v2는 "방언의 역사·형성·언어적 특성을 설명하는 과거 연구"를 예외로 허용함

기간외 자료 처리
작성자 규칙: 2022년 이전 자료는 판정 제외
그 외 2022년 이전 자료는 "기간외 참고"로 표시하고 판정에서 뺌', 201, 'e4df255f0e41473039981607594da062', null, null),
('EMB-BLK-K00-MD-05-01-01', 'SRC-K00-MD', 'BLK-K00-MD-05-01', array['CHK-K00-MD-010','CHK-K00-MD-011','CHK-K00-MD-012']::text[], array['d1e74be32680cab28c44e3ae341688bb','221244430f6afd17f8f8dc28816c3040','537146b08d14a7c9e9abb471d6bf0493']::text[], 'internal', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)
자산 판정

고유성 기준
자산 판정 3질문 중 고유성
| 고유성 | 지명·인물·역사·원산지 중 1개 이상 결합, **대구 직접 해당** |

지속성 기준
자산 판정 3질문 중 지속성
| 지속성 | 2회 이상 반복 또는 확인일 기준 운영 중(근거 필요) |

활용성 기준
자산 판정 3질문 중 활용성([가안])
| 활용성 | 공식 수치(방문객·매출·참여자) 1개 이상, 규모 하한 없음 [가안] |', 260, '7e53a7cbddb6867957bbea6d94f14b7a', null, null),
('EMB-BLK-K00-MD-06-01-01', 'SRC-K00-MD', 'BLK-K00-MD-06-01', array['CHK-K00-MD-013','CHK-K00-MD-014']::text[], array['dea413bcc0c38729899b2c485b42172e','f6bd7b1ee756831fe76f33f98937d412']::text[], 'internal', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)
전체 핵심

대구 단독 자산 0건 판단
작성자 판단(해석). 근거는 후보 4건의 지속성·활용성 수치 부족
**대구 단독 자산 0건**: 3질문을 모두 통과한 대구 사례가 없음.

정량 근거 부족 영역
작성자 판단: 미확보 자료 목록
**정량 근거가 가장 약한 영역**: 사투리 굿즈·변환기 서비스·타지역 2030 인식 설문·대구 세대별 사용 통계는 미확보', 237, '3ee7104d78d15e640ba5c79220ede9dc', null, null),
('EMB-BLK-K00-NEWS-HK-20260621-01-01-01', 'SRC-K00-NEWS-HK-20260621', 'BLK-K00-NEWS-HK-20260621-01-01', array['CHK-K00-HK0621-001']::text[], array['821e680e8d95b3030696c6050150b4f7']::text[], 'reference_only', '대구시, 2026 대구치맥페스티벌 다음달 1일 개막
제목

인용된 검색 결과 기사 제목
MD가 ''대구 사투리 축제 공백'' 근거로 든 기사 — 치맥 축제 기사
대구시, 2026 대구치맥페스티벌 다음달 1일 개막', 116, '380b7310a882e7f04535ec0fc4f38d24', null, null),
('EMB-BLK-K00-NEWS-IM-20260323-01-01-01', 'SRC-K00-NEWS-IM-20260323', 'BLK-K00-NEWS-IM-20260323-01-01', array['CHK-K00-IM0323-001','CHK-K00-IM0323-002','CHK-K00-IM0323-003']::text[], array['29e97a3e0285b331ecce794b310f613d','9ac71462bae7bd59c7f5a775e1147893','7f9264f28c08330ef72d12a34c93073c']::text[], 'reference_only', '[데이터로 보는 세상] ''의리 지킨데이'' 경북 청년 사투리 자부심
연구 인용 문단

인용 연구(영주어문학회)
기사가 인용한 학술 연구. 논문 원문은 별도 확인
이 같은 정서는 영주어문학회가 올해 발행한 ''경북 지역 청년층의 방언 태도와 표준어 사용'' 연구에서도 확인됐다.

상황별 방언 사용 비율
경북 20대 상황별 방언 사용: 부모·고향 친구 각 41.3%, 교수 0%, 아르바이트 2.7%(경북 표본, 대구 단독 아님)
부모나 고향 친구와 있을 때는 방언 사용이 각각 41.3%로 크게 늘어나지만, 교수(0%)나 아르바이트(2.7%) 등 격식 있는 자리에서는 방언 사용이 압도적으로

방언 사용량 자가 평가 점수
경북 20대 70.4점 vs 전북 20대 37.8점
경북 20대의 방언 사용량 자가 평가 점수는 70.4점으로, 전북 지역 20대 37.8점에 비해 두 배 가량 높았', 437, 'e3174d31ee365fb7ec6b8defd5e6d454', null, null),
('EMB-BLK-K00-NEWS-IM-20260323-01-02-01', 'SRC-K00-NEWS-IM-20260323', 'BLK-K00-NEWS-IM-20260323-01-02', array['CHK-K00-IM0323-004']::text[], array['482e2291228bd2f3436f7e22a26a3d1e']::text[], 'reference_only', '[데이터로 보는 세상] ''의리 지킨데이'' 경북 청년 사투리 자부심
부제

방언 보존 필요성 찬성 비율
기사 부제
경북 20대 83.6%, 방언 보존의 필요성 찬성', 90, '1e9689abae8e07daf2e3a012bca7ef9a', null, null),
('EMB-BLK-K00-NEWS-IM-20260323-01-03-01', 'SRC-K00-NEWS-IM-20260323', 'BLK-K00-NEWS-IM-20260323-01-03', array['CHK-K00-IM0323-005']::text[], array['504ce24209734082a5788ffadafd9331']::text[], 'reference_only', '[데이터로 보는 세상] ''의리 지킨데이'' 경북 청년 사투리 자부심
사진 설명

앞산전망대 사투리 퀴즈 미디어보드
사진 설명. 설치 시기·운영 주체·이용 수치는 기사에 없음
대구 남구 앞산전망대를 찾은 한 시민이 미디어보드를 이용해 대구 사투리 퀴즈를 풀고 있다.', 146, 'cccdc33f1eae169341b3ed697b5022dc', null, null),
('EMB-BLK-K00-NEWS-IM-20261008-01-01-01', 'SRC-K00-NEWS-IM-20261008', 'BLK-K00-NEWS-IM-20261008-01-01', array['CHK-K00-IM1008-001']::text[], array['3220546b322d4a73281c4ace63eb5cfa']::text[], 'reference_only', '[한글날 100주년] 사투리 백일장부터 우리말 겨루기까지 ''세종대왕님 뿌듯하겠네''
소제목

경북대 사투리 백일장 개최
2026 한글날 즈음 행사. 참가자 수·회차는 기사에 없음
경북대 사투리 백일장 개최', 113, '16299560e86ff4408f49a537c122e84b', null, null),
('EMB-BLK-K00-NEWS-IM-20261008-01-02-01', 'SRC-K00-NEWS-IM-20261008', 'BLK-K00-NEWS-IM-20261008-01-02', array['CHK-K00-IM1008-002']::text[], array['92e4b8c960191334e75d526b18420f10']::text[], 'reference_only', '[한글날 100주년] 사투리 백일장부터 우리말 겨루기까지 ''세종대왕님 뿌듯하겠네''
백일장 문단

백일장 참가 방식
경상 방언으로 글쓰기
참가자들은 행사 당일 공개되는 시제에 맞춰 경상 방언을 활용해 글을 쓰게 된다.', 120, '00c47f294a2d5fc9fc7908196e846b13', null, null),
('EMB-BLK-K00-NEWS-KB-20230219-01-01-01', 'SRC-K00-NEWS-KB-20230219', 'BLK-K00-NEWS-KB-20230219-01-01', array['CHK-K00-KB0219-001']::text[], array['92ae2435f905ce78117074f435c95400']::text[], 'reference_only', '"대구굴기, 시민정신 힘으로" 대구시민주간, 내일 막올라
프로그램 문단

2023 시민주간 사투리 프로그램
2023 대구시민주간 프로그램. 참여 인원 없음
대구 사투리를 재미있는 전시·공연으로 풀어낸 ‘사투리, 이쁘다 아이가’가 운영된다.', 133, 'cc2a1f8e259bbf0876888f4aaa59af2e', null, null),
('EMB-BLK-K00-NEWS-NSIS-20260127-01-01-01', 'SRC-K00-NEWS-NSIS-20260127', 'BLK-K00-NEWS-NSIS-20260127-01-01', array['CHK-K00-NSIS-001']::text[], array['dc38ce525c608d09e6bfbcdcdeefa2b7']::text[], 'reference_only', '국민 80% "국어에서 가장 중요한 건 말하기"…맞춤법·신조어 …
조사 개요 문단

국민의 언어 의식 조사 대상
국립국어원 조사, 기사(2026-01-27) 기준 ''지난해''=2025년, 전국 만 20~69세 성인 5,000명
국립국어원이 지난해 전국 만 20세 이상 69세 이하 성인 5000명을 대상으로 실시한 ''국민의 언어 의식 조사''', 189, 'b4dd8de839f3950ccec80b290bc22f0e', null, null),
('EMB-BLK-K00-NEWS-NSIS-20260127-01-02-01', 'SRC-K00-NEWS-NSIS-20260127', 'BLK-K00-NEWS-NSIS-20260127-01-02', array['CHK-K00-NSIS-002','CHK-K00-NSIS-003','CHK-K00-NSIS-004']::text[], array['df79dd5845610b9f1ce4f73b93693f52','7bbfea6f740053720d674e8c1f7b67fe','9e786f25d2ec52f21c4b3ae443ac43d1']::text[], 'reference_only', '국민 80% "국어에서 가장 중요한 건 말하기"…맞춤법·신조어 …
방언 문단

방언 유지 필요 응답 비율
방언 유지 필요 59.2%(전국 표본, 대구 분리 불가)
지역 방언의 유지·존속 필요성에 대해 ''유지해야 한다''는 응답은 59.2%로 과반을 기록했다.

2020년 조사 대비 증가폭
직전 조사(2020) 대비 +8.3%p
이는 지난 조사(2020년)보다 8.3%p 증가한 수치로

복수 표준어 인정 긍정 비율
지역 방언 복수 표준어 인정 긍정 47.7%
다만 지역 방언을 복수 표준어로 인정하는 데 대해서는 ''긍정적이다''라는 응답이 47.7%로 집계돼', 311, '4b1a2bf15e52dacf397ea2d47e24aa39', null, null),
('EMB-BLK-K00-NIKL-PRESS-01-01-01', 'SRC-K00-NIKL-PRESS', 'BLK-K00-NIKL-PRESS-01-01', array['CHK-K00-NIKLP-001']::text[], array['4e227285f3ef187c79376a3a9a34b600']::text[], 'approved', '변화하는 언어 환경 속, 현재 우리 국민의 언어 의식은?(보도자료)
조사 개요

조사 대상(보도자료)
국립국어원 2025 국민의 언어 의식 조사 표본
이번 조사는 전국 만 20세 이상 69세 이하 남녀 5,000명을 대상으로 진행되었다.', 132, '62ab1f92cf6b64779c5336b82f2dceed', null, null),
('EMB-BLK-K00-NIKL-PRESS-01-02-01', 'SRC-K00-NIKL-PRESS', 'BLK-K00-NIKL-PRESS-01-02', array['CHK-K00-NIKLP-002','CHK-K00-NIKLP-003']::text[], array['9e2381426371d3f5f037f6ab020ba515','cd422b99cfe4aa54598b6e201d61ba1a']::text[], 'approved', '변화하는 언어 환경 속, 현재 우리 국민의 언어 의식은?(보도자료)
지역 방언 문단

방언 유지 긍정 59.2%(보도자료)
지역 방언 유지·존속 필요성 긍정 59.2%, 부정 10% 미만(보고서 기준 7.4%, Aside)
유지하여야 한다는 긍정 응답이 59.2%로 과반을 넘겼고, 부정적인 응답은 10% 미만으로 나타났다.

2020년 대비 약 8.3%p 증가
2020년 값은 50.9%(2020년 보고서, Aside)
이는 지난 2020년 조사에 비해 약 8.3%p 증가한 결과로, 지역 방언을 유지해야 한다는 인식이 5년 전에 비해 높아진 것으로 풀이된다.', 314, '286f494b38cd68c8f930266e7582dd5a', null, null),
('EMB-BLK-K00-NIKL-REPORT-01-01-01', 'SRC-K00-NIKL-REPORT', 'BLK-K00-NIKL-REPORT-01-01', array['CHK-K00-NIKLR-001']::text[], array['c7a013d868facab5b1bbde8b18a3cf57']::text[], 'approved', '2025년 국민의 언어 의식 조사(연구 보고서 상세 페이지)
서지 정보

보고서 서지
보고서 PDF는 미보관. 첨부 파일명 ''2025년 국민의 언어 의식 조사_결과 보고서(F).pdf''
2025년 국민의 언어 의식 조사
연구책임자
이은빈
펴낸 곳
국립국어원
펴낸 때
2025', 153, '2d89abccb2cd5a292e70cf93b76c291f', null, null),
('EMB-BLK-K00-ORD-CHANGWON-01-01-01', 'SRC-K00-ORD-CHANGWON', 'BLK-K00-ORD-CHANGWON-01-01', array['CHK-K00-ORD-CHANGWON-001']::text[], array['4587a67a8f85b2c9fa72f9ed2791f085']::text[], 'approved', '창원시 국어 진흥과 지역어 보전에 관한 조례
현행판 정보

CHANGWON 조례 현행판 머리
현행판의 시행일·조례번호·개정 구분(최초 제정일은 source_documents.published_date, Aside 확인)
[시행 2026. 2. 13.] [경상남도창원시조례 제2291호, 2026. 2. 13., 일부개정]', 179, '96f34a354ae85b004ed69f75a0f4e5f4', null, null),
('EMB-BLK-K00-ORD-DAEGU-01-01-01', 'SRC-K00-ORD-DAEGU', 'BLK-K00-ORD-DAEGU-01-01', array['CHK-K00-ORD-DAEGU-001']::text[], array['0bc90c1d38410256a1090498efdcc8b4']::text[], 'approved', '대구광역시 국어 진흥 조례
현행판 정보

DAEGU 조례 현행판 머리
현행판의 시행일·조례번호·개정 구분(최초 제정일은 source_documents.published_date, Aside 확인)
[시행 2019. 10. 30.] [대구광역시조례 제5354호, 2019. 10. 30., 제정]', 164, 'a5dafc4ca97fe8f0885b6c2aaca61ad2', null, null),
('EMB-BLK-K00-ORD-JEJU-01-01-01', 'SRC-K00-ORD-JEJU', 'BLK-K00-ORD-JEJU-01-01', array['CHK-K00-ORD-JEJU-001']::text[], array['a5411c326cf040f999426274bcb09796']::text[], 'approved', '제주어 보전 및 육성 조례
현행판 정보

JEJU 조례 현행판 머리
현행판의 시행일·조례번호·개정 구분(최초 제정일은 source_documents.published_date, Aside 확인)
제주어 보전 및 육성 조례 [시행 2025. 3. 19.] [제주특별자치도조례 제3919호, 2025. 3. 19., 일부개정]', 180, '3b69a0931600ac1ebb6b29badfafbaa9', null, null),
('EMB-BLK-K00-ORD-JEONBUK-01-01-01', 'SRC-K00-ORD-JEONBUK', 'BLK-K00-ORD-JEONBUK-01-01', array['CHK-K00-ORD-JEONBUK-001']::text[], array['9306c410db96e5f85fa23e9cb2777745']::text[], 'approved', '전북특별자치도 국어 진흥 조례
현행판 정보

JEONBUK 조례 현행판 머리
현행판의 시행일·조례번호·개정 구분(최초 제정일은 source_documents.published_date, Aside 확인)
[시행 2024. 1. 18.] [전북특별자치도조례 제5399호, 2023. 12. 8., 일부개정]', 170, '40d3e65c81f310e52e7f356032a63d3f', null, null)
on conflict (unit_id) do update set source_id = excluded.source_id, source_block_id = excluded.source_block_id,
  chunk_ids = excluded.chunk_ids, chunk_input_hashes = excluded.chunk_input_hashes,
  approval_status = excluded.approval_status, embed_text = excluded.embed_text, char_count = excluded.char_count,
  embed_text_hash = excluded.embed_text_hash, model = excluded.model, embedding = excluded.embedding;
commit;
