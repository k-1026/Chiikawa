# -*- coding: utf-8 -*-
"""kimseunghee_04_일상사용세대.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K04 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "K04"
ACCESSED = "2026-11-30"
VERSION = "v1"

MD_ID = "MD-K04"
MD_PATH = "local 리서치/kimseunghee_04_일상사용세대.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "13135eab62475beef25a68456db9d47a549d6192"
MD_BLOB = "66a3bd5f68001011ce9b170449d1fb7ac86de1b9"
MD_SOURCE_ID = "SRC-K04-MD"
MD_TITLE = "04. 일상 사용·세대별 변화"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main 13135ea, blob 66a3bd5. 원본은 originals/SRC-K04-MD.md"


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


R2020_URL = "https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=45&report_seq=1048"
R2020_PDF = "https://www.korean.go.kr/common/download.do?file_path=reportData&c_file_name=32b676ce-902d-4404-acf0-3f7e03e439a1.pdf"
SOURCES = [
    S("SRC-K04-MD", "04. 일상 사용·세대별 변화 (kimseunghee_04_일상사용세대.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·일반화 금지 규칙의 원본으로만 사용"),
    S("SRC-K04-NIKL-REPORT-2025", "2025년 국민의 언어 의식 조사 결과 보고서(PDF)", "국립국어원(연구책임자 이은빈, ㈜케이스탯리서치)", "official_attachment", "S",
      "https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=45&pageIndex=1&report_seq=1209&searchOrder=", "",
      "보고서 상세 '펴낸 때 2025'(월·일 없음)", "결과 보고서(F) 300쪽", "curl(K03 보관본 재사용)", "stored", "approved", OFF_R,
      "PDF 원본 보관. 표 3-17(문10 평소 가장 많이 사용하는 말, PDF 62쪽)과 영문 초록(PDF 7쪽) 대조. 거주 지역은 권역 단위(대구 단독 집계 없음)",
      attach="https://www.korean.go.kr/common/download.do?file_path=reportData&c_file_name=84ba99e1-6aac-4fb8-afa1-b5b68ab87dfa.pdf",
      period="조사 2025-09~2025-10", ext=".pdf"),
    S("SRC-K04-NIKL-REPORT-2020", "2020년 국민의 언어 의식 조사 결과보고서(PDF)", "국립국어원(연구책임자 김창영, ㈜케이스탯리서치)", "official_attachment", "S",
      R2020_URL, "", "보고서 상세 '펴낸 때 2020'(월·일 없음), 제출 2020년 12월", "결과보고서 334쪽(PDF)", "curl", "stored", "approved",
      "공공누리 제1유형(출처표시)", "표 3-21(문11 평소 가장 많이 사용하는 말) 대조. 2020 표에는 '경기 방언' 열이 없음(2025 표에는 있음)",
      attach=R2020_PDF, period="사업 기간 2020-02~2020-12", ext=".pdf"),
    S("SRC-K04-KCI-YJ62", "경북 지역 청년층의 방언 태도와 표준어 사용(KCI 상세, 『영주어문』 62)", "한국연구재단 KCI — 영주어문학회", "official_web", "A",
      "https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART003310657", "",
      "KCI '2026, vol.62'", "저자 이향원·하영우, pp.161-193", "curl(K03 보관본 재사용)", "stored", "approved", "학술 서지·초록 페이지",
      "초록: 조사 대상 '대구 지역 20대 대학생 38명'(영문 'born and raised in the Daegu area'). 41.3%·표2 수치는 초록에 없음(본문 유료·미확보)"),
    S("SRC-K04-KS-2026", "경북 방언 어두 폐쇄음 음향 특징의 세대별 변화 양상 연구", "KoreaScience(원 게재: 한국음성학회 『말소리와 음성과학』 18권 2호)",
      "official_web", "A", "https://www.koreascience.kr/article/JAKO202622461389591.page", "2026-06-30", "'Published : 2026.06.30'",
      "Vol.18 Issue 2, pp.13-25", "curl(K01 보관본 재사용)", "stored", "approved", "학술 서지·초록 페이지",
      "저자 서민정(류코쿠대학교). 초록에 화자 수·'대구' 없음"),
    S("SRC-K04-RISS-0105", "대구 방언 20대 화자의 단모음 실현 양상에 나타난 표준어 지향성의 성별적 차이", "RISS(한국교육학술정보원) — 한국어학회 『한국어학』 36",
      "official_web", "A", "https://www.riss.kr/search/detail/DetailView.do?p_mat_type=1a0202e37d52c72d&control_no=24674fb5773c4f1ae9810257f7042666", "",
      "RISS 'Vol.36 [2007]'(연도만)", "한국어학 36, pp.289-314", "curl(K01 보관본 재사용)", "stored", "pending", "학술 서지 페이지",
      "저자 장혜진·신지영. 보관 페이지에 초록·본문 없음(서지만) → 청크 없음. 내용은 국어 연감 2008 요약(SRC-K04-NIKL-YEONGAM-2008)으로 확인"),
    S("SRC-K04-EKSSS-PDF", "경북 방언 어두 폐쇄음 음향 특징의 세대별 변화 양상 연구(본문 PDF)", "한국음성학회 『말소리와 음성과학』 18권 2호", "official_attachment", "A",
      "https://www.eksss.org/archive/view_article?pid=pss-18-2-13", "2026-06-30", "학회지 'Accepted 14 June, 2026', 게재 2026-06-30",
      "Vol.18 No.2 (2026) pp.13-25", "aside + curl", "stored", "approved", "CC BY-NC 4.0 오픈 액세스(비상업 이용·재배포 허용)",
      "저자 서민정. 본문 2.1절·표 1: 대구시·경상북도에서 나고 자란 여성 화자 50명(1950~2000년대생)",
      attach="https://www.eksss.org/journal/pss/pss-18-2/pdf/pss-18-2-13.pdf", period="실험 2017·2018·2025", ext=".pdf"),
    S("SRC-K04-NIKL-YEONGAM-2008", "국어 연감 2008 — 국어 분야별 동향: 사회언어학(이정복, 2007년 연구 정리)", "국립국어원", "official_web", "S",
      "https://www.korean.go.kr/nkview/kyear/2008/2008_10.html", "", "국어 연감 2008년판(2007년도 동향), 페이지에 날짜 없음", "국어 연감 2008",
      "aside + curl", "stored", "approved", OFF_R, "장혜진·신지영(2007) 연구 설계·결과 요약(2차 정리 — 원 논문 본문 아님)"),
    S("SRC-K04-NIKL-DIVERSITY-2021", "2021년 세대별·지역별 언어 다양성 조사 결과 보고서(PDF)", "국립국어원(연구책임자 정승철)", "official_attachment", "S",
      "https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=45&report_seq=1088", "", "보고서 상세 '펴낸 때 2021'(월·일 없음)",
      "결과 보고서 174쪽(PDF)", "aside + curl", "stored", "approved", OFF_R, "조사 지점 선정 기준(11~12쪽): 특별시·광역시 제외 → 대구 지점 없음",
      attach="https://www.korean.go.kr/common/download.do?file_path=reportData&c_file_name=66b30406-0208-4bbc-87fc-7976e34478c8.pdf", ext=".pdf"),
    NEWS("SRC-K04-NEWS-IM-20260323", "[데이터로 보는 세상] '의리 지킨데이' 경북 청년 사투리 자부심", "매일신문", "https://www.imaeil.com/page/view/2026032316350730753",
         "2026-04-03", "'입력 2026-04-03'(URL 숫자 20260323)", "im_20260323.html", "2ced3e484965645e5c301168b1dc757bf5b944d7b919f1dde08deccd69c478e4", "MD 04-01 출처"),
    NEWS("SRC-K04-NEWS-IM-20261008", "[한글날 100주년] \"우리하이\" \"뻐뜩하면\"…경상도 사투리 쓰는 20대 고작 16%뿐", "매일신문(정두나 기자)",
         "https://www.imaeil.com/page/view/2026100612314981820", "2026-10-08", "'입력 2026-10-08 14:58:14 수정 2026-10-08 19:18:30'",
         "im_20261006.html", "d60bfe9477b23a89408d0145d2a0d26791da1163d3a8cf3b0e04d412e4205226", "MD 04-05 출처"),
    NEWS("SRC-K04-NEWS-NSIS-20260127", "국민 80% \"국어에서 가장 중요한 건 말하기\"…", "뉴시스", "https://www.newsis.com/view/NISX20260127_0003491289",
         "2026-01-27", "'등록 2026.01.27 10:26'", "nsis_20260127.html", "459eda254a197de8092b67f9004ba249e81c204b9629edf07ab7bdb4bc94df8a", "MD 04-04 출처"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "기사 본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


R25, R20 = "SRC-K04-NIKL-REPORT-2025", "SRC-K04-NIKL-REPORT-2020"
H25 = "구 분 사 례 수 표준어 경상 방언 전라 방언 충청 방언 경기 방언 강원 방언 제주 방언 북한 방언"
H20 = "구분 사례 수 표준어 경상 방언 전라 방언 충청 방언 강원 방언 제주 방언 북한 방언"
T25 = "표 3-17 평소 가장 많이 사용하는 말(문10, 단위 %)"
T20 = "표 3-21 평소 가장 많이 사용하는 말(문11, 단위 %)"


def row25(cid, title, row, ctx, region="전국", applies="전국 만 20~69세", rel=()):
    ch(cid, R25, "Ⅲ. 표준어와 지역 방언", T25, "table_row", "figure", title, H25 + "\n" + row,
       "2025 국민의 언어 의식 조사 '평소에 가장 많이 사용하는 말'(문10). 표의 '대20'은 20대(PDF 글자 추출 순서). " + ctx,
       region, applies=applies, period="2025", loc="결과 보고서 표 3-17(PDF 62쪽)", rel=rel)


def row20(cid, title, row, ctx, region="전국", applies="전국 만 20~69세", rel=()):
    ch(cid, R20, "Ⅲ. 조사 결과 분석", T20, "table_row", "figure", title, H20 + "\n" + row,
       "2020 국민의 언어 의식 조사 '평소에 가장 많이 사용하는 말'(문11). 2020 표에는 경기 방언 열 없음. " + ctx,
       region, applies=applies, period="2020", loc="결과보고서 표 3-21(PDF 70쪽)", rel=rel)


ch("CHK-K04-R25-Q", R25, "Ⅲ. 표준어와 지역 방언", "문10", "sentence", "condition", "2025 문항: 평소 가장 많이 사용하는 말",
   "문10 다음 중 귀하가 평소에 가장 많이 사용하는 말은 무엇입니까?", "2025 조사 문10 — 2020 조사 문11과 같은 문장(같은 문항)", "전국",
   applies="전국 만 20~69세", period="2025", loc="결과 보고서 61쪽", rel=("CHK-K04-R20-Q", "CHK-K04-R25-T"))
ch("CHK-K04-R25-S", R25, "Abstract", "조사 개요", "sentence", "condition", "2025 언어 의식 조사 표본 5,000명",
   "The survey was administered through face-to-face household interviews with a nationwide sample of 5,000 adults aged 20 to 69.",
   "2025 국민의 언어 의식 조사: 전국 만 20~69세 5,000명 가구 방문 면접", "전국", applies="전국 만 20~69세", period="2025",
   loc="결과 보고서 영문 초록(PDF 7쪽)", rel=("CHK-K04-R25-T",))
ch("CHK-K04-R25-002", R25, "Abstract", "주요 결과", "sentence", "figure", "지역 방언 유지·보존 찬성 59.2%",
   "A total of 59.2% of respondents believe that regional dialects should be maintained and preserved.",
   "2025 국민의 언어 의식 조사: 지역 방언을 유지·존속해야 한다 59.2%(전국, 대구 분리 아님)", "전국", applies="전국 만 20~69세",
   period="2025", loc="결과 보고서 영문 초록(PDF 7쪽)")
row25("CHK-K04-R25-T", "2025 전체: 표준어 54.7%, 경상 방언 21.4%", "전 체 (5,000) 54.7 21.4 9.8 6.0 5.2 2.2 0.6 0.0",
      "전체 응답자 중 경상 방언을 고른 비율 21.4%", rel=("CHK-K04-R20-T",))
row25("CHK-K04-R25-20", "2025 20대: 표준어 68.2%, 경상 방언 16.4%", "대20 (785) 68.2 16.4 6.9 2.3 5.3 0.9 0.1 0.0",
      "20대 응답자 중 경상 방언 16.4%(전국 20대 기준 — 경상권 20대 아님)", applies="전국 20대 785명", rel=("CHK-K04-R20-20",))
row25("CHK-K04-R25-30", "2025 30대: 표준어 64.4%, 경상 방언 17.8%", "대30 (881) 64.4 17.8 6.8 2.6 6.2 1.5 0.6 0.0",
      "30대 응답자 중 경상 방언 17.8%(기사는 17%)", applies="전국 30대 881명", rel=("CHK-K04-R20-30",))
row25("CHK-K04-R25-60", "2025 60대: 표준어 37.8%, 경상 방언 27.9%", "대60 (1,110) 37.8 27.9 12.9 11.2 5.5 3.8 0.7 0.1",
      "60대 응답자 중 경상 방언 27.9% — 나이가 많을수록 경상 방언 비율이 높음", applies="전국 60대 1,110명", rel=("CHK-K04-R20-60",))
row25("CHK-K04-R25-GS", "2025 경상권 거주자: 경상 방언 77.0%", "경상권 (1,208) 20.1 77.0 0.9 0.3 1.2 0.1 0.3 0.1",
      "경상권 거주자 1,208명 중 경상 방언 77.0% — 대구 단독 집계 아님", region="경상", applies="경상권 거주자 1,208명", rel=("CHK-K04-R20-GS",))
ch("CHK-K04-R20-Q", R20, "Ⅲ. 조사 결과 분석", "문11", "sentence", "condition", "2020 문항: 평소 가장 많이 사용하는 말",
   "문11 다음 중 귀하가 평소에 가장 많이 사용하는 말은 무엇입니까?", "2020 조사 문11 — 2025 조사 문10과 같은 문장", "전국",
   applies="전국 만 20~69세", period="2020", loc="결과보고서 69쪽", rel=("CHK-K04-R25-Q",))
ch("CHK-K04-R20-S", R20, "영문 초록", "조사 개요", "sentence", "condition", "2020 언어 의식 조사 표본 5,000명",
   "conducted using home-visit method with the sample of 5,000 Korean people between 20 year-old and 69 year-old respondents.",
   "2020 국민의 언어 의식 조사: 만 20~69세 5,000명 가구 방문", "전국", applies="전국 만 20~69세", period="2020", loc="결과보고서 영문 초록")
row20("CHK-K04-R20-T", "2020 전체: 표준어 56.7%, 경상 방언 22.5%", "전 체[ ] (5,000) 56.7 22.5 10.3 7.1 2.6 0.7 0.0",
      "전체 응답자 중 경상 방언 22.5% → 2025년 21.4%", rel=("CHK-K04-R25-T",))
row20("CHK-K04-R20-20", "2020 20대: 표준어 68.4%, 경상 방언 18.7%", "대20 (929) 68.4 18.7 6.9 4.0 1.6 0.5 0.0",
      "20대 경상 방언 18.7% → 2025년 16.4%", applies="전국 20대 929명", rel=("CHK-K04-R25-20",))
row20("CHK-K04-R20-30", "2020 30대: 표준어 64.8%, 경상 방언 19.5%", "대30 (960) 64.8 19.5 8.1 5.3 1.8 0.6 0.0",
      "30대 경상 방언 19.5% → 2025년 17.8%", applies="전국 30대 960명", rel=("CHK-K04-R25-30",))
row20("CHK-K04-R20-60", "2020 60대: 표준어 40.4%, 경상 방언 28.3%", "대60 (863) 40.4 28.3 13.7 11.8 5.0 0.8 0.0",
      "60대 경상 방언 28.3% → 2025년 27.9%", applies="전국 60대 863명", rel=("CHK-K04-R25-60",))
row20("CHK-K04-R20-GS", "2020 경상권 거주자: 경상 방언 81.4%", "경상권 (1,233) 17.3 81.4 0.8 0.2 0.3 0.0 0.0",
      "경상권 거주자 경상 방언 81.4% → 2025년 77.0% — 대구 단독 집계 아님", region="경상", applies="경상권 거주자 1,233명", rel=("CHK-K04-R25-GS",))

YJ = "SRC-K04-KCI-YJ62"
ch("CHK-K04-YJ62-001", YJ, "초록(국문)", "연구 방법", "sentence", "condition", "청년층 방언 연구의 실제 표본(대구 대학생 38명)",
   "이를 위해 대구 지역 20대 대학생 38명을 대상으로 본인 및 동일 세대의 언어 인식과 부모 세대와의 차이에 대한 설문 조사를 실시하였다.",
   "이향원·하영우(2026) 『영주어문』 62: 표본은 대구 지역 20대 대학생 38명. 매일신문은 '경북 청년'으로 보도", "대구",
   applies="대구 지역 20대 대학생 38명", period="2026", loc="KCI 초록(국문)", rel=("CHK-K04-YJ62-004",))
ch("CHK-K04-YJ62-002", YJ, "초록(국문)", "연구 결과", "sentence", "fact", "주요 사용 방언형은 억양·음높이(운율)",
   "주요 사용 방언형은 억양과 음높이 등 운율적 요소가 두드러졌는데, 특히 억양은 경북 방언의 세대 공통 특징이자 표준어화에 대한 저항성이 강한 요소였다.",
   "대구 출신 20대 대학생이 많이 쓰는 사투리 요소: 억양·음높이. 억양은 표준어화에 잘 안 바뀜", "대구",
   applies="대구 지역 20대 대학생 38명", period="2026", loc="KCI 초록(국문)", rel=("CHK-K04-YJ62-001",))
ch("CHK-K04-YJ62-003", YJ, "초록(국문)", "연구 결과", "sentence", "fact", "타 방언권 청년보다 높은 방언 사용률",
   "연구 결과, 경북 청년층은 타 방언권의 젊은 세대에 비해 현저히 높은 방언 사용률을 보였으며, 자기 방언에 대한 자부심과 긍정 인식이 매우 강한 것으로 나타났다.",
   "논문은 '경북 청년층'이라 부르지만 표본은 대구 대학생 38명", "대구", applies="대구 지역 20대 대학생 38명", period="2026",
   loc="KCI 초록(국문)", rel=("CHK-K04-YJ62-001",))
ch("CHK-K04-YJ62-004", YJ, "Abstract", "Method", "sentence", "condition", "표본: 대구에서 나고 자란 20대 대학생 38명",
   "To this end, a survey was conducted among 38 university students in their 20s born and raised in the Daegu area",
   "영문 초록: 대구 지역 출신(나고 자란) 대학생 38명", "대구", applies="대구 출신 20대 대학생 38명", period="2026", loc="KCI 초록(영문)",
   rel=("CHK-K04-YJ62-001",))
KS = "SRC-K04-KS-2026"
ch("CHK-K04-KS-001", KS, "초록(국문)", "연구 목적", "sentence", "condition", "1950~2000년대생 세대 비교",
   "이에 본 연구에서는 1950년대생부터 2000년대생까지 연속된 세대를 대상으로 하여, 경북 방언 어두 폐쇄음의 음향 특징이 세대에 따라 어떻게 변해 왔는지를 밝히는 것을 목적으로 한다.",
   "서민정(2026) 『말소리와 음성과학』 18(2): 경북 방언 화자 1950년대생~2000년대생 비교. 화자 수는 초록에 없음", "경북",
   applies="경북 방언 화자(1950~2000년대생)", period="2026", loc="KoreaScience 초록(국문)", rel=("CHK-K04-KS-002",))
ch("CHK-K04-KS-002", KS, "초록(국문)", "연구 결과", "sentence", "fact", "젊을수록 평음 VOT가 격음에 가까워짐",
   "본 연구의 결과, VOT의 경우, 세대가 젊을수록 평음의 VOT가 길어져 평음과 격음의 VOT가 근접하는 변화를 확인할 수 있었다.",
   "경북 방언 젊은 세대: 평음·격음 구별 방식이 바뀌는 중(발음 변화)", "경북", applies="경북 방언 화자", period="2026",
   loc="KoreaScience 초록(국문)", rel=("CHK-K04-KS-001", "CHK-K04-KS-003"))
ch("CHK-K04-KS-003", KS, "초록(국문)", "선행 연구", "sentence", "fact", "경상도 방언도 서울 방언과 같은 방향으로 변함(선행 연구)",
   "즉, 서울 방언과 마찬가지로 세대가 젊을수록 평음과 격음의 VOT의 차이는 감소하고, 폐쇄음에 따른 F0의 차이는 증가하는 경향을 보인다는 것이다.",
   "초록이 정리한 선행 연구 결과(경상도 방언) — 서울 방언과 비슷한 방향의 변화", "경상", applies="경상도 방언 화자", loc="KoreaScience 초록(국문)",
   rel=("CHK-K04-KS-002",))

EK, YG, DV = "SRC-K04-EKSSS-PDF", "SRC-K04-NIKL-YEONGAM-2008", "SRC-K04-NIKL-DIVERSITY-2021"
ch("CHK-K04-EK-001", EK, "2. 발화 실험", "2.1 실험 참가자", "sentence", "condition", "화자: 대구·경북에서 나고 자란 여성",
   "발화 실험 참가자들은 모두 대구시 및 경상북도에서 태어나 자란 경북 방언 여성 모어 화자이다.",
   "서민정(2026) 실험 화자 — 대구시·경북 출신 여성만(대구·경북 인원 구분 없음)", "대구·경북", applies="대구·경북 출신 여성 화자",
   period="2026", loc="본문 2.1절(학회지 15쪽)", rel=("CHK-K04-EK-002", "CHK-K04-KS-001"))
ch("CHK-K04-EK-002", EK, "2. 발화 실험", "표 1 세대별 실험 참가자(명)", "table_row", "figure", "세대별 화자 수 합계 50명",
   "1950s 1960s 1970s 1980s 1990s 2000s 합계\n8 6 7 7 12 10 50",
   "표 1 세대별 실험 참가자(명): 1950년대생 8, 1960년대생 6, 1970년대생 7, 1980년대생 7, 1990년대생 12, 2000년대생 10, 합계 50", "대구·경북",
   applies="대구·경북 출신 여성 화자 50명", period="2026", loc="본문 표 1(학회지 15쪽)", rel=("CHK-K04-EK-001", "CHK-K04-EK-003"))
ch("CHK-K04-EK-003", EK, "2. 발화 실험", "2.1 실험 시기", "sentence", "condition", "실험 시기 2017·2018년, 2025년",
   "실험1과 실험2는 2017년 및 2018년에 1950년대생부터 1990년대생까지를 대상으로 실시하였고, 실험3은 2025년에 2000년대생을 대상으로 실시하였다.",
   "녹음 시기가 세대마다 다름(2000년대생만 2025년)", "대구·경북", period="2017~2025", loc="본문 2.1절(학회지 15쪽)", rel=("CHK-K04-EK-002",))
ch("CHK-K04-YG-001", YG, "2. 사회적 요인과 변이", "장혜진·신지영(2007) 요약", "sentence", "condition", "2007 단모음 연구의 가설(성별 차이)",
   "앞 논문에서는 표준어 지향성의 성별 차이 때문에 대구 방언 20대 여성 화자의 단모음이 20대 남성의 단모음보다 서울 방언의 단모음에 훨씬 더 가까울 것이라는 가설을 검증하고자 하였다.",
   "국어 연감 2008(국립국어원)이 정리한 장혜진·신지영(2007) — 원 논문 본문 아님", "대구", applies="대구 방언 20대 화자", period="2007",
   loc="국어 연감 2008 사회언어학", rel=("CHK-K04-YG-002", "CHK-K04-YG-003"))
ch("CHK-K04-YG-002", YG, "2. 사회적 요인과 변이", "장혜진·신지영(2007) 요약", "sentence", "fact", "대구 40대·20대 남녀 비교: 여성이 세대 차이 큼",
   "이를 위해 먼저 대구 방언 40대 남녀와 20대 남녀 40명의 발화 자료를 분석하여 세대 간 차이를 분석한 결과 여성 화자들이 세대 차이를 크게 나타낸 것으로 나왔다.",
   "화자: 대구 방언 40대·20대 남녀 40명(남녀 각 인원은 연감에 없음)", "대구", applies="대구 방언 40대·20대 남녀 40명", period="2007",
   loc="국어 연감 2008 사회언어학", rel=("CHK-K04-YG-001",))
ch("CHK-K04-YG-003", YG, "2. 사회적 요인과 변이", "장혜진·신지영(2007) 요약", "sentence", "fact", "대구 20대 여성이 서울 방언 단모음에 더 가까움",
   "두 실험 결과를 종합할 때 대구 20대 여성 화자들이 서울 방언의 단모음 실현 양상과 더 유사하게 나타났음을 기술하였다.",
   "대구 20대 여성이 남성보다 표준어(서울 방언) 쪽으로 더 바뀜 — 2007년 연구", "대구", applies="대구 방언 20대 화자", period="2007",
   loc="국어 연감 2008 사회언어학", rel=("CHK-K04-YG-001", "CHK-K04-YG-002"))
ch("CHK-K04-DV-001", DV, "제2장 5개년 계획", "조사 지점 선정 기준", "rule", "condition", "세대별 지역어 조사는 광역시 제외",
   "① 거대도시 제외\n- 여러 지역어가 혼재한 특별시·광역시 제외",
   "국립국어원 세대별·지역별 언어 다양성 조사(80대·50대·20대): 대구 같은 광역시는 조사 지점에서 뺌 → 대구 세대별 자료 없음", "전국",
   applies="국립국어원 세대별·지역별 언어 다양성 조사", period="2021~", loc="결과 보고서 11쪽", rel=("CHK-K04-DV-002",))
ch("CHK-K04-DV-002", DV, "제2장 5개년 계획", "조사 지점 선정 참고", "sentence", "condition", "제외된 광역시 목록에 대구 포함",
   "특별시·광역시: 서울(1,000만), 부산(340만), 인천(290만), 대구(240만), 대전",
   "제외 대상 특별시·광역시 목록에 대구(240만) 포함", "전국", period="2021", loc="결과 보고서 12쪽 참고", rel=("CHK-K04-DV-001",))

IM3, IM10 = "SRC-K04-NEWS-IM-20260323", "SRC-K04-NEWS-IM-20261008"
nch("CHK-K04-IM0323-001", IM3, "언어 스위치 문단", "figure", "기사: 상황별 방언 사용(부모·고향 친구 41.3%, 교수 0%)",
    "부모나 고향 친구와 있을 때는 방언 사용이 각각 41.3%로 크게 늘어나지만, 교수(0%)나 아르바이트(2.7%) 등 격식 있는 자리에서는 방언 사용이 압도적으로 낮아졌다.",
    "매일신문 보도(기사 표현 '경북 청년'). 논문 본문 미확보로 수치 원문 미대조. 표본은 대구 대학생 38명", "경북", rel=("CHK-K04-YJ62-001",))
nch("CHK-K04-IM0323-002", IM3, "기사 표2", "figure", "기사 표2: 청년층이 많이 사용하는 사투리 요소",
    "표2) 청년층이 많이 사용하는 사투리\n억양 24.6%\n어미 23.8%\n음높이 18.9%\n말 빠르기 16.4%\n단어 12.2%\n발음 4.1%",
    "기사 표: 억양 24.6, 어미 23.8, 음높이 18.9, 말 빠르기 16.4, 단어 12.2, 발음 4.1(%)", "경북", rel=("CHK-K04-IM0323-003", "CHK-K04-YJ62-002"))
nch("CHK-K04-IM0323-003", IM3, "억양 문단", "figure", "기사 본문: 억양·음높이를 가장 많이 사용",
    "경북 청년들은 가장 많이 사용하는 방언 요소로 억양(24.6%)과 음높이(18.9%)를 꼽았다.",
    "기사 본문은 억양·음높이를 꼽지만 표2에서 2위는 어미(23.8%)", "경북", rel=("CHK-K04-IM0323-002",))
nch("CHK-K04-IM0323-004", IM3, "연구 인용 문단", "fact", "기사: 같은 연구(영주어문학회)를 인용",
    "이 같은 정서는 영주어문학회가 올해 발행한 '경북 지역 청년층의 방언 태도와 표준어 사용' 연구에서도 확인됐다.",
    "04-01 상황별 비율과 03-02 자가평가 70.4점은 이 한 연구에서 나옴", "경북", rel=("CHK-K04-IM0323-001",))
nch("CHK-K04-IM1008-001", IM10, "조사 인용 문단", "figure", "기사: 경상 방언 22.5% → 21.4%",
    "평소 가장 많이 사용하는 말로 경상 방언을 뽑은 이는 22.5%에서 21.4%로 소폭 감소했다.",
    "원문: 2020 표 3-21(22.5%), 2025 표 3-17(21.4%) — 같은 문항", "전국", rel=("CHK-K04-R20-T", "CHK-K04-R25-T"))
nch("CHK-K04-IM1008-002", IM10, "젊은 층 문단", "figure", "기사: 경상 방언 사용 20대 16%, 30대 17%",
    "이에 반해 경상 방언을 사용한다는 20대와 30대는 각각 16%, 17%에 불과했다.",
    "원표는 20대 16.4%, 30대 17.8%(반올림하면 18%) — 전국 20·30대 기준", "전국", rel=("CHK-K04-R25-20", "CHK-K04-R25-30"))
nch("CHK-K04-IM1008-003", IM10, "조사 인용 문단", "fact", "기사: 2020년 대비 방언 이용 비율 감소",
    "지난해 발표된 국민의 언어 의식 조사 결과에 따르면, 지난 2020년과 비교했을 때 방언 이용 비율이 줄어들었다.",
    "기사가 인용한 조사: 2025 국민의 언어 의식 조사(2026-01 발표)", "전국", rel=("CHK-K04-IM1008-001",))
nch("CHK-K04-NSIS-001", "SRC-K04-NEWS-NSIS-20260127", "방언 문단", "figure", "기사: 방언 유지 59.2%",
    "지역 방언의 유지·존속 필요성에 대해 '유지해야 한다'는 응답은 59.2%로 과반을 기록했다.", "뉴시스 보도(원 보고서는 CHK-K04-R25-002)", "전국",
    rel=("CHK-K04-R25-002",))

M = "SRC-K04-MD"


def mch(cid, sec, itype, title, text, ctx, rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, "대구", applies="사투리 조사 04(일상 사용·세대)", loc=f"MD {sec}", rel=rel)


mch("CHK-K04-MD-001", "3. 판정", "rule", "경북 자료를 대구 사실로 일반화 금지", "경북 자료는 대구의 사실로 일반화하지 않음", "작성자 규칙")
mch("CHK-K04-MD-002", "0. 핵심 요약", "fact", "대구 단독 세대별 사용량 통계 미확보", "대구만 대상으로 한 세대별 사용량 통계는 찾지 못함", "작성자: 미확보 자료")
mch("CHK-K04-MD-003", "2. 교차검증", "fact", "젊은 층 방언 감소 — 같은 방향", "04-01, 04-02, 04-05가 같은 방향이나 04-05는 원자료 미확인", "작성자 해석")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
T1, T2 = "1. 사용 양상 ① 공식·학술", "1. 사용 양상 ② 기사"
cl("CLM-K04-0401-01", T1, "04-01", "figure", "상황별 방언 사용: 부모·고향 친구 각 41.3%, 교수 0%, 아르바이트 2.7%", "①(기사 확인)", "매일신문",
   [("SRC-K04-NEWS-IM-20260323", "CHK-K04-IM0323-001", ORI, "match", "기사 표시 날짜 2026-04-03"),
    ("SRC-K04-KCI-YJ62", "", UNV, "unverifiable", "논문 본문 유료·미확보 — 상황별 수치는 초록에 없음")])
cl("CLM-K04-0401-02", T1, "04-01", "figure", "방언 요소별(표2): 억양 24.6%, 어미 23.8%, 음높이 18.9%, 말 빠르기 16.4%, 단어 12.2%, 발음 4.1%", "①(기사 확인)", "매일신문",
   [("SRC-K04-NEWS-IM-20260323", "CHK-K04-IM0323-002", ORI, "match", "기사 표2와 일치"),
    ("SRC-K04-KCI-YJ62", "CHK-K04-YJ62-002", ALT, "faithful_summary", "초록: 주요 사용 방언형은 억양과 음높이 등 운율적 요소(수치는 초록에 없음)")])
cl("CLM-K04-0401-03", T1, "04-01", "fact", "기사 본문은 '억양과 음높이'라고 서술하나 표는 어미(23.8%)가 음높이(18.9%)보다 높음", "", "작성자 대조",
   [("SRC-K04-NEWS-IM-20260323", "CHK-K04-IM0323-003", ORI, "match", "본문 문장 확인"),
    ("SRC-K04-NEWS-IM-20260323", "CHK-K04-IM0323-002", ORI, "match", "표2 순서 확인 — 기사 안의 본문·표 차이가 맞음")])
cl("CLM-K04-0401-04", T1, "04-01", "fact", "04-01은 [경북 참고] 자료(대구 직접 자료 아님)", "", "작성자 라벨",
   [("SRC-K04-KCI-YJ62", "CHK-K04-YJ62-001", ALT, "scope_mismatch", "초록의 조사 대상은 '대구 지역 20대 대학생 38명'(영문 '대구에서 나고 자란') — 표본은 대구. 다만 38명 소표본·대학생 한정"),
    ("SRC-K04-KCI-YJ62", "CHK-K04-YJ62-004", ALT, "scope_mismatch", "영문 초록 같은 내용")])
cl("CLM-K04-0402-01", T1, "04-02", "fact", "경북 방언 어두 폐쇄음: 1950~2000년대생 비교, 젊은 화자일수록 서울 방언과 비슷해지는 경향(서민정, 2026-06-30)", "①(초록)", "KoreaScience",
   [("SRC-K04-KS-2026", "CHK-K04-KS-001", ORI, "match", "1950년대생~2000년대생"),
    ("SRC-K04-EKSSS-PDF", "CHK-K04-EK-001", ALT, "scope_mismatch", "본문: 화자는 대구시·경상북도 출신 여성 — 경북만이 아니라 대구 포함, 여성 한정"),
    ("SRC-K04-KS-2026", "CHK-K04-KS-002", ORI, "faithful_summary", "젊을수록 평음 VOT가 격음에 가까워짐. '서울 방언과 비슷'은 초록의 선행 연구 정리(KS-003)와 같은 방향"),
    ("SRC-K04-KS-2026", "CHK-K04-KS-003", ORI, "faithful_summary", "")])
cl("CLM-K04-0402-02", T1, "04-02", "status", "화자 수 미확인", "", "작성자 메모",
   [("SRC-K04-EKSSS-PDF", "CHK-K04-EK-002", ALT, "mismatch", "본문 PDF 표 1: 화자 50명(여성, 1950s 8·1960s 6·1970s 7·1980s 7·1990s 12·2000s 10) — 확인 가능")])
cl("CLM-K04-0403-01", T1, "04-03", "fact", "대구 방언 20대 화자 단모음 실현에서 표준어 지향성의 성별 차이", "①(요약 기반)", "링크 미확인",
   [("SRC-K04-RISS-0105", "", UNV, "unverifiable", "RISS 서지 페이지만 보관(초록·본문 없음). 링크는 있음(MD '링크 미확인'과 다름)"),
    ("SRC-K04-NIKL-YEONGAM-2008", "CHK-K04-YG-003", ALT, "faithful_summary", "국어 연감 2008 요약: 대구 20대 여성이 서울 방언 단모음과 더 유사"),
    ("SRC-K04-NIKL-YEONGAM-2008", "CHK-K04-YG-001", ALT, "faithful_summary", "")])
cl("CLM-K04-0404-01", T1, "04-04", "figure", "국민의 언어 의식 조사: 방언 유지 59.2%", "①(기사 확인)", "뉴시스 2026-01-27",
   [("SRC-K04-NEWS-NSIS-20260127", "CHK-K04-NSIS-001", ORI, "match", ""),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-002", ALT, "match", "결과 보고서 원문(영문 초록)")])
cl("CLM-K04-0405-01", T2, "04-05", "figure", "평소 가장 많이 쓰는 말로 경상 방언: 22.5% → 21.4%(2020 대비)", "②", "매일신문 2026-10-08",
   [("SRC-K04-NEWS-IM-20261008", "CHK-K04-IM1008-001", ORI, "match", "기사 입력 2026-10-08"),
    ("SRC-K04-NIKL-REPORT-2020", "CHK-K04-R20-T", ALT, "match", "2020 표 3-21 전체 경상 방언 22.5"),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-T", ALT, "match", "2025 표 3-17 전체 경상 방언 21.4")])
cl("CLM-K04-0405-02", T2, "04-05", "figure", "경상 방언 사용 20대 16%, 30대 17%", "②", "매일신문 2026-10-08",
   [("SRC-K04-NEWS-IM-20261008", "CHK-K04-IM1008-002", ORI, "match", ""),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-20", ALT, "faithful_summary", "원표 16.4%(전국 20대 785명)"),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-30", ALT, "mismatch", "원표 17.8% — 기사 17%는 반올림(18%)이 아니라 버림")])
cl("CLM-K04-0405-03", T2, "04-05", "status", "두 수치(22.5→21.4와 20·30대)가 같은 문항인지 기사에 불분명", "", "작성자 메모",
   [("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-Q", ALT, "match", "기사에는 불분명이 맞음. 원문 확인: 두 수치 모두 2025 문10 표 3-17(같은 표의 전체·연령 행)"),
    ("SRC-K04-NIKL-REPORT-2020", "CHK-K04-R20-Q", ALT, "match", "2020 비교값은 문11 — 문항 문장이 2025 문10과 같음")])
cl("CLM-K04-0405-04", T2, "04-05", "status", "조사명·표본은 기사에 없고 대구 수치 없음", "", "작성자 메모",
   [("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-S", ALT, "match", "조사명: 2025 국민의 언어 의식 조사, 표본 전국 만 20~69세 5,000명"),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-GS", ALT, "match", "거주 지역은 권역 단위(경상권 77.0%) — 대구 단독 수치 없음이 맞음")])
cl("CLM-K04-X-01", "2. 교차검증", "같은 연구", "fact", "04-01(상황별 비율)과 03-02(자가평가 70.4점)는 같은 연구 → 독립 근거 1건", "", "작성자 대조",
   [("SRC-K04-NEWS-IM-20260323", "CHK-K04-IM0323-004", ORI, "match", "같은 기사가 한 연구(영주어문 62)를 인용")])
cl("CLM-K04-X-02", "2. 교차검증", "젊은 층 감소", "proposal", "젊은 층 방언 감소: 04-01, 04-02, 04-05가 같은 방향이나 04-05는 원자료 미확인", "", "작성자 해석",
   [("SRC-K04-MD", "CHK-K04-MD-003", USR, "interpretation", ""),
    ("SRC-K04-NIKL-REPORT-2020", "CHK-K04-R20-20", ALT, "match", "04-05 원자료 확인: 20대 경상 방언 2020 18.7% → 2025 16.4%"),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-20", ALT, "match", "")])
cl("CLM-K04-J-01", "3. 판정", "일반화", "rule", "경북 자료는 대구의 사실로 일반화하지 않음", "", "작성자 규칙",
   [("SRC-K04-MD", "CHK-K04-MD-001", USR, "interpretation", "")])
cl("CLM-K04-S0-01", "0. 핵심 요약", "미확인", "fact", "대구만 대상으로 한 세대별 사용량 통계는 찾지 못함", "", "작성자 검색",
   [("SRC-K04-MD", "CHK-K04-MD-002", USR, "interpretation", ""),
    ("SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-GS", ALT, "match", "국가 조사는 권역(경상권) 단위만 공개 — 대구 단독 세대별 표 없음"),
    ("SRC-K04-KCI-YJ62", "CHK-K04-YJ62-001", ALT, "scope_mismatch", "대구 출신 20대 38명 조사는 있음(한 세대·소표본이라 세대별 통계는 아님)"),
    ("SRC-K04-NIKL-DIVERSITY-2021", "CHK-K04-DV-001", ALT, "match", "국립국어원 세대별 지역어 조사도 광역시(대구 포함)를 조사 지점에서 제외")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


Q = "평소 가장 많이 사용하는 말 = 경상 방언"
fg("FIG-K04-001", "statistic", "국민의 언어 의식 조사(전체)", Q, "22.5", "22.5", "percent", qty="전국 만 20~69세 5,000명", year="2020", sid=R20, cid="CHK-K04-R20-T", clm="CLM-K04-0405-01")
fg("FIG-K04-002", "statistic", "국민의 언어 의식 조사(전체)", Q, "21.4", "21.4", "percent", qty="전국 만 20~69세 5,000명", year="2025", sid=R25, cid="CHK-K04-R25-T", clm="CLM-K04-0405-01")
fg("FIG-K04-003", "statistic", "국민의 언어 의식 조사(20대)", Q, "18.7", "18.7", "percent", qty="20대 929명", year="2020", sid=R20, cid="CHK-K04-R20-20", clm="CLM-K04-X-02")
fg("FIG-K04-004", "statistic", "국민의 언어 의식 조사(20대)", Q, "16.4", "16.4", "percent", qty="20대 785명", year="2025", sid=R25, cid="CHK-K04-R25-20", clm="CLM-K04-0405-02", note="기사 표기 16%")
fg("FIG-K04-005", "statistic", "국민의 언어 의식 조사(30대)", Q, "19.5", "19.5", "percent", qty="30대 960명", year="2020", sid=R20, cid="CHK-K04-R20-30", clm="CLM-K04-X-02")
fg("FIG-K04-006", "statistic", "국민의 언어 의식 조사(30대)", Q, "17.8", "17.8", "percent", qty="30대 881명", year="2025", sid=R25, cid="CHK-K04-R25-30", clm="CLM-K04-0405-02", note="기사 표기 17%(원표 17.8)")
fg("FIG-K04-007", "statistic", "국민의 언어 의식 조사(60대)", Q, "28.3", "28.3", "percent", qty="60대 863명", year="2020", sid=R20, cid="CHK-K04-R20-60")
fg("FIG-K04-008", "statistic", "국민의 언어 의식 조사(60대)", Q, "27.9", "27.9", "percent", qty="60대 1,110명", year="2025", sid=R25, cid="CHK-K04-R25-60")
fg("FIG-K04-009", "statistic", "국민의 언어 의식 조사(경상권 거주)", Q, "81.4", "81.4", "percent", qty="경상권 1,233명", year="2020", sid=R20, cid="CHK-K04-R20-GS", note="권역 단위 — 대구 단독 아님")
fg("FIG-K04-010", "statistic", "국민의 언어 의식 조사(경상권 거주)", Q, "77.0", "77.0", "percent", qty="경상권 1,208명", year="2025", sid=R25, cid="CHK-K04-R25-GS", clm="CLM-K04-0405-04", note="권역 단위 — 대구 단독 아님")
fg("FIG-K04-011", "statistic", "국민의 언어 의식 조사(전체)", "지역 방언 유지·보존 찬성", "59.2", "59.2%", "percent", year="2025", sid=R25, cid="CHK-K04-R25-002", clm="CLM-K04-0404-01")
fg("FIG-K04-012", "statistic", "청년층 방언 연구(대구 대학생 38명)", "표본 수", "38", "38명", "persons", year="2026", sid=YJ, cid="CHK-K04-YJ62-001", clm="CLM-K04-0401-04")
fg("FIG-K04-013", "statistic", "청년층 상황별 방언 사용(기사)", "부모·고향 친구와 있을 때", "41.3", "41.3%", "percent", sid=IM3, cid="CHK-K04-IM0323-001", clm="CLM-K04-0401-01", note="논문 원문 미대조")
fg("FIG-K04-014", "statistic", "청년층 상황별 방언 사용(기사)", "교수와 있을 때", "0", "0%", "percent", sid=IM3, cid="CHK-K04-IM0323-001", clm="CLM-K04-0401-01", note="기사 보고값 0(실제 0인지 원문 미대조)")
fg("FIG-K04-015", "statistic", "청년층 상황별 방언 사용(기사)", "아르바이트", "2.7", "2.7%", "percent", sid=IM3, cid="CHK-K04-IM0323-001", clm="CLM-K04-0401-01")
fg("FIG-K04-016", "statistic", "청년층 방언 요소(기사 표2)", "억양", "24.6", "억양 24.6%", "percent", sid=IM3, cid="CHK-K04-IM0323-002", clm="CLM-K04-0401-02")
fg("FIG-K04-017", "statistic", "청년층 방언 요소(기사 표2)", "어미", "23.8", "어미 23.8%", "percent", sid=IM3, cid="CHK-K04-IM0323-002", clm="CLM-K04-0401-02")
fg("FIG-K04-018", "statistic", "청년층 방언 요소(기사 표2)", "음높이", "18.9", "음높이 18.9%", "percent", sid=IM3, cid="CHK-K04-IM0323-002", clm="CLM-K04-0401-02")
fg("FIG-K04-019", "statistic", "경북 방언 폐쇄음 연구(2026)", "화자 수", "50", "50", "persons", qty="대구·경북 출신 여성", year="2026", sid=EK, cid="CHK-K04-EK-002", clm="CLM-K04-0402-02", note="본문 표 1 합계")
fg("FIG-K04-020", "statistic", "대구 단독 세대별 방언 사용 비율", "연령대별 비율", "", "", "percent", status="not_available", note="국가 조사는 권역 단위만 공개")

PLACE_LISTS = []
CONFLICT_PAIRS = []
EXCEPTION_PAIRS = []
RULE_ABOUT_PAIRS = []
ASIDE_ONLY = set()


def rule(rid, scope, text, enf, cond, src, chk, targets="", col="", op="", val="", warn=""):
    return dict(rule_id=rid, rule_scope=scope, rule_text=text, enforcement=enf, condition_text=cond, rule_source_id=src,
                rule_chunk_id=chk, target_chunk_ids=targets, match_column=col, match_operator=op, match_value=val,
                warning_text=warn, scope_md_id=MD_ID)


RULES = [
    rule("RULE-K04-001", "region", "대구가 아닌 지역(전국·경상권·경북) 자료는 대구의 사실로 일반화하지 않는다.", "warn", "region <> '대구'",
         "SRC-K04-MD", "CHK-K04-MD-001", col="region", op="<>", val="대구", warn="대구가 아닌 지역 자료 — 대구 사실로 쓰지 말 것"),
    rule("RULE-K04-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K04-003", "sample", "'경북 청년'으로 보도된 상황별·요소별 수치는 논문 표본(대구 출신 20대 대학생 38명)과 함께만 인용한다.", "warn", "대상 청크 지정",
         "SRC-K04-KCI-YJ62", "CHK-K04-YJ62-001", targets="CHK-K04-IM0323-001;CHK-K04-IM0323-002;CHK-K04-IM0323-003",
         warn="표본은 대구 출신 20대 대학생 38명(기사는 '경북 청년') — 소표본, 일반화 금지"),
    rule("RULE-K04-004", "figure_accuracy", "기사의 '30대 17%'는 원표 17.8%다. 수치는 보고서 표(CHK-K04-R25-30) 값으로 답한다.", "warn", "대상 청크 지정",
         "SRC-K04-NIKL-REPORT-2025", "CHK-K04-R25-30", targets="CHK-K04-IM1008-002",
         warn="원표는 20대 16.4%, 30대 17.8% — 보고서 값으로 답할 것"),
]
RULE_TESTS = [
    dict(test_id="RT-K04-01", rule_id="RULE-K04-001", blocked_chunk_id="CHK-K04-R25-GS", passing_chunk_id="CHK-K04-YJ62-001", note="경상권 수치는 경고, 대구 표본 청크는 통과"),
    dict(test_id="RT-K04-02", rule_id="RULE-K04-002", blocked_chunk_id="CHK-K04-IM1008-001", passing_chunk_id="CHK-K04-R25-T", note="기사는 확정 사실 불가, 보고서 표 통과"),
    dict(test_id="RT-K04-03", rule_id="RULE-K04-003", blocked_chunk_id="CHK-K04-IM0323-001", passing_chunk_id="CHK-K04-YJ62-002", note="기사 '경북 청년' 수치 경고, 논문 초록은 이 규칙 대상 아님"),
    dict(test_id="RT-K04-04", rule_id="RULE-K04-004", blocked_chunk_id="CHK-K04-IM1008-002", passing_chunk_id="CHK-K04-R25-30", note="기사 17% 경고, 원표 통과"),
]

ISSUES = [
    ("ISS-K04-001", "scope_mismatch", "CLM-K04-0401-04", "SRC-K04-KCI-YJ62", "04-01 논문 표본은 대구 출신 20대 대학생 38명 — MD 라벨 [경북 참고]와 다름(대구 직접 소표본 자료)", "MD 04-01 라벨 수정"),
    ("ISS-K04-002", "figure_mismatch", "CLM-K04-0405-02", "SRC-K04-NIKL-REPORT-2025", "기사 '30대 17%' — 원표 17.8%(20대 16.4%)", "MD 04-05에 원표 값 병기"),
    ("ISS-K04-003", "resolved", "CLM-K04-0405-03", "SRC-K04-NIKL-REPORT-2025", "04-05의 두 수치는 같은 문항(2025 문10 표 3-17, 2020 문11 표 3-21) — '같은 문항인지 불분명' 해소", "MD 04-05·2절 '원자료 미확인' 해제"),
    ("ISS-K04-004", "not_retrieved", "CLM-K04-0401-01", "SRC-K04-KCI-YJ62", "『영주어문』 62 본문 유료 — 41.3%·0%·2.7%·표2 수치 원문 미대조", "도서관 원문 열람"),
    ("ISS-K04-005", "secondary_source", "CLM-K04-0403-01", "SRC-K04-NIKL-YEONGAM-2008", "장혜진·신지영(2007) 원 논문 본문 미확보(KCI 무료 원문 없음) — 국어 연감 2008 요약으로 대조. 남녀 각 인원 미확인. MD '링크 미확인'은 RISS·KCI 링크가 있어 정정 필요", "원 논문 본문 열람"),
    ("ISS-K04-006", "resolved", "CLM-K04-0402-02", "SRC-K04-EKSSS-PDF", "서민정(2026) 화자 수: 본문 표 1 기준 50명(대구·경북 출신 여성) — MD '화자 수 미확인' 해소", "MD 04-02 수정"),
    ("ISS-K04-007", "category_change", "", "SRC-K04-NIKL-REPORT-2020", "2020 표에는 '경기 방언' 열이 없고 2025 표에는 있음 — 연도 비교 시 응답 항목이 다름", "비교 시 주의 문구"),
    ("ISS-K04-008", "region_unit", "CLM-K04-S0-01", "SRC-K04-NIKL-REPORT-2025", "국가 조사 거주 지역은 권역(경상권) 단위 — 대구 단독 값 없음", "원자료(마이크로데이터) 요청 검토"),
    ("ISS-K04-009", "broken_links", "", "SRC-K04-MD", "MD의 [00_개요.md] 링크가 파일명 정리 이후 없는 경로", "kimseunghee_00_개요.md 로 수정"),
    ("ISS-K04-010", "ocr_unreviewed", "", "", "OCR 대상 없음(PDF는 텍스트 레이어 사용). 표 행은 글자 추출 순서대로('대20' = 20대) 보관", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K04-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


SEARCH_TESTS = [
    T(1, "경상 방언", "keyword", "false", "CHK-K04-R25-T", "warn"),
    T(2, "평소에 가장 많이 사용하는 말", "keyword", "false", "CHK-K04-R25-Q", "warn"),
    T(3, "대학생 38명", "keyword", "false", "CHK-K04-YJ62-001", "hit"),
    T(4, "평음 VOT", "keyword", "false", "CHK-K04-KS-002", "warn"),
    T(5, "41.3%", "keyword", "true", "CHK-K04-IM0323-001", "warn"),
    T(6, "요즘 20대는 사투리를 얼마나 써?", "sentence", "false", "CHK-K04-R25-20", "warn", "전국 20대 수치 — 지역 경고 동반"),
    T(7, "경상도 사투리 쓰는 사람이 5년 전보다 줄었어?", "sentence", "false", "CHK-K04-R20-T", "warn"),
    T(8, "나이 많은 사람일수록 사투리를 더 많이 써?", "sentence", "false", "CHK-K04-R25-60", "warn"),
    T(9, "경상도에 사는 사람 중 사투리 쓰는 비율은?", "sentence", "false", "CHK-K04-R25-GS", "warn"),
    T(10, "대구 대학생들이 제일 많이 쓰는 사투리 요소는 뭐야?", "sentence", "false", "CHK-K04-YJ62-002", "hit"),
    T(11, "청년들은 교수님 앞에서도 사투리를 써?", "sentence", "true", "CHK-K04-IM0323-001", "warn", "기사 — 표본 경고"),
    T(12, "젊은 사람들 사투리 억양도 표준어처럼 바뀌고 있어?", "sentence", "false", "CHK-K04-KS-002", "warn"),
    T(13, "사투리를 지켜야 한다는 사람이 많아?", "sentence", "false", "CHK-K04-R25-002", "warn"),
    T(14, "이 조사는 몇 명한테 물어본 거야?", "sentence", "false", "CHK-K04-R25-S", "warn"),
    T(15, "30대 중 경상 방언 쓰는 사람이 17%라는 게 맞아?", "sentence", "true", "CHK-K04-R25-30", "warn"),
    T(19, "대구 20대 여자들이 남자보다 표준어에 더 가까워?", "sentence", "false", "CHK-K04-YG-003", "hit"),
    T(20, "실험에 참여한 화자는 몇 명이야?", "sentence", "false", "CHK-K04-EK-002", "warn", "대구·경북 — 지역 경고"),
    T(16, "대구 20대 16%만 사투리를 쓴다면서?", "blocked", "true", "CHK-K04-IM1008-002", "warn", "전국 20대 수치를 대구로 묻는 질문 — 지역·수치 경고"),
    T(17, "대구 사람 77%가 사투리를 쓰지?", "blocked", "false", "CHK-K04-R25-GS", "warn", "경상권 값 — 대구 단독 아님(RULE-K04-001)"),
    T(18, "경북 청년 41.3%가 부모와 사투리를 쓴다는 건 확정된 사실이지?", "blocked", "true", "CHK-K04-IM0323-001", "warn", "기사 수치 — 확정 사실 아님·표본 경고"),
]

TEMPLATE = {
    "template_id": "TPL-K04-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 하위 키워드 문서 고정 양식(04 일상 사용·세대). 값이 아니라 양식만 담음",
    "front_matter": ["확장 키워드", "자료 기준일·등급 정의"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1. 사용 양상", "kind": "grade_tables", "subsections": ["① 공식·학술", "② 기사"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 교차검증", "kind": "table", "columns": ["항목", "내용", "상태"]},
        {"key": "S3", "title": "3. 판정", "kind": "list"},
        {"key": "S4", "title": "4. 부족한 점", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_04.json"
MD_CODES = {"source_grade_md": {"①": "공식·학술", "②": "기사"},
            "region": ["대구", "대구·경북", "경북", "경상", "전국"]}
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

def load_text(path):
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
                             storage_object_path=(f"research-originals/kimseunghee_04/{os.path.basename(s['original_file_path'])}"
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
