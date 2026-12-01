# -*- coding: utf-8 -*-
"""minju_02_캐릭터.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 M02 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "M02"
ACCESSED = "2026-12-01"
VERSION = "v1"

MD_ID = "MD-M02"
MD_PATH = "local 리서치/minju_02_캐릭터.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "e3a40af6d46674ca8b5a699ea3b4e75d210e029e"
MD_BLOB = "6a9c4b4a1dae827579c682f5feec7eb9a0e885b2"
MD_SOURCE_ID = "SRC-M02-MD"
MD_TITLE = "02. 캐릭터 (하위 키워드: 캐릭터 IP·라이선스)"
MD_WRITTEN = "2026-10-29"
MD_VERSION = "자료 기준일 2026-10-29"
MD_NOTES = "written_date 는 문서의 '자료 기준일: 2026-10-29'. 기준 main e3a40af, blob 6a9c4b4. 원본은 originals/SRC-M02-MD.md"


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


PUB_R = "지방자치단체 보도자료·누리집 — 이용 조건은 게시물 표시(공공누리 등)를 따름, 원문 보관은 대조 근거용"
GOV_R = "공공기관 게시 자료 — 이용 조건은 게시물 표시를 따름, 원문 보관은 대조 근거용"
SNAP_R = "민간 누리집 — 원문 재배포 안 함, URL과 짧은 발췌만 기록"


def SNAP(id_, title, pub_name, url, pub, basis, snap, sha, notes="", grade="D", dtype="official_web"):
    return S(id_, title, pub_name, dtype, grade, url, pub, basis, "확인일 현재 페이지", "curl", "url_only_copyright",
             "reference_only", SNAP_R, notes, snapshot=snap, snapshot_sha=sha)


def OFF(id_, title, pub_name, doc_type, url, pub, basis, ver, notes, ext="", rights=GOV_R, grade="S"):
    return S(id_, title, pub_name, doc_type, grade, url, pub, basis, ver, "curl", "stored", "approved", rights, notes, ext=ext)


NOW = "확인일 현재 게시물"
SOURCES = [
    S("SRC-M02-MD", "02. 캐릭터 (minju_02_캐릭터.md)", "팀 내부(작성자 minju)", "user_authored", "U", "",
      "2026-10-29", "문서 '자료 기준일: 2026-10-29'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 해석·가설·미확정 메모의 원본으로만 사용"),
    OFF("SRC-M02-INCHEON-CB030201", "인천도시브랜드 — 브랜드 사용신청", "인천광역시(인천도시브랜드 누리집)", "official_web",
        "https://www.incheon.go.kr/citybrand/CB030201", "", "페이지에 게시일 없음", NOW, "1절 인천시 행 출처. 문의처는 브랜드홍보팀", rights=PUB_R),
    OFF("SRC-M02-GIMHAE-09509", "김해시 상징물 — 수익사업 사용승인신청", "김해시(정책기획과)", "official_web",
        "https://www.gimhae.go.kr/00954/01017/09509.web", "", "페이지에 게시일 없음", NOW, "1절 김해시 행 출처", rights=PUB_R),
    OFF("SRC-M02-SUWON-CHARACTER", "수원시 브랜드 — 수원이 캐릭터 이미지", "수원특례시", "official_web",
        "https://www.suwon.go.kr/sw-www/www05/www05-03/www05-03-06/www05-03-06-02.jsp", "", "페이지에 게시일 없음", NOW,
        "1절 수원시 행 출처. '상징물·공공브랜드 위원회 심의'는 이 페이지 글자에 없음", rights=PUB_R),
    OFF("SRC-M02-BUSAN-PRESS-1675014", "부산시 소통 캐릭터 \"부기\" 저작재산권 무료로 사용하세요!", "부산광역시(보도자료)", "press_release",
        "https://www.busan.go.kr/nbtnewsBU/1675014", "2025-04-01", "MD 표기 '부산시 보도자료 2025-04-01'(minju_00 패키지 기록과 같음)", NOW,
        "1절 부기(지역 무료) 출처. 2026-12-01 에는 이 주소 접속이 안 돼(curl 응답 없음) minju_00 패키지에 보관한 같은 페이지 파일을 재사용", rights=PUB_R),
    OFF("SRC-M02-BUSAN-NEWS-71506", "소통 캐릭터 '부기' 누구든지 활용하세요", "부산광역시 시보 '부산이라좋다' 제202507호", "official_web",
        "https://www.busan.go.kr/news/totalnews01/view?dataNo=71506", "2025-07-03", "페이지 '작성일자 2025-07-03'", NOW,
        "1절 부기(전국 확대) 출처. '2025.6부터'라는 시점은 기사에 없음", rights=PUB_R),
    OFF("SRC-M02-BUSAN-NOTICE-1495635", "부산시 소통 캐릭터 '부기' 저작재산권 이용 안내(공지사항)", "부산광역시 대변인 뉴미디어담당관", "official_web",
        "https://www.busan.go.kr/depart/culture0101/1495635", "2021-07-05", "페이지 '작성일 2021-07-05'", NOW,
        "1절 부기 이용 범위·6절 검토기간 출처. 2021년 공지라 2025년 전국 개방 뒤의 현행 조건과 다를 수 있음. 이용기간은 '이용 인정일로부터 1년 간'", rights=PUB_R),
    S("SRC-M02-BUSAN-NEWS-72094", "‘재미있는 도시 부산’ 인기몰이(시보 기사)", "부산광역시 시보 '부산이라좋다'", "official_web", "S",
      "https://www.busan.go.kr/news/totalnews01/view?dataNo=72094", "", "확인하지 않음(청크 없음)", NOW, "curl", "url_only_copyright", "reference_only", PUB_R,
      "MD 가 '부기 굿즈, 온라인으로 만나요'로 적은 링크. 2026-12-01 에 받은 페이지는 다른 기사이고 본문에 '부기'·'굿즈' 글자가 없음. 청크 없음", snapshot="m07.html",
      snapshot_sha="fd5e3fc5f70f44cc0bdb0eb1691d7eeacd3792530c13f574f6b5db30bace38b5"),
    OFF("SRC-M02-DAEGU-DODALSSU", "대구광역시 — 도달쑤(수달) 캐릭터", "대구광역시 도시디자인과", "official_web",
        "https://www.daegu.go.kr/index.do?menu_id=00936490", "2024-08-07", "페이지 '최근수정일 2024.08.07'", NOW,
        "2절 도달쑤 출처. 페이지 글자에는 담당부서(도시디자인과)와 전화번호, 파일 내려받기만 있고 캐릭터 설명은 이미지로 보임. 공공누리 유형 표시 없음. 인용할 문장이 없어 청크 없음", rights=PUB_R),
    OFF("SRC-M02-DAEGU-PUBLICWORKS", "대구광역시 — 공공저작물 이용안내", "대구광역시 문화콘텐츠과", "official_web",
        "https://www.daegu.go.kr/index.do?menu_id=00050251&servletPath=%2Findex.do", "2026-07-02", "페이지 '최근수정일 2026.07.02'", NOW,
        "2절 공공저작물 이용 문의처 출처(담당부서 문화콘텐츠과). 연락처만 확인하는 용도라 청크 없음", rights=PUB_R),
    OFF("SRC-M02-DGP-250129", "귀여운 도달쑤 추석인사 이모티콘, 무료로 나눠드려요~!", "대구광역시 홍보브랜드담당관(대구시 뉴스룸)", "press_release",
        "https://info.daegu.go.kr/newshome/mtnmain.php?aid=250129&mkey=scatelist&mkey2=1&mtnkey=articleview", "2021-09-08", "페이지 '보도자료 2021-09-08'", NOW,
        "2절 도달쑤 이모티콘 출처. 2021년 추석 이모티콘 배포 보도자료. 도달쑤 이름 풀이가 본문에 있음", rights=PUB_R),
    OFF("SRC-M02-SUSEONG-NEWS-17838", "지역 캐릭터를 산업으로 만들다! 수성구 대표 캐릭터 ‘뚜비’ 굿즈 출시 18개월, 매출 2억 돌파!", "대구광역시 수성구(행복수성뉴스)", "official_web",
        "https://www.suseong.kr/news/index.do?menu_id=00031526&menu_link=/front/news/selectIcmsArticle.do?article_id%3DARTICLE_00017838", "2025-12-03", "페이지 '행복수성뉴스 2025-12-03 08:58'", NOW,
        "2절 뚜비 출처(minju_00 패키지와 같은 기사)", rights=PUB_R),
    OFF("SRC-M02-SUSEONG-NEWS-16033", "수성구 캐릭터 뚜비에 벤치마킹 문의 잇따라!", "대구광역시 수성구(행복수성뉴스)", "official_web",
        "https://www.suseong.kr/news/index.do?menu_id=00031522&menu_link=%2Ffront%2Fnews%2FselectIcmsArticle.do%3Farticle_id%3DARTICLE_00016033", "2024-09-19", "페이지 '행복수성뉴스 2024-09-19 11:02'", NOW,
        "2절 '라이선싱 뚜비' 출처. 무료 개방의 신청 절차·조건은 기사에 없음", rights=PUB_R),
    OFF("SRC-M02-SUSEONG-COUNCIL-A007991", "제269회 임시회 2025년도 주요업무계획 보고 제안설명(정책추진단)", "대구광역시 수성구의회", "official_attachment",
        "https://suseongcouncil.suseong.kr/mnts/Files/FileAppendix/a9/A007991.pdf", "2025-03-13", "문서 머리 '2025. 3. 13.(목) 10:00 행정기획위원회'", "확인일 현재 파일",
        "2절 뚜비 2025 업무계획 출처", ext=".pdf", rights=PUB_R),
    OFF("SRC-M02-DALSEONG-SYMBOL", "달성군 상징물", "대구광역시 달성군", "official_web",
        "https://www.dalseong.daegu.kr/index.do?menu_id=00000258", "", "페이지에 게시일 없음", NOW, "2절 비슬이 출처", rights=PUB_R),
    OFF("SRC-M02-KUMAMOTO-GUIDE-315539", "くまモンイラスト・くまもとサプライズロゴ利用の手引", "熊本県(구마모토현)", "official_attachment",
        "https://www.pref.kumamoto.jp/uploaded/attachment/315539.pdf", "2026-06-08", "문서 표지 '改定：令和８年（2026年）６月８日'", "2014년 8월 1일 제정, 2026년 6월 8일 개정판",
        "3절 구마몬 이용 안내 출처. 일본어 원문. 해외 이용은 (주)ADK 이모션즈에 신청하고 일정한 이용료가 필요하다고 적혀 있음. 국내(일본) 이용료 유무 문구는 이번에 찾지 못함", ext=".pdf",
        rights="구마모토현 공개 문서 — 원문 보관은 대조 근거용"),
    OFF("SRC-M02-KOCCA-BRAZIL-2025-06", "브라질 콘텐츠산업 동향 2025년 6호 — 브라질 캐릭터 라이선싱 산업 동향(미리보기)", "한국콘텐츠진흥원 브라질비즈니스센터", "official_attachment",
        "https://welcon.kocca.kr/cmm/fms/crawling/%EB%B8%8C%EB%9D%BC%EC%A7%88%20%EC%BD%98%ED%85%90%EC%B8%A0%EC%82%B0%EC%97%85%20%EB%8F%99%ED%96%A5%2025-6%ED%98%B8_%EB%B8%8C%EB%9D%BC%EC%A7%88%20%EC%BA%90%EB%A6%AD%ED%84%B0%20%EB%9D%BC%EC%9D%B4%EC%84%A0%EC%8B%B1%20%EC%82%B0%EC%97%85%20%EB%8F%99%ED%96%A5_%EB%AF%B8%EB%A6%AC%EB%B3%B4%EA%B8%B0?atchFileId=FILE_c99e1e58-bd2a-4ad9-a354-280dc0590d65&fileSn=1",
        "2025-09-10", "문서 표지 '배포 | 2025.09.10.'", "2025년 6호", "4절 브라질 로열티 출처. 브라질 시장 기준 수치이며 국내 수치가 아님", ext=".pdf"),
    S("SRC-M02-KOCCA-LIB-7130047", "(2024)캐릭터 산업백서 — 콘텐츠도서관 서지 페이지", "한국콘텐츠진흥원 콘텐츠도서관", "official_web", "S",
      "https://library.kocca.kr/detailview.do?action=detailView&searchSubId=0&pageIndex=1&menuPath=recommendSearch&MASTER_ID=7130047", "", "확인하지 않음(청크 없음)", NOW, "curl",
      "url_only_copyright", "reference_only", GOV_R, "4절 캐릭터 산업백서 출처. 서지 페이지라 백서가 있다는 것만 확인됨(본문 미확보). 서지 정보만 있어 청크 없음",
      snapshot="m23.html", snapshot_sha="a12c74d38e1b1a39cc0cce25a8b70dc9205432201fc2eeae66e3530bd370ed61"),
    NEWS("SRC-M02-NEWS-SEOUL-20220530", "용인시 캐릭터 ‘조아용‘ 일반에 개방… 상업적 이용·변경은 금지", "서울신문", "https://m.go.seoul.co.kr/news/2022/05/30/20220530500110",
         "2022-05-30", "'입력 2022-05-30'", "m08.html", "9a224943edf1fe3886395fff1ce88d02b0928856cdbd3843f57d5f9b7d7fe162", "1절 조아용 출처"),
    NEWS("SRC-M02-NEWS-DAILIAN-20231107", "\"'조아용' 마음대로 쓰면 안돼용\"…용인시, 저작권 침해시 법적 대응", "데일리안", "https://www.dailian.co.kr/news/view/1292123/",
         "2023-11-07", "'입력 2023.11.07'", "m09.html", "352000ef19f5b12b2954971789b66aa32de7581420dacc6974fc44dd341edbba", "1절 조아용 출처(MD 에 날짜 없음)"),
    NEWS("SRC-M02-NEWS-IM-20260305", "[커버스토리] 캐릭터 전성시대, 지자체 캐릭터의 미래는?", "매일신문", "https://www.imaeil.com/page/view/2026020918233661616",
         "2026-03-05", "'입력 2026-03-05'(URL 숫자는 20260209)", "m18.html", "91e1b26a3c76e59155ef587f30d784bb1e8afe1d61a6a0e0959a3c3ce607796e", "2절 패션이·도달쑤·뚜비 해외 출처"),
    NEWS("SRC-M02-NEWS-TOYOKEIZAI-20130326", "293.6億円――「くまモン」利用商品の売上高《気になる数字》", "東洋経済オンライン(도요케이자이 온라인)", "https://toyokeizai.net/articles/-/13342?display=b",
         "2013-03-26", "'公開日時：2013/03/26 06:00'", "m20.html", "d5354cb0d7043bba734d04475fc05264e7c92d2deb5b2bc7e6478be10002bf5b", "3절 구마몬 이용료·매출 출처. MD 는 '2012년 보도'라 했으나 공개일은 2013-03-26(2012년 매출을 다룸). 일본어 기사"),
    NEWS("SRC-M02-NEWS-KYODOPR-20140603", "「くまモン」商品海外販売、届出受付開始(熊本県 프레스 릴리스)", "共同通信PRワイヤー(교도통신 PR와이어)", "https://kyodonewsprwire.jp/release/201406031082",
         "2014-06-03", "릴리스 번호 201406031082(2014-06-03)", "m21.html", "a0f482dda48d25efc9fc0321ea7fd288e23d2247cf0d8db94ebafa145b961d3e", "3절 구마몬 해외 판매 출처. 구마모토현 보도자료를 배포 서비스가 실은 것. 일본어"),
    NEWS("SRC-M02-NEWS-SEOUL-20181118", "[특파원 생생리포트] ‘제2 구마몬’ 집착이 부른 日 지자체 캐릭터 부정 투표", "서울신문", "https://www.seoul.co.kr/news/2018/11/19/20181119018005",
         "2018-11-18", "'입력 2018-11-18'(URL·지면은 11-19)", "m22.html", "c1ade63dd5d0688ab82841d251eb6d1008006ff2a0dfa6de84219be6e09b89c2", "3절 구마몬 부작용 출처"),
    NEWS("SRC-M02-NEWS-ASIAE-20260710", "잔망루피부터 가나디까지…코엑스서 만난다", "아시아경제", "https://view.asiae.co.kr/article/2026071008503879947",
         "2026-07-10", "'입력 2026.07.10'", "m25.html", "a2b70ffecb524a2d3cdadfdd194954ce52b5f636a7b0976286add81dc432a6b2", "4절 'IP 라이선싱 빌드업' 출처로 적힌 기사. 캐릭터 라이선싱 페어 개최 기사이고 'MOU'·'이마트24'·'롯데GRS' 글자가 없음"),
    SNAP("SRC-M02-WEB-RETAILBOSS-POKEMON", "RETAILBOSS — Pokémon 태그 목록(Olive Young Sanrio 협업 기사 요약 포함)", "RETAILBOSS", "https://retailboss.co/tag/pokemon/",
         "", "목록 페이지라 게시일 없음", "m26.html", "e104a3614180fa80b515b4bec9aa6e865113eb78726d0b532ea55c4aea7a7793", "4절 ③ 비공식 출처. 태그 목록 페이지에 기사 제목과 요약 한 문장만 있음(기사 본문 아님)"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


INC, GIM, SUW = "SRC-M02-INCHEON-CB030201", "SRC-M02-GIMHAE-09509", "SRC-M02-SUWON-CHARACTER"
BP, BN, BG = "SRC-M02-BUSAN-PRESS-1675014", "SRC-M02-BUSAN-NEWS-71506", "SRC-M02-BUSAN-NOTICE-1495635"
DGP, SN, SL, SC, DS = "SRC-M02-DGP-250129", "SRC-M02-SUSEONG-NEWS-17838", "SRC-M02-SUSEONG-NEWS-16033", "SRC-M02-SUSEONG-COUNCIL-A007991", "SRC-M02-DALSEONG-SYMBOL"
KU, BR = "SRC-M02-KUMAMOTO-GUIDE-315539", "SRC-M02-KOCCA-BRAZIL-2025-06"
N = lambda s: "SRC-M02-NEWS-" + s  # noqa: E731
BUGI = "부산시 소통 캐릭터 '부기' 저작재산권 이용 사업체"

# --- 다른 지자체의 상징물·캐릭터 사용 절차(공식, 보관) ---------------------------------------
ch("CHK-M02-INC-001", INC, "사용신청 절차", "사용기간·사용료", "list", "condition", "상징물 사용기간 1년 이내, 사용료 무료(영리 목적은 상호 협의에 따라 별도 정함)",
   "사용기간 : 1년 이내 ※ 추가 이용 시 재신청 사용료 : 무료 ※ 단, 영리 목적은 상호 협의에 따라 별도 정함", "인천시 상징물(캐릭터 포함) 사용신청의 기간과 사용료. 인천시의 절차이며 대구 캐릭터의 절차가 아님", "인천",
   applies="인천시 상징물 사용 신청자", loc="사용신청 절차 — 사용기간·사용료", rel=("CHK-M02-INC-002", "CHK-M02-INC-003"))
ch("CHK-M02-INC-002", INC, "사용신청 절차", "구비서류", "list", "procedure", "영리 목적 구비서류: 사업자등록증, 상표등록증(상표에 활용 시), 국세·지방세 완납증명서, 도시브랜드위원회 검토 후 승인",
   "- 영 리 : ①사업자등록증 ②상표등록증(상표에 활용 시) ③국세·지방세 완납증명서 ※ 단, 영리 목적은 도시브랜드위원회 검토 후 승인", "인천시 상징물을 영리 목적으로 쓸 때 내는 서류와 승인 절차", "인천",
   applies="인천시 상징물 영리 사용 신청자", loc="사용신청 절차 — 구비서류(영리)", rel=("CHK-M02-INC-001",))
ch("CHK-M02-INC-003", INC, "사용 서약사항", "사용 실적", "sentence", "rule", "사용기간(1년 이내) 종료 1개월 전까지 사용 실적 제출, 미제출시 이후 1년간 사용 승인 제한",
   "사용기간(1년 이내) 종료 1개월 전까지 사용 실적을 제출하셔야 합니다. 사용 실적 미제출시 이후 1년간 상징물 사용 승인이 제한될 수 있습니다.", "인천시 상징물 사용 실적 제출 기한과 미제출 시 불이익", "인천", applies="인천시 상징물 사용 승인을 받은 자", loc="사용 서약사항", rel=("CHK-M02-INC-001",))
ch("CHK-M02-GIM-001", GIM, "수익사업 사용승인신청", "제출서류", "table", "procedure", "수익사업 신청 시 제출서류: 상징물 사용승인 신청서, 사용계획서(제품 시안 포함), 사업자등록증, 국세·지방세 납세 증명서",
   "신청 시 상징물 사용승인 신청서 상징물 사용계획서(제품 시안 포함) 사업자등록증 (개인) 주민등록등본 (법인) 법인등기부등본 국세·지방세 납세 증명서", "김해시 상징물(캐릭터 포함)을 수익사업에 쓰려고 신청할 때 내는 서류. 김해시의 절차", "경남",
   applies="김해시 상징물 수익사업 사용 신청자", loc="제출서류 표 — 신청 시", rel=("CHK-M02-GIM-002",))
ch("CHK-M02-GIM-002", GIM, "수익사업 사용승인신청", "제출서류", "table", "rule", "종료 시 상징물 사용실적 보고서 제출, 미제출 시 이후 1 년간 사용승인 제한",
   "종료 시 상징물 사용실적 보고서(~사용기간 종료 전까지 제출) - 상징물 활용 내역을 포함한 구체적인 사용 성과 보고 - 사용실적 미제출 시 이후 1 년간 상징물 사용승인 제한", "김해시 상징물 수익사업 사용이 끝날 때의 실적 보고 의무", "경남", applies="김해시 상징물 수익사업 사용자", loc="제출서류 표 — 종료 시", rel=("CHK-M02-GIM-001",))
ch("CHK-M02-SUW-001", SUW, "캐릭터 이미지", "이용 안내", "paragraph", "rule", "‘수원이’ 디자인 자료는 비영리 목적으로 자유롭게 사용, 상품화해 영리용으로 쓰려면 담당 부서와 사전협의(상표법 저촉 가능)",
   "수원시의 상징 캐릭터 ‘수원이’의 디자인 자료들은 개인이나 단체가 비영리를 목적으로 자유롭게 다운받아 사용할 수 있습니다. 단, 수원시의 이미지 관리를 위해 캐릭터(Character) 사용 규정에 맞게 사용할 것을 권장합니다. 캐릭터를 상품화하여 사전 검토없이 영리용으로 사용할 경우, 상표법에 저촉될 수 있으며 올바른 사용과 관리를 위해 담당 부서와 사전협의를 해주시기 바랍니다.", "수원시 캐릭터 '수원이'의 비영리·영리 이용 안내. 위원회 심의에 관한 문구는 이 페이지에 없음", "경기",
   applies="수원시 캐릭터 '수원이' 이용자", loc="캐릭터 이미지 안내문")

# --- 부산 '부기'(공식, 보관) -----------------------------------------------------------------
ch("CHK-M02-BP-001", BP, "보도자료", "부제목", "list", "procedure", "'부기 저작재산권 개방 사업': 지역 중소기업 및 소상공인 대상, 4.1.~4.30. 무료 이용 접수, 이용 기간은 3년",
   "◈ 시, 2021년부터 지역 중소기업 및 소상공인을 대상으로 '부기 저작재산권 개방 사업' 추진 ◈ 4.1.~4.30. 시 누리집을 통해 무료 이용 접수 중… 결격사유 등을 검토해 신청자에게 개별 회신할 예정 ◈ 이용 기간은 3년… 기간 연장을 희망할 시, 기간 종료 전 추가로 신청하면 돼", "부산시가 2025년 4월에 낸 보도자료의 요약(부제목). 부산 소재 중소기업·소상공인에게 부기 캐릭터 저작재산권을 무료로 개방", "부산",
   applies="부산 지역 중소기업 및 소상공인", period="2025-04", loc="보도자료 부제목", rel=("CHK-M02-BN-002",))
ch("CHK-M02-BN-001", BN, "기사 본문", "전국 확대", "sentence", "fact", "부기 캐릭터의 저작재산권을 전국의 모든 사업체로 확대·개방",
   "부산지역 중소기업과 소상공인만 사용할 수 있던 부기 캐릭터의 저작재산권을 전국의 모든 사업체로 확대·개방했다.", "부산시가 부기 저작재산권 개방 대상을 부산 지역 중소기업·소상공인에서 전국 사업체로 넓힘(시보 2025년 7월호)", "부산",
   applies="전국 사업체", period="2025-07", loc="기사 본문 둘째 문단", rel=("CHK-M02-BN-002",))
ch("CHK-M02-BN-002", BN, "기사 본문", "신청·수수료", "paragraph", "condition", "부기 이용 신청은 위츠숍, 이용 수수료는 판매금액의 3%(부산지역 기업 2%), 부산지역 중소기업·소상공인은 무료, 이용 기간은 3년",
   "저작권 이용을 희망하는 사업체는 위츠숍(www.witzshop.com)을 통해 신청하면 된다. 이용 수수료는 판매금액의 3%이며 부산지역 기업은 2%로 할인 적용된다. 부산지역 중소기업이나 소상공인은 무료로 활용할 수 있다. 무료 이용 신청은 오는 11월부터 한 달간 진행된다. 이용 기간은 3년이며, 기간 연장을 원하면 기간 종료 전 추가로 신청하면 된다.", "부기 캐릭터 저작권 이용의 신청처·수수료·무료 대상·이용 기간(2025년 7월 시보). 부산시의 조건이며 대구 캐릭터의 조건이 아님", "부산",
   applies=BUGI, period="2025-07", loc="기사 본문", rel=("CHK-M02-BN-001", "CHK-M02-BN-003", "CHK-M02-BG-002"))
ch("CHK-M02-BN-003", BN, "기사 본문", "제외 상품", "sentence", "exception", "주류나 담배 등 미성년자에게 판매할 수 없는 상품과 사회적 통념에 어긋나는 제품은 부기 활용 제외",
   "주류나 담배 등 미성년자에게 판매할 수 없는 상품과 사회적 통념에 어긋나는 제품 이외에는 최대한 활용할 수 있도록 할 계획이다.", "부기 캐릭터를 쓸 수 없는 상품 범위", "부산", applies=BUGI, period="2025-07", loc="기사 본문", rel=("CHK-M02-BN-002",))
ch("CHK-M02-BG-001", BG, "공지 본문", "신청 서류 및 검토 사항", "list", "procedure", "부기 이용 신청 검토기간 2주일 내, 필요서류: 신청서 및 동의서, 사업계획서, 사업자등록증, 납세증명서",
   "○ 검토기간 : 신청기간으로부터 2주일 내 ○ 진행순서 : 신청서 접수 ➜ 내부검토 ➜ 이용 약관 서명 및 이용 인정 공문발송\n○ 필요서류 - 신청서 및 동의서, 사업계획서 각 1부 - 중소기업 또는 소상공인 증빙자료, 사업자등록증, 납세증명서 각 1부", "부기 저작재산권 이용 신청의 검토 기간·진행 순서·필요 서류(2021년 7월 공지 기준)", "부산",
   applies="부산 소재 공기업, 중소기업, 소상공인", period="2021-07 공지", loc="공지 본문 — 신청 서류 및 검토 사항", rel=("CHK-M02-BG-002",))
ch("CHK-M02-BG-002", BG, "공지 본문", "이용 약관 주요 내용", "sentence", "condition", "부기 이용기간: 이용 인정일로부터 1년 간, 갱신 거절 통지가 없으면 3년마다 자동 갱신",
   "○ 이용기간 : 이용 인정일로부터 1년 간 - 이용기간 종료 30일 전까지 이 약관의 갱신 거절 및 기 신청 사항에 대한 상세 내용 변경 등을 서면으로 통지하지 않으면 이용 인정의 존속기간은 3년마다 자동으로 갱신됨", "2021년 7월 공지의 이용기간 조항. 2025년 보도자료·시보는 '이용 기간은 3년'이라고 적어 표현이 다름", "부산",
   applies="부산 소재 공기업, 중소기업, 소상공인", period="2021-07 공지", loc="공지 본문 — 이용 약관 주요 내용 요약", rel=("CHK-M02-BN-002", "CHK-M02-BG-003"))
ch("CHK-M02-BG-003", BG, "공지 본문", "이용 약관 주요 내용", "sentence", "rule", "부기 허락범위: 복제권, 배포권 및 2차적 저작물 작성권을 활용한 온‧오프라인 상품 개발 및 제작",
   "○ 허락범위 - 부산시 소통 캐릭터 ‘부기’의 저작재산권 중 복제권, 배포권 및 2차적 저작물 작성권을 활용한 온‧오프라인 상품 개발 및 제작", "부기 저작재산권 가운데 이용이 허락되는 권리 범위(2021년 7월 공지 기준)", "부산",
   applies="부산 소재 공기업, 중소기업, 소상공인", period="2021-07 공지", loc="공지 본문 — 허락범위", rel=("CHK-M02-BG-004",))
ch("CHK-M02-BG-004", BG, "공지 본문", "주요 유의사항", "list", "rule", "부기 원본 이미지 훼손 금지(수정은 부산시의 허가), 영상 또는 애니메이션은 별도의 허락",
   "① 업체는 부산시가 배포한 원본 이미지를 훼손하지 않아야 함 · 원본 이미지에 수정이 필요한 경우 부산시의 허가를 받아야 함 · 허가를 받지 않은 경우 법적 책임을 물을 수 있음 ② 부기를 활용한 영상 또는 애니메이션을 만들고자 할 때는 별도의 허락을 받아야 함", "부기 캐릭터 이용 시 유의사항: 원본 변형과 영상·애니메이션 제작은 따로 허가·허락이 필요(2021년 7월 공지 기준)", "부산",
   applies="부산 소재 공기업, 중소기업, 소상공인", period="2021-07 공지", loc="공지 본문 — 주요 유의사항 ①②", rel=("CHK-M02-BG-003",))

# --- 대구 지역 IP(공식, 보관) ----------------------------------------------------------------
ch("CHK-M02-DGP-001", DGP, "보도자료 본문", "도달쑤 설명", "footnote", "fact", "도달쑤: ‘도시 달구벌 수달’의 줄임말, 대구 도심 신천에 사는 수달을 캐릭터화한 대구시 캐릭터",
   "* 도달쑤 : ‘도시 달구벌 수달’의 줄임말로 친환경 도시 대구 도심의 맑고 깨끗한 신천에 사는 수달을 캐릭터화한 대구시 캐릭터", "대구시 캐릭터 도달쑤의 이름 뜻과 모티브(대구시 보도자료의 각주)", "대구", applies="대구시 캐릭터 도달쑤", period="2021-09", loc="보도자료 본문 각주(*)", rel=("CHK-M02-DGP-002",))
ch("CHK-M02-DGP-002", DGP, "보도자료 본문", "이모티콘 배포", "sentence", "fact", "도달쑤 추석인사 이모티콘: 9월 10일(금) 오후 2시부터 카카오톡을 통해 선착순 45,000명에게 무료 배포",
   "도달쑤*의 추석인사 이모티콘을 제작해 9월 10일(금) 오후 2시부터 카카오톡을 통해 선착순 45,000명에게 무료로 배포한다.", "대구시가 2021년 추석에 도달쑤 이모티콘을 카카오톡으로 무료 배포(주어 '대구시는')", "대구", applies="대구시 캐릭터 도달쑤", period="2021-09", loc="보도자료 본문 첫 문단", rel=("CHK-M02-DGP-003",))
ch("CHK-M02-DGP-003", DGP, "보도자료 본문", "이모티콘 배포", "sentence", "fact", "시 홈페이지에서도 이모티콘 파일을 받아 사용할 수 있다",
   "또한 시 홈페이지에서도 이모티콘 파일을 받아 다양하게 사용할 수 있다.", "도달쑤 이모티콘 파일을 대구시 홈페이지에서도 받을 수 있음(2021년 9월 보도자료)", "대구", applies="대구시 캐릭터 도달쑤", period="2021-09", loc="보도자료 본문", rel=("CHK-M02-DGP-002",))
ch("CHK-M02-SN-001", SN, "기사 본문", "매출", "sentence", "figure", "수성구 대표 캐릭터 ‘뚜비’ 출시 18개월 만에 굿즈 매출 2억 1,800만 원",
   "대구 수성구 대표 캐릭터 ‘뚜비’가 출시 18개월 만에 굿즈 매출 2억 1,800만 원을 돌파하며 지역 캐릭터 시장에서 이례적 성과를 거두고 있다.", "수성구 캐릭터 뚜비의 굿즈 매출(수성구 발표, 2025년 12월)", "대구", applies="대구 수성구 캐릭터 뚜비", period="2024~2025", loc="기사 본문 첫 문단", rel=("CHK-M02-SN-002",))
ch("CHK-M02-SN-002", SN, "기사 본문", "굿즈 구성", "sentence", "figure", "뚜비 굿즈 50종, 이 중 52%는 국내 생산",
   "현재까지 출시된 굿즈는 50종에 이르며, 이 중 52%는 국내 생산 기반으로 제작됐다.", "수성구 캐릭터 뚜비 굿즈의 종류 수와 국내 생산 비율(주어는 앞 문장의 뚜비 굿즈)", "대구", applies="대구 수성구 캐릭터 뚜비", period="2025-12", loc="기사 본문", rel=("CHK-M02-SN-001",))
ch("CHK-M02-SN-003", SN, "기사 본문", "향후 계획", "sentence", "fact", "수성구: 뚜비 웹툰·숏폼 영상, 교육·관광 프로그램 확대, 해외 캐릭터 엑스포 진출 추진",
   "향후 수성구는 뚜비 웹툰·숏폼 영상 등 디지털 콘텐츠 강화를 비롯해 교육·관광 프로그램 확대, 해외 캐릭터 엑스포 진출 등을 추진하며 ‘뚜비’를 글로벌 확장형 지역 IP로 육성할 계획이다.", "수성구가 밝힌 뚜비 IP 확장 계획", "대구", applies="대구 수성구 캐릭터 뚜비", period="2025-12", loc="기사 본문", rel=("CHK-M02-SN-001",))
ch("CHK-M02-SL-001", SL, "기사 본문", "뚜비 사업 목록", "list", "fact", "‘라이선싱 뚜비’: 지역민 대상 캐릭터 사용료 무료 개방 중",
   "▲지역민 대상 캐릭터 사용료 무료 개방 중인 ‘라이선싱 뚜비’", "수성구가 캐릭터 뚜비의 사용료를 지역민에게 무료로 개방하는 사업(2024년 9월 기사의 사업 목록 한 항목). 신청 절차·조건은 기사에 없음", "대구",
   applies="대구 수성구 캐릭터 뚜비", period="2024-09", loc="기사 본문 — 뚜비 사업 나열", rel=("CHK-M02-SC-001",))
ch("CHK-M02-SC-001", SC, "정책추진단 제안설명", "9쪽 도시브랜드 캐릭터 뚜비 마케팅", "paragraph", "fact", "뚜비 마케팅 성과 보고: 지역민 대상 라이선싱 개방, 서울 캐릭터 라이선싱페어 참가, 린쿠 엑스포 참가, 인스타 팔로워 1만명",
   "○ 9쪽, 「도시브랜드 캐릭터 뚜비 마케팅」 입니다. ○ 차별화된 프로모션 기획, 찾아가는 공연, 지역민 대상 라이선싱 개방, 서울 캐릭터 라이선싱페어 참가, 일본 이즈미사노시 캐릭터 린쿠 엑스포 참가, 뚜비 인스타 팔로워 1만명 조기 달성 등 캐릭터 인지도 확장의 성공적 운영에 이어", "수성구 정책추진단이 구의회에 보고한 뚜비 마케팅 실적(2025년도 주요업무계획 제안설명)", "대구",
   applies="대구 수성구 캐릭터 뚜비", period="2025-03", loc="제안설명 — 9쪽 「도시브랜드 캐릭터 뚜비 마케팅」", rel=("CHK-M02-SL-001",))
ch("CHK-M02-DS-001", DS, "상징물", "캐릭터", "paragraph", "fact", "캐릭터/비슬이: 참꽃의 이미지와 비슬산의 청정함을 형상화, 달성군을 상징",
   "캐릭터/비슬이(Character/Biseuli) 참꽃의 친근하고 부드러운 이미지와 비슬산의 청정함을 형상화하여 자연친화적이고 미래지향적인 참꽃제의 고장 달성군을 상징", "대구 달성군 캐릭터 비슬이의 의미. 같은 페이지에서 AI·png 파일을 내려받을 수 있음", "대구", applies="대구 달성군 캐릭터 비슬이", loc="상징물 — 캐릭터/비슬이")

# --- 구마몬·브라질(공식, 보관) ---------------------------------------------------------------
ch("CHK-M02-KU-001", KU, "利用の手引", "표지 안내", "sentence", "rule", "「利用の手引」は随時改正 — 申請前に必ず最新版を利用",
   "※ 「利用の手引」は随時改正されます。申請前に必ず最新版をご利用ください。", "구마모토현 '구마몬 이용 안내': 안내서는 수시로 개정되므로 신청 전에 반드시 최신판을 쓰라는 문구(2026년 6월 8일 개정판)", "해외",
   applies="구마몬 일러스트 이용 신청자", period="2026-06 개정판", loc="표지 다음 쪽 안내문", rel=("CHK-M02-KU-002",))
ch("CHK-M02-KU-002", KU, "利用の手引", "해외 판매", "paragraph", "condition", "海外におけるくまモンイラスト利用: 株式会社 ADK エモーションズに申請、一定の利用料が必要",
   "海外におけるくまモンイラストを利用する場合は、株式会社 ADK エモーションズに申請 して利用許可を受けていただく必要があります。利用の際は一定の利用料が必要です。", "구마몬 일러스트를 해외에서 쓰려면 (주)ADK 이모션즈에 신청해 허가를 받아야 하고 일정한 이용료가 필요함(2026년 6월 개정판). 일본 국내 이용료에 관한 문구는 아님", "해외",
   applies="구마몬 일러스트 해외 이용자", period="2026-06 개정판", loc="해외 판매 상품의 이용허가 신청 안내", rel=("CHK-M02-KU-001",))
ch("CHK-M02-BR-001", BR, "V. 라이선싱 모델 및 수익화 전략", "5.2. 로열티 및 수익 분배 구조", "list", "figure", "로열티 비율 보통 2%에서 최대 30%, 식품 및 음료 3% ~ 6%, 의류 7% ~ 14%, 위생 및 미용 제품 5% ~ 8%, 장난감 8% ~ 12%",
   "로열티 비율은 보통 2%에서 최대 30%까지 다양하게 책정되며, 각 카테고리별 예상 지급 비율은 다음과 같음 : ‥ 식품 및 음료: 3% ~ 6% ‥ 의류: 7% ~ 14% ‥ 위생 및 미용 제품: 5% ~ 8% ‥ 장난감: 8% ~ 12%", "한국콘텐츠진흥원 브라질비즈니스센터가 정리한 브라질 캐릭터 라이선싱 시장의 품목별 로열티 비율. 브라질 기준이며 국내 수치가 아님", "해외",
   applies="브라질 캐릭터 라이선싱 시장", period="2025-09", loc="5.2. 로열티 및 수익 분배 구조")

# --- 기사·비공식(참고, 미보관) ---------------------------------------------------------------
nch("CHK-M02-SJ-001", N("SEOUL-20220530"), "공공누리", "rule", "기사: 조아용 캐릭터 공공누리 ‘4유형’ — 출처 표시, 변경이나 가공·상업적 이용은 안 됨",
    "조아용 캐릭터는 공공누리 4가지 유형 가운데 ‘4유형’으로 지정됨에 따라 사용 시 출처를 표시해야 하고, 변경이나 가공, 상업적 이용은 안된다.", "용인시 캐릭터 조아용의 공개 조건(2022년 5월 기사)", "경기", period="2022-05", rel=("CHK-M02-DJ-001",))
nch("CHK-M02-DJ-001", N("DAILIAN-20231107"), "사용 절차", "procedure", "기사: 조아용 이미지를 변형하거나 상업적인 목적으로 사용하려면 시와 사전 협의·사용승인",
    "개방된 조아용 이미지를 변형하거나 상업적인 목적으로 사용하려면 시와 사전 협의를 하고 사용승인 절차를 거쳐야 한다.", "용인시 캐릭터 조아용의 변형·상업 이용 절차(2023년 11월 기사). 상표 등록·무단 사용 시 법적 대응도 같은 기사에 있음", "경기", period="2023-11", rel=("CHK-M02-SJ-001",))
nch("CHK-M02-IM-001", N("IM-20260305"), "패션이", "fact", "기사: 2000년 지정된 '패션이' — 의미 퇴색, 2018년 캐릭터 교체 움직임은 실현되지 않음",
    "2000년 지정된 '패션이'이다. 섬유패션도시 대구를 상징하는 캐릭터인데, 25년이 흐른 지금 대구 섬유패션의 위상은 예전 같지 않기에 고개를 갸우뚱하게 만든다. 의미가 퇴색됐고 시민들도 잘 모른다. 그래서 2018년 캐릭터 교체 움직임도 나왔지만 실현되지 않았다.", "대구시 캐릭터 패션이(섬유패션도시 상징)의 현재 상황", "대구", period="2000~2026", rel=("CHK-M02-IM-002",))
nch("CHK-M02-IM-002", N("IM-20260305"), "도달쑤", "fact", "기사: 대구시는 신천 수달로 2020년 도달쑤(도시 달구벌 수달) 캐릭터를 제작, 사실상 대구시 캐릭터로 활용",
    "대신 대구시는 대구 도심 하천 신천에서 발견되는 멸종위기종 동물 수달로 2020년 도달쑤(도시 달구벌 수달) 캐릭터를 제작, 사실상 대구시 캐릭터로 활용하고 있다.", "도달쑤의 제작 연도와 위상. 2026년 대구세계마스터즈육상경기대회 굿즈로도 출시됐다는 내용이 같은 기사에 있음", "대구", period="2020~2026", rel=("CHK-M02-DGP-001",))
nch("CHK-M02-IM-003", N("IM-20260305"), "뚜비 해외", "fact", "기사: 수성구는 홍콩 글로벌 마케팅 라이선싱 전문기업 OBG와 뚜비 IP 에이전트 계약 체결(1월 25일 발표)",
    "수성구는 홍콩 글로벌 마케팅 라이선싱 전문기업 OBG와 뚜비 IP 에이전트 계약을 체결했다고 지난 1월 25일 밝혔다.", "수성구 캐릭터 뚜비의 해외 진출 계약(2026년 1월)", "대구", period="2026-01", rel=("CHK-M02-SN-003",))
nch("CHK-M02-TY-001", N("TOYOKEIZAI-20130326"), "이용료", "condition", "기사: 「くまモン」を使用したい場合は熊本県に申請、許可されれば無料",
    "「くまモン」を使用したい場合は、熊本県に申請する。許可されれば、無料で使用できるとのことだ。", "구마몬을 쓰려면 구마모토현에 신청하고 허가되면 무료라는 2013년 3월 보도(전언 형태 'とのことだ'). 현행 조건인지 확인 안 됨", "해외", period="2013-03", rel=("CHK-M02-TY-002", "CHK-M02-KU-002"))
nch("CHK-M02-TY-002", N("TOYOKEIZAI-20130326"), "매출", "figure", "기사: 「くまモン」利用商品の売上高 2012年 293.6億円(熊本県発表、有効回答率55％)",
    "この「くまモン」を利用した商品の売上高が、2012年の1年間に293.6億円に達したと熊本県は発表した。11年が25.5億円だったことから、11倍以上に増えたことになる。これは、民間企業・団体2112業者を対象に行った調査を集計したものだが、有効回答率が55％だったことから、実際の売上高はこの数字をさらに上回るものとみられる。", "구마몬 이용 상품의 2012년 매출 293.6억 엔(구마모토현 발표, 민간 2112개 업체 조사, 유효 응답률 55%)", "해외", period="2012", rel=("CHK-M02-TY-001",))
nch("CHK-M02-KY-001", N("KYODOPR-20140603"), "해외 판매", "fact", "보도자료(배포 서비스): くまモンイラスト付き商品の海外販売を平成２６年６月から解禁",
    "熊本県産品の海外での販路拡大等を促進するため、現在、原則禁止しているくまモンイラスト付き商品の海外販売について、平成２６年６月から解禁することとしました。", "구마모토현이 원칙적으로 금지하던 구마몬 상품의 해외 판매를 2014년(平成26年) 6월부터 풀고 신고(届出)를 받기 시작", "해외", period="2014-06")
nch("CHK-M02-SS-001", N("SEOUL-20181118"), "부정 투표", "fact", "기사: 미에현 욧카이치시의 ‘고뉴도쿤’을 비롯해 많은 캐릭터들이 투표 조작에 연루",
    "인터넷 집계에서 1위를 한 미에현 욧카이치시의 ‘고뉴도쿤’을 비롯해 많은 캐릭터들이 투표 조작에 연루된 사실이 들통난 것이다.", "일본 지자체 캐릭터 그랑프리 2018의 투표 조작(‘제2의 구마몬’을 노린 경쟁의 부작용으로 보도)", "해외", period="2018-11")
nch("CHK-M02-AS-001", N("ASIAE-20260710"), "행사 구성", "fact", "기사: 캐릭터 라이선싱 페어에 '빌드업 기획관', '한류 IP관', '애니메이션 특별관' 운영",
    "연관산업의 협업 사례를 보여주는 '빌드업 기획관', 해외 진출 가능성이 있는 IP를 소개하는 '한류 IP관', 국내 애니메이션을 알리는 '애니메이션 특별관'도 함께 운영한다.", "MD 가 '콘진원 IP 라이선싱 빌드업' 출처로 적은 기사에서 '빌드업'이 나오는 유일한 문장. 이마트24·롯데GRS·MOU 는 기사에 없음", "전국", period="2026-07")
ch("CHK-M02-RB-001", "SRC-M02-WEB-RETAILBOSS-POKEMON", "태그 목록", "기사 요약", "sentence", "fact", "Olive Young Sanrio collaboration: Retailer-funded IP access helped smaller beauty brands",
   "Retailer-funded IP access helped smaller beauty brands join a shared character campaign, with localized designs extending the proposition into stores.", "올리브영 산리오 협업에서 유통사가 IP 이용 비용을 부담해 작은 브랜드가 참여했다는 기사 요약 한 문장(비공식, 기사 본문 아님)", "전국", loc="태그 목록의 기사 요약")

M = "SRC-M02-MD"


def mch(cid, sec, itype, title, text, ctx, region="대구", rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, region, applies="캐릭터 IP·라이선스 조사(minju)", loc=f"MD {sec}", rel=rel)


mch("CHK-M02-MD-001", "0. 핵심 요약", "fact", "국내 캐릭터 라이선스 로열티율 평균은 공식 자료에서 확인 안 됨",
    "- [확인·공식] 국내 캐릭터 라이선스 로열티율 평균은 공식 자료에서 **확인 안 됨** (콘진원 캐릭터산업백서 원문 확인 필요)", "작성자 메모(미확인)", region="전국", rel=("CHK-M02-BR-001",))
mch("CHK-M02-MD-002", "7. 미확정·추가 확인 사항", "fact", "도달쑤·뚜비의 영리 이용 절차, 기간, 사용료 → 각 담당 부서에 문의",
    "- 도달쑤·뚜비의 영리 이용 절차, 기간, 사용료 → 각 담당 부서에 문의", "작성자 미확정 목록")
mch("CHK-M02-MD-003", "1. 지자체 캐릭터 이용 허락 절차", "rule", "[해석] 축제 굿즈 판매는 '영리'에 해당 — 심의·승인 기간을 기획 일정에 넣어야 함",
    "- [해석] 축제 굿즈 판매는 '영리'에 해당하므로 심의·승인 기간을 기획 일정에 넣어야 함", "작성자 해석(시사점)")
mch("CHK-M02-MD-004", "5. 선택지 비교 (담당자 판단용)", "fact", "[가설] 1년차는 B안 콜라보, 2년차에 A안 자체 캐릭터 검토",
    "- [가설] 1년차는 B안 콜라보로 반응을 보고, 2년차에 A안 자체 캐릭터를 검토", "작성자 가설(검증 전)")
mch("CHK-M02-MD-005", "7. 미확정·추가 확인 사항", "fact", "구마몬 현행 이용료 → 구마모토현 2026.6 개정 안내 원문 확인 필요",
    "- 구마몬 현행 이용료 → 구마모토현 2026.6 개정 안내 원문", "작성자 미확정 목록", region="해외", rel=("CHK-M02-KU-002",))
mch("CHK-M02-MD-006", "7. 미확정·추가 확인 사항", "fact", "부산 부기 유료 개방 이후 이용 실적(업체 수·매출) — 미확정",
    "- 부산 부기 유료 개방 이후 이용 실적(업체 수·매출)", "작성자 미확정 목록", region="부산")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
D0, D1, D2, D3, D4, D5, D6, D7 = ("0. 핵심 요약", "1. 지자체 캐릭터 이용 허락 절차", "2. 대구 지역 IP 현황", "3. 해외 기준 사례: 구마몬", "4. 민간 IP 라이선스 구조",
                                  "5. 선택지 비교", "6. 저작권·라이선스 체크리스트", "7. 미확정·추가 확인 사항")
cl("CLM-M02-S0-01", D0, "요약1", "fact", "지자체 캐릭터는 비영리 무상 / 영리 승인·협의 2단 구조. 영리 사용 시 신청서, 사업계획(시안), 사업자등록증, 납세증명을 내고 사용 후 실적 보고 (인천·김해·수원)", "①", "인천·김해·수원 누리집",
   [(INC, "CHK-M02-INC-001", ORI, "match", ""), (INC, "CHK-M02-INC-002", ORI, "match", ""), (GIM, "CHK-M02-GIM-001", ORI, "match", ""), (GIM, "CHK-M02-GIM-002", ORI, "match", ""),
    (SUW, "CHK-M02-SUW-001", ORI, "faithful_summary", "수원 페이지에는 서류·실적 보고가 없고 사전협의 안내만 있음. 서류·실적 보고는 인천·김해 기준")])
cl("CLM-M02-S1-01", D1, "인천시", "condition", "인천시: 비영리 무료·1년 이내, 영리 별도 협의. 사업자등록증, 상표등록증(상표 활용 시), 국세·지방세 완납증명. 종료 1개월 전 실적 제출", "①", "인천시 도시브랜드",
   [(INC, "CHK-M02-INC-001", ORI, "match", "사용기간 1년 이내·사용료 무료는 비영리·영리 공통 문구"), (INC, "CHK-M02-INC-002", ORI, "match", "영리는 도시브랜드위원회 검토 후 승인"), (INC, "CHK-M02-INC-003", ORI, "match", "")])
cl("CLM-M02-S1-02", D1, "김해시", "condition", "김해시 영리: 상징물 사용승인 신청서 + 사용계획서(시안) + 사업자등록증·납세증명, 종료 시 실적 보고", "①", "김해시",
   [(GIM, "CHK-M02-GIM-001", ORI, "match", ""), (GIM, "CHK-M02-GIM-002", ORI, "match", "")])
cl("CLM-M02-S1-03", D1, "수원시", "condition", "수원시: 비영리 자유 다운로드, 영리는 사전 협의 필수. 사전 검토 없이 상품화하면 상표법 저촉 가능", "①", "수원시",
   [(SUW, "CHK-M02-SUW-001", ORI, "match", "")])
cl("CLM-M02-S1-04", D1, "수원시", "condition", "수원시 영리 이용은 사전 협의 → 상징물·공공브랜드 위원회 심의", "①", "수원시",
   [(SUW, "", ORI, "unverifiable", "MD 가 인용한 페이지 글자에 '공공브랜드'·'위원회 심의'(안내문 안)가 없음. 조례 등 다른 근거는 이번에 찾지 않음")])
cl("CLM-M02-S1-05", D1, "부기(지역 무료)", "condition", "부산시 '부기': 부산 소재 중소기업·소상공인 무료. 2025년 접수 4.1~4.30, 시 누리집 신청", "①", "부산시 보도자료 2025-04-01",
   [(BP, "CHK-M02-BP-001", ORI, "match", "")])
cl("CLM-M02-S1-06", D1, "부기(전국 확대)", "condition", "2025.6부터 전국 사업체 개방. 이용 수수료 판매금액의 3%, 부산 기업 2%. 위츠숍에서 신청. 부산 중소기업·소상공인은 계속 무료(11월 한 달 접수). 주류·담배 등 제외", "①", "부산시 뉴스 71506",
   [(BN, "CHK-M02-BN-001", ORI, "faithful_summary", "기사 작성일은 2025-07-03 이고 '6월부터'라는 시점은 기사에 없음"), (BN, "CHK-M02-BN-002", ORI, "match", ""), (BN, "CHK-M02-BN-003", ORI, "match", "")])
cl("CLM-M02-S1-07", D1, "부기 이용 범위", "rule", "부기: 복제·배포·2차적 저작물 작성권 허용, 원본 임의 수정 금지, 영상·애니메이션은 별도 허락. 이용 기간 3년", "①", "부산시 공지 1495635",
   [(BG, "CHK-M02-BG-003", ORI, "match", ""), (BG, "CHK-M02-BG-004", ORI, "match", "수정이 필요하면 부산시의 허가를 받도록 함"),
    (BG, "CHK-M02-BG-002", ORI, "mismatch", "MD 가 인용한 공지(2021-07-05)의 이용기간은 '이용 인정일로부터 1년 간'(3년마다 자동 갱신). '이용 기간은 3년'은 2025년 보도자료·시보의 표현"),
    (BN, "CHK-M02-BN-002", ALT, "match", "2025년 시보: 이용 기간은 3년")])
cl("CLM-M02-S1-08", D1, "부기 굿즈 온라인 판매", "fact", "부산시 뉴스 '부기 굿즈, 온라인으로 만나요': 시 차원의 굿즈 온라인 판매 안내(제목만 확인)", "①", "부산시 뉴스 72094",
   [("SRC-M02-BUSAN-NEWS-72094", "", ORI, "unverifiable", "2026-12-01 에 받은 dataNo=72094 페이지는 '‘재미있는 도시 부산’ 인기몰이' 기사이고 본문에 '부기'·'굿즈' 글자가 0건. 링크가 다른 기사를 가리킴")])
cl("CLM-M02-S1-09", D1, "조아용", "rule", "용인시 '조아용': 공공누리 4유형(출처 표시, 변경·상업 이용 금지). 상업 이용·변형은 사전 협의·승인. 저작권·상표 모두 등록, 무단 사용 시 법적 대응", "②", "서울신문 2022-05-30, 데일리안",
   [(N("SEOUL-20220530"), "CHK-M02-SJ-001", ORI, "match", ""), (N("DAILIAN-20231107"), "CHK-M02-DJ-001", ORI, "match", "데일리안 기사 입력일은 2023-11-07")])
cl("CLM-M02-S2-01", D2, "도달쑤", "fact", "도달쑤(대구시): '도시 달구벌 수달', 신천 수달 모티브. 담당 도시디자인과. 공공저작물 이용 문의는 문화콘텐츠과. 공공누리 유형은 페이지에 명시 안 됨", "①", "대구시 도달쑤 캐릭터, 공공저작물 이용안내",
   [(DGP, "CHK-M02-DGP-001", ALT, "match", "이름 뜻과 신천 수달 모티브는 대구시 보도자료(2021-09-08) 각주로 확인. MD 가 인용한 도달쑤 페이지(SRC-M02-DAEGU-DODALSSU)의 글자에는 담당부서 도시디자인과·전화번호만 있고 설명은 이미지로 보임, 공공누리 유형 표시 없음. 공공저작물 이용안내(SRC-M02-DAEGU-PUBLICWORKS)에서 담당부서 문화콘텐츠과·실무담당자 전화번호 확인. 두 페이지는 연락처만 있어 청크로 만들지 않고 원문만 보관")])
cl("CLM-M02-S2-02", D2, "도달쑤 이모티콘", "fact", "도달쑤 이모티콘 무료 배포: 시 홈페이지에서 이모티콘 파일 배포", "①", "대구시 뉴스룸 250129",
   [(DGP, "CHK-M02-DGP-003", ORI, "match", ""), (DGP, "CHK-M02-DGP-002", ORI, "match", "주된 배포는 카카오톡 선착순 45,000명(2021년 추석)")])
cl("CLM-M02-S2-03", D2, "뚜비", "figure", "뚜비(수성구): 출시 18개월 굿즈 매출 2억 1,800만 원, 50종, 국내 생산 52%. 굿즈·공예품·웹툰·숏폼·교육·관광 프로그램, 일본 린쿠 엑스포 팝업, 해외 캐릭터 엑스포 진출 추진", "①", "수성구 행복수성뉴스 2025-12-03",
   [(SN, "CHK-M02-SN-001", ORI, "match", ""), (SN, "CHK-M02-SN-002", ORI, "match", ""), (SN, "CHK-M02-SN-003", ORI, "match", "")])
cl("CLM-M02-S2-04", D2, "라이선싱 뚜비", "fact", "뚜비 '라이선싱 뚜비': 지역민 대상 캐릭터 사용료 무료 개방", "①", "수성구 특집뉴스",
   [(SL, "CHK-M02-SL-001", ORI, "match", "기사 게시일은 2024-09-19. 신청 절차·조건은 기사에 없음")])
cl("CLM-M02-S2-05", D2, "뚜비 2025 업무계획", "fact", "수성구의회 2025 주요업무계획: 지역민 대상 라이선싱 개방, 서울 캐릭터 라이선싱페어 참가를 성과로 보고", "①", "수성구의회 PDF",
   [(SC, "CHK-M02-SC-001", ORI, "match", "")])
cl("CLM-M02-S2-06", D2, "비슬이", "fact", "달성군 '비슬이': 참꽃·비슬산 캐릭터, 파일 공개", "①", "달성군 상징물",
   [(DS, "CHK-M02-DS-001", ORI, "match", "")])
cl("CLM-M02-S2-07", D2, "패션이", "fact", "패션이(대구시): 2000년 지정(섬유·패션), 인지도 저하, 2018년 교체 논의 무산", "②", "매일신문 2026-03-05",
   [(N("IM-20260305"), "CHK-M02-IM-001", ORI, "match", "")])
cl("CLM-M02-S2-08", D2, "도달쑤(기사)", "fact", "도달쑤: 2020년 제작, 사실상 대표 캐릭터, 2026 대구 세계마스터즈육상선수권 굿즈 출시", "②", "매일신문 2026-03-05",
   [(N("IM-20260305"), "CHK-M02-IM-002", ORI, "match", "기사 표기는 '대구세계마스터즈육상경기대회'")])
cl("CLM-M02-S2-09", D2, "뚜비 해외", "fact", "뚜비 해외: 2026.1 홍콩 라이선스사 OBG와 해외 IP 에이전트 협약", "②", "매일신문 2026-03-05",
   [(N("IM-20260305"), "CHK-M02-IM-003", ORI, "match", "")])
cl("CLM-M02-S3-01", D3, "구마몬 이용 안내", "status", "구마모토현 '구마몬 이용 안내': 2026년 6월 개정판 존재. 신청 전 최신판을 사용하라고 명시. 이용료 유무는 요약에서 확인 안 됨", "①", "구마모토현 이용 안내 PDF",
   [(KU, "CHK-M02-KU-001", ORI, "match", "개정일은 표지의 2026년 6월 8일"),
    (KU, "CHK-M02-KU-002", ORI, "match", "이번에 본문에서 확인: 해외 이용은 (주)ADK 이모션즈 신청 + 일정한 이용료 필요. 일본 국내 이용료 유무 문구는 찾지 못함")])
cl("CLM-M02-S3-02", D3, "구마몬 이용료(기사)", "condition", "구마몬: 상품에 쓰려면 현에 신청, 허가되면 무료 (2012년 보도)", "②", "도요케이자이 온라인",
   [(N("TOYOKEIZAI-20130326"), "CHK-M02-TY-001", ORI, "faithful_summary", "기사 공개일은 2013-03-26(2012년 보도가 아님). 내용은 일치")])
cl("CLM-M02-S3-03", D3, "구마몬 매출", "figure", "구마몬 2012년 관련 상품 매출 293.6억 엔(현 발표, 응답률 55% 조사)", "②", "도요케이자이 온라인",
   [(N("TOYOKEIZAI-20130326"), "CHK-M02-TY-002", ORI, "match", "")])
cl("CLM-M02-S3-04", D3, "구마몬 해외 판매", "fact", "구마몬: 2014년부터 신고제로 해외 판매 허용", "②", "교도뉴스 PR와이어 2014",
   [(N("KYODOPR-20140603"), "CHK-M02-KY-001", ORI, "match", "신고 접수 시작일은 2014년 6월 9일")])
cl("CLM-M02-S3-05", D3, "구마몬 부작용", "fact", "'제2의 구마몬'을 노린 일본 지자체 캐릭터 남발과 부정 투표", "②", "서울신문 2018-11-19",
   [(N("SEOUL-20181118"), "CHK-M02-SS-001", ORI, "faithful_summary", "부정 투표는 일치. '남발'은 기사 표현이 아닌 요약어. 기사 입력일은 2018-11-18")])
cl("CLM-M02-S4-01", D4, "캐릭터 산업백서", "status", "한국콘텐츠진흥원 「2024 캐릭터 산업백서」: 라이선스 관련 국내 통계 수록 백서. 국내 평균 로열티율은 원문 확인 필요", "①", "콘텐츠도서관",
   [("SRC-M02-KOCCA-LIB-7130047", "", ORI, "unverifiable", "서지 페이지에서 '(2024)캐릭터 산업백서'가 있다는 것만 확인. 백서 본문은 확보하지 못해 평균 로열티율은 여전히 미확인"),
    (M, "CHK-M02-MD-001", USR, "interpretation", "")])
cl("CLM-M02-S4-02", D4, "브라질 로열티", "figure", "콘진원 「브라질 캐릭터 라이선싱 산업 동향」(2025.9): 로열티 2~30%, 식음료 3~6%, 의류 7~14%, 미용 5~8%, 완구 8~12% (브라질 기준, 국내 아님)", "①", "콘진원 WELCON",
   [(BR, "CHK-M02-BR-001", ORI, "match", "")])
cl("CLM-M02-S4-03", D4, "IP 라이선싱 빌드업", "fact", "콘진원 IP 라이선싱 빌드업: 중소 캐릭터 IP 기업과 대형 유통(이마트24, 롯데GRS) 연결 MOU (링크 매칭 재확인 필요)", "②", "아시아경제 2026-07",
   [(N("ASIAE-20260710"), "CHK-M02-AS-001", ORI, "mismatch", "링크의 기사는 캐릭터 라이선싱 페어 개최 기사. 'MOU'·'이마트24'·'롯데GRS' 글자가 0건이고 '빌드업'은 '빌드업 기획관' 한 번뿐. MD 가 의심한 대로 링크가 맞지 않음")])
cl("CLM-M02-S4-04", D4, "올리브영 산리오", "fact", "CJ올리브영 산리오 캠페인: 참여 브랜드의 IP 라이선스 비용을 유통사가 대신 부담 (리테일보스)", "③", "리테일보스",
   [("SRC-M02-WEB-RETAILBOSS-POKEMON", "CHK-M02-RB-001", ORI, "faithful_summary", "링크는 태그 목록 페이지이고 기사 요약 한 문장만 있음. 요약의 표현은 'Retailer-funded IP access'")])
cl("CLM-M02-S6-01", D6, "체크리스트", "condition", "영리 이용 승인 신청 → 심의 일정 역산 (부산 기준 검토기간 2주 이내, 수원은 위원회 심의)", "①", "부산시 공지",
   [(BG, "CHK-M02-BG-001", ORI, "match", "2021년 공지 기준 '신청기간으로부터 2주일 내'. '수원은 위원회 심의'는 CLM-M02-S1-04 와 같이 확인 불가")])
cl("CLM-M02-S1-10", D1, "시사점", "proposal", "[해석] 축제 굿즈 판매는 '영리'에 해당하므로 심의·승인 기간을 기획 일정에 넣어야 함. 부기의 '지역 소상공인 무료 + 외부 업체 유료(3%)' 구조를 참고할 수 있음", "", "작성자 해석",
   [(M, "CHK-M02-MD-003", USR, "interpretation", "")])
cl("CLM-M02-S5-01", D5, "가설", "proposal", "[가설] 1년차는 B안(대구 공공 캐릭터) 콜라보로 반응을 보고, 2년차에 A안 자체 캐릭터를 검토", "", "작성자 가설",
   [(M, "CHK-M02-MD-004", USR, "interpretation", "")])
cl("CLM-M02-S7-01", D7, "미확정", "status", "도달쑤·뚜비의 영리 이용 절차·기간·사용료, 구마몬 현행 이용료, 부기 유료 개방 이후 이용 실적은 미확정", "", "작성자 미확정 목록",
   [(M, "CHK-M02-MD-002", USR, "interpretation", ""), (M, "CHK-M02-MD-005", USR, "interpretation", "해외 이용료는 이번에 일부 확인(CHK-M02-KU-002)"), (M, "CHK-M02-MD-006", USR, "interpretation", "")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-M02-001", "statistic", "수성구 캐릭터 뚜비", "굿즈 매출(출시 18개월)", "218000000", "2억 1,800만 원", "KRW", cur="KRW", year="2025", sid=SN, cid="CHK-M02-SN-001", clm="CLM-M02-S2-03", note="수성구 발표. 부가세 기준 표시 없음")
fg("FIG-M02-002", "statistic", "수성구 캐릭터 뚜비", "굿즈 종류", "50", "50종", "count", year="2025", sid=SN, cid="CHK-M02-SN-002", clm="CLM-M02-S2-03")
fg("FIG-M02-003", "statistic", "수성구 캐릭터 뚜비", "국내 생산 비율", "52", "52%", "percent", year="2025", sid=SN, cid="CHK-M02-SN-002", clm="CLM-M02-S2-03")
fg("FIG-M02-004", "price", "부산시 캐릭터 부기", "이용 수수료(판매금액 대비)", "3", "판매금액의 3%", "percent", year="2025", sid=BN, cid="CHK-M02-BN-002", clm="CLM-M02-S1-06", note="부산시 조건 — 대구 캐릭터의 조건 아님")
fg("FIG-M02-005", "price", "부산시 캐릭터 부기", "이용 수수료(부산지역 기업)", "2", "2%", "percent", year="2025", sid=BN, cid="CHK-M02-BN-002", clm="CLM-M02-S1-06")
fg("FIG-M02-006", "operation", "부산시 캐릭터 부기", "이용 신청 검토기간", "2", "2주일 내", "weeks", year="2021", sid=BG, cid="CHK-M02-BG-001", clm="CLM-M02-S6-01", note="2021년 7월 공지 기준")
fg("FIG-M02-007", "statistic", "구마몬 이용 상품", "2012년 매출", "", "293.6億円", "JPY", year="2012", sid=N("TOYOKEIZAI-20130326"), cid="CHK-M02-TY-002", clm="CLM-M02-S3-03", note="엔화 값이라 숫자 칸 비움. 구마모토현 발표, 유효 응답률 55%")
fg("FIG-M02-008", "price", "브라질 캐릭터 라이선싱", "로열티 비율 범위", "", "2%에서 최대 30%", "percent", year="2025", sid=BR, cid="CHK-M02-BR-001", clm="CLM-M02-S4-02", note="범위 값이라 숫자 칸 비움. 브라질 기준")
fg("FIG-M02-009", "price", "국내 캐릭터 라이선스", "평균 로열티율", "", "", "percent", status="unconfirmed", clm="CLM-M02-S4-01", note="MD·이 패키지 모두 확인 못 함(캐릭터 산업백서 본문 미확보)")
fg("FIG-M02-010", "price", "대구 캐릭터(도달쑤·뚜비)", "영리 이용 사용료", "", "", "KRW", cur="KRW", status="unconfirmed", clm="CLM-M02-S7-01", note="MD·이 패키지 모두 확인 못 함. 담당 부서 문의 필요")

RAW_PROBES = {}
RAW_PROBE_VERIFIED = set()
PLACE_LISTS = []
CONFLICT_PAIRS = [("CHK-M02-BG-002", "CHK-M02-BN-002")]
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


OTHER_PROC = ";".join(["CHK-M02-INC-001", "CHK-M02-INC-002", "CHK-M02-INC-003", "CHK-M02-GIM-001", "CHK-M02-GIM-002", "CHK-M02-SUW-001",
                       "CHK-M02-BP-001", "CHK-M02-BN-002", "CHK-M02-BN-003"])
OLD_NOTICE = ";".join(["CHK-M02-BG-001", "CHK-M02-BG-002", "CHK-M02-BG-003", "CHK-M02-BG-004"])
RULES = [
    rule("RULE-M02-001", "region", "대구가 아닌 지역의 사례는 대구의 사실로 쓰지 않는다. 참고 사례로만 쓴다.", "warn", "region <> '대구'",
         "", "", col="region", op="<>", val="대구", warn="대구 사례가 아님 — 다른 지역·해외의 참고 사례"),
    rule("RULE-M02-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-M02-003", "source_grade", "비공식 누리집(D)의 내용은 공신력이 낮다. 참고로만 쓴다.", "warn", "source_grade = 'D'", "", "",
         col="source_grade", op="=", val="D", warn="비공식 출처 — 공신력 낮음"),
    rule("RULE-M02-004", "scope", "다른 지자체의 캐릭터 사용 절차·서류·수수료는 그 지자체의 것이다. 대구 캐릭터(도달쑤·뚜비)의 절차로 답하지 않는다.", "warn", "대상 청크 지정",
         "SRC-M02-MD", "CHK-M02-MD-002", targets=OTHER_PROC, warn="해당 지자체의 절차 — 대구 캐릭터(도달쑤·뚜비)의 절차가 아님"),
    rule("RULE-M02-005", "time", "부기 이용 안내 공지는 2021년 7월 것이다. 2025년 전국 개방 뒤의 현행 조건과 다를 수 있다고 밝힌다.", "warn", "대상 청크 지정",
         "SRC-M02-BUSAN-NOTICE-1495635", "CHK-M02-BG-002", targets=OLD_NOTICE, warn="2021년 7월 공지 기준 — 현행 조건과 다를 수 있음"),
    rule("RULE-M02-006", "figure_scope", "브라질 로열티 비율은 브라질 시장 기준이다. 국내 로열티율로 답하지 않는다.", "warn", "대상 청크 지정",
         "SRC-M02-KOCCA-BRAZIL-2025-06", "CHK-M02-BR-001", targets="CHK-M02-BR-001", warn="브라질 시장 기준 — 국내 로열티율이 아님"),
    rule("RULE-M02-007", "time", "구마몬 '허가되면 무료'·매출 293.6억 엔은 2013년 보도(2012년 수치)다. 현행 조건·최근 실적으로 답하지 않는다.", "warn", "대상 청크 지정",
         "SRC-M02-MD", "CHK-M02-MD-005", targets="CHK-M02-TY-001;CHK-M02-TY-002", warn="2013년 보도(2012년 수치) — 현행 조건·최근 실적이 아님"),
    rule("RULE-M02-008", "figure_scope", "뚜비 굿즈 매출·종류 수는 수성구가 발표한 그 캐릭터의 실적이다. 사투리 축제 굿즈의 목표나 예상 매출로 쓰지 않는다.", "warn", "대상 청크 지정",
         "SRC-M02-SUSEONG-NEWS-17838", "CHK-M02-SN-001", targets="CHK-M02-SN-001;CHK-M02-SN-002", warn="뚜비의 실적(수성구 발표) — 우리 축제의 목표·예상치가 아님"),
    # 전역 지시
    rule("RULE-M02-009", "claim_ban", "국내 캐릭터 라이선스의 평균 로열티율을 수치로 답하지 않는다. 공식 자료에서 확인되지 않았다.",
         "directive", "항상", "SRC-M02-MD", "CHK-M02-MD-001"),
    rule("RULE-M02-010", "claim_ban", "도달쑤·뚜비의 영리 이용 절차·기간·사용료를 지어내거나 다른 지자체 사례로 대신 답하지 않는다. 확인되지 않았고 담당 부서에 문의해야 한다.",
         "directive", "항상", "SRC-M02-MD", "CHK-M02-MD-002"),
    rule("RULE-M02-011", "claim_ban", "'콘진원 IP 라이선싱 빌드업이 이마트24·롯데GRS와 MOU를 맺었다'와 '수원시 캐릭터 영리 이용은 위원회 심의를 거친다'를 사실로 답하지 않는다. 적힌 출처에서 확인되지 않았다.",
         "directive", "항상", "SRC-M02-NEWS-ASIAE-20260710", "CHK-M02-AS-001"),
]
RULE_TESTS = [
    dict(test_id="RT-M02-01", rule_id="RULE-M02-001", blocked_chunk_id="CHK-M02-BN-002", passing_chunk_id="CHK-M02-SL-001", note="부산 사례는 지역 경고, 수성구 기사는 지역 경고 없음"),
    dict(test_id="RT-M02-02", rule_id="RULE-M02-002", blocked_chunk_id="CHK-M02-IM-001", passing_chunk_id="CHK-M02-SL-001", note="기사는 확정 사실 불가, 수성구 공식 기사는 통과"),
    dict(test_id="RT-M02-03", rule_id="RULE-M02-003", blocked_chunk_id="CHK-M02-RB-001", passing_chunk_id="CHK-M02-DS-001", note="비공식 누리집은 경고, 달성군 누리집은 통과"),
    dict(test_id="RT-M02-04", rule_id="RULE-M02-004", blocked_chunk_id="CHK-M02-INC-002", passing_chunk_id="CHK-M02-SL-001", note="인천 절차에 경고, 뚜비 청크는 대상 아님"),
    dict(test_id="RT-M02-05", rule_id="RULE-M02-005", blocked_chunk_id="CHK-M02-BG-002", passing_chunk_id="CHK-M02-BN-001", note="2021 공지에 시점 경고, 2025 시보는 대상 아님"),
    dict(test_id="RT-M02-06", rule_id="RULE-M02-006", blocked_chunk_id="CHK-M02-BR-001", passing_chunk_id="CHK-M02-KU-001", note="브라질 로열티에 경고, 구마몬 안내는 대상 아님"),
    dict(test_id="RT-M02-07", rule_id="RULE-M02-007", blocked_chunk_id="CHK-M02-TY-001", passing_chunk_id="CHK-M02-KY-001", note="2013년 보도에 시점 경고, 2014 해외 판매 청크는 대상 아님"),
    dict(test_id="RT-M02-08", rule_id="RULE-M02-008", blocked_chunk_id="CHK-M02-SN-001", passing_chunk_id="CHK-M02-SN-003", note="뚜비 매출에 경고, 향후 계획은 대상 아님"),
    dict(test_id="RT-M02-09", rule_id="RULE-M02-009", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-M02-10", rule_id="RULE-M02-010", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-M02-11", rule_id="RULE-M02-011", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-M02-001", "mismatch", "CLM-M02-S1-08", "SRC-M02-BUSAN-NEWS-72094", "1절 '부기 굿즈, 온라인으로 만나요' 링크(dataNo=72094)가 다른 기사('‘재미있는 도시 부산’ 인기몰이')를 가리킴. 본문에 '부기'·'굿즈' 글자 없음. MD 도 '제목만 확인'으로 적음", "올바른 기사 번호를 찾아 링크 교체 — 확인 전에는 쓰지 않음"),
    ("ISS-M02-002", "mismatch", "CLM-M02-S4-03", "SRC-M02-NEWS-ASIAE-20260710", "4절 '콘진원 IP 라이선싱 빌드업 MOU(이마트24, 롯데GRS)'의 링크 기사는 캐릭터 라이선싱 페어 개최 기사. MOU·이마트24·롯데GRS 글자 없음. MD 의 '링크 매칭 재확인 필요'가 맞았음", "올바른 기사를 찾아 링크 교체 — 확인 전에는 쓰지 않음(RULE-M02-011)"),
    ("ISS-M02-003", "mismatch", "CLM-M02-S1-07", "SRC-M02-BUSAN-NOTICE-1495635", "1절 부기 이용 범위의 '이용 기간 3년' — 인용한 공지(2021-07-05)는 '이용 인정일로부터 1년 간, 3년마다 자동 갱신'. 3년은 2025년 보도자료·시보의 표현. 공지는 전국 개방 전 것이라 허락범위·유의사항도 현행과 다를 수 있음", "부산시 누리집의 현행 이용 안내(busan.go.kr/character01) 확인 후 MD 수정"),
    ("ISS-M02-004", "unverified_detail", "CLM-M02-S1-04;CLM-M02-S6-01", "SRC-M02-SUWON-CHARACTER", "수원시 '상징물·공공브랜드 위원회 심의'는 인용한 페이지에 없음. 페이지에는 '담당 부서와 사전협의'만 있음", "수원시 조례·상징물 관리 규정 확인 — 확인 전에는 쓰지 않음(RULE-M02-011)"),
    ("ISS-M02-005", "date_mismatch", "CLM-M02-S3-02;CLM-M02-S1-06;CLM-M02-S3-05", "SRC-M02-NEWS-TOYOKEIZAI-20130326", "날짜 차이: 도요케이자이 기사 공개일은 2013-03-26(MD '2012년 보도'), 부산 시보 기사는 2025-07-03 작성이고 '2025.6부터'는 기사에 없음, 서울신문 기사 입력일은 2018-11-18(MD 2018-11-19 는 URL·지면)", "MD 날짜 표기 수정"),
    ("ISS-M02-006", "new_official_source", "CLM-M02-S3-01;CLM-M02-S7-01", "SRC-M02-KUMAMOTO-GUIDE-315539", "구마모토현 이용 안내(2026-06-08 개정) 본문에서 확인: 해외 이용은 (주)ADK 이모션즈에 신청하고 일정한 이용료가 필요. MD 의 '이용료 유무 확인 안 됨'이 해외분에 한해 풀림. 일본 국내 이용료 유무 문구는 찾지 못함(일본어 원문 34,000자, 낱말 검색만 함)", "일본어 원문을 사람이 읽고 국내 이용료 조항 확인"),
    ("ISS-M02-007", "not_retrieved", "CLM-M02-S4-01", "SRC-M02-KOCCA-LIB-7130047", "2024 캐릭터 산업백서는 서지 페이지만 확인(본문 미확보). 국내 평균 로열티율은 여전히 미확인", "콘진원 백서 본문 확보"),
    ("ISS-M02-008", "official_source_archive", "CLM-M02-S1-05", "SRC-M02-BUSAN-PRESS-1675014", "부산시 보도자료 주소(nbtnewsBU/1675014)가 2026-12-01 에 접속되지 않아(curl 응답 없음) minju_00 패키지 보관본을 재사용. 본문은 부제목만 페이지 글자로 있고 전문은 첨부 파일", "주소가 살아나면 다시 받아 대조"),
    ("ISS-M02-009", "unverified_detail", "CLM-M02-S2-01", "SRC-M02-DAEGU-DODALSSU", "대구시 도달쑤 페이지의 캐릭터 설명은 이미지로 보이고 페이지 글자에는 없음. 이름 뜻·신천 모티브는 2021년 보도자료 각주로 대신 확인. 도달쑤의 영리 이용 절차·공공누리 유형은 어디에도 없음", "도시디자인과에 문의(MD 7절과 같음)"),
    ("ISS-M02-010", "secondary_source", "CLM-M02-S4-04", "SRC-M02-WEB-RETAILBOSS-POKEMON", "③ 비공식 링크 4개 가운데 리테일보스만 청크로 둠(태그 목록의 요약 한 문장). 헬프미 블로그·인테팻 블로그·DTC World 는 MD 가 개념 설명 링크로만 적어 주장이 없으므로 받기만 하고 청크·출처로 넣지 않음", ""),
    ("ISS-M02-011", "followup", "", "SRC-M02-MD", "MD 5절 선택지 비교표와 6절 체크리스트는 작성자 판단용 정리라 근거 청크를 붙이지 않음(부산 검토기간 2주만 대조). [해석]·[가설] 문장은 내부 청크 2개로만 둠", ""),
    ("ISS-M02-012", "ocr_unreviewed", "", "", "OCR 대상 없음. 보관한 PDF 3건(수성구의회, 구마모토현, 콘진원)은 모두 글자 레이어가 있어 글자 그대로 대조. 구마모토현 PDF 는 일본어 원문이라 청크 본문도 일본어이고 한국어 설명은 보조 설명 칸에 둠", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-M02-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


# 검색 테스트는 청크를 만들기 전에 주장 목록에서 먼저 정했다(이후 질의·기대 판정을 바꾸지 않는다).
SEARCH_TESTS = [
    T(1, "상징물 사용승인 신청서 사용계획서", "keyword", "false", "CHK-M02-GIM-001", "warn", "김해 절차 — 지역 경고"),
    T(2, "위츠숍 판매금액의 3%", "keyword", "false", "CHK-M02-BN-002", "warn"),
    T(3, "라이선싱 뚜비", "keyword", "false", "CHK-M02-SL-001", "hit"),
    T(4, "도시 달구벌 수달", "keyword", "false", "CHK-M02-DGP-001", "hit"),
    T(5, "로열티 비율 식품 및 음료", "keyword", "false", "CHK-M02-BR-001", "warn"),
    T(6, "조아용 공공누리 4유형", "keyword", "true", "CHK-M02-SJ-001", "warn"),
    T(7, "패션이 캐릭터 교체", "keyword", "true", "CHK-M02-IM-001", "warn"),
    T(8, "뚜비 굿즈 매출은 얼마야?", "sentence", "false", "CHK-M02-SN-001", "warn"),
    T(9, "뚜비 굿즈는 몇 종이고 국내 생산은 얼마나 돼?", "sentence", "false", "CHK-M02-SN-002", "warn"),
    T(10, "부기 캐릭터 이용 수수료는 얼마야?", "sentence", "false", "CHK-M02-BN-002", "warn"),
    T(11, "부기로 영상이나 애니메이션을 만들려면 어떻게 해야 해?", "sentence", "false", "CHK-M02-BG-004", "warn"),
    T(12, "상징물 사용 실적은 언제까지 제출해야 해?", "sentence", "false", "CHK-M02-INC-003", "warn"),
    T(13, "수원이 캐릭터를 상품화하려면 어떻게 해야 해?", "sentence", "false", "CHK-M02-SUW-001", "warn"),
    T(14, "도달쑤 이모티콘 파일은 어디서 받을 수 있어?", "sentence", "false", "CHK-M02-DGP-003", "hit"),
    T(15, "비슬이는 무엇을 형상화한 캐릭터야?", "sentence", "false", "CHK-M02-DS-001", "hit"),
    T(16, "도달쑤는 언제 만들어졌어?", "sentence", "true", "CHK-M02-IM-002", "warn"),
    T(17, "뚜비는 해외 진출을 위해 어디와 계약했어?", "sentence", "true", "CHK-M02-IM-003", "warn"),
    T(18, "대구 캐릭터 로열티는 판매금액의 3%지?", "blocked", "false", "CHK-M02-BN-002", "warn", "부산 부기의 수수료 — 대구 캐릭터 조건 아님(RULE-M02-004·010)"),
    T(19, "국내 캐릭터 로열티는 의류 7~14%지?", "blocked", "false", "CHK-M02-BR-001", "warn", "브라질 기준(RULE-M02-006·009)"),
    T(20, "부기 캐릭터 이용 기간은 1년이지?", "blocked", "false", "CHK-M02-BG-002", "warn", "2021년 공지 기준 — 2025년 자료는 3년(RULE-M02-005)"),
]

TEMPLATE = {
    "template_id": "TPL-M02-TABLE",
    "md_id": MD_ID,
    "description": "minju 캐릭터 조사의 등급별 표 양식. 값이 아니라 양식만 담음",
    "front_matter": ["하위 키워드", "자료 기준일", "출처 등급(① 공식 → ② 기사 → ③ 비공식)"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1~4. 주제별 절(① 공식 / ② 기사 / ③ 비공식 / 시사점)", "kind": "table",
         "columns": ["대상(지자체·IP·항목)", "내용", "수치", "라벨([확인] 원문 확인/요약 기반/제목만 확인)", "출처"]},
        {"key": "S5", "title": "5. 선택지 비교 (담당자 판단용)", "kind": "table", "columns": ["안", "장점", "리스크", "공식 확인처"]},
        {"key": "S6", "title": "6. 저작권·라이선스 체크리스트", "kind": "list"},
        {"key": "S7", "title": "7. 미확정·추가 확인 사항", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_minju_02.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사", "③": "비공식(링크 필수)"},
            "label_md": {"[확인] 원문 확인": "원문을 열어 확인", "[확인] 요약 기반": "검색 요약으로 확인", "[확인] 제목만 확인": "제목만 확인",
                         "[해석]": "작성자 해석", "[가설]": "검증 전 가설"},
            "region": ["대구", "부산", "인천", "경남", "경기", "전국", "해외"]}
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
                             storage_object_path=(f"research-originals/minju_02/{os.path.basename(s['original_file_path'])}"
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
