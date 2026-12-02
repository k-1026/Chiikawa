# -*- coding: utf-8 -*-
"""대사투 더미 데이터 생성기 — 전부 [가정] 더미 (시험판·시연용, 실제 값 아님)
실행: python -I 더미생성.py  → 같은 폴더에 dummy_visitor_seed.sql(방문객용), dummy_planning_seed.sql(기획용) 생성
값을 바꾸려면 아래 "가정값" 구역만 고치고 다시 실행한다. (난수 시드 고정 → 같은 결과)
"""
import math, random, os

random.seed(2027)

# ============================ 가정값 ============================
VISITORS = 60000                              # 예측모델 기본안(3일 연인원)
DAY_MULT = {"금": 0.8, "토": 1.2, "일": 1.0}    # [가정] 평균 1
DATES = {"금": "2026-08-21", "토": "2026-08-22", "일": "2026-08-23"}   # 시연 설정: 2026 = 제1회 (2027 = 제2회)
CLOSE = {"금": 22, "토": 22, "일": 20}           # P04: 12:00 개장
SPEND_PER_VISITOR = 2903                     # 떡볶이 2026 참가업체 매출 9억/31만 명
WEIGHT_10MI = 1.34                           # 10미:7구 가격 비율(가정값 메뉴 평균)
FLEA_DAY_SALES = (150000, 250000)            # 플리마켓 판매 부스 하루(원), 여주 2025 사례 기반
FLEA_EXP_DAY_SALES = (80000, 150000)         # 체험 부스 하루 참가비 수입 [가정]
PEAK_RATIO = 0.4                             # 순간 최대 / 일 방문객 (예측모델)
VISITOR_PER_STAFF = 340                      # 일평균 방문객 / 유급 인력 (예측모델)
SAFETY_SHARE = 1 / 3                         # 진행:안전 = 2:1 (예측모델 단가 근거)
BAND = [  # (이름, 시작, 끝, 금·토 비중, 일 비중)
    ("점심", 12, 14, 0.25, 0.30), ("일반", 14, 17, 0.15, 0.20),
    ("저녁", 17, 20, 0.45, 0.50), ("야간", 20, 22, 0.15, 0.00)]
# 시각별 축제장 안 인원 (순간 최대 대비 비율) [가정]
CROWD_SHAPE = {
    "금": {12: .30, 13: .40, 14: .35, 15: .35, 16: .45, 17: .70, 18: .90, 19: 1.0, 20: .85, 21: .55},
    "토": {12: .40, 13: .50, 14: .45, 15: .45, 16: .55, 17: .80, 18: .95, 19: 1.0, 20: .85, 21: .60},
    "일": {12: .45, 13: .55, 14: .50, 15: .55, 16: .85, 17: 1.0, 18: .75, 19: .50}}  # 일 16~17 토론 결승

# 10미: (코드, 메뉴, 가격, 처리분, 이유, 인기배수, 부스수)  부스수 합 28 (B02 25~30)
MI10 = [
    ("t1", "따로국밥", 9000, 1.5, "미리 끓여 두고 담기", 0.5, 3),
    ("t2", "찜갈비", 18000, 2.5, "미리 쪄 두고 데움", 2.0, 3),
    ("t3", "막창", 12000, 4.0, "주문 뒤 굽기", 1.5, 3),
    ("t4", "무침회", 13000, 2.0, "주문 뒤 무치기", 0.5, 2),
    ("t5", "납작만두", 6000, 3.5, "주문 뒤 굽기", 1.5, 3),
    ("t6", "누른국수", 7000, 3.5, "주문 뒤 면 삶기", 1.0, 3),
    ("t7", "야끼우동", 8000, 3.5, "주문 뒤 볶기", 1.0, 2),
    ("t8", "뭉티기", 15000, 2.5, "주문 뒤 썰기", 1.5, 3),
    ("t9", "복어불고기", 16000, 3.6, "주문 뒤 볶기", 2.0, 3),
    ("t10", "논메기매운탕", 20000, 3.0, "미리 끓여 두고 데움", 0.5, 3)]
# 7구: main 세부지침안/B파트/참고자료/맛집리스트_V1.md 2장 후보 50곳 중 48곳 (중구 국일생갈비·수성구 다래식당은 부스 메뉴에 안 맞아 뺌, 대기시간_가정표.md)의 실제 대표 메뉴 (업소명은 가명 처리)
# (메뉴, 가격[가정 1~1.5만 원대 축제용 1인분], 처리분[가정], 이유, 인기배수[가정])
GU = {
    "중구": [("순두부찌개", 10000, 2.0, "미리 끓여 담기", 0.5),
             ("갈비탕", 12000, 2.0, "미리 끓여 담기", 1.0), ("한우 갈비살", 15000, 3.5, "주문 뒤 굽기", 1.0),
             ("회·물회", 15000, 3.0, "주문 뒤 썰어 담기", 1.0), ("집밥 한식", 10000, 1.5, "미리 차려 담기", 1.0),
             ("쌀떡볶이", 10000, 1.5, "미리 조리해 담기", 1.5)],
    "동구": [("곤드레밥", 11000, 2.0, "미리 지어 담기", 1.0), ("고기", 15000, 3.5, "주문 뒤 굽기", 1.0),
             ("민물장어", 15000, 4.0, "주문 뒤 굽기", 1.0), ("어탕", 11000, 2.0, "미리 끓여 담기", 1.0),
             ("만두", 10000, 2.0, "미리 쪄 두고 담기", 1.0), ("옹심이", 11000, 3.0, "주문 뒤 끓이기", 1.0),
             ("바비큐", 15000, 2.5, "미리 훈연, 썰어 담기", 1.5)],
    "서구": [("낙지 요리", 14000, 4.0, "주문 뒤 볶기", 1.0), ("코다리찜·아구찜", 15000, 2.5, "미리 쪄 두고 데움", 1.0),
             ("가오리 요리·꽃게장", 14000, 2.0, "미리 만들어 담기", 1.0), ("순두부", 10000, 2.0, "미리 끓여 담기", 1.0),
             ("오리구이·오리매운탕", 15000, 3.5, "주문 뒤 굽기", 1.0), ("오리백숙", 15000, 2.0, "미리 끓여 담기", 1.0),
             ("흑태찜·아구찜", 15000, 2.5, "미리 쪄 두고 데움", 1.0)],
    "남구": [("냉면", 11000, 2.0, "육수·면 미리 준비, 담기", 2.0), ("냉면", 11000, 2.0, "육수·면 미리 준비, 담기", 1.0),
             ("매운탕", 13000, 2.0, "미리 끓여 담기", 1.0), ("보리밥", 10000, 1.5, "미리 지어 담기", 1.0),
             ("갈비", 15000, 3.5, "주문 뒤 굽기", 1.0), ("복국", 13000, 2.0, "미리 끓여 담기", 1.0),
             ("초밥", 14000, 3.0, "주문 뒤 쥐기", 1.0)],
    "북구": [("족발", 14000, 1.5, "미리 삶아 썰어 담기", 1.0), ("석쇠 돼지불고기", 12000, 3.0, "미리 굽고 데우기", 2.0),
             ("연탄석쇠 돼지불고기", 12000, 3.0, "미리 굽고 데우기", 1.0), ("중식(짜장·짬뽕)", 10000, 3.0, "주문 뒤 면 넣고 조리", 1.0),
             ("중식(탕수육)", 14000, 3.0, "주문 뒤 튀기기", 1.0), ("다슬기 토장탕", 11000, 2.0, "미리 끓여 담기", 1.0),
             ("숯불갈비", 15000, 3.5, "주문 뒤 굽기", 1.0)],
    "수성구": [("만두", 10000, 2.0, "미리 쪄 두고 담기", 1.0), ("불낙", 14000, 4.0, "주문 뒤 볶기", 1.5),
              ("붕어 어탕", 11000, 2.0, "미리 끓여 담기", 1.0),
              ("스페인 요리(빠에야)", 15000, 3.0, "미리 만들어 데움", 1.0), ("산채돌솥비빔밥", 12000, 3.0, "주문 뒤 돌솥 데우기", 1.0),
              ("짬뽕", 11000, 3.0, "육수 미리, 주문 뒤 면 넣기", 1.0)],
    "달서구": [("삼계탕", 15000, 2.0, "미리 끓여 담기", 1.0), ("숙성 한우", 15000, 3.5, "주문 뒤 굽기", 1.0),
              ("문어짬뽕", 13000, 3.5, "육수 미리, 주문 뒤 면 넣기", 2.0), ("풍천민물장어", 15000, 4.0, "주문 뒤 굽기", 1.0),
              ("청국장·순두부", 10000, 2.0, "미리 끓여 담기", 1.0), ("수타면 중식", 10000, 3.0, "주문 뒤 면 삶기", 1.0),
              ("김치찜", 12000, 2.5, "미리 쪄 두고 데움", 1.0), ("베트남 쌀국수", 11000, 2.5, "육수 미리, 면 말기", 1.0)]}
SOURCE_7GU = "B파트 맛집 조사 후보를 가명으로 바꿈, 메뉴는 실제 대표 메뉴, 가격·처리시간·매출은 가정"
NOTICE_QUEUE = 8      # 대기 8팀 이상이면 안내 문구 표시 [가정]
BALK_RATIO = 0.3      # 안내 문구 뒤 새 손님 중 주문 안 하고 떠나거나 다른 부스로 가는 비율 [가정]
HEAVY_QUEUE = 12      # 대기 12팀(약 30~45분) 이상이면 손님 대부분이 포기 [가정]
HEAVY_BALK = 0.7      # 그때 떠나는 비율 [가정]
FRANCHISE = [("치킨", 16000, 4.0), ("커피", 4500, 1.5), ("피자", 15000, 3.0), ("버거", 8000, 2.5), ("아이스크림", 4000, 1.0),
             ("떡볶이", 5000, 1.5), ("핫도그", 4000, 2.0), ("음료", 3500, 1.0), ("빙수", 9000, 3.0), ("꼬치", 5000, 2.5)]
# 플리마켓 55부스 (C01 50~60, 판매:체험 한쪽 70% 이하)
FLEA = [("핸드메이드", "판매", 14, ["도자기 소품", "가죽 공예", "뜨개 소품", "향초·디퓨저", "목공 소품", "비즈 액세서리", "천연 비누"]),
        ("로컬 굿즈·디자인", "판매", 12, ["대구 일러스트 엽서", "사투리 스티커", "로컬 티셔츠", "에코백", "배지·키링", "포스터"]),
        ("대구 특산 가공품", "판매", 12, ["사과 가공품", "한방차 세트", "약령시 한방 간식", "참외 잼", "포장 떡", "수제 청"]),
        ("체험", "체험", 17, ["캘리그라피", "가죽 키링 만들기", "향수 만들기", "도자기 페인팅", "사투리 도장 만들기", "비즈 팔찌 만들기"])]

# ============================ 공용 함수 ============================
OUT = []
def q(v):
    if v is None: return "null"
    if isinstance(v, (int, float)): return str(round(v, 2)) if isinstance(v, float) else str(v)
    return "'" + str(v).replace("'", "''") + "'"
def ins(table, cols, rows):
    if not rows: return
    OUT.append(f"insert into public.{table} ({', '.join(cols)}) values")
    OUT.append(",\n".join("  (" + ", ".join(q(x) for x in r) + ")" for r in rows) + ";\n")
def poisson(lam):
    if lam <= 0: return 0
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        k += 1; p *= random.random()
        if p <= L: return k - 1
def daily(day): return VISITORS * DAY_MULT[day] / 3

# ============================ 1. 부스 ============================
booths = []  # dict
for code, menu, price, svc, why, pop, n in MI10:
    for i in range(1, n + 1):
        booths.append(dict(id=f"{code}-{i}", zone="10미", group=menu, name=f"{menu} {i}호 부스", menu=menu,
                           price=price, svc=svc, why=why, pop=pop))
for b in booths: b["src"] = "가정값최종.md 10미 메뉴·가격(가정)"
gi = 0
for gu, menus in GU.items():
    for i, (menu, price, svc, why, pop) in enumerate(menus, 1):
        gi += 1
        booths.append(dict(id=f"g{gi:02d}", zone="7구", group=gu, name=f"{gu} 맛집{chr(64+i)}(가명)", menu=menu,
                           price=price, svc=svc, why=why, pop=pop, src=SOURCE_7GU))
for i, (m, p, s) in enumerate(FRANCHISE, 1):
    gi += 1
    booths.append(dict(id=f"g{gi:02d}", zone="7구", group="프랜차이즈 후원사", name=f"후원사{i}(가명)", menu=m,
                       price=p, svc=s, why="프랜차이즈 표준 조리", pop=1.0, src="B05 2-6 프랜차이즈 후원사 목표 10곳, 메뉴·가격 가정"))
