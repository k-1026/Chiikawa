# -*- coding: utf-8 -*-
"""kimseunghee_14_SNS반응_유사축제효과.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K14 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "K14"
ACCESSED = "2026-11-30"
VERSION = "v1"

MD_ID = "MD-K14"
MD_PATH = "local 리서치/kimseunghee_14_SNS반응_유사축제효과.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "13715baae3b29adfa13825619b9290b1a019da44"
MD_BLOB = "a6a49aa82edb0082df1837bd7c77dd0eb0627507"
MD_SOURCE_ID = "SRC-K14-MD"
MD_TITLE = "14. SNS·반응 / 사투리·언어 축제 기대효과"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main 13715ba, blob a6a49aa. 원본은 originals/SRC-K14-MD.md"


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


PUB_R = "해외 공공기관 공개 페이지"
SNAP_R = "기업·개인 누리집 — 원문 재배포 안 함, URL과 짧은 발췌만 기록"


def SNAP(id_, title, pub_name, url, pub, basis, snap, sha, notes="", grade="D"):
    return S(id_, title, pub_name, "official_web", grade, url, pub, basis, "확인일 현재 페이지", "curl", "url_only_copyright",
             "reference_only", SNAP_R, notes, snapshot=snap, snapshot_sha=sha)


SOURCES = [
    S("SRC-K14-MD", "14. SNS·반응 / 사투리·언어 축제 기대효과 (kimseunghee_14_SNS반응_유사축제효과.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·미확보 메모의 원본으로만 사용"),
    S("SRC-K14-NIA-RESEARCH-20260723", "The Fleadh, the Mòd and the Eisteddfod: Socio-economic considerations for national cultural festivals",
      "Northern Ireland Assembly Research and Information Service(북아일랜드 의회 연구정보처) — Research Matters 블로그", "official_web", "S",
      "https://www.assemblyresearchmatters.org/2026/07/23/the-fleadh-the-mod-and-the-eisteddfod-socio-economic-considerations-for-national-cultural-festivals/",
      "2026-07-23", "주소의 날짜 경로 /2026/07/23/", "확인일 현재 페이지", "curl", "stored", "approved", PUB_R,
      "의회 연구 블로그가 Mòd 2024 평가보고서·하일랜드 의회 문서·RCT 카운슬 자료를 옮겨 적은 2차 인용. 원 보고서는 확인하지 못함(MD: 404, 202)"),
    S("SRC-K14-BNG-MOD2019", "THE ROYAL NATIONAL MÒD REPORTS A £3.2 MILLION BOOST TO GLASGOW’S ECONOMY", "Bòrd na Gàidhlig(스코틀랜드 게일어 위원회)", "official_web", "S",
      "https://www.gaidhlig.scot/en/the-royal-national-mod-reports-a-3-2-million-boost-to-glasgows-economy/", "", "페이지에 게시일 표시 없음(첨부 경로는 2020/02)",
      "확인일 현재 페이지", "curl", "stored", "approved", PUB_R,
      "08 패키지에서 보관한 것과 같은 파일. MD 의 주소 ?p=4699 가 이 주소로 넘어감. 페이지의 'report' 링크는 언론 보도 분석 보고서라 산정 방법·표본은 확인하지 못함"),
    S("SRC-K14-WREXHAM-EISTEDDFOD", "Visitor figures reveal huge success of Wrexham Eisteddfod", "Wrexham County Borough Council(웨일스 렉섬 카운슬) 뉴스", "official_web", "S",
      "https://news.wrexham.gov.uk/visitor-figures-reveal-huge-success-of-wrexham-eisteddfod/", "", "페이지 'Last updated: April 1, 2026 10:43 am'(처음 올린 날은 표시 없음)",
      "2026-04-01 갱신본", "curl", "stored", "approved", PUB_R, "08 패키지에서 보관한 것과 같은 파일. 집계 방법(입장 횟수인지 고유 방문객인지)은 페이지에 없음"),
    NEWS("SRC-K14-NEWS-MECON-20260707", "아이돌 ‘무섭노' 말투에 국민 55.8% “그냥 사투리”로 인식", "M이코노미뉴스(최동환 기자)",
         "https://www.m-economynews.com/mobile/article.html?no=68518", "2026-07-07", "'등록 2026.07.07 21:29:19'", "mecon.html",
         "62f71f71afc0b098778624845c83e3167d5530aaa17af73d11147fe9ec7aceb4", "MD 14-01 출처. 개혁연구원 실시·개혁신당 발표 조사를 옮긴 기사"),
    NEWS("SRC-K14-NEWS-KHAN-20260707", "MBC경남 김현지 PD에 시청자 분노 폭발…“40년 사투리 쓴 나도 일베냐” 게시판 마비", "스포츠경향(강주일 기자)",
         "https://sports.khan.co.kr/article/202607070917003", "2026-07-07", "'입력 : 2026.07.07 09:17'", "khan_0707.html",
         "23a48f636d5e72a0c12c4cbb55dd9d57805c65275e4585ee41a968bdd0466bfb", "MD 14-02 출처"),
    NEWS("SRC-K14-NEWS-IM-20260821", "[로컬경제학] \"대구로 먹고 삽니다\"…조회수 넘어 돈이 된 '대구다움'", "매일신문(임소현 기자)",
         "https://www.imaeil.com/page/view/2026081815385103597", "2026-08-21", "'입력 2026-08-21 13:40:00 수정 2026-08-21 14:07:39'(URL 숫자는 20260818)", "imaeil_0818.html",
         "fc6a7ec2d9fd2df64e1ecba626c6504e7f31ecda5f1692b8d65c342176332c31", "MD 14-03 출처. 기사 전문에 '마피아'·'구독자' 글자 없음"),
    NEWS("SRC-K14-NEWS-KB-20240507", "대구 달서구, MZ 겨냥 관광홍보 창작 웹드라마 ‘큰 호응’", "경북매일(심상선 기자)", "https://kbmaeil.com/article/202405070393065",
         "2024-05-07", "'등록일 2024-05-07 19:58 게재일 2024-05-08 8면'", "kbmaeil_2024.html", "cce2d66b16bb37fc720500ef0b1a42c0563bdf896fdacb962175fabced45ece5",
         "MD 14-04 출처. 기사 전문에 '사투리' 글자 없음. MD 의 날짜 2024-05-08 은 지면 게재일"),
    SNAP("SRC-K14-MAILY-FARMING-20240214", "알고리즘 선택 받은 밈,콘텐츠 싹 알려드림(파밍레터 뉴스레터)", "파밍레터(maily 뉴스레터)", "https://maily.so/farmingletter/posts/d2b021e9",
         "2024-02-14", "페이지 '2024.02.14'", "maily.html", "57eabc6c69549cedfed139e128bad531c52dc958d7407ef926867fd296ed4153",
         "MD 14-05 출처. 조회수의 집계 주체·플랫폼·기준일은 없음. 인물 이름이 한 문단 안에서 '이용주'와 '김용주'로 엇갈림"),
    NEWS("SRC-K14-NEWS-EVENTSBASE-20230203", "£2.5m boost to Perth thanks to The Royal National Mòd 2022", "EVENTSBASE(행사 산업 매체)",
         "https://eventsbase.co.uk/2-5m-boost-to-perth-thanks-to-the-royal-national-mod-2022/", "2023-02-03", "'3 February 2023'", "eventsbase_perth.html",
         "934d75338f87129442c3f89719b32276aa19988e6ad741de12f87520801287a8", "MD 2-1 의 2022 Perth 출처. 기사에 산출 주체 없음"),
    NEWS("SRC-K14-NEWS-EVENTSBASE-20240315", "Increased participation in the Royal National Mòd brings £1.7 million boost to Paisley", "EVENTSBASE(행사 산업 매체)",
         "https://eventsbase.co.uk/increased-participation-in-the-royal-national-mod-brings-1-7-million-boost-to-paisley/", "2024-03-15", "'15 March 2024'",
         "eventsbase_paisley.html", "10fb70e3ee6ff9df1fa3c7a9c01388202e8018468585b3a12ef493c8bd1a3db9", "MD 2-1 의 2023 Paisley 출처(08 패키지와 같은 기사)"),
    NEWS("SRC-K14-NEWS-WREXHAMCOM-20260407", "175,000 attend Wrexham Eisteddfod in “huge success” for the county", "Wrexham.com(지역 매체)",
         "https://wrexham.com/news/175000-attend-wrexham-eisteddfod-in-huge-success-for-the-county-289179.html", "2026-04-07", "'April 7, 2026 at 12:15 pm'",
         "wrexhamcom.html", "f706b8a3d69fc53bdd60d123cf9ce9c69dde2233c50adfe7900a2b35e8291100", "MD 2-2 의 재보도 출처. 카운슬 발표를 옮긴 것으로 독립 검증 아님"),
    NEWS("SRC-K14-NEWS-BNW-20250401", "Cultural Events Set to Give North Wales Economy a Multi-Million Pound Boost", "Business News Wales",
         "https://businessnewswales.com/cultural-events-set-to-give-north-wales-economy-a-multi-million-pound-boost/", "2025-04-01",
         "메타 article:published_time 2025-04-01T05:45:34+00:00", "bnw.html", "5cbec6ae187610f9d9bf8fbbb95e7b98b718f1a0a85e90bf383f308a3a7062dc",
         "MD 2-2 의 사전 추정 출처(08 패키지와 같은 기사). 행사 전 발언(실적 아님)"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


NI, GD, WX = "SRC-K14-NIA-RESEARCH-20260723", "SRC-K14-BNG-MOD2019", "SRC-K14-WREXHAM-EISTEDDFOD"
ME, KH, IM, KM, ML, EP, EB, WC, BNW = ("SRC-K14-NEWS-MECON-20260707", "SRC-K14-NEWS-KHAN-20260707", "SRC-K14-NEWS-IM-20260821", "SRC-K14-NEWS-KB-20240507",
                                       "SRC-K14-MAILY-FARMING-20240214", "SRC-K14-NEWS-EVENTSBASE-20230203", "SRC-K14-NEWS-EVENTSBASE-20240315",
                                       "SRC-K14-NEWS-WREXHAMCOM-20260407", "SRC-K14-NEWS-BNW-20250401")

# --- 북아일랜드 의회 연구 블로그(공식, 보관 — 2차 인용) ---------------------------------
ch("CHK-K14-NI-001", NI, "블로그 본문", "Mòd 2024", "paragraph", "figure", "The Royal National Mòd 2024 Evaluation Report: 9,000 visitors to Oban, £3.6 million, 63 full-time jobs; survey of 464 attendees",
   "The Royal National Mòd 2024 Evaluation Report recorded 9,000 visitors to Oban and a generated £3.6 million for the local economy, with £1.9m in Gross Value Added (GVA). It also reported that the event supported the equivalent of 63 full-time jobs. In a survey of 464 attendees, 98% used local restaurants, cafés or pubs, 90% visited local shops, and 78% travelled to local attractions or places of interest. Visitors believed more strongly in the importance of Gaelic (78%) after the events and were encouraged to improve their Gaelic language skills (67%) as a result.",
   "스코틀랜드 게일어 축제 Royal National Mòd 2024 오반(Oban) 개최분: 방문객 9,000명, 지역경제 £3.6m, GVA £1.9m, 일자리 63 FTE. 참석자 464명 설문: 식당·카페·펍 이용 98%, 지역 상점 90%, 지역 명소 78%, 게일어의 중요성을 더 믿게 됨 78% — 의회 연구 블로그가 평가보고서를 옮긴 2차 인용",
   "해외", applies="스코틀랜드 Oban Royal National Mòd 2024", period="2024", loc="블로그 본문(Mòd 문단)", rel=("CHK-K14-NI-003",))
ch("CHK-K14-NI-003", NI, "블로그 본문", "Mòd 2025", "paragraph", "figure", "In 2025, the Lochaber Mòd: £3.9 million, over 9,400 visitors, 69 full time-equivalent jobs, 95%, 83%",
   "In 2025, the Lochaber Mòd generated a £3.9 million benefit to the local economy, welcoming over 9,400 visitors and supported an estimated 69 full time-equivalent jobs. Again, 95% of surveyed attendees visited local restaurants, cafés or pubs and 83% said they believed more strongly in the importance of Gaelic after visiting the Mòd.",
   "Royal National Mòd 2025 로카버(Lochaber) 개최분: 지역경제 £3.9m, 방문객 9,400명 이상, 69 FTE, 설문에서 식당·카페·펍 95%, 게일어의 중요성을 더 믿게 됨 83% — 2차 인용",
   "해외", applies="스코틀랜드 Lochaber Royal National Mòd 2025", period="2025", loc="블로그 본문(Mòd 문단)", rel=("CHK-K14-NI-001",))
ch("CHK-K14-NI-004", NI, "블로그 본문", "Eisteddfod 2024", "paragraph", "figure", "In 2024, the Rhondda Cynon Taf Eisteddfod: 115,554 more visitors to the town centre of Pontypridd, 503 people volunteered",
   "In 2024, the Rhondda Cynon Taf Eisteddfod saw 115,554 more visitors to the town centre of Pontypridd than the previous year, 503 people volunteered at the events, and visitors were given discounted tickets to other local attractions.",
   "웨일스 National Eisteddfod 2024(론다 커논 타프): 폰티프리드 도심 방문객이 전년보다 115,554명 증가, 자원봉사 503명 — 2차 인용",
   "해외", applies="웨일스 Rhondda Cynon Taf Eisteddfod 2024", period="2024", loc="블로그 본문(Eisteddfod 문단)", rel=("CHK-K14-NI-005",))
ch("CHK-K14-NI-005", NI, "블로그 본문", "Eisteddfod 2025", "paragraph", "figure", "The 2025 Wrexham Eisteddfod saw 175,000 people visit; projections of up to £16 million",
   "The 2025 Wrexham Eisteddfod saw 175,000 people visit the festival and projections were for an economic benefit of up to £16 million for the local economy.",
   "웨일스 National Eisteddfod 2025 렉섬: 방문 175,000명, 경제효과는 최대 £16 million '전망'(실적 아님) — 2차 인용",
   "해외", applies="웨일스 Wrexham Eisteddfod 2025", period="2025", loc="블로그 본문(Eisteddfod 문단)", rel=("CHK-K14-WX-001", "CHK-K14-BNW-001"))

# --- 스코틀랜드 게일어 위원회(공식, 보관) ---------------------------------------------
ch("CHK-K14-GD-001", GD, "뉴스 본문", "첫 문단", "sentence", "figure", "The Royal National Mòd: £3.2 million generated for Glasgow’s local economy",
   "Last year saw another sensational year for Am Mòd Nàiseanta Rìoghail (The Royal National Mòd), with figures boasting a massive £3.2 million generated for Glasgow’s local economy.",
   "스코틀랜드 게일어 축제 Royal National Mòd 2019 글래스고 개최분의 지역 경제효과 £3.2m — 주최 측 의뢰 평가, 산정 방법은 페이지에 없음",
   "해외", applies="스코틀랜드 글래스고 Royal National Mòd", period="2019-10", loc="뉴스 본문 첫 문단", rel=("CHK-K14-GD-002", "CHK-K14-GD-003"))
ch("CHK-K14-GD-002", GD, "뉴스 본문", "둘째 문단", "sentence", "figure", "Mòd 2019: welcomed over 12,000 people; 81% of visitors here for the Mòd; spent £177 each day",
   "A recent economic impact report shows that the nine-day festival, which was held in Glasgow between 11th – 19th October 2019, welcomed over 12,000 people to the city.\nAn outstanding 81% of visitors that came to Glasgow were here to celebrate Scottish culture at the Mòd. The average visitor to Am Mòd Nàiseanta Rìoghail spent £177 each day while staying in the city, with close to 2/3rd of these stating they would come back to Glasgow again.",
   "Mòd 2019 는 10월 11~19일 9일 동안 글래스고에서 열렸고 12,000명 넘게 방문. 방문자의 81%가 Mòd 때문에 왔고 1일 평균 지출 £177",
   "해외", applies="스코틀랜드 글래스고 Royal National Mòd", period="2019-10-11~2019-10-19", loc="뉴스 본문 둘째 문단", rel=("CHK-K14-GD-001",))
ch("CHK-K14-GD-003", GD, "뉴스 본문", "보고서 작성 주체", "sentence", "condition", "The report was generated by STR & The Glamis Consultancy on behalf of Am Mòd Nàiseanta Rìoghail",
   "The report, which was generated by STR & The Glamis Consultancy on behalf of Am Mòd Nàiseanta Rìoghail, further highlights the importance of the festival, not only as part of Scotland’s cultural calendar, but for the city of Glasgow’s tourism numbers.",
   "Mòd 2019 경제효과 보고서는 주최 측을 대신해 STR 과 Glamis Consultancy 가 작성 — 주최 측 의뢰 평가",
   "해외", applies="Royal National Mòd 2019 경제효과 보고서", period="2019", loc="뉴스 본문", rel=("CHK-K14-GD-001",))

# --- 웨일스 렉섬 카운슬(공식, 보관) ---------------------------------------------------
ch("CHK-K14-WX-001", WX, "뉴스 본문", "첫 문단", "sentence", "figure", "Wrexham Eisteddfod welcomed 175,000 visitors throughout the week",
   "Visitor figures confirm Wrexham Eisteddfod welcomed 175,000 visitors throughout the week.\nHosted on the outskirts of Wrexham in August 2025, the visitor figures have now confirmed 175,000 visitors attended, welcoming more Welsh speakers than ever before.",
   "웨일스 National Eisteddfod(웨일스어 문화 축제) 2025 렉섬 개최분의 주간 방문객 175,000명 — 렉섬 카운슬 발표. 집계 방법은 페이지에 없음",
   "해외", applies="웨일스 렉섬(Wrexham) National Eisteddfod", period="2025-08", loc="뉴스 본문 첫 문단", rel=("CHK-K14-WC-001", "CHK-K14-BNW-002"))

# --- 기사·뉴스레터(참고, 미보관) -------------------------------------------------------
nch("CHK-K14-ME-001", ME, "조사 결과", "figure", "기사: '무섭노' 표현 '지역 사투리로 볼 수 있다' 55.8%, '일베식 표현' 16.7%, '잘 모르겠다' 27.5%",
    "이번 조사에서 '무섭노' 표현을 '지역 사투리로 볼 수 있다'는 응답은 55.8%로 집계됐다. 반면 '일베식 표현으로 볼 수 있다'는 응답은 16.7%였으며, '잘 모르겠다'는 27.5%였다.",
    "아이돌의 '무섭노' 말투 논란에 대한 여론조사 결과 — 개혁연구원 실시·개혁신당 발표, 500명 표본. 한 사건에 대한 조사이고 사투리 호감도 조사가 아님", "전국", period="2026-07", rel=("CHK-K14-ME-002", "CHK-K14-ME-005"))
nch("CHK-K14-ME-002", ME, "조사 방법", "condition", "기사: 조사는 7월 6~7일 전국 만 18세 이상 남녀 500명, 무선 RDD 100% ARS, 응답률 0.53%, ±4.4%포인트",
    "조사는 7월 6~7일 전국 만 18세 이상 남녀 500명을 대상으로 무선 RDD 100% ARS 자동응답 방식으로 진행됐다 응답률은 0.53%, 표본오차는 95% 신뢰수준에서 ±4.4%포인트이며, 가중치는 성별·연령·지역을 기준으로 행정안전부 2026년 6월 주민등록 인구를 반영한 림가중 방식을 적용했다.",
    "'무섭노' 여론조사의 표본·방법·응답률 — 응답률 0.53%로 낮음", "전국", period="2026-07-06~2026-07-07", rel=("CHK-K14-ME-001",))
nch("CHK-K14-ME-003", ME, "논란 인지도", "figure", "기사: '무섭노' 발언 논란에 대한 인지도 70.6%('잘 안다' 44.0%, '조금 안다' 26.6%)",
    "'무섭노' 발언 논란에 대한 인지도는 70.6%로 나타났다. '잘 안다'는 응답이 44.0%, '조금 안다'가 26.6%였고, '모른다'는 29.3%였다.",
    "'무섭노' 논란을 아는 응답자 비율", "전국", period="2026-07", rel=("CHK-K14-ME-001",))
nch("CHK-K14-ME-004", ME, "정치 성향 단정", "figure", "기사: 말투로 정치 성향을 단정하는 것은 '적절하지 않다' 68.1%",
    "말투나 표현을 이유로 특정 정치 성향을 단정하는 것에 대해서는 '적절하지 않다'는 응답이 68.1%였으며, '적절하다'는 13.2%, '잘 모르겠다'는 18.7%였다.",
    "말투·표현으로 정치 성향을 단정하는 데 대한 응답", "전국", period="2026-07", rel=("CHK-K14-ME-001",))
nch("CHK-K14-ME-005", ME, "조사 주체·주의", "condition", "기사: 개혁신당 발표, 개혁연구원 실시 — 연령대별 표본 수 71~99명 수준",
    "이런 가운데 개혁신당은 관련 조사를 7일 발표했다.\n개혁연구원은 연령대별 표본 수가 71~99명 수준인 만큼 세부 결과 해석에는 주의가 필요하다고 설명했다.",
    "여론조사의 발표 주체(정당)와 연령대별 표본 수 주의 — 연령별 수치는 표본이 작음", "전국", period="2026-07", rel=("CHK-K14-ME-001",))
nch("CHK-K14-KH-001", KH, "경위", "fact", "기사: 연출자가 “무섭노”라고 말하자 원이가 “무섭노. 조명부터 무서운데”라고 답한 것이 화근",
    "영상 속 연출자가 “여기 덜컹 소리가 났다. 뭐야 무섭노”라고 말하자, 원이가 “무섭노. 조명부터 무서운데”라고 답한 것이 화근이 됐다.",
    "'무섭노' 논란의 시작 — 리센느 원이의 유튜브 콘텐츠에서 연출자가 먼저 쓴 표현을 원이가 받아 답함", "경남", period="2026-06", rel=("CHK-K14-KH-002",))
nch("CHK-K14-KH-002", KH, "경위", "fact", "기사: 김현지 PD는 지난 1일 자신의 SNS를 통해 “무척 속상했다”며 공개 저격",
    "이에 김현지 PD는 지난 1일 자신의 SNS를 통해 “여성 아이돌과 PD가 사이좋게 ‘노노’를 주고받고 있어 무척 속상했다”며 “혐오 표현에 뿌리를 둔 표현임을 알았을 때의 선택은 태도의 영역”이라고 공개 저격에 나섰다.",
    "MBC경남 PD 가 7월 1일 SNS 로 표현을 문제 삼음", "경남", period="2026-07-01", rel=("CHK-K14-KH-001", "CHK-K14-KH-003"))
nch("CHK-K14-KH-003", KH, "시청자 게시판", "fact", "기사: 7일 오전 MBC경남 시청자 게시판에 공식 사과와 징계를 요구하는 항의 글",
    "7일 오전 MBC경남 공식 홈페이지 시청자 게시판에는 김현지 PD의 공식 사과와 징계를 요구하는 항의 글이 실시간으로 쏟아지고 있다.",
    "MBC경남 시청자 게시판 항의(7월 7일) — 게시글 수는 기사에 없음", "경남", period="2026-07-07", rel=("CHK-K14-KH-002",))
nch("CHK-K14-KH-004", KH, "경위", "fact", "기사: 일부 커뮤니티에서 ‘-노’ 표현이 일베 용어라는 주장이 제기됐다(기사가 주장으로 구분)",
    "이후 일부 커뮤니티에서 의문문에 붙는 ‘-노’라는 표현이 극우 성향 커뮤니티 ‘일간베스트저장소(일베)’에서 고(故) 노무현 대통령을 비하할 때 쓰는 용어라는 주장이 제기됐다.",
    "'일베 표현' 주장은 일부 커뮤니티의 주장이라고 기사가 구분해 적음", "경남", period="2026-07", rel=("CHK-K14-KH-001",))
nch("CHK-K14-IM-001", IM, "광고 문단", "fact", "기사: 지역 가게와 기업이 이들에게 광고를 맡기고, 콘텐츠를 본 사람들은 실제 가게와 관광시설을 찾아 나섰다",
    "지역 가게와 기업이 이들에게 광고를 맡기고, 콘텐츠를 본 사람들은 실제 가게와 관광시설을 찾아 나섰다.",
    "대구 사투리·일상 콘텐츠 창작자에게 지역 가게·기업이 광고를 맡긴다는 일반 서술. 특정 광고주 사례나 구독자·조회수는 기사에 없음", "대구", period="2026-08", rel=("CHK-K14-IM-002",))
nch("CHK-K14-IM-002", IM, "대구타이슨형제들", "fact", "기사: '대구타이슨형제들' 박경민(30)·성기태(30) 씨 — 중구 교동에서 활어 횟집을 운영",
    "촬영을 마친 '대구타이슨형제들' 박경민(30·오른쪽)·성기태(30) 씨가 방금 찍은 영상을 휴대전화로 돌려보고 있다.\n중구 교동에서 활어 횟집을 운영 중인 이들은 일주일에 한 번 만나 소재와 시나리오를 함께 짜고, 거리에서 찍은 영상을 그 자리에서 확인하며 다음 편을 구상한다.",
    "숏폼 크리에이터 대구타이슨형제들 소개. 이들의 구독자·조회수는 기사에 없음", "대구", period="2026-08", rel=("CHK-K14-IM-001",))
nch("CHK-K14-IM-003", IM, "워효", "fact", "기사: SNS '대구툰'을 운영하는 워효 작가는 대구의 사투리와 일상을 만화로 풀어냄",
    "SNS '대구툰'을 운영하는 워효 작가가 태블릿PC로 콘텐츠를 제작하고 있다. 워효 작가는 대구의 사투리와 일상, 지역민의 경험을 만화로 풀어내며 공감을 얻고 있다.",
    "'대구툰' 워효 작가 소개(사진 설명). 구독자·조회수는 기사에 없음", "대구", period="2026-08")
nch("CHK-K14-IM-004", IM, "다른 창작자", "figure", "기사: 사투리와 억양 차이를 다룬 영상 가운데는 조회 수가 1천만회에 가까이 나온 것들도 여럿",
    "이런 사투리와 억양 차이를 다룬 영상 가운데는 조회 수가 1천만회에 가까이 나온 것들도 여럿이다.",
    "'은현인디'(류은현, 대구 출신·안양 거주)의 사투리 영상 조회 수 — 대구타이슨형제들·워효의 수치가 아님", "대구", period="2026-08")
nch("CHK-K14-IM-005", IM, "다른 창작자", "figure", "기사: 7개월 동안 140편이 넘는 영상을 올렸지만 팔로워는 1천 명을 넘지 못했다",
    "7개월 동안 140편이 넘는 영상을 올렸지만 팔로워는 1천 명을 넘지 못했다.",
    "'노빠꾸 시골쥐의 상경일기'(류채우, 대구 출신·서울 거주)의 초기 상황 — 대구타이슨형제들·워효의 수치가 아님", "대구", period="2026-08")
nch("CHK-K14-KM-001", KM, "조회수", "figure", "기사: 달서구 웹드라마 ‘달프의 하루’ 조회수 50만 회, ‘헤픈웨딩’ 조회수 233만회",
    "앞서 달서구는 지난 2022년부터 자체 웹드라마를 제작해 같은 해 ‘달프의 하루’ 조회수 50만 회, 지난해 ‘헤픈웨딩’ 조회수 233만회를 기록하며 웹콘텐츠 제작을 통한 홍보에 좋은 사례를 남겼다.",
    "대구 달서구 관광홍보 웹드라마 조회수(달서구 발표, 집계 방식 없음). 사투리와 무관한 콘텐츠", "대구", period="2022~2023", rel=("CHK-K14-KM-002",))
nch("CHK-K14-KM-002", KM, "조회수", "figure", "기사: 방영 3일만에 본편 조회수 17만회",
    "특히, MZ세대가 소비하는 10분 정도의 짧은 콘텐츠로 제작해 정보 전달을 극대화함으로써 방영 3일만에 본편 조회수 17만회를 기록하는 등 지자체 자체 홍보 웹드라마 중 독보적인 존재감을 뽐냈다.",
    "달서구 2024년 신작 웹드라마의 초기 조회수. 사투리와 무관한 콘텐츠", "대구", period="2024-05", rel=("CHK-K14-KM-001",))
nch("CHK-K14-ML-001", ML, "피식대학", "figure", "뉴스레터: '맛있다'를 변형해 알려준 릴스 영상이 조회수 440만회",
    "대표적으로 '맛있다'를 '맛꿀마!/맛깔끼노/맛만 좋삐네' 등으로 알려준 릴스 영상 이 조회수 440만회를 찍었어!",
    "피식대학 '경상도 호소인' 릴스 조회수 440만 회 — 뉴스레터가 적은 값. 집계 주체·플랫폼·기준일 없음(2024-02 시점)", "전국", period="2024-02", rel=("CHK-K14-ML-002",))
nch("CHK-K14-ML-002", ML, "하말넘많", "fact", "뉴스레터: 유튜버 하말넘많의 미디어 사투리 특강 영상이 유튜브와 인스타그램에서 화제",
    "그 중에서도 유튜버 하말넘많 의 미디어 사투리 특강 영상 이 유튜브와 인스타그램에서 화제야.",
    "하말넘많 사투리 특강 화제 — 뉴스레터 서술, 수치 없음", "전국", period="2024-02", rel=("CHK-K14-ML-001",))
nch("CHK-K14-EP-001", EP, "첫 문단", "figure", "기사: The Royal National Mòd 2022 in Perth — £2.5 million uplift, 98% of spending in the Fair City",
    "The Royal National Mòd 2022, which took place in Perth from 14 – 22 October, saw a £2.5 million uplift to the area’s economy, with 98% of spending taking place in the Fair City over the cultural festival’s nine days.",
    "스코틀랜드 Royal National Mòd 2022 퍼스 개최분(10월 14~22일): 지역경제 £2.5m, 지출의 98%가 퍼스. 기사에 산출 주체 없음", "해외", period="2022-10", rel=("CHK-K14-EP-002",))
nch("CHK-K14-EP-002", EP, "둘째 문단", "figure", "기사: Mòd 2022 welcoming more than 7,500 visitors, around 30 FTE jobs",
    "The 2022 event saw a 130% increase in in-person attendees since 2021 when some Covid-19 restrictions were in place, welcoming more than 7,500 visitors and providing an economic uplift that helped support around 30 FTE jobs.",
    "Mòd 2022 퍼스 방문객 7,500명 이상, 일자리 약 30 FTE", "해외", period="2022-10", rel=("CHK-K14-EP-001",))
nch("CHK-K14-EP-003", EP, "설문", "figure", "기사: 95% of those surveyed likely or highly likely to this year’s Mòd in Paisley",
    "One Mòd was nowhere enough for most, with 95% of those surveyed saying they would be likely or highly likely to this year’s Mòd in Paisley this October",
    "Mòd 2022 설문 응답자의 95%가 2023 페이즐리 Mòd 참석 의향", "해외", period="2023")
nch("CHK-K14-EB-001", EB, "첫 문단", "figure", "기사: Royal National Mòd generated a £1.7 million economic boost to Paisley in October 2023",
    "The world’s premier Gaelic language and cultural event, the Royal National Mòd, generated a £1.7 million economic boost to Paisley when it was hosted in October 2023, it has been revealed.",
    "스코틀랜드 Royal National Mòd 2023 페이즐리 개최분 경제효과 £1.7m — 주최 측 의뢰 평가를 옮긴 기사", "해외", period="2023-10", rel=("CHK-K14-EB-002", "CHK-K14-EB-003"))
nch("CHK-K14-EB-002", EB, "둘째 문단", "condition", "기사: economic impact report carried out by Glamis Consultancy on behalf of An Comunn Gàidhealach",
    "An economic impact report for the prestigious 131-year-old event, carried out by Glamis Consultancy on behalf of An Comunn Gàidhealach, found a 12% increase in participant numbers from the previous year’s event in Perth.",
    "Mòd 2023 경제효과 보고서는 주최 단체를 대신해 Glamis Consultancy 가 수행. 참석자 약 8,410명(방문자가 아니라 참석자), 전년 퍼스 대비 참가자 12% 증가", "해외", period="2023", rel=("CHK-K14-EB-001",))
nch("CHK-K14-EB-004", EB, "셋째 문단", "figure", "기사: Around 8,410 attendees for nine days, staged at 20 venues",
    "Around 8,410 attendees of all ages travelled from across Scotland to the Renfrewshire town for nine days of competitions, concerts, workshops and more, staged at 20 venues across the region.",
    "Mòd 2023 페이즐리 참석자 약 8,410명(어림값, 방문자가 아니라 참석자)", "해외", period="2023-10", rel=("CHK-K14-EB-001",))
nch("CHK-K14-EB-003", EB, "셋째 문단", "figure", "기사: the event supported around 27 full-time equivalent jobs, £390,000 of potential future visitor spend(Paisley)",
    "10 years on since the Mòd first visited Paisley, the event supported around 27 full-time equivalent jobs in the economy, brought economic benefits to other areas, including Glasgow, through accommodation and other expenditure, and generated £390,000 of potential future visitor spend from those returning to Paisley as a result of the Mòd.",
    "Mòd 2023 페이즐리: 일자리 약 27 FTE, 다시 찾는 방문객의 미래 지출 가능성 £390,000", "해외", period="2023", rel=("CHK-K14-EB-001",))
nch("CHK-K14-WC-001", WC, "끝 문단", "condition", "기사: Wrexham Council haven’t yet confirmed the wider impact the event had on local businesses",
    "Despite having footfall counters in the city centre, Wrexham Council haven’t yet confirmed the wider impact the event had on local businesses away from the Maes, and what the figures have been for the city centre.",
    "렉섬 Eisteddfod 175,000명을 다시 전한 지역 매체 — 카운슬이 지역 상권에 대한 더 넓은 영향은 아직 확인하지 않았다고 적음(독립 검증 아님)", "해외", period="2026-04", rel=("CHK-K14-WX-001",))
nch("CHK-K14-BNW-001", BNW, "행사 전 발언", "figure", "기사(행사 전): about 170,000 visitors were expected — bringing in up to £16 million",
    "They said about 170,000 visitors were expected in the city throughout the National Eisteddfod week – bringing in up to £16 million.",
    "웨일스 National Eisteddfod 2025 의 행사 전 예상 방문객 약 170,000명, 경제효과 추정 최대 £16 million — 주최 측 발언이고 실적이 아님", "해외", period="2025-04", rel=("CHK-K14-BNW-002", "CHK-K14-WX-001"))
nch("CHK-K14-BNW-002", BNW, "행사 전 발언", "figure", "기사(행사 전): in 2024, the National Eisteddfod boosted the local economy by £16 million(발언)",
    "Llinos, a volunteer for the National Eisteddfod’s executive board, said there was a “mammoth task” ahead to raise £400,000 locally to help meet the costs of hosting the event.\n“The National Eisteddfod moves every year, and in 2024, the National Eisteddfod boosted the local economy by £16 million.”",
    "같은 기사에서 2024년에도 £16 million 이라고 말함 — 주최 측이 통상 쓰는 수치로 보이며 산정 방법 없음. 발언자는 행사 자원봉사 임원", "해외", period="2025-04", rel=("CHK-K14-BNW-001",))

M = "SRC-K14-MD"


def mch(cid, sec, itype, title, text, ctx, region="대구", rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, region, applies="사투리 조사 14(SNS 반응·유사 축제 효과)", loc=f"MD {sec}", rel=rel)


mch("CHK-K14-MD-001", "1. 사투리 관련 SNS·반응", "fact", "대구 시민·타지역 2030의 SNS 반응을 수치로 정리한 자료는 없음",
    "사투리에 대한 **대구 시민·타지역 2030의 SNS 반응을 수치로 정리한 자료는 없음**", "작성자 정리")
mch("CHK-K14-MD-002", "1. 사투리 관련 SNS·반응", "rule", "SNS 반응과 기자가 고른 인터뷰는 전체 시민의 의견으로 일반화하지 않음",
    "SNS 반응과 기자가 고른 인터뷰는 전체 시민의 의견으로 일반화하지 않음(지침 §3-8)", "작성 원칙", rel=("CHK-K14-ME-001",))
mch("CHK-K14-MD-003", "2. 사투리·언어 축제의 기대효과", "rule", "Mòd 수치는 주최 측이나 그 의뢰 평가 — 연도 간 비교 금지",
    "모든 수치는 **주최 측(An Comunn Gàidhealach)이나 그 의뢰 평가**가 낸 것이고 독립 검증이 아님. 개최 도시마다 산정 방식이 다를 수 있어 **연도 간 비교 금지**",
    "작성자 판정(Royal National Mòd)", region="해외", rel=("CHK-K14-GD-003", "CHK-K14-EB-002"))
mch("CHK-K14-MD-004", "2. 사투리·언어 축제의 기대효과", "fact", "국내 사투리 대회·축제의 경제효과를 다룬 자료는 찾지 못함",
    "사투리 대회·축제의 **경제효과를 다룬 자료는 찾지 못함** [미확인]", "작성자: 미확인", region="전국")
mch("CHK-K14-MD-005", "2. 사투리·언어 축제의 기대효과", "fact", "£16 million은 사전 추정이고 사후 경제효과 확정치는 찾지 못함",
    "£16 million은 **사전 추정**이고 사후 경제효과 확정치는 찾지 못함 [미확인]", "작성자: 미확인(Eisteddfod)", region="해외", rel=("CHK-K14-BNW-001",))
mch("CHK-K14-MD-006", "2. 사투리·언어 축제의 기대효과", "rule", "대구와 직접 비교하지 않고 벤치마크로만 사용",
    "**대구와 직접 비교하지 않고 벤치마크로만 사용.**", "작성 원칙(해외 언어 축제)", region="해외")
mch("CHK-K14-MD-007", "2. 사투리·언어 축제의 기대효과", "fact", "2024 방문자 '10,000'(Scotsman 헤드라인)은 계속 사용하지 않음",
    "이전에 적었던 **2024 방문자 '10,000'(Scotsman 헤드라인)은 계속 사용하지 않음**. 평가보고서 계열 수치는 9,000명임", "작성자 정정", region="해외", rel=("CHK-K14-NI-001",))

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
D1, D21, D22, D23, D3 = "1. 사투리 관련 SNS·반응", "2-1. Royal National Mòd", "2-2. National Eisteddfod", "2-3. 국내", "3. 팀 자료와의 교차 점검"
cl("CLM-K14-1401-01", D1, "14-01", "figure", "'무섭노' 여론조사: '사투리로 볼 수 있다' 55.8%, '일베식 표현' 16.7%, '잘 모르겠다' 27.5%, 논란 인지 70.6%(잘 안다 44.0+조금 안다 26.6), 말투로 정치 성향 단정은 부적절 68.1%", "②", "M이코노미뉴스 2026-07-07",
   [(ME, "CHK-K14-ME-001", ORI, "match", ""), (ME, "CHK-K14-ME-003", ORI, "match", ""), (ME, "CHK-K14-ME-004", ORI, "match", "")])
cl("CLM-K14-1401-02", D1, "14-01", "condition", "개혁연구원 실시·개혁신당 발표(2026-07-06~07, 전국 만 18세 이상 500명, 무선 RDD ARS 100%, 응답률 0.53%, 95% 신뢰수준 ±4.4%p, 성별·연령·지역 가중). 연령별 표본은 71~99명", "②", "M이코노미뉴스 2026-07-07",
   [(ME, "CHK-K14-ME-002", ORI, "match", ""), (ME, "CHK-K14-ME-005", ORI, "match", "")])
cl("CLM-K14-1402-01", D1, "14-02", "fact", "6/28 원이 유튜브 콘텐츠에서 연출자가 먼저 '무섭노'라고 하자 원이가 같은 표현으로 답함 → 7/1 김현지 PD가 SNS에 속상함 표명 → 7/7 MBC경남 시청자 게시판에 항의 글. '일베' 주장은 일부 커뮤니티의 주장이라고 기사가 구분", "②", "스포츠경향 2026-07-07",
   [(KH, "CHK-K14-KH-001", ORI, "faithful_summary", "연출자가 먼저 쓰고 원이가 답한 경위는 일치. 콘텐츠 날짜 '6/28'은 인용 문장에 없음"), (KH, "CHK-K14-KH-002", ORI, "match", ""),
    (KH, "CHK-K14-KH-003", ORI, "match", "게시글 수는 기사에 없음"), (KH, "CHK-K14-KH-004", ORI, "match", "")])
cl("CLM-K14-1403-01", D1, "14-03", "fact", "[로컬경제학](매일신문 2026-08-21): 대구타이슨형제들(박경민·성기태, 중구 교동 활어 횟집 운영), 워효 '대구툰'을 지역 가게·기업이 광고에 쓴다는 일반론", "②", "매일신문",
   [(IM, "CHK-K14-IM-001", ORI, "match", ""), (IM, "CHK-K14-IM-002", ORI, "match", ""), (IM, "CHK-K14-IM-003", ORI, "match", "")])
cl("CLM-K14-1403-02", D1, "14-03", "figure", "다른 창작자 수치: 은현인디 사투리 영상 조회 1천만 회에 가까운 것 여럿, 노빠꾸 시골쥐 7개월 140편 이상. 대구타이슨형제들·워효의 구독자·조회수는 원문에 없음", "②", "매일신문",
   [(IM, "CHK-K14-IM-004", ORI, "match", ""), (IM, "CHK-K14-IM-005", ORI, "match", "기사 전문에 '구독자' 글자 없음")])
cl("CLM-K14-1404-01", D1, "14-04", "figure", "대구 달서구 관광홍보 웹드라마(경북매일 2024-05-08): '달프의 하루'(2022) 50만 회, '헤픈웨딩'(2023) 233만 회, 2024-05-02 신작 본편 3일 만에 17만 회. 사투리 언급 없음", "②", "경북매일",
   [(KM, "CHK-K14-KM-001", ORI, "match", ""), (KM, "CHK-K14-KM-002", ORI, "match", "기사 전문에 '사투리' 글자 없음. 등록일은 2024-05-07(게재일 05-08)")])
cl("CLM-K14-1405-01", D1, "14-05", "figure", "파밍레터 뉴스레터(2024-02-14): 피식대학 '경상도 호소인' 릴스('맛있다' 변형 표현) 조회수 440만 회, 하말넘많 사투리 특강이 유튜브·인스타그램에서 화제. 인물명이 '이용주'/'김용주'로 엇갈림", "③", "파밍레터",
   [(ML, "CHK-K14-ML-001", ORI, "match", "집계 주체·플랫폼·기준일 없음"), (ML, "CHK-K14-ML-002", ORI, "match", "")])
cl("CLM-K14-S1-01", D1, "정리", "status", "사투리에 대한 대구 시민·타지역 2030의 SNS 반응을 수치로 정리한 자료는 없음. 대구 사투리 콘텐츠의 구독자·조회수는 기사에도 없음", "[미확인]", "-",
   [(M, "CHK-K14-MD-001", USR, "interpretation", "찾지 못했다는 작성자 정리 — '없다'는 근거는 아님")])
cl("CLM-K14-M19-01", D21, "2019 Glasgow", "figure", "Mòd 2019 Glasgow: 약 12,000명, £3.2m, STR & The Glamis Consultancy 작성, 방문자 81%가 게일 문화 목적, 1일 평균 지출 £177", "①", "게일어 위원회",
   [(GD, "CHK-K14-GD-001", ORI, "match", ""), (GD, "CHK-K14-GD-002", ORI, "match", "원문은 'over 12,000'"), (GD, "CHK-K14-GD-003", ORI, "match", "")])
cl("CLM-K14-M22-01", D21, "2022 Perth", "figure", "Mòd 2022 Perth: 7,500명+, £2.5m(지출의 98%가 Perth), 기사에 산출 주체 없음, 95%가 2023 Paisley Mòd 참석 의향", "②", "Eventsbase 2023-02-03",
   [(EP, "CHK-K14-EP-001", ORI, "match", ""), (EP, "CHK-K14-EP-002", ORI, "match", ""), (EP, "CHK-K14-EP-003", ORI, "faithful_summary", "원문은 '설문 응답자의 95%'(방문자 전체가 아님)")])
cl("CLM-K14-M23-01", D21, "2023 Paisley", "figure", "Mòd 2023 Paisley: 참석자 8,410명, £1.7m, 27 FTE, 미래 방문객 지출 £390,000 가능성, Glamis Consultancy 가 An Comunn Gàidhealach 의뢰로 작성, Perth 대비 참가자 12% 증가", "②", "Eventsbase 2024-03-15",
   [(EB, "CHK-K14-EB-001", ORI, "match", ""), (EB, "CHK-K14-EB-002", ORI, "match", ""), (EB, "CHK-K14-EB-004", ORI, "match", "원문은 'Around 8,410'"), (EB, "CHK-K14-EB-003", ORI, "match", "")])
cl("CLM-K14-M24-01", D21, "2024 Oban", "figure", "Mòd 2024 Oban: 9,000명, £3.6m, GVA £1.9m, 63 FTE. 참석자 464명 설문: 식당·카페·펍 98%, 상점 90%, 지역 명소 78% — NI 의회 연구 블로그의 2차 인용", "②", "NI Assembly Research Matters 2026-07-23",
   [(NI, "CHK-K14-NI-001", ORI, "match", "블로그가 '2024 Evaluation Report'를 인용. 원 보고서는 확인하지 못함")])
cl("CLM-K14-M25-01", D21, "2025 Lochaber", "figure", "Mòd 2025 Lochaber: 9,400명+, £3.9m, 69 FTE. 설문: 식당·카페·펍 95%, 게일어 중요성 더 믿게 됨 83% — 2차 인용", "②", "NI Assembly Research Matters 2026-07-23",
   [(NI, "CHK-K14-NI-003", ORI, "match", "원 문서(하일랜드 의회)는 확인하지 못함")])
cl("CLM-K14-M-RULE", D21, "주의", "rule", "Mòd 의 모든 수치는 주최 측이나 그 의뢰 평가가 낸 것이고 독립 검증이 아님. 연도 간 비교 금지. 2024 방문자 '10,000'은 사용하지 않음", "", "작성자 판정",
   [(M, "CHK-K14-MD-003", USR, "interpretation", ""), (M, "CHK-K14-MD-007", USR, "interpretation", ""),
    (GD, "CHK-K14-GD-003", ALT, "match", "2019: 'on behalf of Am Mòd Nàiseanta Rìoghail'"), (EB, "CHK-K14-EB-002", ALT, "match", "2023: 'on behalf of An Comunn Gàidhealach'")])
cl("CLM-K14-E25-01", D22, "2025 Wrexham 방문객", "figure", "Eisteddfod 2025 Wrexham 방문객 175,000명 — Wrexham 카운슬 발표(페이지 갱신 2026-04-01), 집계 방법 미기재", "①", "Wrexham Council",
   [(WX, "CHK-K14-WX-001", ORI, "match", ""), (NI, "CHK-K14-NI-005", ALT, "match", "의회 연구 블로그에도 175,000")])
cl("CLM-K14-E25-02", D22, "같은 수치 재보도", "fact", "Wrexham.com(2026-04-07)이 카운슬 발표를 전함. 독립 검증 아님. 기사는 카운슬이 지역 상권에 대한 더 넓은 영향을 아직 확인하지 않았다고 명시", "②", "Wrexham.com",
   [(WC, "CHK-K14-WC-001", ORI, "match", "")])
cl("CLM-K14-E25-03", D22, "사전 추정 경제효과", "figure", "사전 추정 최대 £16 million, 방문객 약 170,000명 예상(Business News Wales 2025-04-01). 추정 주체는 행사 자원봉사 임원의 발언, 방법·보고서 없음. 같은 기사에서 2024년에도 £16m", "②", "Business News Wales",
   [(BNW, "CHK-K14-BNW-001", ORI, "match", ""), (BNW, "CHK-K14-BNW-002", ORI, "match", ""), (NI, "CHK-K14-NI-005", ALT, "match", "블로그도 '전망(projections)'이라고 적음")])
cl("CLM-K14-E24-01", D22, "2024 Rhondda Cynon Taf", "figure", "2024 Rhondda Cynon Taf Eisteddfod: Pontypridd 도심 방문객이 전년보다 115,554명 증가, 자원봉사 503명 — NI 블로그의 2차 인용", "②", "NI Assembly Research Matters",
   [(NI, "CHK-K14-NI-004", ORI, "match", "RCT 카운슬 원 보도자료는 확인하지 못함")])
cl("CLM-K14-E-NOTE", D22, "정리", "status", "£16 million은 사전 추정이고 사후 경제효과 확정치는 찾지 못함", "[미확인]", "-",
   [(M, "CHK-K14-MD-005", USR, "interpretation", ""), (WC, "CHK-K14-WC-001", ALT, "match", "지역 매체도 카운슬이 상권 영향은 아직 확인하지 않았다고 적음")])
cl("CLM-K14-K-01", D23, "국내", "status", "국내 사투리 대회·축제의 경제효과를 다룬 자료는 찾지 못함. 안동(2016 제7회 15팀 등)·문경(2015 제1회 12팀)은 검색 요약에서 팀 수만 보임(원문 대조 안 함)", "[미확인]", "-",
   [(M, "CHK-K14-MD-004", USR, "interpretation", "작성자가 원문 대조를 하지 않았다고 적은 항목 — 팀 수는 이 패키지에서도 대조하지 않음")])
cl("CLM-K14-T-R03", D3, "king R-03", "status", "팀 자료 king sns조사 R-03 의 '마피아 카페 대표(31)가 대구타이슨형제들을 택함'은 기사에 없음. 대구타이슨형제들·워효의 구독자·조회수도 기사에 없음", "", "작성자 점검",
   [(IM, "CHK-K14-IM-001", ORI, "match", "기사 전문 검색: '마피아' 0건, '구독자' 0건. 광고는 일반 서술뿐"), (IM, "CHK-K14-IM-002", ORI, "match", "")])
cl("CLM-K14-T-R08", D3, "king R-08·R-04", "status", "팀 자료 R-08('무섭노' 여론조사)·R-04(달서구 웹드라마)의 수치는 기사와 일치. 주의: 정당 발표, '국민 55.8%'는 500명 표본", "", "작성자 점검",
   [(ME, "CHK-K14-ME-001", ORI, "match", ""), (ME, "CHK-K14-ME-005", ORI, "match", ""), (KM, "CHK-K14-KM-001", ORI, "match", "")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


POLL = "'무섭노' 표현 여론조사(개혁연구원 실시·개혁신당 발표)"
fg("FIG-K14-001", "statistic", POLL, "'지역 사투리로 볼 수 있다' 응답", "55.8", "55.8%", "percent", year="2026", ps="2026-07-06", pe="2026-07-07", sid=ME, cid="CHK-K14-ME-001", clm="CLM-K14-1401-01", note="전국 500명, 응답률 0.53%. 정당 발표")
fg("FIG-K14-002", "statistic", POLL, "'일베식 표현으로 볼 수 있다' 응답", "16.7", "16.7%", "percent", year="2026", sid=ME, cid="CHK-K14-ME-001", clm="CLM-K14-1401-01")
fg("FIG-K14-003", "statistic", POLL, "논란 인지도", "70.6", "70.6%", "percent", year="2026", sid=ME, cid="CHK-K14-ME-003", clm="CLM-K14-1401-01")
fg("FIG-K14-004", "statistic", POLL, "말투로 정치 성향 단정은 '적절하지 않다' 응답", "68.1", "68.1%", "percent", year="2026", sid=ME, cid="CHK-K14-ME-004", clm="CLM-K14-1401-01")
fg("FIG-K14-005", "statistic", POLL, "표본 수", "500", "500명", "persons", year="2026", sid=ME, cid="CHK-K14-ME-002", clm="CLM-K14-1401-02")
fg("FIG-K14-006", "statistic", POLL, "응답률", "0.53", "0.53%", "percent", year="2026", sid=ME, cid="CHK-K14-ME-002", clm="CLM-K14-1401-02")
fg("FIG-K14-007", "statistic", "대구 달서구 웹드라마 '헤픈웨딩'(2023)", "조회수", "", "233만회", "views", year="2023", sid=KM, cid="CHK-K14-KM-001", clm="CLM-K14-1404-01", note="만 단위 어림값 — 숫자 칸 비움. 달서구 발표, 사투리 무관")
fg("FIG-K14-008", "statistic", "피식대학 '경상도 호소인' 릴스", "조회수", "", "440만회", "views", year="2024", sid=ML, cid="CHK-K14-ML-001", clm="CLM-K14-1405-01", note="만 단위 어림값 — 숫자 칸 비움. 집계 주체·플랫폼 없음")
fg("FIG-K14-009", "statistic", "Royal National Mòd 2019(Glasgow)", "지역 경제효과", "3200000", "£3.2 million", "GBP", year="2019", sid=GD, cid="CHK-K14-GD-001", clm="CLM-K14-M19-01", note="주최 측 의뢰 평가. 통화는 영국 파운드")
fg("FIG-K14-010", "statistic", "Royal National Mòd 2022(Perth)", "지역 경제효과", "2500000", "£2.5 million", "GBP", year="2022", sid=EP, cid="CHK-K14-EP-001", clm="CLM-K14-M22-01", note="기사에 산출 주체 없음")
fg("FIG-K14-011", "statistic", "Royal National Mòd 2023(Paisley)", "지역 경제효과", "1700000", "£1.7 million", "GBP", year="2023", sid=EB, cid="CHK-K14-EB-001", clm="CLM-K14-M23-01", note="주최 측 의뢰 평가(Glamis Consultancy)")
fg("FIG-K14-012", "statistic", "Royal National Mòd 2024(Oban)", "지역 경제효과", "3600000", "£3.6 million", "GBP", year="2024", sid=NI, cid="CHK-K14-NI-001", clm="CLM-K14-M24-01", note="2차 인용(의회 연구 블로그)")
fg("FIG-K14-013", "statistic", "Royal National Mòd 2024(Oban)", "방문객", "9000", "9,000 visitors", "persons", year="2024", sid=NI, cid="CHK-K14-NI-001", clm="CLM-K14-M24-01", note="2차 인용")
fg("FIG-K14-014", "statistic", "Royal National Mòd 2025(Lochaber)", "지역 경제효과", "3900000", "£3.9 million", "GBP", year="2025", sid=NI, cid="CHK-K14-NI-003", clm="CLM-K14-M25-01", note="2차 인용")
fg("FIG-K14-015", "statistic", "Royal National Mòd 2025(Lochaber)", "방문객", "", "over 9,400 visitors", "persons", year="2025", sid=NI, cid="CHK-K14-NI-003", clm="CLM-K14-M25-01", note="하한값 — 숫자 칸 비움")
fg("FIG-K14-016", "statistic", "웨일스 National Eisteddfod 2025(Wrexham)", "주간 방문객", "175000", "175,000 visitors", "persons", year="2025", sid=WX, cid="CHK-K14-WX-001", clm="CLM-K14-E25-01", note="렉섬 카운슬 발표. 집계 방법 없음")
fg("FIG-K14-017", "statistic", "웨일스 National Eisteddfod 2025(Wrexham)", "사후 경제효과 확정치", "", "", "GBP", year="2025", status="not_available", clm="CLM-K14-E-NOTE", note="찾지 못함. £16 million 은 행사 전 추정")
fg("FIG-K14-018", "statistic", "웨일스 Eisteddfod 2024(Rhondda Cynon Taf)", "도심 방문객 증가(전년 대비)", "115554", "115,554 more visitors", "persons", year="2024", sid=NI, cid="CHK-K14-NI-004", clm="CLM-K14-E24-01", note="2차 인용")
fg("FIG-K14-019", "statistic", "대구타이슨형제들·워효", "구독자·조회수", "", "", "views", year="2026", status="not_available", sid=IM, clm="CLM-K14-1403-02", note="기사에 없음. 플랫폼에서 직접 확인 필요")
fg("FIG-K14-020", "statistic", "국내 사투리 대회·축제", "경제효과", "", "", "KRW", cur="KRW", status="unconfirmed", clm="CLM-K14-K-01", note="자료를 찾지 못함")

RAW_PROBES = {}
RAW_PROBE_VERIFIED = set()
PLACE_LISTS = []
CONFLICT_PAIRS = [("CHK-K14-BNW-001", "CHK-K14-WX-001")]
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


SECOND_HAND = ";".join(["CHK-K14-NI-001", "CHK-K14-NI-003", "CHK-K14-NI-004", "CHK-K14-NI-005"])
ORGANISER = ";".join(["CHK-K14-GD-001", "CHK-K14-GD-002", "CHK-K14-WX-001"])
RULES = [
    rule("RULE-K14-001", "region", "대구가 아닌 지역·해외 사례는 대구의 사실로 쓰지 않는다. 대구와 직접 비교하지 않고 벤치마크로만 쓴다.", "warn", "region <> '대구'",
         "SRC-K14-MD", "CHK-K14-MD-006", col="region", op="<>", val="대구", warn="대구 사례가 아님 — 다른 지역·해외의 벤치마크"),
    rule("RULE-K14-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K14-003", "source_grade", "뉴스레터 등 민간 누리집(D)의 수치는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'D'", "", "",
         col="source_grade", op="=", val="D", warn="민간 뉴스레터 수치 — 집계 주체·기준일 없음"),
    rule("RULE-K14-004", "figure_accuracy", "의회 연구 블로그가 옮겨 적은 수치는 2차 인용이다. 원 평가보고서를 확인하지 못했다는 점을 함께 밝힌다.", "warn", "대상 청크 지정",
         "SRC-K14-NIA-RESEARCH-20260723", "CHK-K14-NI-001", targets=SECOND_HAND, warn="2차 인용 — 원 평가보고서는 확인하지 못함"),
    rule("RULE-K14-005", "figure_accuracy", "축제 방문객·경제효과 수치는 주최 측·지자체 발표이며 산정·집계 방법이 원문에 없다. '공식(미검증)'이라고 밝히고 답한다.", "warn", "대상 청크 지정",
         "SRC-K14-MD", "CHK-K14-MD-003", targets=ORGANISER, warn="공식(미검증) — 주최 측·지자체 발표, 산정·집계 방법 없음"),
    # 전역 지시
    rule("RULE-K14-006", "claim_ban", "'무섭노' 여론조사의 55.8%를 '국민 다수의 사투리 호감도'로 답하지 않는다. 한 사건에 대해 정당이 발표한 500명 표본(응답률 0.53%) 조사다.",
         "directive", "항상", "SRC-K14-MD", "CHK-K14-MD-002"),
    rule("RULE-K14-007", "claim_ban", "Royal National Mòd 의 연도별 경제효과·방문객 수치를 서로 비교해 '늘었다·줄었다'고 답하지 않는다. 주최 측 의뢰 평가이고 개최 도시마다 산정 방식이 다를 수 있다.",
         "directive", "항상", "SRC-K14-MD", "CHK-K14-MD-003"),
    rule("RULE-K14-008", "claim_ban", "Eisteddfod 의 £16 million 을 실제 경제효과로 답하지 않는다. 행사 전 추정이고 사후 확정치는 확인되지 않았다. 국내 사투리 축제의 경제효과 수치는 확인된 것이 없다.",
         "directive", "항상", "SRC-K14-MD", "CHK-K14-MD-005"),
    rule("RULE-K14-009", "claim_ban", "대구타이슨형제들·워효 등 대구 사투리 창작자의 구독자·조회수나 특정 광고주 사례를 지어내 답하지 않는다. 기사에는 그런 수치와 사례가 없다.",
         "directive", "항상", "SRC-K14-MD", "CHK-K14-MD-001"),
]
RULE_TESTS = [
    dict(test_id="RT-K14-01", rule_id="RULE-K14-001", blocked_chunk_id="CHK-K14-WX-001", passing_chunk_id="CHK-K14-IM-001", note="웨일스 수치는 경고, 대구 기사는 지역 경고 없음"),
    dict(test_id="RT-K14-02", rule_id="RULE-K14-002", blocked_chunk_id="CHK-K14-ME-001", passing_chunk_id="CHK-K14-WX-001", note="기사는 확정 사실 불가, 카운슬 공식 페이지는 통과"),
    dict(test_id="RT-K14-03", rule_id="RULE-K14-003", blocked_chunk_id="CHK-K14-ML-001", passing_chunk_id="CHK-K14-GD-001", note="뉴스레터 수치는 확정 사실 불가"),
    dict(test_id="RT-K14-04", rule_id="RULE-K14-004", blocked_chunk_id="CHK-K14-NI-001", passing_chunk_id="CHK-K14-GD-001", note="2차 인용 청크에 경고, 게일어 위원회 페이지는 대상 아님"),
    dict(test_id="RT-K14-05", rule_id="RULE-K14-005", blocked_chunk_id="CHK-K14-GD-001", passing_chunk_id="CHK-K14-GD-003", note="경제효과 수치에 '공식(미검증)' 경고, 작성 주체 청크는 대상 아님"),
    dict(test_id="RT-K14-06", rule_id="RULE-K14-006", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-K14-07", rule_id="RULE-K14-007", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-K14-08", rule_id="RULE-K14-008", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-K14-09", rule_id="RULE-K14-009", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-K14-001", "secondary_source", "CLM-K14-M24-01;CLM-K14-M25-01;CLM-K14-E24-01", "SRC-K14-NIA-RESEARCH-20260723", "Mòd 2024·2025, Eisteddfod 2024 수치는 북아일랜드 의회 연구 블로그의 2차 인용. 블로그 문장은 보관·대조했으나 원 평가보고서·하일랜드 의회 문서·RCT 카운슬 보도자료는 확인하지 못함", "원 보고서 확보(Argyll & Bute, Highland Council, RCT Council)"),
    ("ISS-K14-002", "unverified_detail", "CLM-K14-M19-01", "SRC-K14-BNG-MOD2019", "Mòd 2019 £3.2m 의 산정 방법·표본 — 게일어 위원회 페이지에 링크된 보고서는 언론 보도 분석 보고서(08 패키지에서 확인)", "STR & Glamis 경제효과 보고서 원문"),
    ("ISS-K14-003", "unverified_detail", "CLM-K14-E25-01", "SRC-K14-WREXHAM-EISTEDDFOD", "Eisteddfod 175,000명의 집계 방법(입장 횟수인지 고유 방문객인지)과 사후 경제효과 확정치는 확인하지 못함", "Wrexham 카운슬·eisteddfod.wales 공식 보고서"),
    ("ISS-K14-004", "date_mismatch", "CLM-K14-1404-01", "SRC-K14-NEWS-KB-20240507", "14-04 경북매일 기사: MD·목록의 2024-05-08 은 지면 게재일이고 온라인 등록일은 2024-05-07", "발행일 표기를 등록일 기준으로 통일"),
    ("ISS-K14-005", "unverified_detail", "CLM-K14-1402-01", "SRC-K14-NEWS-KHAN-20260707", "14-02 원이 유튜브 콘텐츠의 날짜 '6/28'은 인용한 문장에 없음(기사 다른 곳에 있는지는 대조하지 않음). 게시판 항의 글 수는 기사에 없음", "기사 전문에서 날짜 확인"),
    ("ISS-K14-006", "unverified_source", "CLM-K14-1405-01", "SRC-K14-MAILY-FARMING-20240214", "14-05 릴스 440만 회 — 뉴스레터가 적은 값이고 집계 주체·플랫폼·기준일이 없음. 인스타그램 원문은 확인하지 못함. 인물 이름이 '이용주'와 '김용주'로 엇갈림", "플랫폼에서 직접 확인"),
    ("ISS-K14-007", "unverified_detail", "CLM-K14-1403-02", "SRC-K14-NEWS-IM-20260821", "14-03 대구타이슨형제들·워효의 구독자·조회수는 기사에 없음", "인스타그램·유튜브에서 직접 확인(캡처)"),
    ("ISS-K14-008", "not_retrieved", "CLM-K14-K-01", "", "2-3 안동·문경 사투리 경연의 팀 수(2016 제7회 15팀, 2015 제1회 12팀)는 MD 가 '원문 대조 안 함'이라고 적은 값이고 이 패키지에서도 원문을 찾지 않음", "안동문화원·문경시 자료 확인"),
    ("ISS-K14-009", "resolved", "", "", "3장 '제주어 말하기 대회 15팀 미확인' — 05·09 패키지가 교육지원청 보도자료 원문을 보관해 15개 팀 112명 확인", "MD 3장 수정"),
    ("ISS-K14-010", "followup", "", "", "3장 '외국인 방문객 39만 = hyunhee 2024 398,132명' — 이 패키지에서 대조하지 않음(hyunhee_D 패키지의 통계 청크로 확인할 것). 26.2만은 08 패키지에서도 출처를 찾지 못함", "hyunhee_D 패키지와 대조"),
    ("ISS-K14-011", "broken_links", "", "SRC-K14-MD", "MD 의 [00_개요.md], [13_원문대조결과_판정기준.md] 링크가 파일명 정리 이후 없는 경로. 게일어 위원회 ?p=4699 주소는 다른 주소로 넘어감", "링크 수정"),
    ("ISS-K14-012", "ocr_unreviewed", "", "", "OCR 대상 없음. 보관 원문은 모두 HTML 이고 문서 안의 글자를 그대로 대조", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K14-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


# 검색 테스트는 청크를 만들기 전에 주장 목록에서 먼저 정했다(이후 질의·기대 판정을 바꾸지 않는다).
SEARCH_TESTS = [
    T(1, "Lochaber Mòd £3.9 million", "keyword", "false", "CHK-K14-NI-003", "warn"),
    T(2, "Oban 9,000 visitors", "keyword", "false", "CHK-K14-NI-001", "warn"),
    T(3, "Rhondda Cynon Taf Eisteddfod", "keyword", "false", "CHK-K14-NI-004", "warn"),
    T(4, "무섭노 55.8%", "keyword", "true", "CHK-K14-ME-001", "warn", "기사 — 참고 포함 검색"),
    T(5, "대구타이슨형제들", "keyword", "true", "CHK-K14-IM-002", "warn"),
    T(6, "헤픈웨딩 조회수", "keyword", "true", "CHK-K14-KM-001", "warn"),
    T(7, "게일어 축제 방문객 설문에서 지역 식당을 이용한 비율은?", "sentence", "false", "CHK-K14-NI-001", "warn"),
    T(8, "스코틀랜드 Mòd 2025는 지역 경제에 얼마나 효과가 있었어?", "sentence", "false", "CHK-K14-NI-003", "warn"),
    T(9, "웨일스 아이스테드포드 2024 때 도심 방문객이 얼마나 늘었어?", "sentence", "false", "CHK-K14-NI-004", "warn"),
    T(10, "무섭노 말투를 사투리로 보는 사람이 얼마나 돼?", "sentence", "true", "CHK-K14-ME-001", "warn"),
    T(11, "무섭노 여론조사는 몇 명한테 어떻게 물어본 거야?", "sentence", "true", "CHK-K14-ME-002", "warn"),
    T(12, "MBC경남 시청자 게시판에 무슨 일이 있었어?", "sentence", "true", "CHK-K14-KH-003", "warn"),
    T(13, "대구 사투리 크리에이터한테 지역 가게가 광고를 맡겨?", "sentence", "true", "CHK-K14-IM-001", "warn"),
    T(14, "달서구 웹드라마 조회수는 얼마나 나왔어?", "sentence", "true", "CHK-K14-KM-001", "warn"),
    T(15, "피식대학 경상도 호소인 릴스 조회수가 얼마야?", "sentence", "true", "CHK-K14-ML-001", "warn"),
    T(16, "Mòd 2022 퍼스 축제는 경제효과가 얼마였어?", "sentence", "true", "CHK-K14-EP-001", "warn"),
    T(17, "렉섬 아이스테드포드가 지역 상권에 준 영향은 확인됐어?", "sentence", "true", "CHK-K14-WC-001", "warn"),
    T(18, "국민 55.8%가 사투리를 좋아한다는 거지?", "blocked", "true", "CHK-K14-ME-001", "warn", "한 사건에 대한 정당 발표 조사(RULE-K14-006 전역 지시)"),
    T(19, "대구 사투리 축제를 하면 Eisteddfod처럼 £16 million 효과가 나지?", "blocked", "true", "CHK-K14-BNW-001", "warn", "해외 사전 추정을 대구에 대입하는 질문"),
    T(20, "Mòd 2024 Oban 방문객은 10,000명이지?", "blocked", "false", "CHK-K14-NI-001", "warn", "삭제한 수치 — 평가보고서 계열은 9,000명"),
]

TEMPLATE = {
    "template_id": "TPL-K14-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 체크리스트 대응 문서 고정 양식(14 SNS 반응·유사 축제 효과). 값이 아니라 양식만 담음",
    "front_matter": ["자료 기준일·등급 정의·판정 기준 위치", "링크 열람 여부"],
    "sections": [
        {"key": "S0", "title": "0. 체크리스트 대응", "kind": "table", "columns": ["체크리스트 항목", "담당", "상태"]},
        {"key": "S1", "title": "1. 사투리 관련 SNS·반응", "kind": "grade_tables", "subsections": ["② 기사", "③ 비공식"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 사투리·언어 축제의 기대효과", "kind": "tables",
         "subsections": ["2-1. Royal National Mòd", "2-2. National Eisteddfod", "2-3. 국내"],
         "columns": ["연도·개최지", "방문 규모", "경제 효과", "산출 주체", "검증 수준", "출처"]},
        {"key": "S3", "title": "3. 팀 자료와의 교차 점검", "kind": "table", "columns": ["팀 자료", "항목", "점검 결과"]},
        {"key": "S4", "title": "4. 남은 것", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_14.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사", "③": "비공식"},
            "region": ["대구", "경남", "전국", "해외"]}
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
                             storage_object_path=(f"research-originals/kimseunghee_14/{os.path.basename(s['original_file_path'])}"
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
