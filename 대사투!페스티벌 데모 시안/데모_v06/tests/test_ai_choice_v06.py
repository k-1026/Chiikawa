"""유료 AI 선택: 허용 계정·하루 횟수·뒤에서 처리하기. 실제 AI 를 부르지 않는다."""
import http.cookiejar
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
for folder in ('backend', 'ai_v06', 'tests'):
    sys.path.insert(0, str(ROOT / folder))

import ai_choice_v06 as AC  # noqa: E402
import jobs_v06 as J  # noqa: E402
import server_v06 as server  # noqa: E402
from agent_core import models  # noqa: E402
from auth_v06 import Error, Store  # noqa: E402

KEYS = {'ANTHROPIC_API_KEY': 'test-a', 'OPENAI_API_KEY': 'test-o'}
NO_KEYS = {'ANTHROPIC_API_KEY': '', 'OPENAI_API_KEY': ''}
MANAGER = {'id': 7, 'role': 'manager'}
OWNER = {'id': 1, 'role': 'owner'}


def status_of(call):
    try:
        call()
    except Error as e:
        return e.status
    return 200


class ParseTest(unittest.TestCase):
    def test_free_is_default(self):
        for value in (None, [], ['free']):
            self.assertEqual(AC.parse(value), [])

    def test_three_choices(self):
        # Claude+GPT, GPT+API, Claude+API
        for value in (['claude', 'gpt'], ['gpt'], ['claude']):
            self.assertEqual(AC.parse(value), value)

    def test_free_and_paid_cannot_mix_and_unknown_is_refused(self):
        for value in (['free', 'claude'], ['llama'], ['claude', 'claude'], 'claude', [1], ['claude', 'gpt', 'claude']):
            self.assertEqual(status_of(lambda: AC.parse(value)), 400, value)


