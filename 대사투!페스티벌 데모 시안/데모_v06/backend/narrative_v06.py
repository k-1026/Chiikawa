"""고정 양식의 장별 '설명 글'을 AI(Gemini)가 쓴다.
- 근거: 담당자가 저장한 조건, 기획안 항목, 고정 배치 정보, 팀 조사 근거, 선택한 굿즈 시안. 그 밖의 사실·수치·기관명은 만들지 않는다.
- 무료 한도를 아끼려고 장을 몇 개씩 묶어 부른다. 한 장만 다시 쓰면 1번 부른다."""
import json
import os
import re
from pathlib import Path

from plan_schema_v06 import FIXED, TEMPLATE, NARRATIVE_CHAPTERS, NARR_MAX, apply_fixed, normalize_plan, condition_values

# 장 키: (묶음 번호, 목표 글자 수, 써야 할 내용)
GUIDE = {
    'overview': (1, 800, '어떤 축제를 왜, 누구를 위해, 어떻게 여는지 한 쪽으로 요약. □ 추진 개요 / □ 핵심 운영 방향 / □ 담당자 확인 요청'),
    'background': (1, 1200, '□ 현황(조사 근거를 자료 종류와 함께 인용) / □ 문제 / □ 이 축제가 필요한 이유'),
    'purpose': (1, 1300, '□ 올해 컨셉의 의미와 적용 방식 / □ 목표와 우선순위 / □ 대상별 기대 경험 / □ 차별화 전략'),
    'outline': (1, 700, '□ 기간 / □ 장소(왜 이 장소를 이 구성으로 쓰는지) / □ 규모와 운영 시간 원칙'),
    'programs': (2, 3600, '프로그램마다 □ 이름을 만들고 ○ 추진 취지, ○ 진행 순서, ○ 시간·장소, ○ 참여 방법, ○ 운영 인력·준비물, ○ 우천·폭염 대안을 모두 쓴다. 마지막에 □ 일자별 운영 흐름'),
    'space': (3, 1300, '□ 공간 구성 원칙 / □ 방문객 동선(출입로부터 순서대로) / □ 구역별 운영 방식(구역마다 ○) / □ 편의·안전 시설 이용 안내'),
    'organization': (3, 1200, '□ 추진 체계와 의사 결정 / □ 협력 방식 / □ 단계별 준비 / □ 보고와 기록'),
    'promotion': (3, 1300, '□ 홍보 방향과 핵심 메시지 / □ 대상별 접근 / □ 시기별 전략 / □ 마스코트·사투리 표현 활용 원칙 / □ 확인 방법'),
    'safety': (4, 2200, '□ 안전 운영 원칙 / □ 인파 관리 / □ 폭염(공공데이터에 날씨 관측값이 있으면 첫 ○ 에서 "기상청 관측 기준"이라고 밝히고 연도별 가장 높은 기온과 33℃ 이상인 날 수를 값 그대로 인용한 뒤 대책의 근거로 삼는다) / □ 우천·강풍 / □ 응급·화재 / □ 비상 연락과 중단 결정'),
    'budget': (4, 1000, '□ 예산 편성 방향 / □ 주요 항목의 편성 이유 / □ 근거 확보와 변경 관리. 금액은 주어진 값만 쓴다'),
    'effects': (4, 900, '□ 기대하는 변화(방문객·지역 상권·사투리 인식) / □ 측정과 활용. 달성했다고 단정하지 않는다'),
    'goods': (4, 900, '□ 컨셉과 굿즈의 연결 / □ 선택 품목과 선정 이유 / □ 제작·검수 방식 / □ 현장 운영과 결과 기록. 선택한 시안이 없으면 선정 기준만 쓴다'),
}

def _instructions():
    text = (Path(__file__).resolve().parent.parent / 'ai_v06' / '정의' / 'narrative_writer.md').read_text(encoding='utf-8')
    return text.split('\n---\n', 1)[1].strip()


SYSTEM = _instructions()


def facts(plan, conditions, goods):
    f = apply_fixed(normalize_plan(plan))
    values = {TEMPLATE['labels'].get(k, k): f[k] for s in TEMPLATE['sections'] for k in s['fields'] if f.get(k)}
    import public_data_v06 as PD
    return {
        '공공데이터': PD.summary_for_ai(f.get('public')),
        'conditions(저장한 조건)': conditions or {},
        '조건에서 확정된 값': condition_values(conditions),
        '기획안 항목': values,
        '배치 구역': FIXED['map']['zones'][1:],
        '편의시설': [r[1] for r in FIXED['map']['facilities'][1:]],
        '팀 조사 근거': FIXED['form']['evidence'][1:],
        '위험 대응 기준': FIXED['form']['risks'][1:],
        '선택한 굿즈 시안': [{'품목': g['item_name'], '시안 컨셉': g.get('concept'), '캐릭터': g.get('who_txt'), '포즈': g.get('pose_txt'), '규격(제안)': g.get('spec')} for g in (goods or [])[:3]],
    }


