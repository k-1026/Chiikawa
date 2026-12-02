"""SNS 공식 계정 연결(OAuth): 승인 주소, 코드 교환, 토큰 갱신, 해제.
유튜브는 Google OAuth(offline access), 인스타그램은 Business Login for Instagram 을 쓴다.
토큰·앱 비밀값·코드·주소는 오류 문구와 기록에 남기지 않는다. 바깥 서비스가 보낸 오류 문구도 옮기지 않는다.

갱신하는 동안 최고관리자가 계정을 다시 연결할 수 있다. 갱신 결과는 읽었던 저장 값이 그대로일 때만 반영하고,
돌려주는 토큰은 늘 마지막으로 읽은(그 사이에 바깥 호출이 없는) 저장 계정의 것이다."""
import os
from urllib.parse import urlencode

import sns_http_v06
from auth_v06 import Error, now
from sns_store_v06 import OFF

KEYS = {'youtube': ('GOOGLE_OAUTH_CLIENT_ID', 'GOOGLE_OAUTH_CLIENT_SECRET'),
        'instagram': ('IG_APP_ID', 'IG_APP_SECRET')}

GOOGLE_AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN = 'https://oauth2.googleapis.com/token'
GOOGLE_REVOKE = 'https://oauth2.googleapis.com/revoke'
GOOGLE_CHANNELS = 'https://www.googleapis.com/youtube/v3/channels'
UPLOAD_SCOPE = 'https://www.googleapis.com/auth/youtube.upload'
GOOGLE_SCOPES = UPLOAD_SCOPE + ' https://www.googleapis.com/auth/youtube.readonly'

IG_AUTH = 'https://www.instagram.com/oauth/authorize'
IG_SHORT = 'https://api.instagram.com/oauth/access_token'
IG_GRAPH = 'https://graph.instagram.com'
IG_ME = IG_GRAPH + '/v27.0/me'
IG_PUBLISH = 'instagram_business_content_publish'
# 2026 년 말부터 새 Meta 앱은 'Instagram 로그인' 대신 '통합 로그인'(비즈니스용 Facebook 로그인 + 구성 ID)만 쓸 수 있다.
# IG_CONFIG_ID 가 있으면 이 방식: 승인은 facebook.com, 토큰·게시는 graph.facebook.com. 받은 시스템 사용자 토큰은 만료되지 않는다.
FB_DIALOG = 'https://www.facebook.com/dialog/oauth'
FB_GRAPH = 'https://graph.facebook.com/v27.0'
UNIFIED_LIFETIME = 10 * 365 * 86400   # 만료 시각을 알려 주지 않으면(만료 없음) 이만큼으로 적어 둔다
IG_SCOPES = 'instagram_business_basic,' + IG_PUBLISH

GOOGLE_MARGIN = 120          # 남은 시간이 이보다 짧으면 갱신
IG_MARGIN = 30 * 86400       # 남은 시간이 이보다 짧고
IG_MIN_AGE = 86400           # 마지막 발급·갱신에서 이 시간이 지났으면 갱신
ATTEMPTS = 3

RECONNECT = '계정 연결이 만료됐어요. 최고관리자가 다시 연결해 주세요.'
NOT_CONNECTED = '연결된 계정이 없어요. 최고관리자에게 계정 연결을 요청해 주세요.'
NOT_CONFIGURED = '이 SNS 의 앱 설정이 아직 없어요. 운영자에게 알려 주세요.'
UNKNOWN = '지원하지 않는 SNS 예요.'
TEMPORARY = 'SNS 서비스에 잠시 연결하지 못했어요. 잠시 후 다시 시도해 주세요.'
REJECTED = '계정 연결이 거절됐어요. 계정 연결을 처음부터 다시 해 주세요.'
NO_OFFLINE = '계속 연결해 두는 권한을 받지 못했어요. 계정 연결을 처음부터 다시 해 주세요.'
NO_UPLOAD = '영상을 올리는 권한이 빠졌어요. 다시 연결하면서 요청하는 권한을 모두 허용해 주세요.'
NO_CHANNEL = '이 Google 계정에서 유튜브 채널을 찾지 못했어요. 채널이 있는 계정을 골라 주세요.'
CHANNEL_DENIED = '유튜브 채널 정보를 읽지 못했어요. 다시 연결하면서 요청하는 권한을 모두 허용해 주세요.'
NO_PUBLISH = '게시 권한이 빠졌어요. 다시 연결하면서 게시 권한을 허용해 주세요.'
NO_PROFILE = '인스타그램 계정 정보를 읽지 못했어요. 프로페셔널 계정인지 확인한 뒤 다시 연결해 주세요.'