# 추가 7부스(뺀 2곳 몫 포함): 인기 업소가 요청 부스 수 2로 한 칸 더 씀 (B04 요청 부스 수 제도)
popular = [b for b in booths if b["zone"] == "7구" and (b["pop"] > 1 or b["menu"] == "옹심이")][:7]  # 중구·수성구 1곳씩 빠진 2부스 포함
for i, b0 in enumerate(popular, 1):
    gi += 1
    booths.append(dict(b0, id=f"g{gi:02d}", name=b0["name"].replace("(가명)", " 2호(가명)")))
fi = 0
for cat, kind, n, items in FLEA:
    for i in range(n):
        fi += 1
        booths.append(dict(id=f"p{fi:02d}", zone="플리마켓", group=cat, name=f"{cat} 셀러{i+1}",
                           menu=items[i % len(items)], price=None, svc=None, why=kind, pop=1.0,
                           src="C02 허용 품목 4종, 품목명 가정"))
for z in ("10미", "7구"):
    zb = [b for b in booths if b["zone"] == z]
    norm = sum(b["pop"] for b in zb) / len(zb)
    for b in zb: b["rel"] = b["pop"] / norm

# ============================ 2. 매출 ============================
food = [b for b in booths if b["zone"] != "플리마켓"]
food_total = VISITORS * SPEND_PER_VISITOR
wsum = sum((WEIGHT_10MI if b["zone"] == "10미" else 1.0) * b["rel"] for b in food)
sales_rows, daily_orders = [], {}
for b in booths:
    for day in DAY_MULT:
        if b["zone"] == "플리마켓":
            lo, hi = FLEA_DAY_SALES if b["why"] == "판매" else FLEA_EXP_DAY_SALES
            amt = int(round(random.uniform(lo, hi) * DAY_MULT[day], -3)); orders = None
        else:
            w = (WEIGHT_10MI if b["zone"] == "10미" else 1.0) * b["rel"]
            amt = int(round(food_total * w / wsum * DAY_MULT[day] / 3 * random.uniform(0.9, 1.1), -3))
            orders = round(amt / b["price"]); daily_orders[(b["id"], day)] = orders
        fee = round(amt * 0.053) if b["zone"] == "플리마켓" else None
        sales_rows.append((b["id"], day, DATES[day], amt, orders, fee))

# ============================ 3. 대기 스냅샷 (30분) ============================
queue_rows = []
for b in food:
    for day in DAY_MULT:
        m = 0.0  # 평균 대기 팀 (30분마다 갱신)
        svc = b["svc"]; mu = 1 / svc
        lq = lambda r: r * r / (2 * (1 - r))
        for name, s, e, fs, ss in BAND:
            share = ss if day == "일" else fs
            if share == 0:
                continue
            per_min = daily_orders[(b["id"], day)] * share / ((e - s) * 60)
            rho = per_min * svc
            for k in range((e - s) * 2):
                t = s * 60 + k * 30
                for _ in range(30):                                        # 1분 단위로 갱신
                    balk = HEAVY_BALK if m >= HEAVY_QUEUE else BALK_RATIO if m >= NOTICE_QUEUE else 0
                    lam = per_min * (1 - balk)                             # 안내 문구 뒤 일부 이탈
                    r = lam * svc
                    if r >= 1:
                        m += lam - mu                                      # 처리보다 많이 와서 쌓임
                    else:
                        target = lq(r)                                     # 이 손님 수에서의 평균 줄
                        step = min(lam, 0.5) if target > m else (mu - lam)
                        m = min(target, m + step) if target > m else max(target, m - step)
                qn = min(poisson(m), round(m) + 2)                         # 흔들림은 평균 +2팀까지만
                flag = "안내 문구" if qn >= NOTICE_QUEUE else None
                queue_rows.append((b["id"], day, f"{t//60:02d}:{t%60:02d}", name, round(min(rho, 9.99), 2),
                                   qn, round(qn * svc), flag))

# ============================ 4. 순간 인원 (16) ============================
crowd_rows = []
for day, shape in CROWD_SHAPE.items():
    peak = daily(day) * PEAK_RATIO
    for h, r in shape.items():
        crowd_rows.append((day, DATES[day], f"{h:02d}:00", round(peak * r * random.uniform(0.95, 1.05)),
                           round(peak), "행안부 중점관리 기준 3만 명 미만"))

# ============================ 5. 안전인력 (15) ============================
ZONE_W = [("메인구역(무대·돗자리존)", .35), ("10미 존", .20), ("7구 맛집거리", .20), ("플리마켓", .10), ("출입로·운영안전부스", .15)]
staff_rows = []
for day in DAY_MULT:
    paid = math.ceil(daily(day) / VISITOR_PER_STAFF)
    safety = math.ceil(paid * SAFETY_SHARE)
    for shift, ratio in (("주간 12~17", 0.4), ("야간 17~폐장", 0.6)):
        for z, w in ZONE_W:
            staff_rows.append((day, shift, z, max(1, round(safety * ratio * w)),
                               max(1, round((paid - safety) * ratio * w)),
                               "안전요원 30만/진행요원 15만 원(1인일)"))

# ============================ 6. 사업비 산출내역 (14) ============================
avg_daily = VISITORS / 3
n_booth = len(booths); staff_avg = math.ceil(avg_daily / VISITOR_PER_STAFF); toilets = math.ceil(avg_daily / 1000)
budget = [  # 항목, 구분, 단가(만원), 수량, 단위, 일수, 근거, 라벨
    ("무대·음향·조명·텐트", "운영필수", 6000, 1, "식", 1, "논산 곶감축제 3일 4,000만 확인, 기본은 규모 가정", "확인/가정"),
    ("대행·인허가·보험·정산", "운영필수", 8000, 1, "식", 1, "하남·김홍도 사례 참고", "가정"),
    ("경제효과·만족도 조사", "운영필수", 1000, 1, "식", 1, "북구 조사 용역 약 1천만", "확인"),
    ("안전점검·응급", "운영필수", 1500, 1, "식", 1, "근거 없음", "가정"),
    ("폭염 대응(그늘막·냉방쉼터·급수)", "운영필수", 2000, 1, "식", 1, "기존 기획안 3,000만 참고", "가정"),
    ("토론대회 상금·사례비·예선·교통", "핵심프로그램", 5000, 1, "식", 1, "기존 기획안 12-1", "가정"),
    ("웹앱", "차별화", 5000, 1, "식", 1, "직접 근거 없음", "가정"),
    ("사투리 콘텐츠·출연", "차별화", 6000, 1, "식", 1, "직접 근거 약함", "가정"),
    ("사전 홍보", "차별화", 4000, 1, "식", 1, "이천인삼축제 홍보대행 2,500만+온라인 광고 1,500만", "확인/가정"),
    ("유급 인력(진행·안전)", "변동비", 20, staff_avg, "명", 3, "1인일 20만(진행 15만×2+안전 30만)/3", "추정"),
    ("청소·다회용기·위생", "변동비", 0.05, VISITORS, "명", 1, "1인당 500원", "가정"),
    ("부스(텐트·테이블·전기)", "변동비", 60, n_booth, "부스", 1, f"지침 기준 {n_booth}부스, 부스당 60만(3일)", "가정"),
    ("이동식 화장실", "변동비", 20, toilets, "동", 3, "일평균 1,000명당 1동, 1동 1일 20만", "가정"),
    ("숙박 인증 혜택", "변동비", 2, round(VISITORS * .4 * .1 * .5), "명", 1, "1박 외지인×지급률 50%×2만", "가정")]
budget_rows = [(i + 1, a, c, u, n, unit, d, round(u * n * d), src, lab) for i, (a, c, u, n, unit, d, src, lab) in enumerate(budget)]
sub = sum(r[7] for r in budget_rows)
budget_rows.append((len(budget_rows) + 1, "예비비(10%)", "예비비", None, None, None, None, round(sub * .1), "소계의 10%", "가정"))

# ============================ 7. 민원·안전 로그 ============================
INC = [("온열질환 의심", "안전", (13, 17), 0.25), ("미아", "안전", (14, 21), 0.12), ("분실물", "민원", (12, 22), 0.15),
       ("대기 불만", "민원", (17, 20), 0.15), ("화장실 대기", "민원", (17, 21), 0.10), ("쓰레기 넘침", "시설", (18, 22), 0.10),
       ("소음 민원(인근 주민)", "민원", (20, 22), 0.08), ("경미한 부상", "안전", (12, 22), 0.05)]
inc_rows, n = [], 0
for day in DAY_MULT:
    cnt = round(15 * DAY_MULT[day])
    for _ in range(cnt):
        r, acc = random.random(), 0
        for t, cat, (h1, h2), p in INC:
            acc += p
            if r <= acc: break
        h2 = min(h2, CLOSE[day]); h = random.randint(h1, max(h1, h2 - 1)); mi = random.choice([5, 15, 25, 40, 50])
        z = random.choice([z for z, _ in ZONE_W]); n += 1
        inc_rows.append((f"I{n:03d}", day, f"{h:02d}:{mi:02d}", cat, t, z,
                         random.choice(["처리 완료", "처리 완료", "처리 완료", "인계(119)" if t == "온열질환 의심" else "처리 완료", "진행 중"])))

# ============================ 8. 당일 사건 시나리오 ============================
events = [
    ("E1", "토", "18:00", "주문 몰림", "t5 납작만두 부스 대기 8팀 이상, 안내 문구 표시(최대 약 14팀·49분)", "대기 스냅샷 t5-*", "안내 문구로 근처 부스 분산, 처리 인력 추가"),
    ("E2", "토", "14:00", "폭염", "체감 35℃ 이상, 온열질환 의심 신고 증가", "민원·안전 로그", "냉방쉼터 안내 방송, 급수 추가, 한낮 야외 프로그램 축소"),
    ("E3", "토", "19:00", "순간 인원", "메인구역 인원이 일 순간 최대에 도달", "순간 인원", "메인구역 진입 분산, 안전요원 재배치"),
    ("E4", "금", "20:00", "화장실 대기", "7구 맛집거리 쪽 화장실 대기 민원 반복", "민원·안전 로그", "이동식 화장실 위치 안내, 추가 배치 검토")]

# ============================ 9. 설문 (40건) ============================
survey = [(1, "서울", "20대", "친구", "인스타그램", "토", "1박(중구)", 4), (2, "대구", "30대", "가족(초등)", "지인 소개", "일", "당일", 5),
          (3, "경북", "40대", "가족(중학생)", "현수막", "토,일", "당일", 4), (4, "부산", "20대", "연인", "유튜브", "금,토", "2박(수성구)", 3),
          (5, "대구", "50대", "혼자", "지자체 소식", "일", "당일", 5), (6, "경기", "30대", "친구", "인스타그램", "토", "1박(동구)", 3),
          (7, "해외", "20대", "친구", "여행 커뮤니티", "금,토,일", "2박(중구)", 2), (8, "대구", "10대", "친구", "학교", "토", "당일", 4),
          (9, "충북", "40대", "가족(미취학)", "블로그", "일", "1박(달서구)", 4), (10, "대구", "60대", "가족(성인 자녀)", "지인 소개", "토", "당일", 5)]
REG = ["대구"] * 8 + ["경북"] * 3 + ["서울", "경기", "부산", "경남", "울산", "충북", "전북", "해외"]
AGE = ["10대", "20대", "20대", "30대", "30대", "40대", "40대", "50대", "60대"]
COMP = ["친구", "연인", "가족(초등)", "가족(미취학)", "가족(성인 자녀)", "혼자"]
PATH = ["인스타그램", "유튜브", "블로그", "지인 소개", "현수막", "지자체 소식", "여행 커뮤니티"]
DAYS = ["금", "토", "일", "토,일", "금,토"]
for i in range(11, 41):
    reg = random.choice(REG); local = reg in ("대구", "경북")
    stay = "당일" if local or random.random() < 0.7 else random.choice(["1박(중구)", "1박(동구)", "1박(수성구)", "2박(중구)"])
    score = random.choice([4, 5, 5]) if reg == "대구" else random.choice([2, 3, 3, 4])
    survey.append((i, reg, random.choice(AGE), random.choice(COMP), random.choice(PATH), random.choice(DAYS), stay, score))

# ============================ 10. 토론 관객 투표 ============================
votes = [("8강", 1, 132, 118), ("8강", 2, 97, 141), ("8강", 3, 120, 120), ("8강", 4, 88, 103),
         ("4강", 1, 214, 198), ("4강", 2, 176, 231), ("결승", 1, 402, 389)]

