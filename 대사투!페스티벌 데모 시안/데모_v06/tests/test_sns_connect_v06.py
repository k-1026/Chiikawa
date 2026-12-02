import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cryptography.fernet import Fernet
from auth_v06 import Store,Error
from sns_store_v06 import Sns
import sns_http_v06
from sns_http_v06 import Resp,NetError
from sns_connect_v06 import Connect,Reconnect
from sns_fakes import FakeHttp,reply

ENV={'GOOGLE_OAUTH_CLIENT_ID':'google-id','GOOGLE_OAUTH_CLIENT_SECRET':'GSECRET-value',
     'IG_APP_ID':'ig-id','IG_APP_SECRET':'IGSECRET-value'}
UPLOAD='https://www.googleapis.com/auth/youtube.upload'
READ='https://www.googleapis.com/auth/youtube.readonly'
REDIRECT='https://site.example/sns/callback/youtube'
PERMS=['instagram_business_basic','instagram_business_content_publish']
DAY=86400
HIDDEN=('GSECRET-value','IGSECRET-value','CODE-secret','AT-','RT-','IGT-','http')


def google_tokens(**over):
    return {'access_token':'AT-new','refresh_token':'RT-new','expires_in':3599,'scope':UPLOAD+' '+READ,'token_type':'Bearer',**over}
def channels(): return {'items':[{'id':'UC1','snippet':{'title':'대사투 공식'}}]}
def ig_short(wrap=True,permissions=PERMS):
    item={'access_token':'IGT-short','user_id':111,'permissions':permissions}
    return {'data':[item]} if wrap else item
def ig_long(): return {'access_token':'IGT-long','token_type':'bearer','expires_in':60*DAY}
def ig_me(wrap=False):
    item={'user_id':'17841400000000000','username':'daesatu_official','id':'999'}
    return {'data':[item]} if wrap else item
def form(call): return {k:v[0] for k,v in parse_qs(call.data.decode()).items()}
def query(url): return {k:v[0] for k,v in parse_qs(urlsplit(url).query).items()}
def bare(url): return url.split('?')[0]


class ConnectTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'db.sqlite3')
        self.time=10_000_000
        self.sns=Sns(self.store,env={'SNS_TOKEN_KEY':Fernet.generate_key().decode()},clock=lambda:self.time)
    def tearDown(self):self.tmp.cleanup()
    def make(self,*replies,env=ENV):
        self.http=FakeHttp(*replies)
        return Connect(self.sns,http=self.http,env=env,clock=lambda:self.time)
    def error(self,status,call,*args):
        with self.assertRaises(Error) as c:call(*args)
        self.assertEqual(c.exception.status,status,str(c.exception))
        text=str(c.exception)
        for hidden in HIDDEN:self.assertNotIn(hidden,text)
        self.assertRegex(text,'[가-힣]')
        return c.exception
    def reconnect(self,connect,provider):
        e=self.error(409,connect.access_token,provider)
        self.assertIsInstance(e,Reconnect)
        self.assertEqual(str(e),'계정 연결이 만료됐어요. 최고관리자가 다시 연결해 주세요.')
        self.assertTrue(self.sns.public_account(provider)['needs_reconnect'])
    def google_account(self,left=60,account_id='UC1',access='AT-old',refresh='RT-old'):
        self.sns.save_account('youtube',account_id,'채널',{'access_token':access,'refresh_token':refresh},self.time+left,1)
    def ig_account(self,left=20*DAY,age=2*DAY,account_id='IG1',access='IGT-old'):
        now=self.time;self.time=now-age
        self.sns.save_account('instagram',account_id,'ig',{'access_token':access},now+left,1)
        self.time=now

    # ---- 설정·승인 주소 ----
    def test_configured(self):
        c=self.make()
        self.assertTrue(c.configured('youtube'));self.assertTrue(c.configured('instagram'))
        self.assertFalse(c.configured('tiktok'))
        for key,provider in [('GOOGLE_OAUTH_CLIENT_ID','youtube'),('GOOGLE_OAUTH_CLIENT_SECRET','youtube'),('IG_APP_ID','instagram'),('IG_APP_SECRET','instagram')]:
            c=self.make(env={**ENV,key:'  '})
            self.assertFalse(c.configured(provider))
            self.error(503,c.authorize_url,provider,'s',REDIRECT)
            self.error(503,c.finish,provider,'CODE-secret',REDIRECT,1)
            self.assertEqual(self.http.calls,[])
        self.error(400,self.make().authorize_url,'tiktok','s',REDIRECT)

    def test_authorize_urls(self):
        c=self.make()
        expected={'youtube':('https://accounts.google.com/o/oauth2/v2/auth',{'client_id':'google-id','redirect_uri':REDIRECT,'response_type':'code',
                    'scope':UPLOAD+' '+READ,'access_type':'offline','prompt':'consent select_account','state':'st&=1'}),
                  'instagram':('https://www.instagram.com/oauth/authorize',{'client_id':'ig-id','redirect_uri':REDIRECT,'response_type':'code',
                    'scope':'instagram_business_basic,instagram_business_content_publish','state':'st&=1','enable_fb_login':'false','force_reauth':'true'})}
        for provider,(base,params) in expected.items():
            url=c.authorize_url(provider,'st&=1',REDIRECT)
            self.assertEqual(bare(url or ''),base)
            self.assertEqual(parse_qs(urlsplit(url).query),{k:[v] for k,v in params.items()})
            self.assertNotIn('SECRET',url)
        self.assertEqual(self.http.calls,[])

    # ---- 연결 완료 ----
    def test_google_finish_saves_channel(self):
        c=self.make(reply(200,google_tokens()),reply(200,channels()))
        c.finish('youtube','CODE-secret',REDIRECT,7)
        a=self.sns.account('youtube')
        self.assertIsNotNone(a)
        self.assertEqual((a['account_id'],a['name'],a['connected_by'],a['expires_at']),('UC1','대사투 공식',7,self.time+3599))
        self.assertEqual(a['tokens'],{'access_token':'AT-new','refresh_token':'RT-new'})
        exchange,channel=self.http.calls
        self.assertEqual((exchange.method,exchange.url),('POST','https://oauth2.googleapis.com/token'))
        self.assertEqual(exchange.headers['Content-Type'],'application/x-www-form-urlencoded')
        self.assertEqual(form(exchange),{'code':'CODE-secret','client_id':'google-id','client_secret':'GSECRET-value','redirect_uri':REDIRECT,'grant_type':'authorization_code'})
        self.assertEqual((channel.method,bare(channel.url),query(channel.url)),('GET','https://www.googleapis.com/youtube/v3/channels',{'part':'snippet','mine':'true'}))
        self.assertEqual(channel.headers['Authorization'],'Bearer AT-new')

    def test_google_finish_rejects(self):
        no_refresh=google_tokens();del no_refresh['refresh_token']
        cases=[(400,[reply(200,no_refresh)]),
               (400,[reply(200,google_tokens(scope=READ))]),
               (400,[reply(200,google_tokens(scope=UPLOAD+'.extra '+READ))]),
               (400,[reply(200,google_tokens(expires_in='soon'))]),
               (400,[reply(400,{'error':'invalid_grant','error_description':'CODE-secret http'})]),
               (503,[NetError('x')]),(503,[reply(500,{})]),
               (503,[reply(200,google_tokens()),NetError('x')]),
               (503,[reply(200,google_tokens()),reply(502)]),
               (400,[reply(200,google_tokens()),reply(403,{'error':{'message':'AT-new'}})])]
        for status,replies in cases:
            with self.subTest(replies=replies):
                self.error(status,self.make(*replies).finish,'youtube','CODE-secret',REDIRECT,1)
                self.assertIsNone(self.sns.account('youtube'))
        for body in ({'items':[]},{},{'items':[{'id':'','snippet':{'title':'x'}}]}):
            e=self.error(400,self.make(reply(200,google_tokens()),reply(200,body)).finish,'youtube','CODE-secret',REDIRECT,1)
            self.assertIn('채널',str(e));self.assertIsNone(self.sns.account('youtube'))

    def test_instagram_finish_both_shapes(self):
        for wrap,permissions in [(True,PERMS),(False,','.join(PERMS)),(True,', '.join(PERMS))]:
            with self.subTest(wrap=wrap,permissions=permissions):
                c=self.make(reply(200,ig_short(wrap,permissions)),reply(200,ig_long()),reply(200,ig_me(wrap)))
                c.finish('instagram','CODE-secret#_',REDIRECT,7)
                a=self.sns.account('instagram')
                self.assertIsNotNone(a)
                self.assertEqual((a['account_id'],a['name'],a['connected_by']),('17841400000000000','daesatu_official',7))
                self.assertEqual(a['expires_at'],self.time+60*DAY);self.assertEqual(a['tokens'],{'access_token':'IGT-long'})
                short,long,me=self.http.calls
                self.assertEqual((short.method,short.url),('POST','https://api.instagram.com/oauth/access_token'))
                self.assertEqual(short.headers['Content-Type'],'application/x-www-form-urlencoded')
                self.assertEqual(form(short),{'client_id':'ig-id','client_secret':'IGSECRET-value','grant_type':'authorization_code','redirect_uri':REDIRECT,'code':'CODE-secret'})
                self.assertEqual((long.method,bare(long.url),query(long.url)),('GET','https://graph.instagram.com/access_token',
                    {'grant_type':'ig_exchange_token','client_secret':'IGSECRET-value','access_token':'IGT-short'}))
                self.assertEqual((me.method,bare(me.url),query(me.url)),('GET','https://graph.instagram.com/v27.0/me',{'fields':'user_id,username','access_token':'IGT-long'}))
                self.sns.delete_account('instagram')

    def test_instagram_finish_rejects(self):
        cases=[(400,[reply(200,ig_short(True,['instagram_business_basic']))]),
               (400,[reply(200,ig_short(False,''))]),
               (400,[reply(200,{'data':[]})]),
               (400,[reply(400,{'error_message':'CODE-secret'})]),
               (503,[NetError('x')]),
               (400,[reply(200,ig_short()),reply(400,{})]),
               (400,[reply(200,ig_short()),reply(200,{'access_token':'IGT-long'})]),
               (503,[reply(200,ig_short()),reply(500,{})]),
               (400,[reply(200,ig_short()),reply(200,ig_long()),reply(200,{'username':'x','id':'999'})]),
               (503,[reply(200,ig_short()),reply(200,ig_long()),NetError('x')])]
        for status,replies in cases:
            with self.subTest(replies=replies):
                self.error(status,self.make(*replies).finish,'instagram','CODE-secret',REDIRECT,1)
                self.assertIsNone(self.sns.account('instagram'))

    def test_failed_finish_keeps_previous_account(self):
        self.google_account(left=3600)
        self.error(400,self.make(reply(200,google_tokens(scope=READ))).finish,'youtube','CODE-secret',REDIRECT,1)
        self.assertEqual(self.sns.account('youtube')['tokens']['access_token'],'AT-old')

    # ---- 토큰 사용·갱신 ----
    def test_access_token_refreshes(self):
        self.google_account(left=120);c=self.make()
        self.assertEqual(c.access_token('youtube'),'AT-old');self.assertEqual(self.http.calls,[])
        self.google_account(left=119);c=self.make(reply(200,{'access_token':'AT-2','expires_in':3599}))
        self.assertEqual(c.access_token('youtube'),'AT-2')
        a=self.sns.account('youtube')
        self.assertEqual((a['tokens'],a['expires_at']),({'access_token':'AT-2','refresh_token':'RT-old'},self.time+3599))
        call,=self.http.calls
        self.assertEqual((call.method,call.url),('POST','https://oauth2.googleapis.com/token'))
        self.assertEqual(form(call),{'client_id':'google-id','client_secret':'GSECRET-value','refresh_token':'RT-old','grant_type':'refresh_token'})
        self.google_account(left=-5)
        self.assertEqual(self.make(reply(200,{'access_token':'AT-3','refresh_token':'RT-3','expires_in':3599})).access_token('youtube'),'AT-3')
        self.assertEqual(self.sns.account('youtube')['tokens'],{'access_token':'AT-3','refresh_token':'RT-3'})

    def test_short_lived_refresh_does_not_loop(self):
        self.google_account(left=10);c=self.make(reply(200,{'access_token':'AT-2','expires_in':30}))
        self.assertEqual(c.access_token('youtube'),'AT-2');self.assertEqual(len(self.http.calls),1)

    def test_instagram_refresh_window(self):
        for left,age in [(30*DAY,2*DAY),(20*DAY,DAY),(20*DAY,0),(60,100)]:
            with self.subTest(left=left,age=age):
                self.ig_account(left,age);c=self.make()
                self.assertEqual(c.access_token('instagram'),'IGT-old');self.assertEqual(self.http.calls,[])
        self.ig_account(30*DAY-1,DAY+1);c=self.make(reply(200,{'access_token':'IGT-2','expires_in':60*DAY}))
        self.assertEqual(c.access_token('instagram'),'IGT-2')
        a=self.sns.account('instagram')
        self.assertEqual((a['tokens'],a['expires_at'],a['refreshed_at']),({'access_token':'IGT-2'},self.time+60*DAY,self.time))
        call,=self.http.calls
        self.assertEqual((call.method,bare(call.url),query(call.url)),('GET','https://graph.instagram.com/refresh_access_token',{'grant_type':'ig_refresh_token','access_token':'IGT-old'}))
        self.assertEqual(c.access_token('instagram'),'IGT-2');self.assertEqual(len(self.http.calls),1)

    def test_access_returns_account_with_its_token(self):
        self.google_account(left=3600)
        self.assertEqual(self.make().access('youtube'),('UC1','AT-old'))

    def test_not_connected_disabled_and_flagged(self):
        e=self.error(409,self.make().access_token,'youtube');self.assertNotIsInstance(e,Reconnect)
        self.google_account(left=3600);self.sns.mark_reconnect('youtube')
        self.reconnect(self.make(),'youtube');self.assertEqual(self.http.calls,[])
        off=Connect(Sns(self.store,env={}),http=FakeHttp(),env=ENV)
        self.error(503,off.access_token,'youtube');self.error(503,off.disconnect,'youtube')
        self.error(400,self.make().access_token,'tiktok')

    def test_missing_app_settings_do_not_mark_reconnect(self):
        self.google_account(left=10)
        self.error(503,self.make(env={}).access_token,'youtube')
        self.assertEqual(self.http.calls,[]);self.assertFalse(self.sns.public_account('youtube')['needs_reconnect'])

    def test_revoked_token_asks_reconnect(self):
        self.google_account(left=10)
        c=self.make(reply(400,{'error':'invalid_grant','error_description':'RT-old'}))
        self.reconnect(c,'youtube')
        self.reconnect(c,'youtube');self.assertEqual(len(self.http.calls),1)
        for left in (0,-DAY):
            self.ig_account(left=left);c=self.make()
            self.reconnect(c,'instagram');self.assertEqual(self.http.calls,[])
        for status in (400,401):
            self.ig_account(left=20*DAY)
            self.reconnect(self.make(reply(status,{'error':{'code':190,'message':'IGT-old'}})),'instagram')

    def test_temporary_failure_keeps_connection(self):
        for failure in (NetError('x'),reply(500),reply(401,{'error':'invalid_client'}),reply(400,{'error':'invalid_request'}),reply(200,{}),reply(302)):
            with self.subTest(failure=failure):
                self.google_account(left=10)
                self.error(503,self.make(failure).access_token,'youtube')
                self.assertFalse(self.sns.public_account('youtube')['needs_reconnect'])
                self.assertEqual(self.sns.account('youtube')['tokens']['access_token'],'AT-old')
        for failure in (NetError('x'),reply(500),reply(200,{}),reply(429)):
            with self.subTest(provider='instagram',failure=failure):
                self.ig_account(left=20*DAY)
                self.assertEqual(self.make(failure).access_token('instagram'),'IGT-old')
                self.assertFalse(self.sns.public_account('instagram')['needs_reconnect'])
        # 갱신을 기다리는 사이에 만료되면 낡은 토큰을 돌려주지 않는다
        self.ig_account(left=10)
        def slow():
            self.time+=11;return NetError('x')
        self.error(503,self.make(slow).access_token,'instagram')
        self.assertFalse(self.sns.public_account('instagram')['needs_reconnect'])

    def test_instagram_only_401_or_code_190_asks_reconnect(self):
        temporary=[{'error':{'code':4,'message':'IGT-old'}},{'error':{'code':'x'}},{'error':{}},{'error':'invalid_request'},
                   {'error':[190]},{'error':None},{'code':190},{}]
        for body in temporary:
            with self.subTest(body=body):
                self.ig_account(left=20*DAY)
                self.assertEqual(self.make(reply(400,body)).access_token('instagram'),'IGT-old')
                self.assertFalse(self.sns.public_account('instagram')['needs_reconnect'])
        for failure in (reply(403,{'error':{'code':190}}),reply(404)):
            self.ig_account(left=20*DAY)
            self.assertEqual(self.make(failure).access_token('instagram'),'IGT-old')
            self.assertFalse(self.sns.public_account('instagram')['needs_reconnect'])
        # 일시 오류인 사이에 만료되면 낡은 토큰을 돌려주지 않지만 연결은 남긴다
        self.ig_account(left=10)
        def slow():
            self.time+=11;return reply(400,{'error':{'code':4}})
        self.error(503,self.make(slow).access_token,'instagram')
        self.assertFalse(self.sns.public_account('instagram')['needs_reconnect'])
        self.ig_account(left=20*DAY)
        self.reconnect(self.make(reply(401)),'instagram')

    # ---- 갱신하는 사이의 재연결 (R4) ----
    def during(self,reconnect,result):
        def run():
            reconnect();return result
        return run

    def test_reconnect_during_successful_refresh(self):
        self.google_account(left=10)
        c=self.make(self.during(lambda:self.google_account(left=3600,account_id='UC2',access='AT-other',refresh='RT-other'),
                                reply(200,{'access_token':'AT-stale','expires_in':3599})))
        self.assertEqual(c.access('youtube'),('UC2','AT-other'))
        a=self.sns.account('youtube')
        self.assertEqual((a['account_id'],a['tokens'],a['expires_at']),('UC2',{'access_token':'AT-other','refresh_token':'RT-other'},self.time+3600))
        self.assertEqual(len(self.http.calls),1)
        self.ig_account()
        c=self.make(self.during(lambda:self.ig_account(left=60*DAY,age=0,account_id='IG2',access='IGT-other'),
                                reply(200,{'access_token':'IGT-stale','expires_in':60*DAY})))
        self.assertEqual(c.access_token('instagram'),'IGT-other')
        self.assertEqual(self.sns.account('instagram')['tokens'],{'access_token':'IGT-other'})

    def test_reconnect_during_invalid_grant(self):
        self.google_account(left=10)
        c=self.make(self.during(lambda:self.google_account(left=3600,account_id='UC2',access='AT-other'),reply(400,{'error':'invalid_grant'})))
        self.assertEqual(c.access_token('youtube'),'AT-other')
        self.assertFalse(self.sns.public_account('youtube')['needs_reconnect'])
        self.ig_account()
        c=self.make(self.during(lambda:self.ig_account(left=60*DAY,age=0,account_id='IG2',access='IGT-other'),reply(401)))
        self.assertEqual(c.access_token('instagram'),'IGT-other')
        self.assertFalse(self.sns.public_account('instagram')['needs_reconnect'])

    def test_reconnect_during_temporary_failure(self):
        self.ig_account()
        c=self.make(self.during(lambda:self.ig_account(left=60*DAY,age=0,account_id='IG2',access='IGT-other'),NetError('x')))
        self.assertEqual(c.access_token('instagram'),'IGT-other')
        self.google_account(left=10)
        c=self.make(self.during(lambda:self.google_account(left=3600,account_id='UC2',access='AT-other'),reply(500)))
        self.assertEqual(c.access_token('youtube'),'AT-other')

    def test_reconnected_account_that_is_due_is_refreshed_with_its_own_token(self):
        self.google_account(left=10)
        c=self.make(self.during(lambda:self.google_account(left=20,account_id='UC2',refresh='RT-other'),reply(200,{'access_token':'AT-stale','expires_in':3599})),
                    reply(200,{'access_token':'AT-other-2','expires_in':3599}))
        self.assertEqual(c.access('youtube'),('UC2','AT-other-2'))
        self.assertEqual(form(self.http.calls[1])['refresh_token'],'RT-other')

    def test_disconnect_during_refresh(self):
        self.google_account(left=10)
        c=self.make(self.during(lambda:self.sns.delete_account('youtube'),reply(200,{'access_token':'AT-stale','expires_in':3599})))
        self.error(409,c.access_token,'youtube')
        self.assertIsNone(self.sns.account('youtube'))

    def test_account_replaced_right_after_saving_refresh(self):
        self.google_account(left=10);real=self.sns.update_tokens
        def update(*args,**kwargs):
            changed=real(*args,**kwargs)
            self.google_account(left=3600,account_id='UC2',access='AT-other')
            return changed
        self.sns.update_tokens=update
        self.assertEqual(self.make(reply(200,{'access_token':'AT-2','expires_in':3599})).access('youtube'),('UC2','AT-other'))

    def test_endless_replacement_gives_up(self):
        self.google_account(left=10)
        again=self.during(lambda:self.google_account(left=10),reply(200,{'access_token':'AT-stale','expires_in':3599}))
        c=self.make(*[again]*10)
        self.error(503,c.access_token,'youtube')
        self.assertLessEqual(len(self.http.calls),3)

    def test_store_compare_and_set(self):
        self.google_account(left=3600);old=self.sns.account('youtube')['secret']
        self.google_account(left=3600)  # 같은 값으로 다시 연결해도 저장 값은 달라진다
        current=self.sns.account('youtube')['secret']
        self.assertIs(self.sns.update_tokens('youtube',{'access_token':'AT-stale'},1,expected_secret=old),False)
        self.assertIs(self.sns.mark_reconnect('youtube',expected_secret=old),False)
        a=self.sns.account('youtube')
        self.assertEqual((a['secret'],a['needs_reconnect'],a['expires_at']),(current,False,self.time+3600))
        self.assertIs(self.sns.mark_reconnect('youtube',expected_secret=current),True)
        self.assertIs(self.sns.update_tokens('youtube',{'access_token':'AT-2'},5,expected_secret=current),True)
        self.assertEqual(self.sns.account('youtube')['tokens'],{'access_token':'AT-2'})
        self.assertIs(self.sns.update_tokens('instagram',{},5),False);self.assertIs(self.sns.mark_reconnect('instagram'),False)

    # ---- 해제 ----
    def test_disconnect(self):
        for result in (reply(200),reply(400,{'error':'invalid_token'}),NetError('x')):
            with self.subTest(result=result):
                self.google_account(left=3600);c=self.make(result)
                c.disconnect('youtube')
                self.assertIsNone(self.sns.account('youtube'))
                call,=self.http.calls
                self.assertEqual((call.method,bare(call.url),query(call.url),call.data),('POST','https://oauth2.googleapis.com/revoke',{'token':'RT-old'},b''))
        self.ig_account();c=self.make();c.disconnect('instagram')
        self.assertIsNone(self.sns.account('instagram'));self.assertEqual(self.http.calls,[])
        self.make().disconnect('youtube');self.assertEqual(self.http.calls,[])


    def test_disconnect_deletes_before_revoke(self):
        self.google_account(left=3600);seen=[]
        def revoke():
            seen.append(self.sns.account('youtube'));return reply(200)
        self.make(revoke).disconnect('youtube')
        self.assertEqual(seen,[None])
        self.assertEqual(query(self.http.calls[0].url),{'token':'RT-old'})

    def test_reconnect_during_revoke_survives(self):
        for result in (reply(200),NetError('x')):
            with self.subTest(result=result):
                self.google_account(left=3600)
                c=self.make(self.during(lambda:self.google_account(left=3600,account_id='UC2',access='AT-other',refresh='RT-other'),result))
                c.disconnect('youtube')
                a=self.sns.account('youtube')
                self.assertIsNotNone(a)
                self.assertEqual((a['account_id'],a['tokens']),('UC2',{'access_token':'AT-other','refresh_token':'RT-other'}))
                self.assertEqual(query(self.http.calls[0].url),{'token':'RT-old'})


