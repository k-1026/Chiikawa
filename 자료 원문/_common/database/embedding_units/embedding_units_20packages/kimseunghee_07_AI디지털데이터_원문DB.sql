-- build_embedding_units.py 가 만든 데이터. service_role 로 실행. 지우지 않고 upsert 만 한다.
begin;
insert into kb.embedding_units (unit_id, source_id, source_block_id, chunk_ids, chunk_input_hashes,
  approval_status, embed_text, char_count, embed_text_hash, model, embedding) values
('EMB-BLK-K07-AIHUB-119-01-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-01-01', array['CHK-K07-A1-001','CHK-K07-A1-002']::text[], array['a79c8937a3fe49608fed55b26efa3cce','d260c22b4d6baeee9c77e0dee9e38e86']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
구축 내용 및 제공 데이터량

경상도 방언 발화: 화자 2000명 이상, 3000시간 이상
AI허브 ''한국어 방언 발화(경상도)'' 규모 — 경상도 전체(대구 단독 아님)
조용한 환경에서 경상도 지역 2000명 이상의 10대 ~ 60대 의 연령별 화자가 발화한 3000 시간 이상의 음성 데이터와 맵핑 된 담화 텍스트 말뭉치

방언-표준어 대응쌍 전사 50만건 이상
AI허브 ''한국어 방언 발화(경상도)'' — 사투리와 표준어가 짝지어진 전사 데이터
원본 방언 텍스트 및 방언에 대응하는 표준어 대응쌍을 포함하여 전사한 50 만건 이상 어절 데이터 셋', 339, '3fb60ebe9d06f3fb78cb053b9027227b', null, null),
('EMB-BLK-K07-AIHUB-119-02-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-02-01', array['CHK-K07-A1-003']::text[], array['d245213b19208a9d5004cd0b7d910054']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
신청 조건

내국인만 데이터 신청 가능
AI허브 ''한국어 방언 발화(경상도)'' 신청 조건
※ 내국인만 데이터 신청이 가능합니다.', 104, 'efd0243b1b5824cc5d0ab3479d6f3359', null, null),
('EMB-BLK-K07-AIHUB-119-03-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-03-01', array['CHK-K07-A1-004']::text[], array['41b87a5d57cd6efdbbb14d7c740719ba']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
버전 표

변경 이력: 1.0 최초 개방 2021-06-30, 1.4 비식별화 2026-07-22
AI허브 ''한국어 방언 발화(경상도)'' 최초 개방일과 최신 버전
버전 일자 변경내용 비고
1.4 2026-07-22 데이터 보완 개인정보 비식별화(변경)
1.0 2021-06-30 데이터 개방 데이터 최초 개방', 205, '3b226622ba17dffb486279dfce2de410', null, null),
('EMB-BLK-K07-AIHUB-119-04-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-04-01', array['CHK-K07-A1-005']::text[], array['313aad61b3c65130f7321f096ddb9218']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
소개

10대~60대 일상 대화 수집
AI허브 ''한국어 방언 발화(경상도)'' 내용 — 일상 대화 음성과 텍스트
경상도 방언을 사용하는 10대~60대의 일상 대화를 수집하여, 수집된 음성을 문자로 실시간 변환하고, 인공지능 학습이 가능한 JSON 형태의 학습 데이터 셋을 구축', 186, '7fc5ab841549861eb4db6a3ed39f1592', null, null),
('EMB-BLK-K07-AIHUB-119-04-02-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-04-02', array['CHK-K07-A1-007']::text[], array['88834871df961b3ca6d53f8eb38ffbb3']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
수집 대상

수집 지역 표기는 ''경상도지역''
AI허브 ''한국어 방언 발화(경상도)''의 지역 표기 — 시·도별(대구·경북·부산·경남) 구분이나 비율은 페이지에 없음
- 지역 (경상도지역)', 136, 'bb43e34f12f4b00d96bf90567a865734', null, null),
('EMB-BLK-K07-AIHUB-119-05-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-05-01', array['CHK-K07-A1-006']::text[], array['ae8cfc94c1d113e2b630b481924fbbc4']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
수행기관(참여)

참여 기관: 경북대학교산학협력단(데이터 구축 방법론)
AI허브 ''한국어 방언 발화(경상도)'' 수행기관 — 주관 솔트룩스, 경북대 산학협력단 참여
수행기관(주관) : 솔트룩스
경북대학교산학협력단
· 데이터 구축 방법론 개발', 166, 'fba51df212758b5e174e94d32b3e57a3', null, null),
('EMB-BLK-K07-AIHUB-119-06-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-06-01', array['CHK-K07-A1-008']::text[], array['e90c24d288dc3a680ea0d09bcd6aee6c']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
화자 정보 항목

화자 메타 정보: 출생지·주 성장지·현 거주지
데이터 안에 화자별 출생지·성장지·거주지가 들어 있음 — 내려받으면 대구 화자 비율을 직접 셀 수 있음
birthplace string Y 출생지
principal_residence string Y 주 성장지
current_residence string Y 현 거주지', 218, 'e203930d51e711cce26ccf0f12483c04', null, null),
('EMB-BLK-K07-AIHUB-119-07-01-01', 'SRC-K07-AIHUB-119', 'BLK-K07-AIHUB-119-07-01', array['CHK-K07-A1-009']::text[], array['dd5eb3b9ff36922cdd412a202aee16ac']::text[], 'approved', 'AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지
활용 분야

활용: 음성인식·대화 플랫폼, AI 스피커 등
AI허브 ''한국어 방언 발화(경상도)'' 활용 분야(페이지 설명)
인공지능 음성인식 플랫폼, 인공지능 대화 플랫폼 등에 주로 사용이 가능하며 관련된 제품 AI 스피커, 자율주행 차량, AI 기술 적용 가전제품등의 음성인식 기술이 적용되는 다양한 제품에 활용 가능.', 212, 'e040b5dfa3eb3149d5b37235965a0c1f', null, null),
('EMB-BLK-K07-AIHUB-119-MANUAL-01-01-01', 'SRC-K07-AIHUB-119-MANUAL', 'BLK-K07-AIHUB-119-MANUAL-01-01', array['CHK-K07-A1M-001']::text[], array['4b6ec1cb86d54a675cc696a538b06c4c']::text[], 'approved', '한국어 방언 발화 데이터(경상도) 데이터 설명서(PDF)
JSON 예시

설명서 예시: 출생지·주 성장지가 ''대구''인 화자
데이터 설명서의 JSON 예시에 대구 출생·성장 화자가 있음 — 대구 화자가 포함된다는 근거(예시 1건, 비율은 알 수 없음)
"birthplace": "대구",
"pricipal_residence": "대구",
"current_residence": "경북",', 214, 'ba86c9490565e18fc3dcb9f1081dc654', null, null),
('EMB-BLK-K07-AIHUB-119-MANUAL-02-01-01', 'SRC-K07-AIHUB-119-MANUAL', 'BLK-K07-AIHUB-119-MANUAL-02-01', array['CHK-K07-A1M-002']::text[], array['746805a44d3be6a964fc337be9a45743']::text[], 'approved', '한국어 방언 발화 데이터(경상도) 데이터 설명서(PDF)
화자별 분류방법

설명서: 화자 분류 지역은 ''경상도 지역''
화자 분류 기준 — 지역은 경상도 한 단위(시·도별 목표 인원 없음)
지역별 경상도 지역', 115, 'c3bc19a48b6534daf779347bec27244c', null, null),
('EMB-BLK-K07-AIHUB-71517-01-01-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-01-01', array['CHK-K07-A2-001']::text[], array['ac3c6988332763629dcec66e2c1f35f7']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
소개

50대 이상 발화자의 방언 음성(따라말하기·질문답하기·2인대화)
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 내용
강원도, 경상도 지역의 50대 이상 발화자가 발화한 따라말하기(정형), 질문답하기(비정형), 2인대화(비정형) 의 방언 발화 음성 데이터', 198, 'c939ce67539747e9b594a5b7237eaab2', null, null),
('EMB-BLK-K07-AIHUB-71517-02-01-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-02-01', array['CHK-K07-A2-002']::text[], array['ff5e37267a853dad144f5c745e63a7a4']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
데이터 구축 규모

경상도 1,202.9시간, 라벨 236,563건
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 경상도 분량 — 전체 2,004시간의 60%
지역 종류 데이터 형태 규모
경상도 원천 데이터 .wav 1,202.9시간 라벨링 데이터 .json 236,563건', 206, '70aeae707fe15edcf4de0091e85110ba', null, null),
('EMB-BLK-K07-AIHUB-71517-02-02-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-02-02', array['CHK-K07-A2-003']::text[], array['9c13a740d9532173b37c00ace4596522']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
구축년도·구축량

구축 2022년, 2,004시간
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 전체 규모(강원+경상)
데이터 구축년도/ 데이터 구축량 2022년/2,004시간', 151, 'e5a57b76ebe2fb800c20746817c22910', null, null),
('EMB-BLK-K07-AIHUB-71517-03-01-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-03-01', array['CHK-K07-A2-004']::text[], array['48b75944134435c900856eefc66cdf98']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
연령대 비율

경상도 화자 연령: 50대 7%, 60대 26%, 70대 50%, 80대 17%
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 연령대 비율(표의 오른쪽 숫자가 경상도)
구분 강원도 경상도
50대 21% 7%
60대 51% 26%
70대 22% 50%
80대 6% 17%', 211, 'afe5c7b62d9addde8bf765142495b768', null, null),
('EMB-BLK-K07-AIHUB-71517-03-02-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-03-02', array['CHK-K07-A2-005']::text[], array['839bc53d70801411db226b7fba0fde7d']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
성별 비율

경상도 화자 성별: 남성 21%, 여성 79%
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 성별 비율(오른쪽이 경상도)
구분 강원도 경상도
남성 28% 21%
여성 72% 79%', 160, 'ea8779ab3df834973f689fc0fb8cabbd', null, null),
('EMB-BLK-K07-AIHUB-71517-04-01-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-04-01', array['CHK-K07-A2-006']::text[], array['3f002e4826c49ec4d611ebc8630fb8d4']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
성능 지표 표

음성인식 CER 측정값 6.24%(기준 18%)
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 음성인식 글자 오류율(CER) — 강원·경상 전체 데이터 기준
번호 측정항목 AI TASK 학습모델 지표명 기준값 점수 측정값 점수
2 음성인식 Speech Recognition Conformer CER 18 % 6.24 %', 240, 'd29c9b1032ed092a209407a16e3e5819', null, null),
('EMB-BLK-K07-AIHUB-71517-05-01-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-05-01', array['CHK-K07-A2-007']::text[], array['3334377cfc2fef270f7fe32cd6158628']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
버전 표

변경 이력: 1.3 재개방 2025-09-22
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 최신 버전
버전 일자 변경내용 비고
1.3 2025-09-22 데이터 재개방', 153, '743089dd275a4ad3bba77b79b35cfee2', null, null),
('EMB-BLK-K07-AIHUB-71517-06-01-01', 'SRC-K07-AIHUB-71517', 'BLK-K07-AIHUB-71517-06-01', array['CHK-K07-A2-008']::text[], array['f4dff292c1d1645f6a2cbae4cd13cb96']::text[], 'approved', 'AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지
신청 조건

내국인만 데이터 신청 가능(중·노년층 방언)
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 신청 조건
※ 내국인만 데이터 신청이 가능합니다.', 138, '48f119b26f38cfb12115a69c76e51677', null, null),
('EMB-BLK-K07-AIHUB-71517-MANUAL-01-01-01', 'SRC-K07-AIHUB-71517-MANUAL', 'BLK-K07-AIHUB-71517-MANUAL-01-01', array['CHK-K07-A2M-001']::text[], array['3ccfd64807515f0d1ea7220e452baaaa']::text[], 'approved', '중노년층 방언 데이터 데이터설명서(HWP)
권역별 데이터 구축량(실제)

설명서: 경상도 1,202.9시간, 236,563건
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 설명서의 지역별 구축량 — 페이지 수치와 같음
• 강원도   801.4 시간, 142,374 건
• 경상도  1,202.9 시간, 236,563 건', 186, '661375bf1ac668ba3aa2e88761dd404d', null, null),
('EMB-BLK-K07-AIHUB-71517-MANUAL-02-01-01', 'SRC-K07-AIHUB-71517-MANUAL', 'BLK-K07-AIHUB-71517-MANUAL-02-01', array['CHK-K07-A2M-002']::text[], array['3ad4765e2675e0793a239497eccd53a7']::text[], 'approved', '중노년층 방언 데이터 데이터설명서(HWP)
데이터셋1 - (강원,경상)

설명서: 데이터셋1 - (강원,경상) 성별·연령 비율
설명서 수치는 강원·경상을 합친 데이터셋1 기준 — 경상도 단독 비율(페이지: 여성 79%)과 다른 숫자이므로 섞어 쓰지 말 것
데이터셋1 - (강원,경상)
여성 : 73.59%, 남성 : 26.41%
50대 : 12.56%, 60대 : 36.56%, 70대 : 39.31%, 80대 : 11.45%', 238, '4c67f68850ae07b285c56a649c7c6eff', null, null),
('EMB-BLK-K07-AIHUB-71517-MANUAL-03-01-01', 'SRC-K07-AIHUB-71517-MANUAL', 'BLK-K07-AIHUB-71517-MANUAL-03-01', array['CHK-K07-A2M-003']::text[], array['d0d85d343c4f7bd06db5040df7df2789']::text[], 'approved', '중노년층 방언 데이터 데이터설명서(HWP)
화자 정보 항목

라벨 항목: 거주 도, 거주 읍/군/시
AI허브 ''중·노년층 한국어 방언 데이터(강원도, 경상도)'' 라벨에 화자의 거주 도·시군 항목이 있음 — 내려받으면 대구 화자 여부를 확인할 수 있음
residenceProvince
string
Y
거주 도
2-5
residenceCity
number
Y
거주 읍/군/시', 207, '231e0a7a6b3c4b513bbb0643765cfe3f', null, null),
('EMB-BLK-K07-AIHUB-POLICY-01-01-01', 'SRC-K07-AIHUB-POLICY', 'BLK-K07-AIHUB-POLICY-01-01', array['CHK-K07-PO-001']::text[], array['7aa5980e77aead43dd6136535c29c1b6']::text[], 'approved', 'AI허브 이용정책
목적

영리·비영리 연구·개발 목적으로 활용 가능
AI허브 이용정책 — 영리 목적 연구·개발도 가능
본 AI데이터 등은 인공지능 기술 및 제품·서비스 발전을 위하여 구축하였으며, 지능형 제품・서비스, 챗봇 등 다양한 분야에서 영리적・비영리적 연구・개발 목적으로 활용할 수 있습니다.', 167, 'b3743100058033a67f20b4d1206805ff', null, null),
('EMB-BLK-K07-AIHUB-POLICY-01-02-01', 'SRC-K07-AIHUB-POLICY', 'BLK-K07-AIHUB-POLICY-01-02', array['CHK-K07-PO-002','CHK-K07-PO-003','CHK-K07-PO-004','CHK-K07-PO-005']::text[], array['48cd951d5459c851d72471387ef35636','3db4229baaa17b6f70ac166228bc822d','07063fbbf281f19073ea989ebe7b97c8','3fc54f5b43b0f9bff8de216b9d4545ba']::text[], 'approved', 'AI허브 이용정책
데이터 이용정책

판매 등 상업적 이용은 수행기관과 별도 협의
AI허브 데이터 상업 이용 조건
AI 허브에서 제공하는 AI 데이터셋의 판매 등 상업적 이용을 희망하는 경우 수행기관과 별도 협의가 필요합니다.

승인 없이 다른 법인·단체·개인에게 제공·양도·대여·판매 금지
AI허브 데이터 재배포 금지 조건
제공 받은 AI데이터 등을 수행기관 등과 한국지능정보사회진흥원의 승인을 받지 않은 다른 법인, 단체 또는 개인에게 열람하게 하거나 제공, 양도, 대여, 판매하여서는 안됩니다.

AI 학습모델의 학습용으로만 사용
AI허브 데이터 용도 제한 — 음성을 그대로 축제 콘텐츠로 틀거나 배포하는 용도는 해당하지 않음
본 AI데이터는 인공지능 학습모델의 학습용으로만 사용할 수 있습니다.

이용 시 NIA 사업 결과임을 밝힐 것
AI허브 데이터 출처 표시 의무
본 AI데이터 등을 이용할 때에는 반드시 한국지능정보사회진흥원의 사업결과임을 밝혀야 하며, 본 AI데이터 등을 이용한 2차적 저작물에도 동일하게 밝혀야 합니다.', 522, 'ef31be05fb7221177a317b542f7c7d3e', null, null),
('EMB-BLK-K07-ALCHERA-BLOG-01-01-01', 'SRC-K07-ALCHERA-BLOG', 'BLK-K07-ALCHERA-BLOG-01-01', array['CHK-K07-AL-001']::text[], array['59acdd6921f6411ba3637f187090f55c']::text[], 'reference_only', '"로컬 목소리 다 모았다" 지역 장벽 깨는 ''사투리 음성 데이터 구축''
서두

기업 블로그: 지역 방언은 문법·어휘·운율까지 다른 언어 자산
알체라 블로그(2026-05-22) — 일반론, 특정 사업·지역·규모 없음
한국의 각 지역은 고유한 방언 체계를 가지고 있으며, 이는 단순 발음 차이를 넘어 문법, 어휘, 그리고 운율까지 포함하는 풍부한 언어 자산입니다.', 202, '8e1ffbe24f8abbb058f422e660ed60f4', null, null),
('EMB-BLK-K07-CES-MENTORLENS-01-01-01', 'SRC-K07-CES-MENTORLENS', 'BLK-K07-CES-MENTORLENS-01-01', array['CHK-K07-CES-001']::text[], array['78928b39578b7fabd2a36e680454f877']::text[], 'reference_only', 'CES Innovation Awards 2026 — MentorLens(Persona AI)
수상작 페이지

CES 2026 공식: Persona AI 수상작은 MentorLens(AI·EdTech)
CES Innovation Awards 2026 공식 페이지 — Persona AI의 MentorLens(AI 튜터 안경)가 인공지능·에듀테크 2개 부문 Honoree. 사투리 음성인식 모델의 수상이 아님
2026 Honoree in Artificial Intelligence, EdTech', 274, 'abc0141ccd9fcebf430d2c5434d5e675', null, null),
('EMB-BLK-K07-INTERAI-DIALECT-01-01-01', 'SRC-K07-INTERAI-DIALECT', 'BLK-K07-INTERAI-DIALECT-01-01', array['CHK-K07-IA-001']::text[], array['5a2973742df7a0627c776b7aeaccdd4a']::text[], 'reference_only', 'InterAI 전국 사투리 번역기
서비스 소개

상용 웹 서비스: 6개 지역 사투리 양방향 번역(무료)
InterAI 전국 사투리 번역기(메타커뮤니케이션센터) — 전라도·경상북도·경상남도·충청도·강원도·제주도. 대구만 따로 고르는 항목은 없음. 무료 표기
6개 지역 사투리를 표준어와', 158, 'b08eb6b9015a9681b4d2e106c1670a0d', null, null),
('EMB-BLK-K07-MD-01-01-01', 'SRC-K07-MD', 'BLK-K07-MD-01-01', array['CHK-K07-MD-001','CHK-K07-MD-003']::text[], array['e915a17bbc3fd7d5c00f5b2ab4bc8942','52cc24fa8fa93dfb9dff41e413061c6d']::text[], 'internal', '07. AI·디지털 기술·데이터 (kimseunghee_07_AI디지털데이터.md)
3. 판정

판정: 경상권 공공 데이터 — 대구 자산 판정 불가
작성자 판정
07-01, 07-02: 경상권 공공 데이터 자산이나 **대구 화자 비율 미확인**으로 대구 자산 판정 불가

판정: 07-04는 기업 주장
작성자 판정
07-04: 기업 주장 → 정보 (근거로 쓰지 않음)', 205, '46ffcf1d1814940a5c4fc5301b519ec9', null, null),
('EMB-BLK-K07-MD-02-01-01', 'SRC-K07-MD', 'BLK-K07-MD-02-01', array['CHK-K07-MD-002']::text[], array['d092e096a77836f847f9667b18293bc6']::text[], 'internal', '07. AI·디지털 기술·데이터 (kimseunghee_07_AI디지털데이터.md)
0. 핵심 요약

소비자용 사투리 변환 상용 서비스 미확인
작성자: 미확보(2회 검색)
소비자용 사투리 변환·번역 상용 서비스는 **찾지 못함**', 128, '87605bcb150c2a002fa703ac6942537b', null, null),
('EMB-BLK-K07-MSIT-20210618-01-01-01', 'SRC-K07-MSIT-20210618', 'BLK-K07-MSIT-20210618-01-01', array['CHK-K07-MS-001']::text[], array['9319313e1f87b41ab3347dfa827dceb3']::text[], 'approved', '국민과 함께 채운 데이터댐 본격개방(보도자료 hwpx)
1문단

6월 18일부터 인공지능 학습용 데이터 170종(4억 8천만건) 개방
과기정통부·NIA가 2021년 6월 18일부터 AI허브에 170종(4억 8천만 건)을 개방한다고 발표
인공지능 학습용 데이터 170종(4억 8천만건)을
중심지(aihub.or.kr)를 통해 6월 18일부터 개방한다고 밝혔다.', 200, '67b2ecd38b099ebd10b56c7a74c91eaa', null, null),
('EMB-BLK-K07-MSIT-20210618-01-02-01', 'SRC-K07-MSIT-20210618', 'BLK-K07-MSIT-20210618-01-02', array['CHK-K07-MS-002','CHK-K07-MS-003']::text[], array['b1619a0923a22fcc546577c3490ac01d','c62c826e4403bf61771f47210051f40e']::text[], 'approved', '국민과 함께 채운 데이터댐 본격개방(보도자료 hwpx)
방언 데이터 문단

방언(경상·전라·충청·강원·제주) 발화 데이터 6월 30일 공개 예정
2021년 과기정통부 보도자료 — 방언 발화 데이터 공개 일정과 기대 효과
오는 6월 30일 공개를 앞두고 있는 한국어 방언(경상·전라·충청·강원·제주) 발화 데이터는 표준어에 비해 사투리를 잘 인식하지 못하던 음성 기반 인공지능(AI) 서비스의 문제점을 상당 부분 해결할 수 있을 것이다.

활용성 검토: 기존 서비스 인식률 12% 향상
방언 데이터를 쓴 기업의 평가(보도자료 인용, 어느 기업·어느 방언인지는 없음)
데이터 개방 전 활용성 검토 결과 “자연스러운 방언이 수집됨”, “기존 서비스의 인식률이 12% 향상됨” 등의 좋은 평가를 받기도 하였다.', 393, '139fdf9c863dc080dc6b5dd049524709', null, null),
('EMB-BLK-K07-MSIT-20210618-01-03-01', 'SRC-K07-MSIT-20210618', 'BLK-K07-MSIT-20210618-01-03', array['CHK-K07-MS-004']::text[], array['e1a9d50dc2e6923b765f56909c3b61c2']::text[], 'approved', '국민과 함께 채운 데이터댐 본격개방(보도자료 hwpx)
활용환경 문단

본인인증 한 번으로 데이터 접근·활용
AI허브 이용 절차(2021년 개편) — ''무료''라는 표현은 보도자료에 없음
본인인증 한 번만으로 데이터에 대한 접근 및 활용이 가능하도록 회원가입 시스템을 개선하고', 153, 'afff616f357df5f6d129bf86179cb355', null, null),
('EMB-BLK-K07-MSIT-20210618-02-01-01', 'SRC-K07-MSIT-20210618', 'BLK-K07-MSIT-20210618-02-01', array['CHK-K07-MS-005']::text[], array['944cd7372878ba45ae234a17c98eff99']::text[], 'approved', '국민과 함께 채운 데이터댐 본격개방(보도자료 hwpx)
구축 예시 표

방언 데이터 구축 참여: 솔트룩스·경북대 산학협력단 등 17개 기관
2020년 한국어 방언 데이터 구축에 참여한 기업·기관(5개 지역 합계)
솔트룩스, 경북대학교산학협력단, 인피닉, 제주국제자유도시개발센터, 나라지식정보 등 17개 기업·기관', 174, '410aac31b2ecebdf662b5df6b039f77e', null, null),
('EMB-BLK-K07-NEWS-DH-20201012-01-01-01', 'SRC-K07-NEWS-DH-20201012', 'BLK-K07-NEWS-DH-20201012-01-01', array['CHK-K07-DH-001']::text[], array['fc9fc922eeb39e5171bd5d3f9b04a3ae']::text[], 'reference_only', '"사투리를 표준어로"...울산대, 변환 프로그램 개발
교수 발언

기사: 명사, 부사, 용언만 변환할 수 있어 한계(옥철영 교수)
[문맥] 2020년 울산대 사투리 변환·퀴즈 프로그램을 다룬 기사의 교수 발언(05-07과 같은 기사). 학교 이름은 인용문 밖 기사 문맥
옥철영 교수는 “아직 명사, 부사, 용언만 변환할 수 있어 한계가 있지만, 사투리 문장 전체를 번역하는 최초 소프트웨어로 사투리 사용자와 표준어 사용자 간의 소통에 기여할 수 있을 것”이라고 소개했다.', 263, '24fb75751e1bdbec7efbab4e4bb1bb2e', null, null),
('EMB-BLK-K07-NEWS-HERALD-20260118-01-01-01', 'SRC-K07-NEWS-HERALD-20260118', 'BLK-K07-NEWS-HERALD-20260118-01-01', array['CHK-K07-HR-001']::text[], array['73f080c33ae39f17e12c1850a6d81a5e']::text[], 'reference_only', '페르소나AI, 소버린AI 위한 사투리인식 음성AI 모델 공개
모델 문단

기사: 사투리 13,200시간 학습(기업 주장)
페르소나AI 음성인식 모델 SSTT — 기업 발표를 옮긴 기사, 제3자 검증 없음
전체 학습량의 4분의 1 수준인 13,200시간을 사투리 데이터에 할애했다.', 156, 'ba18fb0476488b23aac2374878377b67', null, null),
('EMB-BLK-K07-NEWS-HERALD-20260118-01-02-01', 'SRC-K07-NEWS-HERALD-20260118', 'BLK-K07-NEWS-HERALD-20260118-01-02', array['CHK-K07-HR-002']::text[], array['9234b6c1d155a358487a22a176bc0072']::text[], 'reference_only', '페르소나AI, 소버린AI 위한 사투리인식 음성AI 모델 공개
회사 소개 문단

기사: CES 2026 혁신상 2년 연속 3관왕(기업 주장)
기사 문장 — CES 공식 페이지에서 확인되는 2026 수상작은 AI 튜터 안경 MentorLens(2개 부문)
최근에는 작년에 이어 CES 2026 혁신상을 수상하며 2년 연속 3관왕을 기록, 국제 무대에서도 기술 경쟁력을 입증했다.', 209, '0f19e350d597acdeb0257e16f6d10ba8', null, null),
('EMB-BLK-K07-NEWS-NSIS-20210618-01-01-01', 'SRC-K07-NEWS-NSIS-20210618', 'BLK-K07-NEWS-NSIS-20210618-01-01', array['CHK-K07-NS-001']::text[], array['abb7e6d41efb14dc2082a27be961bcc7']::text[], 'reference_only', '과기부, 인공지능 학습용 데이터 170종 오늘부터 본격 개방
방언 문단

기사: 30일 공개를 앞둔 방언 발화 데이터
뉴시스 2021-06-18 — 원 보도자료는 CHK-K07-MS-002
30일 공개를 앞둔 한국어 방언(경상·전라·충청·강원·제주) 발화 데이터는 표준어에 비해 사투리를 잘 인식하지 못하던 음성 기반 인공지능 서비스의 문제점을 상당 부분 해결할 수 있을 것으로 기대된다.', 217, '8e8a1303d19858006e610d09d741432d', null, null),
('EMB-BLK-K07-NEWS-TOMATO-20210618-01-01-01', 'SRC-K07-NEWS-TOMATO-20210618', 'BLK-K07-NEWS-TOMATO-20210618-01-01', array['CHK-K07-TM-001']::text[], array['026591008426568bc6b45c7499e33d0b']::text[], 'reference_only', '전국 사투리까지 담은 5억개 AI 학습용 데이터 개방
2문단

기사: 본인확인만 하면 누구나 다운로드
뉴스토마토 2021-06-18(제목은 ''5억개'', 본문은 4억8000만건)
본인확인만 하면 누구나 AI 학습용 데이터를 다운받을 수 있다.', 134, '23f623b6d0d21b12aa7cf158d0cc82b6', null, null),
('EMB-BLK-K07-NIKL-CORPUS-2021-01-01-01', 'SRC-K07-NIKL-CORPUS-2021', 'BLK-K07-NIKL-CORPUS-2021-01-01', array['CHK-K07-NK-001']::text[], array['5e6bfebc45281336b59bc814346c565b']::text[], 'approved', '국립국어원 지역어 말뭉치 2021(버전 1.0) 설명 문서(PDF)
내용

국립국어원 지역어 말뭉치 2021: 10개 지점 3세대 구술발화
모두의 말뭉치의 지역어 말뭉치 — 조사 지점 10곳에 대구는 없음(경북은 경주)
2021년 구술발화 조사결과(10개 지점 각 3세대의 제보자 조사)를 정리한 원시 말뭉치', 172, 'c26f3ed58b044565a96fddeeba999b4d', null, null),
('EMB-BLK-K07-NIKL-CORPUS-2021-01-02-01', 'SRC-K07-NIKL-CORPUS-2021', 'BLK-K07-NIKL-CORPUS-2021-01-02', array['CHK-K07-NK-002']::text[], array['855f65bbb0cde5a8fd2dcbea61188ce6']::text[], 'approved', '국립국어원 지역어 말뭉치 2021(버전 1.0) 설명 문서(PDF)
파일

국립국어원 지역어 말뭉치 2021: 파일 290 쌍, 총 27.4GB
국립국어원 지역어 말뭉치 2021 규모(JSON+WAV)
자료명: 국립국어원 지역어 말뭉치 2021
파일 수 및 크기: 파일 290 쌍(JSON과 음성), 총 27.4GB', 176, '3f9766129f409983ed17d9681b85971a', null, null),
('EMB-BLK-K07-PERSONA-NEWS-01-01-01', 'SRC-K07-PERSONA-NEWS', 'BLK-K07-PERSONA-NEWS-01-01', array['CHK-K07-PS-001']::text[], array['074e00f31f419164f94e7098cb0f96c9']::text[], 'reference_only', '페르소나AI, 소버린AI 위한 사투리인식 음성AI 모델 공개(회사 소식)
회사 소식

회사 소식: 4,000만 개 이상의 한국어 발화 데이터셋(약 5만 시간 이상) 학습(기업 주장)
페르소나AI 회사 누리집 소식(2026-06-04 게시) — 기업 주장
이번 모델은 4,000만 개 이상의 한국어 발화 데이터셋(약 5만 시간 이상 음성 데이터)을 학습해 압도적인 이해도를 갖췄다.', 212, 'abf083724e9ea67ccd0fc4e69b47bcd2', null, null),
('EMB-BLK-K07-TOOLNJOY-GS-01-01-01', 'SRC-K07-TOOLNJOY-GS', 'BLK-K07-TOOLNJOY-GS-01-01', array['CHK-K07-TJ-001']::text[], array['a0975904a1d5021e3845b8fd1a99e4ec']::text[], 'reference_only', '경상도 사투리 변환기(툴앤조이)
도구 설명

무료 웹 도구: 부산 말과 대구 말을 따로 두지 않음
툴앤조이 경상도 사투리 변환기 — 표준어↔경상도 변환, 부산·대구 말을 한 형태로 냄
부산 말과 대구 말을 따로 두지 않았습니다', 126, 'c33c285b3c7436a9a64e6330dc294006', null, null),
('EMB-BLK-K07-WIKIDOCS-195839-01-01-01', 'SRC-K07-WIKIDOCS-195839', 'BLK-K07-WIKIDOCS-195839-01-01', array['CHK-K07-WD-001']::text[], array['86dcf04ca87e613d57074ca4eb1aa244']::text[], 'reference_only', '사투리 번역 — 생성 AI 활용기: 챗GPT(ChatGPT)로 이런 일도 할 수 있다
서두

개인 실험: ChatGPT로 경상도 방언을 표준어로
위키독스 개인 저자의 실험(예문은 ''부산 말'')
ChatGPT를 활용해 경상도 방언을 표준어로 바꾸는 작업을 시도했다.', 147, '99581fdb7e7c7f64070e31903fec7bdd', null, null),
('EMB-BLK-K07-WIKIDOCS-195839-01-02-01', 'SRC-K07-WIKIDOCS-195839', 'BLK-K07-WIKIDOCS-195839-01-02', array['CHK-K07-WD-002']::text[], array['1582afa2df224325f2bffc3522153d22']::text[], 'reference_only', '사투리 번역 — 생성 AI 활용기: 챗GPT(ChatGPT)로 이런 일도 할 수 있다
퓨샷

개인 실험: 일반 대화는 잘 바꾸나 부정확할 때도 있음
퓨샷(예시를 몇 개 주는 방식) 결과에 대한 저자 평가(2023-04-25)
일반적인 대화는 서울말로 잘 바꿔준다.
데이터가 부족해서인지 변환 결과가 부정확할 때도 있다.', 178, '5073a16915c9ed91a1e6be0f7c34f2be', null, null),
('EMB-BLK-K07-WIKIDOCS-195839-01-03-01', 'SRC-K07-WIKIDOCS-195839', 'BLK-K07-WIKIDOCS-195839-01-03', array['CHK-K07-WD-003']::text[], array['50a2897debcf891750dfd398e90e3e8f']::text[], 'reference_only', '사투리 번역 — 생성 AI 활용기: 챗GPT(ChatGPT)로 이런 일도 할 수 있다
제로샷

개인 실험: CLOVA X는 나쁘지 않은 결과
예시 없이 시킨(제로샷) 경우: ChatGPT(GPT-4, 2023-12-30)는 좋지 않았고 CLOVA X(2023-12-31)는 나쁘지 않았다는 저자 평가
는 나쁘지 않은 결과를 낸다.', 184, 'e226a34e9a0b8ab78608c0227555a757', null, null)
on conflict (unit_id) do update set source_id = excluded.source_id, source_block_id = excluded.source_block_id,
  chunk_ids = excluded.chunk_ids, chunk_input_hashes = excluded.chunk_input_hashes,
  approval_status = excluded.approval_status, embed_text = excluded.embed_text, char_count = excluded.char_count,
  embed_text_hash = excluded.embed_text_hash, model = excluded.model, embedding = excluded.embedding;
commit;
