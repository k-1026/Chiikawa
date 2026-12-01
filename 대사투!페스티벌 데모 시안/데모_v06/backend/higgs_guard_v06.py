"""claude -p 의 PreToolUse 훅. 승인한 도구와 입력이 완전히 같을 때, 한 번만 허용한다.
claude 에는 다른 허용 규칙을 주지 않는다. 그래서 이 훅이 실행되지 못하면 도구도 실행되지 않는다.
허용할 때만 표시 파일을 만든다. 부른 쪽은 이 파일로 도구가 실행됐을 수 있는지 안다."""
import json
import os
import sys
from pathlib import Path


def _without_note(value):
    """맨 바깥의 user_intent(부르는 이유를 적은 글)만 뺀다. 생성 내용에는 쓰이지 않는 칸이다."""
    if isinstance(value, dict) and isinstance(value.get('user_intent'), str):
        return {k: v for k, v in value.items() if k != 'user_intent'}
    return value


def decide(spec, event, mark):
    """(허용 여부, 이유)."""
    if event.get('tool_name') != spec['tool'] or _without_note(event.get('tool_input')) != spec['input']:
        return False, '승인한 도구나 입력이 아닙니다.'
    try:
        os.close(os.open(mark, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        return False, '승인한 호출은 한 번만 할 수 있습니다.'
    return True, '승인한 호출입니다.'


def main(spec_path):
    spec = json.loads(Path(spec_path).read_text(encoding='utf-8'))
    allowed, reason = decide(spec, json.load(sys.stdin), Path(spec_path + '.used'))
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'allow' if allowed else 'deny',
                                             'permissionDecisionReason': reason}}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main(sys.argv[1])
    except BaseException:
        sys.exit(2)   # 훅에서 2 는 '막기'다. 다른 오류 코드는 막지 못한다.
