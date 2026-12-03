import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from auth_v06 import Store,Error,password_hash,now
import plans_v06 as P


class PlanStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'db.sqlite3')
        self.a=self.person('daegu','A1','김담당');self.b=self.person('daegu','B1','이담당')
        self.x=self.person('other','X1','박타관');self.boss=self.person('owner','O1','최고',role='owner')
    def tearDown(self):self.tmp.cleanup()
    def person(self,org,eid,name,role='user'):
        with self.store.db() as db:
            uid=db.execute("INSERT INTO users(org_id,employee_id,name,password,role,status,method,contact,verified,consent_at,created_at) VALUES(?,?,?,?,?,'approved','email','',1,?,?)",(org,eid,name,password_hash('long-password-123'),role,now(),now())).lastrowid
        return self.store.user(uid)
    def work(self,u,plan=True,**cond):
        w=self.store.workspace(u['id']);w['conditions']={'year':'2028','concept':'상권',**cond}
        if plan:w['plan']={'festival_name':'대사투 2028'}
        return self.store.save_workspace(u['id'],w)
    def save(self,u,state,w=None):
        return P.save(self.store,u,w or self.store.workspace(u['id']),state,[])
    def plans(self,u):return P.listing(self.store,u)['plans']

    def test_draft_is_overwritten_then_becomes_saved_and_edit_makes_new_version(self):
        self.work(self.a,plan=False);_,d1=self.save(self.a,'draft')
        self.work(self.a,concept='세대 공감');_,d2=self.save(self.a,'draft')
        self.assertEqual(d1['version_id'],d2['version_id'])
        _,s1=self.save(self.a,'saved');self.assertEqual((s1['number'],s1['version_id']),(1,d1['version_id']))
        self.work(self.a,concept='외지인 환영');_,s2=self.save(self.a,'saved')
        self.assertEqual(s2['number'],2)
        versions=self.plans(self.a)[0]['versions']
        self.assertEqual([v['number'] for v in versions],[1,2]);self.assertEqual(versions[1]['from_number'],1)
        self.assertIn('컨셉',versions[1]['note'])
        w,_=P.open_version(self.store,self.a,s1['version_id'],self.store.workspace(self.a['id']))
        self.assertEqual(w['conditions']['concept'],'세대 공감')  # v1 은 그대로

    def test_view_reads_a_version_without_touching_the_work(self):
        self.work(self.a);_,s1=self.save(self.a,'saved')
        w=self.store.workspace(self.a['id']);w['plan']={'festival_name':'바뀐 이름'};self.store.save_workspace(self.a['id'],w)
        out=P.view(self.store,self.a,s1['version_id'])
        self.assertEqual((out['number'],out['plan']['festival_name']),(1,'대사투 2028'))
        self.assertEqual(self.store.workspace(self.a['id'])['plan']['festival_name'],'바뀐 이름')
        self.assertEqual(P.view(self.store,self.b,s1['version_id'])['number'],1)   # 같은 기관은 저장본을 볼 수 있다
        with self.assertRaises(Error):P.view(self.store,self.x,s1['version_id'])

    def test_save_requires_year_and_plan(self):
        with self.assertRaises(Error):self.save(self.a,'draft')
        self.work(self.a,plan=False)
        with self.assertRaises(Error):self.save(self.a,'saved')

    def test_visibility_copy_and_other_org(self):
        self.work(self.a);_,s=self.save(self.a,'saved')
        self.work(self.a,concept='작성 중');_,d=self.save(self.a,'draft')
        self.assertEqual([v['state'] for v in self.plans(self.b)[0]['versions']],['saved'])
        self.assertEqual(self.plans(self.x),[])
        for who,vid in [(self.b,d['version_id']),(self.x,s['version_id'])]:
            with self.assertRaises(Error):P.open_version(self.store,who,vid,self.store.workspace(who['id']))
        w,chosen=P.open_version(self.store,self.b,s['version_id'],self.store.workspace(self.b['id']))
        self.assertIsNone(w['source']);self.assertIsNone(chosen)
        _,mine=self.save(self.b,'saved',w)  # 복사본은 새 기획안
        self.assertNotEqual(mine['plan_id'],s['plan_id']);self.assertEqual(mine['number'],1)

    def test_unfinished_draft_is_not_silently_overwritten(self):
        self.work(self.a);_,s=self.save(self.a,'saved')
        self.work(self.a,concept='작성 중');self.save(self.a,'draft')
        w,_=P.open_version(self.store,self.a,s['version_id'],self.store.workspace(self.a['id']))
        with self.assertRaises(Error) as e:self.save(self.a,'draft',w)
        self.assertEqual(e.exception.status,409)

    def test_one_final_per_org_and_year(self):
        self.work(self.a);_,one=self.save(self.a,'saved')
        self.work(self.b);_,two=self.save(self.b,'saved')
        P.set_final(self.store,self.a,one['version_id']);P.set_final(self.store,self.b,two['version_id'])
        finals=[v['id'] for pl in self.plans(self.a) for v in pl['versions'] if v['final']]
        self.assertEqual(finals,[two['version_id']])
        with self.assertRaises(Error):P.set_final(self.store,self.b,one['version_id'])
        self.work(self.a,concept='초안');_,d=self.save(self.a,'draft')
        with self.assertRaises(Error):P.set_final(self.store,self.a,d['version_id'])

    def test_plans_survive_suspended_or_deleted_account_and_can_be_handed_over(self):
        self.work(self.a);_,s=self.save(self.a,'saved');self.work(self.a,concept='작성 중');_,d=self.save(self.a,'draft')
        with self.assertRaises(Error):P.assign(self.store,self.b,s['plan_id'],self.b['id'])
        with self.assertRaises(Error):P.assign(self.store,self.boss,s['plan_id'],self.x['id'])
        with self.store.db() as db:db.execute('DELETE FROM users WHERE id=?',(self.a['id'],))
        seen=self.plans(self.b)[0];self.assertEqual((seen['author_name'],len(seen['versions'])),('이전 담당자',1))
        P.assign(self.store,self.boss,s['plan_id'],self.b['id'])
        taken=self.plans(self.b)[0];self.assertTrue(taken['mine']);self.assertEqual(len(taken['versions']),2)
        w,_=P.open_version(self.store,self.b,d['version_id'],self.store.workspace(self.b['id']))
        _,done=self.save(self.b,'saved',w);self.assertEqual(done['version_id'],d['version_id'])


if __name__=='__main__':unittest.main()
