"""오케스트레이터: 요청을 다시 써서 서브에이전트에게 지시하고 보고를 모아 답한다.
실행 기반은 agent_core (직접 구현). 에이전트마다 정의/<이름>.md 의 자기 지침·자기 도구를 쓰고,
호출할 때마다 새 대화로 실행한다. 같은 단계의 서브에이전트는 동시에 실행한다."""
import re
import threading
from pathlib import Path

from agent_core import agents as agent_defs
from agent_core import loop, models
from tool import TOOL_FUNCS, TOOL_SPECS  # tool 이 config(환경변수·자료 경로)를 먼저 준비한다

HERE = Path(__file__).resolve().parent
DEFS = agent_defs.load(HERE / '정의', known_tools=set(TOOL_SPECS))
AGENTS = {n: a for n, a in DEFS.items() if a['kind'] == 'sub'}
SYSTEM_PROMPT = DEFS['orchestrator']['prompt']
MODEL = models.default_model()


STATUS = re.compile(r'상태[\s*]*[:：][\s*]*(일부 못 찾음|못 찾음|완료)')
FAILED = '실패'
UNKNOWN_STATUS = '확인 안 됨'   # 보고 양식의 상태 줄이 없는 답


def failure_report(reason):
    """끝내지 못한 서브에이전트의 결과가 정상 보고처럼 넘어가지 않게 같은 양식의 실패 보고를 만든다."""
    return '## 보고\n- 상태: %s\n- 답: 없음\n- 못 찾은 것: 지시받은 내용 전부 (%s)\n- 근거: 없음' % (FAILED, reason)


def report_status(report):
    found = STATUS.search(report)
    return found.group(1) if found else UNKNOWN_STATUS


def run_subagent(name, instruction, record=None, model=None):
    """서브에이전트 하나를 실행하고 보고를 돌려준다. record(dict) 로 호출 기록을 넘긴다. model 이 없으면 기본 모델."""
    searches = []

    def recorder(tool_name):
        def call(**kw):
            searches.append('%s: %s' % (tool_name, next(iter(kw.values()), '')))
            return TOOL_FUNCS[tool_name](**kw)
        return call

    def keep(report, status):
        if record is not None:
            record({'agent': name, 'instruction': instruction, 'searches': searches, 'report': report, 'status': status})
        return report

    model = model or MODEL
    if callable(getattr(model, 'helper', None)):
        model = model.helper()   # 내 Claude 구독: 보조 AI 는 더 빠른 모델로(최종 답은 고른 모델)
    try:
        result = agent_defs.run_agent(AGENTS[name], instruction, model, TOOL_SPECS,
                                      {t: recorder(t) for t in AGENTS[name]['tools']})
    except Exception as e:
        return keep(failure_report('실행 오류 %s' % type(e).__name__), FAILED)
    if not result['finished']:
        return keep(failure_report('실행 한도에 걸림'), FAILED)
    if not result['reply'].strip():
        return keep(failure_report('빈 답'), FAILED)
    return keep(result['reply'], report_status(result['reply']))


def _spec(name):
    return {'name': 'ask_' + name, 'description': AGENTS[name]['description'],
            'parameters': {'type': 'object', 'required': ['instruction'], 'properties': {'instruction': {
                'type': 'string', 'description': '사용자 질문을 그대로 옮기지 말고, 이 서브에이전트가 찾을 내용 하나를 구체적인 지시문으로 다시 쓴 것'}}}}


def run(message, extra_system='', only=None, max_steps=8, model=None):
    """{"reply", "steps"}. only 를 주면 그 이름의 서브에이전트만 부를 수 있다(첨부 파일이 있을 때 웹 검색 차단 등).
    model 은 이번 요청에서만 쓴다. 전역 값을 바꾸지 않아 동시에 쓰는 사람끼리 섞이지 않는다."""
    model = model or MODEL
    names = [n for n in AGENTS if only is None or n in only]
    records, lock = [], threading.Lock()

    def record(item):
        with lock:
            records.append(item)

    def blocked(name):
        """선행 조건(after)을 지키지 못하면 이유를 돌려준다. 같은 답에서 함께 불러도 앞 단계가 먼저 끝난다."""
        before = AGENTS[name]['after']
        if not before:
            return None
        with lock:
            if any(r['agent'] == before and r['status'] != '완료' for r in records):
                return None
        return '실행하지 않았습니다: %s 는 %s 가 끝까지 찾지 못했다고 보고한 뒤에만 부를 수 있습니다.' % (name, before)

    def ask(instruction, name):
        return blocked(name) or run_subagent(name, instruction, record, model)

    funcs = {'ask_' + n: (lambda instruction, n=n: ask(instruction, n)) for n in names}
    result = loop.run(model, SYSTEM_PROMPT + extra_system, message, [_spec(n) for n in names], funcs,
                      max_steps=max_steps, stages={'ask_' + n: AGENTS[n]['stage'] for n in names}, parallel=True)
    if not result['finished']:
        raise RuntimeError(result['reply'])
    return {'reply': result['reply'], 'steps': records}


def handle_message(message: str) -> dict:
    """질문 하나를 처리하고, 최종 응답과 이번 턴의 서브에이전트 호출 기록을 반환한다."""
    return run(message)


if __name__ == '__main__':
    import sys
    r = handle_message(sys.argv[1])
    for s in r['steps']:
        print('\n[서브에이전트 %s] 지시: %s\n  도구: %s' % (s['agent'], s['instruction'], s['searches']))
    print('\n== 답변 ==\n' + r['reply'])