# ============================ 11. 개최 전 기획 시나리오 ============================
plan = [
    ("S1", "토론대회 지원자 부족", "D-90", "2026-05-23", "지원자 대구 7·타지역 3명(목표 각 12명, 약 42%)",
     "outsider_ratio", 0.40, 0.35, "A-4 모집: 홍보 강화 → 1주 연장 → 같은 수로 축소(부전승 없는 수)"),
    ("S3", "폭염 예보", "D-10", "2026-08-11", "기상청 중기예보: 개최 기간 낮 최고 36℃, 폭염 경보 가능",
     "F8 폭염 대응(만원)", 2000, 3500, "E 한낮 지양 원칙, 예산 폭염 대응 항목"),
    ("S4", "업체 모집 미달", "D-75", "2026-06-07", "10미 신청 22부스(최소 25), 플리마켓 41부스(최소 50)",
     "부스 수", 148, 128, "B05 2-4·C03 2-6 보충 순서: 모집 연장 → 다부스 → 대기 보충 → 축소(팀 승인)"),
    ("S5", "견적 초과", "D-60", "2026-06-22", "무대 견적 8,500만(가정 6,000만), 웹앱 7,000만(가정 5,000만)",
     "총예산(만원)", round(sub * 1.1), round((sub + 2500 + 2000) * 1.1), "예비비 소진 여부, 차별화 항목 조정")]
alts = [
    ("S1", 1, "타지역 대상 숏폼·대학 커뮤니티 홍보 강화", 500, "타지역 지원 +4명 기대(가정)", True),
    ("S1", 2, "접수 1주 연장", 0, "지원 +2~3명 기대(가정)", False),
    ("S1", 3, "본선 2:2(4명)로 축소", -1500, "경기 수 감소, 무대 시간 여유", False),
    ("S3", 1, "그늘막·냉방쉼터 증설, 급수대 추가", 1500, "온열질환 위험 감소", True),
    ("S3", 2, "한낮(12~15시) 야외 프로그램을 야간으로 이동", 0, "한낮 방문 분산", False),
    ("S4", 1, "모집 2주 연장 + 1셀러 다부스 허용", 0, "부스 +10~15 기대(가정)", True),
    ("S4", 2, "부스 수 축소(팀 승인)", -1200, "공간 여유, 셀러당 매출 증가", False),
    ("S5", 1, "예비비로 흡수", 0, "예비비 대부분 소진", False),
    ("S5", 2, "웹앱 기능 축소(대기번호·주문만)", -2000, "초과분 일부 상쇄", True)]

# ============================ 12. 운영실적 (가상 2026, 제1회) ============================
# 참고용: 더미를 만들 때 맞춘 기준값 요약이다. 에이전트 결과(04 운영결과)가 아니며, 에이전트는 이 표 대신
# 원자료(입구 계수·사후 설문·데이터랩·실제 집행 등)로 2026 결과를 직접 만들어야 한다. note 칸 앞에 REF_NOTE를 붙인다.
REF_NOTE = "참고용·에이전트 결과 아님(더미 기준값)"
act = []
for day, a in (("금", 14200), ("토", 26500), ("일", 17800)):
    act.append(("방문객", day, round(daily(day)), a, "명", "가상 실적"))
act += [("방문객 합계", "전체", VISITORS, 58500, "명", "가상 실적, 예측 대비 -2.5%"),
        ("외지인 비율", "전체", 0.40, 0.36, "비율", "가상 실적"),
        ("외지인 중 1박", "전체", 0.10, 0.08, "비율", "가상 실적"),
        ("부스 매출 합계", "전체", round(sum(r[3] for r in sales_rows)), round(sum(r[3] for r in sales_rows) * 0.94), "원", "가상 실적"),
        ("민원·안전 건수", "전체", None, len(inc_rows), "건", "로그 집계"),
        ("만족도(5점)", "전체", 4.0, 3.8, "점", "가상 실적, 대기·더위 불만"),
        ("총예산 집행", "전체", round(sub * 1.1), round(sub * 1.1 * 1.04), "만원", "가상 실적, 폭염 대응 증액")]

# ============================ 13. 굿즈 품목·구간 단가 ============================
# 목적: 굿즈 예산이 정해지면 품목별 제작 수량을 역산하기 위한 값. 최종 제작 수량이 아니다.
# 규칙: 주문 개수는 최소 주문 수량 이상 자유(묶음 단위 품목은 묶음 배수), 단가는 그 개수가 속한 구간 값,
#       불량·여유분 GOODS_SPARE를 더해 제작, 금액은 부가세 별도, 인쇄·시안비는 단가에 포함(사이트에 별도 표기 없음).
# 구간: 100·300·500·1,000개 통일(A안). 확인 안 된 구간은 확인된 4품목(키링·마그넷·텀블러·안대)의
#       100개 대비 평균 단가 300개 94%·500개 88%·1,000개 81%로 채움 [가정].
GOODS_SPARE = 0.05
# (코드, 품목, 구분, 디자인 수, 제작 유형, 최소 주문, 주문 단위, 배송비, 무료 기준, 판매가, 근거)
GOODS = [
    ("keyring", "아크릴 키링", "판매", 2, "아크릴 굿즈 온라인 주문제작", 100, 1, 3500, 70000, 6000,
     "옵션당 1개부터라 100개로 봄. 고리 옵션 +200원 포함"),
    ("sticker", "스티커 세트", "판매", 1, "인쇄 전문 업체", 100, 1, 3000, 50000, 3000,
     "1장부터라 100개로 봄. 시트 스티커 장당 164원부터, 구간표 없음"),
    ("headband", "머리띠", "판매", 2, "판촉물 업체", 100, 100, 0, None, 10000,
     "100개 묶음 단위. 행사용 인쇄 머리띠 100개 235,000원 + 귀 장식 보정"),
    ("magnet", "마그넷", "판매", 1, "아크릴 굿즈 온라인 주문제작", 100, 1, 3000, 100000, 5000,
     "옵션당 1개부터라 100개로 봄. 기본 1,000원 + 수량 구간 가산(가산 방식은 페이지에 명시 안 됨)"),
    ("ecobag", "에코백", "판매", 1, "가방 주문제작", 100, 1, 4000, None, 15000,
     "근거 사이트 접속 실패. 데일리 컬러인쇄 1,460원 ~ 특수 원단 300개 9,438원 사이에서 정함"),
    ("tshirt", "티셔츠", "판매", 2, "단체티 업체", 100, 1, 0, None, 20000,
     "5장부터라 100개로 봄. 티 3,600원 + A4 1컬러 인쇄(부가세 제외 약 550원), 2015년 자료"),
    ("eyemask", "수면안대", "판매", 2, "기념품·판촉물 업체", 100, 1, 0, None, 10000,
     "기본 수량 100개, 기본 수량 이상 배송 무료"),
    ("tumbler", "텀블러", "판매", 1, "판촉물 업체", 50, 1, 4000, None, 18000,
     "50개부터. 600ml 이중구조 각인 기준"),
    ("handfan", "손선풍기", "교환용", 1, "판촉물 업체", 100, 1, 4000, None, None,
     "최소 주문 수량 못 찾음, 판촉물 일반 기준 100개. 휴대용 선풍기 목록가 3,840원부터 + 인쇄 보정. H10 2027 수량 150개"),
    ("fan", "부채", "교환용", 1, "판촉물 업체", 250, 1, 3500, None, None,
     "업체별 최소 250·500·1,000개. 단면 기본 인쇄 기준(양면 풀컬러는 500개 600원 수준). H10 2027 수량 600개")]
# (코드, 구간 시작 수량, 개당 단가(원, 부가세 별도), 확인 여부)
GOODS_TIERS = [
    ("keyring", 100, 1150, "확인"), ("keyring", 300, 980, "확인"), ("keyring", 500, 940, "확인"), ("keyring", 1000, 880, "가정"),
    ("sticker", 100, 500, "가정"), ("sticker", 300, 470, "가정"), ("sticker", 500, 440, "가정"), ("sticker", 1000, 405, "가정"),
    ("headband", 100, 2500, "가정"), ("headband", 300, 2350, "가정"), ("headband", 500, 2200, "가정"), ("headband", 1000, 2025, "가정"),
    ("magnet", 100, 2000, "확인"), ("magnet", 300, 2000, "확인"), ("magnet", 500, 1800, "확인"), ("magnet", 1000, 1500, "확인"),
    ("ecobag", 100, 3000, "가정"), ("ecobag", 300, 2820, "가정"), ("ecobag", 500, 2640, "가정"), ("ecobag", 1000, 2430, "가정"),
    ("tshirt", 100, 4150, "확인"), ("tshirt", 300, 3900, "가정"), ("tshirt", 500, 3650, "가정"), ("tshirt", 1000, 3360, "가정"),
    ("eyemask", 100, 2900, "확인"), ("eyemask", 300, 2900, "확인"), ("eyemask", 500, 2700, "확인"), ("eyemask", 1000, 2500, "확인"),
    ("tumbler", 50, 9000, "확인"), ("tumbler", 100, 8450, "확인"), ("tumbler", 300, 7850, "확인"), ("tumbler", 500, 7750, "확인"),
    ("tumbler", 1000, 7130, "가정"),
    ("handfan", 100, 5000, "가정"), ("handfan", 300, 4700, "가정"), ("handfan", 500, 4400, "가정"), ("handfan", 1000, 4050, "가정"),
    ("fan", 250, 270, "가정"), ("fan", 500, 250, "가정"), ("fan", 1000, 230, "확인")]
goods_rows = [g + (GOODS_SPARE,) for g in GOODS]

def tier_price(code, qty):
    ts = sorted((t[1], t[2]) for t in GOODS_TIERS if t[0] == code)
    price = ts[0][1]
    for start, p in ts:
        if qty >= start: price = p
    return price

# ============================ 14. 2026 실제 집행 (가상) ============================
# 2026 제1회를 치렀다고 치고 모인 원자료. 에이전트가 이 값을 읽어 04 운영결과·05 차년도 과제를 만든다.
# 차이 이유는 개최 전 시나리오(S1·S3·S4·S5)와 당일 사건(E4)에서 이어지게 정함. 전부 [가상].
ACTUAL_VISITORS = 58500          # dummy_actuals 방문객 합계와 같음
ACTUAL_OUTSIDER, ACTUAL_STAY = 0.36, 0.08
# 굿즈: 2026에 실제로 정한 디자인당 수량(여유분 전) [가상], 판매율 목표(1 이상이면 품절) [가상]
GOODS_2026 = {  # 코드: (디자인당 수량, 수요 ÷ 판매 가능 수량(1 넘으면 품절), 메모)
    "keyring": (300, 1.30, None), "sticker": (300, 0.85, None), "headband": (200, 1.60, "착용 굿즈라 현장 수요가 큼"),
    "magnet": (200, 0.70, None), "ecobag": (200, 0.60, None), "tshirt": (100, 0.55, None), "eyemask": (100, 0.40, None),
    "tumbler": (100, 0.75, None), "handfan": (150, 1.20, "스탬프 완성 교환, 선착순"), "fan": (600, 0.87, "스탬프 완성 교환")}
GOODS_DEFECT = 0.01               # 불량률 [가상]
# 스탬프 완성·교환 (H10 2-5): 완성자 모두 쿠폰북 + 날마다 선착순 1~50번째 손선풍기, 51~250번째 부채, 그 뒤는 상품 없음
ACTUAL_DAY = {"금": 14200, "토": 26500, "일": 17800}   # dummy_actuals 요일별 방문객과 같음
STAMP_COMPLETE_RATE = 0.012       # 일 방문객 중 스탬프 북 완성·교환 비율 [가상]
completers = {d: round(v * STAMP_COMPLETE_RATE) for d, v in ACTUAL_DAY.items()}
EXCHANGE_DAY = {"handfan": lambda n: min(50, n), "fan": lambda n: max(0, min(250, n) - 50)}
goods_act_rows = []
for code, item, line, designs, maker, moq, unit, ship, free_over, sale, basis in GOODS:
    per, rate, memo = GOODS_2026[code]
    if unit > 1:
        order = math.ceil(per / unit) * unit                                  # 묶음 단위라 여유분 따로 없음
    else:
        order = max(moq, math.ceil(per * (1 + GOODS_SPARE)))
    total_order = order * designs
    price = tier_price(code, order)                                           # 디자인별 주문이라 디자인당 수량으로 구간
    prod = total_order * price
    ship_won = 0 if (ship == 0 or (free_over and prod >= free_over)) else ship
    defect = math.ceil(total_order * GOODS_DEFECT)
    usable = total_order - defect
    out = min(usable, round(usable * rate))                                  # 판매 또는 지급 수량
    by_day, left, sold_out_day = [], out, None
    if code in EXCHANGE_DAY:                                                  # 교환용: H10 선착순 규칙대로 날마다 지급
        left = usable
        for day in ("금", "토", "일"):
            want = EXCHANGE_DAY[code](completers[day])
            take = min(want, left); by_day.append(take); left -= take
            if take < want and sold_out_day is None: sold_out_day = day
        out = sum(by_day)
        memo = memo + f" · 하루 상한 {'50' if code == 'handfan' else '200'}개(H10)"
    else:
      for day in ("금", "토", "일"):                                           # 수요를 요일 배수로 나누고 재고가 떨어지면 멈춤
        want = round(usable * rate * DAY_MULT[day] / 3)
        take = min(want, left); by_day.append(take); left -= take
        if take < want and sold_out_day is None: sold_out_day = day
      by_day[-1] += left
    revenue = out * sale if sale else None
    sold_note = f"{sold_out_day}요일 중 품절" if sold_out_day else None
    goods_act_rows.append((code, item, line, designs, order, total_order, price, prod + ship_won, ship_won, defect,
                           by_day[0], by_day[1], by_day[2], out, usable - out, revenue,
                           sold_note, memo))
