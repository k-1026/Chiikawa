import json
import re
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from cryptography.fernet import Fernet
from auth_v06 import Store,Error,password_hash,now,digest
from pg_store_v06 import translate
import sns_store_v06
from sns_store_v06 import Sns,ACTIVE

TABLES=('sns_accounts','sns_posters','sns_states','sns_jobs')
SQL=Path(__file__).resolve().parents[1]/'supabase/007_sns.sql'
TITLE_SQL=Path(__file__).resolve().parents[1]/'supabase/009_sns_title.sql'


class SnsStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'db.sqlite3')
        self.time=1_000_000;self.key=Fernet.generate_key().decode()
        self.sns=self.make({'SNS_TOKEN_KEY':self.key})
        self.manager=self.store.provision_manager('김담당','manager-pass-123')
        self.owner=self.person('최고','owner')
        self.other=self.store.provision_manager('이담당','manager-pass-456')
    def tearDown(self):self.tmp.cleanup()
    def make(self,env):return Sns(self.store,env=env,clock=lambda:self.time)
    def person(self,name,role):
        with self.store.db() as db:
            uid=db.execute("INSERT INTO users(org_id,employee_id,name,password,role,status,method,contact,verified,consent_at,created_at) VALUES(?,?,?,?,?,'approved','email','',1,?,?)",(role,name,name,password_hash('long-password-123'),role,now(),now())).lastrowid
        return self.store.user(uid)
    def rows(self,table):
        with self.store.db() as db:return [dict(r) for r in db.execute('SELECT * FROM '+table)]
    def error(self,status,call,*args):
        with self.assertRaises(Error) as c:call(*args)
        self.assertEqual(c.exception.status,status)
        return str(c.exception)
    def connect(self,sns=None):
        (sns or self.sns).save_account('youtube','UC1','대사투 공식',{'access_token':'AT-secret','refresh_token':'RT-secret'},self.time+3600,self.owner['id'])

    def test_disabled_without_valid_key(self):
        for env in ({},{'SNS_TOKEN_KEY':''},{'SNS_TOKEN_KEY':'abc'},{'SNS_TOKEN_KEY':'한글 키'}):
            s=self.make(env)
            self.assertFalse(s.enabled());self.assertFalse(s.can_post(self.owner))
            self.error(503,self.connect,s)
        self.assertTrue(self.sns.enabled())

    def test_disabled_writes_raise_and_reads_are_empty(self):
        self.connect();self.sns.set_poster(self.owner,self.manager['id'],True)
        self.sns.create_job('job-0000000000000001',self.owner['id'],'youtube','video','UC1','fp','i1')
        s=self.make({})
        for call,args in [(s.update_tokens,('youtube',{},1)),(s.mark_reconnect,('youtube',)),(s.delete_account,('youtube',)),
                (s.set_poster,(self.owner,self.manager['id'],True)),(s.create_state,('youtube',1,'d')),(s.put_code,('youtube','x','c')),
                (s.take_state,('x',1,'d')),(s.create_job,('job-0000000000000002',1,'youtube','video','UC1','fp2','i1')),
                (s.move,('job-0000000000000001',('uploading',),'done')),(s.touch,('job-0000000000000001',))]:
            message=self.error(503,call,*args)
            self.assertRegex(message,'[가-힣]')
        self.assertIsNone(s.account('youtube'));self.assertFalse(s.public_account('youtube')['connected'])
        self.assertIsNone(s.job('job-0000000000000001'));self.assertEqual(s.jobs(None),[])
        self.assertFalse(s.can_post(self.manager));self.error(503,s.require_poster,self.owner)
        self.error(401,s.require_poster,None)

    def test_missing_table_disables_until_it_exists(self):
        for table in TABLES:
            with self.subTest(table=table):
                sns=self.make({'SNS_TOKEN_KEY':self.key})
                with self.store.db() as db:db.execute('DROP TABLE '+table)
                self.assertFalse(sns.enabled());self.assertFalse(sns.can_post(self.owner))
                self.error(503,self.connect,sns)
                self.make({'SNS_TOKEN_KEY':self.key})  # SQLite 는 다시 만든다
                self.assertTrue(sns.enabled())  # 실패는 기억하지 않는다
                self.assertTrue(sns.can_post(self.owner))

    def test_construction_never_touches_postgres(self):
        class Broken:
            pg=object();calls=0
            @contextmanager
            def db(self):
                Broken.calls+=1;raise RuntimeError('relation does not exist')
                yield
        sns=Sns(Broken(),env={'SNS_TOKEN_KEY':self.key})
        self.assertEqual(Broken.calls,0)
        self.assertFalse(sns.enabled());self.assertFalse(sns.can_post(self.owner))

    def test_tokens_are_encrypted_at_rest(self):
        self.connect()
        secret=self.rows('sns_accounts')[0]['secret']
        self.assertNotIn('AT-secret',secret);self.assertNotIn('RT-secret',secret)
        a=self.sns.account('youtube')
        self.assertEqual(a['tokens'],{'access_token':'AT-secret','refresh_token':'RT-secret'})
        self.assertEqual((a['account_id'],a['name'],a['connected_by'],a['connected_at'],a['refreshed_at'],a['needs_reconnect']),('UC1','대사투 공식',self.owner['id'],self.time,self.time,False))
        public=self.sns.public_account('youtube')
        self.assertEqual(public,{'connected':True,'name':'대사투 공식','account_id':'UC1','needs_reconnect':False,'expires_at':self.time+3600})
        text=json.dumps(public)
        for hidden in ('AT-secret','RT-secret',secret):self.assertNotIn(hidden,text)
        self.assertIsNone(self.sns.account('instagram'))
        self.assertEqual(self.sns.public_account('instagram'),{'connected':False,'name':'','account_id':'','needs_reconnect':False,'expires_at':0})

    def test_update_reconnect_replace_delete(self):
        self.connect();self.sns.mark_reconnect('youtube')
        self.assertTrue(self.sns.public_account('youtube')['needs_reconnect'])
        self.connect();self.assertFalse(self.sns.account('youtube')['needs_reconnect'])
        self.assertEqual(len(self.rows('sns_accounts')),1)
        self.time+=100;self.sns.update_tokens('youtube',{'access_token':'AT2'},self.time+60)
        a=self.sns.account('youtube')
        self.assertEqual((a['tokens'],a['expires_at'],a['refreshed_at'],a['connected_at']),({'access_token':'AT2'},self.time+60,self.time,self.time-100))
        self.sns.delete_account('youtube');self.assertIsNone(self.sns.account('youtube'))
        self.assertEqual(self.rows('sns_accounts'),[])

    def test_wrong_key_means_reconnect(self):
        self.connect()
        other=self.make({'SNS_TOKEN_KEY':Fernet.generate_key().decode()})
        a=other.account('youtube')
        self.assertTrue(a['needs_reconnect']);self.assertEqual(a['tokens'],{})
        self.assertTrue(other.public_account('youtube')['needs_reconnect'])
        self.assertFalse(self.sns.account('youtube')['needs_reconnect'])  # 저장 값은 그대로

    def test_only_owner_grants_and_manager_needs_grant(self):
        uid=self.manager['id']
        self.assertTrue(self.sns.can_post(self.owner));self.assertFalse(self.sns.can_post(self.manager))
        self.assertFalse(self.sns.can_post(None));self.error(403,self.sns.require_poster,self.manager)
        self.error(403,self.sns.set_poster,self.manager,uid,True)
        self.error(403,self.make({}).set_poster,self.manager,uid,True)
        self.sns.set_poster(self.owner,uid,True);self.sns.set_poster(self.owner,uid,True)
        self.assertTrue(self.sns.can_post(self.manager));self.sns.require_poster(self.manager)
        self.assertFalse(self.sns.can_post(self.other))
        self.assertEqual([(r['user_id'],r['granted_by'],r['granted_at']) for r in self.rows('sns_posters')],[(uid,self.owner['id'],self.time)])
        with self.store.db() as db:db.execute("UPDATE users SET status='suspended' WHERE id=?",(uid,))
        self.assertFalse(self.sns.can_post(self.store.user(uid)))
        self.assertFalse(self.sns.can_post(self.manager))  # 작업 시작 때의 낡은 정보로도 통과하지 않는다
        self.error(403,self.sns.require_poster,self.manager)
        with self.store.db() as db:db.execute("UPDATE users SET status='approved' WHERE id=?",(uid,))
        self.sns.set_poster(self.owner,uid,False)
        self.assertFalse(self.sns.can_post(self.manager))

    def test_set_poster_rejects_bad_input(self):
        for allowed in ('false',1,None):self.error(400,self.sns.set_poster,self.owner,self.manager['id'],allowed)
        for uid in ('1',None,True):self.error(400,self.sns.set_poster,self.owner,uid,True)
        self.error(404,self.sns.set_poster,self.owner,99999,True)
        self.assertEqual(self.rows('sns_posters'),[])

    def test_state_is_single_use_and_bound(self):
        uid=self.owner['id'];session=digest('cookie')
        state=self.sns.create_state('youtube',uid,session)
        self.assertGreaterEqual(len(state),40)
        self.assertIsNone(self.sns.take_state(state,uid,session))
        self.assertFalse(self.sns.put_code('instagram',state,'CODE-secret'))
        self.assertFalse(self.sns.put_code('youtube','nope','CODE-secret'))
        self.assertFalse(self.sns.put_code('youtube',state,''))
        self.assertTrue(self.sns.put_code('youtube',state,'CODE-secret'))
        self.assertFalse(self.sns.put_code('youtube',state,'CODE-other'))
        stored=json.dumps(self.rows('sns_states'))
        self.assertNotIn(state,stored);self.assertNotIn('CODE-secret',stored)
        self.error(400,self.sns.take_state,state,self.manager['id'],session)
        self.error(400,self.sns.take_state,state,uid,digest('new cookie'))
        self.assertEqual(self.sns.take_state(state,uid,session),('youtube','CODE-secret'))
        self.error(400,self.sns.take_state,state,uid,session)
        self.assertEqual(self.rows('sns_states'),[])

    def test_state_expires(self):
        uid=self.owner['id']
        empty=self.sns.create_state('youtube',uid,'s');full=self.sns.create_state('youtube',uid,'s')
        self.assertTrue(self.sns.put_code('youtube',full,'c'))
        self.time+=601
        self.assertFalse(self.sns.put_code('youtube',empty,'c'))
        self.error(400,self.sns.take_state,full,uid,'s')
        self.error(400,self.sns.take_state,empty,uid,'s')
        self.sns.create_state('youtube',uid,'s')
        self.assertEqual(len(self.rows('sns_states')),1)  # 지난 것은 지운다

    def test_state_with_changed_key_is_rejected(self):
        state=self.sns.create_state('youtube',1,'s');self.sns.put_code('youtube',state,'c')
        other=self.make({'SNS_TOKEN_KEY':Fernet.generate_key().decode()})
        self.error(400,other.take_state,state,1,'s')

    def new_job(self,job_id,user=None,fingerprint='fp1'):
        return self.sns.create_job(job_id,(user or self.owner)['id'],'youtube','video','UC1',fingerprint,'inst')

    def test_job_dedupe(self):
        job,created=self.new_job('a'*16)
        self.assertTrue(created)
        self.assertEqual((job['id'],job['user_id'],job['provider'],job['kind'],job['account_id'],job['state'],job['fingerprint'],job['instance'],job['remote_id'],job['link'],job['note'],job['created_at'],job['updated_at']),
            ('a'*16,self.owner['id'],'youtube','video','UC1','uploading','fp1','inst','','','',self.time,self.time))
        self.assertEqual(self.new_job('a'*16),(job,False))
        self.error(409,self.new_job,'a'*16,self.manager)
        self.assertEqual(ACTIVE,('uploading','processing','publishing'))
        for state in ACTIVE+('unknown',):
            with self.subTest(state=state):
                with self.store.db() as db:db.execute('UPDATE sns_jobs SET state=?',(state,))
                self.error(409,self.new_job,'b'*16)
                self.error(409,self.new_job,'b'*16,self.manager)
        self.assertEqual(len(self.rows('sns_jobs')),1)
        for n,state in enumerate(('done','failed')):
            with self.store.db() as db:db.execute('UPDATE sns_jobs SET state=?',(state,))
            self.assertTrue(self.new_job(str(n)*16)[1])
        self.assertTrue(self.new_job('c'*16,fingerprint='fp2')[1])

    def test_jobs_listing(self):
        for n,user in enumerate([self.owner,self.manager,self.owner]):
            self.time+=1;self.new_job(str(n)*16,user,'fp'+str(n))
        self.assertEqual([j['id'] for j in self.sns.jobs(self.owner['id'])],['2'*16,'0'*16])
        self.assertEqual([j['id'] for j in self.sns.jobs(None)],['2'*16,'1'*16,'0'*16])
        self.assertEqual([j['id'] for j in self.sns.jobs(None,limit=1)],['2'*16])
        self.assertIsNone(self.sns.job('missing'))

    def test_move_is_compare_and_set(self):
        self.new_job('a'*16);self.time+=5
        self.assertTrue(self.sns.move('a'*16,('uploading',),'publishing',remote_id='r1'))
        self.assertFalse(self.sns.move('a'*16,('uploading',),'publishing'))
        self.assertFalse(self.sns.move('missing',('uploading',),'publishing'))
        self.assertFalse(self.sns.move('a'*16,(),'done'))
        self.assertEqual((self.sns.job('a'*16)['remote_id'],self.sns.job('a'*16)['updated_at']),('r1',self.time))
        self.assertTrue(self.sns.move('a'*16,('processing','publishing'),'done',link='https://youtu.be/x',note='private'))
        j=self.sns.job('a'*16);self.assertEqual((j['state'],j['link'],j['note'],j['remote_id']),('done','https://youtu.be/x','private','r1'))
        self.time+=7;self.sns.touch('a'*16);self.assertEqual(self.sns.job('a'*16)['updated_at'],self.time)
        with self.assertRaises(ValueError):self.sns.move('a'*16,('done',),'failed',user_id=2)
        with self.assertRaises(ValueError):self.sns.move('a'*16,('done',),'finished')

    def test_sql_private(self):
        sql=SQL.read_text()
        for table in TABLES:
            self.assertIn('ALTER TABLE daesatu."'+table+'" ENABLE ROW LEVEL SECURITY',sql)
            self.assertRegex(sql,r'REVOKE ALL ON [^;]*daesatu\."'+table+r'"[^;]*FROM PUBLIC, anon, authenticated')
        self.assertNotIn('REFERENCES',sql);self.assertNotIn('INTEGER',sql)

    def test_postgres_schema_has_same_columns(self):
        sql=SQL.read_text()
        for table in TABLES:
            body=re.search(r'CREATE TABLE IF NOT EXISTS daesatu\."'+table+r'" \((.*?)\n\);',sql,re.S)[1]
            with self.store.db() as db:local=[r[1] for r in db.execute('PRAGMA table_info('+table+')')]
            added=re.findall(r'ALTER TABLE daesatu\."'+table+r'" ADD COLUMN IF NOT EXISTS "(\w+)"',TITLE_SQL.read_text())
            self.assertEqual(re.findall(r'^\s*"(\w+)"',body,re.M)+added,local)

    def test_title_is_saved_and_posted_lists_only_done(self):
        job,_=self.sns.create_job('job-0000000000000001',self.manager['id'],'youtube','video','UC1','f1','i1')
        self.assertTrue(self.sns.set_title(job['id'],'  대구   사투리  쇼츠 '))
        self.sns.create_job('job-0000000000000002',self.manager['id'],'instagram','reel','IG1','f2','i1')
        self.assertEqual(self.sns.posted(self.manager['id']),[])
        self.assertTrue(self.sns.move(job['id'],ACTIVE,'done',link='https://youtu.be/x'))
        got=self.sns.posted(self.manager['id'])
        self.assertEqual([(g['title'],g['link']) for g in got],[('대구 사투리 쇼츠','https://youtu.be/x')])
        self.assertEqual(self.sns.posted(self.other['id']),[])
        self.assertEqual(len(self.sns.posted(None)),1)
        self.assertFalse(self.sns.set_title(job['id'],''))

    def test_statements_work_through_postgres_adapter(self):
        seen=[];real=self.store.db
        @contextmanager
        def spy():
            with real() as con:
                con.set_trace_callback(seen.append);yield con
        self.store.db=spy
        sns=self.make({'SNS_TOKEN_KEY':self.key});self.connect(sns);self.connect(sns)
        sns.set_poster(self.owner,self.manager['id'],True)
        sns.put_code('youtube',sns.create_state('youtube',1,'s'),'c')
        sns.create_job('a'*16,1,'youtube','video','UC1','fp','i')
        self.assertTrue(seen)
        for statement in seen:
            if re.search('sns_',statement):self.assertNotIn('OR REPLACE',statement.upper());translate(statement)

    def test_dockerfile_installs_cryptography(self):
        text=(Path(__file__).resolve().parents[3]/'Dockerfile.v06').read_text()
        self.assertRegex(text,r'pip install[^\n]*\bcryptography\b')


if __name__=='__main__':unittest.main()
