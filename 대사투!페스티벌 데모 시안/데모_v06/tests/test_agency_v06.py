"""외주업체: 공공기관 직원이 초대하고, 맡긴 기획안만 보고, 계약이 끝나면 접근이 끊긴다. 메일·문자는 보내지 않는다."""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from auth_v06 import Store, Error, password_hash, now
import plans_v06 as P

DAY = 86400


def until(days):
    return time.strftime('%Y-%m-%d', time.localtime(now() + days * DAY))


class AgencyBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'db.sqlite3')
        self.staff = self.person('daegu', 'A1', '김담당')
        self.mate = self.person('daegu', 'A2', '이담당')
        self.other = self.person('district_jung', 'J1', '박중구')
        self.boss = self.person('owner', 'OWNER', '최고', role='owner')

    def tearDown(self):
        self.tmp.cleanup()

    def person(self, org, eid, name, role='user'):
        with self.store.db() as db:
            uid = db.execute("INSERT INTO users(org_id,employee_id,name,password,role,status,method,contact,verified,consent_at,created_at) "
                             "VALUES(?,?,?,?,?,'approved','email','',1,?,?)",
                             (org, eid, name, password_hash('long-password-123'), role, now(), now())).lastrowid
        return self.store.user(uid)

    def invite(self, by=None, agency='(주)축제기획', days=180, org=None):
        return self.store.create_invite(by or self.staff, {'agency': agency, 'access_until': until(days), **({'org_id': org} if org else {})})

    def join(self, code, eid='AG1', contact='pm@festa-company.co.kr'):
        return self.store.register({'invite': code, 'employee_id': eid, 'name': '정외주', 'password': 'agency-password-1',
                                    'method': 'email', 'contact': contact, 'consent': True})

    def agency_user(self, **kw):
        u = self.join(self.invite(**kw)['code'])
        with self.store.db() as db:
            db.execute('INSERT INTO challenges VALUES(?,?,?,?,?)', (u['id'], 'salt:' + __import__('auth_v06').digest('salt123456'), now() + 600, 0, now()))
        return self.store.verify(u, '123456')


class InviteTests(AgencyBase):
    def test_staff_invites_and_agency_joins_with_any_company_email(self):
        inv = self.invite()
        self.assertGreaterEqual(len(inv['code']), 20)
        self.assertEqual((inv['org_name'], inv['agency']), ('대구광역시청 콘텐츠산업과', '(주)축제기획'))
        u = self.join(inv['code'])
        self.assertEqual((u['org_id'], u['agency'], u['status'], u['verified']), ('daegu', '(주)축제기획', 'pending', 0))
        self.assertEqual(u['invited_by'], self.staff['id'])
        self.assertGreater(u['access_until'], now() + 170 * DAY)

    def test_verifying_contact_approves_invited_agency_and_records_who_invited(self):
        u = self.agency_user()
        self.assertEqual((u['status'], u['verified']), ('approved', 1))
        self.assertIn('김담당', u['affiliation_note'])
        self.assertIn('(주)축제기획', u['affiliation_note'])
        self.assertEqual(self.store.public(u)['org_name'], '외주 · (주)축제기획 (대구광역시청 콘텐츠산업과)')
        self.assertTrue(self.store.public(u)['agency'])
        self.store.require_access(u)

    def test_invite_code_works_once_and_is_not_stored_in_plain_text(self):
        code = self.invite()['code']
        self.join(code)
        with self.assertRaises(Error):
            self.join(code, eid='AG2')
        with self.store.db() as db:
            self.assertFalse([r for r in db.execute('SELECT code FROM invites').fetchall() if r['code'] == code])

    def test_old_invite_expires(self):
        code = self.invite()['code']
        with mock.patch('auth_v06.now', lambda: int(time.time()) + 8 * DAY):
            with self.assertRaises(Error):
                self.join(code)

    def test_invite_info_shows_only_names(self):
        info = self.store.invite_info(self.invite()['code'])
        self.assertEqual(set(info), {'org_name', 'agency', 'access_until'})
        with self.assertRaises(Error):
            self.store.invite_info('nope')

    def test_contract_end_date_must_be_future_and_within_a_year(self):
        for days in (-1, 400):
            with self.assertRaises(Error):
                self.invite(days=days)
        with self.assertRaises(Error):
            self.invite(agency=' ')

    def test_agency_cannot_invite_more_people(self):
        with self.assertRaises(Error):
            self.invite(by=self.agency_user())

    def test_manager_cannot_invite(self):
        manager = self.person('manager', 'M1', '일반관리', role='manager')
        with self.assertRaises(Error):
            self.invite(by=manager, org='daegu')

    def test_agency_login_id_is_separate_from_staff_ids(self):
        u = self.join(self.invite()['code'], eid='A1')   # 직원 사원번호와 같아도 겹치지 않는다
        self.assertEqual(u['employee_id'], 'AG-A1')
        with self.assertRaises(Error):
            self.store.register({'org_id': 'daegu', 'employee_id': 'AG-X1', 'name': '최직원', 'password': 'staff-password-12',
                                 'method': 'email', 'contact': 'me@x.go.kr', 'consent': True})

    def test_owner_invites_for_a_chosen_org(self):
        inv = self.invite(by=self.boss, org='district_jung')
        self.assertEqual(self.join(inv['code'])['org_id'], 'district_jung')
        with self.assertRaises(Error):
            self.invite(by=self.boss, org='nowhere')

    def test_regular_staff_still_need_their_org_email_domain(self):
        with self.assertRaises(Error):
            self.store.register({'org_id': 'daegu', 'employee_id': 'Z1', 'name': '최직원', 'password': 'staff-password-12',
                                 'method': 'email', 'contact': 'me@festa-company.co.kr', 'consent': True})


