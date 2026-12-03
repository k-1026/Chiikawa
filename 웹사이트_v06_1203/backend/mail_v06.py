"""인증번호 메일을 Google Apps Script 웹 앱으로 보낸다(HTTPS).

Render 무료 서버는 메일 발송 포트(25·465·587)가 막혀 있어 SMTP 대신 이 방식을 쓴다.
보내는 것은 받는 주소와 6자리 인증번호뿐이다. 제목·본문은 Apps Script 가 정한다.
주소나 비밀 값, 인증번호는 오류 문구와 기록에 남기지 않는다.
"""
import json
import os
import re
from urllib.request import Request, urlopen

# 비밀 값을 다른 곳으로 보내지 않도록 Apps Script 웹 앱 주소만 허용한다
SCRIPT_URL = re.compile(r'https://script\.google\.com/(?:a/macros/[A-Za-z0-9.-]+|macros)/s/[A-Za-z0-9_-]+/exec')


class MailError(RuntimeError):
    pass


def script_configured(env=None):
    env = os.environ if env is None else env
    return bool(SCRIPT_URL.fullmatch(env.get('EMAIL_SCRIPT_URL', '')) and len(env.get('EMAIL_SCRIPT_SECRET', '')) >= 24)


def send_code(to, code, opener=urlopen, env=None):
    env = os.environ if env is None else env
    if not script_configured(env):
        raise MailError('메일 발송 설정이 없습니다.')
    body = json.dumps({'secret': env['EMAIL_SCRIPT_SECRET'], 'to': to, 'code': code}).encode('utf-8')
    request = Request(env['EMAIL_SCRIPT_URL'], data=body, method='POST', headers={'Content-Type': 'application/json'})
    try:
        # Apps Script 는 실행한 뒤 302 로 결과 주소를 알려 준다. urllib 이 GET 으로 따라가며 본문(비밀 값)은 다시 보내지 않는다.
        with opener(request, timeout=30) as response:
            result = json.loads(response.read(4000).decode('utf-8'))
    except Exception as e:
        raise MailError('메일 발송 서버에 연결하지 못했습니다 (%s)' % type(e).__name__) from None
    if not isinstance(result, dict) or result.get('ok') is not True:
        reason = str(result.get('error', '') if isinstance(result, dict) else '')
        raise MailError('메일 발송이 거절됐습니다 (%s)' % (reason if re.fullmatch(r'[a-z_]{1,30}', reason) else 'unknown'))
