"""기획안의 숫자와 값을 코드로 검사한다. AI 를 부르지 않는다.

- 기준은 담당자가 02 조건 선택에 저장한 값이다. 지침 값을 코드에 박아 두지 않는다.
- 읽을 수 없는 값은 추측하지 않고 '검사 못 함'(skipped)으로 알린다.
- 결과는 '확인 필요' 안내다. 잘못 잡을 수 있으므로 제출을 막지 않는다.
"""
import datetime
import re

from plan_schema_v06 import NARRATIVE_CHAPTERS, TEMPLATE, condition_values, is_blank, schedule_headers

WEEKDAYS = '월화수목금토일'
UNITS = {'억': 100_000_000, '천만': 10_000_000, '백만': 1_000_000, '만': 10_000, '천': 1_000, '': 1}
TOTAL_NAMES = {'합계', '총계', '총액', '계', '총사업비', '사업비합계'}
_NUM = r'\d+(?:,\d{3})*(?:\.\d+)?'
_PART = r'(%s)\s*(억|천\s*만|백\s*만|만|천)?' % _NUM
_AMOUNT = r'(?:%s)\s*(?:억|천\s*만|백\s*만|만|천)?' % _NUM


def _clean(value):
    """[추정] 같은 표시, '약', 괄호 설명, 부가세 안내를 걷어 낸다."""
    t = re.sub(r'\[[^\]]*\]|\([^)]*\)', ' ', str(value or ''))
    return re.sub(r'부가(?:가치)?세\s*(?:별도|포함)|^\s*(?:약|총)\s*', ' ', t).strip()


def parse_won(value, default_unit=''):
    """글 전체가 금액 하나일 때만 원 단위 정수로. 예: '3억 5천만 원', '1,500만원', '200,000'. 아니면 None."""
    t = re.sub(r'\s*원\s*$', '', _clean(value)).strip()
    if not t or not re.fullmatch(r'(?:%s\s*)+' % _AMOUNT, t):
        return None
    parts = re.findall(_PART, t)
    if len(parts) == 1 and not parts[0][1]:
        return round(float(parts[0][0].replace(',', '')) * UNITS[default_unit])
    if any(not u for _, u in parts[:-1]):
        return None  # '3 5억' 같은 모양은 읽지 않는다
    return round(sum(float(n.replace(',', '')) * UNITS[re.sub(r'\s', '', u)] for n, u in parts))


def parse_budget_range(value):
    """('3억 ~ 5억 원' → (3억, 5억)), '5억 원 이내' → (0, 5억), '4억 원' → (4억, 4억). 못 읽으면 None."""
    t = _clean(value)
    capped = bool(re.search(r'(이내|이하|까지)', t))
    t = re.sub(r'(이내|이하|까지|내외|정도|규모)', ' ', t).strip()
    pieces = [p.strip() for p in re.split(r'\s*[~∼–—]\s*|\s+-\s+', t) if p.strip()]
    if len(pieces) == 1:
        v = parse_won(pieces[0])
        return None if v is None or v < 10_000 else ((0, v) if capped else (v, v))
    if len(pieces) != 2:
        return None
    unit = re.search(r'(억|천\s*만|백\s*만|만|천)\s*(?:원)?\s*$', pieces[1])
    shared = re.sub(r'\s', '', unit[1]) if unit else ''
    low, high = parse_won(pieces[0], shared), parse_won(pieces[1])
    if low is None or high is None or high < 10_000 or low > high:
        return None
    return (low, high)


def won(v):
    return '{:,}원'.format(v)


def parse_product(basis):
    """'50,000원 × 20개 × 3회' 처럼 곱셈만으로 된 산출 근거를 계산한다. 다른 말이 섞이면 None."""
    t = _clean(basis)
    factors = [f.strip() for f in re.split(r'\s*[×xX*]\s*', t)]
    if len(factors) < 2:
        return None
    total, money_seen = 1, False
    for f in factors:
        m = re.fullmatch(r'(.*?원)(?:\s*/\s*\S{1,4})?', f)
        if m:
            v = parse_won(m[1])
            if v is None or money_seen:
                return None
            money_seen = True
        else:
            m = re.fullmatch(r'(%s)\s*(?:개|명|회|일|동|부스|식|대|장|건|팀|곳|인|시간|개월|매|벌|세트)?' % _NUM, f)
            if not m:
                return None
            v = float(m[1].replace(',', ''))
        total *= v
    return round(total) if money_seen else None


