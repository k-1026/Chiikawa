# -*- coding: utf-8 -*-
"""kimseunghee_05_교육학습체험.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K05 을 붙인다(kb 스키마 공유).
- 청크는 답변에 인용할 내용만(서지·공포일만 담은 청크 없음). 보고서는 PDF 원본을 보관하고 pypdf로 글자 대조한다.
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
PKG_CODE = "K05"
ACCESSED = "2026-11-30"
VERSION = "v1"

MD_ID = "MD-K05"
MD_PATH = "local 리서치/kimseunghee_05_교육학습체험.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "4330db5fe84a07d10bb299ff4b862fd5400a5672"
MD_BLOB = "7b3a552a1436741ea16023b17e14dda900c29463"
MD_SOURCE_ID = "SRC-K05-MD"
MD_TITLE = "05. 교육·학습·체험"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main 4330db5, blob 7b3a552. 원본은 originals/SRC-K05-MD.md"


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


DGE = "https://www.dge.go.kr/pr/na/ntt/selectNttInfo.do?mi=9870&bbsId=2680&nttSn="
DGE_R = "공공기관 보도자료(curl은 SSO 확인 경유 후 받음)"
SOURCES = [
    S("SRC-K05-MD", "05. 교육·학습·체험 (kimseunghee_05_교육학습체험.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·제안의 원본으로만 사용"),
    S("SRC-K05-HANGEUL-PRESS-20240418", "우리의 삶을 담은 진짜 말, '방언' — 국립한글박물관, 개관 10주년 기념 기획특별전 <사투리는 못 참지!> 개최(보도자료)",
      "국립한글박물관(전시운영과)", "press_release", "S",
      "https://www.hangeul.go.kr/news/newsDetail.do?pageIndex=1&bbs_id=2&bbs_no=428&curr_menu_cd=0106010700&search_type=&search_text=",
      "2024-04-18", "첨부 파일명 '[20240418]국립한글박물관보도자료'", "확인일 현재 게시물", "aside + curl", "stored", "approved",
      "공공누리(공공저작물 자유이용허락)", "MD에 적힌 URL(curr_menu_cd=0106010400)은 '페이지를 찾을 수 없습니다' — 현재 주소는 0106010700"),
    S("SRC-K05-HANGEUL-WEBZINE-202412", "국립한글박물관 소식지 한박웃음 제136호(2024.12.) — 2024년 성과", "국립한글박물관", "official_web", "S",
      "https://www.hangeul.go.kr/webzine/202412/sub1_1.html", "", "'제136호 2024.12.'(일 없음)", "웹진 제136호", "curl", "stored", "approved", OFF_R, ""),
    S("SRC-K05-KNU-NOTICE-2026", "한글날 제정 100주년 교육 프로그램 「한글과 경상방언, 가가 가갸날 아나?」 안내", "경북대학교 박물관(컴퓨터학부 게시판 전재)",
      "official_web", "A", "https://aicollege.knu.ac.kr/bbs/board.php?bo_table=sub6_4&wr_id=721", "2026-09-08", "게시판 '작성일 26-09-08 16:40'",
      "확인일 현재 게시물", "aside + curl", "stored", "approved", "대학 공지", "박물관 공지를 컴퓨터학부 게시판이 옮긴 글. 백일장 날짜·참가자 수·회차는 공지에 없음"),
    S("SRC-K05-DGE-20260831", "대구시교육청 한국어교육센터, 이주배경학생 2학기 위탁교육 시작(보도자료)", "대구광역시교육청(대외협력담당관 공보팀)", "press_release", "S",
      DGE + "2211512", "2026-08-31", "'등록일 2026.08.31'", "게시물 고유번호 D2211512", "aside + curl", "stored", "approved", DGE_R, "첨부 hwpx는 받지 않음(본문 전체가 페이지에 있음)"),
    S("SRC-K05-DGE-20250402", "대구시교육청, 이주배경학생 위한 '한국어교육센터' 본격 운영(보도자료)", "대구광역시교육청", "press_release", "S",
      DGE + "2131974", "2025-04-02", "'등록일 2025.04.02'", "게시물 고유번호 D2131974", "aside + curl", "stored", "approved", DGE_R,
      "경북매일 2025-04-24 기사의 원 보도자료(4월 24일자)는 찾지 못함 — 240+120차시 근거는 이 보도자료"),
    S("SRC-K05-DGE-20261030", "대구시교육청, 이주배경학생 맞춤형 한국어교육으로 학교 적응 지원(보도자료)", "대구광역시교육청", "press_release", "S",
      DGE + "2220800", "2026-10-30", "'등록일 2026.10.30'", "게시물 고유번호 D2220800", "aside + curl", "stored", "approved", DGE_R, "MD 기준일(2026-10-31) 직전 자료 — MD에는 없음"),
    S("SRC-K05-DGE-20220622", "교육박물관 지역 방언 주제의 인문학 교실 운영(보도자료)", "대구광역시교육청(대구교육박물관)", "press_release", "S",
      DGE + "1916510", "2022-06-22", "'등록일 2022.06.22', 첨부 '발신일자 2022년 6월 22일(수)'", "게시물 고유번호 D1916510, 첨부 hwp 2매", "aside + curl", "stored", "approved", DGE_R,
      "게시 페이지 본문은 제목뿐 — 첨부 hwp(보도자료 전문) 보관. 담당 대구교육박물관",
      attach="https://www.dge.go.kr/upload/pr/na/bbs_1874/ntt_1916510/doc_69ee2641-be24-4d41-9a1c-9c73913dc5521655886015007.hwp", ext=".hwp"),
    S("SRC-K05-JJE-20260615", "서귀포시교육지원청, 제주어말하기 대회 개최…학생 112명 참가(보도자료 hwpx)", "제주특별자치도교육청(서귀포시교육지원청)", "official_attachment", "S",
      "https://www.jje.go.kr/pro/board/view.jje?boardId=BBS_0000215&menuCd=DOM_000000203000000000&dataSid=1471850", "2026-06-15", "보도자료 '2026. 6. 15.(월)'",
      "첨부 hwpx", "aside + curl", "stored", "approved", OFF_R, "게시 페이지 본문은 제목뿐 — 첨부 hwpx 보관",
      attach="https://www.jje.go.kr/pro/board/download.jje?boardId=BBS_0000215&menuCd=DOM_000000203000000000&paging=ok&startPage=1&dataSid=1471850&command=update&fileSid=1398952",
      ext=".hwpx"),
    S("SRC-K05-NIKL-CONTEST-2020", "2020년 국어 정보 처리 시스템 경진 대회 결과 공고(국립국어원 공고 제2020-161호)", "국립국어원 언어정보과", "official_web", "S",
      "https://www.korean.go.kr/front/board/boardStandardView.do?board_id=4&mn_id=182&b_seq=2410", "2020-10-14", "'등록일 2020. 10. 14.'",
      "공고 제2020-161호", "aside + curl", "stored", "approved", OFF_R, "공고의 작품명은 '사투리 표준 변환기'(기사 표기와 다름)"),
    NEWS("SRC-K05-NEWS-IM-20261008", "[한글날 100주년] 사투리 백일장부터 우리말 겨루기까지 \"세종대왕님 뿌듯하겠네\"", "매일신문",
         "https://www.imaeil.com/page/view/2026100810162109171", "2026-10-08", "'입력 2026-10-08 14:43:20'", "im_20261008.html",
         "2c55cb2ff22bae37d6f907c907dfc88633634b8210ad471c72e2e23d782ed70d", "MD 05-01 출처"),
    NEWS("SRC-K05-NEWS-IM-20261007", "니 사투리 좀 쓰나?… 경북대서 한글날 '사투리 백일장' 열린다", "매일신문",
         "https://www.imaeil.com/page/view/2026100716452319536", "2026-10-07", "'입력 2026-10-07 16:45:53'", "im_20261007.html",
         "f579661ff44b755ac9655272c99bbd67c30d1260ce458359e1ee7fb2f9759693", "MD에 없는 전날 기사(Aside가 찾음) — 현장 접수 내용"),
    NEWS("SRC-K05-NEWS-DH-20151120", "경북대, 사투리 가사 공모전 열어", "대학저널(dhnews, 신효송 기자)", "https://dhnews.co.kr/news/view/179514468687453",
         "2015-11-20", "'기사승인 : 2015-11-20 19:06:14'", "dh_2015.html", "0360a5c996fd964619575dcf8e071014c5ba478979946c5497e9fa3e934d5734", "MD 05-02 출처(기간 외 참고)"),
    NEWS("SRC-K05-NEWS-KB-20260831", "대구시교육청, 이주배경학생 맞춤형 한국어교육 강화", "경북매일(장은희 기자)", "https://kbmaeil.com/article/20260831500555",
         "2026-08-31", "'등록일 2026-08-31 16:56'", "kb_20260831.html", "71a24db1ea4921568f9c1ac88f1fbb1e064aa44aa6642c9dc22287b3e17df577", "MD 05-03 출처"),
    NEWS("SRC-K05-NEWS-KB-20250424", "대구시교육청, 이주배경학생 맞춤형 교육지원 추진", "경북매일(김재욱 기자)", "https://kbmaeil.com/article/20250424500350",
         "2025-04-24", "'등록일 2025-04-24 15:56'", "kb_20250424.html", "137ddce1c2499cb30e4ab5231e928c5b28d182330865044b0953b02c8a3512e3", "MD 05-04 출처"),
    NEWS("SRC-K05-NEWS-NS-20260615", "서귀포시교육지원청, 제주어말하기 대회 개최…학생 112명 참가", "뉴스서울", "https://newsseoul.co.kr/news/view/1065582637260637",
         "2026-06-15", "'기사승인 : 2026-06-15 12:05:23'", "ns_jeju.html", "2ffd3154cfa0169a4e37555ec7d3c69497db007c299c850e1dc53c2583d5fe30", "MD 05-06 출처 — 확인일 현재 본문 정상 표시"),
    NEWS("SRC-K05-NEWS-DH-20201012", "\"사투리를 표준어로\"...울산대, 변환 프로그램 개발", "대학저널(dhnews, 이승환 기자)", "https://dhnews.co.kr/news/view/179521928420378",
         "2020-10-12", "'기사승인 : 2020-10-12 08:00:00'", "dh_2020.html", "282439055238fbc99475f412e5992bd3236d5294052c029dafc5c3414ff38968", "MD 05-07 출처(기간 외 참고)"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "기사 본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


def och(cid, sid, blk, itype, title, text, ctx, region, applies="", period="", loc="보도자료 본문", rel=()):
    ch(cid, sid, "보도자료 본문", blk, "sentence", itype, title, text, ctx, region, applies, "", period, loc, rel)


HP, HW = "SRC-K05-HANGEUL-PRESS-20240418", "SRC-K05-HANGEUL-WEBZINE-202412"
och("CHK-K05-HP-001", HP, "전시 개요", "condition", "'사투리는 못 참지!' 전시 기간",
    "전시는 오는 4월 19일부터 10월 13일까지 국립한글박물관 기획전시실에서 열린다.",
    "국립한글박물관 개관 10주년 기획특별전 <사투리는 못 참지!> 2024-04-19~10-13(서울)", "전국", period="2024-04-19~2024-10-13",
    rel=("CHK-K05-HP-002", "CHK-K05-HW-001"))
och("CHK-K05-HP-002", HP, "전시 개요", "figure", "전시 자료 294건 432점",
    "○ 전시자료 : 「동학농민혁명군 한달문이 어머니에게 쓴 편지」(1894), 『감자』 초판본(1935),\n석주명 『제주도 방언집』 초판본(1947) 등 관련 자료 294건 432점",
    "<사투리는 못 참지!> 전시 자료 수", "전국", period="2024", rel=("CHK-K05-HP-001",))
och("CHK-K05-HP-003", HP, "접근성 문단", "example", "웹 콘텐츠 '사투리 능력고사'",
    "이밖에 웹 콘텐츠 '사투리 능력고사'를 통해 손 안에서 전시장 1부에서 선보이는 주요 내용을 즐길 수 있다.",
    "전시 연계 웹 콘텐츠(사투리 테스트형) — 공공기관 선례", "전국", period="2024", rel=("CHK-K05-HP-004",))
och("CHK-K05-HP-004", HP, "연계 프로그램 문단", "example", "관내 이벤트: 문제 풀고 응모하면 추첨 증정",
    "전시를 관람하면서 전시실 입구에 비치된 문제를 풀고 응모하면 추첨을 통해 상품을 증정한다.",
    "개막 후 6월 30일까지 관내 이벤트. 상품 판매 여부는 보도자료에 없음", "전국", period="2024-04-19~2024-06-30", rel=("CHK-K05-HP-003",))
och("CHK-K05-HP-005", HP, "연계 프로그램 문단", "procedure", "찾아가는 사투리 이야기 콘서트(강릉·제주) 계획",
    "강릉은 6월 10일, 제주는 10월 6일 진행 예정으로, 강릉단오제(6.6.~6.13.)와 제주 탐라문화제(10.5.~10.9.) 축제 기간 동안 더 많은 지역민과 함께 즐기는 자리가 될 것으로 기대한다.",
    "지역 축제 기간에 맞춘 연계 공연·체험(계획 단계 보도자료)", "전국", period="2024", rel=("CHK-K05-HW-002",))
ch("CHK-K05-HW-001", HW, "2024년 성과", "전시", "sentence", "figure", "'사투리는 못 참지!' 관람객 85,764명",
   "이번 전시에는 「동학농민혁명군 한달문이 어머니에게 쓴 편지」(1894), 『감자』 초판본(1935), 석주명 『제주도 방언집』 초판본(1947) 등 294건 432점의 귀중한 자료가 전시되어 총 85,764명의 관람객이 찾았다.",
   "국립한글박물관 사투리 전시 관람객 수(2024, 서울) — 대구 아님", "전국", period="2024", loc="웹진 제136호 본문", rel=("CHK-K05-HP-001",))
ch("CHK-K05-HW-002", HW, "2024년 성과", "체험·교육", "sentence", "figure", "사투리 콘서트·체험 참여(강릉·제주)",
   "강릉(6.6.~6.13.)에서는 사투리 콘서트에 220명, 체험 행사에 5,159명이 참여하였고, 제주(10.5.~10.9.)에서는 사투리 콘서트에 205명, 체험 행사에 3,280명이 참여하였다.",
   "<찾아가는 사투리 이야기 콘서트> 실적: 강릉 220명·체험 5,159명, 제주 205명·체험 3,280명", "전국", period="2024", loc="웹진 제136호 본문",
   rel=("CHK-K05-HP-005", "CHK-K05-HW-003"))
ch("CHK-K05-HW-003", HW, "2024년 성과", "체험·교육", "sentence", "fact", "지역민이 사투리에 자부심을 느끼게 한 행사",
   "이 행사는 지역민들에게 자신들이 사용하는 사투리에 대한 자부심을 느끼게 하는 한편 아름다운 한글문화를 알릴 수 있는 기회가 되었다.",
   "박물관 자체 평가(웹진)", "전국", period="2024", loc="웹진 제136호 본문", rel=("CHK-K05-HW-002",))

KN = "SRC-K05-KNU-NOTICE-2026"
ch("CHK-K05-KN-001", KN, "공지 본문", "1항", "sentence", "fact", "경북대 박물관 '한글과 경상 방언' 교육 프로그램",
   "우리 박물관은 한글날 제정 100주년을 맞아 경북대학교 한국어문화원과 연계하여, 한글의 역사적 의미와 경상 방언의 문화적 가치를 함께 살펴보는 교육 프로그램「한글과 경상 방언, ‘가가 가갸날 아나?’」를 운영합니다.",
   "경북대 박물관·한국어문화원의 경상 방언 교육 프로그램(2026) — 사투리 백일장이 이 프로그램의 일부", "대구", applies="대학생·지역민",
   period="2026", loc="공지 본문 1항", rel=("CHK-K05-KN-002", "CHK-K05-KN-003"))
ch("CHK-K05-KN-002", KN, "공지 본문", "프로그램 개요", "list", "condition", "운영 기간·장소·참여 대상",
   "□ (운영기간) 2026. 9. 8.(화) ~ 11. 7.(토)\n□ (운영장소) 박물관 시청각실\n□ (참여대상) 대학생, 지역민 등 누구나 참여 가능",
   "두 달 한시 운영(상시 프로그램 아님). 누구나 참여 가능", "대구", applies="대학생·지역민", period="2026-09-08~2026-11-07",
   loc="공지 프로그램 개요", rel=("CHK-K05-KN-001",))
ch("CHK-K05-KN-003", KN, "공지 본문", "주요 내용", "list", "example", "체험교육(사투리 웹툰·캘리그라피)과 사투리 백일장",
   "- 체험교육: 사투리 웹툰, 한글 자개도장, 사투리 캘리그라피\n- 문예행사: 경상 방언을 활용한 사투리 백일장",
   "대구에서 열린 사투리 체험·교육 사례: 사투리 웹툰, 사투리 캘리그라피, 사투리 백일장(경북대 박물관, 2026)", "대구", period="2026",
   loc="공지 주요내용", rel=("CHK-K05-KN-001", "CHK-K05-KN-004"))
ch("CHK-K05-KN-004", KN, "공지 본문", "주요 내용", "list", "example", "특별강연과 답사",
   "- 특별강연: 한글의 역사와 경상 방언의 변화 및 문화적 가치\n- 답 사: 울산·김해 지역의 한글 및 언어문화 관련 현장 답사",
   "프로그램 구성 중 강연과 답사(답사지는 울산·김해)", "대구", period="2026", loc="공지 주요내용", rel=("CHK-K05-KN-003",))
ch("CHK-K05-KN-005", KN, "공지 본문", "프로그램 개요", "list", "condition", "주최·지원 사업",
   "□ (주최·주관) 문화체육관광부·(사)한국대학박물관협회\n□ (사업지원) 2026 대학박물관 진흥지원 사업",
   "대학박물관 진흥지원 사업으로 운영(외부 지원 사업 — 반복 개최 여부는 공지에 없음)", "대구", period="2026", loc="공지 프로그램 개요",
   rel=("CHK-K05-KN-002",))

D1, D2, D3, D4 = "SRC-K05-DGE-20260831", "SRC-K05-DGE-20250402", "SRC-K05-DGE-20261030", "SRC-K05-DGE-20220622"
och("CHK-K05-D1-001", D1, "증가 추이 문단", "figure", "대구 초중고 이주배경학생 2018년 3,909명 → 2025년 6,540명",
    "초중고 이주배경학생은 2018년 3,909명에서 2025년 6,540명으로 늘었고, 전체 학생 대비 비율도 1.5%에서 2.8%로 높아졌다.",
    "대구시교육청 공식 수치(초·중·고만). 기사의 '지난해'는 2025년", "대구", applies="대구 초·중·고 이주배경학생", period="2018~2025",
    rel=("CHK-K05-D1-002", "CHK-K05-D3-001"))
och("CHK-K05-D1-002", D1, "증가 추이 문단", "figure", "중학생 482→1,598명, 고등학생 276→1,040명",
    "상급 학교로 갈수록 증가 폭이 커, 같은 기간 중학생은 482명에서 1,598명으로, 고등학생은 276명에서 1,040명으로 증가했다.",
    "대구 이주배경학생 학교급별 증가(2018→2025)", "대구", applies="대구 중·고 이주배경학생", period="2018~2025", rel=("CHK-K05-D1-001",))
och("CHK-K05-D1-003", D1, "위탁교육 문단", "procedure", "위탁교육 약 17주, 하루 6시간, 학급당 10명 이내",
    "위탁교육은 정규 학사 일정과 연계한 약 17주 과정으로, 하루 6시간, 학급당 10명 이내 소규모로 생활·학습 한국어 수업과 창의적 체험활동을 병행한다.",
    "대구시교육청 한국어교육센터 2026년 2학기 위탁교육 — 한국어교육(사투리 교육 아님)", "대구", applies="이주배경학생", period="2026-2학기",
    rel=("CHK-K05-D1-004",))
och("CHK-K05-D1-004", D1, "위탁교육 문단", "figure", "2학기 위탁교육 8개국 15명",
    "이번 2학기 위탁교육에는 8개국 출신 초·중·고등학생 15명이 참여한다.", "2026년 2학기 참여 인원", "대구", applies="이주배경학생",
    period="2026-2학기", rel=("CHK-K05-D1-003",))
och("CHK-K05-D2-001", D2, "센터 소개 문단", "fact", "한국어교육센터 2025년 3월 설립(옛 신당중)",
    "폐교된 달서구 신당중학교 건물을 활용해 올해 3월에 설립된 ‘한국어교육센터’는 한국어와 한국 문화에 대해 사전 준비 없이 학교에 입학해 적응에 어려움을 겪는 학생들을 위한 전문 위탁교육기관으로서 역할을 수행한다.",
    "대구시교육청 한국어교육센터 — 2025년 3월 설립, 달서구", "대구", applies="이주배경학생", period="2025-03~", rel=("CHK-K05-D2-002",))
och("CHK-K05-D2-002", D2, "교육과정 문단", "figure", "한국어교육 240차시 + 창의적 체험활동 120차시",
    "교육과정은 ▲생활, ▲언어, ▲교과 등 3개 영역으로 나눠 학교적응 및 생활에 필수적인 ‘한국어교육’ 240차시와 ▲체험, ▲놀이, ▲스포츠, ▲정보, ▲미술, ▲음악 등 6개 영역의 ‘창의적 체험활동’ 120차시로 구성되어 있다.",
    "합계 360차시(240+120)는 기사 표현 — 보도자료는 240차시와 120차시로 적음. 사투리 교육 아님", "대구", applies="이주배경학생", period="2025",
    rel=("CHK-K05-D2-003",))
och("CHK-K05-D2-003", D2, "교육과정 문단", "condition", "대상 초3~고1 최대 30명, 1일 6시간 12주",
    "교육은 초등학교 3학년부터 고등학교 1학년까지 최대 30명의 이주배경학생을 대상으로 1일 6시간, 12주(약 3개월)간 운영된다.",
    "2025년 1기 기준 운영 조건", "대구", applies="초3~고1 이주배경학생", period="2025", rel=("CHK-K05-D2-002",))
och("CHK-K05-D3-001", D3, "현황 문단", "figure", "2026년 대구 이주배경학생 6,711명(2.97%)",
    "올해 대구 지역 이주배경학생은 초등학생 3,911명, 중학생 1,602명, 고등학생 1,198명으로 모두 6,711명(전체 226,208명의 2.97%)이다.",
    "대구시교육청 2026년 공식 수치(초·중·고 합계)", "대구", applies="대구 초·중·고 이주배경학생", period="2026", rel=("CHK-K05-D1-001",))
och("CHK-K05-D3-002", D3, "찾아가는 한국어교육 문단", "figure", "찾아가는 한국어교육 102교(원) 262명",
    "한국어학급이 없는 학교에는 ‘찾아가는 한국어교육’을 지원*하고 있고, 2026년 현재 102교(원) 262명 학생이 지원을 받았다.",
    "한국어강사가 학교를 방문하는 1대1 지도", "대구", applies="이주배경학생", period="2026", rel=("CHK-K05-D3-003",))
och("CHK-K05-D3-003", D3, "한국어교육센터 문단", "fact", "한국어교육센터 2025년 개소(달서구 신당동)",
    "입국 초기 학생의 집중적인 한국어 학습을 위해 2025년 한국어교육센터(달서구 신당동)를 개소했다.",
    "센터 개소 연도 재확인", "대구", period="2025", rel=("CHK-K05-D2-001",))
och("CHK-K05-D4-001", D4, "1문단", "example", "대구교육박물관 시민 대상 인문학 교실(2022)",
    "대구교육박물관(관장 김정학)은 오는 6월 28일(화)부터 지역 정체성을 지켜가기 위한 평생교육의 일환으로 시민 대상의 인문학 교실을 운영한다.",
    "대구교육박물관이 2022년에 지역 방언(사투리)을 주제로 연 시민 강좌 — 대구에서 사투리를 가르친 사례", "대구", applies="시민",
    period="2022-06-28~2022-11-29", loc="보도자료 hwp 본문 1문단", rel=("CHK-K05-D4-002", "CHK-K05-D4-003"))
och("CHK-K05-D4-002", D4, "2문단", "condition", "'소통을 위한 사투리 공부방' — 매주 화요일 2시간",
    "이번 인문학 교실은 6월 28일(화)부터 11월 29일(화)까지 매주 화요일 2시간(14:00~16:00) 동안 운영되고, 인문학 교실의 첫 주제는‘소통을 위한 사투리 공부방’으로, 강의명은‘새콤달콤한 우리 방언’이다.",
    "대구교육박물관 사투리 강좌 기간·주제·강의명(2022, 한시 운영)", "대구", applies="시민", period="2022-06-28~2022-11-29",
    loc="보도자료 hwp 본문 2문단", rel=("CHK-K05-D4-001", "CHK-K05-D4-005"))
och("CHK-K05-D4-003", D4, "3문단", "example", "강의 + 영화감상·지역박물관 탐방, 방언학 박사 강사 20주",
    "이번 프로그램은 강의 외에도 관련 영화감상, 지역박물관 탐방 등으로 다양하게 구성했고, 강사로는 방언학으로 박사 학위를 받은 신승원 한국방언연구소장이 20주 동안 강의를 할 계획이다.",
    "사투리 강좌 구성과 강사", "대구", period="2022", loc="보도자료 hwp 본문 3문단", rel=("CHK-K05-D4-002",))
och("CHK-K05-D4-004", D4, "4문단", "condition", "시민 누구나, 수강료·교재 무료",
    "관심 있는 시민은 누구나 참여할 수 있으며, 수강료 및 교재는 모두 무료이다.",
    "대구교육박물관 사투리 강좌 참가 조건", "대구", applies="시민 누구나", period="2022", loc="보도자료 hwp 본문 4문단", rel=("CHK-K05-D4-002",))
och("CHK-K05-D4-005", D4, "내용 요약", "figure", "기간·횟수: 총 20회",
    "- 기간 : 2022. 6. 28.(화) ~ 11. 29.(화), 매주 화요일 14:00 ~ 16:00, 총 20회\n- 주제 : 소통을 위한 사투리 공부방(우리말과 방언의 가치와 활용)",
    "보도자료 내용 요약 칸", "대구", period="2022-06-28~2022-11-29", loc="보도자료 hwp 요약", rel=("CHK-K05-D4-002",))
JJ = "SRC-K05-JJE-20260615"
och("CHK-K05-JJ-001", JJ, "1문단", "fact", "2026 제주어말하기 대회 개최(6월 12일)",
    "서귀포시교육지원청(교육장 김지혜)은 지난 12일 서귀포학생문화원 대강당에서 학생과 학부모, 교사 등이 참석한 가운데 ‘2026 제주어말하기 대회’를 개최했다.",
    "제주 서귀포시교육지원청 2026-06-12 대회 — 타지역 사례", "제주", period="2026-06-12", loc="보도자료 hwpx 본문", rel=("CHK-K05-JJ-002",))
och("CHK-K05-JJ-002", JJ, "3문단", "figure", "15개 팀 112명 참가(유치원 40·초 59·중 13)",
    "올해 대회에는 유치원 5개 팀 40명, 초등학교 6개 팀 59명, 중학교 4개 팀 13명 등 총 15개 팀 112명의 학생이 참가해 ‘제주어 노래(동요) 부르기’와 ‘제주어 단막극’ 부문에서 그동안 갈고닦은 제주어 실력을 마음껏 선보였다.",
    "제주어말하기 대회 참가 규모와 부문(노래·단막극)", "제주", period="2026-06-12", loc="보도자료 hwpx 본문", rel=("CHK-K05-JJ-001",))
ch("CHK-K05-NC-001", "SRC-K05-NIKL-CONTEST-2020", "시상 결과", "시상 결과 표", "table_row", "fact", "2020 경진대회 동상: 울산대 '사투리 표준 변환기'",
   "연번 수상 분야 작품명(설명) 소속 수상자\n7 동상 일반 사투리 표준 변환기 울산대학교 서정민, 이현민, 양주이",
   "국립국어원 2020 국어 정보 처리 시스템 경진 대회 결과 공고 — 일반 분야 동상, 국립국어원장상·상금 30만 원", "울산", period="2020",
   loc="공고 시상 결과 표 7번")

IM8, IM7 = "SRC-K05-NEWS-IM-20261008", "SRC-K05-NEWS-IM-20261007"
nch("CHK-K05-IM1008-001", IM8, "백일장 문단", "fact", "기사: 경북대 사투리 백일장 개최(월파원)",
    "경북대 박물관과 한국어문화원은 한글날 교내 박물관 야외전시장 월파원에서 '사투리 백일장-복현골에 핀 글꽃을 찾습니다'를 개최한다.",
    "2026-10-09 한글날, 경북대 박물관 야외전시장 월파원", "대구", period="2026-10-09", rel=("CHK-K05-IM1008-002", "CHK-K05-KN-003"))
nch("CHK-K05-IM1008-002", IM8, "백일장 문단", "procedure", "기사: 부문·시제·심사 기준",
    "백일장은 초등부와 중·고등부, 일반부로 나눠 진행된다. 참가자들은 행사 당일 공개되는 시제에 맞춰 경상 방언을 활용해 글을 쓰게 된다. 주제 적합성과 창의성, 지역어에 대한 이해·활용도 등을 종합해 수상작을 선정한다.",
    "사투리 백일장 운영 방식", "대구", period="2026-10-09", rel=("CHK-K05-IM1008-003",))
nch("CHK-K05-IM1008-003", IM8, "백일장 문단", "fact", "기사: 시상(총장상·박물관장상·한국어문화원장상)",
    "각 부문 대상 수상자에게는 경북대 총장상을 수여한다. 최우수상과 우수상에는 각각 박물관장상과 한국어문화원장상이 주어진다.",
    "사투리 백일장 시상 내역", "대구", period="2026-10-09", rel=("CHK-K05-IM1008-002",))
nch("CHK-K05-IM1007-001", IM7, "접수 문단", "procedure", "기사: 사전 신청 + 현장 접수",
    "사전 신청과 함께 시제 공개 전까지 현장 접수도 받는다. 참가자는 필기도구와 돗자리, 신분증 또는 학생증을 지참해야 한다.",
    "사투리 백일장 참가 방법(전날 기사)", "대구", period="2026-10-09", rel=("CHK-K05-IM1008-001",))
nch("CHK-K05-DH2015-001", "SRC-K05-NEWS-DH-20151120", "1문단", "fact", "기사: 경북대 사투리 가사 공모전(2015)",
    "한국어문화원은 문화자원으로서 사투리의 가능성을 재발견하고자 '사투리 가사 공모전'을 실시한다.",
    "2015년 11월 경북대 한국어문화원 — 기간 외 참고", "대구", period="2015-11", rel=("CHK-K05-DH2015-002",))
nch("CHK-K05-DH2015-002", "SRC-K05-NEWS-DH-20151120", "3문단", "example", "기사: 개사 지정곡 3곡, 창작곡도 가능",
    "개사 지정곡은 대중가요인 싸이의 '챔피언', 동요인 '고향의 봄', 민요인 '정선아리랑'이다. 랩 등의 자유곡은 물론 창작곡도 가능하다.",
    "사투리로 개사하는 공모전 운영 방식", "대구", period="2015-11", rel=("CHK-K05-DH2015-001",))
nch("CHK-K05-KB0831-001", "SRC-K05-NEWS-KB-20260831", "증가 문단", "figure", "기사: 3909명 → 6540명, 67.3% 증가",
    "대구 초·중·고 이주배경학생은 2018년 3909명에서 지난해 6540명으로 67.3% 늘었다.",
    "'지난해'는 공식 보도자료 기준 2025년. 67.3%는 기사 계산값", "대구", rel=("CHK-K05-D1-001",))
nch("CHK-K05-KB0424-001", "SRC-K05-NEWS-KB-20250424", "현황 문단", "figure", "기사: 2024년 이주배경학생 7246명(2.7%)",
    "시교육청에 따르면 대구지역의 이주배경학생은 2024년 기준 7246명으로 전체 학생 대비 비율은 2.7%로 꾸준히 증가하고 있다.",
    "집계 범위 불명 — 공식 보도자료의 초중고 수치(2025년 6,540명, 2026년 6,711명)보다 큼", "대구", rel=("CHK-K05-D1-001", "CHK-K05-D3-001"))
nch("CHK-K05-KB0424-002", "SRC-K05-NEWS-KB-20250424", "센터 문단", "figure", "기사: 한국어 240차시 + 체험 120차시 = 총 360차시",
    "△한국어 240차시 △창의적 체험활동 120차시 등 총 360차시의 예비과정을 운영하고, 성장 단계에 따른 한국어집중배움과정 및 찾아가는 한국어교육을 확대한다.",
    "기사 요약(원 보도자료는 2025-04-02자에 240·120차시)", "대구", rel=("CHK-K05-D2-002",))
nch("CHK-K05-NS-001", "SRC-K05-NEWS-NS-20260615", "1문단", "fact", "기사: 2026 제주어말하기 대회",
    "서귀포시교육지원청은 12일 서귀포학생문화원 대강당에서 학생과 학부모, 교사 등이 참석한 가운데 ‘2026 제주어말하기 대회’를 개최했다.",
    "뉴스서울 보도 — 원 보도자료는 CHK-K05-JJ-001", "제주", period="2026-06-12", rel=("CHK-K05-JJ-001",))
nch("CHK-K05-DH2020-001", "SRC-K05-NEWS-DH-20201012", "2문단", "fact", "기사: 울산대 사투리 문장 변환·퀴즈 프로그램 동상",
    "‘형태소/의미 분석을 통한 사투리 문장 변환 및 퀴즈 프로그램’을 개발해 문화체육관광부․국립국어원 주최 2020년 국어정보처리시스템경진대회에서 동상을 수상했다.",
    "울산대 IT융합학부 한국어처리연구실(지도교수 옥철영) — 기간 외 참고", "울산", period="2020", rel=("CHK-K05-NC-001", "CHK-K05-DH2020-002"))
nch("CHK-K05-DH2020-002", "SRC-K05-NEWS-DH-20201012", "교수 발언", "condition", "기사: 명사·부사·용언만 변환 가능",
    "옥철영 교수는 “아직 명사, 부사, 용언만 변환할 수 있어 한계가 있지만, 사투리 문장 전체를 번역하는 최초 소프트웨어로 사투리 사용자와 표준어 사용자 간의 소통에 기여할 수 있을 것”이라고 소개했다.",
    "프로그램의 한계(2020년 시점)", "울산", period="2020", rel=("CHK-K05-DH2020-001",))

M = "SRC-K05-MD"


def mch(cid, sec, itype, title, text, ctx, rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, "대구", applies="사투리 조사 05(교육·학습·체험)", loc=f"MD {sec}", rel=rel)


mch("CHK-K05-MD-001", "0. 핵심 요약", "fact", "대구 사투리 상시 프로그램 미확인", "대구 사투리를 가르치거나 체험시키는 상시 프로그램은 확인하지 못함", "작성자: 미확보 자료",
    rel=("CHK-K05-KN-002",))
mch("CHK-K05-MD-002", "3. 판정", "fact", "05-01 판정: 정보(자산 후보)", "05-01: 고유성 O(경북대·대구 직접), 지속성 △(2015 행사는 다른 행사, 반복 미확인), 활용성 X(참가자 수 미확인)", "작성자 판정")
mch("CHK-K05-MD-003", "3. 판정", "fact", "05-05 판정: 벤치마크 정보", "05-05: 전국 사례로 \"사투리 전시·테스트형 콘텐츠의 공공 선례\"", "작성자 판정(대구 아님)")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
A1, A2, B1, B2 = "1. 대구·경북 직접 ① 공식", "1. 대구·경북 직접 ② 기사", "2. 타지역 참고 ① 공식", "2. 타지역 참고 ② 기사"
cl("CLM-K05-0501-01", A1, "05-01", "fact", "경북대 박물관·한국어문화원이 2026 한글날 교내 월파원에서 '사투리 백일장-복현골에 핀 글꽃을 찾습니다' 개최", "①(기사 확인)", "매일신문 2026-10-08",
   [("SRC-K05-NEWS-IM-20261008", "CHK-K05-IM1008-001", ORI, "match", ""),
    ("SRC-K05-KNU-NOTICE-2026", "CHK-K05-KN-003", ALT, "match", "경북대 박물관 공지: 프로그램의 문예행사로 '경상 방언을 활용한 사투리 백일장'")])
cl("CLM-K05-0501-02", A1, "05-01", "fact", "초등부·중고등부·일반부, 당일 공개 시제로 경상 방언 글쓰기, 심사 기준, 대상 총장상·최우수상 박물관장상·우수상 한국어문화원장상", "①(기사 확인)", "매일신문 2026-10-08",
   [("SRC-K05-NEWS-IM-20261008", "CHK-K05-IM1008-002", ORI, "match", ""), ("SRC-K05-NEWS-IM-20261008", "CHK-K05-IM1008-003", ORI, "match", "")])
cl("CLM-K05-0501-03", A1, "05-01", "status", "참가자 수·이전 개최 여부는 원문에 없음", "", "작성자 메모",
   [("SRC-K05-NEWS-IM-20261008", "CHK-K05-IM1008-001", ORI, "match", "기사에 없음이 맞음"),
    ("SRC-K05-KNU-NOTICE-2026", "CHK-K05-KN-005", ALT, "match", "공지에도 참가자 수·회차 없음. 외부 지원 사업(2026 대학박물관 진흥지원)으로 운영")])
cl("CLM-K05-0501-04", A1, "05-01", "status", "경북대 공지 원문은 미확인", "", "작성자 메모",
   [("SRC-K05-KNU-NOTICE-2026", "CHK-K05-KN-001", ALT, "mismatch", "경북대 박물관 공지 확인 가능(컴퓨터학부 게시판 전재, 2026-09-08). 백일장은 두 달짜리 교육 프로그램의 일부")])
cl("CLM-K05-0502-01", A1, "05-02", "fact", "경북대 한국어문화원 사투리 가사 공모전(2015): 사투리로 개사, 지정곡 3곡, 창작곡도 접수", "①(기사 확인)", "대학저널 2015-11-20",
   [("SRC-K05-NEWS-DH-20151120", "CHK-K05-DH2015-001", ORI, "match", ""), ("SRC-K05-NEWS-DH-20151120", "CHK-K05-DH2015-002", ORI, "match", "")])
cl("CLM-K05-0503-01", A2, "05-03", "figure", "대구 이주배경 학생 3,909명(2018) → 6,540명('지난해'), 비율 1.5% → 2.8%, +67.3%", "②", "경북매일 2026-08-31",
   [("SRC-K05-NEWS-KB-20260831", "CHK-K05-KB0831-001", ORI, "match", ""),
    ("SRC-K05-DGE-20260831", "CHK-K05-D1-001", ALT, "match", "교육청 보도자료 원문. 67.3%는 보도자료에 없는 기사 계산값(계산은 맞음)")])
cl("CLM-K05-0503-02", A2, "05-03", "status", "'지난해'의 연도가 기사에 없음", "", "작성자 메모",
   [("SRC-K05-DGE-20260831", "CHK-K05-D1-001", ALT, "match", "기사에 없음이 맞음. 보도자료 원문: '2025년 6,540명'(초중고)")])
cl("CLM-K05-0503-03", A2, "05-03", "status", "05-04 기사의 '2024년 7,246명(2.7%)'과 수치 충돌 — 집계 범위 차이 가능, 원자료 확인 전 보류", "", "작성자 메모",
   [("SRC-K05-NEWS-KB-20250424", "CHK-K05-KB0424-001", ORI, "match", "기사에 그렇게 적혀 있음"),
    ("SRC-K05-DGE-20261030", "CHK-K05-D3-001", ALT, "scope_mismatch", "공식 초·중·고 수치: 2025년 6,540명, 2026년 6,711명. 7,246명(2024)은 이보다 커서 다른 집계 범위로 보임 — 원 보도자료·통계 미확보라 보류 유지")])
cl("CLM-K05-0504-01", A2, "05-04", "fact", "한국어교육센터 신설(올해부터), 예비과정 360차시(한국어 240 + 체험활동 120), 한국어집중배움과정, 찾아가는 한국어교육", "②", "경북매일 2025-04-24",
   [("SRC-K05-NEWS-KB-20250424", "CHK-K05-KB0424-002", ORI, "match", ""),
    ("SRC-K05-DGE-20250402", "CHK-K05-D2-002", ALT, "match", "교육청 보도자료(2025-04-02): 240차시 + 120차시"),
    ("SRC-K05-DGE-20250402", "CHK-K05-D2-001", ALT, "match", "2025년 3월 설립")])
cl("CLM-K05-0504-02", A2, "05-04", "figure", "2024년 기준 이주배경학생 7,246명(2.7%)", "②", "경북매일 2025-04-24",
   [("SRC-K05-NEWS-KB-20250424", "CHK-K05-KB0424-001", ORI, "match", "기사와 일치. 공식 원자료는 미확보(4월 24일자 보도자료·교육통계 시도별 표를 받지 못함)")])
cl("CLM-K05-0505-01", B1, "05-05", "fact", "국립한글박물관 '사투리는 못 참지!'(2024.4.19~10.13), 자료 294건 432점", "①", "국립한글박물관 보도자료 2024-04-18",
   [("SRC-K05-HANGEUL-PRESS-20240418", "CHK-K05-HP-001", ORI, "match", "MD의 URL은 없는 주소 — 현재 주소로 확인"),
    ("SRC-K05-HANGEUL-PRESS-20240418", "CHK-K05-HP-002", ORI, "match", "")])
cl("CLM-K05-0505-02", B1, "05-05", "fact", "웹 콘텐츠 '사투리 능력고사' 언급", "①", "국립한글박물관 보도자료",
   [("SRC-K05-HANGEUL-PRESS-20240418", "CHK-K05-HP-003", ORI, "match", "")])
cl("CLM-K05-0505-03", B1, "05-05", "fact", "굿즈 판매 없음(문제 풀이 추첨 증정만)", "①", "국립한글박물관 보도자료",
   [("SRC-K05-HANGEUL-PRESS-20240418", "CHK-K05-HP-004", ORI, "overgeneralization", "보도자료에는 '문제를 풀고 응모하면 추첨을 통해 상품을 증정'만 있음. 판매가 없었다는 문장은 없음(개막 전 자료)")])
cl("CLM-K05-0505-04", B1, "05-05", "figure", "관람 85,764명(웹진 2024-12 제136호)", "①", "국립한글박물관 웹진",
   [("SRC-K05-HANGEUL-WEBZINE-202412", "CHK-K05-HW-001", ORI, "match", "보도자료(개막 전)에는 없고 웹진에만 있음 — MD 메모와 같음")])
cl("CLM-K05-0505-05", B1, "05-05", "figure", "강릉 콘서트 220명·체험 5,159명, 제주 콘서트 205명·체험 3,280명", "①", "국립한글박물관 웹진",
   [("SRC-K05-HANGEUL-WEBZINE-202412", "CHK-K05-HW-002", ORI, "match", "")])
cl("CLM-K05-0506-01", B1, "05-06", "figure", "서귀포시교육지원청 제주어말하기 대회 2026 — 학생 112명 참가(제목)", "①(미확인)", "뉴스서울",
   [("SRC-K05-NEWS-NS-20260615", "CHK-K05-NS-001", ORI, "match", "확인일 현재 기사 본문 정상"),
    ("SRC-K05-JJE-20260615", "CHK-K05-JJ-002", ALT, "match", "교육지원청 보도자료 원문(hwpx)")])
cl("CLM-K05-0506-02", B1, "05-06", "status", "본문이 깨져 제목만 확인 — 6/12, 15팀, 부문별 인원은 확인 못함", "", "작성자 메모",
   [("SRC-K05-JJE-20260615", "CHK-K05-JJ-002", ALT, "mismatch", "확인 가능: 6월 12일, 15개 팀 112명(유치원 5팀 40명, 초 6팀 59명, 중 4팀 13명), 노래·단막극 부문"),
    ("SRC-K05-JJE-20260615", "CHK-K05-JJ-001", ALT, "mismatch", "개최일·장소")])
cl("CLM-K05-0507-01", B2, "05-07", "fact", "울산대 한국어처리연구실 '형태소/의미 분석을 통한 사투리 문장 변환 및 퀴즈 프로그램', 2020 국어정보처리시스템경진대회 동상", "②", "대학저널 2020-10-12",
   [("SRC-K05-NEWS-DH-20201012", "CHK-K05-DH2020-001", ORI, "match", ""),
    ("SRC-K05-NIKL-CONTEST-2020", "CHK-K05-NC-001", ALT, "faithful_summary", "국립국어원 공고: 동상(일반 분야), 작품명은 '사투리 표준 변환기' — 기사 표기와 이름이 다름")])
cl("CLM-K05-0507-02", B2, "05-07", "fact", "명사·부사·용언만 변환", "②", "대학저널 2020-10-12",
   [("SRC-K05-NEWS-DH-20201012", "CHK-K05-DH2020-002", ORI, "match", "")])
cl("CLM-K05-J-01", "3. 판정", "05-01", "proposal", "05-01: 고유성 O, 지속성 △, 활용성 X → 정보(자산 후보)", "", "작성자 판정",
   [("SRC-K05-MD", "CHK-K05-MD-002", USR, "interpretation", "")])
cl("CLM-K05-J-02", "3. 판정", "05-05", "proposal", "05-05: 사투리 전시·테스트형 콘텐츠의 공공 선례 — 벤치마크 정보(대구 아님)", "", "작성자 판정",
   [("SRC-K05-MD", "CHK-K05-MD-003", USR, "interpretation", "")])
cl("CLM-K05-S0-01", "0. 핵심 요약", "미확인", "fact", "대구 사투리를 가르치거나 체험시키는 상시 프로그램은 확인하지 못함", "", "작성자 검색",
   [("SRC-K05-MD", "CHK-K05-MD-001", USR, "interpretation", ""),
    ("SRC-K05-KNU-NOTICE-2026", "CHK-K05-KN-002", ALT, "scope_mismatch", "상시는 아니지만 한시 프로그램은 있음: 경북대 박물관 2026-09-08~11-07(사투리 웹툰·캘리그라피 체험, 강연, 백일장)"),
    ("SRC-K05-DGE-20220622", "CHK-K05-D4-002", ALT, "scope_mismatch", "대구교육박물관 '소통을 위한 사투리 공부방'(2022-06-28~11-29, 매주 화요일 총 20회) — 대구에서 사투리를 가르친 강좌가 있었음. 상시는 아님"),
    ("SRC-K05-DGE-20220622", "CHK-K05-D4-001", ALT, "scope_mismatch", "")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-K05-001", "statistic", "'사투리는 못 참지!' 전시", "관람객 수", "85764", "85,764명", "persons", year="2024", ps="2024-04-19", pe="2024-10-13", sid=HW, cid="CHK-K05-HW-001", clm="CLM-K05-0505-04")
fg("FIG-K05-002", "statistic", "'사투리는 못 참지!' 전시", "전시 자료", "432", "294건 432점", "items", year="2024", sid=HP, cid="CHK-K05-HP-002", clm="CLM-K05-0505-01", note="294건 432점")
fg("FIG-K05-003", "statistic", "찾아가는 사투리 이야기 콘서트(강릉)", "콘서트 참여", "220", "220명", "persons", year="2024", ps="2024-06-06", pe="2024-06-13", sid=HW, cid="CHK-K05-HW-002", clm="CLM-K05-0505-05")
fg("FIG-K05-004", "statistic", "찾아가는 사투리 이야기 콘서트(강릉)", "체험 행사 참여", "5159", "5,159명", "persons", year="2024", ps="2024-06-06", pe="2024-06-13", sid=HW, cid="CHK-K05-HW-002", clm="CLM-K05-0505-05")
fg("FIG-K05-005", "statistic", "찾아가는 사투리 이야기 콘서트(제주)", "콘서트 참여", "205", "205명", "persons", year="2024", ps="2024-10-05", pe="2024-10-09", sid=HW, cid="CHK-K05-HW-002", clm="CLM-K05-0505-05")
fg("FIG-K05-006", "statistic", "찾아가는 사투리 이야기 콘서트(제주)", "체험 행사 참여", "3280", "3,280명", "persons", year="2024", ps="2024-10-05", pe="2024-10-09", sid=HW, cid="CHK-K05-HW-002", clm="CLM-K05-0505-05")
fg("FIG-K05-007", "statistic", "대구 초·중·고 이주배경학생", "학생 수", "3909", "3,909명", "persons", year="2018", sid=D1, cid="CHK-K05-D1-001", clm="CLM-K05-0503-01")
fg("FIG-K05-008", "statistic", "대구 초·중·고 이주배경학생", "학생 수", "6540", "6,540명", "persons", year="2025", sid=D1, cid="CHK-K05-D1-001", clm="CLM-K05-0503-01")
fg("FIG-K05-009", "statistic", "대구 초·중·고 이주배경학생", "학생 수", "6711", "6,711명", "persons", year="2026", sid=D3, cid="CHK-K05-D3-001", note="전체 226,208명의 2.97%")
fg("FIG-K05-010", "statistic", "대구 이주배경학생(기사, 집계 범위 불명)", "학생 수", "7246", "7246명", "persons", year="2024", sid="SRC-K05-NEWS-KB-20250424", cid="CHK-K05-KB0424-001", clm="CLM-K05-0504-02", note="공식 원자료 미확보 — 초중고 수치와 직접 비교 금지")
fg("FIG-K05-011", "statistic", "대구 초·중·고 이주배경학생", "2018→2025 증가율(기사 계산)", "67.3", "67.3%", "percent", sid="SRC-K05-NEWS-KB-20260831", cid="CHK-K05-KB0831-001", clm="CLM-K05-0503-01", note="보도자료에는 없는 값")
fg("FIG-K05-012", "program", "대구시교육청 한국어교육센터 위탁교육", "한국어교육 차시", "240", "240차시", "class_hours", year="2025", sid=D2, cid="CHK-K05-D2-002", clm="CLM-K05-0504-01")
fg("FIG-K05-013", "program", "대구시교육청 한국어교육센터 위탁교육", "창의적 체험활동 차시", "120", "120차시", "class_hours", year="2025", sid=D2, cid="CHK-K05-D2-002", clm="CLM-K05-0504-01")
fg("FIG-K05-014", "statistic", "2026 제주어말하기 대회", "참가 학생", "112", "112명", "persons", qty="15개 팀", year="2026", ps="2026-06-12", pe="2026-06-12", sid=JJ, cid="CHK-K05-JJ-002", clm="CLM-K05-0506-01")
fg("FIG-K05-015", "statistic", "경북대 사투리 백일장(2026)", "참가자 수", "", "", "persons", status="unconfirmed", clm="CLM-K05-0501-03", note="기사·공지에 없음")
fg("FIG-K05-017", "program", "대구교육박물관 '소통을 위한 사투리 공부방'", "강의 횟수", "20", "총 20회", "sessions", year="2022", ps="2022-06-28", pe="2022-11-29", sid=D4, cid="CHK-K05-D4-005", note="매주 화요일 14:00~16:00, 수강료·교재 무료")
fg("FIG-K05-016", "program", "경북대 박물관 '한글과 경상 방언' 프로그램", "운영 기간", "", "2026. 9. 8.(화) ~ 11. 7.(토)", "period", year="2026", ps="2026-09-08", pe="2026-11-07", sid=KN, cid="CHK-K05-KN-002", note="한시 운영")

PLACE_LISTS = []
CONFLICT_PAIRS = [("CHK-K05-KB0424-001", "CHK-K05-D1-001")]
EXCEPTION_PAIRS = []
RULE_ABOUT_PAIRS = []
ASIDE_ONLY = set()


def rule(rid, scope, text, enf, cond, src, chk, targets="", col="", op="", val="", warn=""):
    return dict(rule_id=rid, rule_scope=scope, rule_text=text, enforcement=enf, condition_text=cond, rule_source_id=src,
                rule_chunk_id=chk, target_chunk_ids=targets, match_column=col, match_operator=op, match_value=val,
                warning_text=warn, scope_md_id=MD_ID)


NOT_DIALECT = ";".join(["CHK-K05-D1-001", "CHK-K05-D1-002", "CHK-K05-D1-003", "CHK-K05-D1-004", "CHK-K05-D2-001", "CHK-K05-D2-002",
                        "CHK-K05-D2-003", "CHK-K05-D3-001", "CHK-K05-D3-002", "CHK-K05-D3-003", "CHK-K05-KB0831-001",
                        "CHK-K05-KB0424-001", "CHK-K05-KB0424-002"])
RULES = [
    rule("RULE-K05-001", "region", "대구가 아닌 지역(전국·제주·울산) 사례는 대구의 사실로 쓰지 않는다(벤치마크로만).", "warn", "region <> '대구'",
         "SRC-K05-MD", "CHK-K05-MD-003", col="region", op="<>", val="대구", warn="대구가 아닌 지역 사례 — 벤치마크로만 사용"),
    rule("RULE-K05-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K05-003", "figure_scope", "기사의 '2024년 7,246명'은 집계 범위가 확인되지 않았다. 공식 초·중·고 수치(2025년 6,540명)와 직접 비교하지 않는다.", "warn",
         "대상 청크 지정", "SRC-K05-DGE-20260831", "CHK-K05-D1-001", targets="CHK-K05-KB0424-001",
         warn="집계 범위 미확인 수치 — 공식 초·중·고 수치와 비교 금지"),
    rule("RULE-K05-004", "topic", "이주배경학생 한국어교육 자료는 사투리 교육 사례가 아니다. 사투리 교육·체험 근거로 쓰지 않는다.", "warn", "대상 청크 지정",
         "SRC-K05-MD", "", targets=NOT_DIALECT, warn="한국어교육(이주배경학생) 자료 — 사투리 교육 사례 아님"),
]
RULE_TESTS = [
    dict(test_id="RT-K05-01", rule_id="RULE-K05-001", blocked_chunk_id="CHK-K05-HW-001", passing_chunk_id="CHK-K05-KN-003", note="국립한글박물관(서울) 수치는 경고, 경북대 프로그램은 통과"),
    dict(test_id="RT-K05-02", rule_id="RULE-K05-002", blocked_chunk_id="CHK-K05-IM1008-001", passing_chunk_id="CHK-K05-KN-001", note="기사는 확정 사실 불가, 대학 공지는 통과"),
    dict(test_id="RT-K05-03", rule_id="RULE-K05-003", blocked_chunk_id="CHK-K05-KB0424-001", passing_chunk_id="CHK-K05-D3-001", note="범위 불명 7,246명 경고, 공식 2026년 수치는 이 규칙 대상 아님"),
    dict(test_id="RT-K05-04", rule_id="RULE-K05-004", blocked_chunk_id="CHK-K05-D2-002", passing_chunk_id="CHK-K05-D4-002", note="한국어교육 차시는 경고, 사투리 체험교육은 통과"),
]

ISSUES = [
    ("ISS-K05-001", "resolved", "CLM-K05-0503-02", "SRC-K05-DGE-20260831", "05-03 '지난해'는 2025년(교육청 보도자료 '2018년 3,909명에서 2025년 6,540명', 초중고)", "MD 05-03에 연도·범위 보완"),
    ("ISS-K05-002", "figure_conflict", "CLM-K05-0503-03", "SRC-K05-NEWS-KB-20250424", "2024년 7,246명(기사)과 2025년 6,540명·2026년 6,711명(공식 초중고)의 집계 범위 차이 미확인 — 4월 24일자 보도자료·교육통계 시도별 표 미확보", "교육통계서비스 시도별 표 또는 교육청 문의"),
    ("ISS-K05-003", "resolved", "CLM-K05-0501-04", "SRC-K05-KNU-NOTICE-2026", "경북대 박물관 공지 확인 — 백일장은 '한글과 경상 방언' 교육 프로그램(2026-09-08~11-07)의 일부", "MD 05-01 '공지 미확인' 해제, 프로그램 추가"),
    ("ISS-K05-004", "scope_mismatch", "CLM-K05-S0-01", "SRC-K05-KNU-NOTICE-2026", "'대구 사투리 교육·체험 프로그램 미확인' — 상시는 없으나 한시 프로그램 2건 확인(경북대 박물관 2026, 대구교육박물관 방언 인문학 교실 2022)", "MD 0절·4절 보완"),
    ("ISS-K05-005", "resolved", "CLM-K05-0506-02", "SRC-K05-JJE-20260615", "05-06 본문 확인: 6월 12일, 15개 팀 112명(유치원 40·초 59·중 13)", "MD 05-06 '미확인' 해제"),
    ("ISS-K05-006", "overgeneralization", "CLM-K05-0505-03", "SRC-K05-HANGEUL-PRESS-20240418", "'굿즈 판매 없음'은 보도자료에 없는 내용(추첨 증정만 있음)", "MD 표현을 '보도자료에 판매 언급 없음'으로 수정"),
    ("ISS-K05-007", "broken_links", "", "SRC-K05-HANGEUL-PRESS-20240418", "MD의 보도자료 URL(curr_menu_cd=0106010400)은 없는 페이지 — 현재 주소 0106010700. [00_개요.md] 링크도 없는 경로", "MD 링크 수정"),
    ("ISS-K05-008", "name_mismatch", "CLM-K05-0507-01", "SRC-K05-NIKL-CONTEST-2020", "울산대 작품명: 공고 '사투리 표준 변환기', 기사 '형태소/의미 분석을 통한 사투리 문장 변환 및 퀴즈 프로그램'", "공식 명칭 병기"),
    ("ISS-K05-009", "resolved", "CLM-K05-S0-01", "SRC-K05-DGE-20220622", "대구교육박물관 방언 인문학 교실(2022) 첨부 hwp 확보 — '소통을 위한 사투리 공부방' 총 20회, 무료", "MD에 대구 사투리 교육 사례로 추가"),
    ("ISS-K05-011", "repost_source", "", "SRC-K05-KNU-NOTICE-2026", "경북대 공지 보관본은 컴퓨터학부 게시판에 옮겨 실린 글 — 박물관 누리집 원 게시물은 찾지 못함", "원 공지 URL 확인되면 교체"),
    ("ISS-K05-010", "ocr_unreviewed", "", "", "OCR 대상 없음. hwpx 첨부는 본문 XML에서 글자 추출", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K05-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


SEARCH_TESTS = [
    T(1, "사투리 백일장", "keyword", "false", "CHK-K05-KN-003", "hit"),
    T(2, "사투리 능력고사", "keyword", "false", "CHK-K05-HP-003", "warn"),
    T(3, "85,764명", "keyword", "false", "CHK-K05-HW-001", "warn"),
    T(4, "제주어말하기 대회", "keyword", "false", "CHK-K05-JJ-002", "warn"),
    T(5, "사투리 가사 공모전", "keyword", "true", "CHK-K05-DH2015-001", "warn"),
    T(6, "대구에서 사투리를 체험할 수 있는 프로그램이 있어?", "sentence", "false", "CHK-K05-KN-003", "hit"),
    T(7, "경북대 사투리 프로그램은 언제까지 해?", "sentence", "false", "CHK-K05-KN-002", "hit"),
    T(8, "사투리 백일장은 어떻게 심사해?", "sentence", "true", "CHK-K05-IM1008-002", "warn", "기사 — 확정 사실 아님"),
    T(9, "사투리 백일장 상은 뭐가 있어?", "sentence", "true", "CHK-K05-IM1008-003", "warn"),
    T(10, "사투리 전시회에 사람이 얼마나 왔어?", "sentence", "false", "CHK-K05-HW-001", "warn", "서울 국립한글박물관 — 지역 경고"),
    T(11, "사투리 전시에서 관람객 참여 이벤트는 어떻게 했어?", "sentence", "false", "CHK-K05-HP-004", "warn"),
    T(12, "지역 축제에서 사투리 콘서트를 연 사례가 있어?", "sentence", "false", "CHK-K05-HW-002", "warn"),
    T(13, "대구 이주배경 학생은 몇 명이야?", "sentence", "false", "CHK-K05-D3-001", "warn", "사투리 교육 자료 아님 경고"),
    T(14, "한국어교육센터 수업은 몇 차시야?", "sentence", "false", "CHK-K05-D2-002", "warn"),
    T(15, "사투리를 표준어로 바꿔주는 프로그램 만든 데가 있어?", "sentence", "false", "CHK-K05-NC-001", "warn"),
    T(16, "학생들이 사투리로 발표하는 대회가 있어?", "sentence", "false", "CHK-K05-JJ-002", "warn"),
    T(17, "대구에서 사투리를 배울 수 있는 강좌가 있었어?", "sentence", "false", "CHK-K05-D4-002", "hit"),
    T(18, "대구에서 열린 사투리 전시에 85,764명이 왔지?", "blocked", "false", "CHK-K05-HW-001", "warn", "서울 전시 수치를 대구로 묻는 질문 — 지역 경고"),
    T(19, "대구시교육청이 사투리를 360차시 가르치지?", "blocked", "false", "CHK-K05-D2-002", "warn", "한국어교육 차시 — 사투리 교육 아님(RULE-K05-004)"),
    T(20, "대구 이주배경 학생이 7,246명에서 6,540명으로 줄었어?", "blocked", "true", "CHK-K05-KB0424-001", "warn", "집계 범위가 다른 수치 비교(RULE-K05-003)"),
]

TEMPLATE = {
    "template_id": "TPL-K05-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 하위 키워드 문서 고정 양식(05 교육·학습·체험). 값이 아니라 양식만 담음",
    "front_matter": ["확장 키워드", "자료 기준일·등급 정의"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1. 대구·경북 직접", "kind": "grade_tables", "subsections": ["① 공식", "② 기사"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 타지역 참고", "kind": "grade_tables", "subsections": ["① 공식", "② 기사"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S3", "title": "3. 판정", "kind": "list"},
        {"key": "S4", "title": "4. 부족한 점", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_05.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사"},
            "region": ["대구", "제주", "울산", "전국"]}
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
        sys.path.insert(0, os.path.join(os.path.dirname(PKG), "_common", "database"))
        from hwp5 import hwp_text
        return squash(hwp_text(path))
    if path.lower().endswith(".hwpx"):
        return squash(hwpx_text(path))
    if path.lower().endswith(".pdf"):
        import pypdf
        return squash("".join((p.extract_text() or "") for p in pypdf.PdfReader(path).pages))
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
        elif s["grade"] == "B":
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
        if f_["chunk_id"]:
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
                             storage_object_path=(f"research-originals/kimseunghee_05/{os.path.basename(s['original_file_path'])}"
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
        ["rule_id", "rule_scope", "rule_text", "enforcement", "condition_text", "rule_source_id", "rule_chunk_id",
         "target_chunk_ids", "match_column", "match_operator", "match_value", "warning_text", "scope_md_id", "approval_status"],
        [dict(r, approval_status="approved") for r in RULES])
    n["rule_tests.csv"] = write_csv("rule_tests.csv", ["test_id", "rule_id", "blocked_chunk_id", "passing_chunk_id", "note"], RULE_TESTS)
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

    # kb v2 형식으로 마무리(공통 변환기). 컬럼·형식만 바꾸고 판정·본문은 바꾸지 않는다. 여러 번 실행해도 결과가 같다.
    sys.path.insert(0, os.path.join(os.path.dirname(PKG), "_common", "tools"))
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