class AreaTest(unittest.TestCase):
    """Claude 는 축제 기획, GPT 는 마케팅 문구와 굿즈 시안 이미지. 고르지 않은 쪽은 기존 API."""
    PLANNING = ('/api/chat', '/api/chat/edit', '/api/plan', '/api/plan/narrative')
    MARKETING = ('/api/marketing/carousel', '/api/goods/design')

    def test_who_does_what(self):
        for ids, planning, marketing in ((['claude', 'gpt'], 'claude', 'gpt'), (['gpt'], None, 'gpt'),
                                         (['claude'], 'claude', None), ([], None, None)):
            for path in self.PLANNING:
                self.assertEqual(AC.for_route(ids, path), planning, (ids, path))
            for path in self.MARKETING:
                self.assertEqual(AC.for_route(ids, path), marketing, (ids, path))

    def test_order_does_not_matter_and_other_routes_stay_free(self):
        self.assertEqual(AC.for_route(['gpt', 'claude'], '/api/plan'), 'claude')
        self.assertIsNone(AC.for_route(['claude', 'gpt'], '/api/goods/recommend'))


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')

    def test_options_show_connection_without_keys_in_them(self):
        with mock.patch.dict(os.environ, {**NO_KEYS, 'OPENAI_API_KEY': 'secret-value'}):
            options = AC.options()
        self.assertEqual([(o['id'], o['connected']) for o in options], [('claude', False), ('gpt', True)])
        self.assertNotIn('secret-value', json.dumps(options))

    def test_only_owner_and_allowed_accounts(self):
        self.assertTrue(AC.allowed(self.store, OWNER))
        self.assertFalse(AC.allowed(self.store, MANAGER))
        self.store.set_paid_user(MANAGER['id'], True)
        self.assertTrue(AC.allowed(self.store, MANAGER))
        self.store.set_paid_user(MANAGER['id'], False)
        self.assertFalse(AC.allowed(self.store, MANAGER))

    def test_allow_list_is_not_shown_as_an_organisation(self):
        self.store.set_paid_user(5, True)
        self.assertNotIn('_paid_ai', [o['id'] for o in self.store.status()['orgs']])

    def test_check_order(self):
        with mock.patch.dict(os.environ, KEYS):
            self.assertEqual(status_of(lambda: AC.check(self.store, MANAGER, 'claude')), 403)
        with mock.patch.dict(os.environ, NO_KEYS):
            self.assertEqual(status_of(lambda: AC.check(self.store, OWNER, 'claude')), 400)

    def test_daily_limit(self):
        with mock.patch.dict(os.environ, {**KEYS, 'PAID_AI_DAILY_LIMIT': '2'}):
            self.assertEqual(AC.remaining(self.store, OWNER), 2)
            for _ in range(2):
                AC.start(self.store, OWNER, {'ai': ['claude']}, '/api/plan')
            self.assertEqual(AC.remaining(self.store, OWNER), 0)
            self.assertEqual(status_of(lambda: AC.start(self.store, OWNER, {'ai': ['claude']}, '/api/plan')), 429)

    def test_simulation_subscription_is_not_counted(self):
        # 시뮬레이션: API 키 없이 내 Claude 구독(LOCAL_CLAUDE=1)으로 쓰면 횟수를 세지도 막지도 않는다
        sub = {**NO_KEYS, 'LOCAL_CLAUDE': '1', 'PAID_AI_DAILY_LIMIT': '0'}
        with mock.patch.dict(os.environ, sub), mock.patch.object(models, 'claude_model', lambda: 'claude-sub'):
            self.assertTrue(AC.unlimited('claude'))
            for _ in range(3):
                self.assertEqual(AC.start(self.store, OWNER, {'ai': ['claude']}, '/api/plan'), 'claude-sub')
        with mock.patch.dict(os.environ, {**KEYS, 'LOCAL_CLAUDE': '1'}):
            self.assertFalse(AC.unlimited('claude'))   # 배포 사이트(API 키)는 언제나 센다
            left = AC.remaining(self.store, OWNER)
            AC.start(self.store, OWNER, {'ai': ['claude']}, '/api/plan')
            self.assertEqual(AC.remaining(self.store, OWNER), left - 1)

    def test_bad_limit_setting_falls_back_and_zero_blocks(self):
        for value, expected in (('', 10), ('abc', 10), ('-3', 10), ('0', 0)):
            with mock.patch.dict(os.environ, {'PAID_AI_DAILY_LIMIT': value}):
                self.assertEqual(AC.daily_limit(), expected, value)

    def test_start_builds_the_model_for_that_area(self):
        both = {'ai': ['claude', 'gpt']}
        with mock.patch.dict(os.environ, KEYS):
            self.assertIsInstance(AC.start(self.store, OWNER, both, '/api/plan'), models.ClaudeModel)
            self.assertIsInstance(AC.start(self.store, OWNER, both, '/api/marketing/carousel'), models.OpenAIResponsesModel)
            self.assertIsNone(AC.start(self.store, MANAGER, {}, '/api/plan'))   # 무료는 허용 여부와 무관
            # 그 화면의 담당이 선택에 없으면 무료이고, 유료 횟수를 쓰지 않는다
            left = AC.remaining(self.store, OWNER)
            self.assertIsNone(AC.start(self.store, OWNER, {'ai': ['gpt']}, '/api/plan'))
            self.assertEqual(AC.remaining(self.store, OWNER), left)

    def test_unused_area_does_not_need_its_key(self):
        with mock.patch.dict(os.environ, {**NO_KEYS, 'ANTHROPIC_API_KEY': 'k'}):
            self.assertIsNone(AC.start(self.store, OWNER, {'ai': ['claude']}, '/api/marketing/carousel'))


class JobsTest(unittest.TestCase):
    def wait(self, jobs, uid, job):
        for _ in range(200):
            state = jobs.get(uid, job)
            if state['state'] != 'running':
                return state
            time.sleep(0.01)
        self.fail('작업이 끝나지 않음')

    def test_result_error_and_owner_only(self):
        jobs = J.Jobs()
        job = jobs.start(1, lambda: {'ok': 1})
        self.assertEqual(self.wait(jobs, 1, job), {'state': 'done', 'result': {'ok': 1}})
        self.assertEqual(status_of(lambda: jobs.get(2, job)), 404)

        def known():
            raise Error('알려진 문제', 429)

        def unknown():
            raise RuntimeError('내부-비밀')

        self.assertEqual(self.wait(jobs, 1, jobs.start(1, known)), {'state': 'error', 'error': '알려진 문제', 'status': 429})
        hidden = self.wait(jobs, 1, jobs.start(1, unknown))
        self.assertEqual(hidden['status'], 500)
        self.assertNotIn('내부-비밀', hidden['error'])

    def test_one_running_job_per_user_and_old_results_are_dropped(self):
        clock = [1000]
        jobs = J.Jobs(clock=lambda: clock[0])
        release = threading.Event()
        first = jobs.start(1, lambda: release.wait(5) and {})
        self.assertEqual(status_of(lambda: jobs.start(1, dict)), 409)
        other = jobs.start(2, dict)
        release.set()
        self.wait(jobs, 1, first)
        self.wait(jobs, 2, other)
        clock[0] += J.KEEP_SECONDS + 1
        jobs.start(1, dict)
        self.assertEqual(status_of(lambda: jobs.get(2, other)), 404)

    def test_youtube_and_instagram_run_at_the_same_time(self):
        # 유튜브 영상을 만드는 동안 인스타그램을 만들 수 있다. 같은 종류는 한 번에 하나.
        jobs, release = J.Jobs(), threading.Event()
        video = jobs.start(1, lambda: release.wait(5) and {}, kind='youtube')
        insta = jobs.start(1, lambda: release.wait(5) and {}, kind='instagram')
        self.assertEqual(status_of(lambda: jobs.start(1, dict, kind='youtube')), 409)
        self.assertEqual(status_of(lambda: jobs.start(1, dict, kind='instagram')), 409)
        plan = jobs.start(1, dict)   # 축제 기획도 따로
        release.set()
        for job in (video, insta, plan):
            self.assertEqual(self.wait(jobs, 1, job)['state'], 'done')

    def test_routes_get_their_own_kind(self):
        import server_v06 as SV
        self.assertEqual(SV.job_kind('/api/marketing/make'), 'youtube')
        self.assertEqual(SV.job_kind('/api/marketing/make', {'where': 'reels'}), 'reels')   # 쇼츠와 릴스는 동시에 돈다
        self.assertEqual(SV.job_kind('/api/marketing/make', {'where': 'shorts'}), 'youtube')
        self.assertEqual(SV.job_kind('/api/marketing/cardnews-agent'), 'instagram')
        self.assertEqual(SV.job_kind('/api/marketing/carousel'), 'instagram')
        for p in ('/api/chat', '/api/plan', '/api/goods/design'):
            self.assertEqual(SV.job_kind(p), 'ai')