UNIFIED={**ENV,'IG_APP_ID':'meta-app-id','IG_APP_SECRET':'IGSECRET-value','IG_CONFIG_ID':'cfg-123'}
IG_REDIRECT='https://site.example/sns/callback/instagram'


class UnifiedLoginTests(ConnectTests):
    """새 Meta 앱은 '통합 로그인'(비즈니스용 Facebook 로그인 + 구성 ID)만 쓸 수 있다. IG_CONFIG_ID 가 있으면 그 방식으로 연결한다."""
    def test_authorize_url_uses_facebook_dialog_with_config(self):
        url=self.make(env=UNIFIED).authorize_url('instagram','STATE-1',IG_REDIRECT)
        self.assertEqual(bare(url),'https://www.facebook.com/dialog/oauth')
        self.assertEqual(query(url),{'client_id':'meta-app-id','config_id':'cfg-123','redirect_uri':IG_REDIRECT,
                                     'response_type':'code','state':'STATE-1','override_default_response_type':'true'})
    def test_finish_exchanges_on_graph_facebook_and_reads_assigned_account(self):
        c=self.make(reply(200,{'access_token':'IGT-suat','token_type':'bearer'}),
                    reply(200,{'data':[{'id':'17841499999','username':'daesatu_festival'}]}),env=UNIFIED)
        c.finish('instagram','CODE-secret#_',IG_REDIRECT,7)
        a=self.sns.account('instagram')
        self.assertEqual((a['account_id'],a['name'],a['connected_by'],a['tokens']),('17841499999','daesatu_festival',7,{'access_token':'IGT-suat'}))
        self.assertGreater(a['expires_at'],self.time+365*DAY)   # 시스템 사용자 토큰은 만료되지 않는다
        token,assigned=self.http.calls
        self.assertEqual((token.method,bare(token.url),query(token.url)),('GET','https://graph.facebook.com/v27.0/oauth/access_token',
            {'client_id':'meta-app-id','client_secret':'IGSECRET-value','redirect_uri':IG_REDIRECT,'code':'CODE-secret'}))
        self.assertEqual((assigned.method,bare(assigned.url),query(assigned.url)),('GET','https://graph.facebook.com/v27.0/me/assigned_instagram_accounts',
            {'fields':'id,username','access_token':'IGT-suat'}))
    def test_finish_uses_expiry_when_given(self):
        c=self.make(reply(200,{'access_token':'IGT-suat','expires_in':60*DAY}),reply(200,{'data':[{'id':'1','username':'u'}]}),env=UNIFIED)
        c.finish('instagram','CODE-secret',IG_REDIRECT,7)
        self.assertEqual(self.sns.account('instagram')['expires_at'],self.time+60*DAY)
    def test_finish_without_instagram_account_keeps_old_connection(self):
        self.ig_account(access='IGT-old')
        for second in ([reply(200,{'data':[]})],[reply(403,{'error':{'code':10}})]):
            with self.subTest(second=second):
                c=self.make(reply(200,{'access_token':'IGT-suat'}),*second,env=UNIFIED)
                self.error(400,c.finish,'instagram','CODE-secret',IG_REDIRECT,7)
                self.assertEqual(self.sns.account('instagram')['tokens'],{'access_token':'IGT-old'})
        c=self.make(reply(400,{'error':{'message':'bad code'}}),env=UNIFIED)
        self.error(400,c.finish,'instagram','CODE-secret',IG_REDIRECT,7)
    def test_never_refreshes_unexpired_token(self):
        self.ig_account(left=20*DAY,age=2*DAY)
        c=self.make(env=UNIFIED)
        self.assertEqual(c.access_token('instagram'),'IGT-old')
        self.assertEqual(self.http.calls,[])
    def test_graph_host_follows_login_kind(self):
        self.assertEqual(self.make(env=UNIFIED).instagram_graph(),'https://graph.facebook.com/v27.0')
        self.assertEqual(self.make().instagram_graph(),'https://graph.instagram.com/v27.0')


