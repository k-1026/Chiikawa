"""오케스트레이터: 요청을 다시 써서 서브에이전트에게 지시하고 보고를 모아 답한다.
실행 기반은 agent_core (직접 구현). 에이전트마다 정의/<이름>.md 의 자기 지침·자기 도구를 쓰고,
호출할 때마다 새 대화로 실행한다. 같은 단계의 서브에이전트는 동시에 실행한다."""
import threading
from pathlib import Path

from agent_core import agents as agent_defs
from agent_core import loop, models
from config import GEMINI_API_KEY, GEMINI_MODEL
from tool import TOOL_FUNCS, TOOL_SPECS

HERE = Path(__file__).resolve().parent
DEFS = agent_defs.load(HERE / '정의', known_tools=set(TOOL_SPECS))
AGENTS = {n: a for n, a in DEFS.items() if a['kind'] == 'sub'}
SYSTEM_PROMPT = DEFS['orchestrator']['prompt']
MODEL = models.GeminiModel(GEMINI_API_KEY, GEMINI_MODEL)


def run_subagent(name, instruction, record=None):
    """서브에이전트 하나를 실행하고 보고를 돌려준다. record(dict) 로 호출 기록을 넘긴다."""
    searches = []

    def recorder(tool_name):
        def call(**kw):
            searches.append('%s: %s' % (tool_name, next(iter(kw.values()), '')))
            return TOOL_FUNCS[tool_name](**kw)
        return call

    result = agent_defs.run_agent(AGENTS[name], instruction, MODEL, TOOL_SPECS,
                                  {t: recorder(t) for t in AGENTS[name]['tools']})
    if record is not None:
        record({'agent': name, 'instruction': instruction, 'searches': searches, 'report': result['reply']})
    return result['reply']


def _spec(name):
    return {'name': 'ask_' + name, 'description': AGENTS[name]['description'],
            'parameters': {'type': 'object', 'required': ['instruction'], 'properties': {'instruction': {
                'type': 'string', 'description': '사용자 질문을 그대로 옮기지 말고, 이 서브에이전트가 찾을 내용 하나를 구체적인 지시문으로 다시 쓴 것'}}}}


def run(message, extra_system='', only=None, max_steps=8):
    """{"reply", "steps"}. only 를 주면 그 이름의 서브에이전트만 부를 수 있다(첨부 파일이 있을 때 웹 검색 차단 등)."""
    names = [n for n in AGENTS if only is None or n in only]
    records, lock = [], threading.Lock()

    def record(item):
        with lock:
            records.append(item)

    funcs = {'ask_' + n: (lambda instruction, n=n: run_subagent(n, instruction, record)) for n in names}
    result = loop.run(MODEL, SYSTEM_PROMPT + extra_system, message, [_spec(n) for n in names], funcs,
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
