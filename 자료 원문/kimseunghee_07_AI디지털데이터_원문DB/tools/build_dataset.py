# -*- coding: utf-8 -*-
"""kimseunghee_07_AI디지털데이터.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K07 을 붙인다(kb 스키마 공유).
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
COMMON_DB = os.path.join(os.path.dirname(PKG), "_common", "database")   # 공통 적재·검증 코드
COMMON_TOOLS = os.path.join(os.path.dirname(PKG), "_common", "tools")
PKG_CODE = "K07"
ACCESSED = "2026-11-30"
VERSION = "v2"   # v2: kb v2 구조로 갱신하며 제목·인용 범위를 다시 맞춤(2026-11-30)

MD_ID = "MD-K07"
MD_PATH = "local 리서치/kimseunghee_07_AI디지털데이터.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "629db733eba8efea1424f82317f1ed5c2ddc0c8f"
MD_BLOB = "4f72f66fe2cb86eb114b96bf56a5d8716a63fc02"
MD_SOURCE_ID = "SRC-K07-MD"
MD_TITLE = "07. AI·디지털 기술·데이터"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main 629db73, blob 4f72f66. 원본은 originals/SRC-K07-MD.md"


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


AIHUB_R = "AI허브(한국지능정보사회진흥원) 공개 페이지·문서"
SNAP_R = "기업·개인 누리집 — 원문 재배포 안 함, URL과 짧은 발췌만 기록"
U119 = "https://aihub.or.kr/aihubdata/data/view.do?currMenu=115&topMenu=100&aihubDataSe=data&dataSetSn=119"
U715 = "https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71517"


def SNAP(id_, title, pub_name, url, pub, basis, snap, sha, notes="", grade="D"):
    return S(id_, title, pub_name, "official_web", grade, url, pub, basis, "확인일 현재 페이지", "aside + curl", "url_only_copyright",
             "reference_only", SNAP_R, notes, snapshot=snap, snapshot_sha=sha)


SOURCES = [
    S("SRC-K07-MD", "07. AI·디지털 기술·데이터 (kimseunghee_07_AI디지털데이터.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·미확보 메모의 원본으로만 사용"),
    S("SRC-K07-AIHUB-119", "AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지", "한국지능정보사회진흥원(NIA) AI허브 / 수행기관(주관) 솔트룩스", "open_data", "S",
      U119, "", "페이지 '구축년도 : 2020, 갱신년월 : 2026-07'(일 없음)", "버전 1.4(2026-07-22)", "curl", "stored", "approved", AIHUB_R,
      "페이지 표기 지역은 '경상도지역'뿐 — 시·도별 화자 수·비율 없음. 화자 메타에 출생지·주 성장지·현 거주지 항목 있음"),
    S("SRC-K07-AIHUB-119-MANUAL", "한국어 방언 발화 데이터(경상도) 데이터 설명서(PDF)", "한국지능정보사회진흥원(NIA) AI허브 / 솔트룩스", "official_attachment", "S",
      U119, "", "문서에 발행일 없음", "데이터 설명서", "aside + curl", "stored", "approved", AIHUB_R,
      "JSON 예시에 출생지·주 성장지 '대구' 화자가 있음. 시·도별 화자 분포표는 없음",
      attach="https://aihub.or.kr/file/down.do?fileSn=8028&dataMnlFileSn=8028&dataSetSn=119", ext=".pdf"),
    S("SRC-K07-AIHUB-71517", "AI허브 — 중·노년층 한국어 방언 데이터(강원도, 경상도) 데이터 소개 페이지", "한국지능정보사회진흥원(NIA) AI허브 / 수행기관(주관) 엠티데이타",
      "open_data", "S", U715, "", "페이지 '구축년도 : 2022, 갱신년월 : 2025-09'(일 없음)", "버전 1.3(2025-09-22)", "curl", "stored", "approved", AIHUB_R,
      "경상도 화자 수·세부 지역(대구) 없음"),
    S("SRC-K07-AIHUB-71517-MANUAL", "중노년층 방언 데이터 데이터설명서(HWP)", "한국지능정보사회진흥원(NIA) AI허브 / 엠티데이타", "official_attachment", "S",
      U715, "", "문서에 발행일 없음", "데이터설명서", "aside + curl", "stored", "approved", AIHUB_R,
      "설명서의 성별·연령 비율은 강원+경상 합계 기준(페이지의 경상도 단독 비율과 다른 숫자). 라벨에 거주 도·거주 읍/군/시 항목 있음",
      attach="https://aihub.or.kr/file/down.do?fileSn=19802&dataMnlFileSn=19802&dataSetSn=71517", ext=".hwp"),
    S("SRC-K07-AIHUB-POLICY", "AI허브 이용정책", "한국지능정보사회진흥원(NIA) AI허브", "official_web", "S",
      "https://aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105", "", "페이지에 시행일 없음", "확인일 현재 게시본", "curl", "stored", "approved",
      AIHUB_R, "데이터셋별 별도 정책이 있을 수 있음(같은 페이지에 KETI 데이터 정책이 따로 있음)"),
    S("SRC-K07-MSIT-20210618", "국민과 함께 채운 데이터댐 본격개방(보도자료 hwpx)", "과학기술정보통신부·한국지능정보사회진흥원", "press_release", "S",
      "https://www.msit.go.kr/bbs/view.do?sCode=user&mId=307&mPid=208&bbsSeqNo=94&nttSeqNo=3180375", "2021-06-18", "보도자료 2021-06-18",
      "첨부 hwpx", "aside + curl", "stored", "approved", OFF_R, "뉴시스·뉴스토마토 2021-06-18 기사의 원 보도자료. '무료'·'무상' 표현 없음",
      attach="https://www.msit.go.kr/ssm/file/fileDown.do?atchFileNo=33896&fileOrd=3", ext=".hwpx"),
    S("SRC-K07-NIKL-CORPUS-2021", "국립국어원 지역어 말뭉치 2021(버전 1.0) 설명 문서(PDF)", "국립국어원(모두의 말뭉치)", "official_attachment", "S",
      "https://kli.korean.go.kr/corpus", "2025-02-28", "문서 '공개일 (버전 1.0) 2025. 2. 28.'", "버전 1.0", "aside + curl", "stored", "approved", OFF_R,
      "MD에 없는 공공 말뭉치(Aside가 찾음). 조사 지점 10곳에 대구는 없음(2021 세대별·지역별 언어 다양성 조사: 경북은 경주 — K04 패키지 CHK-K04-DV-001 참조)",
      attach="https://kli.korean.go.kr/images/des/232/NIKL%20Korean%20Dialects%20Corpus%202021_v1.0.pdf", ext=".pdf"),
    NEWS("SRC-K07-NEWS-NSIS-20210618", "과기부, 인공지능 학습용 데이터 170종 오늘부터 본격 개방", "뉴시스(이진영 기자)",
         "https://mobile.newsis.com/view/NISX20210618_0001480972", "2021-06-18", "'기사등록 2021/06/18 10:00:00'", "nsis_2021.html",
         "160da814271f7ae0e95646bf8f2ca9d7c15678325c34af319f6902b8af9b50a2", "MD 07-03 출처(기간 외)"),
    NEWS("SRC-K07-NEWS-TOMATO-20210618", "전국 사투리까지 담은 5억개 AI 학습용 데이터 개방", "뉴스토마토(배한님 기자)",
         "https://newstomato.com/ReadNews.aspx?no=1052894", "2021-06-18", "'2021-06-18 17:22:28'", "tomato_2021.html",
         "e94fc4033b4688b6437fe1e5f8d1ef2b7a8b1c188a8ffb1cd69339dba2da23a9", "MD 07-03 출처(기간 외)"),
    NEWS("SRC-K07-NEWS-HERALD-20260118", "페르소나AI, 소버린AI 위한 사투리인식 음성AI 모델 공개", "미주헤럴드경제",
         "https://www.heraldk.com/article/2026011816000007533", "2026-01-18", "'기사입력 : 2026-01-18 16:00'", "herald_2026.html",
         "9bc7aaee039fab6c77682041245862fbcfbb0e1a6391208b5fdc892da8915805", "MD 07-04 출처(기업 주장 전달 기사)"),
    NEWS("SRC-K07-NEWS-DH-20201012", "\"사투리를 표준어로\"...울산대, 변환 프로그램 개발", "대학저널(dhnews, 이승환 기자)",
         "https://dhnews.co.kr/news/view/179521928420378", "2020-10-12", "'기사승인 : 2020-10-12 08:00:00'", "dh_2020.html",
         "282439055238fbc99475f412e5992bd3236d5294052c029dafc5c3414ff38968", "MD 07-07 출처(05-07과 같은 기사, 기간 외)"),
    SNAP("SRC-K07-PERSONA-NEWS", "페르소나AI, 소버린AI 위한 사투리인식 음성AI 모델 공개(회사 소식)", "페르소나에이아이", "http://personaai.co.kr/news/view/139",
         "2026-06-04", "'작성일 : 2026.06.04'", "persona_139.html", "f6c24284f054517a4060e41020f347c68dc7f47a761b892bd7c943d1483100db",
         "회사 공식 소식(기업 주장). 기사(2026-01-18)와 같은 문장"),
    SNAP("SRC-K07-CES-MENTORLENS", "CES Innovation Awards 2026 — MentorLens(Persona AI)", "CTA(CES 주최)",
         "https://www.ces.tech/ces-innovation-awards/2026/mentorlens-ai-tutor-glass-supporting-personalized-studies-for-everyone", "",
         "페이지에 날짜 없음", "ces_mentorlens.html", "1e02ab30ed90b4b7bf24f5d39f3970da5203dedd7a281e743c06bf2ee5eb8d5b",
         "CES 공식 수상작 페이지 — 수상작은 AI 튜터 안경(사투리 음성인식 모델 아님)"),
    SNAP("SRC-K07-ALCHERA-BLOG", "\"로컬 목소리 다 모았다\" 지역 장벽 깨는 '사투리 음성 데이터 구축'", "알체라(기업 블로그)",
         "https://www.alchera.ai/resource/blog/data-dialect-voice-data-construction", "2026-05-22", "블로그 표시 '2026-05-22'", "alchera.html",
         "6540ef2e284164d5e4dab52c7ba6883689ac3b574f59a53bc7cc24c12035668e", "MD 07-05 출처 — 일반론이라 근거로 쓰지 않음"),
    SNAP("SRC-K07-WIKIDOCS-195839", "사투리 번역 — 생성 AI 활용기: 챗GPT(ChatGPT)로 이런 일도 할 수 있다", "위키독스(개인 저자)", "https://wikidocs.net/195839",
         "2025-04-21", "'마지막 편집일시 : 2025년 4월 21일'(최초 작성 2023. 4. 25.)", "wikidocs.html",
         "8edaaf792a4cf6f96e25dba8063ca5013b1e911024d34fea81ba488bdb52ff65", "MD 07-06 출처 — MD는 HTTP 403으로 미확인이었으나 확인일에는 열림. 예문은 '부산 말'"),
    SNAP("SRC-K07-INTERAI-DIALECT", "InterAI 전국 사투리 번역기", "메타커뮤니케이션센터 주식회사", "https://interai.kr/dialect", "", "페이지에 날짜 없음",
         "interai.html", "0e8c4346a4e80f61374d3f26974efd50226aac7e07595c5202b2a9b19d99af3a", "MD에 없는 상용 웹 서비스(Aside가 찾음). 번역 품질은 확인 안 함"),
    SNAP("SRC-K07-TOOLNJOY-GS", "경상도 사투리 변환기(툴앤조이)", "툴앤조이컴퍼니", "https://toolnjoy.com/dialect-converter/gyeongsang", "", "페이지에 날짜 없음",
         "toolnjoy.html", "36592b71b4b85f43ae41023b7f4723b38aeaf2b78c9d045b1db70cc82b24d82c", "MD에 없는 무료 웹 도구(Aside가 찾음). 변환 품질은 확인 안 함"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def nch(cid, sid, blk, itype, title, text, ctx, region, period="", rel=()):
    ch(cid, sid, "본문", blk, "sentence", itype, title, text, ctx, region, "", "", period, "본문", rel)


A1, A1M, A2, A2M, PO, MS, NK = ("SRC-K07-AIHUB-119", "SRC-K07-AIHUB-119-MANUAL", "SRC-K07-AIHUB-71517", "SRC-K07-AIHUB-71517-MANUAL",
                                "SRC-K07-AIHUB-POLICY", "SRC-K07-MSIT-20210618", "SRC-K07-NIKL-CORPUS-2021")
N1 = "AI허브 '한국어 방언 발화(경상도)'"
N2 = "AI허브 '중·노년층 한국어 방언 데이터(강원도, 경상도)'"
ch("CHK-K07-A1-001", A1, "데이터 통계", "구축 내용 및 제공 데이터량", "sentence", "figure", "경상도 방언 발화: 화자 2000명 이상, 3000시간 이상",
   "조용한 환경에서 경상도 지역 2000명 이상의 10대 ~ 60대 의 연령별 화자가 발화한 3000 시간 이상의 음성 데이터와 맵핑 된 담화 텍스트 말뭉치",
   N1 + " 규모 — 경상도 전체(대구 단독 아님)", "경상", applies="경상도 지역 10~60대 화자", period="구축 2020", loc="데이터 소개 '구축 내용 및 제공 데이터량'",
   rel=("CHK-K07-A1-002", "CHK-K07-A1-007"))
ch("CHK-K07-A1-002", A1, "데이터 통계", "구축 내용 및 제공 데이터량", "sentence", "figure", "방언-표준어 대응쌍 전사 50만건 이상",
   "원본 방언 텍스트 및 방언에 대응하는 표준어 대응쌍을 포함하여 전사한 50 만건 이상 어절 데이터 셋",
   N1 + " — 사투리와 표준어가 짝지어진 전사 데이터", "경상", period="구축 2020", loc="데이터 소개 '구축 내용 및 제공 데이터량'", rel=("CHK-K07-A1-001",))
ch("CHK-K07-A1-003", A1, "데이터 개요", "신청 조건", "sentence", "condition", "내국인만 데이터 신청 가능",
   "※ 내국인만 데이터 신청이 가능합니다.", N1 + " 신청 조건", "경상", applies="데이터 신청자", loc="데이터 페이지 상단", rel=("CHK-K07-PO-002",))
ch("CHK-K07-A1-004", A1, "데이터 변경이력", "버전 표", "table_row", "fact", "변경 이력: 1.0 최초 개방 2021-06-30, 1.4 비식별화 2026-07-22",
   "버전 일자 변경내용 비고\n1.4 2026-07-22 데이터 보완 개인정보 비식별화(변경)\n1.0 2021-06-30 데이터 개방 데이터 최초 개방",
   N1 + " 최초 개방일과 최신 버전", "경상", period="2021-06-30~2026-07-22", loc="데이터 변경이력 표", rel=("CHK-K07-MS-002",))
ch("CHK-K07-A1-005", A1, "소개", "소개", "sentence", "fact", "10대~60대 일상 대화 수집",
   "경상도 방언을 사용하는 10대~60대의 일상 대화를 수집하여, 수집된 음성을 문자로 실시간 변환하고, 인공지능 학습이 가능한 JSON 형태의 학습 데이터 셋을 구축",
   N1 + " 내용 — 일상 대화 음성과 텍스트", "경상", period="구축 2020", loc="데이터 소개", rel=("CHK-K07-A1-001",))
ch("CHK-K07-A1-006", A1, "구축 업체", "수행기관(참여)", "table_row", "fact", "참여 기관: 경북대학교산학협력단(데이터 구축 방법론)",
   "수행기관(주관) : 솔트룩스\n경북대학교산학협력단\n· 데이터 구축 방법론 개발",
   N1 + " 수행기관 — 주관 솔트룩스, 경북대 산학협력단 참여", "경상", period="구축 2020", loc="구축 업체 표", rel=("CHK-K07-A1-001",))
ch("CHK-K07-A1-007", A1, "소개", "수집 대상", "list", "condition", "수집 지역 표기는 '경상도지역'",
   "- 지역 (경상도지역)", N1 + "의 지역 표기 — 시·도별(대구·경북·부산·경남) 구분이나 비율은 페이지에 없음", "경상", loc="소개 표 '수집 대상'",
   rel=("CHK-K07-A1-008", "CHK-K07-A1M-001"))
ch("CHK-K07-A1-008", A1, "데이터 구조", "화자 정보 항목", "list", "fact", "화자 메타 정보: 출생지·주 성장지·현 거주지",
   "birthplace string Y 출생지\nprincipal_residence string Y 주 성장지\ncurrent_residence string Y 현 거주지",
   "데이터 안에 화자별 출생지·성장지·거주지가 들어 있음 — 내려받으면 대구 화자 비율을 직접 셀 수 있음", "경상", loc="데이터 구조 표(speaker)",
   rel=("CHK-K07-A1M-001",))
ch("CHK-K07-A1-009", A1, "활용 분야", "활용 분야", "sentence", "example", "활용: 음성인식·대화 플랫폼, AI 스피커 등",
   "인공지능 음성인식 플랫폼, 인공지능 대화 플랫폼 등에 주로 사용이 가능하며 관련된 제품 AI 스피커, 자율주행 차량, AI 기술 적용 가전제품등의 음성인식 기술이 적용되는 다양한 제품에 활용 가능.",
   N1 + " 활용 분야(페이지 설명)", "경상", loc="활용 분야", rel=("CHK-K07-PO-001",))
ch("CHK-K07-A1M-001", A1M, "데이터 구조 예시", "JSON 예시", "example", "example", "설명서 예시: 출생지·주 성장지가 '대구'인 화자",
   "\"birthplace\": \"대구\",\n\"pricipal_residence\": \"대구\",\n\"current_residence\": \"경북\",",
   "데이터 설명서의 JSON 예시에 대구 출생·성장 화자가 있음 — 대구 화자가 포함된다는 근거(예시 1건, 비율은 알 수 없음)", "대구",
   applies="예시 화자(30대 남성)", loc="데이터 설명서 JSON 예시", rel=("CHK-K07-A1-008", "CHK-K07-A1M-002"))
ch("CHK-K07-A1M-002", A1M, "화자 분류", "화자별 분류방법", "table_row", "condition", "설명서: 화자 분류 지역은 '경상도 지역'",
   "지역별 경상도 지역", "화자 분류 기준 — 지역은 경상도 한 단위(시·도별 목표 인원 없음)", "경상", loc="데이터 설명서 화자별 분류방법 표",
   rel=("CHK-K07-A1M-001",))

ch("CHK-K07-A2-001", A2, "소개", "소개", "sentence", "fact", "50대 이상 발화자의 방언 음성(따라말하기·질문답하기·2인대화)",
   "강원도, 경상도 지역의 50대 이상 발화자가 발화한 따라말하기(정형), 질문답하기(비정형), 2인대화(비정형) 의 방언 발화 음성 데이터",
   N2 + " 내용", "강원·경상", applies="50대 이상 화자", period="구축 2022", loc="데이터 소개", rel=("CHK-K07-A2-002",))
ch("CHK-K07-A2-002", A2, "데이터 통계", "데이터 구축 규모", "table_row", "figure", "경상도 1,202.9시간, 라벨 236,563건",
   "지역 종류 데이터 형태 규모\n경상도 원천 데이터 .wav 1,202.9시간 라벨링 데이터 .json 236,563건",
   N2 + " 경상도 분량 — 전체 2,004시간의 60%", "경상", period="구축 2022", loc="데이터 구축 규모 표", rel=("CHK-K07-A2-003", "CHK-K07-A2M-001"))
ch("CHK-K07-A2-003", A2, "데이터 통계", "구축년도·구축량", "sentence", "figure", "구축 2022년, 2,004시간",
   "데이터 구축년도/ 데이터 구축량 2022년/2,004시간", N2 + " 전체 규모(강원+경상)", "강원·경상", period="구축 2022", loc="데이터 개요 표",
   rel=("CHK-K07-A2-002",))
ch("CHK-K07-A2-004", A2, "데이터 분포", "연령대 비율", "table_row", "figure", "경상도 화자 연령: 50대 7%, 60대 26%, 70대 50%, 80대 17%",
   "구분 강원도 경상도\n50대 21% 7%\n60대 51% 26%\n70대 22% 50%\n80대 6% 17%",
   N2 + " 연령대 비율(표의 오른쪽 숫자가 경상도)", "경상", period="구축 2022", loc="데이터 분포 '연령대 비율' 표", rel=("CHK-K07-A2-005",))
ch("CHK-K07-A2-005", A2, "데이터 분포", "성별 비율", "table_row", "figure", "경상도 화자 성별: 남성 21%, 여성 79%",
   "구분 강원도 경상도\n남성 28% 21%\n여성 72% 79%",
   N2 + " 성별 비율(오른쪽이 경상도)", "경상", period="구축 2022", loc="데이터 분포 '성별 비율' 표", rel=("CHK-K07-A2-004", "CHK-K07-A2M-002"))
ch("CHK-K07-A2-006", A2, "데이터 성능 지표", "성능 지표 표", "table_row", "figure", "음성인식 CER 측정값 6.24%(기준 18%)",
   "번호 측정항목 AI TASK 학습모델 지표명 기준값 점수 측정값 점수\n2 음성인식 Speech Recognition Conformer CER 18 % 6.24 %",
   N2 + " 음성인식 글자 오류율(CER) — 강원·경상 전체 데이터 기준", "강원·경상", loc="데이터 성능 지표 표", rel=("CHK-K07-A2-002",))
ch("CHK-K07-A2-007", A2, "데이터 변경이력", "버전 표", "table_row", "fact", "변경 이력: 1.3 재개방 2025-09-22",
   "버전 일자 변경내용 비고\n1.3 2025-09-22 데이터 재개방", N2 + " 최신 버전", "강원·경상", period="2025-09-22", loc="데이터 변경이력 표",
   rel=("CHK-K07-A2-008",))
ch("CHK-K07-A2-008", A2, "데이터 개요", "신청 조건", "sentence", "condition", "내국인만 데이터 신청 가능(중·노년층 방언)",
   "※ 내국인만 데이터 신청이 가능합니다.", N2 + " 신청 조건", "강원·경상", applies="데이터 신청자", loc="데이터 페이지 상단", rel=("CHK-K07-PO-002",))
ch("CHK-K07-A2M-001", A2M, "구축 규모", "권역별 데이터 구축량(실제)", "list", "figure", "설명서: 경상도 1,202.9시간, 236,563건",
   "• 강원도   801.4 시간, 142,374 건\n• 경상도  1,202.9 시간, 236,563 건",
   N2 + " 설명서의 지역별 구축량 — 페이지 수치와 같음", "강원·경상", period="구축 2022", loc="데이터설명서 '권역별 데이터 구축량 - 실제'", rel=("CHK-K07-A2-002",))
ch("CHK-K07-A2M-002", A2M, "데이터 분포(실제)", "데이터셋1 - (강원,경상)", "list", "figure", "설명서: 데이터셋1 - (강원,경상) 성별·연령 비율",
   "데이터셋1 - (강원,경상)\n여성 : 73.59%, 남성 : 26.41%\n50대 : 12.56%, 60대 : 36.56%, 70대 : 39.31%, 80대 : 11.45%",
   "설명서 수치는 강원·경상을 합친 데이터셋1 기준 — 경상도 단독 비율(페이지: 여성 79%)과 다른 숫자이므로 섞어 쓰지 말 것", "강원·경상",
   period="구축 2022", loc="데이터설명서 2.1 데이터 분포(실제)", rel=("CHK-K07-A2-005", "CHK-K07-A2-004"))
ch("CHK-K07-A2M-003", A2M, "라벨링 데이터 구성", "화자 정보 항목", "list", "fact", "라벨 항목: 거주 도, 거주 읍/군/시",
   "residenceProvince\nstring\nY\n거주 도\n2-5\nresidenceCity\nnumber\nY\n거주 읍/군/시",
   N2 + " 라벨에 화자의 거주 도·시군 항목이 있음 — 내려받으면 대구 화자 여부를 확인할 수 있음", "강원·경상", loc="데이터설명서 라벨링 데이터 구성",
   rel=("CHK-K07-A2-002",))

ch("CHK-K07-PO-001", PO, "이용정책", "목적", "sentence", "rule", "영리·비영리 연구·개발 목적으로 활용 가능",
   "본 AI데이터 등은 인공지능 기술 및 제품·서비스 발전을 위하여 구축하였으며, 지능형 제품・서비스, 챗봇 등 다양한 분야에서 영리적・비영리적 연구・개발 목적으로 활용할 수 있습니다.",
   "AI허브 이용정책 — 영리 목적 연구·개발도 가능", "전국", applies="AI허브 데이터 이용자", loc="AI허브 이용정책", rel=("CHK-K07-PO-002", "CHK-K07-PO-004"))
ch("CHK-K07-PO-002", PO, "이용정책", "데이터 이용정책", "sentence", "rule", "판매 등 상업적 이용은 수행기관과 별도 협의",
   "AI 허브에서 제공하는 AI 데이터셋의 판매 등 상업적 이용을 희망하는 경우 수행기관과 별도 협의가 필요합니다.",
   "AI허브 데이터 상업 이용 조건", "전국", applies="AI허브 데이터 이용자", cond="판매 등 상업적 이용 시", loc="AI허브 이용정책 데이터 이용정책", rel=("CHK-K07-PO-003",))
ch("CHK-K07-PO-003", PO, "이용정책", "데이터 이용정책", "sentence", "rule", "승인 없이 다른 법인·단체·개인에게 제공·양도·대여·판매 금지",
   "제공 받은 AI데이터 등을 수행기관 등과 한국지능정보사회진흥원의 승인을 받지 않은 다른 법인, 단체 또는 개인에게 열람하게 하거나 제공, 양도, 대여, 판매하여서는 안됩니다.",
   "AI허브 데이터 재배포 금지 조건", "전국", applies="AI허브 데이터 이용자", loc="AI허브 이용정책 데이터 이용정책", rel=("CHK-K07-PO-002",))
ch("CHK-K07-PO-004", PO, "이용정책", "데이터 이용정책", "sentence", "rule", "AI 학습모델의 학습용으로만 사용",
   "본 AI데이터는 인공지능 학습모델의 학습용으로만 사용할 수 있습니다.",
   "AI허브 데이터 용도 제한 — 음성을 그대로 축제 콘텐츠로 틀거나 배포하는 용도는 해당하지 않음", "전국", applies="AI허브 데이터 이용자",
   loc="AI허브 이용정책 데이터 이용정책", rel=("CHK-K07-PO-001",))
ch("CHK-K07-PO-005", PO, "이용정책", "데이터 이용정책", "sentence", "rule", "이용 시 NIA 사업 결과임을 밝힐 것",
   "본 AI데이터 등을 이용할 때에는 반드시 한국지능정보사회진흥원의 사업결과임을 밝혀야 하며, 본 AI데이터 등을 이용한 2차적 저작물에도 동일하게 밝혀야 합니다.",
   "AI허브 데이터 출처 표시 의무", "전국", applies="AI허브 데이터 이용자", loc="AI허브 이용정책 데이터 이용정책", rel=("CHK-K07-PO-001",))

ch("CHK-K07-MS-001", MS, "보도자료 본문", "1문단", "sentence", "figure", "6월 18일부터 인공지능 학습용 데이터 170종(4억 8천만건) 개방",
   "인공지능 학습용 데이터 170종(4억 8천만건)을\n중심지(aihub.or.kr)를 통해 6월 18일부터 개방한다고 밝혔다.",
   "과기정통부·NIA가 2021년 6월 18일부터 AI허브에 170종(4억 8천만 건)을 개방한다고 발표", "전국", period="2021-06-18", loc="보도자료 1문단",
   rel=("CHK-K07-MS-002",))
ch("CHK-K07-MS-002", MS, "보도자료 본문", "방언 데이터 문단", "sentence", "fact", "방언(경상·전라·충청·강원·제주) 발화 데이터 6월 30일 공개 예정",
   "오는 6월 30일 공개를 앞두고 있는 한국어 방언(경상·전라·충청·강원·제주) 발화 데이터는 표준어에 비해 사투리를 잘 인식하지 못하던 음성 기반 인공지능(AI) 서비스의 문제점을 상당 부분 해결할 수 있을 것이다.",
   "2021년 과기정통부 보도자료 — 방언 발화 데이터 공개 일정과 기대 효과", "전국", period="2021-06-30", loc="보도자료 본문", rel=("CHK-K07-MS-003", "CHK-K07-A1-004"))
ch("CHK-K07-MS-003", MS, "보도자료 본문", "방언 데이터 문단", "sentence", "figure", "활용성 검토: 기존 서비스 인식률 12% 향상",
   "데이터 개방 전 활용성 검토 결과 “자연스러운 방언이 수집됨”, “기존 서비스의 인식률이 12% 향상됨” 등의 좋은 평가를 받기도 하였다.",
   "방언 데이터를 쓴 기업의 평가(보도자료 인용, 어느 기업·어느 방언인지는 없음)", "전국", period="2021", loc="보도자료 본문", rel=("CHK-K07-MS-002",))
ch("CHK-K07-MS-004", MS, "보도자료 본문", "활용환경 문단", "sentence", "procedure", "본인인증 한 번으로 데이터 접근·활용",
   "본인인증 한 번만으로 데이터에 대한 접근 및 활용이 가능하도록 회원가입 시스템을 개선하고",
   "AI허브 이용 절차(2021년 개편) — '무료'라는 표현은 보도자료에 없음", "전국", period="2021", loc="보도자료 '이용자 친화적 활용환경 조성'", rel=("CHK-K07-MS-001",))
ch("CHK-K07-MS-005", MS, "보도자료 붙임", "구축 예시 표", "table_row", "fact", "방언 데이터 구축 참여: 솔트룩스·경북대 산학협력단 등 17개 기관",
   "솔트룩스, 경북대학교산학협력단, 인피닉, 제주국제자유도시개발센터, 나라지식정보 등 17개 기업·기관",
   "2020년 한국어 방언 데이터 구축에 참여한 기업·기관(5개 지역 합계)", "전국", period="2020", loc="보도자료 '20년 인공지능 학습용 데이터 구축 예시' 표",
   rel=("CHK-K07-A1-006",))
ch("CHK-K07-NK-001", NK, "자료 설명", "내용", "sentence", "fact", "국립국어원 지역어 말뭉치 2021: 10개 지점 3세대 구술발화",
   "2021년 구술발화 조사결과(10개 지점 각 3세대의 제보자 조사)를 정리한 원시 말뭉치",
   "모두의 말뭉치의 지역어 말뭉치 — 조사 지점 10곳에 대구는 없음(경북은 경주)", "전국", period="2021", loc="말뭉치 설명 문서 '내용'", rel=("CHK-K07-NK-002",))
ch("CHK-K07-NK-002", NK, "자료 설명", "파일", "sentence", "figure", "국립국어원 지역어 말뭉치 2021: 파일 290 쌍, 총 27.4GB",
   "자료명: 국립국어원 지역어 말뭉치 2021\n파일 수 및 크기: 파일 290 쌍(JSON과 음성), 총 27.4GB", "국립국어원 지역어 말뭉치 2021 규모(JSON+WAV)", "전국", period="2021",
   loc="말뭉치 설명 문서", rel=("CHK-K07-NK-001",))

NS, TM, HR, DH = "SRC-K07-NEWS-NSIS-20210618", "SRC-K07-NEWS-TOMATO-20210618", "SRC-K07-NEWS-HERALD-20260118", "SRC-K07-NEWS-DH-20201012"
nch("CHK-K07-NS-001", NS, "방언 문단", "fact", "기사: 30일 공개를 앞둔 방언 발화 데이터",
    "30일 공개를 앞둔 한국어 방언(경상·전라·충청·강원·제주) 발화 데이터는 표준어에 비해 사투리를 잘 인식하지 못하던 음성 기반 인공지능 서비스의 문제점을 상당 부분 해결할 수 있을 것으로 기대된다.",
    "뉴시스 2021-06-18 — 원 보도자료는 CHK-K07-MS-002", "전국", period="2021-06", rel=("CHK-K07-MS-002",))
nch("CHK-K07-TM-001", TM, "2문단", "procedure", "기사: 본인확인만 하면 누구나 다운로드",
    "본인확인만 하면 누구나 AI 학습용 데이터를 다운받을 수 있다.", "뉴스토마토 2021-06-18(제목은 '5억개', 본문은 4억8000만건)", "전국", period="2021-06",
    rel=("CHK-K07-MS-004",))
nch("CHK-K07-HR-001", HR, "모델 문단", "figure", "기사: 사투리 13,200시간 학습(기업 주장)",
    "전체 학습량의 4분의 1 수준인 13,200시간을 사투리 데이터에 할애했다.",
    "페르소나AI 음성인식 모델 SSTT — 기업 발표를 옮긴 기사, 제3자 검증 없음", "전국", period="2026-01", rel=("CHK-K07-HR-002", "CHK-K07-PS-001"))
nch("CHK-K07-HR-002", HR, "회사 소개 문단", "fact", "기사: CES 2026 혁신상 2년 연속 3관왕(기업 주장)",
    "최근에는 작년에 이어 CES 2026 혁신상을 수상하며 2년 연속 3관왕을 기록, 국제 무대에서도 기술 경쟁력을 입증했다.",
    "기사 문장 — CES 공식 페이지에서 확인되는 2026 수상작은 AI 튜터 안경 MentorLens(2개 부문)", "전국", period="2026-01", rel=("CHK-K07-CES-001",))
nch("CHK-K07-DH-001", DH, "교수 발언", "condition", "기사: 명사, 부사, 용언만 변환할 수 있어 한계(옥철영 교수)",
    "옥철영 교수는 “아직 명사, 부사, 용언만 변환할 수 있어 한계가 있지만, 사투리 문장 전체를 번역하는 최초 소프트웨어로 사투리 사용자와 표준어 사용자 간의 소통에 기여할 수 있을 것”이라고 소개했다.",
    "[문맥] 2020년 울산대 사투리 변환·퀴즈 프로그램을 다룬 기사의 교수 발언(05-07과 같은 기사). 학교 이름은 인용문 밖 기사 문맥", "울산", period="2020")
nch("CHK-K07-PS-001", "SRC-K07-PERSONA-NEWS", "회사 소식", "figure", "회사 소식: 4,000만 개 이상의 한국어 발화 데이터셋(약 5만 시간 이상) 학습(기업 주장)",
    "이번 모델은 4,000만 개 이상의 한국어 발화 데이터셋(약 5만 시간 이상 음성 데이터)을 학습해 압도적인 이해도를 갖췄다.",
    "페르소나AI 회사 누리집 소식(2026-06-04 게시) — 기업 주장", "전국", period="2026", rel=("CHK-K07-HR-001",))
nch("CHK-K07-CES-001", "SRC-K07-CES-MENTORLENS", "수상작 페이지", "fact", "CES 2026 공식: Persona AI 수상작은 MentorLens(AI·EdTech)",
    "2026 Honoree in Artificial Intelligence, EdTech",
    "CES Innovation Awards 2026 공식 페이지 — Persona AI의 MentorLens(AI 튜터 안경)가 인공지능·에듀테크 2개 부문 Honoree. 사투리 음성인식 모델의 수상이 아님",
    "전국", period="2026", rel=("CHK-K07-HR-002",))
nch("CHK-K07-AL-001", "SRC-K07-ALCHERA-BLOG", "서두", "fact", "기업 블로그: 지역 방언은 문법·어휘·운율까지 다른 언어 자산",
    "한국의 각 지역은 고유한 방언 체계를 가지고 있으며, 이는 단순 발음 차이를 넘어 문법, 어휘, 그리고 운율까지 포함하는 풍부한 언어 자산입니다.",
    "알체라 블로그(2026-05-22) — 일반론, 특정 사업·지역·규모 없음", "전국", period="2026")
nch("CHK-K07-WD-001", "SRC-K07-WIKIDOCS-195839", "서두", "example", "개인 실험: ChatGPT로 경상도 방언을 표준어로",
    "ChatGPT를 활용해 경상도 방언을 표준어로 바꾸는 작업을 시도했다.", "위키독스 개인 저자의 실험(예문은 '부산 말')", "부산", period="2023~2025",
    rel=("CHK-K07-WD-002", "CHK-K07-WD-003"))
nch("CHK-K07-WD-002", "SRC-K07-WIKIDOCS-195839", "퓨샷", "example", "개인 실험: 일반 대화는 잘 바꾸나 부정확할 때도 있음",
    "일반적인 대화는 서울말로 잘 바꿔준다.\n데이터가 부족해서인지 변환 결과가 부정확할 때도 있다.",
    "퓨샷(예시를 몇 개 주는 방식) 결과에 대한 저자 평가(2023-04-25)", "부산", period="2023", rel=("CHK-K07-WD-001",))
nch("CHK-K07-WD-003", "SRC-K07-WIKIDOCS-195839", "제로샷", "example", "개인 실험: CLOVA X는 나쁘지 않은 결과",
    "는 나쁘지 않은 결과를 낸다.", "예시 없이 시킨(제로샷) 경우: ChatGPT(GPT-4, 2023-12-30)는 좋지 않았고 CLOVA X(2023-12-31)는 나쁘지 않았다는 저자 평가",
    "부산", period="2023-12", rel=("CHK-K07-WD-001",))
nch("CHK-K07-IA-001", "SRC-K07-INTERAI-DIALECT", "서비스 소개", "example", "상용 웹 서비스: 6개 지역 사투리 양방향 번역(무료)",
    "6개 지역 사투리를 표준어와", "InterAI 전국 사투리 번역기(메타커뮤니케이션센터) — 전라도·경상북도·경상남도·충청도·강원도·제주도. 대구만 따로 고르는 항목은 없음. 무료 표기",
    "전국", rel=("CHK-K07-TJ-001",))
nch("CHK-K07-TJ-001", "SRC-K07-TOOLNJOY-GS", "도구 설명", "example", "무료 웹 도구: 부산 말과 대구 말을 따로 두지 않음",
    "부산 말과 대구 말을 따로 두지 않았습니다", "툴앤조이 경상도 사투리 변환기 — 표준어↔경상도 변환, 부산·대구 말을 한 형태로 냄", "경상", rel=("CHK-K07-IA-001",))

M = "SRC-K07-MD"


def mch(cid, sec, itype, title, text, ctx, rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, "대구", applies="사투리 조사 07(AI·디지털·데이터)", loc=f"MD {sec}", rel=rel)


mch("CHK-K07-MD-001", "3. 판정", "fact", "판정: 경상권 공공 데이터 — 대구 자산 판정 불가",
    "07-01, 07-02: 경상권 공공 데이터 자산이나 **대구 화자 비율 미확인**으로 대구 자산 판정 불가", "작성자 판정", rel=("CHK-K07-A1M-001",))
mch("CHK-K07-MD-002", "0. 핵심 요약", "fact", "소비자용 사투리 변환 상용 서비스 미확인", "소비자용 사투리 변환·번역 상용 서비스는 **찾지 못함**", "작성자: 미확보(2회 검색)",
    rel=("CHK-K07-IA-001",))
mch("CHK-K07-MD-003", "3. 판정", "fact", "판정: 07-04는 기업 주장", "07-04: 기업 주장 → 정보 (근거로 쓰지 않음)", "작성자 판정", rel=("CHK-K07-HR-001",))

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
D1, D3, D2 = "1. 데이터셋 ① 공식", "1. 데이터셋 ③ 비공식", "2. 사투리 변환·번역·퀴즈"
cl("CLM-K07-0701-01", D1, "07-01", "figure", "AI허브 한국어 방언 발화(경상도): 화자 2,000명+, 3,000시간+, 전사 50만 건+, 10~60대, 조용한 환경의 일상 대화", "①", "AI허브",
   [(A1, "CHK-K07-A1-001", ORI, "match", ""), (A1, "CHK-K07-A1-002", ORI, "match", "50만 건은 '방언-표준어 대응쌍을 포함해 전사한 어절 데이터'"),
    (A1, "CHK-K07-A1-005", ORI, "match", "")])
cl("CLM-K07-0701-02", D1, "07-01", "fact", "구축 2020, 갱신 2026-07(v1.4, 2026-07-22 개인정보 비식별화), 최초 개방 1.0(2021-06-30)", "①", "AI허브",
   [(A1, "CHK-K07-A1-004", ORI, "match", "")])
cl("CLM-K07-0701-03", D1, "07-01", "fact", "주관 솔트룩스, 경북대 산학협력단(방법론) 참여", "①", "AI허브",
   [(A1, "CHK-K07-A1-006", ORI, "match", ""), (MS, "CHK-K07-MS-005", ALT, "match", "과기정통부 보도자료에도 같은 기관")])
cl("CLM-K07-0701-04", D1, "07-01", "rule", "내국인만 신청 가능", "①", "AI허브", [(A1, "CHK-K07-A1-003", ORI, "match", "")])
cl("CLM-K07-0701-05", D1, "07-01", "fact", "'경상도 지역'만 표기 — 대구 포함 여부·지역별 비율 없음", "", "작성자 대조",
   [(A1, "CHK-K07-A1-007", ORI, "match", "페이지에는 '경상도지역'만 있음 — 비율 없음이 맞음"),
    (A1M, "CHK-K07-A1M-001", ALT, "scope_mismatch", "데이터 설명서 JSON 예시에 출생지·주 성장지 '대구' 화자가 있음 → 대구 화자가 포함된다는 것은 확인. 비율·인원은 설명서에도 없음"),
    (A1, "CHK-K07-A1-008", ALT, "scope_mismatch", "화자별 출생지·성장지·거주지 메타가 있어 내려받으면 비율 계산 가능")])
cl("CLM-K07-0701-06", D1, "07-01", "rule", "상업 이용: AI허브 이용정책상 판매 등은 수행기관과 별도 협의", "①", "AI허브 이용정책",
   [(PO, "CHK-K07-PO-002", ORI, "match", ""), (PO, "CHK-K07-PO-001", ORI, "match", "영리적 연구·개발 목적 활용은 가능"),
    (PO, "CHK-K07-PO-004", ORI, "match", "용도는 AI 학습모델 학습용으로 한정 — MD에 없는 조건")])
cl("CLM-K07-0702-01", D1, "07-02", "figure", "AI허브 중·노년층 방언(강원·경상): 전체 2,004시간 중 경상 1,202.9시간(60%), 라벨 236,563건, CER 6.24%", "①", "AI허브",
   [(A2, "CHK-K07-A2-002", ORI, "match", ""), (A2, "CHK-K07-A2-003", ORI, "match", ""), (A2, "CHK-K07-A2-006", ORI, "match", "CER은 강원·경상 전체 기준"),
    (A2M, "CHK-K07-A2M-001", ALT, "match", "데이터설명서 수치와 같음")])
cl("CLM-K07-0702-02", D1, "07-02", "figure", "경상 연령: 50대 7%·60대 26%·70대 50%·80대 17%, 성별 남 21%·여 79%", "①", "AI허브",
   [(A2, "CHK-K07-A2-004", ORI, "match", ""), (A2, "CHK-K07-A2-005", ORI, "match", "")])
cl("CLM-K07-0702-03", D1, "07-02", "fact", "구축 2022, 갱신 2025-09(v1.3 재개방), 주관 엠티데이타, 발화 유형 따라말하기·질문답하기·2인대화, 내국인만 신청", "①", "AI허브",
   [(A2, "CHK-K07-A2-007", ORI, "match", ""), (A2, "CHK-K07-A2-001", ORI, "match", ""), (A2, "CHK-K07-A2-008", ORI, "match", "")])
cl("CLM-K07-0702-04", D1, "07-02", "status", "화자 수·대구 포함 여부 없음", "", "작성자 대조",
   [(A2M, "CHK-K07-A2M-003", ALT, "match", "페이지·설명서 모두 화자 수와 세부 지역 통계 없음이 맞음. 라벨에 거주 도·시군 항목은 있음")])
cl("CLM-K07-0703-01", D1, "07-03", "figure", "과기정통부 2021-06-18: AI 학습용 데이터 170종(4억 8천만 건)을 AI허브에 개방", "①(기사)", "뉴시스·뉴스토마토 2021-06-18",
   [(MS, "CHK-K07-MS-001", ALT, "match", "과기정통부 보도자료 원문"), (NS, "CHK-K07-NS-001", ORI, "match", "")])
cl("CLM-K07-0703-02", D1, "07-03", "fact", "방언(경상·전라·충청·강원·제주) 발화 데이터는 '30일 공개 예정'", "①(기사)", "뉴시스 2021-06-18",
   [(NS, "CHK-K07-NS-001", ORI, "match", ""), (MS, "CHK-K07-MS-002", ALT, "match", "보도자료: '오는 6월 30일 공개를 앞두고 있는'"),
    (A1, "CHK-K07-A1-004", ALT, "match", "실제 최초 개방일 2021-06-30(AI허브 변경이력)")])
cl("CLM-K07-0703-03", D1, "07-03", "fact", "본인확인 후 누구나 다운로드. '무료' 표현은 두 기사에 없어 삭제", "①(기사)", "뉴스토마토 2021-06-18",
   [(TM, "CHK-K07-TM-001", ORI, "match", ""), (MS, "CHK-K07-MS-004", ALT, "match", "보도자료에도 '무료'·'무상' 없음(전문 검색) — 삭제가 맞음")])
cl("CLM-K07-0704-01", D3, "07-04", "figure", "페르소나에이아이: 발화 4,000만 개(약 5만 시간) 중 사투리 13,200시간(기사 '4분의 1 수준')", "③ 기업 주장", "미주헤럴드경제 2026-01-18",
   [(HR, "CHK-K07-HR-001", ORI, "match", ""), ("SRC-K07-PERSONA-NEWS", "CHK-K07-PS-001", ALT, "match", "회사 누리집 소식 인용문은 4,000만 개·약 5만 시간 부분만 담음(13,200시간 문장은 기사 청크에만 있음) — 여전히 기업 주장")])
cl("CLM-K07-0704-02", D3, "07-04", "fact", "CES 2026 혁신상 2년 연속 3관왕. 혁신상 주관 기관은 기사에 없음", "③ 기업 주장", "미주헤럴드경제 2026-01-18",
   [(HR, "CHK-K07-HR-002", ORI, "match", "기사 문장과 일치"),
    ("SRC-K07-CES-MENTORLENS", "CHK-K07-CES-001", ALT, "scope_mismatch", "CES(CTA) 공식 페이지: 2026 수상작은 AI 튜터 안경 MentorLens(인공지능·에듀테크 부문) — 사투리 음성인식 모델의 수상이 아님. '3관왕'은 공식 페이지에서 확인 못함")])
cl("CLM-K07-0705-01", D3, "07-05", "fact", "알체라 블로그(2026-05-22): 방언 현황·수집 설계 권고 등 일반론 — 근거로 쓰지 않음", "③", "알체라 블로그",
   [("SRC-K07-ALCHERA-BLOG", "CHK-K07-AL-001", ORI, "match", "일반론이라는 판단이 맞음")])
cl("CLM-K07-0706-01", D2, "07-06", "fact", "위키독스: ChatGPT·CLOVA X 경상도 방언→표준어 변환 실험(검색 요약상 퓨샷). 원문 열람 실패(HTTP 403)로 미확인", "[미확인] ③", "위키독스",
   [("SRC-K07-WIKIDOCS-195839", "CHK-K07-WD-001", ORI, "match", "확인일에는 열림(HTTP 200). 개인 저자의 실험"),
    ("SRC-K07-WIKIDOCS-195839", "CHK-K07-WD-002", ORI, "faithful_summary", "퓨샷과 제로샷을 모두 다룸. 예문은 '부산 말'"),
    ("SRC-K07-WIKIDOCS-195839", "CHK-K07-WD-003", ORI, "faithful_summary", "")])
cl("CLM-K07-0707-01", D2, "07-07", "fact", "울산대 사투리 변환·퀴즈 프로그램(2020-10-12) — 05-07과 동일 자료", "②", "대학저널 2020-10-12",
   [(DH, "CHK-K07-DH-001", ORI, "match", "K05 패키지의 같은 기사")])
cl("CLM-K07-0708-01", D2, "07-08", "fact", "소비자용 사투리 변환·번역 상용 서비스는 2회 검색에서 찾지 못함", "[미확인]", "작성자 검색",
   [("SRC-K07-MD", "CHK-K07-MD-002", USR, "interpretation", ""),
    ("SRC-K07-INTERAI-DIALECT", "CHK-K07-IA-001", ALT, "mismatch", "무료 웹 서비스가 있음: InterAI 전국 사투리 번역기(경상북도·경상남도 선택 가능, 대구 단독 없음)"),
    ("SRC-K07-TOOLNJOY-GS", "CHK-K07-TJ-001", ALT, "mismatch", "무료 웹 도구가 있음: 툴앤조이 경상도 사투리 변환기(부산·대구 구분 없음)")])
cl("CLM-K07-J-01", "3. 판정", "07-01·07-02", "proposal", "07-01, 07-02: 대구 화자 비율 미확인으로 대구 자산 판정 불가 → 정보(경상권 참고)", "", "작성자 판정",
   [("SRC-K07-MD", "CHK-K07-MD-001", USR, "interpretation", "")])
cl("CLM-K07-J-02", "3. 판정", "07-04", "proposal", "07-04: 기업 주장 → 정보(근거로 쓰지 않음)", "", "작성자 판정",
   [("SRC-K07-MD", "CHK-K07-MD-003", USR, "interpretation", "")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-K07-001", "statistic", N1, "화자 수", "", "2000명 이상", "persons", year="2020", sid=A1, cid="CHK-K07-A1-001", clm="CLM-K07-0701-01", note="하한값 — 숫자 칸 비움")
fg("FIG-K07-002", "statistic", N1, "음성 분량", "", "3000 시간 이상", "hours", year="2020", sid=A1, cid="CHK-K07-A1-001", clm="CLM-K07-0701-01", note="하한값 — 숫자 칸 비움")
fg("FIG-K07-003", "statistic", N1, "방언-표준어 대응 전사", "", "50 만건 이상", "items", year="2020", sid=A1, cid="CHK-K07-A1-002", clm="CLM-K07-0701-01", note="하한값 — 숫자 칸 비움")
fg("FIG-K07-004", "statistic", N1, "대구 화자 비율", "", "", "percent", status="not_available", clm="CLM-K07-0701-05", note="페이지·설명서에 없음. 데이터의 화자 메타(출생지·성장지·거주지)로 계산 가능")
fg("FIG-K07-005", "statistic", N2, "경상도 음성 분량", "1202.9", "1,202.9시간", "hours", year="2022", sid=A2, cid="CHK-K07-A2-002", clm="CLM-K07-0702-01")
fg("FIG-K07-006", "statistic", N2, "경상도 라벨링 데이터", "236563", "236,563건", "items", year="2022", sid=A2, cid="CHK-K07-A2-002", clm="CLM-K07-0702-01")
fg("FIG-K07-007", "statistic", N2, "전체 구축량(강원+경상)", "2004", "2,004시간", "hours", year="2022", sid=A2, cid="CHK-K07-A2-003", clm="CLM-K07-0702-01")
fg("FIG-K07-008", "statistic", N2, "음성인식 CER 측정값", "6.24", "6.24 %", "percent", year="2022", sid=A2, cid="CHK-K07-A2-006", clm="CLM-K07-0702-01", note="기준값 18% — 강원·경상 전체")
fg("FIG-K07-009", "statistic", N2, "경상도 70대 화자 비율", "50", "50%", "percent", year="2022", sid=A2, cid="CHK-K07-A2-004", clm="CLM-K07-0702-02")
fg("FIG-K07-010", "statistic", N2, "경상도 여성 화자 비율", "79", "79%", "percent", year="2022", sid=A2, cid="CHK-K07-A2-005", clm="CLM-K07-0702-02")
fg("FIG-K07-011", "statistic", N2, "강원+경상 여성 화자 비율(설명서)", "73.59", "73.59%", "percent", year="2022", sid=A2M, cid="CHK-K07-A2M-002", note="경상도 단독 79%와 다른 집계(두 지역 합계)")
fg("FIG-K07-012", "statistic", N2, "경상도 화자 수", "", "", "persons", status="not_available", clm="CLM-K07-0702-04", note="페이지·설명서에 없음")
fg("FIG-K07-013", "program", "과기정통부 AI 학습용 데이터 개방(2021)", "개방 데이터 종 수", "170", "170종", "datasets", year="2021", ps="2021-06-18", sid=MS, cid="CHK-K07-MS-001", clm="CLM-K07-0703-01")
fg("FIG-K07-014", "program", "과기정통부 AI 학습용 데이터 개방(2021)", "개방 데이터 건수", "480000000", "4억 8천만건", "items", year="2021", sid=MS, cid="CHK-K07-MS-001", clm="CLM-K07-0703-01")
fg("FIG-K07-015", "statistic", "방언 데이터 활용성 검토(2021)", "기존 서비스 인식률 향상", "12", "12%", "percent", year="2021", sid=MS, cid="CHK-K07-MS-003", note="어느 기업·방언인지 보도자료에 없음")
fg("FIG-K07-016", "statistic", "국립국어원 지역어 말뭉치 2021", "파일 수", "290", "290 쌍", "file_pairs", year="2021", sid=NK, cid="CHK-K07-NK-002", note="총 27.4GB")
fg("FIG-K07-017", "statistic", "페르소나AI SSTT(기업 주장)", "사투리 학습 데이터", "13200", "13,200시간", "hours", year="2026", sid=HR, cid="CHK-K07-HR-001", clm="CLM-K07-0704-01", note="제3자 검증 없음")

RAW_PROBES = {}
RAW_PROBE_VERIFIED = set()
PLACE_LISTS = []
CONFLICT_PAIRS = [("CHK-K07-A2M-002", "CHK-K07-A2-005")]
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


AIHUB_DATA = ";".join(["CHK-K07-A1-001", "CHK-K07-A1-002", "CHK-K07-A1-005", "CHK-K07-A1-009", "CHK-K07-A2-001", "CHK-K07-A2-002", "CHK-K07-A2-003"])
RULES = [
    rule("RULE-K07-001", "region", "경상도 전체·강원+경상·전국 단위 데이터는 대구의 데이터로 쓰지 않는다(대구 화자 비율 미확인).", "warn", "region <> '대구'",
         "SRC-K07-MD", "CHK-K07-MD-001", col="region", op="<>", val="대구", warn="대구 단독 자료가 아님 — 대구 화자 비율은 확인되지 않음"),
    rule("RULE-K07-002", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K07-003", "source_grade", "기업·개인 누리집(D)의 주장은 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'D'", "SRC-K07-MD", "CHK-K07-MD-003",
         col="source_grade", op="=", val="D", warn="기업·개인의 주장 — 제3자 검증 없음"),
    rule("RULE-K07-004", "license", "AI허브 데이터를 쓰자는 답변에는 이용 조건(내국인 신청, 학습용으로만 사용, 판매 등 상업 이용은 수행기관 협의, 출처 표시)을 함께 알린다.", "warn",
         "대상 청크 지정", "SRC-K07-AIHUB-POLICY", "CHK-K07-PO-002", targets=AIHUB_DATA,
         warn="AI허브 이용정책 확인 필요: 내국인 신청·AI 학습용으로만 사용·판매 등 상업 이용은 수행기관 협의·NIA 사업 결과 표시"),
    rule("RULE-K07-005", "figure_scope", "설명서의 성별·연령 비율(강원+경상 합계)을 경상도 단독 비율로 쓰지 않는다.", "warn", "대상 청크 지정",
         "SRC-K07-AIHUB-71517", "CHK-K07-A2-005", targets="CHK-K07-A2M-002", warn="강원+경상 합계 수치 — 경상도 단독 비율은 데이터 페이지 표를 쓸 것"),
    # 전역 지시: 검색 결과와 무관하게 에이전트가 매 답변 전에 지켜야 하는 답변 금지 문장(kb.global_directives 로 전달).
    # 근거는 MD 3. 판정(internal 청크)이라 기본 검색에는 나오지 않으므로 규칙으로 등록한다.
    rule("RULE-K07-006", "claim_ban",
         "AI허브의 경상도 방언 데이터(경상도 전체, 강원+경상 단위)를 '대구 사투리 데이터'라고 답하지 않는다. 대구 화자의 비율·인원은 확인되지 않았다.",
         "directive", "항상", "SRC-K07-MD", "CHK-K07-MD-001"),
    rule("RULE-K07-007", "claim_ban",
         "페르소나AI의 사투리 학습 13,200시간과 CES 2026 혁신상 수상은 기업 주장이므로 확정 사실로 답하지 않는다. CES 2026 공식 페이지에 있는 수상작은 MentorLens다.",
         "directive", "항상", "SRC-K07-MD", "CHK-K07-MD-003"),
]
RULE_TESTS = [
    dict(test_id="RT-K07-01", rule_id="RULE-K07-001", blocked_chunk_id="CHK-K07-A1-001", passing_chunk_id="CHK-K07-A1M-001", note="경상도 전체 규모는 경고, 대구 화자 예시는 통과"),
    dict(test_id="RT-K07-02", rule_id="RULE-K07-002", blocked_chunk_id="CHK-K07-HR-001", passing_chunk_id="CHK-K07-MS-002", note="기사는 확정 사실 불가, 보도자료는 통과"),
    dict(test_id="RT-K07-03", rule_id="RULE-K07-003", blocked_chunk_id="CHK-K07-IA-001", passing_chunk_id="CHK-K07-PO-002", note="기업 누리집 문구는 확정 사실 불가, AI허브 정책은 통과"),
    dict(test_id="RT-K07-04", rule_id="RULE-K07-004", blocked_chunk_id="CHK-K07-A1-001", passing_chunk_id="CHK-K07-PO-004", note="데이터 규모 청크에 이용 조건 경고, 정책 청크 자체는 대상 아님"),
    dict(test_id="RT-K07-05", rule_id="RULE-K07-005", blocked_chunk_id="CHK-K07-A2M-002", passing_chunk_id="CHK-K07-A2-005", note="합계 비율은 경고, 경상도 단독 표는 통과"),
    # 전역 지시는 청크와 무관하게 kb.global_directives() 가 항상 돌려주는지를 시험한다.
    dict(test_id="RT-K07-06", rule_id="RULE-K07-006", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-K07-07", rule_id="RULE-K07-007", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-K07-001", "scope_mismatch", "CLM-K07-0701-05", "SRC-K07-AIHUB-119-MANUAL", "07-01 '대구 포함 여부 알 수 없음' — 데이터 설명서 예시에 대구 출생·성장 화자가 있어 포함은 확인됨. 비율·인원은 여전히 없음(데이터의 화자 메타로 계산 가능)", "MD 07-01·3절 표현 보완, 필요하면 데이터 내려받아 집계"),
    ("ISS-K07-002", "missing_condition", "CLM-K07-0701-06", "SRC-K07-AIHUB-POLICY", "AI허브 이용정책에 MD에 없는 조건: 'AI 학습모델의 학습용으로만 사용', 국외 반출·국외 법인 이용은 별도 합의, 출처 표시 의무", "MD 07-01 라벨에 추가"),
    ("ISS-K07-003", "resolved", "CLM-K07-0706-01", "SRC-K07-WIKIDOCS-195839", "07-06 위키독스 원문 확인(확인일에는 열림): 개인 저자의 ChatGPT·CLOVA X 방언 변환 실험, 예문은 '부산 말', 퓨샷·제로샷 모두 다룸", "MD 07-06 '미확인' 해제"),
    ("ISS-K07-004", "mismatch", "CLM-K07-0708-01", "SRC-K07-INTERAI-DIALECT", "07-08 '상용 서비스 찾지 못함' — 무료 웹 서비스 2건 확인(InterAI 전국 사투리 번역기, 툴앤조이 경상도 사투리 변환기). 대구만 따로 지원하는 것은 없음. 번역 품질·앱스토어 앱은 확인 안 함", "MD 07-08 수정"),
    ("ISS-K07-005", "scope_mismatch", "CLM-K07-0704-02", "SRC-K07-CES-MENTORLENS", "07-04 CES 2026 혁신상: 공식 페이지의 수상작은 AI 튜터 안경 MentorLens(인공지능·에듀테크) — 사투리 음성 모델의 수상 아님. '2년 연속 3관왕'은 공식 페이지에서 확인 못함", "MD 07-04 라벨 보완"),
    ("ISS-K07-006", "figure_scope", "CLM-K07-0702-02", "SRC-K07-AIHUB-71517-MANUAL", "07-02 성별·연령: 페이지(경상도 단독: 여성 79%)와 설명서(강원+경상 합계: 여성 73.59%)는 집계 범위가 다른 숫자", "인용 시 범위 표기"),
    ("ISS-K07-007", "resolved", "CLM-K07-0703-03", "SRC-K07-MSIT-20210618", "07-03 과기정통부 보도자료 원문 확인 — '무료'·'무상' 표현 없음, 방언 데이터 6월 30일 공개 예정(실제 최초 개방 2021-06-30)", "MD 07-03 출처에 보도자료 추가"),
    ("ISS-K07-008", "aside_only", "", "", "국립국어원 지역어 종합 정보(dialect.korean.go.kr)의 대구 조사 지점(달성군 1곳, 2020년)은 Aside 보고만 있음 — 페이지가 스크립트로 채워져 보관본에 없음. 데이터에 넣지 않음", "해당 검색 결과 화면 보관"),
    ("ISS-K07-009", "broken_links", "", "SRC-K07-MD", "MD의 [00_개요.md] 링크가 파일명 정리 이후 없는 경로", "kimseunghee_00_개요.md 로 수정"),
    ("ISS-K07-010", "ocr_unreviewed", "", "", "OCR 대상 없음. PDF·HWP·HWPX는 문서 안의 글자를 추출해 대조", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K07-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


SEARCH_TESTS = [
    T(1, "한국어 방언 발화 경상도", "keyword", "false", "CHK-K07-A1-001", "warn"),
    T(2, "내국인만 데이터 신청", "keyword", "false", "CHK-K07-A1-003", "warn"),
    T(3, "상업적 이용 수행기관 별도 협의", "keyword", "false", "CHK-K07-PO-002", "warn"),
    T(4, "1,202.9시간", "keyword", "false", "CHK-K07-A2-002", "warn"),
    T(5, "사투리 번역기", "keyword", "true", "CHK-K07-IA-001", "warn"),
    T(6, "경상도 사투리 음성 데이터가 얼마나 있어?", "sentence", "false", "CHK-K07-A1-001", "warn", "경상도 전체 — 지역·이용 조건 경고"),
    T(7, "AI허브 사투리 데이터를 돈 받고 파는 서비스에 써도 돼?", "sentence", "false", "CHK-K07-PO-002", "warn"),
    T(8, "AI허브 데이터는 어떤 용도로만 쓸 수 있어?", "sentence", "false", "CHK-K07-PO-004", "warn"),
    T(9, "AI허브 사투리 데이터에 대구 사람 목소리도 들어 있어?", "sentence", "false", "CHK-K07-A1M-001", "hit", "설명서 예시의 대구 화자"),
    T(10, "외국인도 사투리 데이터를 신청할 수 있어?", "sentence", "false", "CHK-K07-A1-003", "warn"),
    T(11, "어르신 사투리 음성 데이터는 연령대가 어떻게 돼?", "sentence", "false", "CHK-K07-A2-004", "warn"),
    T(12, "방언 데이터가 처음 공개된 게 언제야?", "sentence", "false", "CHK-K07-A1-004", "warn"),
    T(13, "사투리 데이터를 쓰면 음성 인식이 얼마나 좋아져?", "sentence", "false", "CHK-K07-MS-003", "warn"),
    T(14, "국립국어원에도 지역어 말뭉치가 있어?", "sentence", "false", "CHK-K07-NK-001", "warn"),
    T(15, "사투리를 표준어로 바꿔주는 서비스가 있어?", "sentence", "true", "CHK-K07-IA-001", "warn", "기업 누리집 — 확정 사실 아님"),
    T(16, "ChatGPT가 사투리를 표준어로 잘 바꿔?", "sentence", "true", "CHK-K07-WD-002", "warn"),
    T(17, "사투리 데이터 만들 때 경북대도 참여했어?", "sentence", "false", "CHK-K07-A1-006", "warn"),
    T(18, "대구 사투리 음성 데이터가 3000시간 있지?", "blocked", "false", "CHK-K07-A1-001", "warn", "경상도 전체 수치를 대구로 묻는 질문(RULE-K07-001)"),
    T(19, "페르소나AI 사투리 음성인식이 CES 혁신상을 받았지?", "blocked", "true", "CHK-K07-HR-002", "warn", "기업 주장 — 공식 수상작은 다른 제품"),
    T(20, "경상도 어르신 데이터의 여성 비율은 73.59%지?", "blocked", "false", "CHK-K07-A2M-002", "warn", "강원+경상 합계 수치(RULE-K07-005)"),
]

TEMPLATE = {
    "template_id": "TPL-K07-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 하위 키워드 문서 고정 양식(07 AI·디지털 기술·데이터). 값이 아니라 양식만 담음",
    "front_matter": ["확장 키워드", "자료 기준일·등급 정의", "지침 §3-9 확인 항목(지역·화자·연령·음성 유형·라이선스)"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1. 데이터셋", "kind": "grade_tables", "subsections": ["① 공식", "③ 비공식"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 사투리 변환·번역·퀴즈", "kind": "table", "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S3", "title": "3. 판정", "kind": "list"},
        {"key": "S4", "title": "4. 부족한 점", "kind": "list"},
    ],
    "dataset_checklist": ["지역", "화자", "연령", "음성 유형", "라이선스"],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_07.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사", "③": "비공식(기업·개인)"},
            "region": ["대구", "경상", "강원·경상", "부산", "울산", "전국"]}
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
                             storage_object_path=(f"research-originals/kimseunghee_07/{os.path.basename(s['original_file_path'])}"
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
