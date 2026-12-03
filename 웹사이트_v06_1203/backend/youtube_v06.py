"""참고 영상 검색: YouTube Data API v3 의 search.list(와 조회수용 videos.list)를 서버에서 부른다.

최근 3일·7일·2주 안에 올라온 영상을 조회수 많은 순으로 보여 준다(기본 7일). YouTube 의 공식 트렌드 순위가 아니며, 자체 점수는 만들지 않는다.

YouTube 검색에는 '한국 영상만' 옵션이 없어서(regionCode 는 볼 수 있는 나라일 뿐) 50개를 받아 거른다.
- 한국 영상: 제목에 한글이 있고, 음성 언어가 적혀 있으면 한국어(말 없음 포함), 채널 나라가 적혀 있으면 KR
- 키워드: 적은 단어가 모두 제목이나 태그에 있어야 한다(설명란은 보지 않는다)
- 숏폼: API 에 '쇼츠' 표시가 없어 길이 3분 이하를 숏폼으로 본다(화면 비율은 알 수 없다)
- 챌린지: 키워드와 '키워드 챌린지' 두 번 검색한 영상에서 '○○챌린지' 이름을 모아, 서로 다른 채널 3곳 이상이
  올린 이름 중 채널이 가장 많은 것을 고른다. 그중 가장 먼저 올라온 영상 하나를 보여 준다(조회수는 보지 않는다)
  - '부산사투리챌린지'처럼 '키워드+챌린지'로 끝나는 이름은 하나로 묶는다
  - 챌린지 검색은 최근 한 달까지 가져온다(검색 횟수는 그대로). 고른 기간 안에서 먼저 찾고, 없으면 한 달치에서 찾아 표시한다
영상에 적힌 정보로 가리므로 완벽하지는 않다.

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
CHANNEL_URL = 'https://www.googleapis.com/youtube/v3/channels'
CHANNEL_ID = re.compile(r'[A-Za-z0-9_-]{1,40}')
PERIODS = {'3days': 3, 'week': 7, '2weeks': 14}   # 올라온 지 며칠 이내
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
THUMB = re.compile(r'https://i\.ytimg\.com/[A-Za-z0-9_./-]+')
# 검색 기본 할당량(공식 문서 기준 하루 100번)을 넘지 않게 서비스 전체를 그보다 적게 잡는다.
USER_HOUR, USER_DAY, ALL_DAY = 10, 30, 45   # 한 번에 YouTube 검색을 2번 쓰므로 하루 100번 아래로 잡는다
SHORT_SECONDS, CHALLENGE_CHANNELS, CHALLENGE_DAYS = 180, 3, 30
DURATION = re.compile(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?')
CHALLENGE = re.compile(r'(?:챌린지|challenge)')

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
        return json.loads(response.read(3000000).decode('utf-8')).get('items', [])


HANGUL = re.compile(r'[가-힣]')
RESULTS = 8


def _squash(text):
    return re.sub(r'\s+', '', str(text)).lower()


def _matches(words, title, tags):
    haystack = _squash(title) + ' ' + ' '.join(_squash(t) for t in tags)
    return all(w in haystack for w in words)


def _korean(title, audio, country):
    audio = str(audio or '').lower()
    return bool(HANGUL.search(title)) and (not audio or audio.split('-')[0] in ('ko', 'zxx', 'und')) and (not country or country == 'KR')


def _seconds(duration):
    m = DURATION.fullmatch(str(duration or ''))
    if not m:
        return 0
    days, hours, minutes, seconds = (int(v or 0) for v in m.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def _challenge_names(title, tags):
    """제목·태그에서 '○○챌린지' 이름을 뽑는다. 앞말 없는 '챌린지'만으로는 이름으로 보지 않는다."""
    names = set()
    for tag in re.findall(r'#([0-9A-Za-z가-힣_]+)', title) + list(tags):
        text = _squash(tag).lstrip('#')
        if CHALLENGE.search(text) and CHALLENGE.sub('', text):
            names.add(CHALLENGE.sub('챌린지', text))
    words = re.findall(r'[0-9A-Za-z가-힣]+', re.sub(r'#\S+', ' ', title).lower())
    for i, word in enumerate(words):
        found = CHALLENGE.search(word)
        if not found:
            continue
        head = word[:found.start()]
        if head:
            names.add(head + '챌린지')
        elif i:   # '사투리 번역 챌린지' → 앞의 두 단어까지 붙인 이름
            names.add(words[i - 1] + '챌린지')
            if i > 1:
                names.add(words[i - 2] + words[i - 1] + '챌린지')
    return names


def _merge_names(names, words):
    """'키워드+챌린지'로 끝나는 이름('부산사투리챌린지')은 '키워드+챌린지' 하나로 센다."""
    base = CHALLENGE.sub('', ''.join(words))
    if not base:
        return names
    family = base + '챌린지'
    return {family if n.endswith(family) else n for n in names}


def _pick_challenge(videos):
    groups = {}
    for v in videos:
        for name in v['_names']:
            groups.setdefault(name, []).append(v)
    ranked = sorted(((len({v['_channel'] for v in items}), len(items), len(name), name, items) for name, items in groups.items()),
                    key=lambda g: g[:3] + (g[3],), reverse=True)
    if not ranked or ranked[0][0] < CHALLENGE_CHANNELS:
        return None
    channels, _, _, name, items = ranked[0]
    return {'name': name, 'channels': channels, 'video': min(items, key=lambda v: v['_published'])}


def _count(value):
    return int(value) if str(value).isdigit() else None


def collect(query, env=None, opener=urlopen, period='week', now=None):
    """(조회수 많은 숏폼 목록, 여러 채널이 따라 하는 챌린지 또는 None)"""
    env = os.environ if env is None else env
    query = clean_query(query)
    if period not in PERIODS:
        raise SearchError('query', 400, '검색 기간을 다시 골라 주세요.')
    if not configured(env):
        raise SearchError('not_configured', 503, '참고 영상 검색이 아직 연결되지 않았어요. 운영자에게 알려 주세요.')
    key = env['YOUTUBE_API_KEY']
    now = now or datetime.datetime.now(datetime.timezone.utc)
    since, month_since = ((now - datetime.timedelta(days=d)).strftime('%Y-%m-%dT%H:%M:%SZ') for d in (PERIODS[period], CHALLENGE_DAYS))
    params = {'part': 'snippet', 'type': 'video', 'q': query, 'maxResults': 50, 'regionCode': 'KR', 'relevanceLanguage': 'ko',
              'safeSearch': 'strict', 'videoEmbeddable': 'true', 'videoDuration': 'short',
              'publishedAfter': since}
    try:
        items = _get(URL, dict(params, order='viewCount'), key, opener)
    except urllib.error.HTTPError as e:
        raise SearchError(_reason(e)) from None
    except Exception:
        raise SearchError('network') from None
    popular = {str((i.get('id') or {}).get('videoId', '')) for i in items}
    try:   # 챌린지를 찾기 위한 두 번째 검색. 실패해도 목록은 보여 준다
        more_items = _get(URL, dict(params, order='relevance', publishedAfter=month_since,
                                    q=query if '챌린지' in query else query + ' 챌린지'), key, opener)
    except Exception:
        more_items = []
    found = {}
    for item in items + more_items:
        vid = str((item.get('id') or {}).get('videoId', ''))
        if VIDEO_ID.fullmatch(vid):
            found.setdefault(vid, item.get('snippet') or {})
    if not found:
        return [], None

    def lookup(url, part, ids):   # 50개씩 묻는다. 못 읽어도 제목만으로 걸러서 보여 준다
        out = {}
        for start in range(0, len(ids), 50):
            try:
                out.update({str(v.get('id')): v for v in _get(url, {'part': part, 'id': ','.join(ids[start:start + 50]), 'maxResults': 50}, key, opener)})
            except Exception:
                pass
        return out

    details = lookup(STATS_URL, 'snippet,statistics,contentDetails', list(found))
    channel_ids = list(dict.fromkeys(c for c in (str(s.get('channelId', '')) for s in found.values()) if CHANNEL_ID.fullmatch(c)))
    channels = lookup(CHANNEL_URL, 'snippet', channel_ids) if channel_ids else {}
    words = [_squash(w) for w in query.split() if w != '챌린지'] or [_squash(query)]
    videos = []
    for vid, s in found.items():
        more = details.get(vid) or {}
        extra = more.get('snippet') or {}
        title = html.unescape(str(s.get('title', '')))
        channel_id = str(s.get('channelId', ''))
        country = ((channels.get(channel_id) or {}).get('snippet') or {}).get('country')
        tags = [html.unescape(str(t)) for t in extra.get('tags') or []]
        if not _korean(title, extra.get('defaultAudioLanguage'), country) or not _matches(words, title, tags):
            continue
        # 길이를 읽었으면 3분 이하만(0 은 생방송). 못 읽었으면 검색의 '짧은 영상' 조건을 믿는다
        duration = (more.get('contentDetails') or {}).get('duration')
        if duration is not None and not 0 < _seconds(duration) <= SHORT_SECONDS:
            continue
        thumb = str(((s.get('thumbnails') or {}).get('medium') or {}).get('url', ''))
        stats = more.get('statistics') or {}
        videos.append({'id': vid, 'url': 'https://www.youtube.com/watch?v=' + vid, 'title': title,
                       'channel': html.unescape(str(s.get('channelTitle', ''))),
                       'published': str(s.get('publishedAt', ''))[:10], 'thumbnail': thumb if THUMB.fullmatch(thumb) else '',
                       'views': _count(stats.get('viewCount')), 'likes': _count(stats.get('likeCount')),
                       '_names': _merge_names(_challenge_names(title, tags), words), '_channel': channel_id or vid,
                       '_published': str(s.get('publishedAt', ''))})

    def public(v):
        return {k: value for k, value in v.items() if not k.startswith('_')}

    challenge = _pick_challenge([v for v in videos if v['_published'] >= since])   # 고른 기간 안에서 먼저
    month = challenge is None
    if month:
        challenge = _pick_challenge(videos)
    if challenge:
        challenge['month'] = month
    ranked = [v for v in videos if v['id'] in popular and not (challenge and v['id'] == challenge['video']['id'])]
    if any(v['views'] is not None for v in ranked):
        ranked.sort(key=lambda v: -1 if v['views'] is None else v['views'], reverse=True)
    if challenge:
        challenge = dict(challenge, video=public(challenge['video']))
    return [public(v) for v in ranked[:RESULTS]], challenge


def search(query, env=None, opener=urlopen, period='week', now=None):
    return collect(query, env=env, opener=opener, period=period, now=now)[0]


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
        videos, challenge = collect(query, env=env, opener=opener, period=period)
    except SearchError as e:
        store.event(user['id'], 'reference_search_failed', detail=e.reason)
        raise Error(str(e), e.status)
    store.event(user['id'], 'reference_search', detail='results=%d' % len(videos))
    return {'videos': videos, 'challenge': challenge, 'period': period}
