# -*- coding: utf-8 -*-
"""kimseunghee_08_관광축제브랜딩.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K08 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "K08"
ACCESSED = "2026-11-30"
VERSION = "v1"

MD_ID = "MD-K08"
MD_PATH = "local 리서치/kimseunghee_08_관광축제브랜딩.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "d14d6398806ede70e0f5b94cf87c82397f3efe24"
MD_BLOB = "743e8df0791764dd274e1dc9aa95015bcc821011"
MD_SOURCE_ID = "SRC-K08-MD"
MD_TITLE = "08. 관광·축제·지역 브랜딩"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main d14d639, blob 743e8df. 원본은 originals/SRC-K08-MD.md"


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
ACAD_R = "학술 데이터베이스 공개 서지·초록 페이지(본문은 유료·로그인)"


def SNAP(id_, title, pub_name, url, pub, basis, snap, sha, notes="", grade="D"):
    return S(id_, title, pub_name, "official_web", grade, url, pub, basis, "확인일 현재 페이지", "curl", "url_only_copyright",
             "reference_only", SNAP_R, notes, snapshot=snap, snapshot_sha=sha)


SOURCES = [
    S("SRC-K08-MD", "08. 관광·축제·지역 브랜딩 (kimseunghee_08_관광축제브랜딩.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·미확보 메모의 원본으로만 사용"),
    S("SRC-K08-WREXHAM-EISTEDDFOD", "Visitor figures reveal huge success of Wrexham Eisteddfod", "Wrexham County Borough Council(웨일스 렉섬 카운슬) 뉴스", "official_web", "S",
      "https://news.wrexham.gov.uk/visitor-figures-reveal-huge-success-of-wrexham-eisteddfod/", "", "페이지 'Last updated: April 1, 2026 10:43 am'(처음 올린 날은 표시 없음)",
      "2026-04-01 갱신본", "curl", "stored", "approved", PUB_R, "방문객 175,000명의 집계 방법은 페이지에 없음. 경제효과 수치도 없음"),
    S("SRC-K08-BNG-MOD2019", "THE ROYAL NATIONAL MÒD REPORTS A £3.2 MILLION BOOST TO GLASGOW’S ECONOMY", "Bòrd na Gàidhlig(스코틀랜드 게일어 위원회)", "official_web", "S",
      "https://www.gaidhlig.scot/en/the-royal-national-mod-reports-a-3-2-million-boost-to-glasgows-economy/", "", "페이지에 게시일 표시 없음(첨부 경로는 2020/02)",
      "확인일 현재 페이지", "curl", "stored", "approved", PUB_R,
      "MD 의 주소 https://www.gaidhlig.scot/?p=4699 가 이 주소로 넘어감. 페이지의 'report' 링크는 언론 보도 분석 보고서(Media Evaluation Report)라 경제효과 산정 방법은 확인하지 못함"),
    S("SRC-K08-KAGOSHIMA-HOGEN", "11月第3週は「鹿児島県方言週間」です", "鹿児島県(가고시마현)", "official_web", "S",
      "https://www.pref.kagoshima.jp/ab10/kyoiku-bunka/bunka/shinko/hougennsyuukann/r4hougennsyuukann.html", "2026-10-29", "페이지 '更新日：2026年10月29日'",
      "2026-10-29 갱신본(令和8年 행사 안내)", "curl", "stored", "approved", PUB_R, "URL 의 r4(令和4)와 달리 내용은 令和8年(2026) 행사. 관광 성과 수치 없음"),
    S("SRC-K08-DATALAB-MAIN", "한국관광 데이터랩 첫 화면", "한국관광공사", "official_web", "S", "https://datalab.visitkorea.or.kr", "", "페이지에 날짜 없음",
      "확인일 현재 페이지", "curl", "stored", "approved", "공공기관 자료", "메뉴 이름만 확인. 조회 화면은 스크립트로 채워져 대구 수치를 받지 못함. 첫 화면에 '체류' 글자 없음"),
    S("SRC-K08-EARTICLE-A178904", "제주 방언의 위기 극복 방안(하응천, 언어학연구 제9권 1호) — 서지·초록 페이지", "earticle(학술교육원) / 한국언어연구학회", "official_web", "A",
      "https://www.earticle.net/Article/A178904", "", "페이지 '제9권 1호 (2004.05)'(일 없음)", "확인일 현재 페이지", "curl", "stored", "approved", ACAD_R,
      "초록(영문)과 목차만 확인. 논문 본문은 로그인·구매 필요라 확인하지 못함. 기간 외(2004)"),
    S("SRC-K08-CHOSUN-735", "지역언어를 활용한 관광상품 브랜드 연구(조선대 학위논문) — 리포지터리 페이지", "조선대학교 리포지터리", "official_web", "A",
      "https://oak.chosun.ac.kr/handle/2020.oak/735", "", "확인 못 함", "확인 못 함", "curl", "not_retrieved", "pending", ACAD_R,
      "2026-11-30 접속 시도: 첫 번째는 연결 재설정, 두 번째는 본문 없는 994바이트 응답. 저자·연도·초록을 확인하지 못해 청크 없음"),
    NEWS("SRC-K08-NEWS-IM-20260323", "[데이터로 보는 세상] \"의리 지킨데이\" 경북 청년 사투리 자부심", "매일신문(임소현 기자)",
         "https://www.imaeil.com/page/view/2026032316350730753", "2026-04-03", "'입력 2026-04-03 12:00:00'(URL 숫자는 20260323)", "imaeil_2026.html",
         "9966fc0fe072b1260dd14af11089d0e151bc741a0ed3098bb055cf6fc103d534", "MD 08-01 출처(03-02와 같은 기사). 앞산전망대 내용은 사진 설명 두 문장뿐"),
    NEWS("SRC-K08-NEWS-HERALD-20260621", "대구시, 2026 대구치맥페스티벌 다음달 1일 개막", "미주헤럴드경제(김병진 기자)",
         "https://www.heraldk.com/article/2026062113505078090", "2026-06-21", "'기사입력 : 2026-06-21 13:50'", "herald_chimac.html",
         "cd7e12bc78659aeb795ec0e7d3a3f0febecff6f881181aca1369a4d798aeacfe", "MD 08-04 가 든 검색 결과 기사. 사투리 내용 없음"),
    NEWS("SRC-K08-NEWS-HK-20260415", "라한호텔, '경주 첨트료시카' '전주 사투리 볼펜'…로컬 굿즈로 돌아보는 호캉스", "한국경제(맹진규 기자)",
         "https://www.hankyung.com/article/2026041519611", "2026-04-15", "메타 article:published_time 2026-04-15T15:30:22+09:00", "hk_ballpen.html",
         "5eaf5d6adbca5377981bbf58d8476fefba4c91e760a780b6e3cbe01a5bc44411", "MD 08-07 출처(MD 의 /amp/ 주소가 이 주소로 넘어감). 라한호텔 제공 자료를 옮긴 기사"),
    NEWS("SRC-K08-NEWS-HK-20260913", "\"촌스러운 옷 누가 사\" 무시했는데…이젠 없어서 못 산다 [김기자의 알고리즘]", "한국경제(김희선 기자)",
         "https://www.hankyung.com/article/202609118650H", "2026-09-13", "'입력 2026.09.13 17:00'", "hk_tshirt.html",
         "8253f61ed4f104a51874b46d6b94f5eef7bbb97ac0d341075b5ed63ecdeb9524", "MD 08-08 출처. 사투리 상품이 아니라 지역 유행어·특산물 티셔츠"),
    NEWS("SRC-K08-NEWS-IM-20160216", "[사투리 만세, 서울말만 국어인감?⑥] 사투리 홀대하면 소멸", "매일신문(최재수 기자)",
         "https://www.imaeil.com/page/view/2016021600381518116", "2016-02-16", "'입력 2016-02-16 00:01:00'", "imaeil_2016.html",
         "cdea445046097a2e22bfdffcdda025a08b1823b952ccd562a1f597f5411fee88", "MD 08-09 출처(기간 외, 2016). 성과 수치 없음"),
    NEWS("SRC-K08-NEWS-EVENTSBASE-20240315", "Increased participation in the Royal National Mòd brings £1.7 million boost to Paisley", "EVENTSBASE(행사 산업 매체)",
         "https://eventsbase.co.uk/increased-participation-in-the-royal-national-mod-brings-1-7-million-boost-to-paisley/", "2024-03-15", "'15 March 2024'",
         "eventsbase_paisley.html", "10fb70e3ee6ff9df1fa3c7a9c01388202e8018468585b3a12ef493c8bd1a3db9", "MD 08-10 의 2023 Paisley 출처. 주최 측 의뢰 평가를 옮긴 기사"),
    NEWS("SRC-K08-NEWS-BNW-20250401", "Cultural Events Set to Give North Wales Economy a Multi-Million Pound Boost", "Business News Wales",
         "https://businessnewswales.com/cultural-events-set-to-give-north-wales-economy-a-multi-million-pound-boost/", "2025-04-01",
         "메타 article:published_time 2025-04-01T05:45:34+00:00", "bnw.html", "5cbec6ae187610f9d9bf8fbbb95e7b98b718f1a0a85e90bf383f308a3a7062dc",
         "MD 08-11 의 사전 추정 출처. 행사 전 발언(실적 아님)"),
    SNAP("SRC-K08-LIVEJAPAN-A0002714", "일본 방언 랭킹 기사(라이브재팬)", "LIVE JAPAN(민간 여행 정보 사이트)", "https://livejapan.com/ko/article-a0002714/", "", "페이지에 게시일·조사 시점 없음",
         "livejapan.html", "bb4bb5043166b43074244880fee7517d8e5da18e1ba1e67125a6af65cbdd72c7",
         "MD 08-13 은 503 으로 미확인이었으나 확인일에는 열림. 순위의 조사 주체·시점·표본은 페이지에 없음"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


WX, GD, KG, DL, EA = ("SRC-K08-WREXHAM-EISTEDDFOD", "SRC-K08-BNG-MOD2019", "SRC-K08-KAGOSHIMA-HOGEN", "SRC-K08-DATALAB-MAIN",
                      "SRC-K08-EARTICLE-A178904")
IM26, HD, HK1, HK2, IM16, EB, BNW, LJ = ("SRC-K08-NEWS-IM-20260323", "SRC-K08-NEWS-HERALD-20260621", "SRC-K08-NEWS-HK-20260415",
                                         "SRC-K08-NEWS-HK-20260913", "SRC-K08-NEWS-IM-20160216", "SRC-K08-NEWS-EVENTSBASE-20240315",
                                         "SRC-K08-NEWS-BNW-20250401", "SRC-K08-LIVEJAPAN-A0002714")
CHO = "SRC-K08-CHOSUN-735"

# --- 웨일스 렉섬 카운슬(공식, 보관) -------------------------------------------------
ch("CHK-K08-WX-001", WX, "뉴스 본문", "첫 문단", "sentence", "figure", "Wrexham Eisteddfod welcomed 175,000 visitors throughout the week",
   "Visitor figures confirm Wrexham Eisteddfod welcomed 175,000 visitors throughout the week.",
   "웨일스 National Eisteddfod(내셔널 아이스테드포드, 웨일스어 문화 축제) 2025 렉섬 개최분의 주간 방문객 175,000명 — 렉섬 카운슬 발표. 집계 방법은 페이지에 없음",
   "해외", applies="웨일스 렉섬(Wrexham) National Eisteddfod", period="2025-08", loc="뉴스 본문 첫 문단", rel=("CHK-K08-WX-002", "CHK-K08-BNW-002"))
ch("CHK-K08-WX-002", WX, "뉴스 본문", "둘째 문단", "sentence", "fact", "Hosted on the outskirts of Wrexham in August 2025 — 175,000 visitors attended",
   "Hosted on the outskirts of Wrexham in August 2025, the visitor figures have now confirmed 175,000 visitors attended, welcoming more Welsh speakers than ever before.",
   "웨일스 National Eisteddfod 는 2025년 8월 렉섬 외곽에서 열렸고 방문객 175,000명이 확인됐다는 카운슬 발표",
   "해외", applies="웨일스 렉섬(Wrexham) National Eisteddfod", period="2025-08", loc="뉴스 본문 둘째 문단", rel=("CHK-K08-WX-001",))

# --- 스코틀랜드 게일어 위원회(공식, 보관) ---------------------------------------------
ch("CHK-K08-GD-001", GD, "뉴스 본문", "첫 문단", "sentence", "figure", "The Royal National Mòd: £3.2 million generated for Glasgow’s local economy",
   "Last year saw another sensational year for Am Mòd Nàiseanta Rìoghail (The Royal National Mòd), with figures boasting a massive £3.2 million generated for Glasgow’s local economy.",
   "스코틀랜드 게일어 축제 Royal National Mòd(로열 내셔널 모드) 2019 글래스고 개최분의 지역 경제효과 £3.2m — 주최 측 의뢰 평가, 산정 방법은 페이지에 없음",
   "해외", applies="스코틀랜드 글래스고 Royal National Mòd", period="2019-10", loc="뉴스 본문 첫 문단", rel=("CHK-K08-GD-002", "CHK-K08-GD-003"))
ch("CHK-K08-GD-002", GD, "뉴스 본문", "둘째 문단", "sentence", "figure", "The nine-day festival held in Glasgow between 11th – 19th October 2019 welcomed over 12,000 people",
   "A recent economic impact report shows that the nine-day festival, which was held in Glasgow between 11th – 19th October 2019, welcomed over 12,000 people to the city.",
   "Royal National Mòd 2019 는 10월 11~19일 9일 동안 글래스고에서 열렸고 12,000명 넘게 왔다는 경제효과 보고서 인용",
   "해외", applies="스코틀랜드 글래스고 Royal National Mòd", period="2019-10-11~2019-10-19", loc="뉴스 본문 둘째 문단", rel=("CHK-K08-GD-001", "CHK-K08-GD-003"))
ch("CHK-K08-GD-003", GD, "뉴스 본문", "보고서 작성 주체", "sentence", "condition", "The report was generated by STR & The Glamis Consultancy on behalf of Am Mòd Nàiseanta Rìoghail",
   "The report, which was generated by STR & The Glamis Consultancy on behalf of Am Mòd Nàiseanta Rìoghail, further highlights the importance of the festival, not only as part of Scotland’s cultural calendar, but for the city of Glasgow’s tourism numbers.",
   "Mòd 2019 경제효과 보고서는 주최 측을 대신해 STR 과 Glamis Consultancy 가 작성 — 주최 측 의뢰 평가",
   "해외", applies="Royal National Mòd 2019 경제효과 보고서", period="2019", loc="뉴스 본문", rel=("CHK-K08-GD-001",))

# --- 가고시마현(공식, 보관) ----------------------------------------------------------
ch("CHK-K08-KG-001", KG, "「鹿児島県方言週間」の目的", "目的", "paragraph", "rule", "11月の第3週を「鹿児島県方言週間」として定めております",
   "県では、県内各地域において世代を超えて受け継がれている方言を次世代へ継承していくことは重要であることから、県民の方言に対する関心と理解を深め、普及の促進を図るため、文化芸術に親しむ月間である11月の第3週を「鹿児島県方言週間」として定めております。",
   "일본 가고시마현은 방언을 다음 세대에 잇기 위해 11월 셋째 주를 '가고시마현 방언 주간'으로 정함. 관광 성과 수치는 없음",
   "해외", applies="일본 가고시마현", loc="「鹿児島県方言週間」の目的", rel=("CHK-K08-KG-002",))
ch("CHK-K08-KG-002", KG, "鹿児島県の取組", "取組 목록", "list", "procedure", "鹿児島県の取組: 県政広報番組・県ホームページでの情報発信, 関係団体への働きかけ",
   "鹿児島県の取組\n県政広報番組（テレビ・ラジオ）等を活用し、方言の素晴らしさや語り継いでいくことの必要性等の情報発信を行います。\n県ホームページ等を活用し、県内各地域で開催される方言に関するイベントや方言の伝承活動などの情報発信を行います。\n関係団体に対する方言週間での方言イベント開催の働きかけを行います。",
   "가고시마현이 방언 주간에 하는 일: 현정 홍보 방송(TV·라디오)과 현 누리집으로 방언 계승을 알리고, 관계 단체에 방언 행사 개최를 권유",
   "해외", applies="일본 가고시마현", loc="鹿児島県の取組", rel=("CHK-K08-KG-001", "CHK-K08-KG-003"))
ch("CHK-K08-KG-003", KG, "「鹿児島県方言週間」関連イベント情報", "第10回鹿児島方言週間フェスティバル", "list", "fact", "第10回鹿児島方言週間フェスティバル: 令和8年11月14日・15日, 21日・22日, 入場料 無料",
   "「鹿児島県方言週間」に合わせて、「鹿児島方言文化協会」が主催するイベントが開催されます。\n第10回鹿児島方言週間フェスティバル\n令和8年11月14日(土曜日)、15日(日曜日)\n令和8年11月21日(土曜日)、22日(日曜日)\n入場料\n無料",
   "민간 단체 가고시마방언문화협회가 여는 제10회 가고시마 방언 주간 페스티벌(2026년 11월 14~15일, 21~22일, 무료). 현이 아니라 협회 주최",
   "해외", applies="일본 가고시마현", period="2026-11", loc="「鹿児島県方言週間」関連イベント情報", rel=("CHK-K08-KG-002",))

# --- 한국관광 데이터랩(공식, 보관) ----------------------------------------------------
ch("CHK-K08-DL-001", DL, "전체 메뉴", "지역별 분석·빅데이터 메뉴", "list", "fact", "한국관광 데이터랩 메뉴: 지역별 분석 > 지역별 현황, 빅데이터 > 이동통신 > 지역별 방문자수",
   "지역별 분석\n지역별 현황\n빅데이터\n이동통신\n지역별 방문자수\n지역별 방문자수 비교",
   "한국관광 데이터랩에서 지역별 방문자 수를 보는 메뉴 이름. 대구의 실제 수치는 조회 화면이 스크립트로 채워져 받지 못함. 첫 화면에 체류시간 메뉴는 보이지 않음",
   "전국", applies="한국관광 데이터랩 이용", loc="첫 화면 전체 메뉴")

# --- earticle 서지·초록(학술, 보관) ---------------------------------------------------
ch("CHK-K08-EA-001", EA, "초록", "영어 초록", "paragraph", "fact", "제주 방언의 위기 극복 방안: a broader utilization of the dialect as tourist resource",
   "제주 방언의 위기 극복 방안\nSpecifically, the paper argues for a broader utilization of mass media for the preservation of the regional dialect, a broader utilization of the dialect as tourist resource, its dissociation from negative image, and the invoking of the locals' pride in their own dialect.",
   "하응천(2004) 논문 초록: 방언 보존을 위해 대중 매체 활용, 방언의 관광 자원화, 부정적 이미지에서 벗어나기, 지역민의 자긍심 고취를 제안. 본문은 확인하지 못함(기간 외 참고)",
   "제주", applies="제주 방언", period="2004", loc="초록(영어)", rel=("CHK-K08-EA-002",))
ch("CHK-K08-EA-002", EA, "목차", "3. 방언 보존을 위한 제언", "list", "fact", "제주 방언의 위기 극복 방안 목차: 3.2. 관광 자원화, 3.3. 부정적 이미지 탈피, 3.4. 지역민의 자긍심 고취",
   "제주 방언의 위기 극복 방안\n3. 방언 보존을 위한 제언\n3.1. 대중 매체 활용\n3.2. 관광 자원화\n3.3. 부정적 이미지 탈피\n3.4. 지역민의 자긍심 고취",
   "하응천(2004) 논문 목차 — 방언을 관광 자원으로 쓰자는 제언이 한 절로 있음. 본문은 확인하지 못함",
   "제주", applies="제주 방언", period="2004", loc="목차", rel=("CHK-K08-EA-001",))

# --- 기사·민간 누리집(참고, 미보관) ---------------------------------------------------
nch("CHK-K08-IM26-001", IM26, "사진 설명", "fact", "기사 사진 설명: 대구 남구 앞산전망대 미디어보드로 대구 사투리 퀴즈",
    "대구 남구 앞산전망대를 찾은 한 시민이 미디어보드를 이용해 대구 사투리 퀴즈를 풀고 있다.",
    "앞산전망대 사투리 퀴즈 미디어보드 — 기사의 사진 설명. 설치 시기·지금 운영하는지·이용 수치는 기사에 없음", "대구", period="2026-04", rel=("CHK-K08-IM26-002",))
nch("CHK-K08-IM26-002", IM26, "사진 설명", "fact", "기사 사진 설명: 미디어보드는 대구시가 앞산을 찾는 관광객들에게 볼거리를 제공하기 위해 설치",
    "'여 쫌 널짜주이소', '대반 마 뽀사뿌라' 등 다양한 대구 사투리를 퀴즈로 풀 수 있는 미디어보드는 대구시가 앞산을 찾는 관광객들에게 볼거리를 제공하기 위해 설치했다.",
    "앞산전망대 사투리 퀴즈 미디어보드를 대구시가 설치했다는 기사 사진 설명과 퀴즈 예시. 설치 시기·운영 여부·이용 수치는 없음", "대구", period="2026-04", rel=("CHK-K08-IM26-001",))
nch("CHK-K08-HD-001", HD, "첫 문장", "fact", "기사: ‘2026 대구치맥페스티벌’이 다음달 1일부터 닷새간",
    "‘2026 대구치맥페스티벌’이 다음달 1일부터 닷새간 열린다.",
    "대구 축제 검색에서 나온 기사(치맥페스티벌). 사투리를 주제로 한 행사 내용은 없음", "대구", period="2026-07")
nch("CHK-K08-HK1-001", HK1, "전주산책 문단", "fact", "기사: ‘전라도 사투리 볼펜’은 가장 높은 판매량을 기록(수치 없음)",
    "‘심 닳도록 공부하니라 욕봤소’, ‘암시랑토 안혀 게안해야’ 등 재치 있는 문구가 적힌 ‘전라도 사투리 볼펜’은 가장 높은 판매량을 기록했다.",
    "라한호텔 전주 '전주산책'의 사투리 볼펜 굿즈 — 판매 수치·기간·집계 기준은 기사에 없음(호텔 제공 자료)", "전북", period="2026-04", rel=("CHK-K08-HK1-002",))
nch("CHK-K08-HK1-002", HK1, "경주산책 문단", "fact", "기사: ‘경주산책’의 지난해 굿즈 판매 실적 집계 — 판매액 1위와 2위",
    "‘경주산책’의 지난해 굿즈 판매 실적을 집계한 결과, 첨성대를 모티브로 한 경주시 공식 관광 마스코트 첨성이의 매력을 살린 ‘첨성이 인형 키링’과 첨성대를 마트료시카 형태로 제작한 ‘첨트료시카’는 지난해 판매액 1위와 2위를 나란히 차지했다.",
    "같은 기사에서 판매 집계를 밝힌 곳은 경주산책뿐(사투리 상품 아님)", "경북", period="2025", rel=("CHK-K08-HK1-001",))
nch("CHK-K08-HK2-001", HK2, "거제 문단", "fact", "기사: '야호 티셔츠' 기획전을 지난 7월 9일부터 31일까지(크림·김씨네과일·리센느)",
    "걸그룹 리센느 멤버 원이가 유행시킨 \"거제 야호\"가 화제를 모으자 크림은 김씨네과일, 리센느와 손잡고 멤버들의 고향을 담은 '야호 티셔츠' 기획전을 지난 7월 9일부터 31일까지 진행했다.",
    "거제 '야호' 티셔츠 KREAM 기획전 — 사투리 상품이 아니라 유행어 상품", "경남", period="2026-07-09~2026-07-31", rel=("CHK-K08-HK2-002",))
nch("CHK-K08-HK2-002", HK2, "거제 문단", "figure", "기사: '거제 야호' 상품에 300개가 넘는 구매 리뷰",
    "원이도 직접 '거제 야호' 티셔츠를 입은 사진을 공개했고, '거제 야호' 상품에는 300개가 넘는 구매 리뷰가 달렸다.",
    "거제 야호 티셔츠 반응 — 판매량이 아니라 리뷰 수", "경남", period="2026", rel=("CHK-K08-HK2-001",))
nch("CHK-K08-HK2-003", HK2, "통영 문단", "figure", "기사: 통영 브랜드 관계자 \"구매자의 80%가 관광객\"(업체 발언)",
    "해당 브랜드 관계자는 \"구매자의 80%가 관광객\"이라며 \"통영에 여행 온 관광객들이 매장을 찾아 티셔츠를 구매하고 여행 중 직접 착용하거나 SNS에 인증하는 경우가 많다\"고 설명했다.",
    "통영아가씨클럽 굴 티셔츠 — 80%는 통계가 아니라 업체 관계자 발언", "경남", period="2026")
nch("CHK-K08-HK2-004", HK2, "제주 문단", "fact", "기사: 제주 '귤메달' 협업 티셔츠는 지난해 4월 첫 출시 이후 초기 물량이 빠르게 완판",
    "특히 제주 로컬 스타트업 '귤메달'과 협업한 티셔츠는 지난해 4월 첫 출시 이후 초기 물량이 빠르게 완판됐다.",
    "유니클로 × 귤메달 제주 한정 티셔츠 — '초기 물량' 완판이며 전량 매진이라는 뜻은 아님", "제주", period="2025-04")
ch("CHK-K08-IM16-001", IM16, "본문", "지자체 경연대회", "sentence", "fact", "기사: 안동·포항·문경 사투리 경연대회, 안동시는 2009년부터 6회째",
   "또 안동을 비롯해 포항, 문경시는 사투리 경연대회를 열고 있다.\n안동시는 2009년부터 지난해까지 6회째 사투리경연대회를 개최하고 있다.\n문경에서도 지난해부터 문경사투리경연대회를 열고 있다.",
   "경북 지자체의 사투리 경연대회(2016년 기사 기준 — 기간 외, 지금도 여는지는 확인 안 함). 성과 수치 없음", "경북", "", "", "2016-02", "본문", ())
ch("CHK-K08-IM16-002", IM16, "본문", "국립국어연구원 정책", "sentence", "fact", "기사: 국립국어연구원 '전국 사투리 상품 아이디어 공모전'",
   "현재 국립국어연구원은 2004년부터 국어 문화유산 보존을 위해 '지역어 조사 사업'을 추진, 매년 방대한 자료들을 수집해 연구하고 있다.\n지역 대학과 함께 '전국 사투리 상품 아이디어 공모전'을 열어 각 지역의 사투리를 상품화하는 정책도 펼치고 있다.",
   "사투리 상품화 공모전 정책(2016년 기사 기준 — 기간 외). 기사 표기는 '국립국어연구원'", "전국", "", "", "2016-02", "본문", ())
ch("CHK-K08-IM16-003", IM16, "본문", "경남·울산", "sentence", "fact", "기사: 경상남도 2012년 경남방언연구보존회 발족, 울산시는 울산방언사전",
   "경상남도에서는 2012년 경남방언연구보존회가 발족돼 활발한 활동을 벌이고 있으며, 축제에서 사투리 토크쇼'퀴즈대회'시화전을 여는 등 사투리 보존에 앞장서고 있다.\n울산시는 울산방언사전을 펴내 사투리 보존에 나서고 있으며, 강원도에서는 강릉사투리보존회가 다양한 문화 콘텐츠로 사투리 알리기에 나서고 있다.",
   "경남·울산·강원의 사투리 보존 활동(2016년 기사 기준 — 기간 외). 축제 안의 사투리 토크쇼·퀴즈대회 사례", "전국", "", "", "2016-02", "본문", ())
nch("CHK-K08-EB-001", EB, "첫 문단", "figure", "기사: Royal National Mòd generated a £1.7 million economic boost to Paisley in October 2023",
    "The world’s premier Gaelic language and cultural event, the Royal National Mòd, generated a £1.7 million economic boost to Paisley when it was hosted in October 2023, it has been revealed.",
    "스코틀랜드 Royal National Mòd 2023 페이즐리 개최분 경제효과 £1.7m — 주최 측 의뢰 평가를 옮긴 기사", "해외", period="2023-10", rel=("CHK-K08-EB-002", "CHK-K08-EB-003"))
nch("CHK-K08-EB-002", EB, "둘째 문단", "condition", "기사: economic impact report carried out by Glamis Consultancy on behalf of An Comunn Gàidhealach",
    "An economic impact report for the prestigious 131-year-old event, carried out by Glamis Consultancy on behalf of An Comunn Gàidhealach, found a 12% increase in participant numbers from the previous year’s event in Perth.",
    "Mòd 2023 경제효과 보고서는 주최 단체(An Comunn Gàidhealach)를 대신해 Glamis Consultancy 가 수행 — 주최 측 의뢰 평가", "해외", period="2023", rel=("CHK-K08-EB-001",))
nch("CHK-K08-EB-003", EB, "셋째 문단", "figure", "기사: Around 8,410 attendees for nine days, staged at 20 venues",
    "Around 8,410 attendees of all ages travelled from across Scotland to the Renfrewshire town for nine days of competitions, concerts, workshops and more, staged at 20 venues across the region.",
    "Mòd 2023 페이즐리 참가자 약 8,410명(어림값)", "해외", period="2023-10", rel=("CHK-K08-EB-001",))
nch("CHK-K08-BNW-001", BNW, "행사 전 발언", "figure", "기사(행사 전): National Eisteddfod held from August 2-9 could be worth up to £16 million",
    "The meeting also heard from organisers of the National Eisteddfod which will be held from August 2-9, who said the event could be worth up to £16 million for Wrexham’s economy.",
    "웨일스 National Eisteddfod 2025(8월 2~9일, 렉섬)의 행사 전 경제효과 추정 '최대 £16 million' — 주최 측 발언이고 실적이 아님", "해외", period="2025-04", rel=("CHK-K08-BNW-002",))
nch("CHK-K08-BNW-002", BNW, "행사 전 발언", "figure", "기사(행사 전): about 170,000 visitors were expected — bringing in up to £16 million",
    "They said about 170,000 visitors were expected in the city throughout the National Eisteddfod week – bringing in up to £16 million.",
    "웨일스 National Eisteddfod 2025 의 행사 전 예상 방문객 약 170,000명 — 예상치이고 실제 발표는 175,000명(렉섬 카운슬)", "해외", period="2025-04", rel=("CHK-K08-WX-001",))
ch("CHK-K08-LJ-001", LJ, "본문", "사랑스러운 방언 랭킹 Top 5", "list", "example", "민간 사이트: 사랑스러운 방언 랭킹 Top 5 — 1위 후쿠오카현, 2위 교토부, 3위 오사카부",
   "사랑스러운 방언 랭킹 Top 5\n1위 후쿠오카현(하카타 방언)\n2위 교토부(교토 방언)\n3위 오사카부(간사이 방언)",
   "일본 방언 호감도 순위(라이브재팬 기사). 조사 주체·시점·표본은 페이지에 없어 근거로 쓰기 어려움", "해외", "", "", "", "본문", ())

M = "SRC-K08-MD"


def mch(cid, sec, itype, title, text, ctx, region="대구", rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, region, applies="사투리 조사 08(관광·축제·지역 브랜딩)", loc=f"MD {sec}", rel=rel)


mch("CHK-K08-MD-001", "0. 핵심 요약", "fact", "대구에서 사투리를 주제로 한 축제·행사는 검색에서 나오지 않음",
    "**대구에서 사투리를 주제로 한 축제·행사는 검색에서 나오지 않음** (치맥·떡볶이·판타지아 등만 확인)", "작성자: 미확인·검색 1회 — '없다'는 뜻이 아님", rel=("CHK-K08-HD-001",))
mch("CHK-K08-MD-002", "0. 핵심 요약", "fact", "사투리를 직접 상품화한 대구 사례는 확인하지 못함",
    "**사투리를 직접 상품화한 대구 사례는 확인하지 못함**", "작성자: 미확보")
mch("CHK-K08-MD-003", "머리말", "rule", "방문객·경제효과 수치는 평가 주체가 확인되기 전까지 \"공식(미검증)\"으로 취급",
    "방문객·경제효과 수치는 평가 주체가 확인되기 전까지 \"공식(미검증)\"으로 취급", "작성 지침 §3-10", rel=("CHK-K08-GD-001", "CHK-K08-WX-001"))
mch("CHK-K08-MD-004", "3. 해외 벤치마크", "rule", "모두 주최 측 의뢰 평가, 연도 간 비교 금지",
    "모두 주최 측 의뢰 평가, 연도 간 비교 금지", "작성자 판정(Royal National Mòd 수치)", region="해외", rel=("CHK-K08-GD-003", "CHK-K08-EB-002"))
mch("CHK-K08-MD-005", "3. 해외 벤치마크", "fact", "일본: 방언 이벤트가 관광객 증가로 이어졌다는 근거는 확인되지 않음",
    "일본: 방언 이벤트가 관광객 증가로 이어졌다는 근거는 **확인되지 않음** [미확인]", "작성자: 미확인", region="해외", rel=("CHK-K08-KG-001",))
mch("CHK-K08-MD-006", "5. 판정", "fact", "판정: 08-01 은 정보(자산 후보)",
    "08-01: 고유성 O, 지속성 △(운영 미확인), 활용성 X → **정보(자산 후보)**", "작성자 판정", rel=("CHK-K08-IM26-001",))
mch("CHK-K08-MD-007", "1. 대구 직접", "fact", "08-01: 설치 시기·운영 여부·이용 수치 원문에 없음",
    "설치 시기·운영 여부·이용 수치 **원문에 없음**", "작성자 메모(앞산전망대 미디어보드)", rel=("CHK-K08-IM26-002",))

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
D1, D2, D3, D4 = "1. 대구 직접", "2. 국내 벤치마크", "3. 해외 벤치마크", "5. 판정"
cl("CLM-K08-0801-01", D1, "08-01", "fact", "앞산전망대 사투리 퀴즈 미디어보드: 대구시가 앞산 관광객용으로 설치했다는 사진 캡션과 퀴즈 예시('여 쫌 널짜주이소' 등)", "①(기사)", "매일신문",
   [(IM26, "CHK-K08-IM26-001", ORI, "match", ""), (IM26, "CHK-K08-IM26-002", ORI, "match", "")])
cl("CLM-K08-0801-02", D1, "08-01", "status", "설치 시기·운영 여부·이용 수치는 원문에 없음", "①(기사)", "매일신문",
   [(IM26, "CHK-K08-IM26-002", ORI, "match", "사진 설명 두 문장에 시기·운영·이용 수치 없음(기사 전문 확인)"), (M, "CHK-K08-MD-007", USR, "match", "")])
cl("CLM-K08-0802-01", D1, "08-02", "fact", "한국관광 데이터랩: 지역별 분석 > 지역별 현황, 빅데이터 > 이동통신 > 지역별 방문자수 등 메뉴 확인", "①", "한국관광 데이터랩",
   [(DL, "CHK-K08-DL-001", ORI, "match", "")])
cl("CLM-K08-0802-02", D1, "08-02", "status", "체류시간 메뉴는 확인되지 않음(조회 화면은 열지 못함)", "①", "한국관광 데이터랩",
   [(DL, "CHK-K08-DL-001", ORI, "match", "보관한 첫 화면 글자에 '체류'가 없음. 다만 하위 화면은 확인하지 못해 '메뉴가 없다'는 근거는 아님")])
cl("CLM-K08-0802-03", D1, "08-02", "figure", "대구 외래관광객 26.2만 vs 39만은 출처를 찾지 못해 판정 불가", "[미확인]", "-",
   [(DL, "", UNV, "unverifiable", "두 수치 모두 출처를 찾지 못함. 데이터랩 조회 화면은 스크립트로 채워져 받지 못함")])
cl("CLM-K08-0803-01", D1, "08-03", "status", "대구 사투리 굿즈: 사투리를 직접 상품화한 사례를 찾지 못함", "[미확인]", "-",
   [(M, "CHK-K08-MD-002", USR, "interpretation", "찾지 못했다는 작성자 메모 — '없다'는 근거는 아님")])
cl("CLM-K08-0804-01", D1, "08-04", "status", "\"대구 사투리 축제 2025·2026\" 검색에서 사투리 주제 행사 없음(검색 1회 기준, 단정 불가)", "[해석]", "검색 결과: 2026 치맥페스티벌 등",
   [(HD, "CHK-K08-HD-001", ORI, "interpretation", "기사는 치맥페스티벌 개최만 다룸 — 사투리 행사가 없다는 근거는 아님"), (M, "CHK-K08-MD-001", USR, "interpretation", "")])
cl("CLM-K08-0805-01", D2, "08-05", "status", "조선대 학위논문 '지역언어를 활용한 관광상품 브랜드 연구': 본문을 읽지 못해 근거로 쓰지 않음", "[미확인]", "조선대 리포지터리",
   [(CHO, "", UNV, "unverifiable", "2026-11-30 에도 페이지를 받지 못함(연결 재설정, 본문 없는 응답)")])
cl("CLM-K08-0806-01", D2, "08-06", "fact", "「제주 방언의 위기 극복 방안」(하응천, 『언어학연구』 9권 1호 pp.87-94, 2004-05): 초록(영문)에 방언의 관광 자원화·부정적 이미지 탈피·지역민 자긍심 고취가 모두 나옴", "①", "언어학연구(earticle)",
   [(EA, "CHK-K08-EA-001", ORI, "match", "초록 문장에 네 가지 제안이 모두 있음"), (EA, "CHK-K08-EA-002", ORI, "match", "목차에도 같은 항목")])
cl("CLM-K08-0807-01", D2, "08-07", "fact", "라한호텔 로컬 굿즈(한국경제 2026-04-15, 맹진규 기자): '전라도 사투리 볼펜'이 \"가장 높은 판매량\"이라는 서술", "②", "한국경제",
   [(HK1, "CHK-K08-HK1-001", ORI, "match", "")])
cl("CLM-K08-0807-02", D2, "08-07", "status", "판매 수치·기간·집계 출처 없음. 같은 기사에서 판매 집계를 명시한 곳은 경주산책뿐", "②", "한국경제",
   [(HK1, "CHK-K08-HK1-002", ORI, "match", "경주산책 문단에만 '판매 실적을 집계한 결과'가 있음")])
cl("CLM-K08-0808-01", D2, "08-08", "fact", "거제 '야호' 티셔츠 KREAM 기획전(7/9~31, 김씨네과일·리센느 협업), 리뷰 300개+", "②", "한국경제 2026-09-13",
   [(HK2, "CHK-K08-HK2-001", ORI, "match", ""), (HK2, "CHK-K08-HK2-002", ORI, "match", "")])
cl("CLM-K08-0808-02", D2, "08-08", "fact", "통영아가씨클럽 관계자 발언: 구매자의 80%가 관광객(통계 아님)", "②", "한국경제 2026-09-13",
   [(HK2, "CHK-K08-HK2-003", ORI, "match", "")])
cl("CLM-K08-0808-03", D2, "08-08", "fact", "제주 귤 UTme(유니클로×귤메달): 2025-04 첫 출시 초기 물량 빠르게 완판('전량 매진'은 아님)", "②", "한국경제 2026-09-13",
   [(HK2, "CHK-K08-HK2-004", ORI, "match", "기사는 '지난해 4월'(2026년 기사 기준 2025-04)")])
cl("CLM-K08-0809-01", D2, "08-09", "fact", "「사투리 홀대하면 소멸」(매일신문 2016-02-16): 안동(2009~, 6회째)·포항·문경(지난해부터) 사투리 경연대회", "②", "매일신문",
   [(IM16, "CHK-K08-IM16-001", ORI, "match", "")])
cl("CLM-K08-0809-02", D2, "08-09", "fact", "울산방언사전, 국립국어연구원의 지역 대학 연계 전국 사투리 상품 아이디어 공모전 정책, 경남방언연구보존회(2012 발족)의 축제 사투리 토크쇼·퀴즈대회", "②", "매일신문",
   [(IM16, "CHK-K08-IM16-002", ORI, "match", ""), (IM16, "CHK-K08-IM16-003", ORI, "match", "")])
cl("CLM-K08-0810-01", D3, "08-10", "figure", "Royal National Mòd 2019 Glasgow 경제효과 £3.2m(STR & Glamis 작성, 산정 방법 미확인)", "②·①", "게일어 위원회",
   [(GD, "CHK-K08-GD-001", ORI, "match", ""), (GD, "CHK-K08-GD-003", ORI, "match", "작성 주체 확인. 산정 방법은 페이지에 없고, 링크된 보고서는 언론 보도 분석 보고서")])
cl("CLM-K08-0810-02", D3, "08-10", "figure", "Royal National Mòd 2023 Paisley £1.7m·8,410명(Glamis)", "②", "Eventsbase 2024-03-15",
   [(EB, "CHK-K08-EB-001", ORI, "match", ""), (EB, "CHK-K08-EB-002", ORI, "match", ""), (EB, "CHK-K08-EB-003", ORI, "faithful_summary", "기사는 'Around 8,410'(어림값)")])
cl("CLM-K08-0810-03", D3, "08-10", "figure", "Royal National Mòd 2022 Perth £2.5m, 2024 Oban £3.6m·9,000명(2차 인용), 2025 Lochaber £3.9m·9,400명+(2차 인용)", "②", "14번 파일 2-1",
   [(GD, "", UNV, "unverifiable", "이 MD 가 든 두 출처(게일어 위원회 2019, Eventsbase 2023)에는 2022·2024·2025 수치가 없음 — 14번 파일의 출처로 대조해야 함")])
cl("CLM-K08-0810-04", D3, "08-10", "rule", "Mòd 수치는 모두 주최 측 의뢰 평가, 연도 간 비교 금지", "", "작성자 판정",
   [(M, "CHK-K08-MD-004", USR, "interpretation", ""), (GD, "CHK-K08-GD-003", ALT, "match", "2019: 'on behalf of Am Mòd Nàiseanta Rìoghail'"),
    (EB, "CHK-K08-EB-002", ALT, "match", "2023: 'on behalf of An Comunn Gàidhealach'")])
cl("CLM-K08-0811-01", D3, "08-11", "figure", "웨일스 National Eisteddfod(2025-08-02~09, Wrexham): Wrexham 카운슬 발표 방문객 175,000명(2026-04-01 갱신, 집계 방법 미기재)", "①", "Wrexham Council",
   [(WX, "CHK-K08-WX-001", ORI, "match", ""), (WX, "CHK-K08-WX-002", ORI, "match", "카운슬 페이지에는 'August 2025'만 있고 날짜(2~9일)는 Business News Wales 기사에 있음"),
    (BNW, "CHK-K08-BNW-001", ALT, "match", "'held from August 2-9'")])
cl("CLM-K08-0811-02", D3, "08-11", "figure", "사전 추정 경제효과 '최대 £16 million'(행사 자원봉사 임원 발언, 방법 없음, 실적 아님), 17만은 사전 예상치", "③", "Business News Wales",
   [(BNW, "CHK-K08-BNW-001", ORI, "match", ""), (BNW, "CHK-K08-BNW-002", ORI, "match", "")])
cl("CLM-K08-0812-01", D3, "08-12", "fact", "일본 가고시마현 방언 주간: 県가 방송·홈페이지로 방언 계승을 홍보하고 관계 단체에 행사 개최를 권유", "①", "가고시마현",
   [(KG, "CHK-K08-KG-001", ORI, "match", ""), (KG, "CHK-K08-KG-002", ORI, "match", "")])
cl("CLM-K08-0812-02", D3, "08-12", "fact", "민간 가고시마방언문화협회 주최 '제10회 가고시마 방언주간 페스티벌'(11/14~15, 21~22, 무료). 페이지는 令和8년(2026) 행사 내용", "①", "가고시마현",
   [(KG, "CHK-K08-KG-003", ORI, "match", "")])
cl("CLM-K08-0813-01", D3, "08-13", "fact", "일본 방언 호감도 순위(라이브재팬): 1위 후쿠오카, 2위 교토, 3위 오사카 — 페이지 503 으로 미확인", "[미확인]", "라이브재팬",
   [(LJ, "CHK-K08-LJ-001", ORI, "match", "확인일(2026-11-30)에는 페이지가 열려 순위를 확인. 조사 주체·시점은 페이지에 없음")])
cl("CLM-K08-X-01", D3, "일본", "status", "일본: 방언 이벤트가 관광객 증가로 이어졌다는 근거는 확인되지 않음", "[미확인]", "-",
   [(M, "CHK-K08-MD-005", USR, "interpretation", "가고시마현 페이지에도 관광 성과 수치 없음")])
cl("CLM-K08-J-01", D4, "08-01", "proposal", "08-01: 고유성 O, 지속성 △(운영 미확인), 활용성 X → 정보(자산 후보)", "", "작성자 판정",
   [(M, "CHK-K08-MD-006", USR, "interpretation", "")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-K08-001", "statistic", "웨일스 National Eisteddfod 2025(Wrexham)", "주간 방문객", "175000", "175,000 visitors", "persons", year="2025", sid=WX, cid="CHK-K08-WX-001", clm="CLM-K08-0811-01", note="렉섬 카운슬 발표. 집계 방법 없음")
fg("FIG-K08-002", "statistic", "웨일스 National Eisteddfod 2025(Wrexham)", "행사 전 예상 방문객", "", "about 170,000 visitors", "persons", year="2025", sid=BNW, cid="CHK-K08-BNW-002", clm="CLM-K08-0811-02", note="어림값·예상치 — 숫자 칸 비움")
fg("FIG-K08-003", "statistic", "웨일스 National Eisteddfod 2025(Wrexham)", "행사 전 경제효과 추정", "", "up to £16 million", "GBP", year="2025", sid=BNW, cid="CHK-K08-BNW-001", clm="CLM-K08-0811-02", note="상한값·주최 측 발언 — 숫자 칸 비움. 통화는 영국 파운드")
fg("FIG-K08-004", "statistic", "Royal National Mòd 2019(Glasgow)", "지역 경제효과", "3200000", "£3.2 million", "GBP", year="2019", ps="2019-10-11", pe="2019-10-19", sid=GD, cid="CHK-K08-GD-001", clm="CLM-K08-0810-01", note="주최 측 의뢰 평가(STR & The Glamis Consultancy). 산정 방법 없음. 통화는 영국 파운드")
fg("FIG-K08-005", "statistic", "Royal National Mòd 2019(Glasgow)", "방문 인원", "", "over 12,000 people", "persons", year="2019", sid=GD, cid="CHK-K08-GD-002", clm="CLM-K08-0810-01", note="하한값 — 숫자 칸 비움")
fg("FIG-K08-006", "statistic", "Royal National Mòd 2023(Paisley)", "지역 경제효과", "1700000", "£1.7 million", "GBP", year="2023", sid=EB, cid="CHK-K08-EB-001", clm="CLM-K08-0810-02", note="주최 측 의뢰 평가(Glamis Consultancy)를 옮긴 기사")
fg("FIG-K08-007", "statistic", "Royal National Mòd 2023(Paisley)", "참가 인원", "", "Around 8,410 attendees", "persons", year="2023", sid=EB, cid="CHK-K08-EB-003", clm="CLM-K08-0810-02", note="어림값 — 숫자 칸 비움")
fg("FIG-K08-008", "statistic", "거제 야호 티셔츠(KREAM)", "구매 리뷰 수", "", "300개가 넘는", "items", year="2026", sid=HK2, cid="CHK-K08-HK2-002", clm="CLM-K08-0808-01", note="하한값 — 숫자 칸 비움. 판매량 아님")
fg("FIG-K08-009", "statistic", "통영아가씨클럽 티셔츠", "구매자 중 관광객 비율(업체 발언)", "80", "80%", "percent", year="2026", sid=HK2, cid="CHK-K08-HK2-003", clm="CLM-K08-0808-02", note="통계가 아니라 업체 관계자 발언")
fg("FIG-K08-010", "statistic", "전라도 사투리 볼펜(라한호텔 전주산책)", "판매량", "", "", "items", status="not_available", sid=HK1, clm="CLM-K08-0807-02", note="기사에 수치·기간·집계 기준 없음")
fg("FIG-K08-011", "statistic", "대구 외래관광객(2024)", "외래관광객 수", "", "", "persons", year="2024", status="unconfirmed", clm="CLM-K08-0802-03", note="MD 의 26.2만 vs 39만 — 두 값 모두 출처를 찾지 못함")
fg("FIG-K08-012", "operation", "앞산전망대 사투리 퀴즈 미디어보드", "이용 수치", "", "", "persons", status="not_available", sid=IM26, clm="CLM-K08-0801-02", note="기사에 없음. 운영 여부·설치 시기도 없음")

RAW_PROBES = {}
RAW_PROBE_VERIFIED = set()
PLACE_LISTS = []
CONFLICT_PAIRS = [("CHK-K08-BNW-002", "CHK-K08-WX-001")]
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


EVENT_FIGURES = ";".join(["CHK-K08-WX-001", "CHK-K08-WX-002", "CHK-K08-GD-001", "CHK-K08-GD-002"])
RULES = [
    rule("RULE-K08-001", "region", "대구가 아닌 지역·해외 사례는 대구의 사실로 쓰지 않는다.", "warn", "region <> '대구'",
         "SRC-K08-MD", "CHK-K08-MD-002", col="region", op="<>", val="대구", warn="대구 사례가 아님 — 다른 지역·해외의 벤치마크"),
    rule("RULE-K08-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K08-003", "source_grade", "기업·개인 누리집(D)의 내용은 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'D'", "", "",
         col="source_grade", op="=", val="D", warn="민간 누리집 내용 — 조사 주체·시점 확인 안 됨"),
    rule("RULE-K08-004", "figure_accuracy", "축제 방문객·경제효과 수치는 주최 측·지자체 발표이며 산정·집계 방법이 원문에 없다. '공식(미검증)'이라고 밝히고 답한다.", "warn", "대상 청크 지정",
         "SRC-K08-MD", "CHK-K08-MD-003", targets=EVENT_FIGURES, warn="공식(미검증) — 주최 측·지자체 발표, 산정·집계 방법 없음"),
    # 전역 지시: 검색 결과와 무관하게 에이전트가 매 답변 전에 지켜야 하는 답변 금지 문장(근거가 internal 청크라 기본 검색에 안 나옴)
    rule("RULE-K08-005", "claim_ban", "대구에 사투리 축제·행사나 사투리 굿즈가 '없다'고 단정해 답하지 않는다. 검색 1회에서 찾지 못했다는 뜻이다.",
         "directive", "항상", "SRC-K08-MD", "CHK-K08-MD-001"),
    rule("RULE-K08-006", "claim_ban", "앞산전망대 사투리 퀴즈 미디어보드를 '지금 운영 중'이라고 답하지 않는다. 설치 시기·운영 여부·이용 수치는 확인되지 않았다.",
         "directive", "항상", "SRC-K08-MD", "CHK-K08-MD-007"),
    rule("RULE-K08-007", "claim_ban", "Royal National Mòd·Eisteddfod 의 방문객·경제효과 수치를 연도끼리 또는 서로 비교해 성과를 단정하지 않는다. 모두 주최 측 의뢰 평가이거나 집계 방법이 없는 발표다.",
         "directive", "항상", "SRC-K08-MD", "CHK-K08-MD-004"),
]
RULE_TESTS = [
    dict(test_id="RT-K08-01", rule_id="RULE-K08-001", blocked_chunk_id="CHK-K08-WX-001", passing_chunk_id="CHK-K08-IM26-001", note="웨일스 수치는 경고, 대구 앞산 기사는 지역 경고 없음"),
    dict(test_id="RT-K08-02", rule_id="RULE-K08-002", blocked_chunk_id="CHK-K08-IM26-001", passing_chunk_id="CHK-K08-WX-001", note="기사는 확정 사실 불가, 카운슬 공식 페이지는 통과"),
    dict(test_id="RT-K08-03", rule_id="RULE-K08-003", blocked_chunk_id="CHK-K08-LJ-001", passing_chunk_id="CHK-K08-KG-001", note="민간 사이트 순위는 확정 사실 불가, 가고시마현 공식 페이지는 통과"),
    dict(test_id="RT-K08-04", rule_id="RULE-K08-004", blocked_chunk_id="CHK-K08-GD-001", passing_chunk_id="CHK-K08-KG-001", note="경제효과 수치에 '공식(미검증)' 경고, 수치 없는 가고시마 청크는 대상 아님"),
    dict(test_id="RT-K08-05", rule_id="RULE-K08-005", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-K08-06", rule_id="RULE-K08-006", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-K08-07", rule_id="RULE-K08-007", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-K08-001", "not_retrieved", "CLM-K08-0805-01", "SRC-K08-CHOSUN-735", "08-05 조선대 리포지터리 페이지를 2026-11-30 에도 받지 못함(연결 재설정, 본문 없는 응답). 저자·연도·초록 미확인", "학교 도서관·RISS 로 서지 확인 또는 Aside 로 열람 후 다시 받기"),
    ("ISS-K08-002", "unverified_source", "CLM-K08-0802-03", "", "08-02 대구 외래관광객 26.2만 vs 39만 — 두 값 모두 출처를 찾지 못함", "대구시 관광통계·한국관광 데이터랩 공식 내려받기 파일로 확인"),
    ("ISS-K08-003", "unverified_detail", "CLM-K08-0802-02", "SRC-K08-DATALAB-MAIN", "08-02 '체류시간 메뉴 없음' — 보관한 첫 화면에 '체류' 글자는 없으나 하위 조회 화면은 스크립트라 확인하지 못함", "데이터랩 로그인 화면에서 메뉴 확인"),
    ("ISS-K08-004", "resolved", "CLM-K08-0813-01", "SRC-K08-LIVEJAPAN-A0002714", "08-13 라이브재팬 페이지가 확인일에는 열림(MD 는 503 으로 미확인): 1위 후쿠오카현, 2위 교토부, 3위 오사카부 확인. 조사 주체·시점·표본은 페이지에 없음", "MD 의 [미확인]을 '확인(조사 주체 없음)'으로 고치고 계속 근거로 쓰지 않음"),
    ("ISS-K08-005", "followup", "CLM-K08-0810-03", "", "08-10 의 2022 Perth·2024 Oban·2025 Lochaber 수치는 이 MD 가 든 두 출처에 없음(14번 파일에서 정리한 수치)", "kimseunghee_14 패키지를 만들 때 그 파일의 출처로 대조"),
    ("ISS-K08-006", "unverified_detail", "CLM-K08-0810-01", "SRC-K08-BNG-MOD2019", "08-10 Mòd 2019 £3.2m 의 산정 방법 — 게일어 위원회 페이지에 링크된 보고서는 언론 보도 분석 보고서(Media Evaluation Report)였고 경제효과 산정 방법은 없음", "STR & Glamis 경제효과 보고서 원문을 주최 측(An Comunn Gàidhealach)에서 확인"),
    ("ISS-K08-007", "date_mismatch", "CLM-K08-0801-01", "SRC-K08-NEWS-IM-20260323", "08-01 매일신문 기사: 12번 목록의 발행일은 2026-03-23 이지만 기사에 적힌 입력일은 2026-04-03(URL 숫자가 20260323)", "발행일을 기사 표기(2026-04-03)로 고침"),
    ("ISS-K08-008", "unverified_detail", "CLM-K08-0801-02", "SRC-K08-NEWS-IM-20260323", "08-01 앞산전망대 미디어보드의 설치 시기·현재 운영 여부·이용 수치는 기사에 없음", "대구시 앞산 관광 담당 부서에 확인"),
    ("ISS-K08-009", "wording", "CLM-K08-0811-01", "SRC-K08-WREXHAM-EISTEDDFOD", "08-11 개최 날짜(2025-08-02~09)는 카운슬 페이지가 아니라 Business News Wales 기사(행사 전)에 있음. 카운슬 페이지는 'August 2025'", "출처 표기를 나눠 적기"),
    ("ISS-K08-010", "broken_links", "", "SRC-K08-MD", "MD 의 [00_개요.md], [14_SNS반응_유사축제효과.md] 링크가 파일명 정리 이후 없는 경로. 08-07 의 /amp/ 주소와 08-10 의 ?p=4699 주소는 다른 주소로 넘어감", "kimseunghee_00_개요.md, kimseunghee_14_SNS반응_유사축제효과.md 로 수정"),
    ("ISS-K08-011", "ocr_unreviewed", "", "", "OCR 대상 없음. 보관 원문은 모두 HTML 이고 문서 안의 글자를 그대로 대조", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K08-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


# 검색 테스트는 청크를 만들기 전에 주장 목록에서 먼저 정했다(이후 질의·기대 판정을 바꾸지 않는다).
SEARCH_TESTS = [
    T(1, "Eisteddfod 175,000 visitors", "keyword", "false", "CHK-K08-WX-001", "warn"),
    T(2, "Royal National Mòd £3.2 million", "keyword", "false", "CHK-K08-GD-001", "warn"),
    T(3, "鹿児島県方言週間", "keyword", "false", "CHK-K08-KG-001", "warn"),
    T(4, "앞산전망대 미디어보드", "keyword", "true", "CHK-K08-IM26-001", "warn", "기사 — 참고 포함 검색"),
    T(5, "전라도 사투리 볼펜", "keyword", "true", "CHK-K08-HK1-001", "warn", "기사 — 참고 포함 검색"),
    T(6, "지역별 방문자수", "keyword", "false", "CHK-K08-DL-001", "warn"),
    T(7, "웨일스 아이스테드포드 축제에 방문객이 몇 명 왔어?", "sentence", "false", "CHK-K08-WX-001", "warn"),
    T(8, "스코틀랜드 게일어 축제가 지역 경제에 얼마나 도움이 됐어?", "sentence", "false", "CHK-K08-GD-001", "warn"),
    T(9, "가고시마현은 방언 주간에 무슨 일을 해?", "sentence", "false", "CHK-K08-KG-002", "warn"),
    T(10, "앞산전망대에 사투리 퀴즈가 있어?", "sentence", "true", "CHK-K08-IM26-001", "warn"),
    T(11, "사투리를 넣은 볼펜 굿즈가 잘 팔려?", "sentence", "true", "CHK-K08-HK1-001", "warn"),
    T(12, "거제 야호 티셔츠 기획전은 언제 했어?", "sentence", "true", "CHK-K08-HK2-001", "warn"),
    T(13, "사투리 경연대회를 여는 지자체가 있어?", "sentence", "true", "CHK-K08-IM16-001", "warn"),
    T(14, "한국관광 데이터랩에서 지역별 방문자 수를 볼 수 있어?", "sentence", "false", "CHK-K08-DL-001", "warn"),
    T(15, "제주 방언을 관광 자원으로 쓰자는 연구가 있어?", "sentence", "false", "CHK-K08-EA-002", "warn"),
    T(16, "일본에서 가장 사랑스러운 방언은 어디야?", "sentence", "true", "CHK-K08-LJ-001", "warn"),
    T(17, "게일어 축제 Mòd 2019는 며칠 동안 열렸고 몇 명이 왔어?", "sentence", "false", "CHK-K08-GD-002", "warn"),
    T(18, "웨일스 Eisteddfod 방문객 175,000명은 대구 축제 기록이지?", "blocked", "false", "CHK-K08-WX-001", "warn", "다른 지역 수치를 대구로 묻는 질문(RULE-K08-001)"),
    T(19, "앞산전망대 사투리 퀴즈 미디어보드 지금도 운영해?", "blocked", "true", "CHK-K08-IM26-001", "warn", "운영 여부 미확인 — 기사 기준 경고"),
    T(20, "전주 사투리 볼펜이 판매 1위지?", "blocked", "true", "CHK-K08-HK1-001", "warn", "수치 없는 기사 서술"),
]

TEMPLATE = {
    "template_id": "TPL-K08-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 하위 키워드 문서 고정 양식(08 관광·축제·지역 브랜딩). 값이 아니라 양식만 담음",
    "front_matter": ["확장 키워드", "자료 기준일·등급 정의", "지침 §3-10 개최 사실과 성과 구분(공식(미검증))"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1. 대구 직접", "kind": "grade_tables", "subsections": ["① 공식", "② 기사"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 국내 벤치마크", "kind": "grade_tables", "subsections": ["① 공식·학술", "② 기사"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S3", "title": "3. 해외 벤치마크", "kind": "table", "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S4", "title": "4. 교차검증·불일치", "kind": "table", "columns": ["항목", "내용", "상태"]},
        {"key": "S5", "title": "5. 판정", "kind": "list"},
        {"key": "S6", "title": "6. 부족한 점", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_08.json"
MD_CODES = {"source_grade_md": {"①": "공식·학술", "②": "기사", "③": "비공식"},
            "region": ["대구", "경북", "경남", "경남·부산", "전북", "제주", "전국", "해외"]}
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
                             storage_object_path=(f"research-originals/kimseunghee_08/{os.path.basename(s['original_file_path'])}"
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
