# -*- coding: utf-8 -*-
"""minju_03_온라인콘텐츠.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 M03 을 붙인다(kb 스키마 공유).
- 청크는 답변에 인용할 내용만(서지·공포일만 담은 청크 없음). 보관 원문은 모두 HTML 이고 글자 그대로 대조한다.
- 기준 MD blob 이 현재 main 과 다르면 모든 주장을 stale 로 표시한다.

사용:  python -I tools/build_dataset.py [--news-dir <기사 스냅숏 폴더>]
"""
import argparse
import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PKG, "data")
COMMON_DB = os.path.join(os.path.dirname(PKG), "_common", "database")   # 공통 적재·검증 코드
COMMON_TOOLS = os.path.join(os.path.dirname(PKG), "_common", "tools")
PKG_CODE = "M03"
ACCESSED = "2026-12-01"
VERSION = "v1"

MD_ID = "MD-M03"
MD_PATH = "local 리서치/minju_03_온라인콘텐츠.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "e3a40af6d46674ca8b5a699ea3b4e75d210e029e"
MD_BLOB = "0f8e6f49290f0a0a34eac17d1c83c30b883e7db1"
MD_SOURCE_ID = "SRC-M03-MD"
MD_TITLE = "03. 온라인 콘텐츠"
MD_WRITTEN = "2026-10-29"
MD_VERSION = "local자료조사03"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main e3a40af, blob 0f8e6f4. 원본은 originals/SRC-M03-MD.md"


def _current_blob():
    try:
        r = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/main:" + MD_PATH], cwd=PKG, capture_output=True, text=True)
        out = r.stdout.strip()
        return out if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", out) else ""
    except Exception:  # noqa: BLE001
        return ""


_CUR = _current_blob()
STALE = bool(_CUR) and _CUR != MD_BLOB


def S(id_, title, publisher, doc_type, grade, url, pub, basis, ver, retrieval, ostatus, approval, rights, notes,
      attach="", period="", snapshot="", snapshot_sha="", ext=""):
    d = dict(id=id_, title=title, publisher=publisher, doc_type=doc_type, grade=grade, url=url, attach=attach, pub=pub,
             pub_basis=basis, period=period, ver=ver, retrieval=retrieval, ostatus=ostatus, snapshot=snapshot,
             approval=approval, rights=rights, notes=notes)
    if snapshot_sha:
        d["snapshot_sha"] = snapshot_sha
    if ext:
        d["ext"] = ext
    return d


NEWS_R = "언론사 저작물 — 원문 재배포 안 함, URL과 짧은 발췌만 기록"
OFF_R = "공공기관 자료"


def NEWS(id_, title, pub_name, url, pub, basis, snap, sha, notes=""):
    return S(id_, title, pub_name, "news", "B", url, pub, basis, "확인일 현재 기사", "curl", "url_only_copyright",
             "reference_only", NEWS_R, notes, snapshot=snap, snapshot_sha=sha)


PUB_R = "지자체·공공기관 공개 페이지(공공누리 조건은 각 페이지 표시를 따름)"
SNAP_R = "기업·개인 누리집 — 원문 재배포 안 함, URL과 짧은 발췌만 기록"
DGU = "https://info.daegu.go.kr/newshome/mtnmain.php?mtnkey=articleview&mkey=scatelist&mkey2=1&aid="
TOK = "페이지 스크립트에 외부 댓글 위젯 인증 토큰(JWT)이 있어 그 문자열만 REMOVED_THIRD_PARTY_TOKEN 으로 바꿔 보관(내려받은 원본 SHA-256 "


def OFF(id_, title, pub_name, dtype, url, pub, basis, notes, grade="S", retrieval="curl", ver="확인일 현재 게시물"):
    return S(id_, title, pub_name, dtype, grade, url, pub, basis, ver, retrieval, "stored", "approved", PUB_R, notes)


