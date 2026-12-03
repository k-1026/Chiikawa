"""참고 영상 검색 시험. 실제 YouTube 는 부르지 않는다."""
import datetime
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import youtube_v06 as Y
from auth_v06 import Store, Error

ENV = {'YOUTUBE_API_KEY': 'k' * 30}
ITEM = {'id': {'videoId': 'abcdefghijk'}, 'snippet': {'title': '사투리 &amp; 축제 &#39;맛&#39;', 'channelTitle': '대구', 'publishedAt': '2026-11-20T01:02:03Z',
        'thumbnails': {'medium': {'url': 'https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg'}}}}


def answer(data, seen=None):
    def opener(request, timeout):
        if seen is not None:
            seen.append(request)
        return io.BytesIO(json.dumps(data).encode())
    return opener


def refuse(code, body):
    def opener(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, 'x', {}, io.BytesIO(json.dumps(body).encode()))
    return opener


class Search(unittest.TestCase):
    def test_key_goes_in_header_and_safe_search_is_strict(self):
        seen = []
        Y.search('대구 사투리', env=ENV, opener=answer({'items': []}, seen))
        url = urlsplit(seen[0].full_url)
        q = parse_qs(url.query)
        self.assertEqual([parse_qs(urlsplit(r.full_url).query)['q'] for r in seen], [['대구 사투리'], ['대구 사투리 챌린지']])   # 결과가 없으면 부가 정보는 묻지 않는다
        self.assertEqual((url.netloc, url.path), ('www.googleapis.com', '/youtube/v3/search'))
        self.assertEqual((q['q'], q['type'], q['safeSearch'], q['maxResults']), (['대구 사투리'], ['video'], ['strict'], ['50']))
        self.assertEqual(q['videoDuration'], ['short'])
        self.assertEqual(q['videoEmbeddable'], ['true'])     # 사이트 안에서 재생할 수 있는 영상만
        self.assertNotIn('k' * 30, seen[0].full_url)
        self.assertEqual(seen[0].get_header('X-goog-api-key'), 'k' * 30)

    def test_result_keeps_title_and_drops_unsafe_values(self):
        bad_id = {'id': {'videoId': '"><script>'}, 'snippet': ITEM['snippet']}
        bad_thumb = {'id': {'videoId': 'ABCDEFGHIJK'}, 'snippet': dict(ITEM['snippet'], thumbnails={'medium': {'url': 'https://evil.example/a.jpg'}})}
        got = Y.search('축제', env=ENV, period='2weeks', opener=answer({'items': [ITEM, bad_id, bad_thumb, {'id': {}}]}))
        self.assertEqual([v['id'] for v in got], ['abcdefghijk', 'ABCDEFGHIJK'])
        self.assertEqual(got[0], {'id': 'abcdefghijk', 'url': 'https://www.youtube.com/watch?v=abcdefghijk', 'title': "사투리 & 축제 '맛'",
                                  'channel': '대구', 'published': '2026-11-20', 'thumbnail': 'https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg',
                                  'views': None, 'likes': None})
        self.assertEqual(got[1]['thumbnail'], '')

    def two_videos(self, stats, seen):
        second = {'id': {'videoId': 'ABCDEFGHIJK'}, 'snippet': ITEM['snippet']}

        def opener(request, timeout):
            seen.append(request)
            if '/youtube/v3/channels?' in request.full_url:
                return io.BytesIO(b'{"items": []}')
            if '/youtube/v3/videos?' in request.full_url:
                if isinstance(stats, Exception):
                    raise stats
                return io.BytesIO(json.dumps(stats).encode())
            return io.BytesIO(json.dumps({'items': [ITEM, second]}).encode())
        return opener

    def test_default_is_recent_popular_with_counts(self):
        seen = []
        stats = {'items': [{'id': 'abcdefghijk', 'statistics': {'viewCount': '120', 'likeCount': '7'}},
                           {'id': 'ABCDEFGHIJK', 'statistics': {'viewCount': '9000'}}]}
        now = datetime.datetime(2026, 11, 30, 12, 0, tzinfo=datetime.timezone.utc)
        got = Y.search('사투리', env=ENV, opener=self.two_videos(stats, seen), now=now)
        q = parse_qs(urlsplit(seen[0].full_url).query)
        self.assertEqual((q['order'], q['publishedAfter']), (['viewCount'], ['2026-11-23T12:00:00Z']))
        lookups = [r for r in seen if '/youtube/v3/videos?' in r.full_url]
        self.assertEqual(parse_qs(urlsplit(lookups[0].full_url).query)['id'], ['abcdefghijk,ABCDEFGHIJK'])
        self.assertTrue(all(r.get_header('X-goog-api-key') == 'k' * 30 for r in seen))
        # 조회수가 많은 순. 숨긴 좋아요는 0 이 아니라 '모름'
        self.assertEqual([(v['id'], v['views'], v['likes']) for v in got], [('ABCDEFGHIJK', 9000, None), ('abcdefghijk', 120, 7)])

    def test_periods_are_three_days_one_week_two_weeks(self):
        now = datetime.datetime(2026, 11, 30, 12, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual(list(Y.PERIODS), ['3days', 'week', '2weeks'])
        for period, after in [('3days', '2026-11-27T12:00:00Z'), ('week', '2026-11-23T12:00:00Z'), ('2weeks', '2026-11-16T12:00:00Z')]:
            seen = []
            Y.search('축제', env=ENV, period=period, opener=answer({'items': []}, seen), now=now)
            q = parse_qs(urlsplit(seen[0].full_url).query)
            self.assertEqual((q['publishedAfter'], q['order']), ([after], ['viewCount']), period)
        for bad in ['month', 'all', 'year', '']:
            with self.assertRaises(Y.SearchError, msg=bad):
                Y.search('축제', env=ENV, period=bad, opener=answer({'items': []}))

    def test_results_survive_when_counts_cannot_be_read(self):
        got = Y.search('축제', env=ENV, opener=self.two_videos(OSError('x'), []))
        self.assertEqual([(v['id'], v['views']) for v in got], [('abcdefghijk', None), ('ABCDEFGHIJK', None)])

    def world(self, videos, channels, seen=None, fail=()):
        """videos: (id, 제목, 채널, 부가정보) 목록, channels: 채널 → 나라"""
        def opener(request, timeout):
            url = request.full_url
            if seen is not None:
                seen.append(url)
            kind = urlsplit(url).path.rsplit('/', 1)[1]
            if kind in fail:
                raise OSError('x')
            if kind == 'search':
                second = '챌린지' in parse_qs(urlsplit(url).query)['q'][0]
                items = [{'id': {'videoId': v}, 'snippet': dict(ITEM['snippet'], title=t, channelId=c, publishedAt=extra.get('publishedAt', '2026-11-20T00:00:00Z'))}
                         for v, t, c, extra in videos if second or not extra.get('second')]   # second: 챌린지 검색에만 나오는 영상
            elif kind == 'videos':
                items = [{'id': v, 'snippet': dict({'title': t}, **extra), 'statistics': {'viewCount': str(1000 - n)},
                          'contentDetails': {'duration': extra.get('duration', 'PT45S')}} for n, (v, t, c, extra) in enumerate(videos)]
            else:
                items = [{'id': c, 'snippet': ({'country': country} if country else {})} for c, country in channels.items()]
            return io.BytesIO(json.dumps({'items': items}).encode())
        return opener

    def ids(self, got):
        return [v['id'] for v in got]

    def test_only_korean_videos_stay(self):
        videos = [('korean00001', '사투리 모음', 'kr', {'defaultAudioLanguage': 'ko'}),
                  ('korean00002', '사투리 브이로그', 'unknown', {}),
                  ('english0001', 'Satoori challenge 사투리 아님', 'us', {'defaultAudioLanguage': 'ko'}),   # 해외 채널
                  ('english0002', 'dialect trend 사투리', 'kr', {'defaultAudioLanguage': 'en-US'}),           # 외국어 음성
                  ('japanese001', '方言 チャレンジ', 'unknown', {'tags': ['사투리']}),                          # 제목에 한글 없음
                  ('korean00003', '요즘 유행 영상', 'kr', {'tags': ['사투리'], 'defaultAudioLanguage': 'zxx'})]   # 말 없는 영상은 통과
        got = Y.search('사투리', env=ENV, opener=self.world(videos, {'kr': 'KR', 'us': 'US', 'unknown': ''}))
        self.assertEqual(self.ids(got), ['korean00001', 'korean00002', 'korean00003'])

    def test_every_keyword_must_be_in_title_or_tags(self):
        videos = [('match000001', '대구사투리 배우기', 'kr', {}),                    # 붙여 써도 맞음
                  ('match000002', '요즘 말투', 'kr', {'tags': ['대구', '사 투 리']}),
                  ('half0000001', '대구 맛집', 'kr', {}),                            # 한 단어만
                  ('other000001', '전 세계 유행 댄스 챌린지', 'kr', {'description': '대구 사투리'})]  # 설명에만 있는 낚시성
        got = Y.search('대구 사투리', env=ENV, opener=self.world(videos, {'kr': 'KR'}))
        self.assertEqual(self.ids(got), ['match000001', 'match000002'])

    def test_keeps_eight_most_viewed_and_uses_three_calls(self):
        videos = [('video%06d' % i, '사투리 %d' % i, 'kr', {}) for i in range(20)]
        seen = []
        got = Y.search('사투리', env=ENV, opener=self.world(videos, {'kr': 'KR'}, seen))
        self.assertEqual(self.ids(got), ['video%06d' % i for i in range(8)])
        self.assertEqual([urlsplit(u).path.rsplit('/', 1)[1] for u in seen], ['search', 'search', 'videos', 'channels'])

    def test_filtering_still_works_when_extra_lookups_fail(self):
        videos = [('korean00001', '사투리 모음', 'kr', {}), ('english0001', 'dialect', 'us', {}), ('half0000001', '다른 영상', 'kr', {})]
        got = Y.search('사투리', env=ENV, opener=self.world(videos, {}, fail=('videos', 'channels')))
        self.assertEqual(self.ids(got), ['korean00001'])

    def test_only_short_form_videos_stay(self):
        videos = [('short000001', '사투리 쇼츠', 'a', {'duration': 'PT59S'}), ('short000002', '사투리 3분', 'b', {'duration': 'PT3M'}),
                  ('long0000001', '사투리 강의', 'c', {'duration': 'PT3M1S'}), ('long0000002', '사투리 다큐', 'd', {'duration': 'PT1H2M'}),
                  ('live0000001', '사투리 생방송', 'e', {'duration': 'P0D'})]
        got = Y.search('사투리', env=ENV, opener=self.world(videos, {}))
        self.assertEqual(self.ids(got), ['short000001', 'short000002'])

    def challenge_of(self, videos):
        return Y.collect('사투리', env=ENV, opener=self.world(videos, {}))[1]

    def test_challenge_is_the_one_most_different_channels_join_not_most_viewed(self):
        videos = [('solo0000001', '사투리 먹방 챌린지', 'big', {}),                                   # 조회수 1위지만 한 채널
                  ('solo0000002', '사투리 먹방챌린지 2탄', 'big', {}),
                  ('solo0000003', '사투리 먹방챌린지 3탄', 'big', {}),
                  ('few00000001', '사투리 노래 #노래챌린지', 'x', {}), ('few00000002', '사투리 #노래챌린지', 'y', {}),
                  ('many0000001', '사투리 번역 챌린지', 'a', {'publishedAt': '2026-11-25T00:00:00Z'}),
                  ('many0000002', '우리집 #사투리번역챌린지', 'b', {'publishedAt': '2026-11-21T00:00:00Z'}),
                  ('many0000003', '사투리 해 봤다', 'c', {'tags': ['번역챌린지', '사투리번역챌린지'], 'publishedAt': '2026-11-23T00:00:00Z'}),
                  ('bare0000001', '사투리 챌린지', 'p', {}), ('bare0000002', '사투리 #challenge', 'q', {}), ('bare0000003', '사투리 #챌린지', 'r', {})]
        got = self.challenge_of(videos)
        self.assertEqual((got['name'], got['channels'], got['video']['id']), ('사투리번역챌린지', 3, 'many0000002'))   # 가장 먼저 올라온 것
        shown = Y.collect('사투리', env=ENV, opener=self.world(videos, {}))[0]
        self.assertNotIn('many0000002', self.ids(shown))                                              # 목록에 두 번 나오지 않는다

    def test_no_challenge_when_fewer_than_three_channels(self):
        videos = [('few00000001', '사투리 #노래챌린지', 'x', {}), ('few00000002', '사투리 #노래챌린지', 'y', {}), ('solo0000001', '사투리 모음', 'z', {})]
        self.assertIsNone(self.challenge_of(videos))

    NOW = datetime.datetime(2026, 11, 30, 12, 0, tzinfo=datetime.timezone.utc)

    def test_names_ending_with_the_keyword_count_as_one_challenge(self):
        videos = [('name0000001', '요즘 유행하는 부산사투리 챌린지', 'a', {}), ('name0000002', '경상도사투리챌린지 도전', 'b', {}),
                  ('name0000003', '대구 사투리챌린지 해봄', 'c', {}), ('name0000004', '사투리 챌린지 #fyp', 'd', {})]
        for query in ['사투리', '사투리 챌린지']:
            got = Y.collect(query, env=ENV, opener=self.world(videos, {}), now=self.NOW)[1]
            self.assertEqual((got['name'], got['channels']), ('사투리챌린지', 4), query)

    def test_challenge_search_looks_back_a_month_without_an_extra_call(self):
        for period, after in [('3days', '2026-11-27T12:00:00Z'), ('week', '2026-11-23T12:00:00Z'), ('2weeks', '2026-11-16T12:00:00Z')]:
            seen = []
            Y.collect('축제', env=ENV, period=period, opener=answer({'items': []}, seen), now=self.NOW)
            self.assertEqual([parse_qs(urlsplit(r.full_url).query)['publishedAfter'] for r in seen], [[after], ['2026-10-31T12:00:00Z']], period)

    def test_challenge_inside_the_period_wins_over_a_bigger_older_one(self):
        recent = [('new%08d' % i, '사투리 #새챌린지', c, {'publishedAt': '2026-11-2%dT00:00:00Z' % (5 + i)}) for i, c in enumerate('abc')]
        older = [('old%08d' % i, '사투리 #옛챌린지', c, {'publishedAt': '2026-11-05T00:00:00Z', 'second': True}) for i, c in enumerate('defg')]
        got = Y.collect('사투리', env=ENV, opener=self.world(recent + older, {}), now=self.NOW)[1]
        self.assertEqual((got['name'], got['channels'], got['month']), ('새챌린지', 3, False))

    def test_older_challenge_is_marked_as_month_and_stays_out_of_the_list(self):
        videos = [('new00000001', '사투리 모음', 'z', {'publishedAt': '2026-11-28T00:00:00Z'}),
                  ('old00000001', '사투리 #옛챌린지', 'a', {'publishedAt': '2026-11-02T00:00:00Z', 'second': True}),
                  ('old00000002', '사투리 #옛챌린지', 'b', {'publishedAt': '2026-11-05T00:00:00Z', 'second': True}),
                  ('mid00000003', '사투리 #옛챌린지', 'c', {'publishedAt': '2026-11-26T00:00:00Z', 'second': True}),
                  ('mid00000004', '사투리 다른 영상', 'y', {'publishedAt': '2026-11-10T00:00:00Z', 'second': True})]
        shown, got = Y.collect('사투리', env=ENV, opener=self.world(videos, {}), now=self.NOW)
        self.assertEqual((got['name'], got['channels'], got['month'], got['video']['id']), ('옛챌린지', 3, True, 'old00000001'))
        self.assertEqual(self.ids(shown), ['new00000001'])   # 목록은 고른 기간의 첫 검색 결과만

    def test_challenge_pool_follows_korean_short_and_keyword_rules(self):
        videos = [('no000000001', '사투리 #댄스챌린지', 'a', {'duration': 'PT10M'}), ('no000000002', 'dialect #댄스챌린지 사투리', 'b', {'defaultAudioLanguage': 'en'}),
                  ('no000000003', '다른 주제 #댄스챌린지', 'c', {}), ('yes00000001', '사투리 #댄스챌린지', 'd', {})]
        self.assertIsNone(self.challenge_of(videos))

    def test_query_and_key_are_checked_before_calling(self):
        calls = []
        for bad in ['', ' ', 'a', 'a' * 101, None, 3]:
            with self.assertRaises(Y.SearchError, msg=bad) as e:
                Y.search(bad, env=ENV, opener=answer({}, calls))
            self.assertEqual(e.exception.status, 400)
        with self.assertRaises(Y.SearchError) as e:
            Y.search('축제', env={}, opener=answer({}, calls))
        self.assertEqual(e.exception.status, 503)
        self.assertEqual(calls, [])

    def test_failures_give_safe_reason(self):
        cases = [(403, {'error': {'errors': [{'reason': 'quotaExceeded'}]}}, 'quota'),
                 (429, {}, 'quota'),
                 (400, {'error': {'details': [{'reason': 'API_KEY_INVALID'}]}}, 'key'),
                 (403, {'error': {'errors': [{'reason': 'accessNotConfigured'}]}}, 'disabled'),
                 (403, {'error': {'details': [{'reason': 'API_KEY_SERVICE_BLOCKED'}]}}, 'blocked'),
                 (500, {'error': {'message': 'k' * 30}}, 'http500')]
        for code, body, reason in cases:
            with self.assertRaises(Y.SearchError) as e:
                Y.search('축제', env=ENV, opener=refuse(code, body))
            self.assertEqual(e.exception.reason, reason, body)
            self.assertNotIn('k' * 30, str(e.exception))

        def broken(request, timeout):
            raise OSError('k' * 30)
        with self.assertRaises(Y.SearchError) as e:
            Y.search('축제', env=ENV, opener=broken)
        self.assertEqual(e.exception.reason, 'network')
        self.assertNotIn('k' * 30, str(e.exception))


class Request_(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.environ.pop('DAESATU_TEST_SCHEMA', None)
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')

    def run_search(self, uid=1, body=None, opener=None):
        body = {'query': '사투리 축제', 'agree': True} if body is None else body
        return Y.handle(self.store, {'id': uid}, body, env=ENV, opener=opener or answer({'items': [ITEM]}))

    def test_agreement_is_required_and_query_is_not_recorded(self):
        for body in [{'query': '축제'}, {'query': '축제', 'agree': 'yes'}]:
            with self.assertRaises(Error):
                self.run_search(body=body)
        first = self.run_search()
        self.assertEqual((len(first['videos']), first['challenge']), (1, None))
        with self.store.db() as db:
            rows = [tuple(r) for r in db.execute('SELECT action,detail FROM audit')]
        self.assertEqual(rows, [('reference_search', 'results=1')])

    def test_failure_is_recorded_with_reason_only(self):
        with self.assertRaises(Error) as e:
            self.run_search(opener=refuse(403, {'error': {'errors': [{'reason': 'quotaExceeded'}]}}))
        self.assertEqual(e.exception.status, 503)
        with self.store.db() as db:
            self.assertEqual([tuple(r) for r in db.execute('SELECT action,detail FROM audit')], [('reference_search_failed', 'quota')])

    def test_per_user_and_whole_service_limits(self):
        for _ in range(Y.USER_HOUR):
            self.run_search(uid=1)
        with self.assertRaises(Error) as e:
            self.run_search(uid=1)
        self.assertEqual(e.exception.status, 429)
        used = Y.USER_HOUR
        uid = 2
        while used < Y.ALL_DAY:
            for _ in range(min(Y.USER_HOUR, Y.ALL_DAY - used)):
                self.run_search(uid=uid)
                used += 1
            uid += 1
        with self.assertRaises(Error) as e:
            self.run_search(uid=999)
        self.assertEqual(e.exception.status, 429)
        self.assertLessEqual(Y.ALL_DAY * 2, 100)     # 검색 한 번에 YouTube 검색을 2번 쓴다


if __name__ == '__main__':
    unittest.main()
