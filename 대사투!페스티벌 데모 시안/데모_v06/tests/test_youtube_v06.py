"""참고 영상 검색 시험. 실제 YouTube 는 부르지 않는다."""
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
        self.assertEqual((url.netloc, url.path), ('www.googleapis.com', '/youtube/v3/search'))
        self.assertEqual((q['q'], q['type'], q['safeSearch'], q['maxResults']), (['대구 사투리'], ['video'], ['strict'], ['8']))
        self.assertNotIn('k' * 30, seen[0].full_url)
        self.assertEqual(seen[0].get_header('X-goog-api-key'), 'k' * 30)

    def test_result_keeps_title_and_drops_unsafe_values(self):
        bad_id = {'id': {'videoId': '"><script>'}, 'snippet': ITEM['snippet']}
        bad_thumb = {'id': {'videoId': 'ABCDEFGHIJK'}, 'snippet': dict(ITEM['snippet'], thumbnails={'medium': {'url': 'https://evil.example/a.jpg'}})}
        got = Y.search('x축제', env=ENV, opener=answer({'items': [ITEM, bad_id, bad_thumb, {'id': {}}]}))
        self.assertEqual([v['id'] for v in got], ['abcdefghijk', 'ABCDEFGHIJK'])
        self.assertEqual(got[0], {'id': 'abcdefghijk', 'url': 'https://www.youtube.com/watch?v=abcdefghijk', 'title': "사투리 & 축제 '맛'",
                                  'channel': '대구', 'published': '2026-11-20', 'thumbnail': 'https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg'})
        self.assertEqual(got[1]['thumbnail'], '')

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
        body = {'query': '대구 사투리 비밀검색어', 'agree': True} if body is None else body
        return Y.handle(self.store, {'id': uid}, body, env=ENV, opener=opener or answer({'items': [ITEM]}))

    def test_agreement_is_required_and_query_is_not_recorded(self):
        for body in [{'query': '축제'}, {'query': '축제', 'agree': 'yes'}]:
            with self.assertRaises(Error):
                self.run_search(body=body)
        self.assertEqual(len(self.run_search()['videos']), 1)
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
        self.assertLess(Y.ALL_DAY, 100)


if __name__ == '__main__':
    unittest.main()