goods_spend_won = sum(r[7] for r in goods_act_rows)

# 사업비: 계획(budget) 각 줄의 실제 값. (실제 단가 만원, 실제 수량, 실제 일수, 차이 이유)
ACT_ADJ = {
    "무대·음향·조명·텐트": (8500, 1, 1, "S5 무대 견적 8,500만 원(계획 6,000만). 대안 중 웹앱 축소를 택하고 무대는 견적대로 집행"),
    "안전점검·응급": (1800, 1, 1, "폭염(S3)으로 응급 인력·구급 물품 추가"),
    "폭염 대응(그늘막·냉방쉼터·급수)": (3500, 1, 1, "S3 폭염 예보 → 그늘막·냉방쉼터 증설, 급수대 추가"),
    "토론대회 상금·사례비·예선·교통": (4800, 1, 1, "S1 지원자 부족 → 홍보 강화 후 대구·타지역 각 4명 채움, 예선 심사 규모 축소"),
    "웹앱": (5000, 1, 1, "S5 견적 7,000만 원 → 기능 축소(대기번호·주문만)로 계획 금액 유지"),
    "사전 홍보": (4500, 1, 1, "S1 타지역 숏폼·대학 커뮤니티 홍보 +500만 원"),
    "유급 인력(진행·안전)": (20, staff_avg + 3, 3, "폭염 대응으로 안전요원 하루 3명 추가"),
    "청소·다회용기·위생": (0.05, ACTUAL_VISITORS, 1, "실제 방문객 58,500명 기준"),
    "부스(텐트·테이블·전기)": (60, n_booth, 1, "S4 모집 미달 → 모집 연장·1셀러 다부스로 계획 부스 수 채움"),
    "숙박 인증 혜택": (2, round(ACTUAL_VISITORS * ACTUAL_OUTSIDER * ACTUAL_STAY * .5), 1, "실제 외지인 36%·1박 8%로 인증 수가 계획보다 적음")}
spend_rows = []
for i, (a, c, u, n, unit, d, src, lab) in enumerate(budget):
    plan_amt = round(u * n * d)
    au, an, ad, why = ACT_ADJ.get(a, (u, n, d, "계획대로 집행"))
    amt = round(au * an * ad)
    if a == "이동식 화장실":                                                    # E4 화장실 대기 민원 → 토·일 2동 추가
        amt = round(u * (n * d + 2 * 2)); why = f"E4 화장실 대기 민원 → 토·일 2동 추가({n}동×3일 + 2동×2일)"
        au, an, ad = u, n, d
    spend_rows.append((i + 1, a, c, plan_amt, an, unit, au, ad, amt, amt - plan_amt, why))
spend_rows.append((len(spend_rows) + 1, "굿즈·제작", "굿즈", None, sum(r[5] for r in goods_act_rows), "개",
                   None, None, round(goods_spend_won / 10000), None,
                   "계획 사업비표에 굿즈 줄이 없어 비교 불가. 품목별 내역은 dummy_goods_actuals (부가세 별도)"))
act_sub = sum(r[8] for r in spend_rows)
plan_total = round(sub * 1.1)
spend_rows.append((len(spend_rows) + 1, "예비비(10%)", "예비비", round(sub * .1), None, None, None, None, 0, -round(sub * .1),
                   "따로 쓰지 않음. 증액분은 이 예비비 범위에서 충당한 것으로 봄"))
# 운영실적 요약의 총예산 집행을 실제 집행 합계와 맞춤
act = [r if r[0] != "총예산 집행" else ("총예산 집행", "전체", plan_total, act_sub, "만원",
       f"가상 실적, 계획 대비 {act_sub / plan_total * 100 - 100:+.1f}% (dummy_spend_actuals 합계)") for r in act]
act = [r[:5] + (f"{REF_NOTE}. {r[5]}",) for r in act]   # 모든 행에 참고용 표시

# ============================ 15. 2026 사후 온라인 설문 (가상) ============================
# I04 2-3 ② 사후 온라인 설문 필수 14문항. D+1~D+14 응답. 실적(dummy_actuals)과 맞게:
# 외지인 36%(표본 오차만큼 흔들림), 외지인 중 1박 8%, 전체 만족도 평균 약 3.8, 축제장 안 지출은 부스·굿즈·플리마켓 매출 ÷ 방문객 수준.
# 이 블록은 맨 끝에서 난수를 쓰므로 앞 표들의 값은 바뀌지 않는다.
# 응답 수: 문체부 「2015 문화관광축제 종합평가 보고서」 축제별 유효 표본 실제 201~590명 범위에서 무작위로 한 번 뽑음
POST_N_RANGE = (201, 590)
POST_N = random.randint(*POST_N_RANGE)
# 응답자는 전체 방문객에서 무작위로 뽑는다(응답 편향 없음). 그래서 응답자 중 외지인 비율은 실제 36% 근처에서 표본 오차만큼 흔들린다.
# 외지인 여부를 먼저 정하고 그에 맞는 답(숙박·밖 지출·방문 목적)을 만든다 — 결과는 "마지막에 정하는 것"과 같다.
P_OUT_RESP = ACTUAL_OUTSIDER
POST_START = "2026-08-24"                     # D+1
REG_OUT = ["경북"] * 6 + ["서울"] * 4 + ["경기"] * 4 + ["부산"] * 3 + ["경남"] * 3 + ["울산", "충북", "전북", "광주", "대전", "해외"]
STAY_GU = ["중구", "중구", "동구", "수성구", "달서구", "달서구"]
OTHER_PLACES = ["동성로", "김광석 다시그리기 길", "서문시장", "83타워(이월드)", "수성못", "앞산 전망대", "근대골목", "없음"]
INCONV = [("대기 줄이 길었음", .18), ("너무 더웠음·그늘 부족", .22), ("화장실 줄·위치", .10), ("굿즈가 일찍 품절", .06),
          ("주차·교통", .10), ("앉을 곳 부족", .08), ("안내 표지판이 헷갈림", .05), (None, .21)]
def pick(pairs):
    r, acc = random.random(), 0
    for v, p in pairs:
        acc += p
        if r <= acc: return v
    return pairs[-1][0]
def spend(p_buy, lo, hi):                     # 산 사람만 금액, 나머지 0 (천 원 단위)
    return int(round(random.uniform(lo, hi), -3)) if random.random() < p_buy else 0
# 축제장 안 지출은 구매자 수를 실적에서 계산해 고정한다 (구매자가 적어 확률로 뽑으면 평균이 크게 흔들림).
# 구매자 수 = 응답 수 × (실적 1인 평균 ÷ 구매자 1인 평균 금액)
food_sales = sum(r[3] for r in sales_rows if not r[0].startswith("p"))
flea_sales = sum(r[3] for r in sales_rows if r[0].startswith("p"))
goods_sales = sum(r[15] or 0 for r in goods_act_rows)
IN_VENUE = {  # 이름: (실적 1인 평균, 구매자 금액 범위)
    "food": (food_sales / VISITORS, (8000, 18000)),
    "goods": (goods_sales / ACTUAL_VISITORS, (6000, 25000)),
    "flea": (flea_sales / VISITORS, (5000, 20000))}
buyers = {}
for k, (per, (lo, hi)) in IN_VENUE.items():
    cnt = round(POST_N * per / ((lo + hi) / 2))
    buyers[k] = set(random.sample(range(1, POST_N + 1), cnt))
def in_spend(k, i):
    lo, hi = IN_VENUE[k][1]
    return int(round(random.uniform(lo, hi), -3)) if i in buyers[k] else 0
post_rows = []
for i in range(1, POST_N + 1):
    outsider = random.random() < P_OUT_RESP
    reg = random.choice(REG_OUT) if outsider else "대구"
    days = random.choices(["금", "토", "일", "금,토", "토,일", "금,토,일"], [18, 38, 28, 6, 8, 2])[0]
    purpose = ("축제" if random.random() < 0.7 else "다른 일로 왔다가 들름") if outsider else "대구 거주"
    nights = (random.choice([1, 1, 1, 2]) if random.random() < ACTUAL_STAY else 0) if outsider else 0
    gu = random.choice(STAY_GU) if nights else None
    hours = random.choices([1, 2, 3, 4, 5, 6], [10, 28, 30, 18, 9, 5])[0]
    # 축제장 안 (1인, 원)
    food, goods, flea = in_spend("food", i), in_spend("goods", i), in_spend("flea", i)
    # 축제장 밖 대구 (외지인 위주)
    if outsider:
        stay_w = spend(1.0, 60000, 120000) if nights else 0
        o_food = spend(0.6, 10000, 30000); shop = spend(0.25, 10000, 50000)
        tour = spend(0.2, 5000, 30000); trans = spend(0.9, 5000, 40000)
    else:
        stay_w, o_food, shop, tour, trans = 0, spend(0.2, 8000, 20000), spend(0.05, 10000, 30000), 0, spend(0.5, 2000, 6000)
    party = random.choices([1, 2, 3, 4], [22, 40, 18, 20])[0]
    places = ", ".join(sorted(set(random.sample(OTHER_PLACES[:-1], random.choice([1, 2]))))) if outsider and random.random() < 0.6 else "없음"
    stamp = random.random() < 0.08
    coupon = random.choice(["사용함", "사용 예정", "사용 안 함"]) if stamp else None
    c_type = random.choice(["가게", "관광지", "놀이공원"]) if coupon == "사용함" else None
    hot = random.random() < 0.3                                              # 더위·대기 불편을 겪은 사람은 점수가 낮음
    sat = max(1, min(5, round(random.gauss(3.95 - (0.5 if hot else 0), 0.8))))
    def prog(p_use, mu):
        return max(1, min(5, round(random.gauss(mu, 0.8)))) if random.random() < p_use else None
    s_debate, s_10mi, s_flea = prog(0.35, 4.0), prog(0.45, 3.6), prog(0.40, 3.9)
    revisit = max(1, min(5, sat + random.choice([-1, 0, 0, 1])))
    recommend = max(1, min(5, sat + random.choice([-1, 0, 0, 0, 1])))
    dialect = max(1, min(5, (random.choice([4, 5, 5]) if reg == "대구" else random.choice([2, 3, 3, 4])) + (1 if random.random() < 0.25 else 0)))
    inc = pick(INCONV) if not hot else random.choice(["대기 줄이 길었음", "너무 더웠음·그늘 부족"])
    d = int(POST_START[-2:]) + min(13, int(random.expovariate(0.35)))          # 응답은 발송 직후에 몰림
    date = f"2026-08-{d:02d}" if d <= 31 else f"2026-09-{d - 31:02d}"
    post_rows.append((i, date, reg, days, len(days.split(",")), purpose, nights, gu, hours,
                      food, goods, flea, stay_w, o_food, shop, tour, trans, party, places,
                      stamp, coupon, c_type, sat, s_debate, s_10mi, s_flea, revisit, recommend, dialect, inc))

# ============================ 16. 2026 참가 업소 설문 (가상) ============================
# I04 2-5 ④ 참가 업소 설문 필수 9문항. 대상: 10미·7구 식당, 플리마켓 셀러. D+1~D+7 응답. 전원 응답(사용자 결정).
# 응답 단위는 업소: 10미는 부스마다 다른 업소, 7구 인기 업소의 2호 부스는 1호와 합침, 플리마켓은 셀러마다.
# 답은 실적과 연결: 매출 순위 → 매출 체감, 최대 대기 → 준비량·바빴던 시간대. 사이사이 무작위 흔들림.
VENDOR_START = "2026-08-24"
sales_by_booth = {}
for bid, day, _, amt, _, _ in sales_rows:
    sales_by_booth[bid] = sales_by_booth.get(bid, 0) + amt
peak_by_booth = {}                                  # 부스별 최대 대기 (팀, 요일, 시각)
for bid, day, t, band, rho, qn, wait, flag in queue_rows:
    if bid not in peak_by_booth or qn > peak_by_booth[bid][0]:
        peak_by_booth[bid] = (qn, day, t)
