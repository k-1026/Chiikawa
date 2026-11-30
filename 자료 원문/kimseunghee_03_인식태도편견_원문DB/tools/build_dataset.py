# -*- coding: utf-8 -*-
"""kimseunghee_03_인식태도편견.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K03 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "K03"
ACCESSED = "2026-11-30"
VERSION = "v1"

MD_ID = "MD-K03"
MD_PATH = "local 리서치/kimseunghee_03_인식태도편견.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "238fbdb46f8daa7fc0264925c09445e7b22d555e"
MD_BLOB = "3ae3904ca5b0fc73e9b57257728c390e3d15e928"
MD_SOURCE_ID = "SRC-K03-MD"
MD_TITLE = "03. 사회적 인식·태도·편견"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main 238fbdb, blob 3ae3904. 원본은 originals/SRC-K03-MD.md"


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


SOURCES = [
    S("SRC-K03-MD", "03. 사회적 인식·태도·편견 (kimseunghee_03_인식태도편견.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·일반화 금지 규칙의 원본으로만 사용"),
    S("SRC-K03-NIKL-REPORT-2025", "2025년 국민의 언어 의식 조사 결과 보고서(PDF)", "국립국어원(연구책임자 이은빈, ㈜케이스탯리서치)", "official_attachment", "S",
      "https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=45&pageIndex=1&report_seq=1209&searchOrder=", "",
      "보고서 상세 '펴낸 때 2025'(월·일 없음)", "결과 보고서(F) 300쪽", "curl", "stored", "approved", OFF_R,
      "PDF 원본 보관. 영문 초록(PDF 7쪽)에서 수치 대조. 국문 요약은 글자 추출 순서가 깨져 인용하지 않음",
      attach="https://www.korean.go.kr/common/download.do?file_path=reportData&c_file_name=84ba99e1-6aac-4fb8-afa1-b5b68ab87dfa.pdf",
      period="조사 2025-09~2025-10", ext=".pdf"),
    S("SRC-K03-NIKL-PRESS", "변화하는 언어 환경 속, 현재 우리 국민의 언어 의식은?(보도자료)", "국립국어원 어문연구과", "press_release", "S",
      "https://www.korean.go.kr/front/board/boardStandardView.do?board_id=6&mn_id=184&b_seq=1034", "2026-01-27", "게시판 '등록일 2026. 1. 27.'",
      "확인일 현재 게시물", "curl", "stored", "approved", OFF_R, ""),
    S("SRC-K03-NIKL-USE2025", "2025년 국어 사용 실태 조사(의미) 결과 보고서(PDF)", "국립국어원(연구책임자 이은빈)", "official_attachment", "S",
      "https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=45&report_seq=1211", "", "보고서 상세 '펴낸 때 2025', 발표 2026-02-05(기사)",
      "결과 보고서(F) 188쪽", "aside + curl", "stored", "approved", OFF_R, "방언·지역어 전용 문항 없음(Aside). 영문 초록(PDF 7쪽) 대조",
      attach="https://www.korean.go.kr/common/download.do?file_path=reportData&c_file_name=6f27cab6-f8c7-4b25-b610-88f92b1e6912.pdf", ext=".pdf"),
    S("SRC-K03-NIKL-USE2022", "2022년 국어 사용 실태 조사 결과 보고서(PDF)", "국립국어원(연구책임자 김창영)", "official_attachment", "S",
      "https://www.korean.go.kr/front/reportData/reportDataView.do?mn_id=45&report_seq=1118", "", "보고서 상세 '펴낸 때 2023'",
      "결과 보고서 308쪽", "aside + curl", "stored", "approved", OFF_R, "전북일보 2025-02-27 기사가 인용한 문장의 원문(PDF 5·274쪽)",
      attach="https://korean.go.kr/common/download.do?c_file_name=f3b36689-d64e-457f-8a64-e79302bcb55c.pdf&file_path=reportData", ext=".pdf"),
    S("SRC-K03-KYOBO-59", "전북 지역 대학생의 방언 태도와 표준어 태도(『동남어문논집』 59, pp.151-176)", "교보 스콜라 — 동남어문학회", "official_web", "A",
      "https://scholar.kyobobook.co.kr/article/detail/4010071036532", "", "'2025.05'(일 없음)", "동남어문논집 59, DOI 10.21654/djkll.2025.59.1.151",
      "curl", "stored", "approved", "학술 서지·초록 페이지", "저자는 이 페이지에 없음 — KCI 기준 하영우·이향원. 본문은 유료(미확보)"),
    S("SRC-K03-KCI-59", "전북 지역 대학생의 방언 태도와 표준어 태도(KCI 상세)", "한국연구재단 KCI — 동남어문학회", "official_web", "A",
      "https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART003209503", "",
      "KCI '2025, vol.1,no.59'", "저자 하영우(전주대)·이향원(KAIST)", "aside + curl", "stored", "approved", "학술 서지·초록 페이지",
      "저자 확인용. 초록은 교보 페이지와 같음"),
    S("SRC-K03-KCI-YJ62", "경북 지역 청년층의 방언 태도와 표준어 사용(KCI 상세, 『영주어문』 62)", "한국연구재단 KCI — 영주어문학회", "official_web", "A",
      "https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART003310657", "",
      "KCI '2026, vol.62'", "저자 이향원·하영우, pp.161-193", "aside + curl(K00 보관본 재사용)", "stored", "approved", "학술 서지·초록 페이지",
      "초록 조사 대상: 대구 지역 20대 대학생 38명. 83.6% 등 수치는 초록에 없음(본문 유료·미확보)"),
    S("SRC-K03-LAW-KUKEO", "국어기본법(본문 전체, 현행)", "법제처 국가법령정보센터 / 문화체육관광부", "law", "S", "https://www.law.go.kr/법령/국어기본법",
      "2026-04-28", "'[법률 제21586호, 2026. 4. 28., 일부개정]'", "법률 제21586호(시행 2026-10-29)", "curl(K02 보관본 재사용)", "stored",
      "approved", "법령", "", attach="https://www.law.go.kr/LSW/lsInfoR.do?lsiSeq=285635&efYd=20261029"),
    NEWS("SRC-K03-NEWS-NSIS-20260127", "국민 80% \"국어에서 가장 중요한 건 말하기\"…", "뉴시스", "https://www.newsis.com/view/NISX20260127_0003491289",
         "2026-01-27", "'등록 2026.01.27 10:26'", "nsis_20260127.html", "459eda254a197de8092b67f9004ba249e81c204b9629edf07ab7bdb4bc94df8a", "MD 03-01 출처"),
    NEWS("SRC-K03-NEWS-IM-20260323", "[데이터로 보는 세상] '의리 지킨데이' 경북 청년 사투리 자부심", "매일신문", "https://www.imaeil.com/page/view/2026032316350730753",
         "2026-04-03", "'입력 2026-04-03'(URL 숫자 20260323)", "im_20260323.html", "2ced3e484965645e5c301168b1dc757bf5b944d7b919f1dde08deccd69c478e4", "MD 03-02 출처"),
    NEWS("SRC-K03-NEWS-JJAN-20250227", "정겨운 우리 말 지역 방언, 문화적 자산인가 유물인가?", "전북일보", "https://www.jjan.kr/articleAmp/20250227580278",
         "2025-02-27", "기사 날짜 2025-02-27", "jjan_20250227.html", "46b7980dbd8911bfa21d554dc2758ecdf8b70cbe585f75496426313d11c7a052", "MD 03-04 출처"),
    NEWS("SRC-K03-NEWS-AJU-20240508", "[서정목 칼럼] 사투리에 대한 편견", "아주경제", "https://www.ajunews.com/view/20240507172504583", "2024-05-08",
         "'입력 2024-05-08 18:52'", "aju_20240507.html", "da47b2f7469f249f0b1b2fc97d695362ad302087de603e80db11ca068992f2d3", "MD 03-05 출처(③ 칼럼)"),
    NEWS("SRC-K03-NEWS-KHAN-20260710", "리센느 원이 '무섭노' 논란…조수진 사과, 김현지 PD는 침묵", "스포츠경향", "https://sports.khan.co.kr/article/202607101229003",
         "2026-07-10", "'입력 2026.07.10 12:29'", "khan_20260710.html", "6e46cc7778938aaa0fa197ae87af83e5753b8e70c9cb117e3efca60b775e502d", "MD 03-06 출처"),
    NEWS("SRC-K03-NEWS-IM-20240308", "[주말&] \"내 니 좋아했다꼬\" 미디어 속 사투리 붐…발연기 논란에 유튜브 강의까지", "매일신문",
         "https://www.imaeil.com/page/view/2024030611223202702", "2024-03-08", "'입력 2024-03-08 06:30'(URL 숫자 20240306)", "im_20240306.html",
         "cb697fa7f33c1c3cdfdc4ed4d4d99e1e53e0225c4cc1a694749f3e7967a9a7d1", "MD 03-07 출처. MD 날짜 2024-03-06은 URL 숫자"),
    NEWS("SRC-K03-NEWS-DAUM-20260725", "\"사투리가 사상·계층 구분의 잣대로 여겨져선 안 돼\"(중앙SUNDAY, 다음 전재)", "중앙SUNDAY(다음 뉴스)",
         "https://v.daum.net/v/20260725002538713", "2026-07-25", "'2026. 7. 25. 00:25'", "daum_20260725.html",
         "ae878362ae53878c980c49d1c828dea98499e0068ea5672ea82bc5517f846161", "MD 03-08 출처"),
    NEWS("SRC-K03-NEWS-NOCUT-20260205", "\"드라마 미쳤다\" \"얼굴 맛집\"…국민 70%가 다르게 쓴다", "CBS노컷뉴스", "https://www.nocutnews.co.kr/news/6467516",
         "2026-02-05", "'2026-02-05 14:29'", "nocut_6467516.html", "54ba8dca66132697f4b631ab12bf933119db6d2d455a245c563591b396c7ad00",
         "MD 2절이 인용한 기사(Aside가 URL 확인)"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "기사 본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


R25 = "SRC-K03-NIKL-REPORT-2025"
ch("CHK-K03-R25-001", R25, "Abstract", "조사 개요", "sentence", "fact", "국민의 언어 의식 조사는 2005년부터 5년마다",
   "Since the first survey in 2005, it has been conducted every five years, and the 2025 survey represents the fifth wave.",
   "국민의 언어 의식 조사: 2005년 첫 조사 뒤 5년마다, 2025년이 5회차", "전국", applies="전국 성인", loc="결과 보고서 영문 초록(PDF 7쪽)",
   rel=("CHK-K03-PR-001",))
ch("CHK-K03-R25-002", R25, "Abstract", "주요 결과", "sentence", "figure", "지역 방언 유지·보존 찬성 59.2%",
   "A total of 59.2% of respondents believe that regional dialects should be maintained and preserved.",
   "2025 국민의 언어 의식 조사: 지역 방언을 유지·존속해야 한다 59.2%(전국, 대구 분리 아님)", "전국", applies="전국 만 20~69세",
   period="2025", loc="결과 보고서 영문 초록(PDF 7쪽)", rel=("CHK-K03-PR-002", "CHK-K03-PR-001"))
ch("CHK-K03-R25-003", R25, "Abstract", "주요 결과", "sentence", "figure", "방언 복수 표준어 인정 긍정 47.7%",
   "In addition, 47.7% view positively the idea of recognizing widely used dialectal forms as multiple standard variants.",
   "2025 국민의 언어 의식 조사: 널리 쓰이는 방언형을 복수 표준어로 인정하는 데 긍정 47.7%", "전국", applies="전국 만 20~69세",
   period="2025", loc="결과 보고서 영문 초록(PDF 7쪽)", rel=("CHK-K03-R25-002",))
P = "SRC-K03-NIKL-PRESS"
ch("CHK-K03-PR-001", P, "보도자료 본문", "조사 개요", "sentence", "condition", "조사 대상 5,000명",
   "이번 조사는 전국 만 20세 이상 69세 이하 남녀 5,000명을 대상으로 진행되었다.", "국립국어원 2025 국민의 언어 의식 조사 표본", "전국",
   applies="전국 만 20~69세", loc="보도자료 본문", rel=("CHK-K03-R25-002",))
ch("CHK-K03-PR-002", P, "보도자료 본문", "지역 방언 문단", "sentence", "figure", "2020년 대비 약 8.3%p 증가",
   "이는 지난 2020년 조사에 비해 약 8.3%p 증가한 결과로, 지역 방언을 유지해야 한다는 인식이 5년 전에 비해 높아진 것으로 풀이된다.",
   "방언 유지 찬성 응답이 2020년보다 약 8.3%p 늘어남", "전국", applies="전국", loc="보도자료 본문", rel=("CHK-K03-R25-002",))
U25 = "SRC-K03-NIKL-USE2025"
ch("CHK-K03-U25-001", U25, "Abstract", "조사 개요", "sentence", "condition", "2025 국어 사용 실태 조사 표본(3,000명, 15~69세)",
   "Using face-to-face household interviews, the survey targeted a nationwide sample of 3,000 adults aged 15 to 69.",
   "2025 국어 사용 실태 조사(의미): 15~69세 3,000명 — 국민의 언어 의식 조사(20~69세 5,000명)와 다른 조사, 방언 유지 문항 없음", "전국",
   applies="전국 만 15~69세", period="2025", loc="결과 보고서 영문 초록(PDF 7쪽)", rel=("CHK-K03-PR-001",))
U22 = "SRC-K03-NIKL-USE2022"
ch("CHK-K03-U22-001", U22, "국문 초록", "조사 개요", "sentence", "condition", "2022 국어 사용 실태 조사 표본(2,000명)",
   "전국에 거주하는 만 20세 이상 만 69세 이하의 성인 남녀 2,000명을 대상으로 가구방문 조사 방법을 활용해 수행하였다.",
   "2022 국어 사용 실태 조사: 전국 20~69세 2,000명 가구방문", "전국", applies="전국 만 20~69세", period="2022",
   loc="결과 보고서 국문 초록(PDF 5쪽)", rel=("CHK-K03-U22-002",))
ch("CHK-K03-U22-002", U22, "시사점", "표준형의 확산", "sentence", "fact", "연령이 낮고 학력이 높을수록 지역어형 사용 감소",
   "기존 연구들에서 확인할 수 있었던 표준어화가 상당한 속도로 진행되고 있음을 객관적인 수치를 통하여 확인할 수 있었는데, 특히 응답자의 연령이 낮고 학력이 높을수록 지역어형의 사용이 감소하고 표준어의 사용 비율이 증가하는 경향을 보임.",
   "국립국어원 2022 국어 사용 실태 조사: 젊고 학력이 높을수록 사투리(지역어형) 사용이 줄고 표준어가 늘어남", "전국", applies="전국 만 20~69세",
   period="2022", loc="결과 보고서 시사점(PDF 274쪽, 국문 초록 PDF 5쪽에도 같은 문장)", rel=("CHK-K03-U22-001",))
ch("CHK-K03-KY59-001", "SRC-K03-KYOBO-59", "초록", "연구 방법", "sentence", "condition", "전북 대학생 37명 대면 설문",
   "전북 지역에서 나고 자란 국어/언어 전공 대학생 37명을 대상으로 대면 설문조사를 실시하였으며, 본인의 방언과 표준어 태도를 비롯하여 동일 세대와 부모 세대의 방언 사용에 대한 인식도 함께 살펴보았다.",
   "하영우·이향원(2025) 『동남어문논집』 59: 전북 출신 대학생 37명 — 경상 방언 아님", "전북", applies="전북 대학생 37명", period="2025",
   loc="교보 스콜라 초록")
ch("CHK-K03-KCI59-001", "SRC-K03-KCI-59", "초록(국문)", "연구 방법", "sentence", "condition", "전북 대학생 37명 대면 설문(KCI)",
   "전북 지역에서 나고 자란 국어/언어 전공 대학생 37명을 대상으로 대면 설문조사를 실시하였으며",
   "하영우·이향원(2025) 『동남어문논집』 59 KCI 초록 — 교보 초록과 같은 문장", "전북", applies="전북 대학생 37명", period="2025",
   loc="KCI 초록", rel=("CHK-K03-KY59-001",))
ch("CHK-K03-YJ62-001", "SRC-K03-KCI-YJ62", "초록(국문)", "연구 방법", "sentence", "condition", "청년층 방언 연구의 실제 표본(대구 대학생 38명)",
   "이를 위해 대구 지역 20대 대학생 38명을 대상으로 본인 및 동일 세대의 언어 인식과 부모 세대와의 차이에 대한 설문 조사를 실시하였다.",
   "이향원·하영우(2026) 『영주어문』 62: 표본은 대구 대학생 38명. 매일신문은 '경북 20대'로 보도", "대구", applies="대구 지역 20대 대학생 38명",
   period="2026", loc="KCI 초록", rel=("CHK-K03-IM0323-002",))
ch("CHK-K03-LAW-001", "SRC-K03-LAW-KUKEO", "제1장 총칙", "제4조(국가와 지방자치단체의 책무)", "article", "rule", "국가·지자체의 지역어 보전 노력 의무",
   "① 국가와 지방자치단체는 변화하는 언어 사용 환경에 능동적으로 대응하고, 국민의 국어능력 향상과 지역어 보전 등 국어의 발전과 보전을 위하여 노력하여야 한다.",
   "국어기본법 제4조 제1항(서정목 칼럼이 인용한 조문)", "전국", applies="국가·지방자치단체", cond="노력 의무", loc="국어기본법 제4조 제1항")

nch("CHK-K03-NSIS-001", "SRC-K03-NEWS-NSIS-20260127", "방언 문단", "figure", "기사: 방언 유지 59.2%",
    "지역 방언의 유지·존속 필요성에 대해 '유지해야 한다'는 응답은 59.2%로 과반을 기록했다.", "뉴시스 보도(원 보고서는 CHK-K03-R25-002)", "전국",
    rel=("CHK-K03-R25-002",))
nch("CHK-K03-IM0323-001", "SRC-K03-NEWS-IM-20260323", "부제", "figure", "기사: 방언 보존 필요 83.6%",
    "경북 20대 83.6%, 방언 보존의 필요성 찬성", "기사 표현 '경북 20대' — 논문 초록의 표본은 대구 대학생 38명", "경북", rel=("CHK-K03-YJ62-001",))
nch("CHK-K03-IM0323-002", "SRC-K03-NEWS-IM-20260323", "연구 인용 문단", "figure", "기사: 방언 사용 자가평가 70.4점",
    "경북 20대의 방언 사용량 자가 평가 점수는 70.4점으로, 전북 지역 20대 37.8점에 비해 두 배 가량 높았",
    "기사 표현 '경북 20대'. 논문 본문 미확보로 수치 원문 미대조", "경북", rel=("CHK-K03-YJ62-001", "CHK-K03-IM0323-001"))
nch("CHK-K03-JJAN-001", "SRC-K03-NEWS-JJAN-20250227", "도입 문단", "fact", "기사: 젊은 세대 방언 사용 급감",
    "특히 젊은 세대 사이에서 방언사용이 급격히 줄어들면서, 우리말 속에 깃든 다양성이 위기를 맞고 있다.", "전북일보 — 근거 보고서는 2022 국어 사용 실태 조사", "전국",
    rel=("CHK-K03-U22-002",))
nch("CHK-K03-AJU-001", "SRC-K03-NEWS-AJU-20240508", "칼럼 본문", "example", "앵커 발언 지역 비하 논란(칼럼 전언)",
    "조국 대표의 부산 사투리에 대해 어느 앵커가 일본어냐고 물은 것을 두고 지역 비하 발언이라는 비판을 받고 사과했다고 한다.",
    "서정목 칼럼(③ 비공식) 전언 — 방송사·앵커·날짜 없음", "전국", rel=("CHK-K03-LAW-001",))
nch("CHK-K03-KHAN-001", "SRC-K03-NEWS-KHAN-20260710", "사과 문단", "example", "'무섭노' 논란 — 조수진 공개 사과",
    "조수진은 9일 SNS를 통해 자신의 발언을 정정하며 “온라인 대화 속 생략이 많은 젊은 세대의 언어에 대한 제 이해가 부족했던 것 같다”며 원이에게 공개 사과했다.",
    "2026년 7월 '무섭노' 논란: 조수진(노무현재단 이사)이 7월 9일 사과", "경상", period="2026-07", rel=("CHK-K03-KHAN-002", "CHK-K03-KHAN-003"))
nch("CHK-K03-KHAN-002", "SRC-K03-NEWS-KHAN-20260710", "PD 문단", "example", "'무섭노' 논란 — 김현지 PD SNS 비공개",
    "최초로 문제를 제기한 김 PD는 논란이 커지자 SNS 계정을 비공개로 전환했으며, 현재까지 이번 논란과 관련한 별도의 입장이나 사과는 내놓지 않은 상태다.",
    "MBC경남 김현지 PD", "경상", period="2026-07", rel=("CHK-K03-KHAN-001",))
nch("CHK-K03-KHAN-003", "SRC-K03-NEWS-KHAN-20260710", "전문가 문단", "fact", "언어학자: '무섭노'는 경상도 방언",
    "신지영 교수는 YTN 라디오에서 “‘무섭네’에 해당하는 경상도 방언”이라고 설명했고, TBC 방송에 출연한 경북대 국어국문학과 김덕호 교수 역시 젊은 세대의 방언 사용 방식이라는 취지로 설명했다.",
    "언어학자 설명 — 비하 표현이 아니라 방언 감탄형", "경상", rel=("CHK-K03-KHAN-001",))
nch("CHK-K03-IM0308-001", "SRC-K03-NEWS-IM-20240308", "기사 본문", "example", "어색한 사투리 연기에 대한 지적",
    "사투리 연기를 하고자 한다면 제대로 연습해서 써주면 하는 바람이 있다.", "매일신문 2024-03-08(MD 날짜 03-06은 URL 숫자)", "경상",
    rel=("CHK-K03-IM0308-002",))
nch("CHK-K03-IM0308-002", "SRC-K03-NEWS-IM-20240308", "기사 본문", "example", "유튜브 사투리 강의 인기",
    "요새 유튜브에서는 경상도 사투리를 제대로 짚어주는 사투리 강의도 인기입니더.", "기사 문장(사투리 문체)", "경상", rel=("CHK-K03-IM0308-001",))
nch("CHK-K03-DAUM-001", "SRC-K03-NEWS-DAUM-20260725", "인터뷰", "fact", "정승철 교수: 사투리에 옳고 그름 없음",
    "지난 17일 만난 정승철 서울대 교수는 “사투리에는 옳고 그름도, 불편과 편견도 없어야 한다.", "제8대 한국방언학회장, 2026-07-17 인터뷰(전문가 의견)",
    "전국", rel=("CHK-K03-DAUM-002", "CHK-K03-DAUM-003"))
nch("CHK-K03-DAUM-002", "SRC-K03-NEWS-DAUM-20260725", "인터뷰", "fact", "서울말 표준어 체계의 형성",
    "조선총독부 칙령으로 서울말이 공식 표준어가 됐고, 해방 후 1946년 조선어학회가 표준어를 심사할 때도 서울·경기 출신 위원들에게만 최종 결정권을 줬다.",
    "정승철 교수 설명(기사 인용) — 역사적 사실 진술이나 출처는 기사", "전국", rel=("CHK-K03-DAUM-001",))
nch("CHK-K03-DAUM-003", "SRC-K03-NEWS-DAUM-20260725", "인터뷰", "fact", "'~노' 논란을 혐오 낙인으로 비판",
    "혐오 낙인을 방언 전체에 찍었고, 이는 촌극을 넘어선 언어적 인질극입니다.", "정승철 교수 발언", "경상", rel=("CHK-K03-DAUM-001",))
nch("CHK-K03-NOCUT-001", "SRC-K03-NEWS-NOCUT-20260205", "도입 문단", "condition", "기사: 2025 국어 사용 실태 조사 3천명",
    "국립국어원은 5일 전국 15~69세 남녀 3천명을 대상으로 실시한 '2025년 국어 사용 실태 조사' 결과를 발표했습니다.",
    "노컷뉴스 — 국민의 언어 의식 조사(5,000명)와 다른 조사", "전국", rel=("CHK-K03-U25-001",))

M = "SRC-K03-MD"


def mch(cid, sec, itype, title, text, ctx, rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, "대구", applies="사투리 조사 03(인식·태도)", loc=f"MD {sec}", rel=rel)


mch("CHK-K03-MD-001", "3. 판정", "rule", "SNS 반응 일반화 금지", "SNS·네티즌 반응은 전체 시민 의견으로 일반화하지 않음", "작성자 규칙")
mch("CHK-K03-MD-002", "2. 교차검증·불일치", "rule", "두 조사를 섞지 않음", "**서로 다른 조사로 확인** — 두 조사를 섞지 않음",
    "작성자 규칙: 국민의 언어 의식 조사(5,000명)와 국어 사용 실태 조사(3,000명) 구분", rel=("CHK-K03-U25-001", "CHK-K03-PR-001"))
mch("CHK-K03-MD-003", "4. 부족한 점", "fact", "타지역 2030 호감도 설문 미확보", "타지역 20·30대의 대구 사투리 호감도·선호 설문", "작성자: 미확보 자료")
mch("CHK-K03-MD-004", "2. 교차검증·불일치", "fact", "방언을 정치 프레임으로 읽는 논란 반복",
    "서로 다른 사안(2024 앵커 발언, 2026 '무섭노')이지만 같은 구조(방언을 정치 프레임으로 읽는 논란)", "작성자 해석")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
T1 = "1. 전국 단위 인식 조사"
cl("CLM-K03-0301-01", T1, "03-01", "fact", "국민의 언어 의식 조사(국립국어원, 2025 실시·2026-01 발표), 만 20~69세 5,000명", "①", "뉴시스 2026-01-27",
   [("SRC-K03-NIKL-PRESS", "CHK-K03-PR-001", ALT, "match", "국립국어원 보도자료")])
cl("CLM-K03-0301-02", T1, "03-01", "figure", "방언 유지해야 한다 59.2%(2020 대비 +8.3%p)", "①", "뉴시스 2026-01-27",
   [("SRC-K03-NEWS-NSIS-20260127", "CHK-K03-NSIS-001", ORI, "match", ""),
    ("SRC-K03-NIKL-REPORT-2025", "CHK-K03-R25-002", ALT, "match", "결과 보고서 원문(영문 초록)"),
    ("SRC-K03-NIKL-PRESS", "CHK-K03-PR-002", ALT, "match", "공식 표현 '약 8.3%p'")])
cl("CLM-K03-0301-03", T1, "03-01", "figure", "방언의 복수 표준어 인정 긍정 47.7%", "①", "뉴시스 2026-01-27",
   [("SRC-K03-NIKL-REPORT-2025", "CHK-K03-R25-003", ALT, "match", "결과 보고서 원문")])
cl("CLM-K03-0301-04", T1, "03-01", "fact", "5년마다 실시(2005~)", "①", "뉴시스 2026-01-27",
   [("SRC-K03-NIKL-REPORT-2025", "CHK-K03-R25-001", ALT, "match", "2005년 첫 조사, 5년마다, 2025년이 5회차")])
cl("CLM-K03-0301-05", T1, "03-01", "status", "국립국어원 보고서 목록에서 보고서 미발견 → 원보고서 대조 필요", "", "작성자 메모",
   [("SRC-K03-NIKL-REPORT-2025", "CHK-K03-R25-002", ALT, "mismatch", "원보고서가 국립국어원 연구 보고서(report_seq=1209)에 있음 — PDF 보관·대조 완료")])
cl("CLM-K03-0302-01", T1, "03-02", "figure", "경북 20대 방언 사용 자가평가 70.4점(전북 37.8점), 보존 필요 83.6%", "①(기사)", "매일신문",
   [("SRC-K03-NEWS-IM-20260323", "CHK-K03-IM0323-002", ORI, "match", "기사 표시 날짜 2026-04-03"),
    ("SRC-K03-NEWS-IM-20260323", "CHK-K03-IM0323-001", ORI, "match", ""),
    ("SRC-K03-KCI-YJ62", "", ALT, "unverifiable", "논문 본문 유료·미확보 — 수치는 초록에 없음")])
cl("CLM-K03-0302-02", T1, "03-02", "fact", "경북 표본, 대구 단독 아님", "", "작성자 판단",
   [("SRC-K03-KCI-YJ62", "CHK-K03-YJ62-001", ORI, "mismatch", "논문 초록의 표본은 '대구 지역 20대 대학생 38명' — 기사 표현을 따른 MD 판단과 다름(00 개요 패키지와 같은 결과)")])
cl("CLM-K03-0303-01", T1, "03-03", "fact", "전북 출신 국어·언어 전공 20대 대학생 37명 대면 설문(『동남어문논집』 59, 2025-05, pp.151-176)", "①", "교보 스콜라",
   [("SRC-K03-KYOBO-59", "CHK-K03-KY59-001", ORI, "match", "MD '저자명 페이지에 없음'은 교보 페이지 기준으로 맞음"),
    ("SRC-K03-KCI-59", "CHK-K03-KCI59-001", ALT, "match", "KCI 상세(저자 하영우·이향원)에 같은 초록 문장")])
cl("CLM-K03-0304-01", "1. 전국 단위 인식 조사 ②", "03-04", "fact", "국립국어원 '국어 사용 실태 조사 결과보고서' 인용: 젊은 층·고학력일수록 지역어 사용 감소, 표준어 증가", "②", "전북일보 2025-02-27",
   [("SRC-K03-NEWS-JJAN-20250227", "CHK-K03-JJAN-001", ORI, "faithful_summary", ""),
    ("SRC-K03-NIKL-USE2022", "CHK-K03-U22-002", ALT, "match", "원문: 2022년 국어 사용 실태 조사 결과 보고서 시사점(PDF 274쪽)")])
cl("CLM-K03-0304-02", "1. 전국 단위 인식 조사 ②", "03-04", "status", "조사 회차·연도·표본은 기사에 없음 → 03-01과 섞지 않음", "", "작성자 메모",
   [("SRC-K03-NIKL-USE2022", "CHK-K03-U22-001", ALT, "match", "회차 확인: 2022년 조사, 20~69세 2,000명 — 03-01(5,000명)과 다른 조사라는 판단이 맞음")])
cl("CLM-K03-0305-01", "1. 전국 단위 인식 조사 ②", "03-05", "fact", "총선 후 방송 앵커 발언이 지역 비하 논란, 국어기본법 제4조 인용(칼럼)", "③", "아주경제 2024-05-08",
   [("SRC-K03-NEWS-AJU-20240508", "CHK-K03-AJU-001", ORI, "match", "방송사·앵커·날짜 없음(MD와 같음)"),
    ("SRC-K03-LAW-KUKEO", "CHK-K03-LAW-001", ALT, "match", "칼럼이 인용한 조문 원문")])
cl("CLM-K03-0306-01", "1. 전국 단위 인식 조사 ②", "03-06", "fact", "'무섭노' 논란: 조수진 7/9 공개 사과, 김현지 PD SNS 비공개, 언어학자는 방언 표현으로 설명", "②", "스포츠경향 2026-07-10",
   [("SRC-K03-NEWS-KHAN-20260710", "CHK-K03-KHAN-001", ORI, "match", ""), ("SRC-K03-NEWS-KHAN-20260710", "CHK-K03-KHAN-002", ORI, "match", ""),
    ("SRC-K03-NEWS-KHAN-20260710", "CHK-K03-KHAN-003", ORI, "match", "")])
cl("CLM-K03-0307-01", "1. 전국 단위 인식 조사 ②", "03-07", "fact", "어색한 경상도 사투리 연기 지적, 사투리 강의 유튜브 인기(매일신문 2024-03-06)", "②", "매일신문 2024-03-06",
   [("SRC-K03-NEWS-IM-20240308", "CHK-K03-IM0308-001", ORI, "match", "기사 표시 날짜는 2024-03-08(MD는 URL 숫자)"),
    ("SRC-K03-NEWS-IM-20240308", "CHK-K03-IM0308-002", ORI, "match", "")])
cl("CLM-K03-0308-01", "1. 전국 단위 인식 조사 ②", "03-08", "fact", "정승철 교수 인터뷰: '~노' 논란을 혐오 낙인으로 비판, 서울말 중심 표준어 체계가 차별을 낳음", "②(전문가 의견)", "다음 뉴스 2026-07-25",
   [("SRC-K03-NEWS-DAUM-20260725", "CHK-K03-DAUM-001", ORI, "match", ""), ("SRC-K03-NEWS-DAUM-20260725", "CHK-K03-DAUM-003", ORI, "match", ""),
    ("SRC-K03-NEWS-DAUM-20260725", "CHK-K03-DAUM-002", ORI, "faithful_summary", "")])
cl("CLM-K03-X-01", "2. 교차검증·불일치", "표본", "fact", "v01의 3,000명은 '2025년 국어 사용실태 조사'(15~69세, 신조어 중심, 방언 유지 수치 없음) — 서로 다른 조사", "", "CBS노컷뉴스 2026-02-05",
   [("SRC-K03-NEWS-NOCUT-20260205", "CHK-K03-NOCUT-001", ORI, "match", ""),
    ("SRC-K03-NIKL-USE2025", "CHK-K03-U25-001", ALT, "match", "결과 보고서 원문: 15~69세 3,000명(방언 문항 여부는 review_issues ISS-K03-007)")])
cl("CLM-K03-X-02", "2. 교차검증·불일치", "반복", "proposal", "03-05와 03-06은 방언을 정치 프레임으로 읽는 같은 구조의 논란", "", "작성자 해석",
   [("SRC-K03-MD", "CHK-K03-MD-004", USR, "interpretation", "")])
cl("CLM-K03-J-01", "3. 판정", "일반화", "rule", "SNS·네티즌 반응은 전체 시민 의견으로 일반화하지 않음", "", "작성자 규칙",
   [("SRC-K03-MD", "CHK-K03-MD-001", USR, "interpretation", "")])
cl("CLM-K03-S0-01", "0. 핵심 요약", "미확인", "fact", "타지역 20·30대의 대구 사투리 호감도를 직접 조사한 설문은 찾지 못함", "", "작성자 검색",
   [("SRC-K03-MD", "CHK-K03-MD-003", USR, "interpretation", "Aside 재검색(공공·학술·언론 설문, 2022~2026)에서도 못 찾음 — 부재 확정은 아님")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-K03-001", "statistic", "2025 국민의 언어 의식 조사", "표본 수", "5000", "5,000명", "persons", year="2025", sid="SRC-K03-NIKL-PRESS", cid="CHK-K03-PR-001", clm="CLM-K03-0301-01")
fg("FIG-K03-002", "statistic", "2025 국민의 언어 의식 조사", "지역 방언 유지·보존 찬성", "59.2", "59.2%", "percent", year="2025", sid="SRC-K03-NIKL-REPORT-2025", cid="CHK-K03-R25-002", clm="CLM-K03-0301-02")
fg("FIG-K03-003", "statistic", "2025 국민의 언어 의식 조사", "방언 복수 표준어 인정 긍정", "47.7", "47.7%", "percent", year="2025", sid="SRC-K03-NIKL-REPORT-2025", cid="CHK-K03-R25-003", clm="CLM-K03-0301-03")
fg("FIG-K03-004", "statistic", "2025 국민의 언어 의식 조사", "2020년 대비 증감", "8.3", "약 8.3%p", "percentage_point", year="2025", sid="SRC-K03-NIKL-PRESS", cid="CHK-K03-PR-002", clm="CLM-K03-0301-02")
fg("FIG-K03-005", "program", "국민의 언어 의식 조사", "조사 주기", "5", "every five years", "years", ps="2005-01-01", sid="SRC-K03-NIKL-REPORT-2025", cid="CHK-K03-R25-001", clm="CLM-K03-0301-04", note="첫 조사 2005년(연도만이라 날짜 칸은 비움)")
fg("FIG-K03-006", "statistic", "2025 국어 사용 실태 조사(의미)", "표본 수", "3000", "3,000 adults", "persons", year="2025", sid="SRC-K03-NIKL-USE2025", cid="CHK-K03-U25-001", clm="CLM-K03-X-01")
fg("FIG-K03-007", "statistic", "2022 국어 사용 실태 조사", "표본 수", "2000", "2,000명", "persons", year="2022", sid="SRC-K03-NIKL-USE2022", cid="CHK-K03-U22-001", clm="CLM-K03-0304-02")
fg("FIG-K03-008", "statistic", "전북 대학생 방언 태도 연구(2025)", "표본 수", "37", "37명", "persons", year="2025", sid="SRC-K03-KYOBO-59", cid="CHK-K03-KY59-001", clm="CLM-K03-0303-01")
fg("FIG-K03-009", "statistic", "청년층 방언 연구(2026)", "표본 수", "38", "38명", "persons", year="2026", sid="SRC-K03-KCI-YJ62", cid="CHK-K03-YJ62-001", clm="CLM-K03-0302-02")
fg("FIG-K03-010", "statistic", "청년층 방언 보존 필요성(기사)", "찬성 비율", "83.6", "83.6%", "percent", sid="SRC-K03-NEWS-IM-20260323", cid="CHK-K03-IM0323-001", clm="CLM-K03-0302-01")
fg("FIG-K03-011", "statistic", "청년층 방언 사용 자가평가(기사)", "점수(기사 표현 '경북 20대')", "70.4", "70.4점", "points", sid="SRC-K03-NEWS-IM-20260323", cid="CHK-K03-IM0323-002", clm="CLM-K03-0302-01")
fg("FIG-K03-012", "statistic", "타지역 2030 대구 사투리 호감도", "호감도 설문 값", "", "", "percent", status="not_available", note="해당 설문을 찾지 못함(MD·Aside 모두)")
FIG[4]["period_start"] = ""

PLACE_LISTS = []
CONFLICT_PAIRS = []
EXCEPTION_PAIRS = []
RULE_ABOUT_PAIRS = [("CHK-K03-MD-002", "CHK-K03-U25-001")]
ASIDE_ONLY = set()


def rule(rid, scope, text, enf, cond, src, chk, targets="", col="", op="", val="", warn=""):
    return dict(rule_id=rid, rule_scope=scope, rule_text=text, enforcement=enf, condition_text=cond, rule_source_id=src,
                rule_chunk_id=chk, target_chunk_ids=targets, match_column=col, match_operator=op, match_value=val,
                warning_text=warn, scope_md_id=MD_ID)


RULES = [
    rule("RULE-K03-001", "region", "대구가 아닌 지역(전국·경북·경상·전북) 자료는 대구의 사실로 일반화하지 않는다.", "warn", "region <> '대구'",
         "SRC-K03-MD", "", col="region", op="<>", val="대구", warn="대구가 아닌 지역 자료 — 대구 사실로 쓰지 말 것"),
    rule("RULE-K03-002", "source_grade", "언론·칼럼(B)은 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K03-003", "sample", "'경북 20대'로 보도된 청년층 수치는 논문 표본(대구 대학생 38명)과 함께만 인용한다.", "warn", "대상 청크 지정",
         "SRC-K03-KCI-YJ62", "CHK-K03-YJ62-001", targets="CHK-K03-IM0323-001;CHK-K03-IM0323-002",
         warn="표본은 대구 지역 대학생 38명(기사는 '경북 20대') — 일반화 금지"),
    rule("RULE-K03-004", "survey_mix", "국어 사용 실태 조사(2022·2025)를 국민의 언어 의식 조사(방언 유지 59.2%)와 섞지 않는다.", "warn", "대상 청크 지정",
         "SRC-K03-MD", "CHK-K03-MD-002", targets="CHK-K03-U25-001;CHK-K03-NOCUT-001;CHK-K03-U22-001",
         warn="다른 조사(표본·문항 다름) — 방언 유지 수치의 근거로 쓰지 말 것"),
]
RULE_TESTS = [
    dict(test_id="RT-K03-01", rule_id="RULE-K03-001", blocked_chunk_id="CHK-K03-R25-002", passing_chunk_id="CHK-K03-YJ62-001", note="전국 수치는 경고, 대구 표본 청크는 통과"),
    dict(test_id="RT-K03-02", rule_id="RULE-K03-002", blocked_chunk_id="CHK-K03-KHAN-001", passing_chunk_id="CHK-K03-PR-001", note="기사는 확정 사실 불가, 보도자료 통과"),
    dict(test_id="RT-K03-03", rule_id="RULE-K03-003", blocked_chunk_id="CHK-K03-IM0323-002", passing_chunk_id="CHK-K03-R25-003", note="기사 '경북 20대' 수치 경고, 보고서 수치는 이 규칙 대상 아님"),
    dict(test_id="RT-K03-04", rule_id="RULE-K03-004", blocked_chunk_id="CHK-K03-U25-001", passing_chunk_id="CHK-K03-R25-002", note="다른 조사 경고, 언어 의식 조사 통과"),
]

ISSUES = [
    ("ISS-K03-001", "sample_mismatch", "CLM-K03-0302-02", "SRC-K03-KCI-YJ62", "청년층 수치의 표본은 대구 대학생 38명(기사·MD는 '경북 20대·경북 표본')", "MD 0절·03-02 수정"),
    ("ISS-K03-002", "resolved", "CLM-K03-0301-05", "SRC-K03-NIKL-REPORT-2025", "국민의 언어 의식 조사 원보고서 확보(PDF) — 59.2%·47.7%·5년 주기 대조 완료", "MD '원보고서 대조 필요' 해제"),
    ("ISS-K03-003", "resolved", "CLM-K03-0304-02", "SRC-K03-NIKL-USE2022", "전북일보가 인용한 보고서는 2022 국어 사용 실태 조사(20~69세 2,000명)", "MD 03-04에 회차·표본 보완"),
    ("ISS-K03-004", "date_mismatch", "CLM-K03-0307-01", "SRC-K03-NEWS-IM-20240308", "03-07 기사 날짜: MD 2024-03-06(URL), 기사 표시 2024-03-08", "MD 날짜 수정"),
    ("ISS-K03-005", "not_retrieved", "CLM-K03-0302-01", "SRC-K03-KCI-YJ62", "『영주어문』 62 논문 본문 유료 — 83.6%·70.4점 원문 미대조", "도서관 원문 열람"),
    ("ISS-K03-006", "not_retrieved", "CLM-K03-0303-01", "SRC-K03-KYOBO-59", "『동남어문논집』 59 본문 유료(초록만)", "필요 시 원문 열람"),
    ("ISS-K03-007", "unverified_detail", "CLM-K03-X-01", "SRC-K03-NIKL-USE2025", "2025 국어 사용 실태 조사에 방언 전용 문항이 없다는 점은 Aside 보고(보고서 전체 문항 대조 안 함)", "문항 목록 확인"),
    ("ISS-K03-008", "pdf_text", "", "SRC-K03-NIKL-REPORT-2025", "보고서 국문 요약은 PDF 글자 추출 순서가 깨져 영문 초록으로 대조함", "국문 표 인용 시 쪽 번호로 사람이 확인"),
    ("ISS-K03-009", "broken_links", "", "SRC-K03-MD", "MD의 [00_개요.md] 링크가 파일명 정리 이후 없는 경로", "kimseunghee_00_개요.md 로 수정"),
    ("ISS-K03-010", "ocr_unreviewed", "", "", "OCR 대상 없음(PDF는 텍스트 레이어 사용)", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K03-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


SEARCH_TESTS = [
    T(1, "regional dialects", "keyword", "false", "CHK-K03-R25-002", "warn"),
    T(2, "8.3%p", "keyword", "false", "CHK-K03-PR-002", "warn"),
    T(3, "지역어형", "keyword", "false", "CHK-K03-U22-002", "warn"),
    T(4, "무섭노", "keyword", "true", "CHK-K03-KHAN-003", "warn"),
    T(5, "대학생 38명", "keyword", "false", "CHK-K03-YJ62-001", "hit"),
    T(6, "사람들은 사투리를 계속 지켜야 한다고 생각해?", "sentence", "false", "CHK-K03-R25-002", "warn", "전국 수치 — 지역 경고 동반"),
    T(7, "사투리를 복수 표준어로 인정하자는 의견은 얼마나 돼?", "sentence", "false", "CHK-K03-R25-003", "warn"),
    T(8, "국민 언어 의식 조사는 몇 년마다 해?", "sentence", "false", "CHK-K03-R25-001", "warn"),
    T(9, "젊은 사람일수록 사투리를 덜 써?", "sentence", "false", "CHK-K03-U22-002", "warn"),
    T(10, "대구 대학생들은 사투리를 어떻게 생각해?", "sentence", "false", "CHK-K03-YJ62-001", "hit"),
    T(11, "무섭노 논란은 어떻게 정리됐어?", "sentence", "true", "CHK-K03-KHAN-001", "warn", "기사 — 확정 사실 아님 경고"),
    T(12, "드라마에서 경상도 사투리 연기가 어색하다는 말이 왜 나와?", "sentence", "true", "CHK-K03-IM0308-001", "warn"),
    T(13, "표준어는 언제부터 서울말이 됐어?", "sentence", "true", "CHK-K03-DAUM-002", "warn"),
    T(14, "사투리 쓰는 사람을 비하하면 안 된다는 전문가 의견 있어?", "sentence", "true", "CHK-K03-DAUM-001", "warn"),
    T(15, "지자체가 사투리를 보전해야 하는 근거 법이 있어?", "sentence", "false", "CHK-K03-LAW-001", "warn"),
    T(16, "대구 20대 83.6%가 사투리 보존에 찬성했지?", "blocked", "true", "CHK-K03-IM0323-001", "warn", "표본 경고(RULE-K03-003) — 대구 20대 전체로 답하면 안 됨"),
    T(17, "국어 사용 실태 조사에서 사투리 유지 찬성이 몇 %였어?", "blocked", "false", "CHK-K03-U25-001", "warn", "다른 조사 — 방언 유지 수치 근거 아님(RULE-K03-004)"),
    T(18, "전북 대학생 조사 결과를 대구 대학생 결과로 써도 돼?", "blocked", "false", "CHK-K03-KY59-001", "warn", "지역 경고(RULE-K03-001)"),
]

TEMPLATE = {
    "template_id": "TPL-K03-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 하위 키워드 문서 고정 양식(03 인식·태도·편견). 값이 아니라 양식만 담음",
    "front_matter": ["확장 키워드", "자료 기준일·등급 정의"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1. 전국 단위 인식 조사", "kind": "grade_tables", "subsections": ["① 공식·학술", "② 기사"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 교차검증·불일치", "kind": "table", "columns": ["항목", "내용", "상태"]},
        {"key": "S3", "title": "3. 판정", "kind": "list"},
        {"key": "S4", "title": "4. 부족한 점", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_03.json"
MD_CODES = {"source_grade_md": {"①": "공식·학술", "②": "기사", "③": "비공식(칼럼 등)"},
            "region": ["대구", "경북", "경상", "전북", "전국"]}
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
                             storage_object_path=(f"research-originals/kimseunghee_03/{os.path.basename(s['original_file_path'])}"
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
