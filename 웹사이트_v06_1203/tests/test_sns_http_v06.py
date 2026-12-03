import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import Request, urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cryptography.fernet import Fernet
import server_v06 as server
import sns_api_v06
from auth_v06 import Store
from sns_store_v06 import TABLES
from sns_fakes import FakeHttp,reply

UPLOAD='https://www.googleapis.com/auth/youtube.upload'
PUBLIC_KEYS={'configured','connected','name','account_id','needs_reconnect'}
SECRETS=('CODE-secret','AT-secret','RT-secret','GSECRET-value','IGSECRET-value')


def app_env(**over):
    return {'SNS_TOKEN_KEY':Fernet.generate_key().decode(),'GOOGLE_OAUTH_CLIENT_ID':'google-id','GOOGLE_OAUTH_CLIENT_SECRET':'GSECRET-value',
            'IG_APP_ID':'ig-id','IG_APP_SECRET':'IGSECRET-value',**over}

def google_replies():
    return (reply(200,{'access_token':'AT-secret','refresh_token':'RT-secret','expires_in':3599,'scope':UPLOAD}),
            reply(200,{'items':[{'id':'UC1','snippet':{'title':'대사투 공식'}}]}))


class Client:
    """브라우저 하나. 쿠키와 CSRF 값을 직접 들고 있어 쿠키 없는 접속도 그대로 흉내 낸다."""
    def __init__(self,base,cookie='',csrf=''):
        self.base,self.cookie,self.csrf=base,cookie,csrf
    def call(self,path,body=None,extra=None):
        h={'Origin':self.base}
        if self.cookie:h['Cookie']='daesatu_session='+self.cookie
        if body is not None:h|={'Content-Type':'application/json','X-CSRF-Token':self.csrf}
        h.update(extra or {})
        r=Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers=h)
        try:
            with urlopen(r,timeout=20) as res:return res.status,res.read().decode(),res.headers
        except HTTPError as e:
            with e:return e.code,e.read().decode(),e.headers
    def json(self,path,body=None):
        status,raw,_=self.call(path,body);return status,json.loads(raw)


class SnsHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);cls.srv.daemon_threads=True
        cls.base='http://127.0.0.1:%d'%cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):cls.srv.shutdown();cls.srv.server_close()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        old=server.STORE;self.addCleanup(lambda:(setattr(server,'STORE',old),setattr(server,'_SNS',None)))
        server.STORE=Store(Path(self.tmp.name)/'db.sqlite3');server._SNS=None
        for p in (patch.object(server,'PUBLIC_ORIGIN_FILE',Path(self.tmp.name)/'no-origin.json'),
                  patch.dict(os.environ,{'PUBLIC_ORIGIN':'','PUBLIC_WEB_ORIGINS':''})):
            p.start();self.addCleanup(p.stop)
        self.owner=server.STORE.provision_local_owner('김승희','Local-12345')
        with server.STORE.db() as db:db.execute("UPDATE users SET verified=1,status='approved' WHERE id=?",(self.owner['id'],))
        self.manager=server.STORE.provision_manager('게시담당','Manager-test-2026!')
        self.anonymous=Client(self.base)

    def inject(self,*replies,env=None):
        self.http=FakeHttp(*replies)
        server._SNS=sns_api_v06.App(server.STORE,env=app_env() if env is None else env,http=self.http,origin=server.public_origin)
        return server._SNS

    def client(self,user,scope='normal'):
        raw,csrf=server.STORE.new_session(user['id'],scope=scope);return Client(self.base,raw,csrf)
    def as_owner(self):return self.client(self.owner,'owner_mfa')
    def as_manager(self):return self.client(self.manager)
    def callback(self,provider,**query):return self.anonymous.call('/sns/callback/'+provider+'?'+urlencode(query))
    def audit(self,prefix='sns_'):
        with server.STORE.db() as db:rows=[dict(r) for r in db.execute('SELECT * FROM audit ORDER BY id')]
        return [r for r in rows if r['action'].startswith(prefix)]
    def sessions(self):
        with server.STORE.db() as db:return [tuple(r) for r in db.execute('SELECT * FROM sessions ORDER BY token')]
    def sns_rows(self,table):
        with server.STORE.db() as db:return [dict(r) for r in db.execute('SELECT * FROM '+table)]
    def assert_clean(self,*texts):
        for text in texts:
            for secret in SECRETS:self.assertNotIn(secret,text)

    # ---- 상태·권한 ----
    def test_status_requires_login(self):
        self.inject()
        self.assertEqual(self.anonymous.call('/api/sns/status')[0],401)
        posts=['connect/start','connect/finish','disconnect','posters']
        _,raw,headers=self.anonymous.call('/api/me')
        visitor=Client(self.base,headers['Set-Cookie'].split(';')[0].split('=',1)[1],json.loads(raw)['csrf'])
        for path in posts:self.assertEqual(visitor.call('/api/sns/'+path,{'provider':'youtube'})[0],401,path)

    def test_pending_user_cannot_read_status(self):
        self.inject()
        person=server.STORE.register({'org_id':'dgfca','employee_id':'P001','name':'김민지','password':'Private-1234-pass!','method':'phone','contact':'01012345678','consent':True})
        self.assertEqual(self.client(person).call('/api/sns/status')[0],403)

    def test_status_shape_for_manager_and_owner(self):
        app=self.inject(env=app_env(IG_APP_SECRET=''))
        app.sns.save_account('youtube','UC1','대사투 공식',{'access_token':'AT-secret','refresh_token':'RT-secret'},2_000_000_000,self.owner['id'])
        manager,owner=self.as_manager(),self.as_owner()
        status,d=manager.json('/api/sns/status');self.assertEqual(status,200)
        self.assertEqual({k:d[k] for k in ('enabled','can_post','is_owner')},{'enabled':True,'can_post':False,'is_owner':False})
        self.assertEqual(set(d),{'enabled','can_post','is_owner','accounts'});self.assertEqual(set(d['accounts']),{'youtube','instagram'})
        self.assertEqual(d['accounts']['youtube'],{'configured':True,'connected':True,'name':'대사투 공식','account_id':'UC1','needs_reconnect':False})
        self.assertEqual(d['accounts']['instagram'],{'configured':False,'connected':False,'name':'','account_id':'','needs_reconnect':False})
        status,raw,_=owner.call('/api/sns/status');o=json.loads(raw);self.assert_clean(raw)
        self.assertEqual((o['can_post'],o['is_owner']),(True,True))
        for account in o['accounts'].values():self.assertEqual(set(account),PUBLIC_KEYS|{'expires_at'})
        self.assertEqual(o['accounts']['youtube']['expires_at'],2_000_000_000)

    def test_manager_cannot_connect_or_grant(self):
        app=self.inject()
        app.sns.save_account('youtube','UC1','채널',{'access_token':'AT-secret'},2_000_000_000,self.owner['id'])
        manager=self.as_manager()
        for path,body in [('connect/start',{'provider':'youtube'}),('connect/finish',{'state':'s'}),('disconnect',{'provider':'youtube'}),
                          ('posters',{'user_id':self.manager['id'],'allowed':True})]:
            self.assertEqual(manager.call('/api/sns/'+path,body)[0],403,path)
        self.assertIsNotNone(app.sns.account('youtube'));self.assertFalse(app.sns.can_post(self.manager))
        self.assertEqual((self.http.calls,self.sns_rows('sns_states'),self.audit()),([],[],[]))

    def test_post_needs_csrf_and_unknown_route_is_404(self):
        self.inject();owner=self.as_owner()
        self.assertEqual(Client(self.base,owner.cookie,'wrong').call('/api/sns/disconnect',{'provider':'youtube'})[0],403)
        self.assertEqual(owner.call('/api/sns/disconnect',{'provider':'youtube'},{'Origin':'https://attacker.example'})[0],403)
        self.assertEqual(owner.call('/api/sns/nothing',{})[0],404)
        self.assertEqual(owner.call('/api/sns/nothing')[0],404)

    # ---- 연결 ----
    def test_connect_round_trip(self):
        self.inject(*google_replies());owner=self.as_owner();bodies=[]
        status,started=owner.json('/api/sns/connect/start',{'provider':'youtube'});self.assertEqual(status,200)
        self.assertEqual(set(started),{'url','state'})
        query=parse_qs(urlsplit(started['url']).query)
        redirect='http://localhost:%d/sns/callback/youtube'%self.srv.server_port
        self.assertEqual((query['state'],query['redirect_uri']),([started['state']],[redirect]))
        status,raw,_=owner.call('/api/sns/connect/finish',{'state':started['state']})
        self.assertEqual((status,json.loads(raw)),(200,{'pending':True}));self.assertEqual(self.http.calls,[])
        before=self.sessions();out=io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            status,page,headers=self.callback('youtube',state=started['state'],code='CODE-secret')
        self.assertEqual(status,200);self.assertIsNone(headers['Set-Cookie']);self.assertEqual(self.sessions(),before)
        self.assertTrue(headers['Content-Type'].startswith('text/html'))
        self.assertIn('원래 화면에서 [연결 확인]을 눌러 주세요',page);self.assertNotIn(started['state'],page)
        bodies+=[page,out.getvalue()]
        status,raw,_=owner.call('/api/sns/connect/finish',{'state':started['state']});self.assertEqual(status,200,raw);bodies.append(raw)
        account=json.loads(raw)['accounts']['youtube']
        self.assertEqual((account['name'],account['account_id'],account['connected']),('대사투 공식','UC1',True))
        self.assertEqual(parse_qs(self.http.calls[0].data.decode())['redirect_uri'],[redirect])
        self.assertEqual(owner.call('/api/sns/connect/finish',{'state':started['state']})[0],400)  # 한 번만
        self.assertEqual([(r['actor'],r['action'],r['detail']) for r in self.audit()],[(self.owner['id'],'sns_connect','youtube')])
        bodies+=[owner.call('/api/sns/status')[1],owner.call('/api/admin/audit')[1],owner.call('/api/admin/users')[1]]
        self.assert_clean(*bodies)

    def test_redirect_uri_uses_public_origin(self):
        host='festival-api.onrender.com'
        self.inject()
        with patch.dict(os.environ,{'PUBLIC_ORIGIN':'https://'+host}):
            started=self.as_owner().json('/api/sns/connect/start',{'provider':'instagram'})[1]
            self.assertEqual(parse_qs(urlsplit(started['url']).query)['redirect_uri'],['https://'+host+'/sns/callback/instagram'])
            status,page,headers=self.anonymous.call('/sns/callback/instagram?'+urlencode({'state':started['state'],'code':'CODE-secret'}),extra={'Host':host})
            self.assertEqual(status,200);self.assertIn('[연결 확인]',page);self.assertIsNone(headers['Set-Cookie'])
            self.assertEqual(self.anonymous.call('/sns/callback/instagram?state=a&code=b',extra={'Host':'evil.example'})[0],403)

    def test_server_builds_app_with_its_public_origin(self):
        app=server.sns_app()
        self.assertIs(app.origin,server.public_origin);self.assertIs(app.store,server.STORE);self.assertIs(server.sns_app(),app)
        server.STORE=Store(Path(self.tmp.name)/'other.sqlite3')
        self.assertIsNot(server.sns_app(),app);self.assertIs(server.sns_app().store,server.STORE)

    def test_callback_never_reflects_input(self):
        self.inject();started=self.as_owner().json('/api/sns/connect/start',{'provider':'youtube'})[1];state=started['state']
        cases=['state=<script>&code=x','state=%3Cscript%3E&code=%3Cscript%3E','error=access_denied','error=<script>&state='+state+'&code=CODE-secret',
               '','state='+state,'code=CODE-secret','state=wrong&code=CODE-secret','state='+state+'&code='+'x'*5000]
        for query in cases:
            with self.subTest(query=query[:80]):
                status,page,headers=self.anonymous.call('/sns/callback/youtube?'+query)
                self.assertEqual(status,200);self.assertIn('연결하지 못했어요',page);self.assertIsNone(headers['Set-Cookie'])
                for hidden in ('<script','access_denied','CODE-secret',state):self.assertNotIn(hidden,page)
        # 다른 SNS 의 콜백으로 온 state 는 받지 않는다
        self.assertIn('연결하지 못했어요',self.callback('instagram',state=state,code='CODE-secret')[1])
        self.assertEqual([r['code'] for r in self.sns_rows('sns_states')],[''])
        self.assertEqual((self.sns_rows('sns_accounts'),self.http.calls,self.audit()),([],[],[]))

    def test_callback_accepts_code_only_once_and_ignores_cookie(self):
        self.inject();owner=self.as_owner()
        state=owner.json('/api/sns/connect/start',{'provider':'youtube'})[1]['state'];before=self.sessions()
        status,page,headers=owner.call('/sns/callback/youtube?'+urlencode({'state':state,'code':'CODE-secret'}))
        self.assertEqual(status,200);self.assertIn('[연결 확인]',page);self.assertIsNone(headers['Set-Cookie'])
        self.assertIn('연결하지 못했어요',self.callback('youtube',state=state,code='CODE-other')[1])
        stale=Client(self.base,'not-a-session').call('/sns/callback/youtube')
        self.assertEqual(stale[0],200);self.assertIsNone(stale[2]['Set-Cookie']);self.assertEqual(self.sessions(),before)

    def test_finish_needs_same_session(self):
        self.inject();first=self.as_owner()
        state=first.json('/api/sns/connect/start',{'provider':'youtube'})[1]['state']
        self.callback('youtube',state=state,code='CODE-secret')
        status,raw,_=self.as_owner().call('/api/sns/connect/finish',{'state':state})
        self.assertEqual(status,400);self.assert_clean(raw);self.assertEqual((self.http.calls,self.sns_rows('sns_accounts')),([],[]))

    def test_finish_rejects_bad_state_values(self):
        self.inject();owner=self.as_owner()
        for body in ({},{'state':''},{'state':None},{'state':['a']},{'state':'\ud800'},{'state':'a'*500}):
            self.assertEqual(owner.call('/api/sns/connect/finish',body)[0],400,body)

    def test_failed_exchange_is_reported_without_secrets(self):
        self.inject(reply(400,{'error':'invalid_grant','error_description':'CODE-secret'}));owner=self.as_owner()
        state=owner.json('/api/sns/connect/start',{'provider':'youtube'})[1]['state']
        self.callback('youtube',state=state,code='CODE-secret')
        status,raw,_=owner.call('/api/sns/connect/finish',{'state':state})
        self.assertEqual(status,400);self.assert_clean(raw);self.assertEqual((self.sns_rows('sns_accounts'),self.audit()),([],[]))

    def test_unknown_provider_is_400(self):
        self.inject();owner=self.as_owner()
        for provider in ('tiktok','YouTube','',None,['youtube'],{'youtube':1},1):
            for path in ('connect/start','disconnect'):
                with self.subTest(path=path,provider=provider):
                    self.assertEqual(owner.call('/api/sns/'+path,{'provider':provider})[0],400)
        for path in ('/sns/callback/tiktok?state=a&code=b','/sns/callback/','/sns/callback/youtube/extra'):
            status,_,headers=self.anonymous.call(path);self.assertEqual(status,400,path);self.assertIsNone(headers['Set-Cookie'])
        self.assertEqual((self.http.calls,self.sns_rows('sns_states'),self.audit()),([],[],[]))

    def test_unconfigured_provider_is_503_without_state(self):
        self.inject(env=app_env(IG_APP_ID=''))
        self.assertEqual(self.as_owner().call('/api/sns/connect/start',{'provider':'instagram'})[0],503)
        self.assertEqual(self.sns_rows('sns_states'),[])

    def test_disconnect(self):
        app=self.inject(reply(200));owner=self.as_owner()
        app.sns.save_account('youtube','UC1','채널',{'access_token':'AT-secret','refresh_token':'RT-secret'},2_000_000_000,self.owner['id'])
        status,raw,_=owner.call('/api/sns/disconnect',{'provider':'youtube'});self.assertEqual(status,200);self.assert_clean(raw)
        self.assertFalse(json.loads(raw)['accounts']['youtube']['connected']);self.assertIsNone(app.sns.account('youtube'))
        self.assertEqual(len(self.http.calls),1)
        self.assertEqual([(r['action'],r['detail']) for r in self.audit()],[('sns_disconnect','youtube')])

    def test_key_missing_disables(self):
        self.inject(env=app_env(SNS_TOKEN_KEY=''));owner=self.as_owner()
        status,d=owner.json('/api/sns/status')
        self.assertEqual((status,d['enabled'],d['can_post']),(200,False,False))
        for path,body in [('connect/start',{'provider':'youtube'}),('connect/finish',{'state':'abc'}),('disconnect',{'provider':'youtube'}),
                          ('posters',{'user_id':self.manager['id'],'allowed':True})]:
            self.assertEqual(owner.call('/api/sns/'+path,body)[0],503,path)
        status,page,headers=self.callback('youtube',state='abc',code='x')
        self.assertEqual(status,200);self.assertIn('연결하지 못했어요',page);self.assertIsNone(headers['Set-Cookie'])
        self.assertEqual(self.audit(),[])

    # ---- 게시 권한 ----
    def test_grant_shows_in_user_list(self):
        self.inject();owner=self.as_owner()
        def flags():
            status,d=owner.json('/api/admin/users');self.assertEqual(status,200)
            return {u['id']:u['sns_poster'] for u in d['users']}
        self.assertEqual(flags(),{self.owner['id']:True,self.manager['id']:False})
        for allowed in (True,False):
            self.assertEqual(owner.json('/api/sns/posters',{'user_id':self.manager['id'],'allowed':allowed}),(200,{'ok':True}))
            self.assertIs(flags()[self.manager['id']],allowed)
            self.assertIs(self.as_manager().json('/api/sns/status')[1]['can_post'],allowed)
        self.assertEqual([(r['action'],r['target'],r['detail']) for r in self.audit()],
                         [('sns_poster',self.manager['id'],'on'),('sns_poster',self.manager['id'],'off')])

    def test_bad_grant_is_rejected_without_audit(self):
        self.inject();owner=self.as_owner()
        for body,status in [({'user_id':'1','allowed':True},400),({'user_id':self.manager['id'],'allowed':'yes'},400),({},400),({'user_id':999999,'allowed':True},404)]:
            self.assertEqual(owner.call('/api/sns/posters',body)[0],status,body)
        self.assertEqual(self.audit(),[])

    # ---- 실서버 안전: SNS 가 없어도 기존 기능은 그대로 ----
    def test_missing_tables_keep_admin_user_list_working(self):
        app=self.inject();owner=self.as_owner()
        with server.STORE.db() as db:
            for table in TABLES:db.execute('DROP TABLE '+table)
        with patch.object(app.sns,'enabled',wraps=app.sns.enabled) as enabled,patch.object(app.sns,'can_post',wraps=app.sns.can_post) as can_post:
            status,d=owner.json('/api/admin/users')
        self.assertEqual(status,200);self.assertEqual({u['id'] for u in d['users']},{self.owner['id'],self.manager['id']})
        self.assertEqual([u['sns_poster'] for u in d['users']],[False,False])
        self.assertEqual((enabled.call_count,can_post.call_count),(1,0))
        status,d=owner.json('/api/sns/status')
        self.assertEqual((status,d['enabled'],d['can_post']),(200,False,False))
        self.assertEqual(owner.call('/api/sns/connect/start',{'provider':'youtube'})[0],503)
        self.assertIn('연결하지 못했어요',self.callback('youtube',state='abc',code='x')[1])

    def test_broken_sns_module_keeps_existing_routes(self):
        owner=self.as_owner();out=io.StringIO()
        for breakage in (patch.dict(sys.modules,{'sns_api_v06':None}),patch.object(sns_api_v06,'App',side_effect=RuntimeError('AT-secret'))):
            with breakage,contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
                server._SNS=None
                status,d=owner.json('/api/admin/users')
                self.assertEqual((status,len(d['users'])),(200,2))
                for path in ('/api/status','/api/me','/api/workspace','/api/admin/audit'):
                    self.assertEqual(owner.call(path)[0],200,path)
                for path in ('/api/entry','/index_v06.html'):
                    self.assertEqual(self.anonymous.call(path)[0],200,path)
                self.assertEqual(owner.call('/api/conditions',{'conditions':{}})[0],200)
                self.assertEqual(owner.call('/api/sns/status')[0],500)
        self.assertNotIn('AT-secret',out.getvalue())

    def test_other_routes_do_not_build_sns_app(self):
        owner=self.as_owner()
        with patch.object(server,'sns_app',side_effect=AssertionError('SNS used')) as built:
            for path in ('/api/status','/api/me','/api/workspace','/api/admin/audit','/api/plans'):
                self.assertEqual(owner.call(path)[0],200,path)
            self.assertEqual(self.anonymous.call('/index_v06.html')[0],200)
            self.assertEqual(owner.call('/api/conditions',{'conditions':{}})[0],200)
            built.assert_not_called()

    def test_clean_env_covers_sns_keys(self):
        names=('SNS_TOKEN_KEY','GOOGLE_OAUTH_CLIENT_ID','GOOGLE_OAUTH_CLIENT_SECRET','IG_APP_ID','IG_APP_SECRET')
        with patch.dict(os.environ,{name:' "%s=value=" '%name for name in names}):
            server.clean_env()
            self.assertEqual({os.environ[name] for name in names},{'value='})


if __name__=='__main__':unittest.main()
