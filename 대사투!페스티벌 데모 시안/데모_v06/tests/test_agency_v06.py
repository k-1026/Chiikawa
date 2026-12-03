"""외주업체 초대·맡기기는 웹에서 뺐다. 예전에 만든 외주 계정이 남아 있어도 제한(계약 종료·기관 직원 전용·기획안 범위)은 지킨다."""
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

    def agency_user(self, days=180):
        """예전에 초대로 만든 외주 계정(지금은 새로 만들 수 없다)."""
        with self.store.db() as db:
            uid = db.execute("INSERT INTO users(org_id,employee_id,name,password,role,status,method,contact,verified,consent_at,created_at,agency,access_until) "
                             "VALUES('daegu','AG-1','정외주',?,'user','approved','email','',1,?,?,'(주)축제기획',?)",
                             (password_hash('long-password-123'), now(), now(), now() + days * DAY)).lastrowid
        return self.store.user(uid)


class Removed(AgencyBase):
    def test_invite_and_delegate_are_gone(self):
        for name in ('create_invite', 'invite_info', 'register_invited', 'agency_members', 'end_agency'):
            self.assertFalse(hasattr(self.store, name), name)
        self.assertFalse(hasattr(P, 'delegate'))
        # 예전 초대 코드를 붙여 가입해도 일반 가입 규칙(기관 선택)을 따른다
        with self.assertRaises(Error):
            self.store.register({'invite': 'x' * 32, 'employee_id': 'AG1', 'name': '정외주', 'password': 'agency-password-1',
                                 'method': 'email', 'contact': 'pm@festa-company.co.kr', 'consent': True})


class AccessTests(AgencyBase):
    def test_access_ends_after_contract_date(self):
        u = self.agency_user(days=10)
        self.store.require_access(u)
        with mock.patch('auth_v06.now', lambda: int(time.time()) + 12 * DAY):
            with self.assertRaises(Error) as e:
                self.store.require_access(self.store.user(u['id']))
        self.assertEqual(e.exception.status, 403)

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

    def test_old_agency_account_sees_only_its_own_plans(self):
        ag = self.agency_user()
        mine = self.saved(self.staff, '시청 기획안')
        self.saved(self.mate, '동료 기획안')
        own = self.saved(ag, '외주가 쓴 기획안')
        self.assertEqual([p['title'] for p in P.listing(self.store, ag)['plans']], ['외주가 쓴 기획안'])
        with self.assertRaises(Error):
            P.open_version(self.store, ag, mine['version_id'], self.store.workspace(ag['id']))
        self.assertIn('외주가 쓴 기획안', [p['title'] for p in P.listing(self.store, self.mate)['plans']])   # 기관 직원은 외주 기획안도 본다
        self.assertEqual(P.listing(self.store, ag).get('people', []), [])   # 외주에게 기관 직원 명단을 주지 않는다
        self.assertTrue(own)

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