class Reconnect(Error):
    def __init__(self, message=RECONNECT, status=409):
        super().__init__(message, status)


def _first(body):
    """인스타그램 응답은 data 배열로 감싼 모양과 평평한 모양이 있다."""
    if 'data' not in body:
        return body
    data = body['data']
    return data[0] if isinstance(data, list) and data and isinstance(data[0], dict) else {}


def _text(value):
    return value if isinstance(value, str) else ''


def _instagram_expired(response):
    """인스타그램이 토큰을 더는 받지 않는다고 분명히 알린 응답만 True. 그 밖의 거절은 일시 오류로 본다."""
    if response.status != 400:
        return response.status == 401
    error = response.json().get('error')
    return isinstance(error, dict) and error.get('code') == 190


def _seconds(value):
    try:
        seconds = int(value)
    except (TypeError, ValueError, OverflowError):
        return 0
    return max(seconds, 0)


class Connect:
    def __init__(self, sns, http=sns_http_v06.call, env=None, clock=now):
        self.sns, self.http, self.clock = sns, http, clock
        self.env = os.environ if env is None else env

    # ---- 설정 ----
    def _keys(self, provider):
        return tuple(str(self.env.get(name) or '').strip() for name in KEYS[provider])

    def configured(self, provider):
        return provider in KEYS and all(self._keys(provider))

    def unified(self):
        """인스타그램을 통합 로그인(구성 ID)으로 연결하는지."""
        return bool(str(self.env.get('IG_CONFIG_ID') or '').strip())

    def instagram_graph(self):
        """인스타그램 게시에 쓰는 Graph API 주소(버전 포함)."""
        return FB_GRAPH if self.unified() else IG_GRAPH + '/v27.0'

    def _known(self, provider):
        if provider not in KEYS:
            raise Error(UNKNOWN)

    def _app(self, provider):
        """(앱 ID, 앱 비밀값)"""
        self._known(provider)
        if not self.configured(provider):
            raise Error(NOT_CONFIGURED, 503)
        return self._keys(provider)

    # ---- 호출 ----
    def _send(self, method, url, **kwargs):
        """응답을 못 받았거나 상대 서버 오류면 일시 오류(503)."""
        try:
            response = self.http(method, url, **kwargs)
        except sns_http_v06.NetError:
            raise Error(TEMPORARY, 503) from None
        if response.status == 429 or response.status >= 500:
            raise Error(TEMPORARY, 503)
        return response

    def _post_form(self, url, fields):
        return self._send('POST', url, headers={'Content-Type': 'application/x-www-form-urlencoded'},
                          data=urlencode(fields).encode())

    def _get(self, url, params, headers=None):
        return self._send('GET', url + '?' + urlencode(params), headers=headers)

    @staticmethod
    def _accepted(response, message=REJECTED):
        if response.status != 200:
            raise Error(message)
        return response.json()

    # ---- 연결 ----
    def authorize_url(self, provider, state, redirect_uri):
        client_id = self._app(provider)[0]
        params = {'client_id': client_id, 'redirect_uri': redirect_uri, 'response_type': 'code', 'state': state}
        if provider == 'youtube':
            params.update(scope=GOOGLE_SCOPES, access_type='offline', prompt='consent select_account')
            return GOOGLE_AUTH + '?' + urlencode(params)
        if self.unified():
            params.update(config_id=str(self.env.get('IG_CONFIG_ID')).strip(), override_default_response_type='true')
            return FB_DIALOG + '?' + urlencode(params)
        params.update(scope=IG_SCOPES, enable_fb_login='false', force_reauth='true')
        return IG_AUTH + '?' + urlencode(params)

    def finish(self, provider, code, redirect_uri, by):
        """코드를 토큰으로 바꾸고 계정을 확인한 뒤에만 저장한다. 중간에 실패하면 이전 연결은 그대로다."""
        client_id, client_secret = self._app(provider)
        if not self.sns.enabled():
            raise Error(OFF, 503)
        exchange = (self._google_account if provider == 'youtube'
                    else self._unified_account if self.unified() else self._instagram_account)
        account_id, name, tokens, expires_in = exchange(client_id, client_secret, str(code), redirect_uri)
        self.sns.save_account(provider, account_id, name, tokens, self.clock() + expires_in, by)

    def _google_account(self, client_id, client_secret, code, redirect_uri):
        body = self._accepted(self._post_form(GOOGLE_TOKEN, {
            'code': code, 'client_id': client_id, 'client_secret': client_secret,
            'redirect_uri': redirect_uri, 'grant_type': 'authorization_code'}))
        access, refresh = _text(body.get('access_token')), _text(body.get('refresh_token'))
        expires_in = _seconds(body.get('expires_in'))
        if not access or not expires_in:
            raise Error(REJECTED)
        if not refresh:
            raise Error(NO_OFFLINE)
        if UPLOAD_SCOPE not in _text(body.get('scope')).split():
            raise Error(NO_UPLOAD)
        channel = self._accepted(self._get(GOOGLE_CHANNELS, {'part': 'snippet', 'mine': 'true'},
                                           {'Authorization': 'Bearer ' + access}), CHANNEL_DENIED)
        try:
            item = channel['items'][0]
            channel_id, title = _text(item['id']), _text(item['snippet']['title'])
        except (KeyError, IndexError, TypeError):
            raise Error(NO_CHANNEL) from None
        if not channel_id:
            raise Error(NO_CHANNEL)
        return channel_id, title, {'access_token': access, 'refresh_token': refresh}, expires_in

    def _instagram_account(self, client_id, client_secret, code, redirect_uri):
        short = _first(self._accepted(self._post_form(IG_SHORT, {
            'client_id': client_id, 'client_secret': client_secret, 'grant_type': 'authorization_code',
            'redirect_uri': redirect_uri, 'code': code.removesuffix('#_')})))
        short_token = _text(short.get('access_token'))
        if not short_token:
            raise Error(REJECTED)
        permissions = short.get('permissions')
        if isinstance(permissions, str):
            permissions = [p.strip() for p in permissions.split(',')]
        if not isinstance(permissions, list) or IG_PUBLISH not in permissions:
            raise Error(NO_PUBLISH)
        long = self._accepted(self._get(IG_GRAPH + '/access_token', {
            'grant_type': 'ig_exchange_token', 'client_secret': client_secret, 'access_token': short_token}))
        token, expires_in = _text(long.get('access_token')), _seconds(long.get('expires_in'))
        if not token or not expires_in:
            raise Error(REJECTED)
        me = _first(self._accepted(self._get(IG_ME, {'fields': 'user_id,username', 'access_token': token}), NO_PROFILE))
        # 게시에 쓰는 ID 는 user_id 다(id 는 앱마다 다른 값). 단기 토큰 응답의 user_id 는 쓰지 않는다.
        user_id = str(me.get('user_id') or '')
        if not user_id:
            raise Error(NO_PROFILE)
        return user_id, _text(me.get('username')), {'access_token': token}, expires_in

    def _unified_account(self, client_id, client_secret, code, redirect_uri):
        """통합 로그인: 코드를 시스템 사용자 토큰으로 바꾸고, 그 토큰에 맡겨진 인스타그램 계정을 읽는다."""
        body = self._accepted(self._get(FB_GRAPH + '/oauth/access_token', {
            'client_id': client_id, 'client_secret': client_secret, 'redirect_uri': redirect_uri,
            'code': code.removesuffix('#_')}))
        token = _text(body.get('access_token'))
        if not token:
            raise Error(REJECTED)
        expires_in = _seconds(body.get('expires_in')) or UNIFIED_LIFETIME
        found = self._accepted(self._get(FB_GRAPH + '/me/assigned_instagram_accounts',
                                         {'fields': 'id,username', 'access_token': token}), NO_PROFILE)
        data = found.get('data') if isinstance(found, dict) else None
        item = data[0] if isinstance(data, list) and data and isinstance(data[0], dict) else {}
        account_id = str(item.get('id') or '')
        if not account_id:
            raise Error(NO_PROFILE)
        return account_id, _text(item.get('username')), {'access_token': token}, expires_in

    # ---- 토큰 사용·갱신 ----
    def access_token(self, provider):
        return self.access(provider)[1]

    def access(self, provider):
        """(account_id, access_token). 같은 저장 값에서 읽은 짝이라 게시할 계정을 확인할 때 쓴다."""
        self._known(provider)
        for _ in range(ATTEMPTS):
            account = self._current(provider)
            if not self._due(provider, account):
                return self._pair(account)
            outcome, tokens, expires_at = self._refresh(provider, account)
            # 여기서부터는 갱신을 기다리는 사이에 계정이 바뀌었을 수 있다. 저장 값이 그대로일 때만 결과를 반영한다.
            if outcome == 'ok':
                if self.sns.update_tokens(provider, tokens, expires_at, expected_secret=account['secret']):
                    latest = self._current(provider)
                    if latest['tokens'] == tokens:  # 수명이 짧아도 방금 받은 토큰은 다시 갱신하지 않는다
                        return self._pair(latest)
            elif outcome == 'revoked':
                if self.sns.mark_reconnect(provider, expected_secret=account['secret']):
                    raise Reconnect()
            else:
                latest = self._current(provider)
                if latest['secret'] == account['secret']:
                    # 인스타그램 토큰은 갱신에 실패해도 만료 전까지 쓸 수 있다.
                    if provider == 'instagram' and latest['expires_at'] > self.clock():
                        return self._pair(latest)
                    raise Error(TEMPORARY, 503)
        raise Error(TEMPORARY, 503)

    def _current(self, provider):
        if not self.sns.enabled():
            raise Error(OFF, 503)
        account = self.sns.account(provider)
        if not account:
            raise Error(NOT_CONNECTED, 409)
        if account['needs_reconnect'] or not account['tokens'].get('access_token'):
            raise Reconnect()
        return account

    @staticmethod
    def _pair(account):
        return account['account_id'], account['tokens']['access_token']

    def _due(self, provider, account):
        left = account['expires_at'] - self.clock()
        if provider == 'youtube':
            return left < GOOGLE_MARGIN
        if self.unified():  # 시스템 사용자 토큰은 갱신하지 않는다(만료 없음)
            return left <= 0
        return left <= 0 or (left < IG_MARGIN and self.clock() - account['refreshed_at'] > IG_MIN_AGE)

    def _refresh(self, provider, account):
        """(결과, 새 tokens, 만료 시각). 결과는 'ok'·'revoked'(다시 연결 필요)·'temporary'. 저장은 하지 않는다."""
        old = account['tokens']
        if provider == 'youtube':
            if not old.get('refresh_token'):
                return 'revoked', None, 0
        elif account['expires_at'] <= self.clock():  # 만료된 인스타그램 토큰은 갱신할 수 없다
            return 'revoked', None, 0
        client_id, client_secret = self._app(provider)  # 설정이 빠진 것은 연결 만료가 아니다
        try:
            if provider == 'youtube':
                response = self._post_form(GOOGLE_TOKEN, {
                    'client_id': client_id, 'client_secret': client_secret,
                    'refresh_token': old['refresh_token'], 'grant_type': 'refresh_token'})
                revoked = response.status == 400 and response.json().get('error') == 'invalid_grant'
            else:
                response = self._get(IG_GRAPH + '/refresh_access_token',
                                     {'grant_type': 'ig_refresh_token', 'access_token': old['access_token']})
                revoked = _instagram_expired(response)
        except Error:
            return 'temporary', None, 0
        if revoked:
            return 'revoked', None, 0
        body = response.json()
        token, expires_in = _text(body.get('access_token')), _seconds(body.get('expires_in'))
        if response.status != 200 or not token or not expires_in:
            return 'temporary', None, 0
        tokens = {**old, 'access_token': token}
        if provider == 'youtube' and _text(body.get('refresh_token')):
            tokens['refresh_token'] = body['refresh_token']
        return 'ok', tokens, self.clock() + expires_in

    # ---- 해제 ----
    def disconnect(self, provider):
        """저장한 계정을 먼저 지운다. 유튜브는 이어서 읽어 둔 토큰으로 Google 에 권한 철회를 요청하고, 실패해도 그대로 둔다.
        지운 뒤에는 저장소를 건드리지 않으므로 그 사이에 끝난 다시 연결은 남는다. 인스타그램은 호출하지 않는다."""
        self._known(provider)
        account = self.sns.account(provider)
        self.sns.delete_account(provider)
        if provider == 'youtube' and account:
            token = account['tokens'].get('refresh_token') or account['tokens'].get('access_token')
            if token:
                try:
                    self.http('POST', GOOGLE_REVOKE + '?' + urlencode({'token': token}),
                              headers={'Content-Type': 'application/x-www-form-urlencoded'}, data=b'')
                except sns_http_v06.NetError:
                    pass
