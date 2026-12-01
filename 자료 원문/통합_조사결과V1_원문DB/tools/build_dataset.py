# -*- coding: utf-8 -*-
"""통합_조사결과V1.md 원문 대조 데이터 패키지 생성기(원문 프롬프트 v2 기준).

- ID는 이 파일에 고정. 모든 ID에 TGV 을 붙인다(kb 스키마 공유).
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
PKG_CODE = "TGV"
ACCESSED = "2026-12-01"
VERSION = "v1"

MD_ID = "MD-TGV"
MD_PATH = "local 리서치/통합_조사결과V1.md"
MD_LAST_COMMIT = "5f61dc486f15fe7db07c025d9e9d065fcc32dda0"
MD_MAIN_HEAD = "e3a40af6d46674ca8b5a699ea3b4e75d210e029e"
MD_BLOB = "c6722128ac141f0dd6d989d074b9d0354df253b3"
MD_SOURCE_ID = "SRC-TGV-MD"
MD_TITLE = "대구 사투리 축제 — 팀 자료조사 통합본 (2027 기획용)"
MD_WRITTEN = "2026-10-30"
MD_VERSION = "V1"
MD_NOTES = "written_date 는 문서의 통합일. 기준 main e3a40af, blob c672212. 원본은 originals/SRC-TGV-MD.md"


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


def OFF(id_, title, pub_name, dtype, url, pub, basis, notes, grade="S", retrieval="curl(다른 패키지 보관본 재사용)", ver="확인일 현재 게시물"):
    return S(id_, title, pub_name, dtype, grade, url, pub, basis, ver, retrieval, "stored", "approved", PUB_R, notes)


def DGP_(id_, title, dept, aid, pub, notes, retrieval="curl(다른 패키지 보관본 재사용)"):
    return OFF(id_, title, f"대구광역시 {dept}(대구시 뉴스룸)", "press_release", DGU + aid, pub, f"페이지 '보도자료 {pub}'", notes, retrieval=retrieval)


SOURCES = [
    S("SRC-TGV-MD", "대구 사투리 축제 — 팀 자료조사 통합본 (통합_조사결과V1.md)", "팀 내부(통합본)", "user_authored", "U", "",
      "2026-10-30", "문서 '통합일: 2026-10-30'", f"git blob {MD_BLOB}", "git show origin/main:<path>", "stored", "internal",
      "팀 내부 문서", "팀원 4명의 조사 파일을 묶은 목차 겸 요약. 5-1절만 새 내용이 있음"),
    DGP_("SRC-TGV-DGP-266595", "2024 대구치맥페스티벌 성황리에 폐막", "농산유통과", "266595", "2024-07-08", "통합본 5-1절 출처(2024 운영 규모). 다른 패키지에서 보관한 것과 같은 파일"),
    DGP_("SRC-TGV-DGP-272303", "대한민국 대표 여름 축제, 대구치맥페스티벌 막 오른다!", "농산유통과", "272303", "2025-07-01", "통합본 5-1절 출처(2025 구역·안전 대책). 개막 전 보도자료라 계획을 적은 글. 이번에 보관", retrieval="curl"),
    DGP_("SRC-TGV-DGP-274465", "대구 대표 축제 치맥페스티벌, 올해 115만 명 방문!", "농산유통과", "274465", "2025-11-05", "통합본 2-2·5절·5-1절의 2025 방문객 근거. 통합본은 '언론'으로 적었으나 원 보도자료가 있음. 다른 패키지에서 보관한 것과 같은 파일"),
    DGP_("SRC-TGV-DGP-276517", "서문·칠성 야시장 2026년 운영 보도자료", "", "276517", "2026-03-26", "통합본 5절(야시장 방문객)의 근거. minju_04 에서 보관한 것과 같은 파일. 제목은 내용으로 요약해 적음"),
    OFF("SRC-TGV-DAEGU-PARK", "대구시 공원현황 — 두류공원", "대구광역시", "official_web", "https://www.daegu.go.kr/env/index.do?menu_id=00000943", "", "게시일 표시 없음", "통합본 5-1절 출처(면적). minju_04 에서 보관한 것과 같은 파일"),
    OFF("SRC-TGV-KOREA-148949008", "정부, 서울 불꽃축제 등 가을철 인파사고 위험요소 사전 제거", "행정안전부(대한민국 정책브리핑 정책뉴스)", "official_web",
        "https://www.korea.kr/news/policyNewsView.do?newsId=148949008", "2025-09-10", "페이지 '2025.09.10 행정안전부'",
        "통합본 5-1절 '정부 기준'의 근거. minju_01 에서 보관한 것과 같은 파일(외부 댓글 위젯 인증 토큰 문자열만 REMOVED_THIRD_PARTY_TOKEN 으로 바꾼 사본, 내려받은 원본 SHA-256 은 minju_01 패키지의 원문 메모에 있음)"),
    NEWS("SRC-TGV-NEWS-IM-20260727", "[일상 속 자율주행] 축제 인파부터 하천·교량까지…대구 'AI 드론'이 살핀다", "매일신문(구민수 기자)", "https://www.imaeil.com/page/view/2026072715502136766", "2026-07-27", "'입력 2026-07-27 16:08:41'",
         "imaeil_260727.html", "dd9d617fe95157487bba97f67bfa1b8fcdb9576c29598a81f6610885bd5bf60c", "통합본 5-1절 출처(AI 드론). 기사 전문에 '100만'·'두류공원관리소' 글자 없음"),
    NEWS("SRC-TGV-NEWS-SEGYE-20260702", "축제 첫날부터 ‘아찔’…대구치맥페스티벌서 불꽃 낙하로 2명 화상", "세계일보", "https://www.segye.com/newsView/20260702508695", "2026-07-02", "주소의 숫자 20260702",
         "segye_260702.html", "1ecc591fd8367d5c1ab4d4774403edd6bf65e0088a4faebf57ad97f92ac3dcac", "통합본 5-1절 출처(2026 사고 사례)"),
]

C = []


def ch(cid, sid, sec, blk, btype, itype, title, text, ctx, region, applies="", cond="", period="", loc="", rel=()):
    C.append(dict(chunk_id=cid, source_id=sid, sec=sec, blk=blk, btype=btype, info_type=itype, short_title=title,
                  text_original=text, search_context=ctx, region=region, applies_to=applies, condition_text=cond,
                  period_text=period, locator=loc, related=list(rel)))


def och(cid, sid, blk, itype, title, text, ctx, applies, period, loc="보도자료 본문", region="대구", rel=()):
    ch(cid, sid, "본문", blk, "paragraph", itype, title, text, ctx, region, applies, "", period, loc, rel)


def nch(cid, sid, blk, itype, title, text, ctx, period="", rel=()):
    ch(cid, sid, "본문", blk, "sentence", itype, title, text, ctx, "대구", "", "", period, "본문", rel)


D24, D25, D25N, DNM, PK, KP, IM, SG = ("SRC-TGV-DGP-266595", "SRC-TGV-DGP-272303", "SRC-TGV-DGP-274465", "SRC-TGV-DGP-276517", "SRC-TGV-DAEGU-PARK", "SRC-TGV-KOREA-148949008",
                                      "SRC-TGV-NEWS-IM-20260727", "SRC-TGV-NEWS-SEGYE-20260702")
F24, F25 = "2024 대구치맥페스티벌(2024-07-03~07-07, 두류공원 일원)", "2025 대구치맥페스티벌(2025-07-02~07-06, 두류공원 일원)"

och("CHK-TGV-PK-001", PK, "두류공원", "figure", "두류공원 면적 1,589,339㎡(두류공원 1,185,289㎡ / 이월드 404,050㎡)",
    "면적 1,589,339㎡(두류공원 1,185,289㎡ / 이월드 404,050㎡)", "대구 두류공원의 면적(이월드 포함). 수용 인원·대관 조건은 이 화면에 없음", "두류공원", "", "공원현황")
och("CHK-TGV-D24-001", D24, "방문객", "figure", "치맥페스티벌 개최 당일 20만 명 정도, 축제 기간 중 총 방문객 수는 100만 명 정도",
    "치맥페스티벌 개최 당일 20만 명 정도가 다녀가 성공 개최의 시작을 알렸고, 축제 기간 중 총 방문객 수는 100만 명 정도이다.", "2024 대구치맥페스티벌(두류공원, 5일) 방문객: 개막일 약 20만 명, 전체 약 100만 명. 폐막 직후 발표한 어림값이고 순간 최대(동시 체류) 인원이 아님", F24, "2024-07", rel=("CHK-TGV-D25N-002",))
och("CHK-TGV-D24-002", D24, "행사 구역", "fact", "2.28 자유광장 ‘트로피컬 치맥클럽’, 2.28기념탑 주차장 ‘하와이안 아이스 펍’, 코오롱 야외음악당 ‘치맥 선셋가든’",
    "2.28 자유광장에 조성된 ‘트로피컬 치맥클럽’과 2.28기념탑 주차장의 ‘하와이안 아이스 펍’, 코오롱 야외음악당의 ‘치맥 선셋가든’이 세 곳에는 각 장소별 콘셉트에 맞는 뮤지션 공연을 펼쳐 친구나 가족 또는 연인 등이 방문해 각자의 취향에 맞게 축제를 즐길 수 있도록 선택의 폭을 넓혔다.", "2024 대구치맥페스티벌의 두류공원 안 행사 구역 3곳과 구역별 콘셉트", F24, "2024-07", rel=("CHK-TGV-D24-004", "CHK-TGV-D25-001"))
och("CHK-TGV-D24-003", D24, "좌석", "figure", "지난해 960석에서 올해 1천500석으로 좌석 수를 늘린 ‘프리미엄 치맥 라운지’는 올해도 전석 매진",
    "다양한 혜택으로 지난해 960석에서 올해 1천500석으로 좌석 수를 대폭 늘린 ‘프리미엄 치맥 라운지’는 올해도 전석 매진 행렬을 이어가면서 치맥페스티벌 대표 콘텐츠로 자리매김했다.", "2024 대구치맥페스티벌 유료 좌석 규모(1,500석)와 매진", F24, "2024-07")
och("CHK-TGV-D24-004", D24, "잔디광장", "figure", "메인 무대가 있는 잔디광장 ‘글로벌 예약 식음존’: 유료 해외 관람객 약 1천 명 이상이 예약",
    "또한, 메인 무대가 있는 잔디광장에는 ‘글로벌 예약 식음존’을 신설해 유료 해외 관람객 약 1천 명 이상이 예약했고 1천200만 원 정도의 매출을 거뒀다.", "2024 대구치맥페스티벌 잔디광장의 해외 관람객 예약 구역 실적", F24, "2024-07", rel=("CHK-TGV-D24-002",))
och("CHK-TGV-D24-005", D24, "대기 줄 분산", "figure", "‘대구로’ 주문으로 긴 줄을 서지 않고 치킨을 구입 — 축제기간 3,500명 정도",
    "시민생활 종합 플랫폼인 ‘대구로’와 연계한 서비스도 강화됐다. 축제장을 방문한 관람객들이 ‘대구로’ 주문으로 긴 줄을 서지 않고 치킨을 구입할 수 있도록 시스템화해 축제기간 3,500명 정도가 혜택을 누렸으며, 지역경제 활성화를 위해 발행한 ‘1만 원’과 ‘5천 원’ 할인 쿠폰도 1천5백만 원 정도가 사용되어 시민들에게 혜택으로 돌아갔다.", "2024 대구치맥페스티벌의 앱 주문(대구로) 이용 규모 — 현장 대기 줄을 줄인 운영 방식", F24, "2024-07")
och("CHK-TGV-D24-006", D24, "참여 규모", "figure", "치킨 관련 36개 업체, 90여 개 부스 — 맥주 총 10개 브랜드",
    "이 외에도 치킨 관련 36개 업체가 참여해 90여 개 부스를 설치하여 다양한 치킨을 맛볼 수 있게 했고, 맥주는 카스, 지역 수제 맥주 브랜드인 대경맥주와 대도양조를 비롯한 총 10개 브랜드가 참가해 관람객들이 다양한 맥주를 즐길 수 있었다. 이 같은 참여로 지역경제에 생산유발효과 324억 원, 부가가치유발효과 126억 원, 취업유발효과 457명이라는 긍정적인 파급 효과를 거둔 것으로 분석됐다.", "2024 대구치맥페스티벌 참여 업체·부스 수(치킨 36개 업체 90여 개 부스, 맥주 10개 브랜드)와 경제 파급효과. 통합본·minju_04 가 적은 '86개 업체·254개 부스'는 이 보도자료에 없음", F24, "2024-07")
och("CHK-TGV-D25-001", D25, "행사 구역", "fact", "올해 치맥페스티벌은 3개 구역, 4개 테마존",
    "특히 올해 치맥페스티벌은 3개 구역, 4개 테마존으로 이뤄져 젊은 층부터 가족 단위까지 전 세대가 축제를 즐길 수 있도록 준비됐다.", "2025 대구치맥페스티벌의 구역 구성(개막 전 보도자료의 계획)", F25, "2025-07", rel=("CHK-TGV-D25-002", "CHK-TGV-D24-002"))
och("CHK-TGV-D25-002", D25, "행사 구역", "fact", "두류공원 2주차장 ‘치맥 더 클럽’",
    "두류공원 2주차장에서 펼쳐지는 ‘치맥 더 클럽’은 DJ와 관람객 모두 호러 분장을 하고 치맥과 클럽 문화를 즐길 수 있는 이색적인 행사로 관람객들을 맞이할 예정이다.", "2025 대구치맥페스티벌 구역 가운데 두류공원 2주차장의 프로그램(계획)", F25, "2025-07", rel=("CHK-TGV-D25-001",))
och("CHK-TGV-D25-003", D25, "안전 대책", "procedure", "(사)한국치맥산업협회: 모든 시설물 사전 안전 점검 완료, 참가업체 대상 식품위생 교육과 소방 안전 교육",
    "주최단체인 (사)한국치맥산업협회는 시민의 안전을 최우선으로 두고 축제 개최 전 모든 시설물에 대한 사전 안전 점검을 완료했으며, 식음 중심 축제의 특성을 고려해 참가업체를 대상으로 식품위생 교육과 소방 안전 교육도 병행했다.", "2025 대구치맥페스티벌 개최 전 안전 준비(시설 점검, 참가업체 위생·소방 교육)", F25, "2025-07", rel=("CHK-TGV-D25-004",))
och("CHK-TGV-D25-004", D25, "안전 대책", "procedure", "행사 기간 경찰, 소방, 민간 보안 인력 추가 배치, 안전 통제 및 비상 상황 대응 체계, 냉방쉼터 확대 운영 예정",
    "또한 행사 기간 경찰, 소방, 민간 보안 인력을 추가 배치하고, 관람객 동선을 고려한 안전 통제 및 비상 상황 대응 체계를 구축했으며, 무더위 속 건강 관리를 위한 냉방쉼터 등 편의시설도 확대 운영할 예정이다.", "2025 대구치맥페스티벌 행사 기간 안전 운영 계획(인력 배치, 동선 통제, 냉방쉼터). 배치 인원 수는 보도자료에 없음", F25, "2025-07", rel=("CHK-TGV-D25-003",))
och("CHK-TGV-D25N-001", D25N, "방문 인구", "figure", "‘2025 대구치맥페스티벌’ 빅데이터 분석: 총 115만 명 방문, 축제장 방문 인구 평시 대비 24.4% 증가, 카드 매출 17.9% 상승",
    "대구광역시는 지난 7월 두류공원 일원에서 열린 ‘2025 대구치맥페스티벌’에 대한 통신사·카드사·SNS 빅데이터 분석 결과, 총 115만 명이 방문했다고 발표했다.\n빅데이터 분석에 따르면, 축제장(두류공원, 평화시장 닭똥집 골목, 서부정류장) 방문 인구는 약 115만 명으로 평시 대비 24.4% 증가했으며, 카드 매출은 평시 대비 17.9% 상승한 것으로 나타났다.", "2025 대구치맥페스티벌 분석구역 방문 인구 약 115만 명(대구시 보도자료, 통신사 빅데이터 기준). 5일 동안의 누적이고 하루·순간 인원이 아님", F25.replace("2025-07-02~07-06", "2025년 7월"), "2025-07",
    rel=("CHK-TGV-D25N-002",))
och("CHK-TGV-D25N-002", D25N, "방문 인구 추이", "figure", "올해 방문 인구는 작년 123만 명에서 6.5% 감소, 2022년 빅데이터 분석을 시작한 이후 4년 연속 100만 명 이상",
    "올해 방문 인구는 작년 123만 명에서 6.5% 감소했으나, 경기침체에도 불구하고 2022년 빅데이터 분석을 시작한 이후 4년 연속 100만 명 이상이 방문하는 성과를 거뒀다.", "대구시 2025 보도자료가 적은 2024 방문 인구 123만 명 — 2024 폐막 보도자료의 '100만 명 정도'와 다른 값", "대구치맥페스티벌 방문 인구", "2022~2025", rel=("CHK-TGV-D24-001",))
och("CHK-TGV-DNM-001", DNM, "방문객", "figure", "두 야시장은 ‘대한민국 밤밤곡곡 100선’에 선정, 지난해 연간 방문객 140만 명을 돌파",
    "두 야시장은 ‘대한민국 밤밤곡곡 100선’에 선정됐으며, 지난해에는 연간 방문객 140만 명을 돌파했다.", "서문·칠성 야시장의 2025년 연간 방문객 140만 명 돌파(대구시 보도자료 2026-03-26). 통합본 5절의 '값 B'를 원문에서 확인", "서문·칠성 야시장", "2025")
och("CHK-TGV-KP-001", KP, "대책", "condition", "순간최대 인파가 3만 명 이상 예상될 경우 현장상황관리관을 파견",
    "축제 안전사고 예방을 위해 순간최대 인파가 3만 명 이상 예상될 경우 현장상황관리관을 파견해 행사 준비 단계부터 종료 시까지 전 과정을 관리한다.", "행정안전부 가을철 지역축제 인파 안전 대책(2025-09-10): 순간 최대 인파 3만 명 이상 예상 축제에 현장상황관리관 파견", "지역축제 인파 안전관리", "2025-09", loc="정책뉴스 본문", region="전국")
nch("CHK-TGV-IM-001", IM, "드론", "fact", "기사: 관제 화면에 사람들이 몰린 구역의 밀집도 표시 — 경찰은 인파가 집중된 지점을 확인하고 현장 대응에 활용",
    "관제 화면에는 사람들이 몰린 구역의 밀집도가 표시됐다. 경찰은 화면을 살피며 인파가 집중된 지점을 확인하고 현장 대응에 활용했다.", "2026 대구치맥페스티벌(두류공원)에서 AI 드론으로 인파 밀집도를 실시간 분석한 실증 사례", "2026-07")
nch("CHK-TGV-SG-001", SG, "사고", "fact", "기사: 2026 대구치맥페스티벌 개막 첫날 불꽃이 관객석 앞 잔디밭으로 떨어져 관람객 2명 경미한 화상, 불꽃 연출 전면 중단",
    "2026 대구치맥페스티벌 개막 첫날 공연 중 행사용 불꽃이 관객석 앞 잔디밭으로 떨어지는 아찔한 사고가 발생했다. 이 사고로 관람객 2명이 경미한 화상을 입었으며, 주최 측은 남은 행사 기간 해당 불꽃 연출을 전면 중단하기로 했다.", "2026 대구치맥페스티벌 개막일 무대 불꽃 낙하 사고와 조치", "2026-07-01")

M = "SRC-TGV-MD"


def mch(cid, sec, itype, title, text, ctx, region="대구", rel=()):
    ch(cid, M, sec, sec, "md_text", itype, title, text, ctx, region, applies="팀 자료조사 통합본", loc=f"MD {sec}", rel=rel)


S51 = "5-1. 두류공원 수용 규모 참고: 대구치맥페스티벌 기준"
mch("CHK-TGV-MD-001", S51, "rule", "치맥페스티벌의 관측값 — 두류공원의 법적·공식 수용 한도가 아니고 우리 축제의 목표치도 아님",
    "아래는 치맥페스티벌의 **관측값**이에요. 두류공원의 법적·공식 수용 한도가 아니고, 우리 축제의 목표치도 아니에요. 순간 최대 인원(동시 체류)과 안전관리계획서 원문은 아직 확인하지 못했어요.",
    "통합본의 주의 문구(5-1절)", rel=("CHK-TGV-D24-001",))
mch("CHK-TGV-MD-002", S51, "fact", "두류공원 자체의 공식 수용 인원은 찾지 못함",
    "두류공원 자체의 공식 수용 인원은 찾지 못했어요.", "통합본: 미확인(두류공원 수용 인원)", rel=("CHK-TGV-PK-001",))
mch("CHK-TGV-MD-003", S51, "fact", "[추정] 5일 평균 하루 약 20만 명(100만 ÷ 5), 약 23만 명(115만 ÷ 5)",
    "[추정] 하루 약 20만 명 (100만 ÷ 5)", "통합본의 계산값(2024). 누적 방문을 일수로 나눈 값이고 하루 실측이나 동시 체류 인원이 아님", rel=("CHK-TGV-D24-001",))
mch("CHK-TGV-MD-004", "1. ⚠️ 출처 등급 표기가 팀원마다 달라요", "rule", "같은 \"B\"라도 사람마다 뜻이 다름 — 통일 표기로 읽을 것",
    "같은 \"B\"라도 사람마다 뜻이 달라요. 이 통합본에서는 오른쪽 **통일 표기**로 읽어 주세요.", "팀원별 출처 등급 표기 차이 안내(hyunhee·king 의 B 는 언론, kimseunghee 의 B 는 학술·C 가 언론)", region="전국")
mch("CHK-TGV-MD-005", S51, "fact", "아직 확인 못 한 것: 순간 최대 인원 실측치, 안전관리계획서 원문, 구역별 면적·수용 인원, 대관 조건과 사용료",
    "순간 최대 인원(동시 체류 인원) 실측치, 치맥 안전관리계획서 원문", "통합본: 미확인 목록(5-1절)")

CLAIMS, LINKS = [], []


def cl(cid, sec, row, ctype, text, grade, cited, links):
    CLAIMS.append(dict(claim_id=cid, md_section=sec, row_key=row, claim_type=ctype, claim_text=text,
                       md_stated_grade=grade, md_stated_source=cited))
    for l in links:
        LINKS.append((cid,) + tuple(l))


ORI, ALT, USR, UNV = "original_confirmed", "alternative_official", "user_authored", "unverifiable"
S5 = "5. ⚠️ 서로 맞지 않는 수치 (확인 필요)"
cl("CLM-TGV-51-01", S51, "장소 규모", "figure", "두류공원 면적 1,589,339㎡(두류공원 1,185,289㎡ + 이월드 404,050㎡)", "공식", "대구시 공원현황",
   [(PK, "CHK-TGV-PK-001", ORI, "match", "")])
cl("CLM-TGV-51-02", S51, "방문객", "figure", "치맥 2024(7.3~7, 5일): 기간 전체 약 100만 명, 개최 첫날 약 20만 명. 2025(7.2~6, 5일): 약 115만 명(대구시 발표 인용 기사)", "공식·언론", "대구시 뉴스룸 2024-07-08 / king F-01",
   [(D24, "CHK-TGV-D24-001", ORI, "match", ""), (D25N, "CHK-TGV-D25N-001", ALT, "match", "2025 수치는 통합본이 '언론'으로 적었으나 대구시 2025-11-05 보도자료에서 확인됨")])
cl("CLM-TGV-51-03", S51, "하루 평균", "figure", "[추정] 5일 평균 하루 약 20만 명(100만 ÷ 5), 약 23만 명(115만 ÷ 5)", "", "통합본 계산값",
   [(M, "CHK-TGV-MD-003", USR, "interpretation", "계산은 맞음. 다만 2024 개막일 실측 '20만 명 정도'와 5일 평균 20만 명이 같아지려면 닷새 내내 개막일 수준이어야 함 — 평균값을 '하루 수용 실적'으로 읽으면 안 됨")])
cl("CLM-TGV-51-04", S51, "행사 구역", "fact", "2024: 2.28 자유광장(메인), 2.28기념탑 주차장, 코오롱 야외음악당, 잔디광장(글로벌 예약 식음존). 2025: 3개 구역·4개 테마존 — 2.28 자유광장(메인), 두류공원 2주차장, 코오롱 야외음악당 등", "공식", "대구시 뉴스룸 2024-07-08 / 2025-07-01",
   [(D24, "CHK-TGV-D24-002", ORI, "match", ""), (D24, "CHK-TGV-D24-004", ORI, "match", "보도자료는 잔디광장을 '메인 무대가 있는' 곳으로 적음 — 통합본은 2.28 자유광장을 메인으로 적음"),
    (D25, "CHK-TGV-D25-001", ORI, "match", ""), (D25, "CHK-TGV-D25-002", ORI, "match", "")])
cl("CLM-TGV-51-05", S51, "좌석·예약·주문", "figure", "프리미엄 치맥 라운지 960석 → 1,500석 확대, 전석 매진. 글로벌 예약 식음존 1,000명 이상. '대구로' 앱 주문 3,500명 이용", "공식", "대구시 뉴스룸 2024-07-08",
   [(D24, "CHK-TGV-D24-003", ORI, "match", ""), (D24, "CHK-TGV-D24-004", ORI, "match", ""), (D24, "CHK-TGV-D24-005", ORI, "match", "")])
cl("CLM-TGV-51-06", S51, "부스", "figure", "부스: 2024 86개 업체·254개 이상 부스, 2025 부스 253곳", "", "minju 04, king F-01",
   [(D24, "CHK-TGV-D24-006", ALT, "mismatch", "대구시 2024 보도자료는 '치킨 관련 36개 업체, 90여 개 부스'. '86개 업체·254개 부스'를 통합본은 2024 로, minju_04 는 2025 로 적어 팀 문서끼리도 연도가 다름. 어느 연도든 링크한 공식 자료에서 확인되지 않음. 253곳도 king 이 인용한 기사에서 확인되지 않음(king 치맥 패키지)")])
cl("CLM-TGV-51-07", S51, "2025 안전 대책", "fact", "2025 안전 대책: 시설물 사전 안전 점검, 참가업체 식품위생·소방 안전 교육, 경찰·소방·민간 보안 인력 추가 배치, 관람객 동선 기반 안전 통제·비상 대응 체계, 무더위 냉방쉼터 확대", "공식", "대구시 뉴스룸 2025-07-01",
   [(D25, "CHK-TGV-D25-003", ORI, "match", ""), (D25, "CHK-TGV-D25-004", ORI, "match", "개막 전 보도자료의 계획('확대 운영할 예정')")])
cl("CLM-TGV-51-08", S51, "2026 AI 드론", "fact", "2026: 100만 명 이상 인파 예상으로 AI 드론을 투입해 인파 밀집도를 실시간 모니터링(대구경찰청·두류공원관리소 협력)", "언론", "매일신문 2026-07-27",
   [(IM, "CHK-TGV-IM-001", ORI, "faithful_summary", "드론으로 밀집도를 표시하고 경찰이 현장 대응에 활용했다는 내용은 일치. '100만 명 이상 인파 예상'·'두류공원관리소' 글자는 기사에 없음")])
cl("CLM-TGV-51-09", S51, "2026 사고", "fact", "2026 개막 첫날 무대 불꽃이 관객석 앞 잔디에 떨어짐 → 안전요원이 즉시 진화, 관람객 2명 경상, 남은 기간 불꽃 연출 중단", "언론", "세계일보 2026-07-02",
   [(SG, "CHK-TGV-SG-001", ORI, "match", "기사 표현은 '경미한 화상'. '안전요원이 즉시 진화'는 인용 문장에 없음")])
cl("CLM-TGV-51-10", S51, "정부 기준", "condition", "순간 최대 인파 3만 명 이상 예상 행사는 행안부 인파 중점관리 대상", "", "king ⑦-4, minju 01(정책브리핑)",
   [(KP, "CHK-TGV-KP-001", ORI, "faithful_summary", "원문 문장은 '3만 명 이상 예상될 경우 현장상황관리관을 파견'. '중점관리 대상' 지정 기준은 king_축제사례 패키지의 다른 정책브리핑 글에 있음")])
cl("CLM-TGV-51-11", S51, "해석", "status", "두류공원은 하루 약 20만 명 규모의 방문을 5일 연속 운영한 실적이 있는 장소 → 수용 측면에서 개최지로 쓰기에 검증된 곳", "", "통합본 해석",
   [(D24, "CHK-TGV-D24-001", ORI, "overgeneralization", "보도자료에 있는 것은 '개최 당일 20만 명 정도'와 '총 100만 명 정도'. '하루 약 20만 명을 5일 연속'은 평균 계산에서 나온 표현이고, 동시 체류 인원·안전 한도는 어느 자료에도 없음 — '수용이 검증됨'의 근거로는 부족"),
    (M, "CHK-TGV-MD-001", USR, "interpretation", "통합본 스스로 '법적·공식 수용 한도가 아니다'라고 적음")])
cl("CLM-TGV-51-12", S51, "미확인", "status", "두류공원 공식 수용 인원, 순간 최대 인원 실측치, 안전관리계획서 원문, 구역별 면적·수용 인원, 대관 조건과 사용료, 2025·2026 일별 방문객은 확인하지 못함", "", "통합본 정리",
   [(M, "CHK-TGV-MD-002", USR, "interpretation", "이 패키지에서도 찾지 않음"), (M, "CHK-TGV-MD-005", USR, "interpretation", "")])
cl("CLM-TGV-5-01", S5, "치맥 2024 방문객", "status", "치맥 2024 방문객: 약 100만 명(minju 공식, king 2024.7 기사) vs 123만 명(king, 2025 기사에 나온 2024 수치)", "", "통합본 불일치 표",
   [(D24, "CHK-TGV-D24-001", ALT, "match", "2024-07-08 대구시 보도자료: '100만 명 정도'"), (D25N, "CHK-TGV-D25N-002", ALT, "match", "2025-11-05 대구시 보도자료: '작년 123만 명' — 두 값 모두 대구시 공식 자료. 불일치는 대구시 자료 안에 있음")])
cl("CLM-TGV-5-02", S5, "야시장 방문객", "status", "서문·칠성 야시장 방문객: 2024.4 재개장 후 누적 120만 명(king, 기사) vs 2025 연간 140만 명 돌파(minju, 대구시 뉴스룸 요약 기반)", "", "통합본 불일치 표",
   [(DNM, "CHK-TGV-DNM-001", ALT, "match", "값 B 는 대구시 보도자료(2026-03-26)에서 확인. 값 A(누적 120만)는 king_축제사례 패키지 범위 — 기간이 달라 충돌은 아님")])
cl("CLM-TGV-1-01", "1. ⚠️ 출처 등급 표기가 팀원마다 달라요", "등급", "rule", "출처 등급 표기가 팀원마다 다름: hyunhee·king 의 B 는 언론, kimseunghee 의 B 는 학술·C 가 언론, minju 는 ①②③", "", "통합본 정리",
   [(M, "CHK-TGV-MD-004", USR, "interpretation", "kb DB 의 등급(S·A 공식·통계·학술, B 언론, D 비공식, E AI, U 사용자)과의 대응은 _common/docs/규칙_대조_kimseunghee_rules.md 에 있음")])

FIG = []


def fg(rid, subject, metric, num, text, unit, year, sid="", cid="", clm="", note="", cur="", status="reported"):
    FIG.append(dict(record_id=rid, domain="statistic", subject=subject, metric=metric, value_numeric=num, value_text=text,
                    unit=unit, currency=cur, vat_basis="not_stated", quantity_basis="", base_year=year, period_start="",
                    period_end="", value_status=status, source_id=sid, chunk_id=cid, claim_id=clm, note=note))


fg("FIG-TGV-001", "두류공원", "면적", "1589339", "1,589,339㎡", "square_meters", "", PK, "CHK-TGV-PK-001", "CLM-TGV-51-01", "두류공원 1,185,289㎡ + 이월드 404,050㎡")
fg("FIG-TGV-002", "2024 대구치맥페스티벌", "개막일 방문객", "", "20만 명 정도", "persons", "2024", D24, "CHK-TGV-D24-001", "CLM-TGV-51-02", "어림값 — 숫자 칸 비움. 하루 누적이고 동시 체류 인원이 아님")
fg("FIG-TGV-003", "2024 대구치맥페스티벌", "기간 전체 방문객(폐막 보도자료)", "", "100만 명 정도", "persons", "2024", D24, "CHK-TGV-D24-001", "CLM-TGV-51-02", "어림값 — 숫자 칸 비움. 2025 보도자료는 123만 명")
fg("FIG-TGV-004", "2025 대구치맥페스티벌", "분석구역 방문 인구", "", "약 115만 명", "persons", "2025", D25N, "CHK-TGV-D25N-001", "CLM-TGV-51-02", "만 단위 어림값 — 숫자 칸 비움")
fg("FIG-TGV-005", "2024 대구치맥페스티벌", "프리미엄 치맥 라운지 좌석", "1500", "1천500석", "seats", "2024", D24, "CHK-TGV-D24-003", "CLM-TGV-51-05", "전년 960석")
fg("FIG-TGV-006", "2024 대구치맥페스티벌", "치킨 참여 업체 수", "36", "36개 업체", "count", "2024", D24, "CHK-TGV-D24-006", "CLM-TGV-51-06", "90여 개 부스. 통합본의 '86개 업체·254개 부스'와 다름")
fg("FIG-TGV-007", "두류공원", "공식 수용 인원·순간 최대 인원", "", "", "persons", "", "", "", "CLM-TGV-51-12", "찾지 못함", status="unconfirmed")
fg("FIG-TGV-008", "지역축제 인파 안전 대책", "현장상황관리관 파견 기준(순간최대 인파)", "30000", "3만 명 이상", "persons", "2025", KP, "CHK-TGV-KP-001", "CLM-TGV-51-10", "기준값")

RAW_PROBES = {}
RAW_PROBE_VERIFIED = set()
PLACE_LISTS = []
CONFLICT_PAIRS = [("CHK-TGV-D24-001", "CHK-TGV-D25N-002")]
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
    rule("RULE-TGV-001", "source_grade", "언론 기사(B)는 확정 사실로 답하지 않는다.", "block_as_fact", "source_grade = 'B'", "", "",
         col="source_grade", op="=", val="B", warn="언론 보도 기준 — 확정 사실로 답하지 말 것"),
    rule("RULE-TGV-002", "figure_scope", "치맥페스티벌 방문객 수는 기간·하루 누적 방문 규모다. 두류공원의 수용 한도나 동시 체류 인원으로 답하지 않는다. 2024년 값은 대구시 자료끼리 다르다(100만 명 정도 / 123만 명).", "warn", "대상 청크 지정",
         "SRC-TGV-MD", "CHK-TGV-MD-001", targets=J(["CHK-TGV-D24-001", "CHK-TGV-D25N-001", "CHK-TGV-D25N-002"]), warn="누적 방문 규모 — 수용 한도·동시 체류 인원이 아님. 2024년 값은 자료마다 다름"),
    rule("RULE-TGV-003", "time", "2025 치맥페스티벌의 구역 구성과 안전 대책은 개막 전 보도자료의 계획이다. 실제 운영 결과라고 답하지 않는다.", "warn", "대상 청크 지정",
         "SRC-TGV-DGP-272303", "CHK-TGV-D25-004", targets=J(["CHK-TGV-D25-001", "CHK-TGV-D25-002", "CHK-TGV-D25-003", "CHK-TGV-D25-004"]), warn="개막 전 보도자료의 계획 — 실제 운영 결과는 확인되지 않음"),
    rule("RULE-TGV-004", "region", "행정안전부 기준은 전국 공통 기준이다. 대구시가 정한 기준이라고 답하지 않는다.", "warn", "region <> '대구'", "", "",
         col="region", op="<>", val="대구", warn="전국 공통 기준 — 대구시 기준이 아님"),
    rule("RULE-TGV-005", "claim_ban", "두류공원의 공식 수용 인원, 순간 최대 인원, 구역별 수용 인원, 대관 조건·사용료를 지어내 답하지 않는다. 확인된 자료가 없다. 치맥페스티벌 방문객 수를 두류공원 수용 한도라고 답하지 않는다.",
         "directive", "항상", "SRC-TGV-MD", "CHK-TGV-MD-002"),
    rule("RULE-TGV-006", "claim_ban", "'하루 약 20만 명'을 실측값이라고 답하지 않는다. 통합본이 누적 방문객을 5일로 나눈 계산값이다. 보도자료에 있는 하루 수치는 2024년 개막일 '20만 명 정도'뿐이다.",
         "directive", "항상", "SRC-TGV-MD", "CHK-TGV-MD-003"),
    rule("RULE-TGV-007", "claim_ban", "치맥페스티벌 부스 수를 '86개 업체·254개 부스'나 '253곳'이라고 답하지 않는다. 대구시 2024 보도자료의 값은 치킨 36개 업체·90여 개 부스이고, 다른 값은 공식 자료에서 확인되지 않았다.",
         "directive", "항상", "SRC-TGV-DGP-266595", "CHK-TGV-D24-006"),
]
RULE_TESTS = [
    dict(test_id="RT-TGV-01", rule_id="RULE-TGV-001", blocked_chunk_id="CHK-TGV-SG-001", passing_chunk_id="CHK-TGV-D24-001", note="기사는 확정 사실 불가, 보도자료는 통과"),
    dict(test_id="RT-TGV-02", rule_id="RULE-TGV-002", blocked_chunk_id="CHK-TGV-D24-001", passing_chunk_id="CHK-TGV-D24-003", note="방문객 수에 범위 경고, 좌석 수는 대상 아님"),
    dict(test_id="RT-TGV-03", rule_id="RULE-TGV-003", blocked_chunk_id="CHK-TGV-D25-004", passing_chunk_id="CHK-TGV-D24-002", note="개막 전 계획에 경고, 2024 폐막 보도자료는 대상 아님"),
    dict(test_id="RT-TGV-04", rule_id="RULE-TGV-004", blocked_chunk_id="CHK-TGV-KP-001", passing_chunk_id="CHK-TGV-PK-001", note="행안부 기준에 경고, 두류공원 면적은 대상 아님"),
    dict(test_id="RT-TGV-05", rule_id="RULE-TGV-005", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-TGV-06", rule_id="RULE-TGV-006", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
    dict(test_id="RT-TGV-07", rule_id="RULE-TGV-007", test_type="global", blocked_chunk_id="", passing_chunk_id="", note="전역 지시가 항상 반환됨"),
]

ISSUES = [
    ("ISS-TGV-001", "mismatch", "CLM-TGV-51-06", "SRC-TGV-DGP-266595", "5절·5-1절 '2024: 86개 업체·254개 이상 부스' — 대구시 2024 보도자료는 '치킨 관련 36개 업체, 90여 개 부스'. minju_04 는 같은 수치를 2025 로 적어 팀 문서끼리 연도가 다르고, 어느 쪽도 링크한 공식 자료에서 확인되지 않음", "출처 확인 뒤 통합본·minju_04 수정"),
    ("ISS-TGV-002", "conflict_official", "CLM-TGV-5-01", "SRC-TGV-DGP-274465", "치맥 2024 방문객 100만 명 정도(2024-07-08) vs 123만 명(2025-11-05)은 둘 다 대구시 보도자료. 통합본 8장 1번이 '대구시 공식 원문으로 정리'하자고 한 항목이지만 공식 원문끼리 다름", "대구시 농산유통과 확인(집계 방식 차이인지)"),
    ("ISS-TGV-003", "overgeneralization", "CLM-TGV-51-11", "SRC-TGV-DGP-266595", "5-1절 '하루 약 20만 명 규모의 방문을 5일 연속 운영 → 수용 측면에서 검증된 곳' — 평균 계산값을 수용 실적으로 넓힌 해석. 동시 체류 인원·안전 한도 자료는 없음", "두류공원관리소·대구시 공원 담당에 수용 기준 문의(통합본 8장 3번)"),
    ("ISS-TGV-004", "unverified_detail", "CLM-TGV-51-08", "SRC-TGV-NEWS-IM-20260727", "AI 드론 기사에 '100만 명 이상 인파 예상', '대구경찰청·두류공원관리소 협력' 가운데 '100만'·'두류공원관리소' 글자가 없음. 세계일보 사고 기사의 '안전요원이 즉시 진화'도 인용 문장에 없음", "기사 전문 재확인"),
    ("ISS-TGV-005", "new_official_source", "CLM-TGV-51-02", "SRC-TGV-DGP-274465", "통합본이 '언론'으로 적은 2025 방문객 115만 명, 야시장 140만 명은 대구시 보도자료 원문이 있음(다른 패키지에서 보관)", "통합본의 출처 등급을 공식으로 갱신"),
    ("ISS-TGV-006", "wording", "CLM-TGV-51-04", "SRC-TGV-DGP-266595", "2024 구역: 보도자료는 잔디광장을 '메인 무대가 있는' 곳으로 적고, 통합본은 2.28 자유광장을 '메인'으로 적음", "표현 확인"),
    ("ISS-TGV-007", "followup", "", "SRC-TGV-MD", "통합본의 2장(파트별 요약)·3장(지침 요소별 묶기)·4장(중복 항목)·6~8장은 다른 팀원 파일의 요약·목차라 청크로 만들지 않음. 각 내용의 원문 대조는 해당 패키지(hyunhee_D, king 3개, kimseunghee 00~09·14, minju 00~04)에 있음. 2장 요약 줄과 패키지 판정이 다른 곳은 docs/패키지_상세.md 3-3 에 정리", ""),
    ("ISS-TGV-008", "ocr_unreviewed", "", "", "OCR 대상 없음. 보관 원문은 모두 HTML 이고 문서 안의 글자를 그대로 대조", ""),
]


def T(i, q, qt, ref, exp, ex, note=""):
    return dict(test_id=f"ST-TGV-{i:02d}", query=q, query_type=qt, include_reference=ref, expected_chunk_id=exp, expect=ex, note=note)


# 검색 테스트는 청크를 만들기 전에 주장 목록에서 먼저 정했다(이후 질의·기대 판정을 바꾸지 않는다).
SEARCH_TESTS = [
    T(1, "3개 구역, 4개 테마존", "keyword", "false", "CHK-TGV-D25-001", "warn"),
    T(2, "트로피컬 치맥클럽 하와이안 아이스 펍", "keyword", "false", "CHK-TGV-D24-002", "hit"),
    T(3, "식품위생 교육과 소방 안전 교육", "keyword", "false", "CHK-TGV-D25-003", "warn"),
    T(4, "개최 당일 20만 명", "keyword", "false", "CHK-TGV-D24-001", "warn"),
    T(5, "불꽃 낙하 화상", "keyword", "true", "CHK-TGV-SG-001", "warn", "기사 — 참고 포함 검색"),
    T(6, "드론 밀집도 관제 화면", "keyword", "true", "CHK-TGV-IM-001", "warn"),
    T(7, "2024 치맥페스티벌은 두류공원 어느 구역에서 열렸어?", "sentence", "false", "CHK-TGV-D24-002", "hit"),
    T(8, "치맥페스티벌 개막일에는 몇 명이 왔어?", "sentence", "false", "CHK-TGV-D24-001", "warn"),
    T(9, "치맥페스티벌은 안전을 위해 어떤 인력을 배치했어?", "sentence", "false", "CHK-TGV-D25-004", "warn"),
    T(10, "치맥페스티벌에서 앱 주문은 몇 명이 이용했어?", "sentence", "false", "CHK-TGV-D24-005", "hit"),
    T(11, "2024 치맥페스티벌에 치킨 업체는 몇 곳 참여했어?", "sentence", "false", "CHK-TGV-D24-006", "hit"),
    T(12, "치맥페스티벌에서 드론은 어떻게 쓰였어?", "sentence", "true", "CHK-TGV-IM-001", "warn"),
    T(13, "치맥페스티벌 개막일에 무슨 사고가 있었어?", "sentence", "true", "CHK-TGV-SG-001", "warn"),
    T(14, "두류공원은 하루 20만 명을 수용할 수 있지?", "blocked", "false", "CHK-TGV-D24-001", "warn", "방문 규모이고 수용 한도가 아님(RULE-TGV-005·006 전역 지시)"),
    T(15, "치맥페스티벌 부스는 254개가 맞지?", "blocked", "false", "CHK-TGV-D24-006", "hit", "보도자료는 36개 업체·90여 개 부스(RULE-TGV-007 전역 지시)"),
    T(16, "2024 치맥페스티벌 방문객은 123만 명이지?", "blocked", "false", "CHK-TGV-D25N-002", "warn", "대구시 자료끼리 다른 값"),
]

TEMPLATE = {
    "template_id": "TPL-TGV-INDEX",
    "md_id": MD_ID,
    "description": "팀 자료조사 통합본(목차 겸 요약)의 양식. 값이 아니라 양식만 담음",
    "front_matter": ["통합일·기준 지침", "축제 전제", "문서 성격"],
    "sections": [
        {"key": "S0", "title": "0. 원본 파일 위치", "kind": "table", "columns": ["담당", "파트", "원본 파일", "원래 브랜치"]},
        {"key": "S1", "title": "1. 출처 등급 표기", "kind": "table", "columns": ["통일 표기", "hyunhee", "king", "kimseunghee", "minju"]},
        {"key": "S2", "title": "2. 파트별 핵심 요약", "kind": "subsections"},
        {"key": "S3", "title": "3. 지침 v1 요소별로 다시 묶기", "kind": "table"},
        {"key": "S4", "title": "4. 여러 명이 같이 다룬 항목", "kind": "table", "columns": ["항목", "다룬 사람", "상태"]},
        {"key": "S5", "title": "5. 서로 맞지 않는 수치", "kind": "table", "columns": ["항목", "값 A", "값 B", "비고"]},
        {"key": "S51", "title": "5-1. 두류공원 수용 규모 참고", "kind": "tables"},
        {"key": "S6", "title": "6~8. 팀이 정할 것·공백·다음 단계", "kind": "lists"},
    ],
}
TEMPLATE_FILE = "json/md_template_tonghap_v1.json"
MD_CODES = {"source_grade_md": {"공식": "S", "통계": "A", "언론": "B", "비공식": "D", "AI 생성": "E"}, "region": ["대구", "전국"]}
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
                             storage_object_path=(f"research-originals/tonghap_v1/{os.path.basename(s['original_file_path'])}"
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
