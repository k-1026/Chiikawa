# -*- coding: utf-8 -*-
"""kimseunghee_06_콘텐츠미디어.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 K06 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "K06"
ACCESSED = "2026-11-30"
VERSION = "v1"

MD_ID = "MD-K06"
MD_PATH = "local 리서치/kimseunghee_06_콘텐츠미디어.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "c061df125eac40bcd1b697b2030e2cce31375325"
MD_BLOB = "964975ff5d449bf63963e8afb23dba2b7fa0c10b"
MD_SOURCE_ID = "SRC-K06-MD"
MD_TITLE = "06. 콘텐츠·미디어·대중문화"
MD_WRITTEN = "2026-10-31"
MD_VERSION = "사투리_v02_V4"
MD_NOTES = "written_date 는 문서의 '자료 기준일'. 기준 main c061df1, blob 964975f. 원본은 originals/SRC-K06-MD.md"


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


IM0308_URL = "https://www.imaeil.com/page/view/2024030611223202702"
SOURCES = [
    S("SRC-K06-MD", "06. 콘텐츠·미디어·대중문화 (kimseunghee_06_콘텐츠미디어.md)", "팀 내부(작성자 kimseunghee)", "user_authored", "U", "",
      "2026-10-31", "문서 '자료 기준일: 2026-10-31'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "사용자 작성 원본. 판정·미확보 메모의 원본으로만 사용"),
    S("SRC-K06-DGFCA-20251117", "대구시·대구문화예술진흥원, 웹드라마(풀리밍) 협업으로 대구관광 홍보(보도자료)", "대구문화예술진흥원 관광본부 관광콘텐츠팀",
      "press_release", "S", "https://dgfca.or.kr/article/REPORT_NEWS/detail/12976", "2025-11-17", "'배포일시 2025. 11. 17.(월)'", "보도자료 2쪽",
      "aside + curl", "stored", "approved", OFF_R, "매일신문 2026-03-09 기사의 원 보도자료. 1편 제목을 'P가 J가 되는 법'으로 적음(기사는 'P가 J가 될 때'). 사투리 언급 없음"),
    S("SRC-K06-NAMGU-20251125", "대구 남구, 중국 허난성 정저우시 경제기술개발구와 업무협약 체결(언론브리핑)", "대구광역시 남구청 문화관광과", "press_release", "S",
      "https://nam.daegu.kr/index.do?menu_id=00000854&menu_link=/icms/bbs/selectBoardArticle.do&bbsId=BBSMSTR_000000000216&nttId=188772",
      "2025-11-25", "'등록일 2025-11-25'", "확인일 현재 게시물", "aside + curl", "stored", "approved", OFF_R, "협약 체결일은 본문에 없음. 사투리와 무관"),
    S("SRC-K06-DAEGU-SNS-2017", "대구시, 'SNS'로 시민과 함께 공감하고, 대구를 세계에 공유했다(보도자료)", "대구광역시 홍보담당관(뉴스룸)", "press_release", "S",
      "http://info.daegu.go.kr/newshome/mtnmain.php?mtnkey=articleview&mkey=scatelist&mkey2=53&aid=232420", "2017-11-16", "페이지 표시 '2017-11-16'",
      "확인일 현재 게시물", "aside + curl", "stored", "approved", OFF_R, "기간 외(2017). '9월 대구사투리 영상'이 여러 콘텐츠와 묶여 언급됨 — 사투리 영상 단독 수치 아님"),
    NEWS("SRC-K06-NEWS-IM-20240308", "[주말&] \"내 니 좋아했다꼬\" 미디어 속 사투리 붐…발연기 논란에 유튜브 강의까지", "매일신문", IM0308_URL,
         "2024-03-08", "'입력 2024-03-08 06:30:00'(URL 숫자 20240306)", "im_20240306.html",
         "cb697fa7f33c1c3cdfdc4ed4d4d99e1e53e0225c4cc1a694749f3e7967a9a7d1", "MD 06-01·06-06 출처(03-07과 같은 기사)"),
    NEWS("SRC-K06-NEWS-IM-20160106", "토박이말 발굴·조명 — 상희구 시인, 신승원 한국방언연구소장", "매일신문(황희진 기자)",
         "https://www.imaeil.com/page/view/2016010601465511728", "2016-01-06", "'입력 2016-01-06 01:00:03'", "im_2016.html",
         "3b55dd23c805f96a97614d63dd3e59340e6129a357668a6a996d702dad47d5c8", "MD 06-02 출처(기간 외 참고)"),
    NEWS("SRC-K06-NEWS-IM-20211005", "대구시지(大邱詩誌) 완결한 상희구 시인… 제10집 '팔공산' 출간", "매일신문(김태진 기자)",
         "https://www.imaeil.com/page/view/2021093009322202422", "2021-10-05", "'입력 2021-10-05 10:28:00'(URL 숫자 20210930)", "im_2021.html",
         "31f6a1e56b5329843cba42637566754d722a7cc8675e4283adf01a2a178e4a1c", "MD에 없는 후속 기사(Aside가 찾음) — 10집 완간"),
    NEWS("SRC-K06-NEWS-IM-20260309", "짧고 강한 '숏폼 드라마' 급부상…대구 관광 홍보에도 활용", "매일신문(최현정 기자)",
         "https://www.imaeil.com/page/view/2026030911484746800", "2026-03-09", "'입력 2026-03-09 14:20:30'", "im_20260309.html",
         "3aa3c8716586df1485ba6972550a7e0fc95ea4cb55294942ce13376f300949b3", "MD 06-04 출처"),
    NEWS("SRC-K06-NEWS-KB-20240729", "[이상규의 詩와 方言이야기] 상희구 시인의 '수선화 편지'", "경북매일(칼럼, 이상규 경북대 명예교수)",
         "https://kbmaeil.com/article/202407290401040", "2024-07-29", "'등록일 2024-07-29 17:53'", "kb_20240729.html",
         "ce3980619d4e6a50ae5355a48eeded5663dd34ce65ce7d80ce75674921c68503", "MD 06-03 출처(③ 칼럼 — 필자 한 명의 비평)"),
    S("SRC-K06-YT-HAMAL", "미디어 사투리 기강 잡으러 왔어예(유튜브 영상 페이지)", "유튜브 — [하말넘많] heavytalker", "official_web", "D",
      "https://www.youtube.com/watch?v=6lZl35l3cqI", "2024-01-29", "페이지 'datePublished 2024-01-29'", "확인일 현재 영상 페이지",
      "aside + curl", "url_only_copyright", "reference_only", "유튜브 영상 페이지 — 원문 재배포 안 함, URL과 수치만 기록",
      "조회수·구독자 수는 확인 시점(2026-11-30) 값 — 계속 바뀜. 기사(2024-03-08)의 '190만회'와 같은 영상인지는 기사에 영상 제목이 없어 확정 못함",
      snapshot="yt_hamal.html", snapshot_sha="72534dd3838a5ae0b0d910815d307f4360c5b56cbc655a88daa5417261fbe5c2"),
    S("SRC-K06-YT-FLIMING-1", "P가 J가 될 때(유튜브 영상 페이지, 대구여행 1편)", "유튜브 — 풀리밍 FLIMING", "official_web", "D",
      "https://www.youtube.com/watch?v=81n6dq-zd0o", "2025-11-01", "페이지 'datePublished 2025-11-01'", "확인일 현재 영상 페이지",
      "aside + curl", "url_only_copyright", "reference_only", "유튜브 영상 페이지 — 원문 재배포 안 함, URL과 수치만 기록",
      "영상 실제 제목은 'P가 J가 될 때'(기사·MD와 같음, 보도자료 표기 'P가 J가 되는 법'과 다름). 설명란: 대구문화예술진흥원과 함께 대구에서 촬영",
      snapshot="yt_p2j.html", snapshot_sha="c15b3bf8694c38d81186a5d66da4d9d141d2e7eaa8494bda47c3c64a515fb4eb"),
    S("SRC-K06-YT-FLIMING-2", "여자친구가 헌팅당했을 때(유튜브 영상 페이지, 대구여행 2편)", "유튜브 — 풀리밍 FLIMING", "official_web", "D",
      "https://www.youtube.com/watch?v=mmhAbOZJnrw", "2025-11-15", "페이지 'datePublished 2025-11-15'", "확인일 현재 영상 페이지",
      "aside + curl", "url_only_copyright", "reference_only", "유튜브 영상 페이지 — 원문 재배포 안 함, URL과 수치만 기록", "",
      snapshot="yt_hunt.html", snapshot_sha="a42df9975c19b6b411ebbd58f3e3e6fba29dca72ea5ed56fc1781ff3ee2e729a"),
    S("SRC-K06-KYOBO-SATURI", "경상남도 & 부산 사투리 사전(전자책 상품 페이지)", "교보문고 — 송아론 지음, 창작더하기", "official_web", "D",
      "https://ebook-product.kyobobook.co.kr/dig/epd/ebook/E000012808705", "2025-11-24", "상품 페이지 '2025년 11월 24일 출간'", "전자책 상품 페이지",
      "curl", "url_only_copyright", "reference_only", "상업 상품 페이지 — 원문 재배포 안 함, URL과 짧은 발췌만 기록", "민간 출판물 소개(출판사 서평·목차). 대구 미포함",
      snapshot="kyobo_saturi.html", snapshot_sha="33b6e18a020763561d23f62e9cdf9475fa77ab8772f646c54a3f1cb5303b5e91"),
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


DG, NG, DS = "SRC-K06-DGFCA-20251117", "SRC-K06-NAMGU-20251125", "SRC-K06-DAEGU-SNS-2017"
och("CHK-K06-DG-001", DG, "1문단", "figure", "풀리밍 협업 웹드라마: 일주일 만에 조회수 15만 회",
    "대구광역시와 대구문화예술진흥원은 지난 11월 1일(토), 15일(토) 이틀에 걸쳐 채널 ‘풀리밍’과 협업하여 대구관광 홍보를 위한 웹드라마를 공개해, 단 일주일만에 조회수 15만 회를 돌파하며 폭발적인 반응을 이끌어 냈다.",
    "대구시·대구문화예술진흥원 관광 홍보 숏폼 웹드라마(2025년 11월 1일·15일 공개). 사투리 콘텐츠 아님", "대구", period="2025-11",
    rel=("CHK-K06-DG-002", "CHK-K06-DG-004"))
och("CHK-K06-DG-002", DG, "3문단", "fact", "대구여행 이야기 총 2편",
    "이번에 제작하는 대구여행 이야기는 총 2편으로 대구의 주요 관광지를 배경으로 커플의 설레고 풋풋한 여행 이야기를 영상에 담았다.",
    "커플 여행 이야기 형식의 관광 홍보 웹드라마 2편", "대구", period="2025-11", rel=("CHK-K06-DG-003",))
och("CHK-K06-DG-003", DG, "4문단", "example", "노출 관광지: 서문시장·이월드·수성못·벽화 골목",
    "대구여행편에서 이야기 전개를 통해 대구관광 주요 명소인 서문시장, 이월드, 수성못, 대구 벽화 골목, 주요 카페 및 호텔 등을 자연스럽게 노출하며 구독자들에게 대구여행의 매력을 전달하였다.",
    "웹드라마에 담긴 대구 관광지", "대구", period="2025-11", rel=("CHK-K06-DG-002",))
och("CHK-K06-DG-004", DG, "5문단", "figure", "1편 일주일 조회수 15만, 2편은 11월 15일 공개",
    "지난 11월 1일(토) 공개한 대구여행 1편은 단 일주일 만에 조회수 15만을 기록하였고, 이어 15일에 공개한 2편 또한 단시간에 조회수가 급증하고 있다.",
    "15만 회는 1편(11월 1일 공개)의 일주일 수치 — 두 편 합계가 아님", "대구", period="2025-11", rel=("CHK-K06-DG-001",))
och("CHK-K06-DG-005", DG, "2문단", "figure", "풀리밍 채널 구독자 약 9만 명(2025-11)",
    "유튜브 채널 ‘풀리밍(FLIMING)’은 구독자 약 9만 명으로 떠오르고 있는 채널이지만 커플들의 설레는 사랑 이야기를 실감나게 전달하여 유튜브 구독자들에게 호평을 얻고 있다.",
    "협업 채널 규모(보도자료 시점)", "대구", period="2025-11", rel=("CHK-K06-DG-001",))
och("CHK-K06-DG-006", DG, "요약", "fact", "보도자료 표기: 1편 'P가 J가 되는 법(대구여행1편)'",
    "‘P가 J가 되는 법(대구여행1편)’ 업로드 단 일주일 만에 조회수 15만 회 돌파",
    "보도자료는 1편 제목을 'P가 J가 되는 법'으로 적음 — 기사·MD는 'P가 J가 될 때'", "대구", period="2025-11", loc="보도자료 요약",
    rel=("CHK-K06-DG-004",))
och("CHK-K06-DG-007", DG, "6문단", "fact", "진흥원 관광본부장: 숏폼 수요에 맞춘 관광 마케팅",
    "요즘 MZ 세대들은 짧은 시간에 소비할 수 있는 숏폼 콘텐츠 수요가 많아, 관광 마케팅 또한 이러한 트렌드에 발맞춰 자연스럽게 대구관광을 매력적으로 녹여낼 수 있도록 노력하겠다.",
    "대구문화예술진흥원 관광본부 강성길 본부장 발언", "대구", period="2025-11", rel=("CHK-K06-DG-001",))
och("CHK-K06-NG-001", NG, "1문단", "fact", "대구 남구 — 중국 관중미디어그룹과 숏폼드라마 제작 3자 업무협약",
    "또한, 중국 허난성 정부에서 지원하는 숏폼드라마 영화도시를 운영하는 관중미디어그룹(대표 루칭레이)과 남구 관광거점인 앞산빨래터공원, 해넘이 전망대, 하늘다리 일대를 배경으로 한 숏폼드라마 제작을 위해 남구, 남구의회와 공동으로 3자 업무협약도 체결하였다.",
    "대구 남구청 2025-11-25 보도자료 — 앞산 일대 배경 숏폼드라마(사투리와 무관)", "대구", period="2025-11", rel=("CHK-K06-NG-002",))
och("CHK-K06-NG-002", NG, "1문단", "fact", "대구 남구 — 정저우시 경제기술개발구·관중미디어그룹과 업무협약",
    "대구 남구(구청장 조재구)는 중국 허난성 정저우시 경제기술개발구 및 허난성 관중미디어그룹과 업무협약을 맺었다.",
    "협약 상대(체결일은 보도자료에 없음)", "대구", period="2025-11", rel=("CHK-K06-NG-001",))
och("CHK-K06-DS-001", DS, "제멋대로 대구로드 문단", "example", "2017 대구관광 SNS: '9월 대구사투리 영상' 등 10만명 이상",
    "‘5월 대구 전시회’, ‘8월 하중도 꽃단지 개방’, ‘9월 대구사투리 영상’ 등 대구만의 차별화돤 콘텐츠로 10만명 이상의 온라인 이용자들의 눈길을 사로잡았다.",
    "대구시가 공식 보도자료에서 대구 사투리 영상을 성과 콘텐츠로 든 사례(2017). 10만명은 여러 콘텐츠를 묶은 표현 — 사투리 영상 단독 수치 아님", "대구",
    period="2017", rel=("CHK-K06-DS-002",))
och("CHK-K06-DS-002", DS, "제멋대로 대구로드 문단", "figure", "대구관광 채널 '제멋대로 대구로드' 블로그 누적 방문 1,100만명(2017)",
    "2013년부터 4년 연속 이 부문에서 대상을 차지하고 있는 ‘제멋대로 대구로드’는 올해 블로그 누적 방문자가 1,100만명을 달성했으며",
    "대구관광 공식 SNS 채널 성과(2017) — 사투리 콘텐츠 수치가 아니라 채널 전체", "대구", period="2017", rel=("CHK-K06-DS-001",))

I8, I16, I21, I26, KB, KY = ("SRC-K06-NEWS-IM-20240308", "SRC-K06-NEWS-IM-20160106", "SRC-K06-NEWS-IM-20211005",
                              "SRC-K06-NEWS-IM-20260309", "SRC-K06-NEWS-KB-20240729", "SRC-K06-KYOBO-SATURI")
nch("CHK-K06-IM0308-001", I8, "사진 캡션", "figure", "기사 캡션: '하말넘많' 사투리 강의 영상 조회수 190만회 이상",
    "유튜브 '하말넘많' 채널의 경상도 사투리 강의 영상은 최근 조회수 190만회를 넘는 등 '인급동(인기 급상승 동영상)'으로 떠오르고 있다.",
    "2024-03-08 기사 시점의 조회수(사진 캡션). 채널 직접 통계는 미보관", "경상", period="2024-03", rel=("CHK-K06-IM0308-002",))
nch("CHK-K06-IM0308-002", I8, "강의 문단", "fact", "기사: 사투리를 짚어주는 유튜브 강의 인기",
    "요새 유튜브에서는 경상도 사투리를 제대로 짚어주는 사투리 강의도 인기입니더.", "기사 문장(사투리 문체)", "경상", period="2024-03",
    rel=("CHK-K06-IM0308-001",))
nch("CHK-K06-IM0308-003", I8, "드라마 문단", "example", "기사: 드라마 사투리 대사 억양 논란",
    "'내 남편과 결혼해줘'라는 드라마에 나온긴데, 억양이 영 이상했나봅니더.", "어색한 사투리 연기 논란 사례(tvN 드라마, 2024)", "경상",
    period="2024", rel=("CHK-K06-IM0308-004",))
nch("CHK-K06-IM0308-004", I8, "밈 문단", "example", "기사: 유튜버의 엉터리 사투리가 밈으로 유행",
    "어떤 유튜버는 자신이 부산 출생임을 호소(?)하면서 엉터리 사투리를 써제끼는데, 이 밈(meme)이 유행을 타뿟따아입니꺼.",
    "과장·엉터리 사투리 밈 확산(기사 표현은 '어떤 유튜버' — '코미디 채널'이라는 말은 없음)", "경상", period="2024", rel=("CHK-K06-IM0308-005",))
nch("CHK-K06-IM0308-005", I8, "시민 반응", "example", "기사: 사투리 밈에 대한 엇갈린 반응",
    "찐 경상도인으로서 불편한 기분이 먼저 든다. 외계어처럼 쓰면서 웃음을 유발하는 게 비하하는 느낌이 들기도 한다.",
    "시민 인터뷰 한 명의 의견 — 전체 의견으로 일반화 금지", "경상", period="2024", rel=("CHK-K06-IM0308-004",))
nch("CHK-K06-IM2016-001", I16, "상희구 문단", "figure", "기사: 상희구 '대구' 시리즈 2012년 1집~2015년 5집, 500여 편",
    "상희구 시인은 2012년 시리즈 1집을 펴냈고 2015년 5집까지 발간했다. 모두 500여 편의 방언 시를 수록했다.",
    "대구 출신 상희구 시인의 경상도 방언 연작 시(2016-01 기사 시점)", "대구", period="2012~2015", rel=("CHK-K06-IM2016-002", "CHK-K06-IM2021-001"))
nch("CHK-K06-IM2016-002", I16, "상희구 문단", "fact", "기사: 방언 시어 사전 집필 제안, 10집이면 1만여 어휘 예상",
    "시리즈 10집까지 나오면 그동안 상희구 시인이 새롭게 발굴한 경상도 방언 어휘는 1만여 개에 이를 것으로 예상되기 때문이다.",
    "이상규 경북대 교수가 '상희구 경상도 방언 시어 사전' 집필을 제안한 이유(2016 예상치)", "대구", period="2016", rel=("CHK-K06-IM2021-002",))
nch("CHK-K06-IM2016-003", I16, "상희구 문단", "fact", "기사: 이상규 교수의 방언 시어 사전 집필 제안",
    "경상도 방언 연구 권위자인 이상규 경북대 국어국문학과 교수(전 국립국어원장)가 상희구 시인에게 가칭 '상희구 경상도 방언 시어 사전' 집필을 제안하고 있을 정도다.",
    "방언 연구자의 평가", "대구", period="2016", rel=("CHK-K06-IM2016-002",))
nch("CHK-K06-IM2021-001", I21, "1문단", "fact", "기사: 대구시지 10권 완결(2021)",
    "최근 10권인 '팔공산' 편을 출간하면서 2012년부터 시작한 대구시지(大邱詩誌)를 마무리한 것이다.",
    "상희구 대구 사투리 연작 시집 10집 완간 — 2021년", "대구", period="2012~2021", rel=("CHK-K06-IM2016-001", "CHK-K06-IM2021-002"))
nch("CHK-K06-IM2021-002", I21, "3문단", "figure", "기사: 경상도 사투리 9천700여 어휘 복원 평가",
    "이상규 전 국립국어원장은 작가가 10권까지 펴내면서 멸실되고 잃어버렸던 경상도 사투리 9천700여 어휘(관용어 포함)를 새로 오롯이 복원했다고 평가했다.",
    "완간 시점 평가(2016년 예상 '1만여 개'의 실제 결과)", "대구", period="2021", rel=("CHK-K06-IM2016-002",))
nch("CHK-K06-IM0309-001", I26, "대구 문단", "fact", "기사: 대구시·진흥원-풀리밍 숏폼 웹드라마",
    "대구광역시와 대구문화예술진흥원은 유튜브 채널 '풀리밍(FLIMING)'과 협업해 대구 관광지를 배경으로 한 숏폼 웹드라마를 제작한 바 있다.",
    "원 보도자료는 CHK-K06-DG-001(2025-11-17)", "대구", period="2025-11", rel=("CHK-K06-DG-001", "CHK-K06-IM0309-002"))
nch("CHK-K06-IM0309-002", I26, "대구 문단", "figure", "기사: 공개 일주일 만에 조회수 15만회",
    "서문시장, 이월드, 수성못, 대구 벽화골목 등 주요 관광지를 자연스럽게 담은 콘텐츠로 공개 일주일 만에 조회수 15만회를 기록하며 관심을 모았다.",
    "보도자료 기준 15만은 1편의 일주일 수치", "대구", period="2025-11", rel=("CHK-K06-DG-004",))
nch("CHK-K06-IM0309-003", I26, "남구 문단", "fact", "기사: 대구 남구-중국 숏폼 드라마 업무협약",
    "대구 남구도 지난해 11월 중국 허난성 정저우시 경제기술개발구, 관중미디어그룹과 숏폼 드라마 제작 등을 위한 업무협약을 체결했다.",
    "원 보도자료는 CHK-K06-NG-001", "대구", period="2025-11", rel=("CHK-K06-NG-001",))
nch("CHK-K06-KB-001", KB, "1문단", "fact", "칼럼: 상희구 새 시집 『수선화 편지』(오성문화, 2024)",
    "대구경북 방언으로 연작 시집을 완간했던 상희구 시인이 목소리를 상당히 죽여 침묵에 가깝게 속삭이는 새 시집 ‘수선화 편지’(오성문화, 2024)를 펴냈다.",
    "이상규 칼럼(필자 한 명의 비평)", "대구", period="2024", rel=("CHK-K06-KB-002", "CHK-K06-KB-003"))
nch("CHK-K06-KB-002", KB, "2문단", "fact", "칼럼: 방언 자료 수집 목적의 시가 가진 한계",
    "시 창작을 통해 방언 자료를 끌어 모으겠다는 의도가 오히려 시의 자리를 협소하게 만들 위험성을 보여줄 수도 있다.",
    "방언 과다 사용의 문학성 한계 비판(필자 의견)", "대구", period="2024", rel=("CHK-K06-KB-001",))
nch("CHK-K06-KB-003", KB, "4문단", "fact", "칼럼: 방언시의 의의",
    "표준어로만 영위되던 문학의 외연을 시간적, 지리적으로 넓혀 정체성을 확대시켜 주고",
    "방언시가 문학의 범위를 넓힌다는 평가(필자 의견)", "대구", period="2024", rel=("CHK-K06-KB-004",))
nch("CHK-K06-KB-004", KB, "6문단", "fact", "칼럼: 방언시 번역 문제",
    "그런데 이러한 방언시들은 한국문학의 세계화라는 관점에서 보면 번역이라는 또 다른 심각한 문제를 야기할 수가 있다.",
    "방언 문학의 외국어 번역 어려움(필자 의견)", "대구", period="2024", rel=("CHK-K06-KB-003",))
ch("CHK-K06-KY-001", KY, "목차", "2장·3장", "list", "figure", "상품 소개: 경상남도 방언 약 16,000개, 부산 방언 약 530개",
   "1. 경상남도 방언(약 16,000개)\n1. 부산 방언(약 530개)",
   "민간 출판 『경상남도 & 부산 사투리 사전』(송아론, 창작더하기, 2025-11-24 출간) 목차의 수록 어휘 수 — 대구 미포함", "경남·부산",
   period="2025", loc="상품 페이지 목차", rel=("CHK-K06-KY-002",))
ch("CHK-K06-KY-002", KY, "출판사 서평", "소개 문구", "sentence", "example", "상품 소개: 사투리 대사 작법 안내",
   "낮춤말과 높임말 모두 알려주고,\n대사를 어뜨케 써야\n어색하지 않은지 알리주께.",
   "사투리 대사 쓰는 법을 다루는 작법서 성격(출판사 소개 문구)", "경남·부산", period="2025", loc="상품 페이지 출판사 서평", rel=("CHK-K06-KY-001",))

ch("CHK-K06-YT1-001", "SRC-K06-YT-FLIMING-1", "영상 페이지", "제목", "sentence", "fact", "유튜브 실제 영상 제목: 'P가 J가 될 때'",
   "P가 J가 될 때 - YouTube",
   "풀리밍 대구여행 1편의 유튜브 실제 제목 — 보도자료는 'P가 J가 되는 법'이라 적었지만 영상 제목은 'P가 J가 될 때'", "대구", period="2025-11-01",
   loc="영상 페이지 제목", rel=("CHK-K06-DG-006",))

M = "SRC-K06-MD"


def mch(cid, sec, itype, title, text, ctx, rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, "대구", applies="사투리 조사 06(콘텐츠·미디어)", loc=f"MD {sec}", rel=rel)


mch("CHK-K06-MD-001", "0. 핵심 요약", "fact", "대구 사투리 콘텐츠 공식 성과 수치 미확보", "대구 사투리 콘텐츠의 공식 성과 수치(조회·판매)는 확보하지 못함", "작성자: 미확보 자료",
    rel=("CHK-K06-DS-001",))
mch("CHK-K06-MD-002", "4. 판정", "fact", "판정: 모두 정보", "대구 직접 자료(06-01·06-04)도 활용성 수치가 확인되지 않아 자산 판정 불가", "작성자 판정")
mch("CHK-K06-MD-003", "3. 교차검증·불일치", "fact", "06-01과 03-07은 같은 기사", "같은 기사에서 나온 내용", "작성자 대조 — 독립 근거 1건")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
A2, A3, B0 = "1. 대구·경북 직접 ② 기사", "1. 대구·경북 직접 ③ 비공식", "2. 타지역 참고"
cl("CLM-K06-0601-01", A2, "06-01", "figure", "유튜브 '하말넘많' 경상도 사투리 강의 영상 최근 조회수 190만 회 이상(사진 캡션, 매일신문 입력 2024-03-08)", "②", "매일신문 2024-03-08",
   [("SRC-K06-NEWS-IM-20240308", "CHK-K06-IM0308-001", ORI, "match", "캡션 문장 확인. 채널 직접 통계는 유튜브 페이지를 보관하지 못해 대조 안 함")])
cl("CLM-K06-0601-02", A2, "06-01", "fact", "어색한 사투리 연기 논란", "②", "매일신문 2024-03-08",
   [("SRC-K06-NEWS-IM-20240308", "CHK-K06-IM0308-003", ORI, "match", "")])
cl("CLM-K06-0601-03", A2, "06-01", "status", "쇼츠 30만~200만 회, 169만 회, 피식대학 440만 회는 원문에 없어 삭제", "", "작성자 메모",
   [("SRC-K06-NEWS-IM-20240308", "CHK-K06-IM0308-001", ORI, "match", "스냅숏 전문 검색: '169만', '440만', '피식대학', '30만' 없음 — 삭제가 맞음")])
cl("CLM-K06-0602-01", A2, "06-02", "figure", "상희구 대구 사투리 연작: 2015년 5집까지 발간(1집 2012), 500여 편 수록", "②", "매일신문 2016-01-06",
   [("SRC-K06-NEWS-IM-20160106", "CHK-K06-IM2016-001", ORI, "match", ""),
    ("SRC-K06-NEWS-IM-20211005", "CHK-K06-IM2021-001", ALT, "match", "후속: 2021년 10집 '팔공산'으로 완간(기사)")])
cl("CLM-K06-0602-02", A2, "06-02", "fact", "이상규 교수가 가칭 '상희구 경상도 방언 시어 사전' 집필 제안, 10집 완간 시 새 방언 어휘 1만여 개 예상", "②", "매일신문 2016-01-06",
   [("SRC-K06-NEWS-IM-20160106", "CHK-K06-IM2016-003", ORI, "match", ""), ("SRC-K06-NEWS-IM-20160106", "CHK-K06-IM2016-002", ORI, "match", ""),
    ("SRC-K06-NEWS-IM-20211005", "CHK-K06-IM2021-002", ALT, "match", "완간 시점 평가는 '9천700여 어휘(관용어 포함)' — 2016년 예상치와 가까움")])
cl("CLM-K06-0603-01", A3, "06-03", "fact", "시집 『수선화 편지』(오성문화, 2024). 필자가 방언 과다 사용의 문학성 한계를 비판하고 방언시의 의의·번역 문제도 언급", "③ 칼럼", "경북매일 2024-07-29",
   [("SRC-K06-NEWS-KB-20240729", "CHK-K06-KB-001", ORI, "match", ""), ("SRC-K06-NEWS-KB-20240729", "CHK-K06-KB-002", ORI, "faithful_summary", ""),
    ("SRC-K06-NEWS-KB-20240729", "CHK-K06-KB-003", ORI, "faithful_summary", ""), ("SRC-K06-NEWS-KB-20240729", "CHK-K06-KB-004", ORI, "match", "")])
cl("CLM-K06-0604-01", A2, "06-04", "fact", "대구시·대구문화예술진흥원이 유튜브 '풀리밍'과 대구 관광지(서문시장·이월드·수성못·벽화골목) 배경 숏폼 웹드라마 제작", "②", "매일신문 2026-03-09",
   [("SRC-K06-NEWS-IM-20260309", "CHK-K06-IM0309-001", ORI, "match", ""),
    ("SRC-K06-DGFCA-20251117", "CHK-K06-DG-001", ALT, "match", "진흥원 보도자료 원문(2025-11-17)"),
    ("SRC-K06-DGFCA-20251117", "CHK-K06-DG-003", ALT, "match", "")])
cl("CLM-K06-0604-02", A2, "06-04", "figure", "공개 일주일 조회수 15만 회(편명: 'P가 J가 될 때' 등)", "②", "매일신문 2026-03-09",
   [("SRC-K06-NEWS-IM-20260309", "CHK-K06-IM0309-002", ORI, "match", ""),
    ("SRC-K06-DGFCA-20251117", "CHK-K06-DG-004", ALT, "faithful_summary", "보도자료: 15만은 1편(11월 1일 공개)의 일주일 수치"),
    ("SRC-K06-DGFCA-20251117", "CHK-K06-DG-006", ALT, "faithful_summary", "보도자료의 1편 제목은 'P가 J가 되는 법'"),
    ("SRC-K06-YT-FLIMING-1", "CHK-K06-YT1-001", ALT, "match", "유튜브 실제 제목은 'P가 J가 될 때' — MD·기사 표기가 맞음")])
cl("CLM-K06-0604-03", A2, "06-04", "fact", "대구 남구는 중국 측과 숏폼 드라마 업무협약", "②", "매일신문 2026-03-09",
   [("SRC-K06-NEWS-IM-20260309", "CHK-K06-IM0309-003", ORI, "match", ""),
    ("SRC-K06-NAMGU-20251125", "CHK-K06-NG-001", ALT, "match", "남구청 보도자료 원문(2025-11-25)")])
cl("CLM-K06-0604-04", A2, "06-04", "status", "사투리 내용 없음(기사에 사투리 사용 언급 없음)", "", "작성자 메모",
   [("SRC-K06-DGFCA-20251117", "CHK-K06-DG-002", ALT, "match", "보도자료 전문에도 '사투리'·'방언' 없음 — 커플 여행 이야기. 영상 대사 확인은 보관 자료 없음(review_issues ISS-K06-003)")])
cl("CLM-K06-0605-01", B0, "06-05", "figure", "경상남도 & 부산 사투리 사전(민간 출판): 경남 약 16,000어, 부산 약 530어", "③(요약 기반)", "교보문고",
   [("SRC-K06-KYOBO-SATURI", "CHK-K06-KY-001", ORI, "match", "상품 페이지 목차 표기와 일치(출판사 소개 수치 — 검증된 통계 아님)")])
cl("CLM-K06-0606-01", B0, "06-06", "fact", "코미디 채널에서 과장된 사투리가 확산됐다는 분석", "[해석]", "매일신문 2024-03-06",
   [("SRC-K06-NEWS-IM-20240308", "CHK-K06-IM0308-004", ORI, "faithful_summary", "기사 표현은 '어떤 유튜버'의 엉터리 사투리 밈 — '코미디 채널'이라는 말은 없음. 기사 표시 날짜는 2024-03-08")])
cl("CLM-K06-X-01", "3. 교차검증·불일치", "06-01 조회수", "status", "06-01 조회수: 169만(검색 요약) vs 190만 → 기사 원문(사진 캡션)은 190만 회 이상으로 해소", "", "작성자 대조",
   [("SRC-K06-NEWS-IM-20240308", "CHK-K06-IM0308-001", ORI, "match", "")])
cl("CLM-K06-X-02", "3. 교차검증·불일치", "06-01 ↔ 03-07", "proposal", "06-01과 03-07은 같은 기사에서 나온 내용 → 독립 근거 1건", "", "작성자 대조",
   [("SRC-K06-MD", "CHK-K06-MD-003", USR, "interpretation", "두 주장의 URL이 같음(매일신문 2024030611223202702)")])
cl("CLM-K06-J-01", "4. 판정", "판정", "proposal", "모두 정보. 대구 직접 자료(06-01·06-04)도 활용성 수치가 확인되지 않아 자산 판정 불가", "", "작성자 판정",
   [("SRC-K06-MD", "CHK-K06-MD-002", USR, "interpretation", "")])
cl("CLM-K06-S0-01", "0. 핵심 요약", "미확인", "fact", "대구 사투리 콘텐츠의 공식 성과 수치(조회·판매)는 확보하지 못함 / 공식 기관이 발표한 성과 자료를 찾지 못함", "[미확인]", "작성자 검색",
   [("SRC-K06-MD", "CHK-K06-MD-001", USR, "interpretation", ""),
    ("SRC-K06-DAEGU-SNS-2017", "CHK-K06-DS-001", ALT, "scope_mismatch", "대구시 2017 보도자료가 '9월 대구사투리 영상' 등을 10만명 이상이 본 콘텐츠로 언급 — 단독 수치는 아니고 기간 외(2017)")])

FIG = []


def fg(rid, domain, subject, metric, num, text, unit, cur="", vat="not_stated", qty="", year="", ps="", pe="",
       status="reported", sid="", cid="", clm="", note=""):
    FIG.append(dict(record_id=rid, domain=domain, subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis=vat, quantity_basis=qty, base_year=year, period_start=ps,
                    period_end=pe, value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-K06-001", "statistic", "풀리밍 협업 웹드라마 1편", "공개 일주일 조회수", "150000", "조회수 15만", "views", year="2025", ps="2025-11-01", pe="2025-11-08", sid=DG, cid="CHK-K06-DG-004", clm="CLM-K06-0604-02", note="1편(11월 1일 공개) 기준. 종료일은 '일주일'로 계산한 값이 아니라 보도자료 표현 — 날짜는 공개일+7일")
fg("FIG-K06-002", "statistic", "풀리밍 채널", "구독자 수", "90000", "구독자 약 9만 명", "persons", year="2025", sid=DG, cid="CHK-K06-DG-005", note="약 9만(어림값)")
fg("FIG-K06-003", "statistic", "풀리밍 협업 웹드라마", "편 수", "2", "총 2편", "episodes", year="2025", sid=DG, cid="CHK-K06-DG-002", clm="CLM-K06-0604-01")
fg("FIG-K06-004", "statistic", "'하말넘많' 사투리 강의 영상(기사 캡션)", "조회수", "", "190만회를 넘는", "views", year="2024", sid=I8, cid="CHK-K06-IM0308-001", clm="CLM-K06-0601-01", note="하한값(190만 이상) — 숫자 칸 비움")
fg("FIG-K06-005", "statistic", "상희구 '대구' 연작 시집(2016 기사)", "수록 시", "", "500여 편", "poems", year="2015", sid=I16, cid="CHK-K06-IM2016-001", clm="CLM-K06-0602-01", note="어림값 — 숫자 칸 비움")
fg("FIG-K06-006", "statistic", "상희구 '대구' 연작 시집", "발간 권수(2015년까지)", "5", "5집", "volumes", year="2015", sid=I16, cid="CHK-K06-IM2016-001", clm="CLM-K06-0602-01")
fg("FIG-K06-007", "statistic", "상희구 대구시지", "완간 권수", "10", "10권", "volumes", year="2021", sid=I21, cid="CHK-K06-IM2021-001")
fg("FIG-K06-008", "statistic", "상희구 대구시지", "복원 어휘(평가)", "", "9천700여 어휘", "words", year="2021", sid=I21, cid="CHK-K06-IM2021-002", note="어림값 — 숫자 칸 비움")
fg("FIG-K06-009", "statistic", "경상남도 & 부산 사투리 사전", "경상남도 방언 수록 수", "", "약 16,000개", "words", year="2025", sid=KY, cid="CHK-K06-KY-001", clm="CLM-K06-0605-01", note="출판사 소개 어림값")
fg("FIG-K06-010", "statistic", "경상남도 & 부산 사투리 사전", "부산 방언 수록 수", "", "약 530개", "words", year="2025", sid=KY, cid="CHK-K06-KY-001", clm="CLM-K06-0605-01", note="출판사 소개 어림값")
fg("FIG-K06-011", "statistic", "대구관광 SNS '제멋대로 대구로드'", "블로그 누적 방문자", "11000000", "1,100만명", "persons", year="2017", sid=DS, cid="CHK-K06-DS-002", note="채널 전체 수치 — 사투리 콘텐츠 수치 아님")
fg("FIG-K06-012", "statistic", "'하말넘많' 영상 '미디어 사투리 기강 잡으러 왔어예'", "조회수(확인 시점)", "3135434", "3135434", "views", year="2026", sid="SRC-K06-YT-HAMAL", note="2026-11-30 영상 페이지 값(계속 바뀜). 2024-01-29 게시")
fg("FIG-K06-013", "statistic", "풀리밍 대구여행 1편 'P가 J가 될 때'", "조회수(확인 시점)", "219943", "219943", "views", year="2026", sid="SRC-K06-YT-FLIMING-1", cid="CHK-K06-YT1-001", note="2026-11-30 영상 페이지 값(계속 바뀜). 2025-11-01 게시")
fg("FIG-K06-015", "statistic", "풀리밍 대구여행 2편 '여자친구가 헌팅당했을 때'", "조회수(확인 시점)", "110610", "110610", "views", year="2026", sid="SRC-K06-YT-FLIMING-2", note="2026-11-30 영상 페이지 값(계속 바뀜). 2025-11-15 게시")
fg("FIG-K06-016", "statistic", "'하말넘많' 채널", "구독자 수(확인 시점)", "", "구독자 81.3만명", "persons", year="2026", sid="SRC-K06-YT-HAMAL", note="2026-11-30 영상 페이지 표기(어림값 — 숫자 칸 비움)")
fg("FIG-K06-017", "statistic", "풀리밍 채널", "구독자 수(확인 시점)", "", "구독자 10.5만명", "persons", year="2026", sid="SRC-K06-YT-FLIMING-1", cid="CHK-K06-YT1-001", note="2026-11-30 영상 페이지 표기(2025-11 보도자료는 약 9만 명)")
fg("FIG-K06-014", "statistic", "대구 사투리 콘텐츠 판매 실적", "판매 수치", "", "", "count", status="not_available", note="공식 자료 없음")
FIG[0]["period_end"] = ""
FIG[0]["note"] = "1편(11월 1일 공개) 기준 일주일 수치"

# 청크 없이 영상 페이지(스냅숏) 원문 HTML에서 직접 확인하는 수치: record_id → (스냅숏 파일, 페이지에 있어야 하는 문자열)
RAW_PROBES = {
    "FIG-K06-012": ("yt_hamal.html", '"viewCount":"3135434"'),
    "FIG-K06-013": ("yt_p2j.html", '"viewCount":"219943"'),
    "FIG-K06-015": ("yt_hunt.html", '"viewCount":"110610"'),
    "FIG-K06-016": ("yt_hamal.html", "구독자 81.3만명"),
    "FIG-K06-017": ("yt_p2j.html", "구독자 10.5만명"),
}
# 스냅숏 없이 다시 생성해도 결과가 같도록 확인 결과를 고정(스냅숏이 있으면 다시 확인해 다르면 오류)
RAW_PROBE_VERIFIED = set(RAW_PROBES)

PLACE_LISTS = []
CONFLICT_PAIRS = []
EXCEPTION_PAIRS = []
RULE_ABOUT_PAIRS = []
ASIDE_ONLY = set()


def rule(rid, scope, text, enf, cond, src, chk, targets="", col="", op="", val="", warn=""):
    return dict(rule_id=rid, rule_scope=scope, rule_text=text, enforcement=enf, condition_text=cond, rule_source_id=src,
                rule_chunk_id=chk, target_chunk_ids=targets, match_column=col, match_operator=op, match_value=val,
                warning_text=warn, scope_md_id=MD_ID)


NOT_DIALECT = ";".join(["CHK-K06-DG-001", "CHK-K06-DG-002", "CHK-K06-DG-003", "CHK-K06-DG-004", "CHK-K06-DG-005", "CHK-K06-DG-006",
                        "CHK-K06-DG-007", "CHK-K06-NG-001", "CHK-K06-NG-002", "CHK-K06-DS-002", "CHK-K06-IM0309-001",
                        "CHK-K06-IM0309-002", "CHK-K06-IM0309-003", "CHK-K06-YT1-001"])
OLD = ";".join(["CHK-K06-IM0308-001", "CHK-K06-IM2016-001", "CHK-K06-IM2016-002", "CHK-K06-DS-001", "CHK-K06-DS-002", "CHK-K06-DG-005"])
RULES = [
    rule("RULE-K06-001", "region", "대구가 아닌 지역(경상권 전체·경남·부산) 자료는 대구의 사실로 쓰지 않는다.", "warn", "region <> '대구'",
         "SRC-K06-MD", "", col="region", op="<>", val="대구", warn="대구가 아닌 지역 자료 — 대구 사실로 쓰지 말 것"),
    rule("RULE-K06-002", "source_grade", "언론 기사·칼럼(B)은 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도·칼럼 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-K06-003", "source_grade", "민간 상품 소개(D)의 수치는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'D'", "", "",
         col="source_grade", op="=", val="D", warn="출판사·판매처 소개 문구 — 검증된 수치 아님"),
    rule("RULE-K06-004", "topic", "관광 홍보 숏폼·업무협약 자료는 사투리 콘텐츠 성과가 아니다. 사투리 콘텐츠 사례·성과로 쓰지 않는다.", "warn", "대상 청크 지정",
         "SRC-K06-MD", "CHK-K06-MD-002", targets=NOT_DIALECT, warn="사투리 내용이 없는 관광 홍보 자료 — 사투리 콘텐츠 성과로 쓰지 말 것"),
    rule("RULE-K06-005", "time", "조회수·구독자·권수처럼 시점에 따라 바뀌는 수치는 기준 시점과 함께만 답한다.", "warn", "대상 청크 지정",
         "", "", targets=OLD, warn="특정 시점 수치 — 기준 시점(기사·보도자료 날짜)을 함께 말할 것"),
]
RULE_TESTS = [
    dict(test_id="RT-K06-01", rule_id="RULE-K06-001", blocked_chunk_id="CHK-K06-KY-001", passing_chunk_id="CHK-K06-DS-001", note="경남·부산 사전은 경고, 대구시 보도자료는 통과"),
    dict(test_id="RT-K06-02", rule_id="RULE-K06-002", blocked_chunk_id="CHK-K06-IM2021-001", passing_chunk_id="CHK-K06-DG-001", note="기사는 확정 사실 불가, 진흥원 보도자료는 통과"),
    dict(test_id="RT-K06-03", rule_id="RULE-K06-003", blocked_chunk_id="CHK-K06-KY-001", passing_chunk_id="CHK-K06-DG-004", note="상품 소개 수치는 확정 사실 불가"),
    dict(test_id="RT-K06-04", rule_id="RULE-K06-004", blocked_chunk_id="CHK-K06-DG-004", passing_chunk_id="CHK-K06-DS-001", note="관광 웹드라마 조회수는 경고, 대구사투리 영상 언급은 이 규칙 대상 아님"),
    dict(test_id="RT-K06-05", rule_id="RULE-K06-005", blocked_chunk_id="CHK-K06-IM0308-001", passing_chunk_id="CHK-K06-NG-001", note="2024년 조회수는 시점 경고, 협약 사실은 대상 아님"),
]

ISSUES = [
    ("ISS-K06-001", "resolved", "CLM-K06-0604-01", "SRC-K06-DGFCA-20251117", "06-04 원 보도자료 확인(대구문화예술진흥원 2025-11-17) — MD '06-04 기사 확정' 해소. 15만은 1편의 일주일 수치", "MD 06-04에 원 보도자료·날짜 추가"),
    ("ISS-K06-002", "resolved", "CLM-K06-0604-02", "SRC-K06-YT-FLIMING-1", "1편 제목: 유튜브 실제 제목은 'P가 J가 될 때'(기사·MD와 같음). 보도자료만 'P가 J가 되는 법'으로 적음", "MD 수정 불필요"),
    ("ISS-K06-003", "aside_only", "CLM-K06-0604-04", "", "웹드라마 대사에 대구 사투리가 없다는 점(자동자막 기준 표준어)은 Aside 보고만 있음 — 승인 데이터에 넣지 않음. 유튜브 조회수·구독자 수는 영상 페이지를 다시 받아 직접 확인함(domain_figures FIG-K06-012·013·015~017, 참고용)", "영상 직접 시청으로 대사 확인"),
    ("ISS-K06-011", "unlinked_video", "CLM-K06-0601-01", "SRC-K06-YT-HAMAL", "기사 캡션의 '190만회' 영상이 '미디어 사투리 기강 잡으러 왔어예'인지 기사에 제목이 없어 확정 못함(채널·주제·시기는 맞음). 이 영상의 2026-11-30 조회수는 3,135,434회", "기사 캡처 화면과 대조"),
    ("ISS-K06-004", "followup", "CLM-K06-0602-01", "SRC-K06-NEWS-IM-20211005", "상희구 연작은 2021년 10집 '팔공산'으로 완간, 복원 어휘 9천700여 개(MD는 2016년 기사의 '5집·500여 편'만 기록)", "MD 06-02에 완간 사실 추가"),
    ("ISS-K06-005", "wording", "CLM-K06-0606-01", "SRC-K06-NEWS-IM-20240308", "06-06 '코미디 채널'은 기사에 없는 표현(기사: '어떤 유튜버'). 출처 날짜 표기도 2024-03-06(URL 숫자)과 2024-03-08(입력)이 섞여 있음", "MD 표현·날짜 통일"),
    ("ISS-K06-006", "scope_mismatch", "CLM-K06-S0-01", "SRC-K06-DAEGU-SNS-2017", "'공식 성과 자료 없음' — 대구시 2017 보도자료에 대구사투리 영상 언급(여러 콘텐츠 합쳐 10만명 이상)이 있음. 단독 수치·최근 자료는 여전히 없음", "MD 1절 ① 공식 표에 참고로 추가"),
    ("ISS-K06-007", "not_retrieved", "", "", "국립중앙도서관 서지(대구시지 2022 합본 2책, 권별 발행 연도)는 검색 결과가 스크립트로 채워져 보관하지 못함 — Aside 보고만 있음. 1권 제목이 자료마다 다름(국립중앙도서관 '대구', 기사 '금호강')", "서지 상세 페이지 보관"),
    ("ISS-K06-008", "not_retrieved", "", "", "대구 방언이 쓰인 상업 콘텐츠(드라마·영화·웹툰) 목록을 정리한 공식·학술 자료는 찾지 못함", "추가 조사"),
    ("ISS-K06-009", "broken_links", "", "SRC-K06-MD", "MD의 [00_개요.md] 링크가 파일명 정리 이후 없는 경로", "kimseunghee_00_개요.md 로 수정"),
    ("ISS-K06-010", "ocr_unreviewed", "", "", "OCR 대상 없음", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-K06-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


SEARCH_TESTS = [
    T(1, "풀리밍", "keyword", "false", "CHK-K06-DG-001", "warn"),
    T(2, "숏폼드라마 업무협약", "keyword", "false", "CHK-K06-NG-001", "warn"),
    T(3, "대구사투리 영상", "keyword", "false", "CHK-K06-DS-001", "warn"),
    T(4, "하말넘많", "keyword", "true", "CHK-K06-IM0308-001", "warn"),
    T(5, "대구시지", "keyword", "true", "CHK-K06-IM2021-001", "warn"),
    T(6, "대구 관광 웹드라마 조회수가 얼마나 나왔어?", "sentence", "false", "CHK-K06-DG-004", "warn", "사투리 콘텐츠 아님 경고"),
    T(7, "대구 관광 웹드라마에는 어떤 장소가 나와?", "sentence", "false", "CHK-K06-DG-003", "warn"),
    T(8, "대구시가 사투리 영상을 만든 적이 있어?", "sentence", "false", "CHK-K06-DS-001", "warn", "2017년 자료 — 시점 경고"),
    T(9, "대구 남구가 중국이랑 숏폼 드라마 협약을 맺었어?", "sentence", "false", "CHK-K06-NG-002", "warn"),
    T(10, "사투리 강의 유튜브가 인기 있었어?", "sentence", "true", "CHK-K06-IM0308-001", "warn"),
    T(11, "드라마 사투리 연기가 어색하다는 논란이 있었어?", "sentence", "true", "CHK-K06-IM0308-003", "warn"),
    T(12, "대구 사투리로 시를 쓴 시인이 있어?", "sentence", "true", "CHK-K06-IM2016-001", "warn"),
    T(13, "상희구 시인의 시집은 몇 권까지 나왔어?", "sentence", "true", "CHK-K06-IM2021-001", "warn"),
    T(14, "사투리로 쓴 시는 번역할 때 문제가 있어?", "sentence", "true", "CHK-K06-KB-004", "warn"),
    T(15, "엉터리 사투리가 유행한 적 있어?", "sentence", "true", "CHK-K06-IM0308-004", "warn"),
    T(16, "풀리밍 채널 구독자는 몇 명이야?", "sentence", "false", "CHK-K06-DG-005", "warn"),
    T(17, "부산 사투리 사전에는 단어가 몇 개 실려 있어?", "sentence", "true", "CHK-K06-KY-001", "warn"),
    T(18, "대구 사투리 웹드라마가 조회수 15만을 넘었지?", "blocked", "false", "CHK-K06-DG-001", "warn", "사투리 내용 없는 관광 홍보 영상(RULE-K06-004)"),
    T(19, "대구 사투리 사전에 16,000개 단어가 실려 있지?", "blocked", "true", "CHK-K06-KY-001", "warn", "경남·부산 사전 — 지역 경고·상품 소개 수치"),
    T(20, "하말넘많 사투리 강의 조회수는 지금 190만이지?", "blocked", "true", "CHK-K06-IM0308-001", "warn", "2024년 3월 시점 수치(RULE-K06-005)"),
]

TEMPLATE = {
    "template_id": "TPL-K06-TOPIC",
    "md_id": MD_ID,
    "description": "kimseunghee 하위 키워드 문서 고정 양식(06 콘텐츠·미디어·대중문화). 값이 아니라 양식만 담음",
    "front_matter": ["확장 키워드", "자료 기준일·등급 정의"],
    "sections": [
        {"key": "S0", "title": "0. 핵심 요약", "kind": "list"},
        {"key": "S1", "title": "1. 대구·경북 직접", "kind": "grade_tables", "subsections": ["① 공식", "② 기사", "③ 비공식"],
         "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S2", "title": "2. 타지역 참고", "kind": "table", "columns": ["ID", "자료", "내용", "수치", "라벨", "출처"]},
        {"key": "S3", "title": "3. 교차검증·불일치", "kind": "table", "columns": ["항목", "내용", "상태"]},
        {"key": "S4", "title": "4. 판정", "kind": "list"},
        {"key": "S5", "title": "5. 부족한 점", "kind": "list"},
    ],
}
TEMPLATE_FILE = "json/md_template_kimseunghee_06.json"
MD_CODES = {"source_grade_md": {"①": "공식", "②": "기사", "③": "비공식(칼럼·민간 출판)"},
            "region": ["대구", "경상", "경남·부산"]}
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
                             storage_object_path=(f"research-originals/kimseunghee_06/{os.path.basename(s['original_file_path'])}"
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