class AccessTests(AgencyBase):
    def test_access_ends_after_contract_date(self):
        u = self.agency_user(days=10)
        self.store.require_access(u)
        with mock.patch('auth_v06.now', lambda: int(time.time()) + 12 * DAY):
            with self.assertRaises(Error) as e:
                self.store.require_access(self.store.user(u['id']))
        self.assertEqual(e.exception.status, 403)

    def test_staff_can_end_access_only_in_their_own_org(self):
        u = self.agency_user()
        with self.assertRaises(Error):
            self.store.end_agency(self.other, u['id'])
        with self.assertRaises(Error):
            self.store.end_agency(self.agency_user_from_other_invite(), u['id'])
        self.store.end_agency(self.mate, u['id'])
        with self.assertRaises(Error):
            self.store.require_access(self.store.user(u['id']))

    def agency_user_from_other_invite(self):
        u = self.join(self.invite(agency='다른업체')['code'], eid='AG9')
        with self.store.db() as db:
            db.execute("UPDATE users SET status='approved',verified=1 WHERE id=?", (u['id'],))
        return self.store.user(u['id'])

    def test_agency_members_lists_my_org_agencies_only(self):
        u = self.agency_user()
        self.assertEqual([m['id'] for m in self.store.agency_members(self.mate)], [u['id']])
        self.assertEqual(self.store.agency_members(self.other), [])
        with self.assertRaises(Error):
            self.store.agency_members(u)

    def test_staff_only_actions_reject_agency(self):
        self.store.require_staff(self.staff)
        self.store.require_staff(self.boss)
        with self.assertRaises(Error):
            self.store.require_staff(self.agency_user())


