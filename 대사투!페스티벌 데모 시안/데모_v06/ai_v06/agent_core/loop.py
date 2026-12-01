"""에이전트 반복 실행. 모델이 도구를 부르면 우리가 실행해 결과를 돌려주고, 도구 호출이 없으면 끝낸다.

한 번의 답에서 여러 도구를 부르면 '단계(stage)'로 묶는다. 같은 단계끼리는 동시에 실행하고,
앞 단계가 끝난 뒤에 다음 단계를 실행한다. 단계를 정하지 않은 도구는 모두 1단계다.
끝낼 조건은 코드가 정할 수 있다: until(steps) 가 할 일(글)을 돌려주면 그 답을 받지 않고 이어서 시킨다.
실행할 때마다 대화(messages)를 새로 만들므로 에이전트마다 대화가 서로 섞이지 않는다.
"""
from .parallel import run_all

LIMIT_REPLY = '최대 단계 수에 도달해 답을 만들지 못했습니다.'
LAST_TURN = '\n\n[안내] 도구를 더 쓸 수 없다. 지금까지 받은 결과만으로 정해진 형식의 최종 답을 써라. 확인하지 못한 것은 못 찾았다고 적는다.'


def run(model, system, task, tool_specs=(), tool_funcs=None, max_steps=12, stages=None, parallel=False, until=None, **options):
    """{"reply": 마지막 답, "steps": [{"tool","args","result"}], "finished": bool}"""
    tool_funcs, stages = tool_funcs or {}, stages or {}
    messages = [{'role': 'user', 'text': task}]
    steps = []
    for turn in range(max_steps):
        last = turn == max_steps - 1 and max_steps > 1 and bool(tool_specs)
        if last and getattr(model, 'fixed_prefix', False):
            # 앞 대화를 고치면 안 되는 모델: 안내는 대화 끝에 덧붙이고 도구 사용만 막는다
            messages.append({'role': 'user', 'text': LAST_TURN.strip()})
            answer = model.complete(system, messages, list(tool_specs), final=True, **options)
        else:
            answer = model.complete(system + (LAST_TURN if last else ''), messages,
                                    None if last else (list(tool_specs) or None), **options)
        messages.append(answer)
        calls = answer.get('tool_calls') or []
        if not calls:
            todo = until(steps) if until else None
            if not todo:
                return {'reply': answer['text'], 'steps': steps, 'finished': True}
            messages.append({'role': 'user', 'text': todo})
            continue

        outputs = [None] * len(calls)

        def execute(call):
            func = tool_funcs.get(call['name'])
            if not func:
                return '알 수 없는 도구: %s' % call['name']
            return func(**call['args'])

        order = sorted({stages.get(c['name'], 1) for c in calls})
        for stage in order:
            group = [i for i, c in enumerate(calls) if stages.get(c['name'], 1) == stage]
            jobs = [(lambda c=calls[i]: execute(c)) for i in group]
            results = run_all(jobs) if parallel else [r for job in jobs for r in run_all([job])]
            for i, (ok, value) in zip(group, results):
                # 도구 오류는 모델에게 돌려줘 스스로 고치게 한다
                outputs[i] = str(value) if ok else '도구 실행 오류: %s' % value

        for call, out in zip(calls, outputs):
            steps.append({'tool': call['name'], 'args': call['args'], 'result': out})
        messages.append({'role': 'tool', 'results': [
            {'id': c['id'], 'call_id': c.get('call_id'), 'name': c['name'], 'content': o} for c, o in zip(calls, outputs)]})
    return {'reply': LIMIT_REPLY, 'steps': steps, 'finished': False}