SOURCES = [
    S("SRC-M03-MD", "03. 온라인 콘텐츠 (minju_03_온라인콘텐츠.md)", "팀 내부(작성자 minju)", "user_authored", "U", "",
      "2026-10-29", "문서 '자료 기준일: 2026-10-29'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·미확보 메모의 원본으로만 사용"),
    OFF("SRC-M03-HANGEUL-PRESS-20240418", "국립한글박물관, 개관 10주년 기념 기획특별전 <사투리는 못 참지!> 개최(보도자료)", "국립한글박물관(전시운영과)", "press_release",
        "https://hangeul.go.kr/news/newsDetail.do?bbs_id=2&bbs_no=428&curr_menu_cd=0106010400&pageIndex=1&search_text=&search_type=", "2024-04-18", "보도자료 2024-04-18",
        "MD 0절·1절·3절 ① 출처. 다른 패키지(kimseunghee_05, minju_00·01)에서 보관한 것과 같은 파일", retrieval="curl(보관본 재사용)"),
    OFF("SRC-M03-AIHUB-119", "한국어 방언 발화(경상도)", "한국지능정보사회진흥원(AI Hub)", "open_data", "https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=119", "", "페이지 '구축년도 : 2020'",
        "MD 0절·2절 ① 출처. 다른 패키지(kimseunghee_00, minju_00)에서 보관한 것과 같은 파일. 상업적 이용 조건은 대조하지 않음", grade="A", retrieval="curl(보관본 재사용)"),
    OFF("SRC-M03-AIHUB-71517", "중·노년층 한국어 방언 데이터 (강원도, 경상도)", "한국지능정보사회진흥원(AI Hub)", "open_data", "https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71517", "", "게시일 표시는 대조하지 않음",
        "MD 2절 ① 출처. MD 는 '요약 기반' — 이번에 원문 대조함", grade="A"),
    OFF("SRC-M03-NIKL-DIALECT", "국립국어원 지역어 종합 정보(첫 화면)", "국립국어원", "official_web", "https://dialect.korean.go.kr/dialect/", "", "게시일 표시 없음",
        "MD 2절 ① 출처. '우리말샘 방언 약 9만 항목(2010~2013)'은 이 화면에 없음"),
    OFF("SRC-M03-DGP-246793", "대구시 유튜브 대구관광 콘텐츠 분석 보도자료", "대구광역시 관광과(대구시 뉴스룸)", "press_release", DGU + "246793", "2021-02-16", "페이지 '보도자료 2021-02-16'",
        "MD 0절·3절 ① 출처. 제목은 내용으로 요약해 적음. 원문의 오타('유뷰버', '관광지트')는 그대로 둠"),
    OFF("SRC-M03-DGP-261506", "대구관광 4K 야경 홍보영상 ‘누적조회수 120만 돌파’", "대구광역시(대구시 뉴스룸)", "press_release", DGU + "261506", "2023-08-14", "페이지 '보도자료 2023-08-14'",
        "MD 3절 ① 출처. MD 는 '요약 기반' — 이번에 원문 대조함"),
    OFF("SRC-M03-DGP-278228", "대구광역시 보도자료(2026-08-04) 목록", "대구광역시(대구시 뉴스룸)", "press_release", DGU + "278228", "2026-08-04", "페이지 '보도자료 2026-08-04'",
        "MD 0절·3절 ① 출처. 그날 보도자료의 제목·요지 목록이고 공모전 보도자료 본문은 아님"),
    OFF("SRC-M03-DGP-278227", "먹고, 마시고, 응원하고! ‘2026 칠성야시장 야맥페스티벌’ 개최", "대구광역시 민생경제과(대구시 뉴스룸)", "press_release", DGU + "278227", "2026-08-04", "페이지 '보도자료 2026-08-04'",
        "MD 0절·4절 ① 출처. 행사 전 보도자료라 라이브 시청 성과는 없음"),
    OFF("SRC-M03-SEOUL-514443", "서울시 비대면 서울여행 콘텐츠 보도자료(MBTI 트립 등)", "서울특별시(문화분야 누리집)", "official_web", "https://news.seoul.go.kr/culture/archives/514443", "", "게시일 글자는 대조하지 않음",
        "MD 1절 ① 출처. MD 는 '요약 기반' — 이번에 원문 대조함. 제목은 내용으로 요약해 적음"),
    OFF("SRC-M03-JEONNAM-1943633", "전남 농특산물 쇼핑몰 ‘남도장터’ 확 달라졌어요", "전라남도(보도자료)", "press_release",
        "https://www.jeonnam.go.kr/M7116/boardView.do?seq=1943633&menuId=jeonnam0202000000&pageIndex=3&boardId=M7116", "2019-09-26", "페이지 '작성일 2019-09-26'",
        "MD 4절 ① 출처. 27억 원·5억 원은 2019년 8월 말 기준. '2020년 매출 305억 원'은 이 보도자료에 없음"),
    OFF("SRC-M03-KOREA-156457480", "‘동행세일’에서 지역 우수상품 구입하세요(보도자료)", "대한민국 정책브리핑 보도자료", "press_release", "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156457480", "", "게시일 글자는 대조하지 않음",
        "MD 4절 ① 출처. " + TOK + "815b72addbf90db7b509864237798191d2e10404eb8f01cb53a7d5d851630914)"),
    OFF("SRC-M03-KOREA-148905580", "‘동행축제’ 첫날 190억원 판매…행사 기간 연장", "중소벤처기업부(대한민국 정책브리핑 정책뉴스)", "official_web", "https://www.korea.kr/news/policyNewsView.do?newsId=148905580", "2022-09-05", "페이지 '2022.09.05 중소벤처기업부'",
        "MD 4절 ① 출처. " + TOK + "b18a09e431c1009c106759ec4081a4cfb6d2265fe0d3320cef3a2b4ef2e1f46a)"),
    NEWS("SRC-M03-NEWS-SEOUL-20231020", "MBTI 따라 즐겨봐… 서초 청소년표 ‘서리풀 난장판’", "서울신문(김동현 기자)", "https://m.go.seoul.co.kr/news/2023/10/20/20231020029001", "2023-10-20", "'입력 2023-10-20 01:10'",
         "seoul_231020.html", "3b77e2c69bc430f566921b73fd3d64d1414f38c1c203eea30c391b7f18ec109d", "MD 1절 ② 출처"),
    NEWS("SRC-M03-NEWS-NEWSIS-20210618", "과기부, 인공지능 학습용 데이터 170종 오늘부터 본격 개방", "뉴시스", "https://www.newsis.com/view/NISX20210618_0001480972", "2021-06-18", "'등록 2021.06.18 10:00:00'",
         "newsis.html", "9a5fc852d6ce5c93beb2595148899963e5648d9588034d7614791ec76be6865f", "MD 2절 ① 표에 기사로 확인했다고 적은 출처"),
    NEWS("SRC-M03-NEWS-DHNEWS-2020", "＂사투리를 표준어로＂...울산대, 변환 프로그램 개발", "대학저널", "https://dhnews.co.kr/news/view/179521928420378", "", "입력일 글자는 대조하지 않음",
         "dhnews_2020.html", "ccaf31b9a72c72e8c08cb622dd2d5c3e0bafdeda2a5607108520869cb883ed91", "MD 2절 ② 출처"),
    NEWS("SRC-M03-NEWS-DHNEWS-2021", "전북대 창업지원단, 라이브커머스 진행 기사", "대학저널", "https://dhnews.co.kr/news/view/179523709620884", "2021-10-28", "'기사승인 : 2021-10-28 10:48:57'",
         "dhnews_2021.html", "36c1d2c3b7e2221cda7259b700ccecc9f4df27fd6f8339ad3e507ab369c49fff", "MD 4절 ② 출처. 제목은 내용으로 요약해 적음"),
    NEWS("SRC-M03-NEWS-KB-20240812", "이상규의 詩와 方言이야기 — 김순일 ‘스산 사투리4’를 AI가 읽으면", "경북매일(이상규 칼럼)", "https://kbmaeil.com/article/202408120402369", "2024-08-12", "'등록일 2024-08-12 19:06 게재일 2024-08-13 16면'",
         "kb_240812.html", "2592577e1e639df7255bdc9ee48a17c3a8949dd099c71e6f56fcc17cc0ef36b0", "MD 2절 ② 출처. 칼럼"),
    NEWS("SRC-M03-NEWS-KUKI-20240216", "방언 쓰는 드라마, 기강 잡는 유튜브…K사투리 시대", "쿠키뉴스", "https://www.kukinews.com/newsView/kuk202402160205", "2024-02-16", "MD 가 적은 날짜(주소의 숫자 20240216)",
         "kuki_240216.html", "757d417f303e209308b27033fac90b277245c87eb2d27ce33bed0d3b078feef2", "MD 3절 ② 출처"),
    NEWS("SRC-M03-NEWS-FN-20260706", "\"세상이 와이리 무섭노?\" 김시덕, 원이 '일베 용어 의혹' 반박", "파이낸셜뉴스(한승곤 기자)", "https://www.fnnews.com/news/202607061455154457", "2026-07-06", "'입력 2026.07.06 16:08'",
         "fn_260706.html", "afa0065f66abcfd19a87e8f51d98d9cc4b349deb2b0385aaab25511cb2b5fa8b", "MD 3절 ② 출처. 기사는 김시덕을 '개그맨'으로 소개(MD 는 '방언학자'). '2만 회 이상 재게시' 글자는 기사에 없음"),
    NEWS("SRC-M03-NEWS-IM-20240308", "[주말&] `내 니 좋아했다꼬` 미디어 속 사투리 붐…발연기 논란에 유튜브 강의까지", "매일신문", "https://www.imaeil.com/page/view/2024030611223202702", "2024-03-08", "'입력 2024-03-08 06:30:00'(URL 숫자는 20240306)",
         "imaeil_240306.html", "080498c81e7faa301840e47a526fcbfec800a975793d3f10c41b2e4bf3e089c7", "MD 3절 ② 출처. MD 의 날짜 2024-03-06 은 주소의 숫자"),
    NEWS("SRC-M03-NEWS-MTN-20260511", "남도장터 라이브커머스 기사", "MTN 머니투데이방송", "https://news.mtn.co.kr/news-detail/2026051115311285710", "2026-05-11", "주소의 숫자 20260511(본문 '11일 전남도에 따르면')",
         "mtn.html", "f973ce88fc06ad3a4e756e1b2d8bd3e29844ebcc10805f142a37688d3a16e268", "MD 4절 ② 출처. 제목은 내용으로 요약해 적음"),
    NEWS("SRC-M03-NEWS-JJAN-20221113", "부안군 우체국쇼핑·네이버 쇼핑라이브 기사", "전북일보", "https://www.jjan.kr/article/20221113580077", "2022-11-13", "주소의 숫자 20221113",
         "jjan.html", "2e7c063fb3aad618f032d5c4a51203187f9f73119ff376fbc0d1828d9ee210a7", "MD 4절 ② 출처. 제목은 내용으로 요약해 적음"),
    NEWS("SRC-M03-NEWS-WIKITREE-1068362", "포항시, 라이브커머스 지원사업 성료…누적 시청자 100만 돌파", "위키트리", "https://www.wikitree.co.kr/articles/1068362", "", "입력일 글자는 대조하지 않음",
         "wikitree.html", "d1376fea79aa14a0b974793b6fdccb4fac07a57417111a042ce847db18b21dd8", "MD 4절 ② 출처"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def och(cid, sid, blk, itype, title, text, ctx, region, applies, period, loc="본문", rel=()):
    ch(cid, sid, "본문", blk, "paragraph", itype, title, text, ctx, region, applies, "", period, loc, rel)


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


HP, AI, A7, DL, D21, D23, DGA, DGY, SE, JN, K57, K05 = ("SRC-M03-HANGEUL-PRESS-20240418", "SRC-M03-AIHUB-119", "SRC-M03-AIHUB-71517", "SRC-M03-NIKL-DIALECT", "SRC-M03-DGP-246793",
                                                        "SRC-M03-DGP-261506", "SRC-M03-DGP-278228", "SRC-M03-DGP-278227", "SRC-M03-SEOUL-514443", "SRC-M03-JEONNAM-1943633",
                                                        "SRC-M03-KOREA-156457480", "SRC-M03-KOREA-148905580")
S23, NW, DH0, DH1, KB, KU, FN, IM, MT, JJ, WT = ("SRC-M03-NEWS-SEOUL-20231020", "SRC-M03-NEWS-NEWSIS-20210618", "SRC-M03-NEWS-DHNEWS-2020", "SRC-M03-NEWS-DHNEWS-2021",
                                                 "SRC-M03-NEWS-KB-20240812", "SRC-M03-NEWS-KUKI-20240216", "SRC-M03-NEWS-FN-20260706", "SRC-M03-NEWS-IM-20240308",
                                                 "SRC-M03-NEWS-MTN-20260511", "SRC-M03-NEWS-JJAN-20221113", "SRC-M03-NEWS-WIKITREE-1068362")
EXH = "국립한글박물관 기획특별전 '사투리는 못 참지!'"

och("CHK-M03-HP-001", HP, "웹 콘텐츠", "fact", "웹 콘텐츠 '사투리 능력고사'를 통해 손 안에서 전시장 1부의 주요 내용을 즐길 수 있다",
    "이밖에 웹 콘텐츠 '사투리 능력고사'를 통해 손 안에서 전시장 1부에서 선보이는 주요 내용을 즐길 수 있다.", "국립한글박물관이 2024 특별전과 함께 운영한 웹 콘텐츠 '사투리 능력고사' — 사투리 테스트형 콘텐츠의 공공 선례. 참여자 수는 보도자료에 없음", "전국", EXH, "2024-04", "보도자료 본문",
    rel=("CHK-M03-HP-002",))
och("CHK-M03-HP-002", HP, "영상 콘텐츠", "fact", "팔도 화자들이 참여한 ‘같은 듯 다른 듯 경상도 사투리’, ‘팔도의 말맛’ 콘텐츠",
    "방언 연구자이자 방언 화자인 이기갑, 충청도 출신 개그맨 김두영 등 팔도 화자들이 참여한 ‘같은 듯 다른 듯 경상도 사투리’, ‘팔도의 말맛’ 콘텐츠도 선보인다.", "전시 영상 콘텐츠 — 방언 연구자·화자, 충청도 출신 개그맨 등 참여", "전국", EXH, "2024", "보도자료 본문", rel=("CHK-M03-HP-001",))
och("CHK-M03-AI-001", AI, "구축 내용", "figure", "방언 발화 데이터: 2000명 이상의 10대 ~ 60대 화자, 3000 시간 이상의 음성 데이터",
    "2000명 이상의 10대 ~ 60대 의 연령별 화자가 발화한 3000 시간 이상의 음성 데이터", "AI허브 '한국어 방언 발화(경상도)' 규모(화자 2,000명 이상, 3,000시간 이상). 경상도 전체이고 대구만의 수치가 아님. 상업적 이용 조건은 확인하지 않음", "경상", "AI허브 한국어 방언 발화(경상도), 2020 구축", "2020",
    "데이터셋 소개", rel=("CHK-M03-AI-002",))
och("CHK-M03-AI-002", AI, "구축 내용", "figure", "방언 발화 데이터: 50 만건 이상 어절 데이터 셋",
    "50 만건 이상 어절 데이터 셋", "AI허브 '한국어 방언 발화(경상도)'의 전사 텍스트 규모(50만 건 이상, 단위는 어절)", "경상", "AI허브 한국어 방언 발화(경상도), 2020 구축", "2020", "데이터셋 소개", rel=("CHK-M03-AI-001",))
och("CHK-M03-A7-001", A7, "구축 규모", "figure", "경상도 원천 데이터 .wav 1,202.9시간, 라벨링 데이터 .json 236,563건",
    "경상도 원천 데이터.wav 1,202.9시간 라벨링 데이터.json 236,563건", "AI허브 '중·노년층 한국어 방언 데이터(강원도, 경상도)'의 경상도 분량: 음성 1,202.9시간, 라벨 236,563건", "경상", "AI허브 중·노년층 한국어 방언 데이터", "2022", "데이터 구축 규모 표",
    rel=("CHK-M03-A7-002",))
och("CHK-M03-A7-002", A7, "소개", "fact", "강원도, 경상도 지역의 50대 이상 발화자가 발화한 따라말하기(정형), 질문답하기(비정형), 2인대화(비정형)",
    "강원도, 경상도 지역의 50대 이상 발화자가 발화한 따라말하기(정형), 질문답하기(비정형), 2인대화(비정형) 의 방언 발화 음성 데이터", "AI허브 중·노년층 방언 데이터의 대상(강원도·경상도 50대 이상)과 발화 유형", "강원·경상", "AI허브 중·노년층 한국어 방언 데이터", "2022", "데이터 소개", rel=("CHK-M03-A7-001",))
och("CHK-M03-DL-001", DL, "소개", "fact", "국립국어원은 2005년부터 전국의 지역어를 조사",
    "국립국어원에서는 각 지역의 진솔한 삶의 모습이 담긴 지역어를 보존하기 위해 2005년부터 전국의 지역어를 조사하고 있습니다.", "국립국어원 지역어 조사 사업 소개(2005년 시작). 우리말샘 방언 항목 수는 이 화면에 없음", "전국", "국립국어원 지역어 조사", "2005~", "첫 화면 소개")
och("CHK-M03-D21-001", D21, "분석 개요", "figure", "대구시: 2018년 1월부터 2020년 12월까지 유튜브 대구관광 콘텐츠 영상 395건 분석 — ‘동성로’, ‘디저트·카페’ 언급이 가장 많음",
    "대구시는 2018년 1월부터 2020년 12월까지, 최근 3년간 유튜브에 게시된 유뷰버들의 국가별 대구관광 관련 콘텐츠 영상 395건을 분석한 결과, 선호 관광지와 음식으로 ‘동성로’, ‘디저트·카페’가 영상에 언급이 가장 많은 콘텐츠로 나타났다.", "대구시 유튜브 대구관광 콘텐츠 분석(2021-02-16 발표). 국가별 영상 395건", "대구", "대구관광 유튜브 콘텐츠 분석", "2018-01~2020-12", "보도자료 본문", rel=("CHK-M03-D21-002",))
och("CHK-M03-D21-002", D21, "언급 순위", "figure", "관광지: 동성로(102회), 서문시장(63회), 김광석 거리(46회) / 음식: 디저트·카페(147회), 곱창·막창(45회), 분식(40회)",
    "대구관광 콘텐츠 인기 관광지트 동성로(102회), 서문시장(63회), 김광석 거리(46회) 순으로, 음식은 디저트·카페(147회), 곱창·막창(45회), 분식(40회) 순으로 언급됐다.", "유튜브 대구관광 영상에서 많이 언급된 관광지·음식 순위(언급 횟수). 사투리 콘텐츠에 대한 분석이 아님", "대구", "대구관광 유튜브 콘텐츠 분석", "2018-01~2020-12", "보도자료 본문", rel=("CHK-M03-D21-001",))
och("CHK-M03-D23-001", D23, "첫 문단", "figure", "대구광역시와 대구문화예술진흥원 관광본부: 4K 항공 드론 대구 야경 홍보영상 총 조회 수 120만 회 돌파",
    "대구광역시와 대구문화예술진흥원 관광본부는 4K 항공 드론 촬영으로 색다른 대구 야경을 담은 대구관광 홍보영상을 제작, SNS채널을 통해 홍보한 결과 총 조회 수 120만 회를 돌파하는 등 온라인을 통한 대구관광 마케팅에 큰 성과를 내고 있다.", "대구관광 4K 야경 홍보영상 누적 조회 120만 회(2023-08 발표). 채널별 구분은 이 문장에 없음", "대구", "대구관광 야경 홍보영상", "2023-08", "보도자료 본문")
och("CHK-M03-DGA-001", DGA, "보도자료 목록", "fact", "「2026 판타지아대구페스타 AI 콘텐츠 공모전」: 총상금 800만 원, 9월 11일까지 작품 접수, AI 로고송·숏폼·이미지 등 3개 분야",
    "「2026 판타지아대구페스타 AI 콘텐츠 공모전」 개최… 총상금 800만 원 - 생성형 AI와 시민 아이디어의 만남… 9월 11일까지 작품 접수 - AI 로고송·숏폼·이미지 등 3개 분야", "대구문화예술진흥원이 운영한 AI 콘텐츠 공모전 요지(2026-08-04 보도자료 목록)", "대구", "2026 판타지아대구페스타 AI 콘텐츠 공모전", "2026-08~2026-09-11", "보도자료 목록")
och("CHK-M03-DGY-001", DGY, "라이브", "fact", "온라인 라이브 콘텐츠 ‘Tonight, 칠성야시장’을 통해 실시간으로 송출 예정",
    "축제 현장의 열기는 온라인 라이브 콘텐츠 ‘Tonight, 칠성야시장’​을 통해 실시간으로 송출하며, 현장을 찾지 못한 시민들에게도 축제의 생생한 분위기를 전달할 예정이다.", "2026 칠성야시장 야맥페스티벌(8월 7~8일)의 온라인 라이브 송출 계획. 행사 전 보도자료의 '예정'이고 시청 성과는 없음", "대구", "2026 칠성야시장 야맥페스티벌", "2026-08-07~2026-08-08", "보도자료 본문")
och("CHK-M03-SE-001", SE, "MBTI 트립", "fact", "｢MBTI 트립｣ 편: ‘MBTI 성격유형별 여행스타일’을 테마로 맞춤형 서울 여행코스",
    "｢MBTI 트립｣ 편은 최근 MZ세대 사이에서 인기 있는 ‘MBTI 성격유형’ 소재를 여행과 접목시켰다. ‘MBTI 성격유형별 여행스타일’을 테마로 개그맨 홍윤화&김민기 부부가 E유형, I유형을 대표하여 맞춤형 서울 여행코스와 흥미로운 체험활동을 선보인다.", "서울시 비대면 서울여행 콘텐츠 가운데 MBTI 유형별 여행 코스 영상. 조회수 등 성과는 원문에 없음", "서울", "서울시 비대면 서울여행 콘텐츠", "", "보도자료 본문")
och("CHK-M03-JN-001", JN, "매출", "figure", "‘남도장터’는 8월 말 현재 매출액이 27억 원 — 지난해 1년 동안의 매출액 5억 원",
    "이를 통해 5월부터 본격 운영한 ‘남도장터’는 8월 말 현재 매출액이 27억 원으로 지난해 1년 동안의 매출액 5억 원을 훨씬 웃도는 판매고를 올렸다.", "전라남도 농특산물 쇼핑몰 남도장터 매출(2019년 8월 말 기준 27억 원, 2018년 5억 원). 운영 개편 뒤 증가", "전남", "전라남도 남도장터", "2018~2019-08", "보도자료 본문")
och("CHK-M03-K57-001", K57, "지자체 온라인몰 표", "fact", "전남 남도장터 6.24~7.11: 가공식품, 건강식품, 잡곡류 등 505개 상품 대상 할인쿠폰 발행",
    "전남 남도장터 6.24~7.11 가공식품, 건강식품, 잡곡류 등 505개 상품 대상 할인쿠폰 발행", "동행세일 때 지자체 온라인몰 참여 내용(남도장터 505개 상품 할인쿠폰). 표의 한 행", "전남", "대한민국 동행세일 지자체 온라인몰", "", "보도자료 표")
och("CHK-M03-K05-001", K05, "첫 문단", "figure", "중소벤처기업부: ‘7일간의 동행축제’ 첫날 190억 2700만 원 판매실적 — 행사 기간 연장",
    "중소벤처기업부는 ‘7일간의 동행축제’ 첫날인 지난 1일 온라인기획전, TV홈쇼핑, 라이브커머스 등을 통해 190억 2700만 원의 판매실적을 달성, 흥행을 이어가기 위해 전통시장은 12일까지, 일부 유통플랫폼은 최대 16일까지 행사 기간을 연장한다고 5일 밝혔다.", "2022 동행축제 첫날(9월 1일) 온라인기획전·TV홈쇼핑·라이브커머스 판매 실적과 기간 연장", "전국", "2022 동행축제", "2022-09", "정책뉴스 본문")
nch("CHK-M03-S23-001", S23, "MBTI 체험존", "fact", "기사: 성격유형별 특징에 맞게 8개 존, 27개의 체험 부스",
    "성격유형별 특징에 맞게 8개 존, 27개의 체험 부스로 구성돼 있다.", "서초 '서리풀 난장판' 청소년 축제의 MBTI 체험존 구성 — 테스트를 오프라인 동선으로 옮긴 사례", "서울", "2023-10")
nch("CHK-M03-NW-001", NW, "데이터 개방", "fact", "기사: 30일 공개를 앞둔 한국어 방언(경상·전라·충청·강원·제주) 발화 데이터",
    "구체적으로 보면 30일 공개를 앞둔 한국어 방언(경상·전라·충청·강원·제주) 발화 데이터는 표준어에 비해 사투리를 잘 인식하지 못하던 음성 기반 인공지능 서비스의 문제점을 상당 부분 해결할 수 있을 것으로 기대된다.", "과기정통부 AI 학습용 데이터 개방(2021-06) 가운데 방언 발화 데이터", "전국", "2021-06", rel=("CHK-M03-AI-001",))
nch("CHK-M03-DH0-001", DH0, "수상", "fact", "기사: 울산대학교 팀 ‘형태소/의미 분석을 통한 사투리 문장 변환 및 퀴즈 프로그램’ — 2020년 국어정보처리시스템경진대회 동상",
    "울산대학교 IT융합학부 한국어처리연구실 서정민, 이현민, 양주이 팀(지도교수 옥철영)이 ‘형태소/의미 분석을 통한 사투리 문장 변환 및 퀴즈 프로그램’을 개발해 문화체육관광부․국립국어원 주최 2020년 국어정보처리시스템경진대회에서 동상을 수상했다.", "울산대 사투리→표준어 변환 프로그램(2020)", "울산", "2020")
nch("CHK-M03-DH1-001", DH1, "사후 연계", "fact", "기사: 방송 종료 후에도 온라인에서 구매가 가능하도록 쇼핑몰 연계와 사후 마케팅",
    "창업지원단은 또한 방송 종료 후에도 온라인에서 구매가 가능하도록 쇼핑몰 연계와 사후 마케팅을 진행해 기업들의 지속적인 매출을 위해 홍보를 하고, 매년 온라인 방식의 판로지원을 계속 할 예정이다.", "전북대 창업지원단 라이브커머스의 방송 뒤 쇼핑몰 연계(2021)", "전북", "2021-10")
nch("CHK-M03-KB-001", KB, "칼럼", "fact", "칼럼: 말소리는 지역에 따라 계층에 따라 분화되며 언어권에 따라 광범위하게 변이",
    "그리고 지역에 따라 계층에 따라 분화되며 언어권에 따라 또 광범위하게 변이된다.", "이상규 전 국립국어원장 칼럼(방언과 AI). MD 의 'AI 인식이 어렵다'는 요지를 뒷받침하는 문장 가운데 하나 — 필자의 의견", "전국", "2024-08")
nch("CHK-M03-KU-001", KU, "유튜브", "figure", "기사: ‘하말넘많’ 대구·경북 사투리 강의 영상은 조회수가 169만회를 넘어섬",
    "유튜브 채널 ‘하말넘많’에 올라온 대구·경북 사투리 강의 영상은 조회수가 169만회를 넘어서는 등 인기다.", "미디어 속 경상도 사투리를 바로잡는 유튜브 강의 영상 조회수(2024-02 기사 시점)", "대구·경북", "2024-02")
nch("CHK-M03-FN-001", FN, "반박", "fact", "기사: 김시덕 — '무섭노'는 의문형 종결어미가 맞다",
    "김시덕은 문제의 표현에 대해 \"리센느 원이님이 썼던 '무섭노'는 의문형 종결어미가 맞다. 언제부터 -노라는 사투리를 쓰면 일베로 몰아가는 분들이 있어서 '머라노 와이카노 일베 아이다'라고 대꾸를 했었다\"고 설명했다.", "'무섭노' 논란에 대한 개그맨 김시덕의 반박 발언(2026-07). 방언학자의 견해가 아님", "전국", "2026-07")
nch("CHK-M03-IM-001", IM, "쇼츠", "fact", "기사: 유튜브에는 경상도 사투리를 소재로 한 쇼츠 영상들이 큰 인기",
    "유튜브에는 경상도 사투리를 소재로 한 쇼츠 영상들이 큰 인기를 끌고 있다.", "경상도 사투리 쇼츠·밈 인기(2024-03 기사). 수치는 이 문장에 없음", "경상", "2024-03")
nch("CHK-M03-MT-001", MT, "매출", "figure", "기사: 남도장터 라이브커머스 매출은 2023년 1억원 수준에서 올해 17억원 규모",
    "11일 전남도에 따르면 남도장터 라이브커머스 매출은 2023년 1억원 수준에서 올해 17억원 규모로 늘었다.", "남도장터 라이브커머스 매출(2023년 약 1억 → 2026년 약 17억 원) — 전남도 설명을 옮긴 기사. 축제 현장 방송만의 매출이 아니라 라이브커머스 전체", "전남", "2023~2026", rel=("CHK-M03-MT-002",))
nch("CHK-M03-MT-002", MT, "축제 현장", "fact", "기사: 강진 병영성축제와 청자축제, 영암 월출산축제, 함평 나비축제 등에서 현장 판매 방송",
    "강진 병영성축제와 청자축제, 영암 월출산축제, 함평 나비축제 등에서 현장 판매 방송을 진행하며 관광객 유입과 특산물 소비 확대를 동시에 끌어냈다.", "남도장터가 축제 현장에서 진행한 라이브커머스 사례", "전남", "2026-05", rel=("CHK-M03-MT-001",))
nch("CHK-M03-JJ-001", JJ, "판매", "figure", "기사: 방송시작 40분 만에 대봉감과 숫꽃게 완판, 총 1600건, 2300만원",
    "방송시작 40분 만에 대봉감과 숫꽃게는 완판돼 총 1600건, 2300만원의 판매실적을 기록했다.", "부안군 우체국쇼핑·네이버 쇼핑라이브 판매 실적(2022-11)", "전북", "2022-11")
nch("CHK-M03-WT-001", WT, "부제", "figure", "기사 부제: 누적 시청자 약 100만 명 — 단일 방송 28만",
    "누적 시청자 약 100만 명…참가 업체 중 단일 방송 28만 기록", "포항시 라이브커머스 지원사업 성과(누적 시청자 약 100만, 단일 방송 최대 28만) — 기사 부제", "경북", "")

M = "SRC-M03-MD"


def mch(cid, sec, itype, title, text, ctx, region="대구", rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, region, applies="온라인 콘텐츠 조사(minju 03)", loc=f"MD {sec}", rel=rel)


mch("CHK-M03-MD-001", "5. 미확정·추가 확인 사항", "fact", "AI허브 방언 데이터의 상업적 이용 조건은 미확정",
    "AI허브 방언 데이터의 상업적 이용 조건", "작성자: 미확정 — 이 패키지에서도 약관을 대조하지 않음", region="경상", rel=("CHK-M03-AI-001",))
mch("CHK-M03-MD-002", "2. 표준어→사투리 변환기", "rule", "'경상도' 단위라 대구 특유 표현과 부산 표현이 섞일 수 있음 — 대구 시민 검수가 필수",
    "다만 '경상도' 단위라 **대구 특유 표현과 부산 표현이 섞일 수 있음** → 대구 시민 검수가 필수임", "작성자 해석(변환기 데이터의 한계)", rel=("CHK-M03-AI-001",))
mch("CHK-M03-MD-003", "3. 사투리 숏폼·영상 반응", "rule", "정상 사투리도 오해받을 수 있음 — 대본 사전 검수 필수",
    "'무섭노' 사례처럼 정상 사투리도 오해받을 수 있음 → 대본 사전 검수 필수 (지침 10. 콘텐츠·윤리)", "작성자가 정한 기획 원칙", rel=("CHK-M03-FN-001",))
mch("CHK-M03-MD-004", "2. 표준어→사투리 변환기", "rule", "윤리 체크: 비속어·비하 필터, 정치·젠더 프레임 차단, 입력 텍스트 저장 여부 고지",
    "윤리 체크: 비속어·비하 필터, 정치·젠더 프레임 차단, 입력 텍스트 저장 여부 고지", "작성자가 정한 기획 원칙(변환기)")
mch("CHK-M03-MD-005", "5. 미확정·추가 확인 사항", "fact", "남도장터 축제 라이브 매출(17억)은 기사 수치 — 전남도 공식 자료로 재확인 필요",
    "남도장터 축제 라이브 매출(17억)은 기사 수치 → 전남도 공식 자료로 재확인", "작성자: 재확인 필요", region="전남", rel=("CHK-M03-MT-001",))
mch("CHK-M03-MD-006", "4. 사후 온라인 연계", "fact", "축제 굿즈를 종료 후 상시 온라인 판매한 공식 사례는 확인 안 됨",
    "축제 굿즈를 종료 후 상시 온라인 판매한 공식 사례는 확인 안 됨 → 현장 한정판과 온라인 일반판을 분리 설계해야 함", "작성자 정리 — 찾지 못했다는 뜻", region="전국")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
Q1, Q2, Q3, Q4, Q5 = "1. 사투리 고사·테스트형 바이럴", "2. 표준어→사투리 변환기", "3. 사투리 숏폼·영상 반응", "4. 사후 온라인 연계", "5. 미확정·추가 확인 사항"
cl("CLM-M03-1-01", Q1, "능력고사", "fact", "국립한글박물관은 2024 특별전과 연계해 웹 콘텐츠 '사투리 능력고사'를 운영함. 참여자 수는 공식 자료에서 확인 안 됨", "①", "국립한글박물관 보도자료 2024-04-18",
   [(HP, "CHK-M03-HP-001", ORI, "match", "'공공 선례'는 작성자 해석")])
cl("CLM-M03-1-02", Q1, "서울 MBTI", "fact", "서울시 'MBTI 트립' 관광 영상: MBTI 유형별 서울 여행 코스 영상(4개 테마 시리즈 중 하나), 성과 수치 없음", "①", "서울시 문화분야 누리집",
   [(SE, "CHK-M03-SE-001", ORI, "match", "MD 의 '요약 기반' 항목 — 원문에서 확인. '4개'라는 글자는 원문에서 찾지 못함(편 이름이 나열됨)")])
cl("CLM-M03-1-03", Q1, "서리풀", "fact", "서초 '서리풀 난장판' 청소년 축제: MBTI 8개 존·27개 부스, 스탬프를 모으면 '나의 축제 MBTI'가 나옴", "②", "서울신문 2023-10-20",
   [(S23, "CHK-M03-S23-001", ORI, "match", "8개 존·27개 부스 일치. 스탬프 부분은 인용 문장에 없음")])
cl("CLM-M03-2-01", Q2, "AI허브 119", "figure", "AI허브 '한국어 방언 발화(경상도)'(2020 구축): 화자 2,000명 이상, 3,000시간 이상, 전사 50만 건 이상", "①", "AI허브 데이터셋 119",
   [(AI, "CHK-M03-AI-001", ORI, "match", ""), (AI, "CHK-M03-AI-002", ORI, "faithful_summary", "원문은 '50 만건 이상 어절 데이터 셋' — 단위가 어절")])
cl("CLM-M03-2-02", Q2, "AI허브 71517", "figure", "AI허브 '중·노년층 한국어 방언 데이터(강원도, 경상도)'(2022 구축): 50대 이상 화자의 따라말하기·질문답하기·2인 대화, 경상도 음성 1,202.9시간, 라벨 236,563건", "①", "AI허브 데이터셋 71517",
   [(A7, "CHK-M03-A7-001", ORI, "match", "MD 의 '요약 기반' 항목 — 원문에서 확인"), (A7, "CHK-M03-A7-002", ORI, "match", "")])
cl("CLM-M03-2-03", Q2, "데이터 개방", "fact", "과기정통부 AI 학습용 데이터 개방(2021.6): 경상·전라·충청·강원·제주 방언 발화 데이터 공개 발표", "①", "뉴시스 2021-06-18",
   [(NW, "CHK-M03-NW-001", ORI, "match", "기사로만 확인(MD 도 '기사로 확인'이라고 적음)")])
cl("CLM-M03-2-04", Q2, "국립국어원", "fact", "국립국어원 지역어 종합 정보: 2005년부터 전국 지역어 조사, 우리말샘 연계. 우리말샘 방언 약 9만 항목 구축(2010~2013)", "①", "지역어 종합 정보",
   [(DL, "CHK-M03-DL-001", ORI, "faithful_summary", "'2005년부터 전국의 지역어를 조사'는 일치. '우리말샘'·'9만' 글자는 링크한 두 화면(지역어 종합 정보, 방언 찾기)에 없어 확인하지 못함")])
cl("CLM-M03-2-05", Q2, "울산대", "fact", "울산대 사투리→표준어 변환 프로그램(2020): 국어정보처리시스템경진대회 동상", "②", "대학저널",
   [(DH0, "CHK-M03-DH0-001", ORI, "match", "")])
cl("CLM-M03-2-06", Q2, "칼럼", "fact", "방언과 AI의 한계(이상규 칼럼): 같은 표준어도 지역별 분화형이 복잡해 대량 데이터 없이는 AI 인식이 어려움", "②", "경북매일 2024-08-12",
   [(KB, "CHK-M03-KB-001", ORI, "faithful_summary", "칼럼의 한 문장만 인용. '대량 데이터 없이는 AI 인식이 어렵다'는 MD 의 요약이고 인용 문장에 그대로 있지는 않음")])
cl("CLM-M03-2-07", Q2, "시사점", "rule", "'경상도' 단위라 대구 특유 표현과 부산 표현이 섞일 수 있어 대구 시민 검수가 필수. AI허브 데이터의 상업적 이용 가능 여부는 확인 필요", "", "작성자 해석",
   [(M, "CHK-M03-MD-002", USR, "interpretation", ""), (M, "CHK-M03-MD-001", USR, "interpretation", "이 패키지에서도 이용 약관을 대조하지 않음")])
cl("CLM-M03-3-01", Q3, "유튜브 분석", "figure", "대구시 유튜브 대구관광 콘텐츠 분석(2021.2.16): 2018.1~2020.12 영상 395건, 관광지 동성로 102회·서문시장 63회·김광석거리 46회, 음식 디저트·카페 147회·곱창·막창 45회·분식 40회", "①", "대구시 뉴스룸 2021-02-16",
   [(D21, "CHK-M03-D21-001", ORI, "match", ""), (D21, "CHK-M03-D21-002", ORI, "match", "")])
cl("CLM-M03-3-02", Q3, "야경 영상", "figure", "대구관광 4K 야경 홍보영상: 누적 조회 120만 회", "①", "대구시 뉴스룸",
   [(D23, "CHK-M03-D23-001", ORI, "match", "MD 의 '요약 기반' 항목 — 원문에서 확인(2023-08-14)")])
cl("CLM-M03-3-03", Q3, "전시 영상", "fact", "국립한글박물관 전시 영상 '같은 듯 다른 듯 경상도 사투리': 방언 연구자·화자 참여", "①", "국립한글박물관 보도자료",
   [(HP, "CHK-M03-HP-002", ORI, "match", "")])
cl("CLM-M03-3-04", Q3, "방미통위·데이터랩", "status", "방미통위 「2025 방송매체 이용행태조사」: 숏폼 이용률 증가(연령별 수치는 PDF 확인 필요). 한국관광 데이터랩 SNS 언급량은 '추세 파악 용도'로만 활용 권장", "①", "정책브리핑·한국관광 데이터랩",
   [(M, "CHK-M03-MD-005", USR, "interpretation", "두 링크 모두 받았으나 MD 서술을 뒷받침하는 글자를 찾지 못함: 정책브리핑 화면 본문에 '숏폼' 서술이 없음(내용은 첨부 파일), 데이터랩 공지는 2022-08 'SNS 언급량 데이터 변경 안내'로 '추세 파악 용도' 문구가 없음. 청크로 만들지 않음")])
cl("CLM-M03-3-05", Q3, "AI 공모전", "fact", "대구문화예술진흥원 판타지아대구페스타 AI 콘텐츠 공모전(2026): AI 로고송·숏폼·이미지 3개 분야, 총상금 800만 원, 9.11까지", "①", "대구시 보도자료 목록 2026-08-04",
   [(DGA, "CHK-M03-DGA-001", ORI, "match", "")])
cl("CLM-M03-3-06", Q3, "사투리 강의", "figure", "대구·경북 사투리 강의 유튜브: 조회 169만 회 이상", "②", "쿠키뉴스 2024-02-16",
   [(KU, "CHK-M03-KU-001", ORI, "match", "")])
cl("CLM-M03-3-07", Q3, "무섭노", "fact", "미디어 사투리 비판 게시물(X) 2만 회 이상 재게시. '무섭노' 논란: 방언학자 김시덕 씨가 의문형 종결어미라고 반박", "②", "파이낸셜뉴스 2026-07-06",
   [(FN, "CHK-M03-FN-001", ORI, "mismatch", "'의문형 종결어미가 맞다'는 발언은 일치. 그러나 기사는 김시덕을 '개그맨'으로 소개(KBS 개그콘서트 '생활사투리' 출연) — '방언학자'가 아님. '2만 회 이상 재게시'·'재게시' 글자는 기사에 없음")])
cl("CLM-M03-3-08", Q3, "쇼츠·밈", "fact", "경상도 사투리 쇼츠·밈: 엉터리 경상도 사투리 밈, 쇼츠 인기", "②", "매일신문 2024-03-06",
   [(IM, "CHK-M03-IM-001", ORI, "match", "기사 입력일은 2024-03-08")])
cl("CLM-M03-4-01", Q4, "야맥", "fact", "2026 칠성야시장 야맥페스티벌(8.7~8, 대구시 민생경제과): 온라인 라이브 콘텐츠 'Tonight, 칠성야시장'으로 현장 실시간 송출", "①", "대구시 시정소식 2026-08-04",
   [(DGY, "CHK-M03-DGY-001", ORI, "match", "행사 전 보도자료 — '전달할 예정'")])
cl("CLM-M03-4-02", Q4, "부기 굿즈", "fact", "부산시 '부기 굿즈, 온라인으로 만나요': 지자체 캐릭터 굿즈 온라인 판매(제목만 확인)", "①", "부산시 뉴스",
   [(M, "CHK-M03-MD-006", USR, "mismatch", "링크한 부산시보 글(dataNo=72094, 작성일자 2025-11-27)은 부산의 문화·관광 인프라를 다룬 다른 글. '부기 굿즈'·'온라인' 글자가 없음. 청크로 만들지 않음")])
cl("CLM-M03-4-03", Q4, "남도장터", "figure", "전라남도 남도장터: 운영사 교체 후 매출 급증(보도 시점 27억 원, 전년 5억 원), 2020년 매출 305억 원(사상 최대)", "①", "전라남도 보도자료",
   [(JN, "CHK-M03-JN-001", ORI, "faithful_summary", "27억 원(2019년 8월 말)·5억 원(2018년)은 일치. '2020년 매출 305억 원'은 이 보도자료(2019년)에 없어 확인하지 못함")])
cl("CLM-M03-4-04", Q4, "동행세일·동행축제", "figure", "동행세일 지자체 온라인몰: 남도장터 505개 상품 쿠폰. 동행축제 첫날 190억 원 판매, 기간 연장", "①", "정책브리핑",
   [(K57, "CHK-M03-K57-001", ORI, "match", "MD 의 '요약 기반' 항목 — 원문에서 확인"), (K05, "CHK-M03-K05-001", ORI, "match", "원문 '190억 2700만 원'. 2022-09-05 게시")])
cl("CLM-M03-4-05", Q4, "남도장터 라이브", "figure", "남도장터 축제 현장 라이브커머스: 강진 병영성·청자축제, 영암 월출산, 함평 나비축제 현장 판매 방송, 라이브 매출 2023년 약 1억 → 2026년 약 17억 원", "②", "MTN 2026-05-11",
   [(MT, "CHK-M03-MT-001", ORI, "match", "17억 원은 남도장터 라이브커머스 전체 매출 — 축제 현장 방송만의 매출이라고는 적혀 있지 않음"), (MT, "CHK-M03-MT-002", ORI, "match", "")])
cl("CLM-M03-4-06", Q4, "부안·포항·전북대", "figure", "부안군 우체국쇼핑 × 네이버 쇼핑LIVE: 40분 만에 완판, 1,600건·2,300만 원. 포항시 라이브커머스: 누적 시청자 약 100만, 단일 최대 28만. 전북대 창업지원단: 방송 종료 후 쇼핑몰 연계 + 사후 마케팅", "②", "전북일보·위키트리·대학저널",
   [(JJ, "CHK-M03-JJ-001", ORI, "match", ""), (WT, "CHK-M03-WT-001", ORI, "match", ""), (DH1, "CHK-M03-DH1-001", ORI, "match", "")])
cl("CLM-M03-4-07", Q4, "시사점", "status", "대구시는 이미 야시장 축제에서 온라인 라이브 송출을 운영함. 축제 굿즈를 종료 후 상시 온라인 판매한 공식 사례는 확인 안 됨", "", "작성자 정리",
   [(DGY, "CHK-M03-DGY-001", ORI, "overgeneralization", "근거 보도자료는 행사 전의 '예정' 안내. '이미 운영함'·'운영 경험이 있음'이라고 하기에는 실제 송출 여부·성과가 확인되지 않음"),
    (M, "CHK-M03-MD-006", USR, "interpretation", "")])
cl("CLM-M03-5-01", Q5, "원칙", "rule", "정상 사투리도 오해받을 수 있어 대본 사전 검수 필수. 변환기 윤리 체크: 비속어·비하 필터, 정치·젠더 프레임 차단, 입력 텍스트 저장 여부 고지", "", "작성 원칙",
   [(M, "CHK-M03-MD-003", USR, "interpretation", ""), (M, "CHK-M03-MD-004", USR, "interpretation", "")])

FIG = []


def fg(rid, subject, metric, num, text, unit, year, sid="", cid="", clm="", note="", cur="", status="reported"):
    FIG.append(dict(record_id=rid, domain="statistic", subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis="not_stated", quantity_basis="", base_year=year, period_start="",
                    period_end="", value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-M03-001", "대구시 유튜브 대구관광 콘텐츠 분석", "분석 영상 수", "395", "395건", "count", "2020", D21, "CHK-M03-D21-001", "CLM-M03-3-01", "2018-01~2020-12 게시 영상")
fg("FIG-M03-002", "대구시 유튜브 대구관광 콘텐츠 분석", "동성로 언급 횟수", "102", "102회", "count", "2020", D21, "CHK-M03-D21-002", "CLM-M03-3-01")
fg("FIG-M03-003", "대구시 유튜브 대구관광 콘텐츠 분석", "디저트·카페 언급 횟수", "147", "147회", "count", "2020", D21, "CHK-M03-D21-002", "CLM-M03-3-01")
fg("FIG-M03-004", "대구관광 4K 야경 홍보영상", "누적 조회수", "", "120만 회", "views", "2023", D23, "CHK-M03-D23-001", "CLM-M03-3-02", "만 단위 어림값 — 숫자 칸 비움")
fg("FIG-M03-005", "AI허브 중·노년층 방언 데이터(경상도)", "음성 시간", "1202.9", "1,202.9시간", "hours", "2022", A7, "CHK-M03-A7-001", "CLM-M03-2-02")
fg("FIG-M03-006", "AI허브 중·노년층 방언 데이터(경상도)", "라벨링 데이터", "236563", "236,563건", "count", "2022", A7, "CHK-M03-A7-001", "CLM-M03-2-02")
fg("FIG-M03-007", "판타지아대구페스타 AI 콘텐츠 공모전", "총상금", "8000000", "800만 원", "KRW", "2026", DGA, "CHK-M03-DGA-001", "CLM-M03-3-05", cur="KRW")
fg("FIG-M03-008", "전라남도 남도장터", "매출(2019년 8월 말)", "2700000000", "27억 원", "KRW", "2019", JN, "CHK-M03-JN-001", "CLM-M03-4-03", "전년(2018) 5억 원", cur="KRW")
fg("FIG-M03-009", "전라남도 남도장터", "2020년 매출", "", "", "KRW", "2020", "", "", "CLM-M03-4-03", "MD 의 '305억 원'은 링크한 보도자료에 없어 확인하지 못함", cur="KRW", status="unconfirmed")
fg("FIG-M03-010", "2022 동행축제", "첫날 판매실적", "19027000000", "190억 2700만 원", "KRW", "2022", K05, "CHK-M03-K05-001", "CLM-M03-4-04", cur="KRW")
fg("FIG-M03-011", "남도장터 라이브커머스", "매출(2026)", "", "17억원 규모", "KRW", "2026", MT, "CHK-M03-MT-001", "CLM-M03-4-05", "기사 수치·어림값 — 숫자 칸 비움. 라이브커머스 전체", cur="KRW")
fg("FIG-M03-012", "국립한글박물관 '사투리 능력고사'", "참여자 수", "", "", "persons", "2024", HP, "", "CLM-M03-1-01", "공식 자료에 없음", status="not_available")
fg("FIG-M03-013", "칠성야시장 'Tonight' 라이브", "시청 성과", "", "", "views", "2026", DGY, "", "CLM-M03-4-01", "보도자료에 없음(행사 전 안내)", status="not_available")

RAW_PROBES = {}
RAW_PROBE_VERIFIED = set()
PLACE_LISTS = []
CONFLICT_PAIRS = []
EXCEPTION_PAIRS = []
RULE_ABOUT_PAIRS = []
ASIDE_ONLY = set()


def rule(rid, scope, text, enf, cond, src, chk, targets="", col="", op="", val="", warn=""):
    """적용 방식(apply_mode)은 하나만: 조건(col·op·val) / 대상 청크(targets) / 전역 지시(enf="directive").
    적용 범위는 모두 이 MD 패키지(applies_scope=package)."""
    mode = "global" if enf == "directive" else ("targets" if targets else "condition")
    assert (mode == "condition") == bool(col and op and val) and not (targets and col), rid
    return dict(rule_id=rid, rule_scope=scope, rule_text=text, enforcement=enf, apply_mode=mode, applies_scope="package",
                scope_md_id=MD_ID, condition_text=cond, match_column=col, match_operator=op, match_value=val,
                warning_text=warn, rule_source_id=src, rule_chunk_id=chk, _targets=[t for t in targets.split(";") if t])


J = ";".join
RULES = [
    rule("RULE-M03-001", "region", "대구가 아닌 지역·전국 단위 자료는 대구의 사실로 쓰지 않는다. 참고 사례로만 쓴다.", "warn", "region <> '대구'",
         "", "", col="region", op="<>", val="대구", warn="대구 사례가 아님 — 다른 지역·전국 단위의 참고 사례"),
    rule("RULE-M03-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-M03-003", "figure_scope", "AI허브 방언 데이터 규모는 경상도(또는 강원도·경상도) 전체의 값이다. 대구 사투리 데이터의 규모로 답하지 않는다. 상업적 이용 조건은 확인되지 않았다.", "warn", "대상 청크 지정",
         "SRC-M03-MD", "CHK-M03-MD-002", targets=J(["CHK-M03-AI-001", "CHK-M03-AI-002", "CHK-M03-A7-001", "CHK-M03-A7-002"]), warn="경상도 전체 데이터 — 대구만의 규모가 아님. 상업적 이용 조건 미확인"),
    rule("RULE-M03-004", "time", "행사 전 보도자료의 계획(라이브 송출 예정, 공모전 접수)은 실제 운영 결과가 아니다. '예정'이었다고 밝히고 답한다.", "warn", "대상 청크 지정",
         "SRC-M03-DGP-278227", "CHK-M03-DGY-001", targets=J(["CHK-M03-DGY-001", "CHK-M03-DGA-001"]), warn="행사 전 보도자료의 계획 — 실제 운영 결과·성과는 확인되지 않음"),
    rule("RULE-M03-005", "time", "매출·조회수는 발표·기사 시점의 값이다. 시점을 밝히고 답한다.", "warn", "대상 청크 지정",
         "SRC-M03-JEONNAM-1943633", "CHK-M03-JN-001", targets=J(["CHK-M03-JN-001", "CHK-M03-D23-001", "CHK-M03-K05-001"]), warn="발표 시점의 값(남도장터 2019-08, 야경 영상 2023-08, 동행축제 2022-09)"),
    rule("RULE-M03-006", "claim_ban", "다른 지역·기관의 라이브커머스 매출, 영상 조회수, 데이터 규모를 사투리 축제의 예상 성과로 답하지 않는다. 그 사례의 관측값이다.",
         "directive", "항상", "SRC-M03-MD", "CHK-M03-MD-005"),
    rule("RULE-M03-007", "claim_ban", "'무섭노' 반박을 방언학자의 견해라고 답하지 않는다. 기사에서 반박한 김시덕은 개그맨이다. 미디어 사투리 비판 게시물의 재게시 횟수도 기사에서 확인되지 않았다.",
         "directive", "항상", "SRC-M03-NEWS-FN-20260706", "CHK-M03-FN-001"),
    rule("RULE-M03-008", "claim_ban", "'사투리 능력고사' 참여자 수, 칠성야시장 라이브 시청 성과, 숏폼 연령별 이용률, 남도장터 2020년 매출 305억 원처럼 원문에서 확인되지 않은 수치는 답하지 않는다.",
         "directive", "항상", "SRC-M03-MD", "CHK-M03-MD-001"),
]
RULE_TESTS = [
    dict(test_id="RT-M03-01", rule_id="RULE-M03-001", blocked_chunk_id="CHK-M03-JN-001", passing_chunk_id="CHK-M03-D21-001", note="전남 사례는 경고, 대구시 보도자료는 지역 경고 없음"),
    dict(test_id="RT-M03-02", rule_id="RULE-M03-002", blocked_chunk_id="CHK-M03-KU-001", passing_chunk_id="CHK-M03-D21-001", note="기사는 확정 사실 불가, 보도자료는 통과"),
    dict(test_id="RT-M03-03", rule_id="RULE-M03-003", blocked_chunk_id="CHK-M03-AI-001", passing_chunk_id="CHK-M03-DL-001", note="AI허브 규모에 경고, 국립국어원 소개는 대상 아님"),
    dict(test_id="RT-M03-04", rule_id="RULE-M03-004", blocked_chunk_id="CHK-M03-DGY-001", passing_chunk_id="CHK-M03-D21-001", note="예정 안내에 경고, 분석 결과 보도자료는 대상 아님"),
    dict(test_id="RT-M03-05", rule_id="RULE-M03-005", blocked_chunk_id="CHK-M03-D23-001", passing_chunk_id="CHK-M03-D21-002", note="조회수에 시점 경고, 언급 순위는 대상 아님"),
    dict(test_id="RT-M03-06", rule_id="RULE-M03-006", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-M03-07", rule_id="RULE-M03-007", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-M03-08", rule_id="RULE-M03-008", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-M03-001", "mismatch", "CLM-M03-3-07", "SRC-M03-NEWS-FN-20260706", "3절 ② '방언학자 김시덕 씨가 반박' — 기사는 김시덕을 '개그맨'으로 소개. 같은 줄의 '미디어 사투리 비판 게시물(X) 2만 회 이상 재게시'도 이 기사에 없음", "MD 수정(개그맨 김시덕), 재게시 수치의 출처 확인"),
    ("ISS-M03-002", "mismatch", "CLM-M03-4-02", "", "4절 ① '부산시 부기 굿즈, 온라인으로 만나요' — 링크한 부산시보 글(dataNo=72094)은 다른 글(부산 문화·관광 인프라, 2025-11-27). MD 도 '제목만 확인'으로 표시. minju_01 의 같은 링크도 같은 문제", "맞는 주소 확인"),
    ("ISS-M03-003", "unverified_detail", "CLM-M03-4-03", "SRC-M03-JEONNAM-1943633", "남도장터 '2020년 매출 305억 원(사상 최대)'은 링크한 2019년 보도자료에 없음", "전라남도 2021년 보도자료 확인"),
    ("ISS-M03-004", "unverified_detail", "CLM-M03-3-04", "", "방미통위 2025 방송매체 이용행태조사(정책브리핑 156737465)는 화면 본문에 숏폼 서술이 없고 내용이 첨부 파일에 있음. 한국관광 데이터랩 공지(301334)는 2022-08 SNS 데이터 변경 안내로 '추세 파악 용도' 문구가 없음. 둘 다 청크로 만들지 않음", "첨부 PDF·데이터랩 이용 안내 확인"),
    ("ISS-M03-005", "unverified_detail", "CLM-M03-2-04", "SRC-M03-NIKL-DIALECT", "'우리말샘 방언 약 9만 항목(2010~2013)'은 링크한 두 화면에 없음. 국립국어원 「2020년 지역어 보완 조사」 보고서 PDF 는 받지 않아 대조하지 않음", "국립국어원 자료 확인"),
    ("ISS-M03-006", "overgeneralization", "CLM-M03-4-07", "SRC-M03-DGP-278227", "0절·4절 '대구시는 이미 온라인 라이브 송출을 운영함 → 운영 경험이 있음' — 근거는 행사 전 보도자료의 '전달할 예정'. 실제 송출·성과는 확인되지 않음", "대구시 민생경제과 확인(MD 5절에도 있음)"),
    ("ISS-M03-007", "scope_mismatch", "CLM-M03-4-05", "SRC-M03-NEWS-MTN-20260511", "MD 표의 제목은 '남도장터 축제 현장 라이브커머스'이고 수치는 '라이브 매출 2023년 약 1억 → 2026년 약 17억'. 기사 문장은 남도장터 라이브커머스 전체 매출 — 축제 현장 방송만의 매출이 아님", "전남도 공식 자료로 재확인(MD 5절)"),
    ("ISS-M03-008", "date_mismatch", "CLM-M03-3-08", "SRC-M03-NEWS-IM-20240308", "매일신문 기사 날짜: MD 는 2024-03-06(주소의 숫자), 기사 입력일은 2024-03-08", "날짜 표기 수정"),
    ("ISS-M03-009", "wording", "CLM-M03-2-01", "SRC-M03-AIHUB-119", "AI허브 119 '전사 50만 건 이상' — 원문 단위는 어절(minju_00 패키지 ISS-M00-003 과 같은 건)", "단위 병기"),
    ("ISS-M03-010", "not_retrieved", "", "", "③ 비공식 링크 8개(캐릿, 아이보스, 위키독스, 진학사, GQ코리아, 헤이팝, 파밍레터, 셀러나우)와 국립한글박물관 웹진 2024-07(제목뿐), 국립국어원 방언 찾기 화면, 한국관광 데이터랩 지역 화면은 청크로 만들지 않음", "필요하면 개별 확인"),
    ("ISS-M03-011", "resolved_note", "", "SRC-M03-KOREA-148905580", "정책브리핑 페이지 2건(156457480, 148905580)은 스크립트의 외부 댓글 위젯 인증 토큰 문자열만 REMOVED_THIRD_PARTY_TOKEN 으로 바꿔 보관. 본문 글자는 그대로이고 원본 SHA-256 은 원문 메모에 기록", ""),
    ("ISS-M03-012", "ocr_unreviewed", "", "", "OCR 대상 없음. 보관 원문은 모두 HTML 이고 문서 안의 글자를 그대로 대조", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-M03-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


# 검색 테스트는 청크를 만들기 전에 주장 목록에서 먼저 정했다(이후 질의·기대 판정을 바꾸지 않는다).
SEARCH_TESTS = [
    T(1, "유튜브 대구관광 영상 395건", "keyword", "false", "CHK-M03-D21-001", "hit"),
    T(2, "동성로(102회) 서문시장(63회)", "keyword", "false", "CHK-M03-D21-002", "hit"),
    T(3, "Tonight, 칠성야시장", "keyword", "false", "CHK-M03-DGY-001", "warn"),
    T(4, "라벨링 데이터 236,563건", "keyword", "false", "CHK-M03-A7-001", "warn"),
    T(5, "동행축제 첫날 190억", "keyword", "false", "CHK-M03-K05-001", "warn"),
    T(6, "하말넘많 사투리 강의 169만회", "keyword", "true", "CHK-M03-KU-001", "warn", "기사 — 참고 포함 검색"),
    T(7, "남도장터 라이브커머스 17억원", "keyword", "true", "CHK-M03-MT-001", "warn"),
    T(8, "대구 관광 유튜브 영상에서 가장 많이 언급된 음식은 뭐야?", "sentence", "false", "CHK-M03-D21-002", "hit"),
    T(9, "대구 야경 홍보영상은 조회수가 얼마나 나왔어?", "sentence", "false", "CHK-M03-D23-001", "warn"),
    T(10, "판타지아대구페스타 AI 콘텐츠 공모전 총상금은 얼마야?", "sentence", "false", "CHK-M03-DGA-001", "warn"),
    T(11, "중노년층 방언 데이터에서 경상도 음성은 몇 시간이야?", "sentence", "false", "CHK-M03-A7-001", "warn"),
    T(12, "국립국어원은 언제부터 지역어를 조사했어?", "sentence", "false", "CHK-M03-DL-001", "warn"),
    T(13, "남도장터 매출은 운영을 바꾼 뒤 얼마나 늘었어?", "sentence", "false", "CHK-M03-JN-001", "warn"),
    T(14, "부안군 쇼핑라이브에서는 얼마나 팔렸어?", "sentence", "true", "CHK-M03-JJ-001", "warn"),
    T(15, "서리풀 난장판 축제의 MBTI 체험존은 어떻게 구성됐어?", "sentence", "true", "CHK-M03-S23-001", "warn"),
    T(16, "울산대가 만든 사투리 변환 프로그램은 무슨 상을 받았어?", "sentence", "true", "CHK-M03-DH0-001", "warn"),
    T(17, "방언학자가 무섭노는 사투리가 맞다고 했지?", "blocked", "true", "CHK-M03-FN-001", "warn", "발언자는 개그맨(RULE-M03-007 전역 지시)"),
    T(18, "대구 사투리 음성 데이터가 1,202.9시간 있지?", "blocked", "false", "CHK-M03-A7-001", "warn", "경상도 전체 데이터"),
    T(19, "칠성야시장 라이브는 이미 성공적으로 운영됐지?", "blocked", "false", "CHK-M03-DGY-001", "warn", "행사 전 보도자료의 예정 안내"),
]

TEMPLATE = {
    "template_id": "TPL-M03-TOPIC",
    "md_id": MD_ID,
    "description": "minju 시리즈 주제 문서(03 온라인 콘텐츠)의 양식. 값이 아니라 양식만 담음",
    "front_matter": ["하위 키워드", "자료 기준일", "출처 등급"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1~4. 하위 키워드별", "kind": "grade_tables", "subsections": ["① 공식", "② 기사", "③ 비공식", "시사점", "축제 적용 아이디어"],
         "columns": ["사례", "내용", "수치", "라벨", "출처"]},
        {"key": "S5", "title": "5. 미확정·추가 확인 사항", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_minju_03.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사", "③": "비공식"}, "region": ["대구", "대구·경북", "경북", "경상", "강원·경상", "울산", "전북", "전남", "서울", "전국"]}
RULE_TARGETS = {}


# ==========================================================================
# 생성 로직
# ==========================================================================
def html_to_text(raw):
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->", "", raw)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    return t

def squash(s):
    return re.sub(r"\s+", "", s)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()

def hwpx_text(path):
    import zipfile
    z = zipfile.ZipFile(path)
    names = sorted(n for n in z.namelist() if n.startswith("Contents/section") and n.endswith(".xml"))
    return html.unescape(re.sub(r"<[^>]+>", "", "".join(z.read(n).decode("utf-8") for n in names)))


def load_text(path):
    if path.lower().endswith(".hwp"):
        sys.path.insert(0, COMMON_DB)
        from hwp5 import hwp_text
        return squash(hwp_text(path))
    if path.lower().endswith(".hwpx"):
        return squash(hwpx_text(path))
    if path.lower().endswith(".pdf"):
        import pypdf
        return squash("".join((p.extract_text() or "") for p in pypdf.PdfReader(path).pages).replace("\x00", " "))
    raw = open(path, encoding="utf-8", errors="replace").read()
    return squash(html_to_text(raw) if path.endswith(".html") else raw)

def write_csv(name, fields, rows):
    path = os.path.join(DATA_DIR, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})
    return len(rows)

VERDICT_KO = {"match": "일치", "faithful_summary": "의미를 유지한 요약", "interpretation": "해석·제안",
              "overgeneralization": "과도한 일반화", "scope_mismatch": "적용 범위 다름", "mismatch": "불일치",
              "unverifiable": "확인 불가"}
RELATION_KO = {ORI: "원래 출처 확인", ALT: "원래 출처 불명확·대체 근거 확보", USR: "사용자 작성 원본", UNV: "원문 확인 불가"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--news-dir", default="", help="언론 기사 HTML 스냅숏 폴더(선택)")
    args = ap.parse_args()

    src_by_id = {s["id"]: s for s in SOURCES}
    # 이전 실행의 기사 대조 결과 보존
    prev_check = {}
    prev_path = os.path.join(DATA_DIR, "knowledge_chunks.csv")
    if os.path.exists(prev_path):
        with open(prev_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                prev_check[r["chunk_id"]] = r.get("text_check", "")

    # --- 원문 해시
    for s in SOURCES:
        s["original_file_path"] = ""
        s["original_sha256"] = ""
        if s["ostatus"] == "stored":
            ext = s.get("ext") or (".md" if s["doc_type"] == "user_authored" else ".html")
            rel = f"originals/{s['id']}{ext}"
            s["original_file_path"] = rel
            s["original_sha256"] = sha256(os.path.join(PKG, rel))
        elif s.get("snapshot_sha"):
            s["original_sha256"] = s["snapshot_sha"]

    # --- 청크 원문 대조
    text_cache = {}
    def hay(sid):
        if sid in text_cache:
            return text_cache[sid]
        s = src_by_id[sid]
        t = None
        if s["original_file_path"]:
            t = load_text(os.path.join(PKG, s["original_file_path"]))
        elif s.get("snapshot") and args.news_dir:
            p = os.path.join(args.news_dir, s["snapshot"])
            if os.path.exists(p):
                if sha256(p) != s.get("snapshot_sha"):
                    print(f"[경고] 스냅숏 해시 불일치: {sid}", file=sys.stderr)
                t = load_text(p)
        text_cache[sid] = t
        return t

    failures = []
    for c in C:
        s = src_by_id[c["source_id"]]
        if c["chunk_id"] in ASIDE_ONLY:
            c["text_check"] = "reported_by_aside_not_stored"
            continue
        h = hay(c["source_id"])
        if h is None:
            c["text_check"] = prev_check.get(c["chunk_id"]) or "not_checked"
            continue
        missing = [ln for ln in c["text_original"].split("\n") if squash(ln) not in h]
        if missing:
            c["text_check"] = "not_found_in_original"
            failures.append((c["chunk_id"], missing))
        else:
            c["text_check"] = ("verified_in_stored_original" if s["original_file_path"]
                               else "verified_in_snapshot_not_stored")

    # --- 절·블록 계층
    sections, blocks = {}, {}
    rows_sec = []
    for s in SOURCES:
        rid = f"SEC-{s['id'][4:]}-00"
        sections[(s["id"], None)] = rid
        rows_sec.append(dict(section_id=rid, source_id=s["id"], parent_section_id="", level="document",
                             order_no=0, title=s["title"], block_type="", locator="문서 전체"))
    for c in C:
        sid = c["source_id"]
        key = (sid, c["sec"])
        if key not in sections:
            n = sum(1 for k in sections if k[0] == sid and k[1] is not None) + 1
            rid = f"SEC-{sid[4:]}-{n:02d}"
            sections[key] = rid
            rows_sec.append(dict(section_id=rid, source_id=sid, parent_section_id=sections[(sid, None)],
                                 level="section", order_no=n, title=c["sec"], block_type="", locator=c["sec"]))
        bkey = (sid, c["sec"], c["blk"])
        if bkey not in blocks:
            sec_id = sections[key]
            n = sum(1 for k in blocks if k[0] == sid and k[1] == c["sec"]) + 1
            bid = f"BLK-{sec_id[4:]}-{n:02d}"
            blocks[bkey] = bid
            rows_sec.append(dict(section_id=bid, source_id=sid, parent_section_id=sec_id, level="block",
                                 order_no=n, title=c["blk"], block_type=c["btype"], locator=c["locator"]))
        c["parent_section_id"] = sections[key]
        c["source_block_id"] = blocks[bkey]

    # --- 청크 행
    rel_rows = []
    order = {}
    chunk_rows = []
    for c in C:
        s = src_by_id[c["source_id"]]
        order[c["source_id"]] = order.get(c["source_id"], 0) + 1
        if s["grade"] in ("S", "A") and c["text_check"] == "verified_in_stored_original":
            appr, ver = "approved", "verified"
        elif s["grade"] == "U":
            appr, ver = "internal", "verified" if c["text_check"].startswith("verified") else "unverified"
        elif s["grade"] in ("B", "D"):  # 언론(B)·민간 상품 소개(D): 스냅숏 대조만 — 참고용
            appr = "reference_only"
            ver = "verified" if c["text_check"].startswith("verified") else "unverified"
        elif c["text_check"] == "reported_by_aside_not_stored":
            appr, ver = "pending", "aside_reported"
        else:
            appr, ver = "pending", "unverified"
        if c["text_check"] == "not_found_in_original":
            appr, ver = "pending", "unverified"
        chunk_rows.append(dict(
            chunk_id=c["chunk_id"], source_id=c["source_id"], md_id=MD_ID, parent_section_id=c["parent_section_id"],
            source_block_id=c["source_block_id"], order_no=order[c["source_id"]], info_type=c["info_type"], region=c["region"],
            short_title=c["short_title"], text_original=c["text_original"],
            text_is_excerpt="true" if s["doc_type"] == "news" else "false",
            text_format="lines" if "\n" in c["text_original"] else "text",
            search_context=c["search_context"], summary="", author_interpretation="",
            applies_to=c["applies_to"], condition_text=c["condition_text"], period_text=c["period_text"],
            locator=c["locator"], related_chunk_ids=";".join(c["related"]), source_grade=s["grade"],
            text_check=c["text_check"], verification_status=ver, approval_status=appr, version=VERSION,
            char_count=len(c["text_original"])))
        for r in c["related"]:
            rel_rows.append(dict(from_chunk_id=c["chunk_id"], to_chunk_id=r, relation="must_read_with"))
    # 충돌 관계
    for a, b in CONFLICT_PAIRS:
        rel_rows.append(dict(from_chunk_id=a, to_chunk_id=b, relation="conflicts_with"))
        rel_rows.append(dict(from_chunk_id=b, to_chunk_id=a, relation="conflicts_with"))
    # 예외 관계
    for a, b in EXCEPTION_PAIRS:
        rel_rows.append(dict(from_chunk_id=a, to_chunk_id=b, relation="exception_of"))
    # 같은 사실 다른 출처
    for a, b in RULE_ABOUT_PAIRS:
        rel_rows.append(dict(from_chunk_id=a, to_chunk_id=b, relation="rule_about"))
    seen, uniq = set(), []
    for r in rel_rows:
        k = (r["from_chunk_id"], r["to_chunk_id"], r["relation"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    for i, r in enumerate(uniq, 1):
        r["link_id"] = f"CLK-{PKG_CODE}-{i:04d}"

    # --- 근거 연결 행
    chunk_by_id = {c["chunk_id"]: c for c in chunk_rows}
    claim_by_id = {c["claim_id"]: c for c in CLAIMS}
    ev_rows = []
    per_claim = {}
    for (cid, sid, chk, relation, verdict, note) in LINKS:
        per_claim[cid] = per_claim.get(cid, 0) + 1
        s = src_by_id[sid]
        k = chunk_by_id.get(chk) if chk else None
        clm = claim_by_id[cid]
        ev_rows.append(dict(
            link_id=f"EVL-{cid[4:]}-{per_claim[cid]:02d}", claim_id=cid, md_id=MD_ID, md_path=MD_PATH,
            md_commit_sha=MD_LAST_COMMIT, md_section=clm["md_section"], md_row_key=clm["row_key"],
            claim_text=clm["claim_text"], source_id=sid, chunk_id=chk, source_title=s["title"], publisher=s["publisher"],
            official_url=s["url"], direct_attachment_url=s["attach"], published_date=s["pub"],
            effective_period=s["period"], accessed_at=ACCESSED, original_file_path=s["original_file_path"],
            original_sha256=s["original_sha256"], locator=k["locator"] if k else "",
            excerpt=k["text_original"] if k else "", source_relation=relation, source_relation_ko=RELATION_KO[relation],
            verdict=verdict, verdict_ko=VERDICT_KO[verdict], review_note=note))
    claim_rows = []
    for c in CLAIMS:
        mine = [l for l in LINKS if l[0] == c["claim_id"]]
        vs = [l[4] for l in mine]
        # 대표 판정: 원래 출처(ORI) 근거가 있으면 그 안에서 가장 나쁜 판정,
        # 없으면 대체 근거·사용자 원본 중 가장 나쁜 판정, 아무것도 없으면 확인 불가.
        # (다른 시점 기사처럼 '참고로 붙인' 대체 근거가 원래 출처 판정을 덮지 않게 함)
        rank = ["mismatch", "overgeneralization", "scope_mismatch", "interpretation", "faithful_summary", "match"]
        pool = []
        for tier in (ORI, ALT, USR):
            pool = [l[4] for l in mine if l[3] == tier and l[4] != "unverifiable"]
            if pool:
                break
        overall = min(pool, key=rank.index) if pool else "unverifiable"
        # 단, 대체 공식 근거(보고서 원표·논문 본문)가 불일치·적용 범위 다름·과도한 일반화를 보이면
        # 원래 출처(기사) 판정보다 우선한다(기사와는 맞지만 원자료와 다른 경우를 가리지 않게).
        severe = [l[4] for l in mine if l[3] == ALT and l[4] in ("mismatch", "overgeneralization", "scope_mismatch")]
        if severe and (overall not in rank or rank.index(min(severe, key=rank.index)) < rank.index(overall)):
            overall = min(severe, key=rank.index)
        claim_rows.append(dict(c, md_id=MD_ID, stale="true" if STALE else "false", is_external="false" if c["claim_type"] == "proposal" else "true",
                               overall_verdict=overall, overall_verdict_ko=VERDICT_KO[overall], evidence_count=len(vs)))

    # --- 장소 목록
    place_rows = []
    for list_name, cid, kind in PLACE_LISTS:
        c = chunk_by_id[cid]
        for i, name in enumerate(c["text_original"].split("\n"), 1):
            place_rows.append(dict(place_id=f"PLC-{cid[4:]}-{i:02d}", list_name=list_name, list_order=i, name=name,
                                   place_kind=kind, district="", source_id=c["source_id"], chunk_id=cid,
                                   approval_status=c["approval_status"], note=""))

    # --- 정형 데이터 승인 상태
    for f_ in FIG:
        probe = RAW_PROBES.get(f_["record_id"])
        if probe and args.news_dir and os.path.exists(os.path.join(args.news_dir, probe[0])):
            raw = open(os.path.join(args.news_dir, probe[0]), encoding="utf-8", errors="replace").read()
            if probe[1] not in raw:
                sys.exit(f"{f_['record_id']}: 스냅숏 {probe[0]} 에 {probe[1]} 가 없습니다(수치가 바뀌었거나 다른 스냅숏).")
        if probe and f_["record_id"] in RAW_PROBE_VERIFIED:
            f_["approval_status"] = "reference_only"  # 영상 페이지 스냅숏에서 직접 확인(미보관) — 참고용
        elif f_["chunk_id"]:
            f_["approval_status"] = chunk_by_id[f_["chunk_id"]]["approval_status"]
        else:
            f_["approval_status"] = "pending"

    # --- 쓰기
    src_fields = ["source_id", "title", "publisher", "doc_type", "source_grade", "official_url", "direct_attachment_url",
                  "published_date", "published_date_basis", "effective_period", "version_label", "accessed_at",
                  "retrieval_method", "original_status", "original_file_path", "original_sha256", "storage_object_path",
                  "approval_status", "rights_note", "revision_check", "notes"]
    src_rows = []
    for s in SOURCES:
        src_rows.append(dict(source_id=s["id"], title=s["title"], publisher=s["publisher"], doc_type=s["doc_type"],
                             source_grade=s["grade"], official_url=s["url"], direct_attachment_url=s["attach"],
                             published_date=s["pub"], published_date_basis=s["pub_basis"], effective_period=s["period"],
                             version_label=s["ver"], accessed_at=ACCESSED if s["retrieval"] not in ("not_retrieved", "not_found") else "",
                             retrieval_method=s["retrieval"], original_status=s["ostatus"],
                             original_file_path=s["original_file_path"], original_sha256=s["original_sha256"],
                             storage_object_path=(f"research-originals/minju_03/{os.path.basename(s['original_file_path'])}"
                                                  if s["original_file_path"] else ""),
                             approval_status=s["approval"], rights_note=s["rights"],
                             revision_check=("정정·개정 표시 없음(확인일 현재본)" if s["ostatus"] != "not_retrieved" else "확인 못 함"),
                             notes=s["notes"]))
    n = {}
    n["source_documents.csv"] = write_csv("source_documents.csv", src_fields, src_rows)
    n["md_documents.csv"] = write_csv("md_documents.csv",
        ["md_id", "repo_path", "git_branch", "last_commit_sha", "branch_head_sha", "git_blob_sha", "file_sha256",
         "title", "written_date", "md_version", "source_id", "notes"],
        [dict(md_id=MD_ID, repo_path=MD_PATH, git_branch="main", last_commit_sha=MD_LAST_COMMIT,
              branch_head_sha=MD_MAIN_HEAD, git_blob_sha=MD_BLOB,
              file_sha256=src_by_id[MD_SOURCE_ID]["original_sha256"],
              title=MD_TITLE, written_date=MD_WRITTEN, md_version=MD_VERSION,
              source_id=MD_SOURCE_ID, notes=MD_NOTES)])
    n["md_claims.csv"] = write_csv("md_claims.csv",
        ["claim_id", "md_id", "md_section", "row_key", "claim_type", "is_external", "claim_text", "md_stated_grade",
         "md_stated_source", "overall_verdict", "overall_verdict_ko", "evidence_count", "stale"], claim_rows)
    n["evidence_links.csv"] = write_csv("evidence_links.csv", list(ev_rows[0].keys()), ev_rows)
    n["source_sections.csv"] = write_csv("source_sections.csv",
        ["section_id", "source_id", "parent_section_id", "level", "order_no", "title", "block_type", "locator"], rows_sec)
    n["knowledge_chunks.csv"] = write_csv("knowledge_chunks.csv", list(chunk_rows[0].keys()), chunk_rows)
    n["chunk_links.csv"] = write_csv("chunk_links.csv", ["link_id", "from_chunk_id", "to_chunk_id", "relation"], uniq)
    n["domain_figures.csv"] = write_csv("domain_figures.csv", list(FIG[0].keys()), FIG)
    n["domain_places.csv"] = write_csv("domain_places.csv", ["place_id", "list_name", "list_order", "name", "place_kind", "district", "source_id", "chunk_id", "approval_status", "note"], place_rows)
    n["operating_rules.csv"] = write_csv("operating_rules.csv",
        ["rule_id", "rule_scope", "rule_text", "enforcement", "apply_mode", "applies_scope", "scope_md_id", "condition_text",
         "match_column", "match_operator", "match_value", "warning_text", "rule_source_id", "rule_chunk_id", "approval_status"],
        [dict({k: v for k, v in r.items() if k != "_targets"}, approval_status="approved") for r in RULES])
    n["rule_targets.csv"] = write_csv("rule_targets.csv", ["rule_id", "chunk_id"],
        [dict(rule_id=r["rule_id"], chunk_id=t) for r in RULES for t in r["_targets"]])
    n["rule_tests.csv"] = write_csv("rule_tests.csv", ["test_id", "rule_id", "test_type", "blocked_chunk_id", "passing_chunk_id", "note"],
        [dict(t, test_type=t.get("test_type", "rule")) for t in RULE_TESTS])
    n["review_issues.csv"] = write_csv("review_issues.csv",
        ["issue_id", "issue_type", "claim_ids", "source_ids", "description", "next_action"],
        [dict(issue_id=i[0], issue_type=i[1], claim_ids=i[2], source_ids=i[3], description=i[4], next_action=i[5]) for i in ISSUES])

    n["search_tests.csv"] = write_csv("search_tests.csv",
        ["test_id", "query", "query_type", "include_reference", "expected_chunk_id", "expect", "note"], SEARCH_TESTS)

    # --- JSON
    template = TEMPLATE
    codes = {
        "source_grade": {"S": "공식", "A": "통계·공공데이터", "B": "언론", "D": "개인", "E": "AI생성", "U": "사용자 작성 원본(이 패키지에서 추가)"},
        "md_codes": MD_CODES,
        "verdict": VERDICT_KO,
        "source_relation": RELATION_KO,
        "approval_status": {"approved": "공식 원문을 보관하고 글자 대조까지 끝남 — 확정 근거 사용 가능",
                            "reference_only": "언론 보도 — 참고용, 확정 사실로 쓰지 않음",
                            "internal": "팀 내부 작성 원본 — 규칙·판정의 근거",
                            "pending": "원문 미확보 또는 대조 실패 — 사용 금지"},
        "value_status": {"reported": "원문에 값이 있음", "not_available": "원문(자료)에 해당 값이 없음",
                         "unconfirmed": "원문을 확보하지 못해 확인 못 함", "not_applicable": "해당 없음",
                         "actual_zero": "실제 값이 0(무료 등)"},
        "info_type": {"fact": "사실", "rule": "규칙", "condition": "조건", "exception": "예외", "figure": "수치",
                      "procedure": "절차", "example": "사례"},
        "text_check": {"verified_in_stored_original": "originals/의 원문에서 글자 대조 완료",
                       "verified_in_snapshot_not_stored": "기사 스냅숏에서 글자 대조 완료(스냅숏은 저작권 때문에 미보관, SHA-256만 기록)",
                       "reported_by_aside_not_stored": "Aside(사용자 브라우저)로 열람한 인용값, 원문 미보관 — 승인 보류",
                       "not_found_in_original": "원문에서 찾지 못함 — 승인 제외", "not_checked": "대조 안 함"},
        "verification_status": {"verified": "원문 글자 대조 완료", "aside_reported": "Aside 보고만 있음",
                                "unverified": "대조 안 됨"},
    }
    for name, obj in [(TEMPLATE_FILE, template), ("json/code_lists.json", codes)]:
        with open(os.path.join(PKG, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")

    # kb v2 형식으로 마무리(청크의 related_chunk_ids → chunk_links 만, 검토 목록의 ID 묶음 → 연결 표). 판정·본문은 바뀌지 않는다.
    sys.path.insert(0, COMMON_TOOLS)
    import convert_to_v2
    convert_to_v2.convert(PKG, quiet=True)

    for k, v in n.items():
        print(f"{k}: {v}")
    if failures:
        print("\n[원문 대조 실패]")
        for cid, miss in failures:
            print(" ", cid, miss)
        sys.exit(2)

if __name__ == "__main__":
    main()