SLIDES = json.dumps({'slides': [{'headline': '제목%d' % i, 'body': '글'} for i in range(6)],
                     'caption': {'text': '게시 글', 'hashtags': []}, 'alt': '설명'})


class Fake:
    def __init__(self, *replies):
        self.replies = list(replies)

    def ask(self, prompt, system='', **options):
        return self.replies.pop(0)


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.old_store = server.STORE
        server.STORE = Store(Path(cls.tmp.name) / 'db.sqlite3')
        cls.user = server.STORE.provision_manager('유료시험담당', 'Paid-private-2026!')
        cls.other = server.STORE.provision_manager('다른담당', 'Paid-private-2026!')
        cls.srv = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        cls.srv.daemon_threads = True
        cls.base = 'http://127.0.0.1:%d' % cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        server.STORE = cls.old_store
        cls.tmp.cleanup()

    def setUp(self):
        with server.STORE.db() as db:
            db.execute('DELETE FROM rates')
        server.STORE.set_paid_user(self.user['id'], False)

    def client(self, user):
        opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        token = ['']

        def call(path, body=None):
            headers = {'Origin': self.base}
            if body is not None:
                headers.update({'Content-Type': 'application/json', 'X-CSRF-Token': token[0]})
            request = Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
            try:
                with opener.open(request) as res:
                    out = res.status, json.loads(res.read())
            except HTTPError as e:
                with e:
                    out = e.code, json.loads(e.read())
            if out[1].get('csrf'):
                token[0] = out[1]['csrf']
            return out

        call('/api/me')
        code, _ = call('/api/login', {'employee_id': user['name'], 'password': 'Paid-private-2026!'})
        self.assertEqual(code, 200)
        return call

    def finish(self, call, job):
        for _ in range(300):
            code, state = call('/api/jobs/' + job)
            if code != 200 or state['state'] != 'running':
                return code, state
            time.sleep(0.01)
        self.fail('작업이 끝나지 않음')

    def test_options(self):
        call = self.client(self.user)
        with mock.patch.dict(os.environ, {**NO_KEYS, 'ANTHROPIC_API_KEY': 'k'}):
            code, data = call('/api/ai/options')
        self.assertEqual(code, 200)
        self.assertEqual((data['allowed'], data['limit'], data['remaining']), (False, 10, 10))
        self.assertEqual([o['connected'] for o in data['options']], [True, False])

    def test_paid_choice_is_refused_without_permission(self):
        call = self.client(self.user)
        with mock.patch.dict(os.environ, KEYS):
            code, data = call('/api/marketing/carousel', {'topic': '축제 알림', 'ai': ['gpt']})
        self.assertEqual(code, 403)
        self.assertNotIn('job', data)

    def run_paid(self, call, path, body):
        code, data = call(path, body)
        self.assertEqual(code, 202, data)
        code, state = self.finish(call, data['job'])
        self.assertEqual(code, 200)
        return data['job'], state

    def allow(self):
        server.STORE.set_paid_user(self.user['id'], True)
        return self.client(self.user)

    def test_carousel_uses_gpt_in_background(self):
        call = self.allow()
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(models, 'gpt_model', lambda: Fake(SLIDES)):
            job, state = self.run_paid(call, '/api/marketing/carousel', {'topic': '축제 알림', 'ai': ['claude', 'gpt']})
            self.assertEqual(state['state'], 'done', state)
            self.assertEqual(len(state['result']['slides']), 6)
            self.assertEqual(call('/api/ai/options')[1]['remaining'], 9)
        self.assertEqual(self.client(self.other)('/api/jobs/' + job)[0], 404)

    def test_carousel_stays_free_when_only_claude_is_chosen(self):
        call = self.client(self.user)   # 유료 허용이 없어도 무료 화면은 된다
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(models, 'default_model', lambda *a: Fake(SLIDES)), \
                mock.patch.object(models, 'claude_model', side_effect=AssertionError('유료를 부름')), \
                mock.patch.object(Fake, 'complete', lambda self, *a, **k: {'text': self.replies.pop(0)}, create=True):
            code, data = call('/api/marketing/carousel', {'topic': '축제 알림', 'ai': ['claude']})
        self.assertEqual(code, 200, data)
        self.assertNotIn('job', data)

    def test_my_gpt_photo_mode_also_makes_quick_free_drafts(self):
        import goods_v06 as G
        call = self.allow()
        seen = []

        class Mine:
            makes_photos = True
            def __call__(self, prompt): return 'gpt'
            def photo(self, prompt, refs): return 'gpt'

        def create(store, uid, item, concept, count, who, year, pose_mode, image=None, pose_request='', on_done=None, **kw):
            seen.append(kw.get('quick'))
            return [{'id': 'x'}]
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(G, 'create', create), mock.patch.object(G, 'gpt_image', Mine):
            self.run_paid(call, '/api/goods/design', {'item': 'keyring', 'concept': '사투리', 'ai': ['gpt']})
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(G, 'create', create), \
                mock.patch.object(G, 'gpt_image', lambda: lambda prompt: 'gpt'):
            self.run_paid(call, '/api/goods/design', {'item': 'keyring', 'concept': '사투리', 'ai': ['gpt']})
        self.assertEqual(seen, [True, None])   # 내 계정 실물 시안일 때만 빠른 시안을 같이 만든다

    def test_goods_images_use_gpt_in_background(self):
        import goods_v06 as G
        call = self.allow()
        made = []

        def create(store, uid, item, concept, count, who, year, pose_mode, image=None, pose_request='', on_done=None):
            made.append(image('배경 지시문') if image else None)
            return [{'id': 'x'}]

        with mock.patch.dict(os.environ, KEYS), mock.patch.object(G, 'create', create), \
                mock.patch.object(G, 'gpt_image', lambda: lambda prompt: 'gpt:' + prompt):
            _, state = self.run_paid(call, '/api/goods/design', {'item': 'keyring', 'concept': '사투리', 'ai': ['gpt']})
            self.assertEqual(state['result']['designs'], [{'id': 'x'}])
            self.assertEqual(call('/api/ai/options')[1]['remaining'], 9)
            code, data = call('/api/goods/design', {'item': 'keyring', 'concept': '사투리', 'ai': ['claude']})
        self.assertEqual(code, 200, data)
        self.assertEqual(made, ['gpt:배경 지시문', None])

    def test_goods_without_a_new_image_does_not_use_up_the_limit(self):
        import goods_v06 as G
        call = self.allow()
        with mock.patch.dict(os.environ, KEYS), mock.patch.object(G, 'create', lambda *a, **k: []), \
                mock.patch.object(G, 'gpt_image', lambda: lambda prompt: 'x'):
            self.run_paid(call, '/api/goods/design', {'item': 'keyring', 'concept': '사투리', 'ai': ['gpt']})
            self.assertEqual(call('/api/ai/options')[1]['remaining'], 10)

    def test_input_error_does_not_use_up_the_limit(self):
        call = self.allow()
        with mock.patch.dict(os.environ, KEYS):
            _, state = self.run_paid(call, '/api/marketing/carousel', {'topic': '', 'ai': ['gpt']})
            self.assertEqual((state['state'], state['status']), ('error', 400))
            self.assertEqual(call('/api/ai/options')[1]['remaining'], 10)

    def test_only_owner_can_allow_accounts(self):
        call = self.client(self.user)
        code, _ = call('/api/admin/users/%d/paid-ai' % self.user['id'], {'allowed': True})
        self.assertEqual(code, 403)
        self.assertFalse(AC.allowed(server.STORE, self.user))


if __name__ == '__main__':
    unittest.main()
