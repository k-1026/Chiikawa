-- 5번(kimseunghee_07) T2~T5·T7·T8 반영: 청크 적용 범위(applies_to) 6건, 근거 판정 2건. 제목·본문이 아니라 다시 임베딩 필요 없음
-- T10(CHK-K07-A1M-001 지역 경상)은 2026-12-02 21:08 07 패키지 재적재로 이미 반영됨
-- 실행 전 확인: 아래 6개 청크 applies_to 가 비어 있고, 두 근거 판정이 match 인지
update kb.knowledge_chunks set applies_to=$q$한국어 방언(경상·전라·충청·강원·제주) 발화데이터, 개방 전 활용성 검토 참여 기업의 평가$q$ where chunk_id='CHK-K07-MS-003';
update kb.knowledge_chunks set applies_to=$q$2021-06 기준$q$ where chunk_id='CHK-K07-MS-004';
update kb.knowledge_chunks set applies_to=$q$2020 한국어 방언 데이터 전체(5개 권역) 참여 기관$q$ where chunk_id='CHK-K07-MS-005';
update kb.knowledge_chunks set applies_to=$q$주관은 솔트룩스, 경북대는 참여 기관(비투엔·소리자바·코아인포메이션과 함께)$q$ where chunk_id='CHK-K07-A1-006';
update kb.knowledge_chunks set applies_to=$q$중·노년층 방언 데이터(강원·경상, 2022 구축) 화자$q$ where chunk_id='CHK-K07-A2-004';
update kb.knowledge_chunks set applies_to=$q$중·노년층 방언 데이터(강원·경상, 2022 구축) 화자$q$ where chunk_id='CHK-K07-A2-005';
update kb.evidence_links set verdict='faithful_summary', verdict_ko='의미를 유지한 요약', review_note=$q$보도자료에도 '무료'·'무상' 없음(전문 검색) — 삭제가 맞음. 다운로드는 인용문 뒤 각주('휴대전화 본인인증 후 활용승인 절차 없이 다운로드 가능')에 있음. 2021-06 기준이며 현재 AI허브는 내국인만 신청 가능(CHK-K07-A1-003)$q$ where link_id='EVL-K07-0703-03-02';
update kb.evidence_links set verdict='faithful_summary', verdict_ko='의미를 유지한 요약', review_note=$q$과기정통부 보도자료에도 같은 기관. 다만 이 칸은 한국어 방언 데이터 전체(5개 권역) 참여 기관이고 '주관'·'방법론' 표기는 없음 — 주관·역할은 CHK-K07-A1-006$q$ where link_id='EVL-K07-0701-03-02';