vendors = {}                                        # 업소 키 → 부스 목록
for b in booths:
    key = b["name"].replace(" 2호(가명)", "(가명)") if b["zone"] == "7구" else b["id"]
    vendors.setdefault(key, []).append(b)
rank_pct = {}
for z in ("10미", "7구", "플리마켓"):               # 구역 안 매출 순위 (0=최하, 1=최고)
    keys = [k for k, bs in vendors.items() if bs[0]["zone"] == z]
    keys.sort(key=lambda k: sum(sales_by_booth[b["id"]] for b in vendors[k]))
    for i, k in enumerate(keys): rank_pct[k] = i / max(1, len(keys) - 1)
IMPROVE = {"food": ["화장실이 멀었음", "한낮에 너무 더웠음(그늘·냉방 부족)", "전기 용량이 부족했음", "대기 줄 정리 인력이 필요함",
                    "정산 절차 안내가 늦었음", None, None],
           "flea": ["손님이 플리마켓을 지나쳐 감(동선)", "한낮에 너무 더웠음(그늘·냉방 부족)", "현금 판매 기록 제출이 번거로움",
                    "부스 간격이 좁았음", "안내 표지판이 부족했음", None, None]}
def clamp5(x): return max(1, min(5, round(x)))
vendor_rows = []
for vi, (key, bs) in enumerate(vendors.items(), 1):
    b0 = bs[0]; zone = b0["zone"]; food = zone != "플리마켓"
    sales = sum(sales_by_booth[b["id"]] for b in bs)
    pct = rank_pct[key]
    feel = clamp5(1.8 + 2.8 * pct + random.gauss(0, 0.6))                       # 2 매출 체감
    if food:
        pk = max((peak_by_booth[b["id"]] for b in bs), key=lambda x: x[0])
        if pk[0] >= NOTICE_QUEUE:
            h = min(int(pk[2][:2]) + 1, CLOSE[pk[1]] - 1)                           # 줄이 가장 길었던 뒤 약 1시간에 재료 소진(폐장 전)
            prep, soldout = "부족", f"{pk[1]} {h:02d}:{pk[2][3:]}"
        elif pk[0] >= 2:
            prep, soldout = random.choice(["적당", "적당", "부족"]), None
        else:
            prep, soldout = random.choice(["남음", "남음", "적당"]), None
        busiest, max_q = f"{pk[1]} {pk[2]}", pk[0]                                 # 4 바빴던 시간대·대기
    else:
        prep = "부족" if pct > 0.9 else "적당" if pct > 0.4 else "남음"
        soldout = None
        best_day = max(DAY_MULT, key=lambda d: next(r[3] for r in sales_rows if r[0] == b0["id"] and r[1] == d))
        busiest, max_q = f"{best_day} {random.choice(['17:00', '18:00', '19:00', '13:00'])}", None
    stamp_plan = random.choices(["계획대로 함", "일부만 함", "못 함"], [70, 22, 8])[0]          # 5 스탬프 운영
    stamp_react = random.choices(["좋음", "보통", "관심 적음"], [45, 40, 15])[0] if stamp_plan != "못 함" else None
    s_booth = clamp5(random.gauss(3.9, 0.7))                                     # 6 운영 지원
    s_power = clamp5(random.gauss(3.3 if food else 3.9, 0.8))                    # 화기·조리 부스는 전기 불만이 더 많게
    s_guide = clamp5(random.gauss(3.6, 0.7))
    s_settle = clamp5(random.gauss(3.8 if food else 3.4, 0.7))                   # 플리마켓은 현금 판매 기록(C04)이 번거로움
    store = random.choices(["늘었음", "비슷함", "모르겠음"], [35, 45, 20])[0] if food else None   # 7 식당만
    p_again = 0.9 if feel >= 4 else 0.7 if feel == 3 else 0.4                     # 8 다음 해 참여
    again = "참여" if random.random() < p_again else random.choice(["미정", "미정", "불참"])
    improve = random.choice(IMPROVE["food" if food else "flea"])                  # 9 개선 요청
    date = f"2026-08-{int(VENDOR_START[-2:]) + min(6, int(random.expovariate(0.6))):02d}"
    vendor_rows.append((f"V{vi:03d}", date, zone, b0["group"], b0["name"], ",".join(b["id"] for b in bs),
                        len(bs), sales, feel, prep, soldout, busiest, max_q, stamp_plan, stamp_react,
                        s_booth, s_power, s_guide, s_settle, store, again, improve))

# ============================ 17. 2026 현장 스탬프 교환 설문 (가상) ============================
# I04 2-6 ⑤ 필수 6문항. 스탬프 북을 완성해 운영 부스에서 교환한 사람 전원(교환할 때 반드시 받음).
# 응답자 수 = 날마다 완성자 수(completers). 받은 상품은 H10 선착순 순서(1~50 손선풍기, 51~250 부채, 그 뒤 쿠폰북만).
# 완성 = 8칸 중 5개 이상(H10). 도장은 10미·7구·플리마켓 각 1개 + 나머지는 부대 프로그램. 완성자만 답해서 만족도가 높게 나오기 쉬움(I04 [해석]).
# 토론(A)은 스탬프를 주지 않으므로(H10 2-2, 담당자 확인 2026-12-02) "스탬프 받은 콘텐츠별 만족도"와 "가장 좋았던 것"에서 뺀다.
#   (I04 ⑤ 2번 보기의 토론은 I파트에 삭제 요청.) 다른 표의 값이 바뀌지 않게 토론 몫의 난수는 그대로 뽑고 버린다.
STAMP_CONTENTS = [("10미 포장마차", 0.92, 4.2), ("7구 맛집거리", 0.88, 4.1), ("플리마켓", 0.85, 4.0)]
stamp_rows, sn = [], 0
for day in ("금", "토", "일"):
    n_day = completers[day]
    times = sorted(random.randint(13 * 60, CLOSE[day] * 60 - 10) for _ in range(n_day))   # 교환 시각, 앞사람부터 선착순
    for k, t in enumerate(times, 1):
        sn += 1
        outsider = random.random() < ACTUAL_OUTSIDER
        reg = random.choice(REG_OUT) if outsider else "대구"
        item = "손선풍기" if k <= 50 else "부채" if k <= 250 else "없음(쿠폰북만)"
        sat = {}
        for name, p, mu in STAMP_CONTENTS:
            sat[name] = clamp5(random.gauss(mu, 0.7)) if random.random() < p else None
        sat["부대 프로그램"] = clamp5(random.gauss(4.0, 0.7))                         # 5개를 채우려면 부대 프로그램은 거의 반드시 감
        sat["토론 대회"] = clamp5(random.gauss(4.3, 0.6)) if day == "일" and random.random() < 0.6 else None   # 난수만 소비
        used = {k2: v for k2, v in sat.items() if v}
        score = {k2: used[k2] + random.random() for k2 in used}                      # 난수를 이전과 같은 순서·횟수로 뽑음
        best = max((k2 for k2 in score if k2 != "토론 대회"), key=lambda k2: score[k2])  # 가장 좋았던 것: 스탬프 콘텐츠 중에서
        sat["토론 대회"] = None                                                       # 토론은 스탬프 없음 → 답하지 않음
        total = clamp5(random.gauss(4.2 - (0.4 if item == "없음(쿠폰북만)" else 0), 0.6))  # 상품을 못 받으면 조금 낮게
        stay = (random.choice(["1박", "1박", "2박 이상"]) if random.random() < ACTUAL_STAY else "당일") if outsider else "당일"
        agree = random.random() < 0.4                                                 # 가정값최종.md 사전 설문 10건 중 4건 동의
        channel = random.choice(["이메일", "이메일", "이메일", "카카오 알림톡"]) if agree else None
        stamp_rows.append((sn, day, DATES[day], f"{t // 60:02d}:{t % 60:02d}", k, item, reg,
                           sat["10미 포장마차"], sat["7구 맛집거리"], sat["플리마켓"], sat["토론 대회"], sat["부대 프로그램"],
                           best, total, stay, "true" if agree else "false", channel))

# ============================ 18. 2026 입구 계수 (가상) ============================
# I02 2-2-3: 출입로 모든 곳에서 계수기로 셈, 출입구별 × 1시간 × 3일. 재입장도 다시 셈(연인원).
# 요일 합계 = 실적 방문객(ACTUAL_DAY)과 정확히 같게 함(I02: 총 방문객 1순위 = 입구 계수).
# 출입구: 공식 축제 출입로 1곳(Y01 3장 (0), H04) + 사람이 지나갈 수 있는 바리게이트 통로(Y01 3-3). 비중은 [가정].
GATES = [("축제 출입로(공식)", 0.85, "두류도서관 아래, 두류공원로와 공원순환로가 만나는 곳"),
         ("바리게이트 ⑴ 통로", 0.06, "7구 맛집거리 끝 오르막길(길 끝에 주차장)"),
         ("바리게이트 ⑵ 통로", 0.06, "테니스장 아래 샛길, 두류공원주차장 입구 근처"),
         ("바리게이트 ⑶ 통로", 0.03, "2·28 자유광장 서남쪽 갈림길"),
         ("바리게이트 ⑷ 통로", 0.00, "야외음악당로, 운영 중에는 축제 관계자만(방문객 0)")]
ARRIVE = {  # 시각별 입장 비중 [가정]: 저녁 식사 전후에 몰리고, 일요일은 토론 결승(16~17시) 전에 몰림
    "금": {12: 5, 13: 7, 14: 6, 15: 7, 16: 10, 17: 15, 18: 18, 19: 16, 20: 10, 21: 6},
    "토": {12: 8, 13: 10, 14: 8, 15: 8, 16: 10, 17: 14, 18: 16, 19: 14, 20: 8, 21: 4},
    "일": {12: 10, 13: 13, 14: 11, 15: 13, 16: 18, 17: 16, 18: 11, 19: 8}}
def split_exact(total, weights):              # 비중대로 나누되 합계를 정확히 맞춤(큰 나머지 순)
    s = sum(weights); raw = [total * w / s for w in weights]
    out = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)[:total - sum(out)]:
        out[i] += 1
    return out
entry_rows = []
for day, shape in ARRIVE.items():
    hours = list(shape)
    per_hour = split_exact(ACTUAL_DAY[day], [shape[h] * random.uniform(0.9, 1.1) for h in hours])
    for h, n in zip(hours, per_hour):
        per_gate = split_exact(n, [g[1] * random.uniform(0.8, 1.2) for g in GATES])
        for (gname, _, gnote), c in zip(GATES, per_gate):
            entry_rows.append((day, DATES[day], f"{h:02d}:00", gname, c, gnote))

# ============================ 19. 2026 쿠폰북 사용 (가상) ============================
# H10 2-5 ①: 스탬프 완성자 모두 쿠폰북 → 쿠폰북 소지자 = dummy_stamp_survey 응답자(702명, 외지인 여부·교환일 연결).
# I01 상권 핵심 KPI = 쿠폰북 쿠폰 사용 수(가게·관광지·놀이공원), 사용률 = 사용 수 ÷ (지급 수 × 1권당 쿠폰 수).
# 사용률 [가상]: 양주 천일홍축제 상품권의 지정 상권 사용률 17.7%(2026, 언론)를 상한으로, 할인 쿠폰이라 그보다 낮게.
#   외지인은 대구에 다시 오기 어려워 매장 쿠폰 사용이 낮고, 관광지는 체류 중에 써서 조금 높게.
# 협업처는 유형 + 가명(H10: 담당자가 받은 리스트만 넣음 → 실제 업체를 협업처처럼 쓰지 않음). 유효기간: 축제 후 3개월.
COUPON_VALID_UNTIL = "2026-11-23"
COUPONS = [  # (id, 사용처(가명), 유형, 혜택(원), 대구 거주 사용률, 외지인 사용률, 결제 금액 범위, 근거)
    ("c1", "원조 매장A(가명)", "가게(10미 원조 매장)", 5000, 0.15, 0.05, (15000, 45000), "G03 A 원조 매장 쿠폰 기본 5,000원"),
    ("c2", "원조 매장B(가명)", "가게(10미 원조 매장)", 5000, 0.15, 0.05, (15000, 45000), "G03 A 원조 매장 쿠폰 기본 5,000원"),
    ("c3", "7구 맛집A(가명)", "가게(7구 맛집)", 5000, 0.12, 0.04, (15000, 40000), "G03 A와 같은 금액 [가정]"),
    ("c4", "7구 맛집B(가명)", "가게(7구 맛집)", 5000, 0.12, 0.04, (15000, 40000), "G03 A와 같은 금액 [가정]"),
    ("c5", "관광지A(가명)", "관광지", 2000, 0.06, 0.08, (3000, 12000), "입장료 할인 [가정]"),
    ("c6", "놀이공원A(가명)", "놀이공원", 10000, 0.10, 0.03, (35000, 60000), "자유이용권 할인 [가정]")]