class HttpTests(unittest.TestCase):
    def setUp(self):
        seen=self.seen=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def answer(self):
                body=self.rfile.read(int(self.headers.get('Content-Length') or 0))
                seen.append((self.command,self.path,body,self.headers.get('Authorization')))
                if self.path.startswith('/move'):
                    self.send_response(int(self.path[5:8]));self.send_header('Location','/target');self.end_headers();return
                status=int(self.path[1:4]) if self.path[1:4].isdigit() else 200
                self.send_response(status);self.send_header('X-Mixed-Case','Value');self.end_headers()
                self.wfile.write(b'[1]' if self.path.endswith('list') else b'{"a":1}')
            do_GET=do_POST=do_PUT=answer
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.base='http://127.0.0.1:%d'%self.server.server_address[1]
    def tearDown(self):self.server.shutdown();self.server.server_close()

    def test_http_does_not_follow_redirect(self):
        for method,status in [('GET',301),('GET',302),('GET',303),('GET',307),('GET',308),('POST',302),('POST',307),('PUT',308)]:
            with self.subTest(method=method,status=status):
                self.seen.clear()
                r=sns_http_v06.call(method,self.base+'/move%d'%status,headers={'Authorization':'Bearer AT-x'},data=None if method=='GET' else b'x')
                self.assertEqual((r.status,r.headers['location']),(status,'/target'))
                self.assertEqual([s[1] for s in self.seen],['/move%d'%status])

    def test_response_and_errors(self):
        r=sns_http_v06.call('GET',self.base+'/200')
        self.assertEqual((r.status,r.headers['x-mixed-case'],r.json()),(200,'Value',{'a':1}))
        for status in (400,401,500):
            r=sns_http_v06.call('POST',self.base+'/%d'%status,data=b'k=v')
            self.assertEqual((r.status,r.json()),(status,{'a':1}));self.assertEqual(self.seen[-1][:3],('POST','/%d'%status,b'k=v'))
        self.assertEqual(sns_http_v06.call('GET',self.base+'/list').json(),{})
        for body in (b'',b'not json',b'\xff'):self.assertEqual(Resp(200,{},body).json(),{})

    def test_file_body(self):
        with tempfile.TemporaryFile() as f:
            f.write(b'video-bytes');f.seek(0)
            sns_http_v06.call('PUT',self.base+'/200',headers={'Content-Length':'11'},data=f)
        self.assertEqual(self.seen[-1][2],b'video-bytes')

    def test_network_error_hides_url(self):
        closed=ThreadingHTTPServer(('127.0.0.1',0),BaseHTTPRequestHandler);port=closed.server_address[1];closed.server_close()
        for url in ('http://127.0.0.1:%d/?access_token=AT-x'%port,'nonsense?access_token=AT-x','http://127.0.0.1:%d/ bad?access_token=AT-x'%port):
            with self.assertRaises(NetError) as c:sns_http_v06.call('GET',url,timeout=5)
            for hidden in ('AT-x','127.0.0.1','http','nonsense'):self.assertNotIn(hidden,str(c.exception))
            self.assertTrue(c.exception.__suppress_context__)


if __name__=='__main__':unittest.main()
