"""All selected conditions are a prerequisite to any v06 AI planning call."""
import re
LABELS={'year':'개최 연도','host':'주최·주관','concept':'컨셉','programs':'프로그램','scale':'운영 규모 · 예상 관람객','theme':'테마','period':'개최 기간','place':'개최 장소','budget_total':'예산 범위','target':'대상 관람객','goal':'핵심 목표'}
# '모르면 미정 가능' 칸. 화면에서 '미정'을 고르면 아래 값이 저장된다. 그 밖의 칸은 반드시 정해야 한다.
UNDECIDED='미정(담당자 확인 필요)'
UNDECIDABLE=('host','scale','theme','budget_total','target','goal')
UNKNOWN={'미입력','미정','미확정','모름','모르겠어요','선택','선택해 주세요','미선택','tbd','n/a','-'}
def missing_conditions(values):
    values=values if isinstance(values,dict) else {}
    missing=[k for k in LABELS if not (k in UNDECIDABLE and values.get(k)==UNDECIDED) and (not isinstance(values.get(k),str) or not values[k].strip() or values[k].strip().lower() in UNKNOWN or values[k].strip()==UNDECIDED)]
    if 'year' not in missing and not re.fullmatch(r'(?:19|20|21)\d{2}년?',values['year'].strip()):missing.append('year')
    return missing

def require_conditions(values):
    from auth_v06 import Error
    missing=missing_conditions(values)
    if missing:raise Error('조건·기획봇의 조건에서 모든 필수 조건을 입력·저장한 뒤 기획을 시작해 주세요. 확인할 항목: '+', '.join(LABELS[k] for k in missing),409)
