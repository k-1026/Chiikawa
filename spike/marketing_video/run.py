"""시험용 명령줄: analyze → prompt → generate. 저장소 루트에서 실행한다.

    python3 -m spike.marketing_video.run <명령> --run <이름>

돈이 드는 생성 요청은 generate 에 --yes-charge 가 있을 때만 보낸다.
submit.json 이 이중 과금을 막는다. 제출 전에 키와 본문을 쓰고, 한 번 쓴 키와 본문은 바꾸지 않는다.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import uuid
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

from spike.marketing_video import higgs
from spike.marketing_video.analyze import ApiError, ParseError, analyze, parse_timeline, video_id
from spike.marketing_video.prompt import build_prompt, clip_duration, reference_line

HERE = Path(__file__).resolve().parent
RUNS_DIR = HERE / 'runs'
RULES_PATH = HERE / 'character_rules_v01.md'
EXIT_FAILED = 1
EXIT_USAGE = 2
# 힉스필드가 요청을 받아들이지 않았다고 볼 수 있는 상태 코드
REJECTED_HTTP = (400, 401, 403, 422)
REUSED_FILES = ('timeline.json', 'prompt.txt')


class CliError(Exception):
    def __init__(self, message: str, code: int = EXIT_FAILED):
        super().__init__(message)
        self.code = code


def _say(message: str) -> None:
    print(message, flush=True)


def _warn(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _describe(error: Exception) -> str:
    """키나 서명된 주소가 섞일 수 있는 오류 글은 옮기지 않는다."""
    if isinstance(error, (ApiError, higgs.WaitTimeout)):  # 우리가 만든 글 (키는 지워져 있다)
        return str(error)
    if isinstance(error, (OSError, HTTPException)):
        status = getattr(error, 'code', None)
        detail = f' {status}' if isinstance(status, int) else ''
        return f'통신 또는 파일 오류 ({type(error).__name__}{detail})'
    return str(error)


ERRORS = (ApiError, OSError, HTTPException, ValueError)


def _env(env, name: str) -> str:
    return (env.get(name) or '').strip()


def _require(values: dict) -> list:
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise CliError(f"환경변수가 없습니다: {', '.join(missing)}", EXIT_USAGE)
    return list(values.values())


def _write(path: Path, text: str) -> None:
    """중간에 끊겨도 반쪽 파일이 남지 않게 쓴다."""
    part = path.with_name(path.name + '.part')
    part.write_text(text, encoding='utf-8')
    os.replace(part, path)


def _json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def _read(path: Path, hint: str) -> str:
    try:
        return path.read_text(encoding='utf-8')
    except FileNotFoundError:
        raise CliError(f'{path.name} 이 없습니다. {hint}') from None


def _read_timeline(folder: Path) -> dict:
    return parse_timeline(_read(folder / 'timeline.json', '먼저 analyze 명령을 실행하세요.'))


def cmd_analyze(args, folder: Path, ctx) -> int:
    vid = video_id(args.link)
    model = _env(ctx.env, 'GEMINI_VIDEO_MODEL') or _env(ctx.env, 'GEMINI_MODEL')
    key, model = _require({'GEMINI_API_KEY': _env(ctx.env, 'GEMINI_API_KEY'),
                           'GEMINI_VIDEO_MODEL 또는 GEMINI_MODEL': model})
    folder.mkdir(parents=True, exist_ok=True)

    def drop_stale():  # 이전 영상의 결과를 다음 단계가 쓰지 않게 한다
        for name in ('timeline.json', 'prompt.txt'):
            (folder / name).unlink(missing_ok=True)

    try:
        timeline, response = analyze(vid, model, key, fps=args.fps, clip=args.clip, opener=ctx.auth_opener)
    except ParseError as error:
        drop_stale()
        _write(folder / 'response.json', _json_text(error.response))
        raise CliError(f'{error}\n받은 응답은 {folder / "response.json"} 에 저장했습니다.') from None
    drop_stale()
    _write(folder / 'response.json', _json_text(response))
    _write(folder / 'timeline.json', _json_text(timeline))
    _say(f"분석을 저장했습니다: {folder / 'timeline.json'}")
    _say(f"사람 {timeline['people_count']}명, 난이도 {timeline['difficulty']}")
    return 0


def cmd_prompt(args, folder: Path, ctx) -> int:
    text = build_prompt(_read_timeline(folder), RULES_PATH.read_text(encoding='utf-8'))
    _write(folder / 'prompt.txt', text + '\n')
    _say(f"지시문을 저장했습니다: {folder / 'prompt.txt'}")
    _say(f'지시문 글자 수: {len(text)} (제출할 때 이미지-캐릭터 대응 문장이 더 붙습니다)')
    return 0


def _load_submit(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return None
    try:
        saved = json.loads(text)
        key, body, request_id = saved['idempotency_key'], saved['body'], saved['request_id']
        valid = (isinstance(key, str) and key and isinstance(body, dict)
                 and (request_id is None or (isinstance(request_id, str) and request_id)))
    except (ValueError, KeyError, TypeError):
        valid = False
    if not valid:
        raise CliError(f'{path} 을 읽을 수 없습니다. 이미 제출했을 수 있어 아무것도 보내지 않았고 파일도 '
                       '그대로 두었습니다. 힉스필드에서 요청 내역을 먼저 확인하세요.')
    return saved


def _create_submit(path: Path, record: dict) -> None:
    """없을 때만 만든다. 이미 있으면(동시에 실행한 경우) 덮어쓰지 않는다."""
    try:
        with open(path, 'x', encoding='utf-8') as stream:
            stream.write(_json_text(record))
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        raise CliError(f'{path.name} 이 그사이에 생겼습니다. 다른 실행이 있는지 확인하세요. '
                       '아무것도 제출하지 않았습니다.') from None


def _client(ctx) -> higgs.Client:
    key_id, secret = _require({name: _env(ctx.env, name) for name in ('HF_API_KEY_ID', 'HF_API_KEY_SECRET')})
    return higgs.Client(key_id, secret, opener=ctx.auth_opener)


def _printable(text: str, limit: int) -> str:
    """응답에서 온 글을 화면에 낼 때 제어 문자를 없애고 자른다."""
    return ''.join(char if char.isprintable() else ' ' for char in text)[:limit]


def _keys(client: higgs.Client, value) -> str:
    if not isinstance(value, dict):
        return '(JSON 객체가 아님)'
    return _printable(client.redact(', '.join(sorted(value))), 300) or '(없음)'


def _save_submit_reply(client: higgs.Client, folder: Path, raw: str) -> str:
    """읽지 못한 제출 응답을 남긴다. 앞서 남긴 것은 덮어쓰지 않는다. 안내 글을 돌려준다."""
    try:
        parsed = json.loads(raw)
    except ValueError:
        parsed = None
    keys = f'받은 응답의 최상위 항목: {_keys(client, parsed)}'
    try:
        number = 1
        while True:
            path = folder / ('submit_response.json' if number == 1 else f'submit_response_{number}.json')
            try:
                with open(path, 'x', encoding='utf-8') as stream:
                    stream.write(raw)
                return f'{keys}\n받은 응답은 {path} 에 저장했습니다. request_id 에 해당하는 값이 있는지 확인하세요.'
            except FileExistsError:
                number += 1
    except OSError as error:  # 잃어버리지 않게 화면에라도 남긴다
        return (f'{keys}\n받은 응답을 파일에 저장하지 못했습니다 ({type(error).__name__}). '
                f'아래 글을 따로 보관하세요.\n{_printable(raw, higgs.ERROR_BODY_LIMIT)}')


UNCONFIRMED = (
    '제출 결과를 확인하지 못했습니다. 이미 접수돼 비용이 들었을 수 있습니다.\n'
    '같은 --run 에 --yes-charge 를 붙여 다시 실행하면 저장한 키와 본문을 그대로 보냅니다.\n'
    '새 --run 으로 만들거나 submit.json 을 지우기 전에 힉스필드에서 요청 내역을 확인하세요 '
    '(이중 과금 위험).')


def _rejected(status: int, resend: bool, run_name: str) -> str:
    lines = [f'HTTP {status} 상태로 보면 이번 요청은 접수되지 않았습니다.']
    if resend:
        lines.append('다만 앞선 시도의 결과는 여전히 확인되지 않았습니다. 새 --run 으로 만들거나 '
                     'submit.json 을 지우기 전에 힉스필드에서 요청 내역을 확인하세요 (이중 과금 위험).')
    if status == 422:
        lines.append('422 는 같은 Idempotency-Key 를 다른 내용에 다시 썼을 때도 나올 수 있습니다. '
                     '힉스필드에서 요청 내역을 확인하세요.')
    lines.append('submit.json 은 그대로 두었습니다. 같은 --run 은 저장한 키와 본문을 그대로 보냅니다.\n'
                 f'원인을 고쳐 본문을 새로 만들려면 generate --run <새 이름> --from {run_name} 을 쓰세요.')
    return '\n'.join(lines)


def _send(client: higgs.Client, folder: Path, record: dict, resend: bool) -> str:
    """저장해 둔 키와 본문을 그대로 제출하고 request_id 를 저장한다."""
    try:
        request_id = client.submit(record['body'], record['idempotency_key'])
    except higgs.ResponseError as error:
        note = _save_submit_reply(client, folder, error.raw)
        raise CliError(f'{error}\n{note}\n{UNCONFIRMED}') from None
    except higgs.HiggsError as error:
        follow = (_rejected(error.status, resend, folder.name)
                  if error.status in REJECTED_HTTP else UNCONFIRMED)
        raise CliError(f'{error}\n{follow}') from None
    except ERRORS as error:
        raise CliError(f'{_describe(error)}\n{UNCONFIRMED}') from None
    _say(f'제출했습니다. request_id: {request_id}')
    try:
        _write(folder / 'submit.json', _json_text({**record, 'request_id': request_id}))
    except (OSError, ValueError) as error:
        raise CliError(
            f'{_describe(error)}\n'
            f'제출은 접수됐지만 request_id 를 submit.json 에 저장하지 못했습니다.\n'
            f'request_id: {request_id}\n'
            '그냥 다시 실행하지 마세요. submit.json 에는 아직 request_id 가 없어 같은 요청을 다시 보냅니다.\n'
            f'저장 문제를 고친 뒤 {folder / "submit.json"} 의 "request_id": null 을 위 값(따옴표 포함)으로 '
            '바꾸고 실행하면 새로 제출하지 않고 이어서 확인합니다.') from None
    return request_id


def _status_reporter(client: higgs.Client, folder: Path):
    """상태 응답을 올 때마다 저장하고, 상태나 응답 모양이 바뀌면 한 줄 알린다."""
    path = folder / 'status.json'
    last = [None]

    def report(reply: dict) -> None:
        _write(path, client.redact(_json_text(reply)))
        status = higgs.status_of(reply)
        if status:
            line = f'상태: {_printable(client.redact(status), 100)}'
        else:
            shape = _keys(client, None if 'non_json_body' in reply else reply)
            line = f'status 항목이 없는 응답입니다 (최상위 항목: {shape}). {path} 를 확인하세요.'
        if line != last[0]:
            _say(line)
            last[0] = line

    return report


def _reuse_hint(run_name: str) -> str:
    return f'같은 분석·지시문을 다시 쓰려면 generate --run <새 이름> --from {run_name} 으로 실행하세요.'


def _finish(client: higgs.Client, folder: Path, request_id: str, ctx) -> int:
    resume = '같은 명령을 다시 실행하면 이어서 확인합니다. 새로 제출하지 않습니다.'
    _say('생성을 기다립니다...')
    try:
        status = client.wait(request_id, sleep=ctx.sleep, on_reply=_status_reporter(client, folder))
        if status['status'] != 'completed':
            note = ' 문서상 과금되지 않습니다.' if status['status'] in ('failed', 'nsfw') else ''
            reason = client.redact(str(status.get('error') or ''))[:500]
            raise CliError(f"생성이 {status['status']} 상태로 끝났습니다.{note} {reason}\n"
                           '이 --run 은 다시 제출하지 않습니다. 다시 만들려면 새 --run 이름을 쓰세요.\n'
                           f'{_reuse_hint(folder.name)}')
        video = status.get('video')
        url = video.get('url') if isinstance(video, dict) else None
        higgs.download(url, folder / 'result.mp4', opener=ctx.download_opener)
    except higgs.UnknownStatus as error:
        raise CliError(f"{error}. 받은 응답은 {folder / 'status.json'} 에서 확인하세요.\n{resume}") from None
    except ERRORS as error:
        raise CliError(f'{_describe(error)}\n{resume}') from None
    _say(f"저장했습니다: {folder / 'result.mp4'} (힉스필드 결과는 기본 7일 뒤 만료됩니다)")
    return 0


def _copy_earlier(source: Path, folder: Path) -> None:
    """앞선 실행의 분석과 지시문만 가져온다. 있는 파일은 덮어쓰지 않고, submit.json 은 옮기지 않는다."""
    contents = {}
    for name in REUSED_FILES:  # 하나라도 문제가 있으면 아무것도 복사하지 않는다
        try:
            contents[name] = (source / name).read_bytes()
        except FileNotFoundError:
            raise CliError(f'--from {source.name} 에 {name} 이 없습니다: {source / name}') from None
    missing = []
    for name, data in contents.items():
        target = folder / name
        if not target.exists():
            missing.append(name)
        elif target.read_bytes() != data:  # 같은 내용이면 이미 가져온 것이다
            raise CliError(f'{target} 이 이미 있고 --from {source.name} 의 것과 다릅니다. '
                           '덮어쓰지 않았습니다. 새 --run 이름을 쓰세요.')
    folder.mkdir(parents=True, exist_ok=True)
    for name in missing:
        with open(folder / name, 'xb') as stream:
            stream.write(contents[name])
        _say(f'{source.name} 에서 가져왔습니다: {name}')


def cmd_generate(args, folder: Path, ctx) -> int:
    saved = _load_submit(folder / 'submit.json')
    if saved and args.source:
        _warn('submit.json 이 있어 --from 은 쓰지 않습니다. 아무 파일도 가져오지 않았습니다.')

    if saved and saved['request_id']:  # 제출은 끝났다. 어떤 경우에도 다시 제출하지 않는다.
        if (folder / 'result.mp4').exists():
            _say(f"이미 받은 결과가 있습니다: {folder / 'result.mp4'}")
            return 0
        if not args.yes_charge:
            _say(f"이미 제출한 작업이 있습니다 (request_id: {saved['request_id']}). "
                 '--yes-charge 를 붙이면 상태를 확인해 결과를 받습니다. 새로 제출하지 않습니다.')
            return 0
        return _finish(_client(ctx), folder, saved['request_id'], ctx)

    if saved:  # 제출을 시도했지만 request_id 를 받지 못했다.
        if args.daekimi or args.oejimong:
            _warn('submit.json 이 있어 --daekimi, --oejimong 과 prompt.txt 는 쓰지 않고 저장한 본문을 씁니다.')
        if not args.yes_charge:
            _say('제출 결과를 확인하지 못한 작업이 있습니다. 이미 비용이 들었을 수 있습니다. '
                 '아무것도 보내지 않았습니다. --yes-charge 를 붙이면 저장한 키와 본문을 그대로 보냅니다.')
            return 0
        client = _client(ctx)
        return _finish(client, folder, _send(client, folder, saved, resend=True), ctx)

    if (folder / 'result.mp4').exists():
        raise CliError('이 --run 에는 이미 result.mp4 가 있습니다. 새 --run 이름을 쓰세요.\n'
                       f'{_reuse_hint(folder.name)}')
    if not (args.daekimi and args.oejimong):
        raise CliError('--daekimi 와 --oejimong 으로 캐릭터 이미지를 각각 지정하세요.')
    if args.source:
        _copy_earlier(folder.parent / args.source, folder)
    prompt_text = _read(folder / 'prompt.txt', '먼저 prompt 명령을 실행하세요.').strip()
    prompt_text += '\n\n' + reference_line(len(args.daekimi), len(args.oejimong))
    timeline = _read_timeline(folder)
    duration = clip_duration(timeline['duration_sec'], timeline['segments'])
    images = [Path(name) for name in [*args.daekimi, *args.oejimong]]  # 대응 문장과 같은 순서
    for image in images:  # 업로드를 시작하기 전에 모두 확인한다
        higgs.content_type(image)
        if not image.is_file():
            raise CliError(f'이미지가 없습니다: {image}')

    client = _client(ctx)
    urls = []
    for image in images:
        _say(f'업로드: {image.name}')
        urls.append(client.upload_image(image))
    body = higgs.payload(prompt_text, urls, duration)
    usd = client.estimate(body, on_error=lambda error: _say(f'견적 요청 실패: {_describe(error)}'))
    _say(f'예상 비용: ${usd}' if usd is not None else '예상 비용을 확인하지 못했습니다. 생성은 비용이 듭니다.')
    if not args.yes_charge:
        _say('--yes-charge 가 없어 제출하지 않았습니다. 생성은 비용이 듭니다.')
        return 0
    record = {'idempotency_key': str(uuid.uuid4()), 'request_id': None, 'body': body}
    _create_submit(folder / 'submit.json', record)  # 제출 전에 먼저 저장한다
    return _finish(client, folder, _send(client, folder, record, resend=False), ctx)


def _run_name(value: str) -> str:
    if not re.fullmatch(r'\w[\w.-]*', value):
        raise argparse.ArgumentTypeError('글자·숫자로 시작하고 글자·숫자·_ . - 만 쓸 수 있습니다')
    return value


def _positive(value: str) -> float:
    number = float(value)
    if not (math.isfinite(number) and number > 0):
        raise argparse.ArgumentTypeError('0 보다 커야 합니다')
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='python3 -m spike.marketing_video.run', allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)

    def add(name, handler, text):
        # allow_abbrev=False: --yes 같은 줄임말이 --yes-charge 로 통하지 않게 한다.
        command = commands.add_parser(name, help=text, allow_abbrev=False)
        command.add_argument('--run', required=True, type=_run_name, help='runs/<이름>/ 에 결과를 둔다')
        command.set_defaults(handler=handler)
        return command

    command = add('analyze', cmd_analyze, '유튜브 링크 분석')
    command.add_argument('link')
    command.add_argument('--fps', type=_positive)
    command.add_argument('--clip', action='store_true', help='앞 15초 구간을 지정해 보낸다')
    add('prompt', cmd_prompt, '지시문 만들기')
    command = add('generate', cmd_generate, '업로드·견적. 생성은 비용이 듭니다')
    # extend: 같은 옵션을 여러 번 적어도 조용히 버리지 않는다.
    command.add_argument('--daekimi', nargs='+', action='extend', metavar='FILE')
    command.add_argument('--oejimong', nargs='+', action='extend', metavar='FILE')
    command.add_argument('--from', dest='source', type=_run_name, metavar='이름',
                         help='앞선 --run 의 timeline.json 과 prompt.txt 를 가져온다')
    command.add_argument('--yes-charge', action='store_true', help='비용이 드는 생성 요청을 보낸다')
    return parser


class _Context:
    def __init__(self, env, opener, sleep):
        self.env = env
        # 키를 싣는 요청은 리디렉션을 따라가지 않는다. 결과 내려받기에는 키가 없다.
        self.auth_opener = opener or higgs.open_no_redirect
        self.download_opener = opener or urlopen
        self.sleep = sleep


def main(argv=None, env=None, opener=None, runs_dir=None, sleep=time.sleep) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as stop:
        return stop.code
    ctx = _Context(os.environ if env is None else env, opener, sleep)
    folder = Path(runs_dir or RUNS_DIR) / args.run
    try:
        return args.handler(args, folder, ctx)
    except CliError as error:
        _warn(str(error))
        return error.code
    except ERRORS as error:
        _warn(_describe(error))
        return EXIT_FAILED
    except KeyboardInterrupt:
        _warn('중단했습니다. submit.json 이 있으면 지우지 말고 같은 --run 으로 이어서 실행하세요.')
        return 130


if __name__ == '__main__':
    sys.exit(main())
