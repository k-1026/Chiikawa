-- build_embedding_units.py 가 만든 데이터. service_role 로 실행. 지우지 않고 upsert 만 한다.
begin;
insert into kb.embedding_units (unit_id, source_id, source_block_id, chunk_ids, chunk_input_hashes,
  approval_status, embed_text, char_count, embed_text_hash, model, embedding) values
('EMB-BLK-K01-KS-2026-01-01-01', 'SRC-K01-KS-2026', 'BLK-K01-KS-2026-01-01', array['CHK-K01-KS-001']::text[], array['bf6a6ebd1a51f7af021ee717d14b45f1']::text[], 'approved', '경북 방언 어두 폐쇄음 음향 특징의 세대별 변화 양상 연구
서지 정보

논문 서지
말소리와 음성과학 18권 2호 13~25쪽, 2026-06-30
Phonetics and Speech Sciences(말소리와 음성과학)
Volume 18
Issue 2/Pages.13-25/2026
Published : 2026.06.30', 180, '85e68d894f100ef492d4d5928ce2554c', null, null),
('EMB-BLK-K01-KS-2026-02-01-01', 'SRC-K01-KS-2026', 'BLK-K01-KS-2026-02-01', array['CHK-K01-KS-002']::text[], array['bfa5be1ace9514c847f2228c2b9493f7']::text[], 'approved', '경북 방언 어두 폐쇄음 음향 특징의 세대별 변화 양상 연구
결과 문단

젊은 세대일수록 평음 VOT 증가
경북 방언 1950~2000년대생 비교: 젊을수록 평음 VOT가 길어져 격음과 가까워짐. 초록에 ''대구'' 명시 없음
The results show that VOT values for lenis stops increase in younger generations, leading to a gradual convergence between the VOT of lenis and aspirated stops.', 284, '49e88a27d336e5e0f20aae6aabbd74de', null, null),
('EMB-BLK-K01-KU-125264-01-01-01', 'SRC-K01-KU-125264', 'BLK-K01-KU-125264-01-01', array['CHK-K01-KU-001']::text[], array['961c7dfef4b04a204bfd794572cf1aca']::text[], 'approved', '대구 방언 화자의 /ㅡ/와 /ㅓ/ 지각에 관한 연구
서지 정보

논문 서지
한국어학 41권 381~402쪽, 2008, 한국어학회
장혜진;차재은;신지영
발행일
2008
저널명
한국어학
권
41
페이지
381 ~ 402
출판사
한국어학회', 131, 'a9e4a18dd76054e4c58be81234acb4b1', null, null),
('EMB-BLK-K01-KU-125264-02-01-01', 'SRC-K01-KU-125264', 'BLK-K01-KU-125264-02-01', array['CHK-K01-KU-002']::text[], array['b2fdd6cdf08697af7ebbdb89bfb5f137']::text[], 'approved', '대구 방언 화자의 /ㅡ/와 /ㅓ/ 지각에 관한 연구
결과 문단

젊은 층이 /ɯ/·/ʌ/를 더 잘 지각
대구 방언 화자 중 젊은 층(20대)이 나이 든 층(40대 이상)보다 /ㅡ/·/ㅓ/를 더 잘 지각
The younger subjects perceive these vowels better than the older subjects.', 187, '1666776f1170386b9dda9a71385c2bcd', null, null),
('EMB-BLK-K01-KU-125264-02-02-01', 'SRC-K01-KU-125264', 'BLK-K01-KU-125264-02-02', array['CHK-K01-KU-003']::text[], array['926741d833db7e508ac07be6b0b998f6']::text[], 'approved', '대구 방언 화자의 /ㅡ/와 /ㅓ/ 지각에 관한 연구
실험 문단

실험 I: 인명 지각
실험 I은 사람 이름 자극
Experiment I is a perception test on human names.', 112, 'e86e42a44df6e679ce6c977381b08c0b', null, null),
('EMB-BLK-K01-MD-01-01-01', 'SRC-K01-MD', 'BLK-K01-MD-01-01', array['CHK-K01-MD-001']::text[], array['8ca7960d4095830ecb6c8d6d3123df00']::text[], 'internal', '01. 대구 방언의 언어적 특성 및 지역별 변이 (kimseunghee_01_방언특성변이.md)
머리말

기간 예외 적용
작성자 규칙: 언어 특성 과거 연구는 2022년 이전이어도 사용
기간 예외: 언어적 특성 설명용 과거 연구는 허용(지침 v2 §1)', 141, 'aa64036d7f9a59ccc66968b816eaac01', null, null),
('EMB-BLK-K01-MD-02-01-01', 'SRC-K01-MD', 'BLK-K01-MD-02-01', array['CHK-K01-MD-002','CHK-K01-MD-003']::text[], array['43965a98dcf04e25642661396b71b8cf','baa972b4e41db31d2441d45cb20b622f']::text[], 'internal', '01. 대구 방언의 언어적 특성 및 지역별 변이 (kimseunghee_01_방언특성변이.md)
2. 교차검증·불일치

대구 어미 표기 차이 메모
작성자 교차검증 메모: 두 자료의 어미 범주가 다를 수 있음
01-01은 `-는구마`(하소체 어미), 01-07은 `-능교`(대구·경주권 의문형)로 표기

세대 간 모음 비교 보류
작성자 판단: 변수가 달라 비교 보류
01-03(2008, 대구 20대가 더 구별)과 01-06(2026, 경북 젊은층은 서울형으로 수렴)은 대상 변수가 달라 비교 불가', 277, 'a499a6147ee399e4e09a187a33eac604', null, null),
('EMB-BLK-K01-MD-03-01-01', 'SRC-K01-MD', 'BLK-K01-MD-03-01', array['CHK-K01-MD-004']::text[], array['00d1d8a31d7bec58ea43e9764f7e1fec']::text[], 'internal', '01. 대구 방언의 언어적 특성 및 지역별 변이 (kimseunghee_01_방언특성변이.md)
3. 자산/정보 판정

언어 특성 자료는 정보
작성자 판정
01-01~01-07 모두 **정보** (활용성 수치 없음, 반복·운영 개념에 해당하지 않음)', 139, '3c14cdbfb62a98d365c445be4c711734', null, null),
('EMB-BLK-K01-MD-04-01-01', 'SRC-K01-MD', 'BLK-K01-MD-04-01', array['CHK-K01-MD-005']::text[], array['1f90b034072af1254f529e63f9ff2e99']::text[], 'internal', '01. 대구 방언의 언어적 특성 및 지역별 변이 (kimseunghee_01_방언특성변이.md)
4. 부족한 점

부족한 자료 목록
작성자: 미확보 자료
대구 시내 구·군별 변이 자료', 102, 'cf0378cae9f5ba94a3e868b3d28e59b0', null, null),
('EMB-BLK-K01-NEWS-KB-20240715-01-01-01', 'SRC-K01-NEWS-KB-20240715', 'BLK-K01-NEWS-KB-20240715-01-01', array['CHK-K01-KB0715-001','CHK-K01-KB0715-002']::text[], array['28373d2d099cae7dcad3b6c8f685cdc3','08fa89e1831451841bf507f17f00e44e']::text[], 'reference_only', '민경탁 시인의 "다음 김천 장날 또 바여"(이상규의 詩와 方言이야기)
권역 문단

경북 방언 3개 권역
이상규 칼럼: 경북 방언은 의문형 어미 기준 3개 권역
의문형어미를 중심으로 3개 권역으로 나누어진다.

권역별 의문형 어미
북부 -니껴, 대구·경주 -능교(-능게), 선산~김천·의성 일부 -여
안동을 중심으로 경북북부권은 ‘-니껴’권이고 대구경주권은 ‘-능교’(-능게)권이다. 낙동강 우측 선산에서 김천, 의성 일부지역은 ‘-여’권으로 나누어진다.', 253, '8607df3245affea359c7891b86a350aa', null, null),
('EMB-BLK-K01-NKLIFE1998-01-01-01', 'SRC-K01-NKLIFE1998', 'BLK-K01-NKLIFE1998-01-01', array['CHK-K01-NK98-001']::text[], array['80556ec9ca36daaafe9bc572aaf822ab']::text[], 'approved', '동남 방언
머리

글 제목·필자
새국어생활 ''동남 방언'', 필자 이상규(李相揆, 경북대 교수). 원문의 ''李''는 호환 한자(U+F9E1) 그대로 둠. 발행 연도는 본문에 없음
동남 방언
李相揆 경북대학교 국어국문학과 교수', 123, '8bec7d9f7814784320c1b6a5d76380a2', null, null),
('EMB-BLK-K01-NKLIFE1998-01-02-01', 'SRC-K01-NKLIFE1998', 'BLK-K01-NKLIFE1998-01-02', array['CHK-K01-NK98-002']::text[], array['97c42f20659dfde3a842c72783908fcc']::text[], 'approved', '동남 방언
방언 분화 문단

낙동강 경계 방언 분화
경상 방언이 낙동강을 경계로 동·서로 나뉨
김해-밀양-창녕-의령-합천-고령-성주-칠곡-선산-상주로 이어지는 낙동강을 경계로 하여 동과 서로 구분되고 있어 자연 환경과 방언 분화의 상관 관계를 알 수 있다.', 143, 'c28175305751190020fb23620205cd2e', null, null),
('EMB-BLK-K01-NKLIFE1998-01-03-01', 'SRC-K01-NKLIFE1998', 'BLK-K01-NKLIFE1998-01-03', array['CHK-K01-NK98-003']::text[], array['501605c7c1cc409d6544bbe3252abc75']::text[], 'approved', '동남 방언
음운 문단

ㅅ/ㅆ 비변별 지역
대구를 중심으로 한 낙동강 동쪽 지역은 ㅅ·ㅆ을 구별하지 않음(문장 앞부분 ''대구를 중심으로 하여''와 이어짐)
청도, 경산, 달성, 칠곡, 고령,  군위, 영천, 경주, 청송, 포항, 영덕 지역, 곧 낙동강의 동쪽 지역으로 ''ㅅ''과 ''ㅆ''이 비변별적이다.', 166, 'e9a73f18fb638d9a16387656add56b30', null, null),
('EMB-BLK-K01-NKLIFE1998-01-04-01', 'SRC-K01-NKLIFE1998', 'BLK-K01-NKLIFE1998-01-04', array['CHK-K01-NK98-004']::text[], array['badf21c05d8571375ba816430997f5ac']::text[], 'approved', '동남 방언
각주 5

서재극 ㅅ/ㅆ 구획선(각주)
이상규 글의 각주 5가 인용한 서재극 『어문학』 8호의 ㅅ/ㅆ 구획선. 연도 ''19620''은 원문 오기(1962로 읽힘)
서재극(19620), ｢경북 방언 연구｣,『어문학』 8호. p. 73. 에서 /ㅅ/ : /ㅆ/ 변별 방언권을 의성, 안동, 영양, 청송을 연결하는 지역과 대구, 경산, 영천, 경주를 연결하는 구획선으로 끊고 있다.', 215, 'deceb3f8e251e37b53ef424c08240eb5', null, null),
('EMB-BLK-K01-NKLIFE1998-01-05-01', 'SRC-K01-NKLIFE1998', 'BLK-K01-NKLIFE1998-01-05', array['CHK-K01-NK98-005']::text[], array['d3e75a49ef3e014ab4ada15393b2a366']::text[], 'approved', '동남 방언
어미 문단

하소체 어미 ''-는구마''
해당 지역의 하소체 어미 ''-는구마/-느마''(앞 문장의 지역 지시는 원문 문맥 참고)
''집에 가는 구마'', ''집에 가느마''라고 하여 ''-는구마'' 또는 ''-느마''를 하소체 어미로 특별히 쓴다.', 133, '210be84827f258b6567589eb49ff038b', null, null),
('EMB-BLK-K01-NKLIFE1998-TOC-01-01-01', 'SRC-K01-NKLIFE1998-TOC', 'BLK-K01-NKLIFE1998-TOC-01-01', array['CHK-K01-TOC-001']::text[], array['2564096f4669036c4bb1c91a2cad15c7']::text[], 'approved', '새국어생활 1998년 4호 목차
특집·방언

목차의 ''동남 방언'' 필자
새국어생활 1998_4 목차의 ''동남 방언 … 李相揆''
동남 방언
李相揆', 80, '0021832e964b22f6ea274c18d90094b4', null, null),
('EMB-BLK-K01-RISS-0104-01-01-01', 'SRC-K01-RISS-0104', 'BLK-K01-RISS-0104-01-01', array['CHK-K01-RISS04-001']::text[], array['de77454a460e02b69515e42f586016cc']::text[], 'approved', '한국어 방언의 문말 억양 연구 : 대구 방언과 광주 방언의 문말 억양 비교
서지 정보

학위논문 서지
이승현 2000 경북대 석사. 제목은 ''문말 억양''(MD의 ''문미억양'' 아님)
한국어 방언의 문말 억양 연구 : 대구 방언과 광주 방언의 문말 억양 비교
이승현
大邱 : 慶北大學校, 2000
학위논문(석사) --경북대학교 대학원,국어국문학과 현대문학전공, 2000', 204, '56752eb3742b072384926c0e0ad608b5', null, null),
('EMB-BLK-K01-RISS-0105-01-01-01', 'SRC-K01-RISS-0105', 'BLK-K01-RISS-0105-01-01', array['CHK-K01-RISS05-001']::text[], array['3c688a72290c664e73ba2ce04fdd6d62']::text[], 'approved', '대구 방언 20대 화자의 단모음 실현 양상에 나타난 표준어 지향성의 성별적 차이
서지 정보

논문 서지
장혜진·신지영, 한국어학 36, 289~314쪽, 2007
대구 방언 20대 화자의 단모음 실현 양상에 나타난 표준어 지향성의 성별적 차이
Vol.36No.-[2007]
289-314(26쪽)', 165, '1166c4349d3fd9eaf5745403d130880d', null, null)
on conflict (unit_id) do update set source_id = excluded.source_id, source_block_id = excluded.source_block_id,
  chunk_ids = excluded.chunk_ids, chunk_input_hashes = excluded.chunk_input_hashes,
  approval_status = excluded.approval_status, embed_text = excluded.embed_text, char_count = excluded.char_count,
  embed_text_hash = excluded.embed_text_hash, model = excluded.model, embedding = excluded.embedding;
commit;