def _core():
    import sys
    from pathlib import Path
    folder = str(Path(__file__).resolve().parent.parent / 'ai_v06')
    if folder not in sys.path:
        sys.path.append(folder)
    from agent_core import models, parallel
    return models, parallel


def _call(prompt, system):
    models, _ = _core()   # 혼잡(503)·한도(429)·일시 오류의 재시도는 연결부가 한다
    return models.default_model().ask(prompt, system=system, temperature=0.4, json_mode=True, max_tokens=16000)


def _parse(raw):
    t = re.sub(r'^```(?:json)?|```$', '', raw.strip(), flags=re.M).strip()
    a, b = t.find('{'), t.rfind('}')
    if a < 0 or b < 0:
        raise ValueError('AI 응답에서 글을 찾지 못했습니다.')
    return json.loads(t[a:b + 1], strict=False)


def _as_text(value):
    if isinstance(value, list):
        value = '\n'.join(str(v) for v in value)
    return str(value or '').replace('**', '').strip()[:NARR_MAX]


def groups(keys):
    out = {}
    for key, _ in NARRATIVE_CHAPTERS:
        if key in keys:
            out.setdefault(GUIDE[key][0], []).append(key)
    return [out[g] for g in sorted(out)]


KEEP = 0.7   # 고친 글이 처음 글의 이 비율보다 짧으면 처음 글을 남긴다


def _revised(first, text):
    result = _parse(text)
    new = {k: _as_text(result.get(k)) for k in first if _as_text(result.get(k))}
    if not new:
        raise ValueError('고친 글에 장이 없습니다')
    return {k: new[k] if k in new and len(new[k]) >= len(v) * KEEP else v for k, v in first.items()}


SHORT = 0.75   # 목표의 이 비율보다 짧으면 한 번 더 보강한다


def _expand(data, keys, drafts, call):
    titles = dict(NARRATIVE_CHAPTERS)
    ask = '\n\n'.join('- %s (%s): 지금 %d자 → %d자 이상으로 보강. 써야 할 내용: %s\n[지금 글]\n%s' % (k, titles[k], len(drafts[k]), GUIDE[k][1], GUIDE[k][2], drafts[k]) for k in keys)
    return _parse(call('## 자료\n%s\n\n## 보강할 장\n아래 글의 구조와 사실을 유지하면서, 각 ○ 의 이유·실행 방법·확인 방법을 구체적으로 늘리고 빠진 항목을 더한다. 같은 말을 반복하지 않고 새 사실·수치·기관명을 만들지 않는다. 각 장의 전체 글을 다시 준다.\n%s' % (data, ask), SYSTEM))


def write(plan, conditions, goods, keys, call=_call, choice=None):
    """keys 에 있는 장의 설명 글을 {키: 글}로 돌려준다. choice 는 화면에서 고른 모델."""
    if choice:
        def call(prompt, system):
            return choice.writer.ask(prompt, system=system, json_mode=True, max_tokens=16000)
    titles = dict(NARRATIVE_CHAPTERS)
    data = json.dumps(facts(plan, conditions, goods), ensure_ascii=False)
    def write_group(group):
        ask = '\n'.join('- %s (%s, 약 %d자): %s' % (k, titles[k], GUIDE[k][1], GUIDE[k][2]) for k in group)
        result = _parse(call('## 자료\n%s\n\n## 이번에 쓸 장\n%s' % (data, ask), SYSTEM))
        drafts = {k: _as_text(result.get(k)) for k in group if _as_text(result.get(k))}
        short = [k for k, v in drafts.items() if len(v) < GUIDE[k][1] * SHORT]
        if short:
            try:
                longer = _expand(data, short, drafts, call)
                drafts.update({k: _as_text(longer.get(k)) for k in short if len(_as_text(longer.get(k))) > len(drafts[k])})
            except Exception:
                pass   # 보강에 실패해도 먼저 쓴 글은 남긴다
        return drafts

    # 장 묶음끼리는 서로의 글이 필요 없으므로 동시에 쓴다. 일부가 실패해도 성공한 장은 돌려준다.
    _, parallel = _core()
    results = parallel.run_all([(lambda g=g: write_group(g)) for g in groups(set(keys))])
    out, errors = {}, []
    for ok, value in results:
        if ok:
            out.update(value)
        else:
            errors.append(value)
    if errors and not out:
        raise errors[0]
    if choice and out:
        first = out
        out = choice.polish(json.dumps(first, ensure_ascii=False), first, '%s\n\n## 장마다 써야 할 내용\n%s' % (
            data, '\n'.join('- %s (%s): %s' % (k, titles[k], GUIDE[k][2]) for k in first)), SYSTEM,
            lambda text: _revised(first, text), json_mode=True, max_tokens=16000)
    return out
