"""정의/*.md 를 읽는다. 머리말(--- 사이의 key: value)에 이름·설명·도구·단계를, 본문에 그 에이전트의 지침을 적는다."""
from pathlib import Path

from . import loop


def parse(text):
    lines = text.replace('\r\n', '\n').split('\n')
    if not lines or lines[0].strip() != '---':
        raise ValueError('머리말이 없습니다.')
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')
    meta = {}
    for line in lines[1:end]:
        if ':' in line:
            key, value = line.split(':', 1)
            meta[key.strip()] = value.strip()
    return meta, '\n'.join(lines[end + 1:]).strip()


def load(folder, known_tools=None):
    """{이름: {"name","description","kind","tools","stage","prompt"}}"""
    agents = {}
    for path in sorted(Path(folder).glob('*.md')):
        meta, body = parse(path.read_text(encoding='utf-8'))
        tools = [t.strip() for t in meta.get('tools', '').split(',') if t.strip()]
        if known_tools is not None:
            unknown = [t for t in tools if t not in known_tools]
            if unknown:
                raise ValueError('%s: 없는 도구 %s' % (path.name, unknown))
        if not meta.get('name') or not body:
            raise ValueError('%s: name 또는 지침 본문이 없습니다.' % path.name)
        agents[meta['name']] = {'name': meta['name'], 'description': meta.get('description', ''),
                                'kind': meta.get('kind', 'single'), 'tools': tools,
                                'stage': int(meta.get('stage') or 1), 'prompt': body}
    return agents


def run_agent(agent, task, model, specs, funcs, max_steps=12, **options):
    """에이전트 하나를 자기 지침·자기 도구·새 대화로 실행한다. 정의에 없는 도구는 넘겨받지 못한다."""
    return loop.run(model, agent['prompt'], task, [specs[t] for t in agent['tools']],
                    {t: funcs[t] for t in agent['tools']}, max_steps=max_steps, **options)
