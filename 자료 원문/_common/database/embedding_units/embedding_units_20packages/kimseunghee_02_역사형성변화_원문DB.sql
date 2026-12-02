-- build_embedding_units.py 가 만든 데이터. service_role 로 실행. 지우지 않고 upsert 만 한다.
begin;
insert into kb.embedding_units (unit_id, source_id, source_block_id, chunk_ids, chunk_input_hashes,
  approval_status, embed_text, char_count, embed_text_hash, model, embedding) values
('EMB-BLK-K02-LAW-KUKEO-01-01-01', 'SRC-K02-LAW-KUKEO', 'BLK-K02-LAW-KUKEO-01-01', array['CHK-K02-LAW-001']::text[], array['6b3db57a330fadccc1be70363a865683']::text[], 'approved', '국어기본법(본문 전체, 현행)
제4조(국가와 지방자치단체의 책무)

국가·지자체의 지역어 보전 노력 의무
국어기본법 제4조 제1항: 지방자치단체(대구시 포함)는 지역어(사투리·방언) 보전 등을 위해 노력해야 함. 노력 의무이며 구체적 사업은 정하지 않음
① 국가와 지방자치단체는 변화하는 언어 사용 환경에 능동적으로 대응하고, 국민의 국어능력 향상과 지역어 보전 등 국어의 발전과 보전을 위하여 노력하여야 한다.', 230, 'bda6d42ca4da50d59ffba56c9b77f7c9', null, null),
('EMB-BLK-K02-MD-01-01-01', 'SRC-K02-MD', 'BLK-K02-MD-01-01', array['CHK-K02-MD-001','CHK-K02-MD-002']::text[], array['3af4dc5c51f0826bbb0cc2a5c2fe85e8','f3279356aa1202bb83a5fb45b6f82133']::text[], 'internal', '02. 대구 방언의 역사·형성·변화 (kimseunghee_02_역사형성변화.md)
2. 판정

경상 방언 소멸위기 표현 금지
작성자 규칙: 제주어 등급을 경상·대구 방언에 옮기지 않음
경상 방언의 유네스코 등급은 검색에서 확인되지 않음 → **"경상 방언이 소멸위기"라고 쓰지 않음** [미확인]

역사·형성 자료는 정보
작성자 판정
모두 **정보**. 역사·형성은 반복·운영·수치 개념이 없어 자산 판정 대상이 아님 [해석]', 239, '98168536523b2dbe4bd487c88f4fa1e4', null, null),
('EMB-BLK-K02-NEWS-KB-20241223-01-01-01', 'SRC-K02-NEWS-KB-20241223', 'BLK-K02-NEWS-KB-20241223-01-01', array['CHK-K02-KB1223-001','CHK-K02-KB1223-002']::text[], array['e7cf6a38f379d4c30a87c066319d66dd','954fa866dd093a9c290b06de28974f0a']::text[], 'reference_only', '사투리 글쓰기를 지역 문화운동으로(이상규 칼럼)
칼럼 본문

1933년 이후 표준어 교육과 방언 억제
이상규 칼럼(③ 비공식): 1933년 이후 방언 억제. ''표준어 제정''이라는 표현은 원문에 없음
1933년 국어맞춤법통일안이 제정되면서 서울 중심, 교양인 중심의 표준어 교육이 자리를 차지하면서 방언은 저절로 금기시되었고 억제되었다.

드라마에서 방언을 계급적 상징으로 사용
이상규 칼럼: 드라마 속 사투리 배정
심지어 드라마에서는 출연 인물의 신분이나 직업적 특성에 따라 특정 지역 사투리 사용자로 배정하여 방언을 계급적 상징으로 다루기도 하였다.', 308, '3d14c967fe042d632b0411ba3f1e21cf', null, null),
('EMB-BLK-K02-NEWS-METRO-20240311-01-01-01', 'SRC-K02-NEWS-METRO-20240311', 'BLK-K02-NEWS-METRO-20240311-01-01', array['CHK-K02-METRO-001']::text[], array['9b144ee81e95ffcf78c6aac8187d5922']::text[], 'reference_only', '창원시의회, ''사투리'' 보전 제도화 나선다… 개정안 가결
국어기본법 문단

기사: 국어기본법의 방언 보전 노력
창원시 조례 개정 기사(2024). 법 조문 원문은 CHK-K02-LAW-001
이와 관련해 국어기본법은 지방자치단체가 ''사투리'', ''방언'' 등의 보전을 위해 노력할 것을 명시하고 있으나, 창원시에는 조례와 구체적인 계획, 사업이 없었다.', 195, 'cd1cdc65a1a5a16ba04539dad447416f', null, null),
('EMB-BLK-K02-NEWS-SEOUL-20160822-01-01-01', 'SRC-K02-NEWS-SEOUL-20160822', 'BLK-K02-NEWS-SEOUL-20160822-01-01', array['CHK-K02-SEOUL-001','CHK-K02-SEOUL-002']::text[], array['a4e40573e18d8125efd43f0ec691178b','2fbd4dc932cfc97baa99a43f01cd9ff7']::text[], 'reference_only', '[명인·명물을 찾아서] 소멸 위기 제주語 연구 ''외길''…
유네스코 문단

기사: 2010년 12월 제주어 등록
서울신문 2016
유네스코는 2010년 12월 제주어를 ‘소멸 위기의 언어’로 등록했다.

기사: 4단계 ''아주 심각하게 위기에 처한 언어''
기사의 ''4단계''는 기사 표현(유네스코 원문은 critically endangered)
4단계인 ‘아주 심각하게 위기에 처한 언어’로 분류했다.', 221, 'b288eb09d1d02a745b0b748c8b0a709e', null, null),
('EMB-BLK-K02-NEWS-SEOUL-20160822-01-02-01', 'SRC-K02-NEWS-SEOUL-20160822', 'BLK-K02-NEWS-SEOUL-20160822-01-02', array['CHK-K02-SEOUL-003']::text[], array['fe95dc983f741a6cf4e24a56ce06c3de']::text[], 'reference_only', '[명인·명물을 찾아서] 소멸 위기 제주語 연구 ''외길''…
조례 문단

기사: 2008년 제주어 조례(공식 연혁과 다름)
인터뷰 인용. 공식 연혁상 제정은 2007-09-27 — 이 연도는 쓰지 않음
제주도가 2008년 마련한 ‘제주어 육성 보존 조례’가 형식에 치우친 면이 없지 않다', 158, '8b314a687391393c3a65514e43b074c9', null, null),
('EMB-BLK-K02-NEWS-YN-20220217-01-01-01', 'SRC-K02-NEWS-YN-20220217', 'BLK-K02-NEWS-YN-20220217-01-01', array['CHK-K02-YN-001','CHK-K02-YN-002']::text[], array['7415ab721ae21b1f2c26d4019d1182a7','fe39f4635de351ae5bbd98d186ea3ab6']::text[], 'reference_only', '[우리말과 한국문학] 경북 방언의 뿌리는(김덕호 칼럼)
칼럼 본문

대구 지역 고대 소국 달벌국
김덕호 칼럼: 1~2세기 초 사로국에 병합된 소국 가운데 달벌국(대구·달성)
골벌국(영천), 압독국(경산), 달벌국(대구·달성), 실직국(울진)이다.

경북 고대 소국 12개와 낙동강 동서 문화
김덕호 칼럼: 경북 중심 고대 소국 약 12개
고대 소국은 대략 12개인데, 낙동강을 기준으로 동부와 서부의 문화나 문명이 형성되었다고 볼 수 있다.', 246, 'e469eebcd25668a4685670e9917c5ace', null, null),
('EMB-BLK-K02-NKLIFE1998-01-01-01', 'SRC-K02-NKLIFE1998', 'BLK-K02-NKLIFE1998-01-01', array['CHK-K02-NK98-001']::text[], array['11ec2471de17687e219662bd7f0e8273']::text[], 'approved', '동남 방언(새국어생활 제8권 제4호, 1998 겨울)
방언 분화 문단

경상 방언은 낙동강을 경계로 동서로 나뉨
경상(동남) 방언의 동서 구분 경계는 낙동강(이상규, 국립국어원 새국어생활)
김해-밀양-창녕-의령-합천-고령-성주-칠곡-선산-상주로 이어지는 낙동강을 경계로 하여 동과 서로 구분되고 있어 자연 환경과 방언 분화의 상관 관계를 알 수 있다.', 196, '9a6788658cd8e2a08e6d1a6ded058b1c', null, null),
('EMB-BLK-K02-NKLIFE1998-01-02-01', 'SRC-K02-NKLIFE1998', 'BLK-K02-NKLIFE1998-01-02', array['CHK-K02-NK98-002']::text[], array['aa1fc69c365224529eb782de21c39aa5']::text[], 'approved', '동남 방언(새국어생활 제8권 제4호, 1998 겨울)
음운 문단

대구 등 낙동강 동쪽은 ㅅ·ㅆ을 구별하지 않음
대구를 중심으로 한 낙동강 동쪽 지역은 ㅅ과 ㅆ 발음을 구별하지 않음(문장 앞부분 ''대구를 중심으로 하여'')
청도, 경산, 달성, 칠곡, 고령,  군위, 영천, 경주, 청송, 포항, 영덕 지역, 곧 낙동강의 동쪽 지역으로 ''ㅅ''과 ''ㅆ''이 비변별적이다.', 204, 'afd6dcb1c6f8b46372ae4c23755bb132', null, null),
('EMB-BLK-K02-ORD-JEJU-2007-01-01-01', 'SRC-K02-ORD-JEJU-2007', 'BLK-K02-ORD-JEJU-2007-01-01', array['CHK-K02-JEJU-002']::text[], array['9a93d0c0465fa7754ae98b9aea861931']::text[], 'approved', '제주어 보전 및 육성 조례(2007 제정본 본문)
제1조(목적)

제주어 조례 제정본(2007)의 근거 법률
2007-09-27 제정된 제주어 조례(조례 제280호) 제1조는 국어기본법 제4조를 근거로 명시. 제정 연도 2007의 근거 문서
이 조례는 「국어기본법」 제4조에 의거 제주어의 보전 및 육성을 통하여 지역의 문화와 역사를 계승하고', 191, 'a69d83dd72a79176cfead5adf96b0db8', null, null),
('EMB-BLK-K02-ORD-JEJU-BODY-01-01-01', 'SRC-K02-ORD-JEJU-BODY', 'BLK-K02-ORD-JEJU-BODY-01-01', array['CHK-K02-JEJU-001']::text[], array['ba9a50858788df9d793c90d1915a9814']::text[], 'approved', '제주어 보전 및 육성 조례(현행 본문)
제1조(목적)

제주어 조례의 목적(현행)
제주특별자치도 제주어 보전 및 육성 조례 제1조(현행 2025-03-19). 대구 조례 아님
이 조례는 사라져가는 제주어의 보전과 육성을 통하여 지역의 문화와 역사를 계승하고, 이를 전승하고 발전시키기 위하여 필요한 사항을 규정함으로써 향토문화의 발전에 이바지함을 목적으로 한다.', 202, 'eaa5268682838bb9e5096fe0ab982711', null, null),
('EMB-BLK-K02-RISS-A06-01-01-01', 'SRC-K02-RISS-A06', 'BLK-K02-RISS-A06-01-01', array['CHK-K02-RISS06-001','CHK-K02-RISS06-002']::text[], array['c7af3be60207918ea53beef994c5050b','447167618866502dafe8ccef2edcd68b']::text[], 'approved', '한반도 영남지역의 基層方言圈 연구 시론(김덕호·이철희, 『영남학』 97, 2026)
결과 문단

영남 기층방언권과 진한·변한 대응
김덕호·이철희(2026): 영남 방언권이 고대 진한·변한 정치·문화권과 대응. 대구만 따로 다루지 않음
또한 각 기층방언권은 고대 진한･변한의 정치･문화권과 일정한 대응성을 보여, 고대 사회의 공간 질서가 후대 언어문화 속에 변형된 형태로 집적되었음을 시사하고 있다.

방언 경계는 역사적 축적의 결과
영남 방언 경계는 고대부터 쌓인 결과라는 해석
이는 현재의 방언 경계가 현대적 산물만이 아니라 역사적 층위의 축적된 결과임을 의미한다.', 317, 'f5adc693fdb3014174f2c6e78cc35d58', null, null),
('EMB-BLK-K02-UNESCO-2010-01-01-01', 'SRC-K02-UNESCO-2010', 'BLK-K02-UNESCO-2010-01-01', array['CHK-K02-UN-001']::text[], array['9f80967325c8a0b04a40dceceff9888b']::text[], 'approved', 'New interactive atlas adds two more endangered languages (UNESCOPRESS, 웹 보관본)
제주어 문단

유네스코: 제주어는 ''아주 심각한 위기'' 언어
UNESCO 2010-12-08 발표: 제주어는 critically endangered(아주 심각한 위기), 사용자 1만 명 이하. 경상 방언이 아님
As for Jeju, it is a critically endangered language spoken by no more than 10,000 people on Jeju Island in the Republic of Korea.', 325, 'a6d31ff199f57da6e6d653d7159345e0', null, null),
('EMB-BLK-K02-UNESCO-2010-01-02-01', 'SRC-K02-UNESCO-2010', 'BLK-K02-UNESCO-2010-01-02', array['CHK-K02-UN-002']::text[], array['3c72875d20c6e698c41958b457b24d08']::text[], 'approved', 'New interactive atlas adds two more endangered languages (UNESCOPRESS, 웹 보관본)
도입 문단

제주어가 유네스코 위기 언어 아틀라스에 추가됨
2010년 12월 유네스코 위기 언어 아틀라스에 제주어 추가
Koro (Arunachal Pradesh, India) and Jeju (Jeju Island, Republic of Korea) have just been included in UNESCO’s new enhanced online Atlas of the World’s Languages in Danger.', 316, '8182714cfba8b01d7c6618d76c64f37f', null, null),
('EMB-BLK-K02-UNESCO-ATLAS-01-01-01', 'SRC-K02-UNESCO-ATLAS', 'BLK-K02-UNESCO-ATLAS-01-01', array['CHK-K02-UN-003']::text[], array['869a9df4b9039bc05e15af087cb56af9']::text[], 'approved', 'UNESCO Atlas of the World''s Languages in Danger — Jeju(language-id-2724, 웹 보관본)
국가 필터 목록

유네스코 위기 언어 아틀라스: 한국은 제주어 1개만 등재
UNESCO 위기 언어 아틀라스(2022 보관본)에 한국 언어는 제주어 1개뿐 — 경상 방언은 등재되지 않음
Republic of Korea(1)
Number of languages found : 1
Jeju', 238, '338d0e0a3967b7e25ffd62e1e8e43670', null, null)
on conflict (unit_id) do update set source_id = excluded.source_id, source_block_id = excluded.source_block_id,
  chunk_ids = excluded.chunk_ids, chunk_input_hashes = excluded.chunk_input_hashes,
  approval_status = excluded.approval_status, embed_text = excluded.embed_text, char_count = excluded.char_count,
  embed_text_hash = excluded.embed_text_hash, model = excluded.model, embedding = excluded.embedding;
commit;