coupon_rows = [(c[0], c[1], c[2], c[3], COUPON_VALID_UNTIL, c[7]) for c in COUPONS]
use_rows, un = [], 0
import datetime as _dt
end = _dt.date.fromisoformat(COUPON_VALID_UNTIL)
for r in stamp_rows:                                         # 쿠폰북 1권 = 스탬프 교환 1건
    book, got = r[0], _dt.date.fromisoformat(r[2])
    outsider = r[6] != "대구"; stays = r[14] != "당일"
    for cid, name, ctype, benefit, p_loc, p_out, (lo, hi), _ in COUPONS:
        p = p_out * (1.5 if stays else 1.0) if outsider else p_loc  # 1박 이상 외지인은 체류 중에 쓸 기회가 더 있음
        if random.random() >= p: continue
        if outsider:                                         # 외지인: 대부분 체류 중(다음 날까지), 일부만 재방문
            days = random.choice([0, 1, 1]) if (stays and random.random() < 0.7) else int(random.expovariate(1 / 30))
        else:                                                # 대구 거주: 축제 뒤 몇 주 안에 많이 씀
            days = 1 + int(random.expovariate(1 / 20))
        used = min(end, got + _dt.timedelta(days=days))
        un += 1
        use_rows.append((f"U{un:04d}", cid, book, used.isoformat(), "외지인" if outsider else "대구",
                         int(round(random.uniform(lo, hi), -3))))

# ============================ 20. 2026 SNS 지표 (가상) ============================
# F07 홍보 지표 6단계 + I01 사투리 정착 KPI(사투리 콘텐츠 조회·공유 수, 축제 전·중·후 구분). 채널: 인스타그램·유튜브 쇼츠.
# 계정은 D-180(2026-02-22)에 새로 개설한 작은 계정이라고 봄. 반응 비율 근거:
#   Socialinsider 2025: 릴스 참여율(좋아요+댓글÷팔로워) 0.52%, 팔로워 1만 이하 계정 릴스 평균 조회 약 300회
#   Sprout Social(Statista 인용) 2025 릴스 평균: 좋아요 475·저장 39·공유 90 → 저장 = 좋아요의 약 8%, 공유 = 약 19%
# 축제 때 추첨 응모(H10: 공식 인스타그램 팔로우가 조건)로 팔로워가 뛴다. 팝업(3단계)은 2026에 열지 않음 → 측정 안 됨.
FEST_START = _dt.date(2026, 8, 21)
SNS_START = FEST_START - _dt.timedelta(days=179)            # 2026-02-23 (월). 주를 월요일부터 세야 축제 금~일이 한 주에 들어감
SNS_END = FEST_START + _dt.timedelta(days=30)               # 2026-09-20
RAFFLE_APPLY = 0.7                                          # 스탬프 완성자 중 추첨 응모 비율 [가상]
ALREADY_FOLLOW = 0.3                                        # 응모자 중 이미 팔로우하던 비율 [가상]
raffle_new = round(len(stamp_rows) * RAFFLE_APPLY * (1 - ALREADY_FOLLOW))
CHANNELS = {  # 채널: (주당 게시물 수 {단계: 수}, 사투리 콘텐츠 비중, 조회 하한, 팔로워 대비 조회 배수, 주당 자연 팔로워 증가 {단계: (최소, 최대)})
    "instagram": ({"준비": 2, "관심": 3, "집중": 5, "축제": 7, "후": 1}, 0.6, 300, 0.35,
                  {"준비": (10, 40), "관심": (40, 110), "집중": (120, 220), "축제": (150, 250), "후": (5, 30)}),
    "youtube_shorts": ({"준비": 1, "관심": 1, "집중": 2, "축제": 3, "후": 1}, 0.8, 500, 1.2,
                       {"준비": (5, 20), "관심": (15, 40), "집중": (30, 70), "축제": (40, 80), "후": (2, 15)})}
VIRAL = {("instagram", FEST_START - _dt.timedelta(days=28)): 25000,       # 사투리 릴스 1개가 크게 퍼짐 [가상]
         ("youtube_shorts", FEST_START - _dt.timedelta(days=21)): 80000}  # 사투리 쇼츠 1개 (달서구 사투리 웹드라마 17만~233만 회보다 작게)
def stage_of(d):
    dd = (FEST_START - d).days
    if d > FEST_START + _dt.timedelta(days=2): return "후"
    if dd <= 6: return "축제"
    if dd <= 30: return "집중"
    if dd <= 60: return "관심"
    return "준비"
sns_rows, followers = [], {c: 0 for c in CHANNELS}
wk, d = 0, SNS_START
while d <= SNS_END:
    wk += 1; st_ = stage_of(d)
    period = "축제 전" if d + _dt.timedelta(days=6) < FEST_START else "축제 후" if d > FEST_START + _dt.timedelta(days=2) else "축제 주간"
    for ch, (posts_by, dial_share, v_min, v_mult, gain_by) in CHANNELS.items():
        posts = posts_by[st_]
        gain = random.randint(*gain_by[st_])
        if ch == "instagram" and period == "축제 주간": gain += raffle_new        # 추첨 응모로 새로 팔로우
        views = dviews = 0; dposts = 0
        for p in range(posts):
            dial = random.random() < dial_share
            v = int(max(v_min, followers[ch] * v_mult) * random.uniform(0.6, 1.6))
            for (vch, vd), vv in VIRAL.items():
                if vch == ch and d <= vd < d + _dt.timedelta(days=7) and p == 0: v, dial = vv, True
            views += v; dposts += dial; dviews += v if dial else 0
        # 인스타그램: 게시물당 (좋아요+댓글) ÷ 팔로워가 약 0.52%(Socialinsider)가 되게 조회 대비 좋아요 1.4%. 쇼츠는 조회 대비 3% [가정]
        likes = round(views * (0.014 if ch == "instagram" else 0.03))
        comments = round(likes * 0.04); saves = round(likes * 0.08); shares = round(likes * 0.19)
        dshares = round(shares * (dviews / views)) if views else 0
        if any(vch == ch and d <= vd < d + _dt.timedelta(days=7) for (vch, vd) in VIRAL): gain += round(views * 0.004)  # 퍼진 영상에서 팔로우
        followers[ch] += gain
        sns_rows.append((wk, d.isoformat(), period, ch, posts, dposts, views, dviews, likes, comments, saves, shares, dshares,
                         gain, followers[ch]))
    d += _dt.timedelta(days=7)
# F07 6단계 핵심 지표 (+ 보조) — 2026 값
hashtag = {day: round(ACTUAL_DAY[day] * 0.0025 * random.uniform(0.9, 1.1)) for day in ("금", "토", "일")}  # 방문객의 약 0.25% [가상]
EXAM_TAKERS = 4200                                          # 온라인 사투리 능력고사 응시 수 [가상]
exam_shares = round(EXAM_TAKERS * random.uniform(0.07, 0.11))
ig_gain_total = sum(r[13] for r in sns_rows if r[3] == "instagram")
dial = {p: (sum(r[7] for r in sns_rows if r[2] == p), sum(r[12] for r in sns_rows if r[2] == p)) for p in ("축제 전", "축제 주간", "축제 후")}
funnel_rows = [
    (1, "알아보기", "팔로워 증가 수(인스타그램)", ig_gain_total, "명", "D-180~D+30", "핵심. 개설일 0명에서 시작"),
    (2, "관심·참여", "고사 결과 공유율", round(exam_shares / EXAM_TAKERS, 3), "비율", "D-90~D-1", f"핵심. 공유 {exam_shares} ÷ 응시 {EXAM_TAKERS} [가상]"),
    (3, "관심·참여", "토론 신청 수", 22, "명", "D-120~D-75(+1주 연장)", "보조. 대구 13·타지역 9 (S1 지원자 부족 → 홍보 강화·연장 뒤)"),
    (4, "체험", "팝업 인증 수", None, "건", "-", "핵심. 2026에는 원정 팝업을 열지 않아 측정 안 됨"),
    (5, "이동·방문", "채널별 코드 사용 수(인스타그램)", random.randint(180, 240), "건", "축제 3일", "핵심. 온라인 → 현장 전환 [가상]"),
    (6, "이동·방문", "채널별 코드 사용 수(유튜브 쇼츠)", random.randint(70, 110), "건", "축제 3일", "핵심 [가상]")]
for day in ("금", "토", "일"):
    funnel_rows.append((len(funnel_rows) + 1, "구매·즐기기", f"공식 해시태그 인증 게시물 수({day})", hashtag[day], "건", DATES[day],
                        "핵심. 방문객의 약 0.25% [가상] (치맥 2025 SNS 언급 1,616건은 전체 언급이라 더 큼)"))
funnel_rows += [
    (len(funnel_rows) + 1, "공유·재방문", "내년 알림 신청 수", random.randint(1000, 1200), "명", "D+7", "핵심 [가상]"),
    (len(funnel_rows) + 2, "공유·재방문", "내년 알림 신청 수", random.randint(1350, 1550), "명", "D+30", "핵심 [가상]"),
    (len(funnel_rows) + 3, "사투리 정착(I01)", "사투리 콘텐츠 조회 수", dial["축제 전"][0], "회", "축제 전", "I01 핵심 KPI, 두 채널 합"),
    (len(funnel_rows) + 4, "사투리 정착(I01)", "사투리 콘텐츠 조회 수", dial["축제 주간"][0], "회", "축제 주간", "I01 핵심 KPI"),
    (len(funnel_rows) + 5, "사투리 정착(I01)", "사투리 콘텐츠 조회 수", dial["축제 후"][0], "회", "축제 후", "I01 핵심 KPI"),
    (len(funnel_rows) + 6, "사투리 정착(I01)", "사투리 콘텐츠 공유 수", sum(v[1] for v in dial.values()), "회", "전 기간", "I01 핵심 KPI, 두 채널 합")]

# ============================ 21. 2026 숙박 인증 (가상) ============================
# G05 2-1 기본안: 웹 사전 신청 → 축제 기간 대구 숙소 1박 → 영수증·예약 확인 + 주소지 확인 → 대구로페이 2만 원(2-2 기본).
# 수령처: 축제장(운영부스) 또는 동대구역 관광안내소. 상한 선착순 STAY_CAP건(담당자 결정 → 가정).
# 보상 지급 수 = 실제 집행(dummy_spend_actuals 숙박 인증 혜택)과 같게 맞춤. 개인정보는 시·도·구 단위만(I03).
STAY_PAID = next(r[4] for r in spend_rows if r[1] == "숙박 인증 혜택")   # 842명
STAY_APPLIED = 1250                       # 사전 신청 수 [가상]
STAY_REJECTED = 58                        # 인증 반려 [가상]
STAY_CAP = 1000                           # 선착순 상한 [가상] (치맥 약 5,000명 선례보다 작게)
STAY_REWARD = 20000
REJECT_REASONS = ["주소지가 대구", "축제 기간 밖 숙박", "영수증·예약 확인 불가", "같은 영수증 중복 제출"]
stay_rows = []
statuses = ["지급"] * STAY_PAID + ["반려"] * STAY_REJECTED + ["인증 안 함"] * (STAY_APPLIED - STAY_PAID - STAY_REJECTED)
random.shuffle(statuses)
for i, stt in enumerate(statuses, 1):
    applied = FEST_START - _dt.timedelta(days=min(60, int(random.expovariate(1 / 18))))   # D-60~D-0, 축제 직전에 몰림
    reg = random.choice(REG_OUT)
    nights = random.choices([1, 2], [78, 22])[0]
    first = random.choices([FEST_START, FEST_START + _dt.timedelta(days=1)], [45, 55])[0] if nights == 1 else FEST_START
    gu = random.choice(STAY_GU)
    receipt = int(round(random.uniform(55000, 140000) * nights, -3)) if stt != "인증 안 함" else None
    reason = random.choice(REJECT_REASONS) if stt == "반려" else None
    if reason == "주소지가 대구": reg = "대구"
    paid = stt == "지급"
    place = random.choices(["축제장 운영부스", "동대구역 관광안내소"], [70, 30])[0] if paid else None
    paid_on = (first + _dt.timedelta(days=random.choice([0, 1]) if place == "축제장 운영부스" else random.choice([1, 2]))).isoformat() if paid else None
    stay_rows.append((f"S{i:04d}", applied.isoformat(), reg, first.isoformat() if stt != "인증 안 함" else None,
                      nights if stt != "인증 안 함" else None, gu if stt != "인증 안 함" else None, receipt, stt, reason,
                      STAY_REWARD if paid else None, place, paid_on))