def _name(value):
    return re.sub(r'[\s*]', '', str(value or ''))


def check_budget(fields, conditions, add, skip):
    rows = [r for r in fields.get('budget_items') or [] if isinstance(r, dict) and any(str(v).strip() for v in r.values())]
    stated = parse_budget_range(fields.get('budget_total'))
    wanted = parse_budget_range(condition_values(conditions).get('budget_total'))
    if stated and wanted and stated != wanted:
        add('budget', '총 사업비', "기획안의 총 사업비 '%s'가 저장한 예산 조건 '%s'과(와) 달라요." % (fields.get('budget_total'), conditions.get('budget_total')))
    if not rows:
        return
    totals = [r for r in rows if _name(r.get('item')) in TOTAL_NAMES]
    parts = [r for r in rows if _name(r.get('item')) not in TOTAL_NAMES and '소계' not in _name(r.get('item'))]
    amounts, unread = [], []
    for r in parts:
        v = parse_won(r.get('amount'))
        if v is None:
            unread.append(str(r.get('item') or '이름 없는 항목'))
        else:
            amounts.append(v)
            calc = parse_product(r.get('basis'))
            if calc is not None and abs(calc - v) > 1:
                add('calc', '예산표 · %s' % (r.get('item') or ''), "산출 근거 '%s'를 계산하면 %s인데, 금액은 %s이에요." % (r.get('basis'), won(calc), won(v)))
    total = sum(amounts)
    if unread:
        skip('예산 합계: 금액을 숫자로 읽을 수 없는 항목 %d개(%s)' % (len(unread), ', '.join(unread[:4])))
    for r in totals:
        v = parse_won(r.get('amount'))
        if v is not None and parts and not unread and abs(v - total) > 1:
            add('sum', '예산표 · %s' % r.get('item'), '적힌 합계는 %s인데 항목을 더하면 %s이에요.' % (won(v), won(total)))
    limit = wanted or stated
    if not limit:
        if amounts:
            skip('예산 범위 비교: 총 사업비·예산 조건을 금액 범위로 읽을 수 없어요')
        return
    if total > limit[1]:
        add('range', '예산표', '항목 합계 %s%s이(가) 예산 상한 %s을 넘어요.' % (won(total), ' 이상' if unread else '', won(limit[1])))
    elif amounts and not unread and total < limit[0]:
        add('range', '예산표', '항목 합계 %s이(가) 예산 하한 %s보다 적어요.' % (won(total), won(limit[0])))


def _event_dates(period):
    """개최 기간의 날짜 목록. 연도까지 알 수 있을 때만."""
    year = re.search(r'20\d{2}', str(period or ''))
    days = schedule_headers(period)
    if not year or not all('/' in d for d in days):
        return []
    out = []
    for d in days:
        month, day = map(int, re.match(r'(\d+)/(\d+)', d).groups())
        out.append(datetime.date(int(year[0]), month, day))
    return out


def _places(value):
    return re.sub(r'\s|대구(?:광역시)?|일원|일대', '', str(value or ''))


def check_conditions(fields, conditions, add):
    """기획안 항목이 저장한 조건과 같은지."""
    for key, value in condition_values(conditions).items():
        if key in ('budget_total',) or is_blank(fields.get(key)):
            continue
        mine = str(fields.get(key))
        if key == 'period':
            a, b = _event_dates(mine), _event_dates(value)
            same = a == b if a and b else _name(mine) in _name(value) or _name(value) in _name(mine)
        elif key == 'place':
            same = _places(mine) in _places(value) or _places(value) in _places(mine)
        elif key == 'visitors':
            a, b = _people(mine), _people(value)
            same = not a or not b or a[0] == b[0]
        else:
            same = _name(mine) in _name(value) or _name(value) in _name(mine)
        if not same:
            add('condition', TEMPLATE['labels'].get(key, key), "기획안에는 '%s', 저장한 조건은 '%s'이에요." % (mine[:80], value[:80]))


def _people(text):
    out = []
    for n, unit in re.findall(r'(%s)\s*(만|천)?\s*(?:여\s*)?명' % _NUM, str(text or '')):
        out.append(round(float(n.replace(',', '')) * UNITS[unit]))
    return out


