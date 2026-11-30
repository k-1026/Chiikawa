"""참고 영상 검색: YouTube Data API v3 의 search.list(와 조회수용 videos.list)를 서버에서 부른다.

기본은 '최근 7일에 올라온 영상 중 조회수 많은 순'이다. YouTube 의 공식 트렌드 순위가 아니며, 자체 점수는 만들지 않는다.

키(YOUTUBE_API_KEY)는 서버에만 두고 주소가 아니라 헤더로 보낸다. 검색어와 결과는 저장하지 않는다.
제목·채널 이름은 바꾸지 않는다(API 가 보낸 HTML 표기만 원래 글자로 되돌린다).
"""
import datetime
import html
import json
import os
import re
import urllib.error
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from auth_v06 import Error

URL = 'https://www.googleapis.com/youtube/v3/search'
STATS_URL = 'https://www.googleapis.com/youtube/v3/videos'
PERIODS = {'week': 7, 'month': 30, 'all': None}   # None 은 기간 제한 없이 관련도 순
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
THUMB = re.compile(r'https://i\.ytimg\.com/[A-Za-z0-9_./-]+')
# 검색 기본 할당량(공식 문서 기준 하루 100번)을 넘지 않게 서비스 전체를 그보다 적게 잡는다.
USER_HOUR, USER_DAY, ALL_DAY = 10, 30, 80

MESSAGES = {
    'quota': '오늘 YouTube 검색 사용 한도를 다 썼어요. 내일 다시 시도해 주세요.',
    'key': 'YouTube 키가 올바르지 않아요. 운영자에게 알려 주세요.',
    'disabled': 'Google 프로젝트에서 YouTube Data API v3 가 켜져 있지 않아요. 운영자에게 알려 주세요.',
    'blocked': 'YouTube 키의 사용 제한 때문에 거절됐어요. 운영자에게 알려 주세요.',
    'network': 'YouTube 에 연결하지 못했어요. 잠시 후 다시 시도해 주세요.',
}


class SearchError(RuntimeError):
    """reason 은 짧은 분류값. 키·검색어·응답 본문은 담지 않는다."""

    def __init__(self, reason, status=503, message=None):
        super().__init__(message or MESSAGES.get(reason, 'YouTube 검색에 실패했어요. 잠시 후 다시 시도해 주세요.'))
        self.reason, self.status = reason, status


def configured(env=None):
    env = os.environ if env is None else env
    return bool(env.get('YOUTUBE_API_KEY'))


def _reason(error):
    try:
        info = json.loads(error.read(20000).decode('utf-8'))['error']
        found = {str(v.get('reason', '')) for key in ('errors', 'details') for v in info.get(key, []) if isinstance(v, dict)}
    except Exception:
        found = set()
    if error.code == 429 or found & {'quotaExceeded', 'dailyLimitExceeded', 'rateLimitExceeded', 'RATE_LIMIT_EXCEEDED'}:
        return 'quota'
    if found & {'API_KEY_INVALID', 'keyInvalid', 'keyExpired'}:
        return 'key'
    if found & {'accessNotConfigured', 'SERVICE_DISABLED'}:
        return 'disabled'
    if found & {'API_KEY_SERVICE_BLOCKED', 'API_KEY_HTTP_REFERRER_BLOCKED', 'API_KEY_IP_ADDRESS_BLOCKED', 'ipRefererBlocked'}:
        return 'blocked'
    return 'http%d' % error.code


def clean_query(query):
    query = ' '.join(query.split()) if isinstance(query, str) else ''
    if not 2 <= len(query) <= 100:
        raise SearchError('query', 400, '검색할 내용을 2~100자로 적어 주세요.')
    return query


def _get(url, params, key, opener):
    request = Request(url + '?' + urlencode(params), headers={'x-goog-api-key': key})
    with opener(request, timeout=20) as response:
        return json.loads(response.read(500000).decode('utf-8')).get('items', [])


def _count(value):
    return int(value) if str(value).isdigit() else None


def search(query, env=None, opener=urlopen, period='week', now=None):
    env = os.environ if env is None else env
    query = clean_query(query)
    if period not in PERIODS:
        raise SearchError('query', 400, '검색 기간을 다시 골라 주세요.')
    if not configured(env):
        raise SearchError('not_configured', 503, '참고 영상 검색이 아직 연결되지 않았어요. 운영자에게 알려 주세요.')
    params = {'part': 'snippet', 'type': 'video', 'q': query, 'maxResults': 8, 'regionCode': 'KR',
              'relevanceLanguage': 'ko', 'safeSearch': 'strict', 'videoEmbeddable': 'true'}
    days = PERIODS[period]
    if days:
        since = (now or datetime.datetime.now(datetime.timezone.utc)) - datetime.timedelta(days=days)
        params.update(order='viewCount', publishedAfter=since.strftime('%Y-%m-%dT%H:%M:%SZ'))
    try:
        items = _get(URL, params, env['YOUTUBE_API_KEY'], opener)
    except urllib.error.HTTPError as e:
        raise SearchError(_reason(e)) from None
    except Exception:
        raise SearchError('network') from None
    videos = []
    for item in items:
        vid = str((item.get('id') or {}).get('videoId', ''))
        if not VIDEO_ID.fullmatch(vid):
            continue
        s = item.get('snippet') or {}
        thumb = str(((s.get('thumbnails') or {}).get('medium') or {}).get('url', ''))
        videos.append({'id': vid, 'url': 'https://www.youtube.com/watch?v=' + vid,
                       'title': html.unescape(str(s.get('title', ''))), 'channel': html.unescape(str(s.get('channelTitle', ''))),
                       'published': str(s.get('publishedAt', ''))[:10], 'thumbnail': thumb if THUMB.fullmatch(thumb) else '',
                       'views': None, 'likes': None})
    if videos:
        try:   # 조회수를 못 읽어도 검색 결과는 보여 준다
            stats = {str(v.get('id')): v.get('statistics') or {} for v in _get(
                STATS_URL, {'part': 'statistics', 'id': ','.join(v['id'] for v in videos)}, env['YOUTUBE_API_KEY'], opener)}
            for v in videos:
                v['views'], v['likes'] = (_count(stats.get(v['id'], {}).get(k)) for k in ('viewCount', 'likeCount'))
        except Exception:
            pass
        if days and any(v['views'] is not None for v in videos):
            videos.sort(key=lambda v: -1 if v['views'] is None else v['views'], reverse=True)
    return videos


def handle(store, user, body, env=None, opener=urlopen):
    """POST /api/references. 승인된 사용자인지는 서버가 먼저 확인한다."""
    if body.get('agree') is not True:
        raise Error('YouTube 서비스 약관과 개인정보 안내에 동의한 뒤 검색해 주세요.')
    try:
        query = clean_query(body.get('query'))
        period = body.get('period', 'week')
        if period not in PERIODS:
            raise SearchError('query', 400, '검색 기간을 다시 골라 주세요.')
        if not configured(env):
            search(query, env=env)
    except SearchError as e:
        raise Error(str(e), e.status)
    store.limit('yt:%d' % user['id'], USER_HOUR, 3600)
    store.limit('ytday:%d' % user['id'], USER_DAY, 86400)
    store.limit('yt:all', ALL_DAY, 86400)
    try:
        videos = search(query, env=env, opener=opener, period=period)
    except SearchError as e:
        store.event(user['id'], 'reference_search_failed', detail=e.reason)
        raise Error(str(e), e.status)
    store.event(user['id'], 'reference_search', detail='results=%d' % len(videos))
    return {'videos': videos, 'period': period}