# ============================ 22. 2026 스탬프 북 배부·교환 기록 (가상) ============================
# H10 2-6 기록 항목: 날짜별 배부 수, 완성 교환 수, 손선풍기·부채 지급 수·마감 시각, 쿠폰북 지급 수,
#   응모 QR 안내 수·구글폼 응답 수, 묶음별 도장 분포. 제작 수량 = 방문객 예측 × 1.5, 날짜별 배정 후 남으면 다음 날로.
# 완성·교환·상품은 dummy_stamp_survey(=교환 기록)에서 그대로 셈. 응모율은 SNS(20장)와 같은 RAFFLE_APPLY.
STAMP_PRINT = round(VISITORS * 1.5)                                  # 90,000권 (예측 6만 × 1.5)
STAMP_TAKE_RATE = 0.35                                               # 일 방문객 중 스탬프 북을 받는 비율 [가상]
GOODS_STAMP_RATE = 0.15                                              # 완성자 중 굿즈샵 도장을 받은 비율 [가상]
alloc = dict(zip(("금", "토", "일"), split_exact(STAMP_PRINT, [daily(d) for d in ("금", "토", "일")])))
stamp_daily_rows, stamp_bundle_rows, carry = [], [], 0
for day in ("금", "토", "일"):
    rows_d = [r for r in stamp_rows if r[1] == day]
    stock = alloc[day] + carry
    dist = min(stock, round(ACTUAL_DAY[day] * STAMP_TAKE_RATE * random.uniform(0.95, 1.05)))
    carry = stock - dist
    hf = [r for r in rows_d if r[5] == "손선풍기"]; fn = [r for r in rows_d if r[5] == "부채"]
    hf_close = hf[-1][3] if len(hf) >= 50 else None                  # 50번째 지급 시각 = 마감
    fn_close = fn[-1][3] if len(fn) >= 200 else None
    forms = round(len(rows_d) * RAFFLE_APPLY)
    stamp_daily_rows.append((day, DATES[day], alloc[day], stock - alloc[day], dist, carry, len(rows_d), len(hf), hf_close,
                             len(fn), fn_close, len(rows_d), len(rows_d), forms, len(rows_d) - forms))
    # 묶음별 도장: 10미·7구·플리마켓은 교환 설문의 이용 여부, 굿즈샵은 가정, 부대 프로그램은 5개를 채우고 남는 칸
    cnt = {"10미 포장마차": 0, "7구 맛집거리": 0, "플리마켓": 0, "굿즈샵": 0, "부대 프로그램(도장 수 합)": 0}
    totals = {5: 0, 6: 0, 7: 0, 8: 0}
    for r in rows_d:
        has = {"10미 포장마차": r[7] is not None, "7구 맛집거리": r[8] is not None, "플리마켓": r[9] is not None,
               "굿즈샵": random.random() < GOODS_STAMP_RATE}
        base = sum(has.values())
        prog = max(5 - base, random.choices([1, 2, 3, 4], [30, 40, 20, 10])[0])
        prog = min(prog, 8 - base)
        for k2, v in has.items(): cnt[k2] += v
        cnt["부대 프로그램(도장 수 합)"] += prog
        totals[base + prog] += 1
    for k2, v in cnt.items(): stamp_bundle_rows.append((day, "묶음별 도장", k2, v))
    for k2, v in totals.items(): stamp_bundle_rows.append((day, "완성 북의 도장 수", f"{k2}개", v))

# ============================ 23. 2026 부대 프로그램 운영 기록 (가상) ============================
# 2026 운영 프로그램(사용자 결정 2026-12-02, E02 후보): 사투리 네컷 프레임·빠른 우체통(① 체험), 사투리 라디오·셀러 1분 자랑(⑦ 무대).
# I03 부대 프로그램 기록표: 프로그램, 회차, 참여 수, 대기 시간. 수용 인원은 E04 2-2 계획 단위로 계산 [추정], 전문가 검토 필요.
# 처리 시간·자리 수·참여 비율은 가정. 한낮(12~15시) 야외 무대는 지양(E03), 일요일 라디오는 토론 결승(16~17시)을 피함.
EXP_PROGRAMS = {  # 이름: (1팀·1명당 분, 동시 자리, 팀당 인원, 일 방문객 대비 참여율)
    "사투리 네컷 프레임": (3, 3, 2.5, 0.035),
    "빠른 우체통": (4, 8, 1.0, 0.020)}
RADIO_SLOTS = {"금": ["15:30", "18:30", "20:30"], "토": ["15:30", "18:30", "20:30"], "일": ["15:00", "18:00"]}
RADIO_SEATS, SELLERS_PER_SLOT = 80, 4
HEAT = {12: 0.7, 13: 0.7, 14: 0.75}                                       # 한낮은 더워서 덜 옴 [가정]
prog_rows = []
for day in ("금", "토", "일"):
    hours = list(range(12, CLOSE[day]))
    shape = CROWD_SHAPE[day]
    for name, (mins, seats, per_team, rate) in EXP_PROGRAMS.items():
        cap = 60 / mins * seats                                            # 시간당 처리 팀(명) 수 (E04 체험 계산식)
        people_day = ACTUAL_DAY[day] * rate
        w = [shape.get(h, 0.5) * HEAT.get(h, 1.0) for h in hours]
        per_hour = split_exact(round(people_day), w)
        for h, ppl in zip(hours, per_hour):
            teams = ppl / per_team
            rho = min(teams / cap, 0.97)
            wait = round(rho * rho / (2 * (1 - rho)) * mins)               # 평균 대기 팀 × 처리 시간 (대기시간 가정표와 같은 근사식)
            prog_rows.append((name, "① 체험", day, f"{h:02d}:00", ppl, round(teams), round(cap), wait,
                              f"수용 시간당 {round(cap)}{'팀' if per_team > 1 else '명'} [추정] 전문가 검토 필요"))
    for k, t in enumerate(RADIO_SLOTS[day], 1):
        h = int(t[:2]); base = 0.6 + 0.5 * shape.get(h, 0.6)
        aud = min(RADIO_SEATS + 40, round(RADIO_SEATS * base * random.uniform(0.85, 1.1)))   # 좌석 + 서서 보는 사람 일부
        prog_rows.append(("사투리 라디오", "⑦ 무대", day, t, aud, None, RADIO_SEATS, None,
                          f"{k}회차 30분, 좌석 {RADIO_SEATS} × 회차 [추정] 전문가 검토 필요. 서서 본 사람 포함"))
        sellers = SELLERS_PER_SLOT - (1 if random.random() < 0.25 else 0)
        prog_rows.append(("셀러 1분 자랑", "⑦ 무대", day, t, sellers, None, SELLERS_PER_SLOT, None,
                          f"라디오 {k}회차 안. 참여 셀러 수(관람은 라디오와 같음)"))
radio_letters = random.randint(240, 320)                                   # 사연 접수 수(웹·QR) [가상]
prog_rows.append(("사투리 라디오", "⑦ 무대", "전체", "사전·현장", radio_letters, None, None, None,
                  "사연 접수 수(웹 안 구현 또는 외부 링크, E02 미확정 19)"))

# ============================ 24. 2026 데이터랩 (가상) ============================
# I02: 외지인 비율 1순위 출처 = 데이터랩(통신 기반, 표본 편향 없음). 단점: 축제장이 아닌 지역 단위, 조회 범위에 따라 값이 달라짐.
# 조회 범위 "두류공원 일대"에는 축제와 상관없이 공원에 온 사람도 섞임 → 2주 전 같은 금~일(평소)과 비교해 늘어난 만큼을 축제 몫으로 봄.
# 늘어난 방문자 ≈ 실적 방문객(통신 기반이라 ±8% 차이), 그중 외지인 = 실적 외지인 비율 36%(= 이 출처의 값이라고 봄).
DL_AREA = "두류공원 일대(조회 범위)"
DL_BASE = {"금": 7800, "토": 12400, "일": 13100}                 # 평소 같은 요일 방문자 [가상]
DL_BASE_OUT = 0.15                                              # 평소 외지인 비율 [가상]
DL_OUT_MIX = [("경북", 0.23), ("수도권", 0.31), ("부산·울산·경남", 0.27), ("기타 시·도", 0.15), ("외국인", 0.04)]
dl_rows = []
for day in ("금", "토", "일"):
    fest_d = FEST_START + _dt.timedelta(days=("금", "토", "일").index(day))
    base_d = fest_d - _dt.timedelta(days=14)
    for period, d0, extra in (("평소(2주 전)", base_d, 0), ("축제", fest_d, round(ACTUAL_DAY[day] * random.uniform(0.92, 1.08)))):
        base = round(DL_BASE[day] * random.uniform(0.95, 1.05))
        out = round(base * DL_BASE_OUT) + round(extra * ACTUAL_OUTSIDER)
        total = base + extra
        parts = [("대구", total - out)] + list(zip([n for n, _ in DL_OUT_MIX], split_exact(out, [w for _, w in DL_OUT_MIX])))
        for res, v in parts:
            dl_rows.append((d0.isoformat(), day, period, DL_AREA, res, v))