class AgencyPlanTests(AgencyBase):
    def work(self, u, name):
        w = self.store.workspace(u['id'])
        w['conditions'] = {'year': '2028', 'concept': '상권'}
        w['plan'] = {'festival_name': name}
        return self.store.save_workspace(u['id'], w)

    def saved(self, u, name):
        self.work(u, name)
        return P.save(self.store, u, self.store.workspace(u['id']), 'saved', [])[1]

    def test_agency_sees_only_its_own_and_delegated_plans(self):
        ag = self.agency_user()
        mine = self.saved(self.staff, '시청 기획안')
        self.saved(self.mate, '동료 기획안')
        own = self.saved(ag, '외주가 쓴 기획안')
        self.assertEqual([p['title'] for p in P.listing(self.store, ag)['plans']], ['외주가 쓴 기획안'])
        with self.assertRaises(Error):
            P.open_version(self.store, ag, mine['version_id'], self.store.workspace(ag['id']))
        P.delegate(self.store, self.staff, mine['plan_id'], ag['id'])
        self.assertEqual(sorted(p['title'] for p in P.listing(self.store, ag)['plans']), ['시청 기획안', '외주가 쓴 기획안'])
        P.open_version(self.store, ag, mine['version_id'], self.store.workspace(ag['id']))
        self.assertIn('외주가 쓴 기획안', [p['title'] for p in P.listing(self.store, self.mate)['plans']])   # 기관 직원은 외주 기획안도 본다
        self.assertEqual(P.listing(self.store, ag).get('people', []), [])   # 외주에게 기관 직원 명단을 주지 않는다
        self.assertTrue(own)

    def test_delegate_rules(self):
        ag = self.agency_user()
        plan = self.saved(self.staff, '시청 기획안')
        for who, target in ((self.mate, ag['id']), (ag, ag['id']), (self.staff, self.mate['id']), (self.other, ag['id'])):
            with self.assertRaises(Error):
                P.delegate(self.store, who, plan['plan_id'], target)
        P.delegate(self.store, self.staff, plan['plan_id'], ag['id'])
        with self.assertRaises(Error):   # 맡긴 사람이 아닌 동료는 되찾지 못한다(동료 임시저장·대화를 보게 되므로)
            P.delegate(self.store, self.mate, plan['plan_id'], self.mate['id'])
        P.delegate(self.store, self.staff, plan['plan_id'], self.staff['id'])
        self.assertEqual(P.listing(self.store, ag)['plans'], [])
        P.delegate(self.store, self.staff, plan['plan_id'], ag['id'])
        P.assign(self.store, self.boss, plan['plan_id'], self.mate['id'])   # 최고관리자는 담당자 변경으로 기관 직원에게 돌려준다
        self.assertEqual(P.listing(self.store, ag)['plans'], [])

    def test_agency_gets_plan_without_staff_chat_and_loses_copy_on_take_back(self):
        ag = self.agency_user()
        w = self.store.workspace(self.staff['id'])
        w['messages'] = [{'role': 'user', 'content': '내부 검토 메모'}]
        self.store.save_workspace(self.staff['id'], w)
        plan = self.saved(self.staff, '시청 기획안')
        P.delegate(self.store, self.staff, plan['plan_id'], ag['id'])
        opened, _ = P.open_version(self.store, ag, plan['version_id'], self.store.workspace(ag['id']))
        self.assertEqual(opened['messages'], [])
        self.assertEqual(opened['plan']['festival_name'], '시청 기획안')
        P.delegate(self.store, self.staff, plan['plan_id'], self.staff['id'])
        self.assertIsNone(self.store.workspace(ag['id'])['plan'])

    def test_agency_created_plan_can_be_taken_back_by_any_org_staff(self):
        ag = self.agency_user()
        own = self.saved(ag, '외주가 쓴 기획안')
        P.delegate(self.store, self.mate, own['plan_id'], self.mate['id'])

    def test_agency_cannot_pick_final_but_staff_can_for_agency_plan(self):
        ag = self.agency_user()
        own = self.saved(ag, '외주가 쓴 기획안')
        with self.assertRaises(Error):
            P.set_final(self.store, ag, own['version_id'])
        P.set_final(self.store, self.staff, own['version_id'])
        with self.assertRaises(Error):
            P.set_final(self.store, self.other, own['version_id'])
        colleague = self.saved(self.mate, '동료 기획안')
        with self.assertRaises(Error):
            P.set_final(self.store, self.staff, colleague['version_id'])   # 동료 직원의 기획안은 예전처럼 본인·최고관리자만


if __name__ == '__main__':
    unittest.main()
