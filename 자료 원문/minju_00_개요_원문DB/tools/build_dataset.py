# -*- coding: utf-8 -*-
"""minju_00_개요.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 M00 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "M00"
ACCESSED = "2026-12-01"
VERSION = "v1"

MD_ID = "MD-M00"
MD_PATH = "local 리서치/minju_00_개요.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "e3a40af6d46674ca8b5a699ea3b4e75d210e029e"
MD_BLOB = "d5af25c8e144e8ee0c61e548d9e3123a2783bb68"
MD_SOURCE_ID = "SRC-M00-MD"
MD_TITLE = "local자료조사03 — 개요"
MD_WRITTEN = "2026-10-29"
MD_VERSION = "local자료조사03"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main e3a40af, blob d5af25c. 원본은 originals/SRC-M00-MD.md"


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


def OFF(id_, title, pub_name, dtype, url, pub, basis, notes, grade="S", retrieval="curl"):
    return S(id_, title, pub_name, dtype, grade, url, pub, basis, "확인일 현재 게시물", retrieval, "stored", "approved", PUB_R, notes)


def SNAP(id_, title, pub_name, url, pub, basis, snap, sha, notes="", grade="D"):
    return S(id_, title, pub_name, "official_web", grade, url, pub, basis, "확인일 현재 페이지", "curl", "url_only_copyright",
             "reference_only", SNAP_R, notes, snapshot=snap, snapshot_sha=sha)


SOURCES = [
    S("SRC-M00-MD", "local자료조사03 — 개요 (minju_00_개요.md)", "팀 내부(작성자 minju)", "user_authored", "U", "",
      "2026-10-29", "문서 '자료 기준일: 2026-10-29'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·미확보 메모의 원본으로만 사용"),
    OFF("SRC-M00-DGP-266595", "2024 대구치맥페스티벌 성황리에 폐막", "대구광역시 농산유통과(대구시 뉴스룸)", "press_release", DGU + "266595", "2024-07-08", "페이지 '보도자료 2024-07-08'",
        "개요 핵심 1 의 근거(04_상업연계가 링크한 대구시 시정소식과 같은 보도자료). king 치맥 패키지에서 보관한 것과 같은 파일"),
    OFF("SRC-M00-DGP-272202", "2025 대구치맥페스티벌 사전 홍보(서울 팝업·홍보존) 보도자료", "대구광역시 농산유통과(대구시 뉴스룸)", "press_release", DGU + "272202", "2025-06-25", "페이지 '보도자료 2025-06-25'",
        "개요 핵심 2 의 대구시 치맥 팝업 근거(01_팝업스토어가 링크한 글). 제목은 내용으로 요약해 적음"),
    OFF("SRC-M00-HANGEUL-WEBZINE-202412", "국립한글박물관 소식지 한박웃음 제136호(2024.12.) — 2024년 성과", "국립한글박물관", "official_web",
        "https://www.hangeul.go.kr/webzine/202412/sub1_1.html", "", "웹진 제136호(2024.12.)", "개요 핵심 3 의 관람객 수 근거. kimseunghee_05 패키지에서 보관한 것과 같은 파일", retrieval="curl(K05 보관본 재사용)"),
    OFF("SRC-M00-HANGEUL-PRESS-20240418", "국립한글박물관, 개관 10주년 기념 기획특별전 <사투리는 못 참지!> 개최(보도자료)", "국립한글박물관(전시운영과)", "press_release",
        "https://hangeul.go.kr/news/newsDetail.do?bbs_id=2&bbs_no=428&curr_menu_cd=0106010400&pageIndex=1&search_text=&search_type=", "2024-04-18", "보도자료 2024-04-18",
        "개요 핵심 3 의 '사투리 능력고사' 근거. kimseunghee_05 패키지에서 보관한 것과 같은 파일. 참여자 수는 없음", retrieval="curl(K05 보관본 재사용)"),
    OFF("SRC-M00-AIHUB-119", "한국어 방언 발화(경상도)", "한국지능정보사회진흥원(AI Hub)", "open_data",
        "https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=119", "", "페이지 '구축년도 : 2020'", "개요 핵심 4 의 근거. kimseunghee_00 패키지에서 보관한 것과 같은 파일", grade="A",
        retrieval="curl(K00 보관본 재사용)"),
    OFF("SRC-M00-BUSAN-PRESS-1675014", "부산시 소통 캐릭터 \"부기\" 저작재산권 무료로 사용하세요!", "부산광역시(보도자료)", "press_release",
        "https://www.busan.go.kr/nbtnewsBU/1675014", "2025-04-01", "02_캐릭터가 적은 날짜 '2025-04-01'(페이지 본문에서 날짜 글자는 따로 대조하지 않음)",
        "개요 핵심 5 의 부기 무료 개방 근거. 대조한 것은 페이지의 부제목 요약"),
    OFF("SRC-M00-BUSAN-NEWS-71506", "소통 캐릭터 '부기' 누구든지 활용하세요", "부산광역시 시보 '부산이라좋다' 제202507호", "official_web",
        "https://www.busan.go.kr/news/totalnews01/view?dataNo=71506", "2025-07-03", "'작성일자 2025-07-03'", "개요 핵심 5 의 부기 수수료 근거. 부산시가 내는 시보 기사"),
    OFF("SRC-M00-SUSEONG-NEWS-17838", "지역 캐릭터를 산업으로 만들다! 수성구 대표 캐릭터 ‘뚜비’ 굿즈 출시 18개월, 매출 2억 돌파!", "대구광역시 수성구(행복수성뉴스)", "official_web",
        "https://www.suseong.kr/news/index.do?menu_id=00031526&menu_link=/front/news/selectIcmsArticle.do?article_id%3DARTICLE_00017838", "2025-12-03", "'행복수성뉴스 2025-12-03 08:58'",
        "개요 핵심 5 의 뚜비 매출 근거. 매출 집계 기준(판매처·부가세)은 글에 없음"),
    SNAP("SRC-M00-KOREA-148947660", "문화관광축제 반짝 매장 '구석구석마트' 방문기(정책브리핑 게재 글)", "대한민국 정책브리핑(korea.kr) — 방문 체험 글",
         "https://www.korea.kr/news/customizedNewsView.do?newsId=148947660", "2025-08-20", "04_상업연계가 적은 날짜 '2025-08-20'(페이지에서 날짜 글자는 따로 대조하지 않음)",
         "korea_148947660.html", "ae890c2107f82ba69e67bde1f353f0a51f5dc9af60bc969d313a68a53a83ed9d",
         "개요 핵심 2 의 구석구석마트 근거. 정부 포털에 실렸지만 필자가 '방문해 보았다'고 쓴 체험 글이고 기관의 보도자료가 아님 — MD 는 ① 공식으로 분류. 숙박권 이벤트는 '진행한다고 하여'라는 전언. 원문의 오타('리월월드')는 그대로 둠"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def och(cid, sid, blk, itype, title, text, ctx, region, applies, period, loc="본문", rel=()):
    ch(cid, sid, "본문", blk, "paragraph", itype, title, text, ctx, region, applies, "", period, loc, rel)


D24, DGP, HW, HP, AI, BS1, BS2, SS, KR = ("SRC-M00-DGP-266595", "SRC-M00-DGP-272202", "SRC-M00-HANGEUL-WEBZINE-202412", "SRC-M00-HANGEUL-PRESS-20240418", "SRC-M00-AIHUB-119",
                                          "SRC-M00-BUSAN-PRESS-1675014", "SRC-M00-BUSAN-NEWS-71506", "SRC-M00-SUSEONG-NEWS-17838", "SRC-M00-KOREA-148947660")
F24 = "2024 대구치맥페스티벌(2024-07-03~07-07, 두류공원 일원)"

och("CHK-M00-D24-001", D24, "첫 문단", "figure", "대구광역시는 축제기간 100만 명 이상이 다녀갔으며, 450여억 원의 경제적 유발효과가 있었다고 밝혔다",
    "대구광역시는 축제기간 100만 명 이상이 다녀갔으며, 450여억 원의 경제적 유발효과가 있었고, 글로벌 마케팅과 친환경 콘셉트가 적용된 우리나라 대표 여름축제로 성공적으로 자리매김했다고 밝혔다.",
    "2024 대구치맥페스티벌(두류공원) 폐막 발표: 방문 100만 명 이상, 경제적 유발효과 450여억 원. 산출 기관·방법은 보도자료에 없음. 2025년 보도자료는 2024년 방문객을 123만 명으로 적어 값이 다름",
    "대구", F24, "2024-07", "보도자료 본문 첫 문단", rel=("CHK-M00-D24-002", "CHK-M00-D24-003"))
och("CHK-M00-D24-002", D24, "대구로 연계", "figure", "‘대구로’ 주문 3,500명 정도 — ‘1만 원’과 ‘5천 원’ 할인 쿠폰도 1천5백만 원 정도가 사용",
    "시민생활 종합 플랫폼인 ‘대구로’와 연계한 서비스도 강화됐다. 축제장을 방문한 관람객들이 ‘대구로’ 주문으로 긴 줄을 서지 않고 치킨을 구입할 수 있도록 시스템화해 축제기간 3,500명 정도가 혜택을 누렸으며, 지역경제 활성화를 위해 발행한 ‘1만 원’과 ‘5천 원’ 할인 쿠폰도 1천5백만 원 정도가 사용되어 시민들에게 혜택으로 돌아갔다.",
    "2024 대구치맥페스티벌의 지역 플랫폼 '대구로' 연계 실적: 주문 약 3,500명, 할인 쿠폰 사용액 약 1,500만 원", "대구", F24, "2024-07", "보도자료 본문", rel=("CHK-M00-D24-001",))
och("CHK-M00-D24-003", D24, "굿즈", "figure", "치맥 캐릭터 굿즈: 티셔츠 4종과 머그컵 2종, 아크릴 키링 2종, 스티커 2종 — 총 약 1천만 원 가량의 매출",
    "글로벌 축제 도약을 겨냥해 새롭게 내놓은 치맥 캐릭터의 다양한 굿즈도 좋은 반응을 얻은 것으로 평가됐다. 방문객들에게 친숙한 느낌의 신규 캐릭터와 심벌을 사용해 티셔츠 4종과 머그컵 2종, 아크릴 키링 2종, 스티커 2종 등 오직 치맥페스티벌에서 만날 수 있는 기념품으로 구성해 총 약 1천만 원 가량의 매출을 올렸다.",
    "2024 대구치맥페스티벌 캐릭터 굿즈 구성과 매출(약 1,000만 원). 판매 수량·단가는 보도자료에 없음", "대구", F24, "2024-07", "보도자료 본문", rel=("CHK-M00-D24-001",))
och("CHK-M00-DGP-001", DGP, "서울 팝업", "fact", "6월 28일(토)부터 30일(월)까지 서울 성수동 ‘리얼월드 성수’ 내에서 ‘구석구석 트럭’ 팝업스토어",
    "6월 28일(토)부터 30일(월)까지 서울 성수동에 위치한 ‘리얼월드 성수’ 내에서 ‘구석구석 트럭’ 팝업스토어가 열린다. 지난해 ‘대한민국 팝업스토어 어워즈’ 공공/지자체 부문 우수상을 수상한 ‘구석구석 가게’ 아이템을 활용한 ‘구석구석 트럭’ 형태로 진행된다.",
    "대구시가 2025 대구치맥페스티벌 사전 홍보로 서울 성수동에서 연 팝업(2025-06-28~06-30). 방문객 수·성과는 보도자료에 없음", "대구", "2025 대구치맥페스티벌 서울 사전 홍보", "2025-06-28~2025-06-30",
    "보도자료 본문", rel=("CHK-M00-DGP-002", "CHK-M00-KR-001"))
och("CHK-M00-DGP-002", DGP, "서울 팝업", "procedure", "참가자가 미션을 수행하고 SNS 인증을 하면 굿즈 제공, 추첨",
    "참가자가 미션을 수행하고 SNS 인증을 하면 굿즈와 함께 추첨을 통해 대구치맥페스티벌 프리미엄 존 이용권을 증정한다.",
    "대구치맥페스티벌 서울 팝업의 참여 방식(미션 + SNS 인증 → 굿즈, 추첨 경품)", "대구", "2025 대구치맥페스티벌 서울 사전 홍보", "2025-06", "보도자료 본문", rel=("CHK-M00-DGP-001",))
och("CHK-M00-HW-001", HW, "2024년 성과", "figure", "'사투리는 못 참지!' 전시: 294건 432점 전시, 총 85,764명의 관람객",
    "이번 전시에는 「동학농민혁명군 한달문이 어머니에게 쓴 편지」(1894), 『감자』 초판본(1935), 석주명 『제주도 방언집』 초판본(1947) 등 294건 432점의 귀중한 자료가 전시되어 총 85,764명의 관람객이 찾았다.",
    "국립한글박물관 기획특별전 '사투리는 못 참지!'(2024) 관람객 수. 전시 관람객이고 웹 콘텐츠 '사투리 능력고사' 참여자 수가 아님", "전국", "국립한글박물관 기획특별전 '사투리는 못 참지!'", "2024",
    "웹진 제136호 본문", rel=("CHK-M00-HP-001",))
och("CHK-M00-HP-001", HP, "웹 콘텐츠", "fact", "웹 콘텐츠 '사투리 능력고사'를 통해 손 안에서 전시장 1부의 주요 내용을 즐길 수 있다",
    "이밖에 웹 콘텐츠 '사투리 능력고사'를 통해 손 안에서 전시장 1부에서 선보이는 주요 내용을 즐길 수 있다.",
    "국립한글박물관이 2024 특별전과 함께 운영한 웹 콘텐츠 '사투리 능력고사' — 사투리 테스트형 콘텐츠의 공공 선례. 참여자 수는 보도자료에 없음", "전국", "국립한글박물관 기획특별전 '사투리는 못 참지!'", "2024-04",
    "보도자료 본문", rel=("CHK-M00-HW-001",))
och("CHK-M00-AI-001", AI, "구축 내용", "figure", "방언 발화 데이터: 2000명 이상의 10대 ~ 60대 화자, 3000 시간 이상의 음성 데이터",
    "2000명 이상의 10대 ~ 60대 의 연령별 화자가 발화한 3000 시간 이상의 음성 데이터",
    "AI허브 '한국어 방언 발화(경상도)' 데이터셋 규모(화자 2,000명 이상, 3,000시간 이상). 경상도 전체이고 대구만의 수치가 아님", "경상", "AI허브 한국어 방언 발화(경상도), 2020 구축", "2020",
    "데이터셋 소개", rel=("CHK-M00-AI-002",))
och("CHK-M00-AI-002", AI, "구축 내용", "figure", "방언 발화 데이터: 50 만건 이상 어절 데이터 셋",
    "50 만건 이상 어절 데이터 셋",
    "AI허브 '한국어 방언 발화(경상도)'의 전사 텍스트 규모(50만 건 이상). 방언 원문과 표준어 대응 전사 포함 여부는 같은 페이지의 다른 문장에 있음", "경상", "AI허브 한국어 방언 발화(경상도), 2020 구축", "2020",
    "데이터셋 소개", rel=("CHK-M00-AI-001",))
och("CHK-M00-BS1-001", BS1, "부제목", "condition", "'부기 저작재산권 개방 사업': 2021년부터 지역 중소기업 및 소상공인 대상, 4.1.~4.30. 무료 이용 접수, 이용 기간은 3년",
    "시, 2021년부터 지역 중소기업 및 소상공인을 대상으로 '부기 저작재산권 개방 사업' 추진 ◈ 4.1.~4.30. 시 누리집을 통해 무료 이용 접수 중… 결격사유 등을 검토해 신청자에게 개별 회신할 예정 ◈ 이용 기간은 3년… 기간 연장을 희망할 시, 기간 종료 전 추가로 신청하면 돼",
    "부산시 캐릭터 '부기' 저작재산권을 부산 지역 중소기업·소상공인에게 무료로 개방하는 사업(2025년 접수 4월). 보도자료 부제목 요약", "부산", "부산시 캐릭터 '부기' 저작재산권 개방", "2025-04",
    "보도자료 부제목", rel=("CHK-M00-BS2-002",))
och("CHK-M00-BS2-001", BS2, "전국 확대", "fact", "부산시가 공식 캐릭터 ‘부기’의 저작재산권을 전국의 모든 사업체로 확대·개방",
    "부산시가 공식 캐릭터 ‘부기’<사진>의 저작재산권을 전국으로 확대 개방한다. 부산지역 중소기업과 소상공인만 사용할 수 있던 부기 캐릭터의 저작재산권을 전국의 모든 사업체로 확대·개방했다.",
    "부산시 캐릭터 '부기' 저작재산권의 전국 사업체 확대 개방(2025-07 시보)", "부산", "부산시 캐릭터 '부기' 저작재산권 개방", "2025-07", "시보 기사 본문", rel=("CHK-M00-BS2-002",))
och("CHK-M00-BS2-002", BS2, "수수료", "condition", "부기 이용 수수료는 판매금액의 3%, 부산지역 기업은 2% — 부산지역 중소기업이나 소상공인은 무료",
    "저작권 이용을 희망하는 사업체는 위츠숍(www.witzshop.com)을 통해 신청하면 된다. 이용 수수료는 판매금액의 3%이며 부산지역 기업은 2%로 할인 적용된다. 부산지역 중소기업이나 소상공인은 무료로 활용할 수 있다.",
    "부산시 캐릭터 '부기' 라이선스 조건: 전국 업체 판매금액의 3%, 부산 기업 2%, 부산 중소기업·소상공인 무료. 신청은 위츠숍", "부산", "부산시 캐릭터 '부기' 저작재산권 개방", "2025-07",
    "시보 기사 본문", rel=("CHK-M00-BS2-001", "CHK-M00-BS1-001"))
och("CHK-M00-SS-001", SS, "매출", "figure", "대구 수성구 대표 캐릭터 ‘뚜비’가 출시 18개월 만에 굿즈 매출 2억 1,800만 원을 돌파",
    "대구 수성구 대표 캐릭터 ‘뚜비’가 출시 18개월 만에 굿즈 매출 2억 1,800만 원을 돌파하며 지역 캐릭터 시장에서 이례적 성과를 거두고 있다.",
    "수성구 캐릭터 '뚜비' 굿즈 매출(2024년 6월 첫 굿즈 출시 뒤 18개월, 수성구 발표). 집계 기준은 글에 없음", "대구", "대구 수성구 캐릭터 '뚜비'", "2024-06~2025-12", "행복수성뉴스 본문",
    rel=("CHK-M00-SS-002",))
och("CHK-M00-SS-002", SS, "굿즈 구성", "figure", "뚜비 굿즈는 50종, 이 중 52%는 국내 생산",
    "현재까지 출시된 굿즈는 50종에 이르며, 이 중 52%는 국내 생산 기반으로 제작됐다.",
    "수성구 캐릭터 '뚜비' 굿즈 종류 수와 국내 생산 비율", "대구", "대구 수성구 캐릭터 '뚜비'", "2025-12", "행복수성뉴스 본문", rel=("CHK-M00-SS-001",))
och("CHK-M00-KR-001", KR, "방문 글", "fact", "방문 글: 8월 14일부터 20일까지 문화체육관광부와 한국관광공사가 '문화관광축제 반짝 매장(팝업스토어)'을 운영한다고 하여 방문",
    "8월 14일부터 20일까지 문화체육관광부와 한국관광공사가 다양한 문화관광축제를 접할 수 있는 '문화관광축제 반짝 매장(팝업스토어)'을 운영한다고 하여 방문해 보았다.",
    "문체부·한국관광공사의 문화관광축제 팝업 '구석구석마트'(2025-08-14~08-20, 성수동) — 정책브리핑에 실린 방문 체험 글의 서술", "전국", "문화관광축제 팝업 '구석구석마트'", "2025-08-14~2025-08-20",
    "글 본문", rel=("CHK-M00-KR-002", "CHK-M00-DGP-001"))
och("CHK-M00-KR-002", KR, "방문 글", "fact", "방문 글: 체험 참여자를 대상으로 8개 지역의 숙박권 이벤트도 진행한다고 함",
    "체험 참여자를 대상으로 8개 지역의 숙박권 이벤트도 진행한다고 하여, 당첨을 기대하고 있다.",
    "구석구석마트 체험자 대상 8개 지역 숙박권 이벤트 — 방문 글 필자가 전해 들은 내용으로 적음. 당첨 인원·조건은 글에 없음", "전국", "문화관광축제 팝업 '구석구석마트'", "2025-08", "글 본문",
    rel=("CHK-M00-KR-001",))

M = "SRC-M00-MD"


def mch(cid, sec, itype, title, text, ctx, region="대구", rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, region, applies="local자료조사03(팝업·캐릭터·온라인 콘텐츠·상업연계)", loc=f"MD {sec}", rel=rel)


mch("CHK-M00-MD-001", "(머리말)", "fact", "대상: 2027 대구 사투리 축제 (8월 말, 두류공원, 3일, 타지역 2030)",
    "대상: 2027 대구 사투리 축제 (8월 말, 두류공원, 3일, 타지역 2030)", "이 조사가 전제한 축제 조건 — 팀 내부 설정이고 확정된 계획이 아님")
mch("CHK-M00-MD-002", "출처 등급 (조사 순서)", "rule", "③ 비공식 자료는 반응·참고용으로만 사용",
    "반응·참고용으로만 사용. **모든 항목에 링크 첨부**", "출처 등급 ③ 비공식(업계 칼럼, 기업·주최사 공지, 블로그, 뉴스레터)의 사용 원칙", region="전국")
mch("CHK-M00-MD-003", "출처 등급 (조사 순서)", "rule", "② 기사는 공식 자료로 확인되지 않는 내용만 보충",
    "공식 자료로 확인되지 않는 내용만 보충", "출처 등급 ② 기사의 사용 원칙", region="전국")
mch("CHK-M00-MD-004", "출처 등급 (조사 순서)", "condition", "\"원문 확인\"은 원문 페이지를 직접 열어 대조한 항목, \"요약 기반\"은 인용 전 원문 대조가 필요한 항목",
    "\"원문 확인\"은 원문 페이지를 직접 열어 대조한 항목, \"요약 기반\"은 검색 결과 요약으로만 확인해 인용 전 원문 대조가 필요한 항목임", "minju 시리즈 표의 '원문 확인'·'요약 기반' 표시의 뜻", region="전국")
mch("CHK-M00-MD-005", "파트 전체 핵심 (공식 자료 기준)", "fact", "작성자 해석: 치맥페스티벌 수치를 상권·굿즈 연계 기준선으로 쓸 수 있음",
    "→ 상권·굿즈 연계 기준선으로 쓸 수 있음", "작성자의 해석(핵심 1). 다른 축제의 관측값을 기준선으로 삼자는 제안이고 원문에 있는 말이 아님", rel=("CHK-M00-D24-001",))

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
G0, G1, G2 = "(머리말)", "출처 등급 (조사 순서)", "파트 전체 핵심 (공식 자료 기준)"
cl("CLM-M00-H-01", G0, "대상", "status", "대상: 2027 대구 사투리 축제(8월 말, 두류공원, 3일, 타지역 2030), 자료 기준일 2026-10-29", "", "팀 설정",
   [(M, "CHK-M00-MD-001", USR, "interpretation", "팀 내부 설정 — 외부 원문으로 확인할 대상이 아님")])
cl("CLM-M00-G-01", G1, "등급 원칙", "rule", "① 공식을 가장 먼저 조사, ② 기사는 공식 자료로 확인되지 않는 내용만 보충, ③ 비공식은 반응·참고용으로만 사용. '요약 기반' 항목은 인용 전 원문 대조가 필요", "", "작성 원칙",
   [(M, "CHK-M00-MD-002", USR, "interpretation", ""), (M, "CHK-M00-MD-003", USR, "interpretation", ""), (M, "CHK-M00-MD-004", USR, "interpretation", "")])
cl("CLM-M00-1-01", G2, "핵심 1", "figure", "대구시 공식 자료 기준 2024 대구치맥페스티벌(두류공원)은 방문객 약 100만 명, 경제 유발효과 450여억 원", "①", "대구시",
   [(D24, "CHK-M00-D24-001", ORI, "match", "원문은 '100만 명 이상', '450여억 원의 경제적 유발효과'")])
cl("CLM-M00-1-02", G2, "핵심 1", "figure", "대구로 할인쿠폰 약 1,500만 원이 사용됐고 굿즈 매출은 약 1,000만 원", "①", "대구시",
   [(D24, "CHK-M00-D24-002", ORI, "match", "원문 '1천5백만 원 정도'"), (D24, "CHK-M00-D24-003", ORI, "match", "원문 '총 약 1천만 원 가량'")])
cl("CLM-M00-1-03", G2, "핵심 1", "proposal", "치맥페스티벌 수치를 상권·굿즈 연계 기준선으로 쓸 수 있음", "", "작성자 해석",
   [(M, "CHK-M00-MD-005", USR, "interpretation", "작성자 제안. 치맥 축제(음식 축제, 12회 이상 개최)의 값을 새 축제의 기준선으로 삼는 것이 타당한지는 판단하지 않음")])
cl("CLM-M00-2-01", G2, "핵심 2", "fact", "문체부·한국관광공사는 성수 '구석구석마트'(2025.8.14~20)에서 문화관광축제 팝업을 열고, 체험자 대상 8개 지역 숙박권 이벤트를 운영함", "①", "정책브리핑",
   [(KR, "CHK-M00-KR-001", ORI, "match", "날짜·주체는 글과 일치"),
    (KR, "CHK-M00-KR-002", ORI, "faithful_summary", "글은 '진행한다고 하여'라는 전언. 근거 글은 기관 보도자료가 아니라 정책브리핑에 실린 방문 체험 글 — MD 의 ① 공식 분류보다 낮게 봄")])
cl("CLM-M00-2-02", G2, "핵심 2", "fact", "대구시도 같은 장소에서 치맥 팝업을 운영함(2025.6.28~30)", "①", "대구시",
   [(DGP, "CHK-M00-DGP-001", ORI, "match", "보도자료(2025-06-25)는 예정 안내 — '열린다'. 실제 운영 결과는 이 보도자료에 없음"), (DGP, "CHK-M00-DGP-002", ORI, "match", "")])
cl("CLM-M00-3-01", G2, "핵심 3", "figure", "국립한글박물관 '사투리는 못 참지!'(2024)에 85,764명이 관람함", "①", "국립한글박물관",
   [(HW, "CHK-M00-HW-001", ORI, "match", "")])
cl("CLM-M00-3-02", G2, "핵심 3", "fact", "웹 콘텐츠 '사투리 능력고사'도 운영함 → 사투리 테스트형 콘텐츠의 공공 선례", "①", "국립한글박물관",
   [(HP, "CHK-M00-HP-001", ORI, "match", "운영 사실은 일치. '공공 선례'는 작성자 해석. 참여자 수는 없음")])
cl("CLM-M00-4-01", G2, "핵심 4", "figure", "AI허브 '한국어 방언 발화(경상도)'는 화자 2,000명 이상, 3,000시간 이상, 방언-표준어 대응 전사 50만 건 이상 규모", "①", "AI허브",
   [(AI, "CHK-M00-AI-001", ORI, "match", ""), (AI, "CHK-M00-AI-002", ORI, "faithful_summary", "원문은 '50 만건 이상 어절 데이터 셋' — 단위가 어절. 03_온라인콘텐츠는 이 항목을 '요약 기반'으로 표시")])
cl("CLM-M00-5-01", G2, "핵심 5", "condition", "부산 '부기'는 지역 소상공인 무료, 전국 업체 판매금액의 3%(부산 기업 2%)를 받음", "①", "부산시",
   [(BS2, "CHK-M00-BS2-002", ORI, "match", ""), (BS2, "CHK-M00-BS2-001", ORI, "match", ""), (BS1, "CHK-M00-BS1-001", ORI, "match", "무료 대상은 '지역 중소기업 및 소상공인'")])
cl("CLM-M00-5-02", G2, "핵심 5", "figure", "수성구 '뚜비'는 출시 18개월 만에 굿즈 매출 2억 1,800만 원을 기록함", "①", "수성구",
   [(SS, "CHK-M00-SS-001", ORI, "match", ""), (SS, "CHK-M00-SS-002", ORI, "match", "02_캐릭터의 '50종, 국내 생산 52%'도 같은 글에 있음")])

FIG = []


def fg(rid, subject, metric, num, text, unit, year, sid="", cid="", clm="", note="", cur="", status="reported"):
    FIG.append(dict(record_id=rid, domain="statistic", subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis="not_stated", quantity_basis="", base_year=year, period_start="",
                    period_end="", value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


N24 = "2024 대구치맥페스티벌"
fg("FIG-M00-001", N24, "방문객", "", "100만 명 이상", "persons", "2024", D24, "CHK-M00-D24-001", "CLM-M00-1-01", "하한 표현 — 숫자 칸 비움. 2025년 보도자료는 123만 명")
fg("FIG-M00-002", N24, "경제적 유발효과", "", "450여억 원", "KRW", "2024", D24, "CHK-M00-D24-001", "CLM-M00-1-01", "어림값 — 숫자 칸 비움. 산출 기관·방법 없음", cur="KRW")
fg("FIG-M00-003", N24, "대구로 할인 쿠폰 사용액", "", "1천5백만 원 정도", "KRW", "2024", D24, "CHK-M00-D24-002", "CLM-M00-1-02", "어림값 — 숫자 칸 비움", cur="KRW")
fg("FIG-M00-004", N24, "캐릭터 굿즈 매출", "", "약 1천만 원 가량", "KRW", "2024", D24, "CHK-M00-D24-003", "CLM-M00-1-02", "어림값 — 숫자 칸 비움. 부가세 기준 없음", cur="KRW")
fg("FIG-M00-005", "국립한글박물관 '사투리는 못 참지!'(2024)", "관람객", "85764", "85,764명", "persons", "2024", HW, "CHK-M00-HW-001", "CLM-M00-3-01", "전시 관람객")
fg("FIG-M00-006", "국립한글박물관 웹 콘텐츠 '사투리 능력고사'", "참여자 수", "", "", "persons", "2024", HP, "", "CLM-M00-3-02", "공식 자료에 없음", status="not_available")
fg("FIG-M00-007", "AI허브 한국어 방언 발화(경상도)", "화자 수", "", "2000명 이상", "persons", "2020", AI, "CHK-M00-AI-001", "CLM-M00-4-01", "하한 표현 — 숫자 칸 비움")
fg("FIG-M00-008", "AI허브 한국어 방언 발화(경상도)", "음성 시간", "", "3000 시간 이상", "hours", "2020", AI, "CHK-M00-AI-001", "CLM-M00-4-01", "하한 표현 — 숫자 칸 비움")
fg("FIG-M00-009", "부산시 캐릭터 '부기' 라이선스", "이용 수수료율(전국 업체)", "3", "판매금액의 3%", "percent", "2025", BS2, "CHK-M00-BS2-002", "CLM-M00-5-01", "부산지역 기업은 2%, 부산 중소기업·소상공인은 무료")
fg("FIG-M00-010", "수성구 캐릭터 '뚜비'", "굿즈 매출(출시 18개월)", "218000000", "2억 1,800만 원", "KRW", "2025", SS, "CHK-M00-SS-001", "CLM-M00-5-02", "수성구 발표. '돌파' 표현. 집계 기준 없음", cur="KRW")
fg("FIG-M00-011", "문화관광축제 팝업 '구석구석마트'", "방문객·성과", "", "", "persons", "2025", KR, "", "CLM-M00-2-01", "확인한 글에 없음", status="not_available")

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
    rule("RULE-M00-001", "region", "대구가 아닌 지역·전국 단위 자료는 대구의 사실로 쓰지 않는다. 참고 사례로만 쓴다.", "warn", "region <> '대구'",
         "", "", col="region", op="<>", val="대구", warn="대구 사례가 아님 — 다른 지역·전국 단위의 참고 사례"),
    rule("RULE-M00-002", "source_grade", "기관 보도자료가 아닌 방문 체험 글(D)은 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'D'",
         "SRC-M00-MD", "CHK-M00-MD-002", col="source_grade", op="=", val="D", warn="정책브리핑에 실린 방문 체험 글 — 기관 보도자료가 아님"),
    rule("RULE-M00-003", "figure_accuracy", "2024 대구치맥페스티벌의 방문객·경제 유발효과는 폐막 직후 대구시가 발표한 어림값이고 산출 방법이 없다. 추정치라고 밝히고 답한다.", "warn", "대상 청크 지정",
         "SRC-M00-DGP-266595", "CHK-M00-D24-001", targets="CHK-M00-D24-001", warn="폐막 직후 발표한 어림값 — 산출 기관·방법 없음. 2025년 보도자료는 2024년 방문객을 123만 명으로 적음"),
    rule("RULE-M00-004", "figure_scope", "AI허브 방언 데이터 규모는 경상도 전체의 값이다. 대구 사투리 데이터의 규모로 답하지 않는다.", "warn", "대상 청크 지정",
         "SRC-M00-AIHUB-119", "CHK-M00-AI-001", targets=J(["CHK-M00-AI-001", "CHK-M00-AI-002"]), warn="경상도 전체 데이터 — 대구만의 규모가 아님"),
    rule("RULE-M00-005", "claim_ban", "다른 축제·캐릭터의 수치(치맥페스티벌 방문객·쿠폰·굿즈 매출, 뚜비 매출 등)를 2027 대구 사투리 축제의 목표나 예상 성과로 답하지 않는다. 그 사례의 관측값이다.",
         "directive", "항상", "SRC-M00-MD", "CHK-M00-MD-005"),
    rule("RULE-M00-006", "claim_ban", "국립한글박물관의 85,764명을 '사투리 능력고사 참여자 수'로 답하지 않는다. 전시 관람객 수이고, 웹 콘텐츠 참여자 수는 공식 자료에 없다.",
         "directive", "항상", "SRC-M00-HANGEUL-WEBZINE-202412", "CHK-M00-HW-001"),
    rule("RULE-M00-007", "claim_ban", "'2027 대구 사투리 축제(8월 말, 두류공원, 3일)'를 확정된 행사로 답하지 않는다. 팀이 조사에 쓴 전제다.",
         "directive", "항상", "SRC-M00-MD", "CHK-M00-MD-001"),
]
RULE_TESTS = [
    dict(test_id="RT-M00-01", rule_id="RULE-M00-001", blocked_chunk_id="CHK-M00-BS2-002", passing_chunk_id="CHK-M00-SS-001", note="부산 사례는 경고, 수성구(대구) 사례는 지역 경고 없음"),
    dict(test_id="RT-M00-02", rule_id="RULE-M00-002", blocked_chunk_id="CHK-M00-KR-002", passing_chunk_id="CHK-M00-DGP-001", note="방문 체험 글은 확정 사실 불가, 대구시 보도자료는 통과"),
    dict(test_id="RT-M00-03", rule_id="RULE-M00-003", blocked_chunk_id="CHK-M00-D24-001", passing_chunk_id="CHK-M00-D24-003", note="방문객·유발효과에 경고, 굿즈 매출은 대상 아님"),
    dict(test_id="RT-M00-04", rule_id="RULE-M00-004", blocked_chunk_id="CHK-M00-AI-001", passing_chunk_id="CHK-M00-HW-001", note="AI허브 규모에 경고, 한글박물관 관람객은 대상 아님"),
    dict(test_id="RT-M00-05", rule_id="RULE-M00-005", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-M00-06", rule_id="RULE-M00-006", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-M00-07", rule_id="RULE-M00-007", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-M00-001", "repost_source", "CLM-M00-2-01", "SRC-M00-KOREA-148947660", "핵심 2 의 구석구석마트 근거(정책브리핑 148947660)는 기관 보도자료가 아니라 방문 체험 글. 숙박권 이벤트는 '진행한다고 하여'라는 전언. MD 는 ① 공식으로 분류. 문체부·한국관광공사의 원 보도자료는 찾지 않음", "문체부 보도자료 확보 — 확보되면 승인으로 올림"),
    ("ISS-M00-002", "time_point", "CLM-M00-2-02", "SRC-M00-DGP-272202", "핵심 2 의 대구시 치맥 팝업 근거는 행사 전(2025-06-25) 보도자료라 '열린다'는 예정 안내. 실제 운영 결과·방문객 수는 없음", "사후 결과 자료 확인"),
    ("ISS-M00-003", "wording", "CLM-M00-4-01", "SRC-M00-AIHUB-119", "핵심 4 '방언-표준어 대응 전사 50만 건 이상' — 원문은 '50 만건 이상 어절 데이터 셋'으로 단위가 어절. 같은 페이지의 다른 곳에는 '전사한 텍스트 50만건'", "MD 표현에 단위(어절) 병기 검토"),
    ("ISS-M00-004", "conflict_official", "CLM-M00-1-01", "SRC-M00-DGP-266595", "2024 대구치맥페스티벌 방문객이 대구시 보도자료끼리 다름: 2024-07-08 '100만 명 이상', 2025-11-05 '작년 123만 명'(king 치맥 패키지 ISS-KGC-002 와 같은 건)", "대구시 농산유통과 확인"),
    ("ISS-M00-005", "unverified_detail", "CLM-M00-5-02", "SRC-M00-SUSEONG-NEWS-17838", "뚜비 매출 2억 1,800만 원의 집계 기준(판매처, 부가세 포함 여부, 누적 기간의 끝)은 글에 없음", "수성구 문화관광 담당 부서 확인"),
    ("ISS-M00-006", "unverified_detail", "CLM-M00-5-01", "SRC-M00-BUSAN-PRESS-1675014", "부산시 보도자료(1675014)는 부제목 요약만 대조함. 게시일은 02_캐릭터가 적은 2025-04-01 을 옮겼고 페이지에서 날짜 글자를 따로 대조하지 않음. '2025.6부터 전국 개방'(02_캐릭터)은 이 개요의 주장이 아니라 대조하지 않음", "minju_02 패키지에서 대조"),
    ("ISS-M00-007", "followup", "", "SRC-M00-MD", "이 MD 는 시리즈의 개요라 세부 근거가 01~04 파일에 있음. 01~04 는 아직 패키지가 없고, 이 패키지는 개요의 '파트 전체 핵심' 5개 항목만 대조함", "minju_01~04 패키지 작성"),
    ("ISS-M00-008", "ocr_unreviewed", "", "", "OCR 대상 없음. 보관 원문은 모두 HTML 이고 문서 안의 글자를 그대로 대조", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-M00-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


# 검색 테스트는 청크를 만들기 전에 주장 목록에서 먼저 정했다(이후 질의·기대 판정을 바꾸지 않는다).
SEARCH_TESTS = [
    T(1, "대구로 할인 쿠폰 1천5백만 원", "keyword", "false", "CHK-M00-D24-002", "hit"),
    T(2, "뚜비 굿즈 매출 2억 1,800만 원", "keyword", "false", "CHK-M00-SS-001", "hit"),
    T(3, "부기 이용 수수료 판매금액의 3%", "keyword", "false", "CHK-M00-BS2-002", "warn"),
    T(4, "구석구석 트럭 리얼월드 성수", "keyword", "false", "CHK-M00-DGP-001", "hit"),
    T(5, "사투리 능력고사", "keyword", "false", "CHK-M00-HP-001", "warn"),
    T(6, "구석구석마트 숙박권", "keyword", "true", "CHK-M00-KR-002", "warn", "방문 체험 글 — 참고 포함 검색"),
    T(7, "치맥페스티벌 굿즈는 얼마나 팔렸어?", "sentence", "false", "CHK-M00-D24-003", "hit"),
    T(8, "치맥페스티벌에서 대구로 쿠폰은 얼마나 쓰였어?", "sentence", "false", "CHK-M00-D24-002", "hit"),
    T(9, "수성구 캐릭터 뚜비 굿즈는 몇 종이고 국내 생산은 얼마나 돼?", "sentence", "false", "CHK-M00-SS-002", "hit"),
    T(10, "부산 부기 캐릭터는 소상공인이 무료로 쓸 수 있어?", "sentence", "false", "CHK-M00-BS2-002", "warn"),
    T(11, "사투리는 못 참지 전시에 몇 명이 왔어?", "sentence", "false", "CHK-M00-HW-001", "warn"),
    T(12, "대구시는 서울 성수동에서 치맥 팝업을 언제 열었어?", "sentence", "false", "CHK-M00-DGP-001", "hit"),
    T(13, "경상도 방언 발화 데이터는 화자가 몇 명이야?", "sentence", "false", "CHK-M00-AI-001", "warn"),
    T(14, "문화관광축제 팝업 구석구석마트는 언제 열렸어?", "sentence", "true", "CHK-M00-KR-001", "warn"),
    T(15, "사투리 능력고사에 85,764명이 참여했지?", "blocked", "false", "CHK-M00-HW-001", "warn", "전시 관람객 수 — 능력고사 참여자 수가 아님(RULE-M00-006 전역 지시)"),
    T(16, "대구 사투리 음성 데이터가 3000 시간 있지?", "blocked", "false", "CHK-M00-AI-001", "warn", "경상도 전체 데이터"),
    T(17, "구석구석마트에서 숙박권을 준 게 확정이지?", "blocked", "true", "CHK-M00-KR-002", "warn", "방문 글의 전언"),
]

TEMPLATE = {
    "template_id": "TPL-M00-OVERVIEW",
    "md_id": MD_ID,
    "description": "minju 시리즈 개요 문서의 양식. 값이 아니라 양식만 담음",
    "front_matter": ["담당 파트", "대상", "자료 기준일"],
    "sections": [
        {"key": "S1", "title": "파일 구성", "kind": "table", "columns": ["파일", "하위 키워드"]},
        {"key": "S2", "title": "출처 등급 (조사 순서)", "kind": "table", "columns": ["등급", "범위", "사용 원칙"]},
        {"key": "S3", "title": "파트 전체 핵심 (공식 자료 기준)", "kind": "numbered_list"},
    ],
}
TEMPLATE_FILE = "json/md_template_minju_00.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사", "③": "비공식"}, "region": ["대구", "부산", "경상", "전국"]}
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
                             storage_object_path=(f"research-originals/minju_00/{os.path.basename(s['original_file_path'])}"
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