# ============================ SQL 출력 ============================
# 표 정의: 이름 → create 문
DDL = {
    "dummy_booths": """(booth_id text primary key, zone text, grp text, name text, menu text,
  price_won int, service_min numeric, service_note text, popularity numeric, source text)""",
    "dummy_queue_snapshots": """(booth_id text references public.dummy_booths, day text, time text,
  band text, busy_ratio numeric, queue_teams int, wait_min int, flag text, primary key (booth_id, day, time))""",
    "dummy_votes": "(round text, match_no int, daegu_side int, other_side int, primary key (round, match_no))",
    "dummy_survey": """(resp_no int primary key, region text, age_group text, companion text, channel text,
  visit_days text, stay text, dialect_awareness int)""",
    # booth_id는 방문객용 파일의 dummy_booths와 같은 값이다. 파일끼리 의존하지 않게 외래키는 걸지 않는다.
    "dummy_booth_sales": """(booth_id text, day text, date date,
  sales_won int, orders int, fee_won int, primary key (booth_id, day))""",
    "dummy_crowd": "(day text, date date, hour text, people_in_venue int, peak_estimate int, note text, primary key (day, hour))",
    "dummy_safety_staff": """(day text, shift text, zone text, safety_staff int, guide_staff int, cost_note text,
  primary key (day, shift, zone))""",
    "dummy_budget_lines": """(line_no int primary key, item text, category text, unit_cost_man numeric,
  qty numeric, unit text, days int, amount_man int, basis text, label text)""",
    "dummy_incidents": "(incident_id text primary key, day text, time text, category text, type text, zone text, status text)",
    "dummy_live_events": """(event_id text primary key, day text, time text, kind text, description text,
  data_source text, expected_response text)""",
    "dummy_plan_scenarios": """(scenario_id text primary key, title text, dday text, date date, trigger_info text,
  changed_key text, before_value numeric, after_value numeric, guideline_rule text)""",
    "dummy_plan_alternatives": """(scenario_id text references public.dummy_plan_scenarios, alt_no int,
  action text, cost_change_man int, expected_effect text, recommended boolean, primary key (scenario_id, alt_no))""",
    "dummy_actuals": "(metric text, day text, forecast numeric, actual numeric, unit text, note text, primary key (metric, day))",
    "dummy_goods_items": """(goods_code text primary key, item text, line text, designs int, maker_type text,
  moq int, order_unit int, shipping_won int, free_shipping_over_won int, sale_price_won int, basis text, spare_ratio numeric)""",
    "dummy_goods_price_tiers": """(goods_code text references public.dummy_goods_items, tier_min_qty int,
  unit_price_won int, status text, primary key (goods_code, tier_min_qty))""",
    "dummy_spend_actuals": """(line_no int primary key, item text, category text, plan_amount_man int,
  actual_qty numeric, unit text, actual_unit_cost_man numeric, actual_days int, actual_amount_man int, diff_man int, reason text)""",
    "dummy_goods_actuals": """(goods_code text references public.dummy_goods_items, item text, line text, designs int,
  order_qty_per_design int, order_qty_total int, unit_price_won int, spend_won int, shipping_won int, defect_qty int,
  out_fri int, out_sat int, out_sun int, out_total int, leftover int, revenue_won int, sold_out text, note text,
  primary key (goods_code))""",
    "dummy_post_survey": """(resp_no int primary key, answered_on date, region text, visit_days text, visit_day_count int,
  main_purpose text, stay_nights int, stay_gu text, hours_in_venue int,
  spend_food_won int, spend_goods_won int, spend_flea_won int,
  spend_out_stay_won int, spend_out_food_won int, spend_out_shop_won int, spend_out_tour_won int, spend_out_transport_won int,
  party_size int, other_places text, stamp_completed boolean, coupon_use text, coupon_place_type text,
  sat_total int, sat_debate int, sat_10mi int, sat_flea int, revisit int, recommend int, dialect_awareness int, inconvenience text)""",
    "dummy_vendor_survey": """(resp_id text primary key, answered_on date, zone text, grp text, vendor_name text, booth_ids text,
  booth_count int, actual_sales_won int, sales_feel int, prep_vs_sales text, sold_out_at text, busiest_at text, max_queue_teams int,
  stamp_done text, stamp_reaction text, sat_booth int, sat_power int, sat_guide int, sat_settlement int,
  store_visits_after text, next_year text, improvement text)""",
    "dummy_stamp_survey": """(resp_no int primary key, day text, date date, exchanged_at text, order_of_day int, item_received text,
  region text, sat_10mi int, sat_7gu int, sat_flea int, sat_program int, best_content text, sat_total int,
  stay_today text, contact_agree boolean, contact_channel text)""",
    "dummy_entry_counts": """(day text, date date, hour text, gate text, entries int, gate_note text,
  primary key (day, hour, gate))""",
    "dummy_coupon_partners": """(coupon_id text primary key, partner_name text, partner_type text, benefit_won int,
  valid_until date, basis text)""",
    "dummy_coupon_uses": """(use_id text primary key, coupon_id text references public.dummy_coupon_partners, book_no int,
  used_on date, holder text, payment_won int)""",
    "dummy_sns_weekly": """(week_no int, week_start date, period text, channel text, posts int, dialect_posts int,
  views int, dialect_views int, likes int, comments int, saves int, shares int, dialect_shares int,
  follower_gain int, followers_end int, primary key (week_no, channel))""",
    "dummy_sns_funnel": """(row_no int primary key, stage text, metric text, value numeric, unit text, period text, note text)""",
    "dummy_stay_verifications": """(app_id text primary key, applied_on date, region text, stay_from date, nights int, stay_gu text,
  receipt_won int, status text, reject_reason text, reward_won int, pickup_place text, paid_on date)""",
    "dummy_stamp_daily": """(day text primary key, date date, allocated int, carried_in int, distributed int, left_end int,
  completed int, handfan_given int, handfan_closed_at text, fan_given int, fan_closed_at text, couponbook_given int,
  raffle_qr_shown int, raffle_form_responses int, raffle_not_applied int)""",
    "dummy_stamp_bundles": """(day text, kind text, item text, count int, primary key (day, kind, item))""",
    "dummy_program_records": """(program text, prog_type text, day text, slot text, participants int, teams int,
  capacity int, wait_min int, note text, primary key (program, day, slot))""",
    "dummy_datalab": """(date date, day text, period text, area text, residence text, visitors int,
  primary key (date, residence))""",
}
DATA = {
    "dummy_booths": (["booth_id", "zone", "grp", "name", "menu", "price_won", "service_min", "service_note", "popularity", "source"],
                     [(b["id"], b["zone"], b["group"], b["name"], b["menu"], b["price"], b["svc"], b["why"], b["pop"], b["src"]) for b in booths]),
    "dummy_queue_snapshots": (["booth_id", "day", "time", "band", "busy_ratio", "queue_teams", "wait_min", "flag"], queue_rows),
    "dummy_votes": (["round", "match_no", "daegu_side", "other_side"], votes),
    "dummy_survey": (["resp_no", "region", "age_group", "companion", "channel", "visit_days", "stay", "dialect_awareness"], survey),
    "dummy_booth_sales": (["booth_id", "day", "date", "sales_won", "orders", "fee_won"], sales_rows),
    "dummy_crowd": (["day", "date", "hour", "people_in_venue", "peak_estimate", "note"], crowd_rows),
    "dummy_safety_staff": (["day", "shift", "zone", "safety_staff", "guide_staff", "cost_note"], staff_rows),
    "dummy_budget_lines": (["line_no", "item", "category", "unit_cost_man", "qty", "unit", "days", "amount_man", "basis", "label"], budget_rows),
    "dummy_incidents": (["incident_id", "day", "time", "category", "type", "zone", "status"], inc_rows),
    "dummy_live_events": (["event_id", "day", "time", "kind", "description", "data_source", "expected_response"], events),
    "dummy_plan_scenarios": (["scenario_id", "title", "dday", "date", "trigger_info", "changed_key", "before_value", "after_value", "guideline_rule"], plan),
    "dummy_plan_alternatives": (["scenario_id", "alt_no", "action", "cost_change_man", "expected_effect", "recommended"],
                                [(a, b, c, d, e, "true" if f else "false") for a, b, c, d, e, f in alts]),
    "dummy_actuals": (["metric", "day", "forecast", "actual", "unit", "note"], act),
    "dummy_goods_items": (["goods_code", "item", "line", "designs", "maker_type", "moq", "order_unit", "shipping_won",
                           "free_shipping_over_won", "sale_price_won", "basis", "spare_ratio"], goods_rows),
    "dummy_goods_price_tiers": (["goods_code", "tier_min_qty", "unit_price_won", "status"], GOODS_TIERS),
    "dummy_spend_actuals": (["line_no", "item", "category", "plan_amount_man", "actual_qty", "unit", "actual_unit_cost_man",
                             "actual_days", "actual_amount_man", "diff_man", "reason"], spend_rows),
    "dummy_goods_actuals": (["goods_code", "item", "line", "designs", "order_qty_per_design", "order_qty_total", "unit_price_won",
                             "spend_won", "shipping_won", "defect_qty", "out_fri", "out_sat", "out_sun", "out_total", "leftover",
                             "revenue_won", "sold_out", "note"], goods_act_rows),
    "dummy_post_survey": (["resp_no", "answered_on", "region", "visit_days", "visit_day_count", "main_purpose", "stay_nights",
                           "stay_gu", "hours_in_venue", "spend_food_won", "spend_goods_won", "spend_flea_won",
                           "spend_out_stay_won", "spend_out_food_won", "spend_out_shop_won", "spend_out_tour_won",
                           "spend_out_transport_won", "party_size", "other_places", "stamp_completed", "coupon_use",
                           "coupon_place_type", "sat_total", "sat_debate", "sat_10mi", "sat_flea", "revisit", "recommend",
                           "dialect_awareness", "inconvenience"],
                          [r[:19] + ("true" if r[19] else "false",) + r[20:] for r in post_rows]),
    "dummy_vendor_survey": (["resp_id", "answered_on", "zone", "grp", "vendor_name", "booth_ids", "booth_count", "actual_sales_won",
                             "sales_feel", "prep_vs_sales", "sold_out_at", "busiest_at", "max_queue_teams", "stamp_done",
                             "stamp_reaction", "sat_booth", "sat_power", "sat_guide", "sat_settlement", "store_visits_after",
                             "next_year", "improvement"], vendor_rows),
    "dummy_stamp_survey": (["resp_no", "day", "date", "exchanged_at", "order_of_day", "item_received", "region", "sat_10mi",
                            "sat_7gu", "sat_flea", "sat_program", "best_content", "sat_total", "stay_today",
                            "contact_agree", "contact_channel"], [r[:10] + r[11:] for r in stamp_rows]),   # 토론 칸(10번째)은 넣지 않음
    "dummy_entry_counts": (["day", "date", "hour", "gate", "entries", "gate_note"], entry_rows),
    "dummy_coupon_partners": (["coupon_id", "partner_name", "partner_type", "benefit_won", "valid_until", "basis"], coupon_rows),
    "dummy_coupon_uses": (["use_id", "coupon_id", "book_no", "used_on", "holder", "payment_won"], use_rows),
    "dummy_sns_weekly": (["week_no", "week_start", "period", "channel", "posts", "dialect_posts", "views", "dialect_views",
                          "likes", "comments", "saves", "shares", "dialect_shares", "follower_gain", "followers_end"], sns_rows),
    "dummy_sns_funnel": (["row_no", "stage", "metric", "value", "unit", "period", "note"], funnel_rows),
    "dummy_stay_verifications": (["app_id", "applied_on", "region", "stay_from", "nights", "stay_gu", "receipt_won", "status",
                                  "reject_reason", "reward_won", "pickup_place", "paid_on"], stay_rows),
    "dummy_stamp_daily": (["day", "date", "allocated", "carried_in", "distributed", "left_end", "completed", "handfan_given",
                           "handfan_closed_at", "fan_given", "fan_closed_at", "couponbook_given", "raffle_qr_shown",
                           "raffle_form_responses", "raffle_not_applied"], stamp_daily_rows),
    "dummy_stamp_bundles": (["day", "kind", "item", "count"], stamp_bundle_rows),
    "dummy_program_records": (["program", "prog_type", "day", "slot", "participants", "teams", "capacity", "wait_min", "note"],
                              prog_rows),
    "dummy_datalab": (["date", "day", "period", "area", "residence", "visitors"], dl_rows),
}
FILES = {
    "dummy_visitor_seed.sql": ("축제 방문객용 웹페이지 (부스·메뉴, 음식 부스 대기, 토론 투표, 사전 설문)",
                               ["dummy_booths", "dummy_queue_snapshots", "dummy_votes", "dummy_survey"]),
    "dummy_planning_seed.sql": ("축제 기획 웹페이지 (매출, 인원, 인력, 사업비, 민원, 사건, 개최 전 시나리오, 운영실적(참고용), 굿즈 단가, 2026 실제 집행·사후 설문·참가 업소 설문·스탬프 교환 설문·입구 계수·쿠폰북·SNS·숙박 인증·스탬프 북·부대 프로그램·데이터랩)",
                                ["dummy_booth_sales", "dummy_crowd", "dummy_safety_staff", "dummy_budget_lines", "dummy_incidents",
                                 "dummy_live_events", "dummy_plan_scenarios", "dummy_plan_alternatives", "dummy_actuals",
                                 "dummy_goods_items", "dummy_goods_price_tiers", "dummy_spend_actuals", "dummy_goods_actuals",
                                 "dummy_post_survey", "dummy_vendor_survey", "dummy_stamp_survey", "dummy_entry_counts",
                                 "dummy_coupon_partners", "dummy_coupon_uses", "dummy_sns_weekly", "dummy_sns_funnel",
                                 "dummy_stay_verifications", "dummy_stamp_daily", "dummy_stamp_bundles",
                                 "dummy_program_records", "dummy_datalab"]),
}
here = os.path.dirname(os.path.abspath(__file__))
for fname, (title, tables) in FILES.items():
    OUT = []
    arr = ", ".join(f"'{t}'" for t in tables)
    OUT.append(f"""-- 대사투 더미 데이터: {title}
-- 더미생성.py로 생성. 손으로 고치지 말고 스크립트를 고쳐 다시 생성한다.
-- 전부 [가정] 더미: 시험판·시연용이며 실제 값이 아니다. 예측모델(forecast_*) 표와 별개.
begin;
drop table if exists {", ".join("public." + t for t in tables)} cascade;
""")
    for t in tables:
        OUT.append(f"create table public.{t} {DDL[t]};")
    OUT.append("")
    for t in tables:
        cols, rows = DATA[t]
        for i in range(0, len(rows), 500):
            ins(t, cols, rows[i:i + 500])
    OUT.append(f"""-- 권한: Supabase는 public 표를 API로 열어 두므로 RLS를 켜고 service_role만 읽고 쓰게 한다 (예측모델 forecast_*와 같은 방식).
do $$
declare t text;
begin
  foreach t in array array[{arr}] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select, insert, update, delete on public.%I to service_role', t);
  end loop;
end $$;

-- (선택) 웹페이지에서 로그인 없이 읽게 하려면 아래 주석을 풀어 실행한다. 공개해도 되는지 먼저 확인.
-- do $$ declare t text; begin
--   foreach t in array array[{arr}] loop
--     execute format('grant select on public.%I to anon, authenticated', t);
--     execute format('create policy "public read" on public.%I for select to anon, authenticated using (true)', t);
--   end loop; end $$;

commit;
""")
    sql = "\n".join(OUT).replace("'true'", "true").replace("'false'", "false")
    with open(os.path.join(here, fname), "w", encoding="utf-8") as f:
        f.write(sql)

print("부스", len(booths), "| 매출", len(sales_rows), "| 대기", len(queue_rows), "| 인원", len(crowd_rows),
      "| 인력", len(staff_rows), "| 예산", len(budget_rows), "총", round(sub * 1.1), "만원 | 로그", len(inc_rows),
      "| 설문", len(survey), "| 안내 문구 스냅샷", sum(1 for r in queue_rows if r[7]))
print("실제 집행 합계", act_sub, "만원 (계획", plan_total, ") | 굿즈 집행", round(goods_spend_won / 10000), "만원 | 굿즈 매출",
      sum(r[15] or 0 for r in goods_act_rows))
print("음식 매출 합계", round(sum(r[3] for r in sales_rows if not r[0].startswith('p'))), "플리마켓", round(sum(r[3] for r in sales_rows if r[0].startswith('p'))))