def _texts(fields):
    """(위치 이름, 글) 목록: 설명 글과 글로 된 항목."""
    titles = dict(NARRATIVE_CHAPTERS)
    for key, value in (fields.get('narr') or {}).items():
        yield '설명 글 · ' + titles.get(key, key), value
    for key, value in fields.items():
        if key in ('narr', 'public', 'missing', '_searches'):
            continue
        if isinstance(value, str):
            yield TEMPLATE['labels'].get(key, key), value
        elif isinstance(value, list):
            cells = []
            for row in value:
                cells += row.values() if isinstance(row, dict) else row if isinstance(row, list) else [row]
            yield TEMPLATE['labels'].get(key, key), '\n'.join(str(c) for c in cells)


def check_text(fields, conditions, add):
    """본문에 적힌 개최 날짜·요일·예상 관람객이 조건과 맞는지."""
    values = condition_values(conditions)
    period = values.get('period') or fields.get('period')
    dates = _event_dates(period)
    year = dates[0].year if dates else None
    wanted_people = _people(values.get('visitors'))
    # '년' 뒤에는 '월'이나 '/'가 와야 날짜다. '2024년 32.8℃' 같은 기온은 날짜가 아니다. 숫자만 쓸 때는 앞뒤 구분 기호가 같아야 한다.
    full = re.compile(r'(20\d{2})\s*(?:년\s*(\d{1,2})\s*(?:월|/)|([-./])\s*(\d{1,2})\s*\3)\s*(\d{1,2})\s*일?(?:\s*\(([월화수목금토일])(?:요일)?\))?')
    short = re.compile(r'(?<![\d./-])(\d{1,2})\s*(?:/|월\s*)(\d{1,2})\s*일?\s*\(([월화수목금토일])(?:요일)?\)')
    for where, text in _texts(fields):
        for line in str(text).split('\n'):
            seen = []
            for m in full.finditer(line):
                try:
                    d = datetime.date(int(m[1]), int(m[2] or m[4]), int(m[5]))
                except ValueError:
                    add('date', where, "없는 날짜예요: '%s'" % m[0])
                    continue
                seen.append(d)
                if m[6] and WEEKDAYS[d.weekday()] != m[6]:
                    add('weekday', where, "'%s'의 요일은 %s요일이에요." % (m[0], WEEKDAYS[d.weekday()]))
            rest = full.sub(' ', line)  # 연도 없이 요일과 함께 적은 날짜는 개최 연도로 본다
            for m in short.finditer(rest):
                if not year:
                    break
                try:
                    d = datetime.date(year, int(m[1]), int(m[2]))
                except ValueError:
                    continue
                if WEEKDAYS[d.weekday()] != m[3]:
                    add('weekday', where, "'%s'은(는) %d년 기준 %s요일이에요." % (m[0], year, WEEKDAYS[d.weekday()]))
            # 지난해 자료 인용이나 준비 일정은 건드리지 않도록 '개최·행사·축제 기간'을 적은 줄만 본다
            if dates and re.search(r'(개최|행사|축제)\s*(기간|일자|일시)', line):
                outside = [d for d in seen if d.year == year and d not in dates]
                if outside:
                    add('period', where, '개최 기간으로 적은 날짜 %s이(가) 저장한 기간 밖이에요.' % ', '.join(map(str, outside)))
            if wanted_people and re.search(r'예상\s*(관람객|방문객)', line) and not re.search(r'순간|동시|최대\s*인원', line):
                found = _people(line)
                if found and wanted_people[0] not in found:
                    add('people', where, '예상 관람객이 %s명으로 적혀 있어요. 저장한 조건은 %s명이에요.' % (format(found[0], ','), format(wanted_people[0], ',')))


def check_schedule(fields, add):
    rows = [r for r in fields.get('schedule') or [] if isinstance(r, list) and len(r) > 1]
    if not rows:
        return
    headers = schedule_headers(fields.get('period'))
    for i, name in enumerate(headers, 1):
        if all(i >= len(r) or not str(r[i]).strip() for r in rows):
            add('schedule', '일정표', '%s 칸이 모두 비어 있어요. 개최 기간(%d일)에 맞게 채워 주세요.' % (name, len(headers)))


def run(fields, conditions):
    """{"findings": [{"kind","where","message"}], "skipped": [검사 못 한 이유]}"""
    findings, skipped = [], []

    def add(kind, where, message):
        item = {'kind': kind, 'where': where, 'message': message}
        if item not in findings:
            findings.append(item)

    conditions = conditions if isinstance(conditions, dict) else {}
    check_conditions(fields, conditions, add)
    check_budget(fields, conditions, add, skipped.append)
    check_text(fields, conditions, add)
    check_schedule(fields, add)
    return {'findings': findings[:40], 'skipped': skipped[:10]}
