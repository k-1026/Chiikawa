import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cryptography.fernet import Fernet
import server_v06 as server
import sns_api_v06
import sns_http_v06
import sns_media_v06
import sns_publish_v06 as P
from auth_v06 import Store,Error,password_hash,now
from sns_connect_v06 import Connect,RECONNECT
from sns_fakes import FakeHttp,reply,NetError
from sns_store_v06 import Sns
from test_sns_http_v06 import Client,app_env

INIT='https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'
LOCATION='https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&upload_id=SESSION-secret'
MP4=b'\x00\x00\x00\x18ftypmp42'+bytes(range(256))*4
OTHER=MP4+b'other'
PUBLIC={'id','provider','kind','state','link','note','created_at','updated_at'}
CHANGED='연결 계정이 바뀌었어요. 화면을 새로고침해 계정을 확인해 주세요.'


class Http(FakeHttp):
    """파일 객체로 보낸 본문은 부르는 순간에 읽어 남긴다(응답 함수가 그 전에 할 일을 흉내 낸다)."""
    def __call__(self,method,url,headers=None,data=None,timeout=30):
        sent=data.read() if hasattr(data,'read') else data
        return super().__call__(method,url,headers,sent,timeout)

def started(location=LOCATION):return reply(200,None,{'location':location})
def posted(privacy='private',video='VID_123-abc',status=200):return reply(status,{'id':video,'status':{'privacyStatus':privacy}})
def google_error(status,reason):return reply(status,{'error':{'code':status,'message':'GOOGLE-RAW-MESSAGE','errors':[{'reason':reason}]}})


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);self.time=1_000_000
        clock=lambda:self.time
        self.store=Store(root/'db.sqlite3')
        env=app_env()
        self.sns=Sns(self.store,env=env,clock=clock);self.http=Http()
        self.connect=Connect(self.sns,http=self.http,env=env,clock=clock)
        self.files=sns_media_v06.Files(root=root/'media',clock=clock)
        self.owner=self.person('최고','owner')
        self.manager=self.store.provision_manager('게시담당','Manager-test-2026!')
        self.other=self.store.provision_manager('이담당','Manager-test-2027!')
        self.third=self.store.provision_manager('박담당','Manager-test-2028!')
        for user in (self.manager,self.other,self.third):self.sns.set_poster(self.owner,user['id'],True)
        self.link()
        self.waiting=[]
        self.pub=self.publisher()
        self.count=0
    def person(self,name,role):
        with self.store.db() as db:
            uid=db.execute("INSERT INTO users(org_id,employee_id,name,password,role,status,method,contact,verified,consent_at,created_at) VALUES(?,?,?,?,?,'approved','email','',1,?,?)",(role,name,name,password_hash('long-password-123'),role,now(),now())).lastrowid
        return self.store.user(uid)
    def link(self,account='UC1',token='AT-secret'):
        self.sns.save_account('youtube',account,'대사투 공식',{'access_token':token,'refresh_token':'RT-secret'},self.time+10**7,self.owner['id'])
    def publisher(self,spawn=None,instance=None):
        extra={} if instance is None else {'instance':instance}
        return P.Publisher(self.sns,self.connect,self.files,self.http,origin=lambda:'',sleep=lambda s:None,spawn=spawn or (lambda f:f()),**extra)
    def defer(self):return self.publisher(spawn=self.waiting.append)
    def upload(self,user=None,data=MP4,kind='video'):
        user=user or self.manager
        made=self.files.create(user['id'],kind,len(data));self.files.append(user['id'],made['id'],0,data)
        return made['id']
    def body(self,file_id,**over):
        self.count+=1
        body={'request_id':'request-%012d'%self.count,'provider':'youtube','kind':'video','file_ids':[file_id],'account_id':'UC1','confirmed':True,'ai':True,
              'title':'대구 축제 쇼츠','description':'설명입니다\n둘째 줄','privacy':'private','kids':False}
        body.update(over)
        return {k:v for k,v in body.items() if v is not Ellipsis}
    def submit(self,user=None,data=MP4,pub=None,**over):
        user=user or self.manager
        return (pub or self.pub).submit(user,self.body(self.upload(user,data),**over))
    def fails(self,status,fn,*args):
        with self.assertRaises(Error) as caught:fn(*args)
        self.assertEqual(caught.exception.status,status,str(caught.exception));return str(caught.exception)
    def rows(self,table='sns_jobs'):
        with self.store.db() as db:return [dict(r) for r in db.execute('SELECT * FROM '+table)]
    def audit(self):
        with self.store.db() as db:return [tuple(r) for r in db.execute("SELECT actor,action,target,detail FROM audit WHERE action LIKE 'sns_publish%' ORDER BY id")]
    def on_disk(self):return sorted(p.name for p in self.files.dir.iterdir())
    def free(self,file_id,user=None):
        """파일이 남아 있고 잠겨 있지 않은지."""
        self.files.take((user or self.manager)['id'],[file_id],'video');self.files.unlock([file_id])
    def revoke(self,user=None):self.sns.set_poster(self.owner,(user or self.manager)['id'],False)


class YoutubeTests(Base):
    def test_youtube_success(self):
        self.http.replies=[started(),posted('private')]
        job=self.submit(privacy='public',kids=True,ai=False)
        self.assertEqual(set(job),PUBLIC)
        self.assertEqual((job['state'],job['link'],job['provider'],job['kind']),('done','https://youtu.be/VID_123-abc','youtube','video'))
        self.assertIn('실제 공개 범위: 비공개',job['note'])  # 요청은 공개였지만 응답이 비공개
        first,put=self.http.calls;self.assertEqual(len(self.http.calls),2)
        self.assertEqual((first.method,first.url),('POST',INIT))
        self.assertEqual(first.headers,{'Authorization':'Bearer AT-secret','Content-Type':'application/json; charset=UTF-8',
                         'X-Upload-Content-Length':str(len(MP4)),'X-Upload-Content-Type':'video/mp4'})
        self.assertEqual(json.loads(first.data),{'snippet':{'title':'대구 축제 쇼츠','description':'설명입니다\n둘째 줄','categoryId':'22'},
                         'status':{'privacyStatus':'public','selfDeclaredMadeForKids':True,'containsSyntheticMedia':False}})
        self.assertEqual((put.method,put.url,put.data),('PUT',LOCATION,MP4))
        self.assertEqual(put.headers,{'Authorization':'Bearer AT-secret','Content-Length':str(len(MP4)),'Content-Type':'video/mp4'})
        self.assertEqual(self.on_disk(),[])
        self.assertEqual(self.rows()[0]['remote_id'],'VID_123-abc')
        who=self.manager['id']
        self.assertEqual(self.audit(),[(who,'sns_publish_request',None,'youtube/video'),(who,'sns_publish_done',None,'youtube/video')])

    def test_file_is_passed_as_file_object(self):
        """100MB 를 메모리에 올리지 않도록 본문은 파일 객체다."""
        seen=[]
        def http(method,url,headers=None,data=None,timeout=30):
            seen.append(data)
            if method=='POST':return started()
            self.assertTrue(hasattr(data,'read'));self.assertFalse(data.closed)
            return posted(status=201)
        self.pub.http=http
        self.assertEqual(self.submit()['state'],'done');self.assertTrue(seen[1].closed)

    def test_rejects_without_sending(self):
        cases=[(400,{'confirmed':...}),(400,{'confirmed':'true'}),(400,{'confirmed':1}),(400,{'privacy':...}),(400,{'privacy':'friends'}),(400,{'privacy':['public']}),
               (400,{'kids':...}),(400,{'kids':'false'}),(400,{'kids':0}),(400,{'ai':...}),(400,{'ai':'yes'}),
               (400,{'title':'가'*101}),(400,{'title':'   '}),(400,{'title':...}),(400,{'title':'<b'}),(400,{'title':'a>'}),(400,{'title':7}),(400,{'title':'\ud800'}),
               (400,{'description':'<'}),(400,{'description':'>'}),(400,{'description':'가'*1667}),(400,{'description':None}),(400,{'description':'\udfff'}),
               (400,{'request_id':'short'}),(400,{'request_id':'a'*65}),(400,{'request_id':'a'*16+'\n'}),(400,{'request_id':None}),(400,{'request_id':'../'*8}),
               (400,{'provider':'tiktok'}),(400,{'provider':['youtube']}),(400,{'kind':'reel'}),(400,{'kind':{}}),
               (400,{'file_ids':[]}),(400,{'file_ids':'x'}),(400,{'file_ids':[{}]}),(404,{'file_ids':['0'*32]}),(409,{'account_id':...}),(409,{'account_id':None})]
        file_id=self.upload()
        for status,over in cases:
            with self.subTest(over=str(over)[:60]):self.fails(status,self.pub.submit,self.manager,self.body(file_id,**over))
        second=self.upload(data=OTHER)
        self.fails(400,self.pub.submit,self.manager,self.body(file_id,file_ids=[file_id,second]))
        self.revoke();self.fails(403,self.pub.submit,self.manager,self.body(file_id));self.sns.set_poster(self.owner,self.manager['id'],True)
        self.assertEqual((self.http.calls,self.rows(),self.audit()),([],[],[]))
        self.free(file_id);self.free(second)

    def test_title_and_description_limits_are_inclusive(self):
        self.http.replies=[started(),posted()]
        self.assertEqual(self.submit(title='가'*100,description='가'*1666+'ab')['state'],'done')

    def test_not_connected_is_409(self):
        self.sns.delete_account('youtube');file_id=self.upload()
        self.fails(409,self.pub.submit,self.manager,self.body(file_id))
        self.assertEqual((self.http.calls,self.rows()),([],[]));self.free(file_id)

    def test_instagram_is_rejected_cleanly(self):
        self.sns.save_account('instagram','IG1','insta',{'access_token':'IG-secret'},self.time+10**7,self.owner['id'])
        video=self.upload()
        for kind in ('reel','carousel'):
            self.fails(400,self.pub.submit,self.manager,self.body(video,provider='instagram',kind=kind,account_id='IG1',caption='글'))
        self.assertEqual((self.http.calls,self.rows(),self.pub._running),([],[],{}));self.free(video)
        self.http.replies=[started(),posted()]
        self.assertEqual(self.pub.submit(self.manager,self.body(video))['state'],'done')

    def test_account_changed_is_409(self):
        file_id=self.upload();self.link('UC2')
        self.assertEqual(self.fails(409,self.pub.submit,self.manager,self.body(file_id)),CHANGED)
        self.assertEqual((self.http.calls,self.rows()),([],[]));self.free(file_id)

    def test_account_changed_after_submit_is_not_posted(self):
        pub=self.defer();job=self.submit(pub=pub);self.link('UC2','AT2-secret');self.waiting.pop()()
        job=pub.status(self.manager,job['id'])
        self.assertEqual((job['state'],job['note']),('failed',CHANGED));self.assertEqual(self.http.calls,[]);self.assertEqual(self.on_disk(),[])

    def test_account_changed_between_initiate_and_send(self):
        def swap():
            self.link('UC2','AT2-secret');return started()
        self.http.replies=[swap]
        job=self.submit()
        self.assertEqual((job['state'],job['note']),('failed',CHANGED));self.assertEqual([c.method for c in self.http.calls],['POST'])

    def test_sends_with_the_token_read_right_before_sending(self):
        def reconnect_same_account():
            self.link('UC1','AT2-secret');return started()
        self.http.replies=[reconnect_same_account,posted()]
        self.assertEqual(self.submit()['state'],'done')
        self.assertEqual([c.headers['Authorization'] for c in self.http.calls],['Bearer AT-secret','Bearer AT2-secret'])

    def test_permission_revoked_before_send(self):
        def suspend():
            with self.store.db() as db:db.execute("UPDATE users SET status='suspended' WHERE id=?",(self.manager['id'],))
            return started()
        def revoke():
            self.revoke();return started()
        for turn_off in (revoke,suspend):
            with self.subTest(turn_off.__name__):
                self.sns.set_poster(self.owner,self.manager['id'],True)
                self.http.replies=[turn_off];self.http.calls.clear()
                job=self.submit()
                self.assertEqual(job['state'],'failed');self.assertIn('권한',job['note'])
                self.assertEqual([c.method for c in self.http.calls],['POST']);self.assertEqual(self.on_disk(),[])
        self.assertEqual(self.audit()[-1][3],'youtube/video permission')

    def test_permission_revoked_before_job_runs(self):
        pub=self.defer();job=self.submit(pub=pub);self.revoke();self.waiting.pop()()
        self.assertEqual(pub.status(self.manager,job['id'])['state'],'failed');self.assertEqual(self.http.calls,[])

    def test_job_settled_elsewhere_is_not_sent(self):
        """다른 서버가 중단으로 판정한 작업은 보내지 않고 그 판정을 덮지 않는다."""
        def settled():
            self.sns.move(self.rows()[0]['id'],('uploading',),'failed',note='다른 판정');return started()
        self.http.replies=[settled]
        job=self.submit()
        self.assertEqual((job['state'],job['note']),('failed','다른 판정'));self.assertEqual(len(self.http.calls),1)

    def test_bad_location_not_used(self):
        for location in ('','https://evil.example/upload/youtube/x','http://www.googleapis.com/upload/youtube/x','https://www.googleapis.com.evil.example/upload/youtube/x',
                         'https://www.googleapis.com/upload/drive/x','/upload/youtube/x','https://www.googleapis.com/upload/youtube/a b','https://www.googleapis.com/upload/youtube/x\r\nA: b'):
            with self.subTest(location=location):
                self.http.replies=[started(location)];self.http.calls.clear()
                job=self.submit()
                self.assertEqual(job['state'],'failed');self.assertEqual(len(self.http.calls),1);self.assertNotIn('evil',job['note'])

    def test_quota_message(self):
        for status,reason in ((403,'quotaExceeded'),(400,'uploadLimitExceeded')):
            self.http.replies=[google_error(status,reason)];self.http.calls.clear()
            job=self.submit()
            self.assertEqual(job['state'],'failed');self.assertIn('한도',job['note']);self.assertEqual(len(self.http.calls),1)
            self.assertNotIn('GOOGLE-RAW',job['note']);self.assertEqual(self.audit()[-1][3],'youtube/video quota')

    def test_initiate_failures_send_nothing(self):
        for value in (NetError('x'),reply(500),reply(503),reply(302,None,{'location':LOCATION}),google_error(400,'invalidTitle'),reply(401),
                      reply(403,{'error':'weird'}),reply(403,{'error':{'errors':'x'}}),reply(403,{'error':{'errors':[None,{'reason':['x']}]}})):
            with self.subTest(value=getattr(value,'status','net')):
                self.http.replies=[value];self.http.calls.clear()
                job=self.submit()
                self.assertEqual(job['state'],'failed');self.assertEqual(len(self.http.calls),1);self.assertNotIn('GOOGLE-RAW',job['note'])
                self.assertEqual(self.on_disk(),[])

    def test_put_4xx_is_failed_without_query(self):
        self.http.replies=[started(),google_error(400,'invalidVideo')]
        self.assertEqual(self.submit()['state'],'failed');self.assertEqual(len(self.http.calls),2)

    def test_put_unknown_outcomes(self):
        cases=[('net then done',[NetError('x'),posted('unlisted')],'done',''),
               ('500 then 308',[reply(500),reply(308)],'failed','끝까지 보내지 못했어요'),
               ('net then net',[NetError('x'),NetError('x')],'unknown','확인'),
               ('308 then 201',[reply(308),posted(status=201)],'done',''),
               ('200 without id then 404',[reply(200,{'kind':'x'}),reply(404)],'unknown','확인'),
               ('bad id then 200 bad id',[posted(video='../x'),posted(video=5)],'unknown','확인'),
               ('503 then 500',[reply(503),reply(500)],'unknown','확인'),
               ('302 then 200 empty',[reply(302),reply(200)],'unknown','확인')]
        for index,(name,replies,state,note) in enumerate(cases):
            with self.subTest(name):
                self.http.replies=[started(),*replies];self.http.calls.clear()
                job=self.submit(data=MP4+bytes([index]))
                self.assertEqual(job['state'],state);self.assertIn(note,job['note'])
                self.assertEqual(job['link'],'https://youtu.be/VID_123-abc' if state=='done' else '')
                size=len(MP4)+1
                self.assertEqual([len(c.data or b'') for c in self.http.calls[1:]],[size,0])  # 본문 전송은 1회
                query=self.http.calls[2]
                self.assertEqual((query.method,query.url,query.data),('PUT',LOCATION,b''))
                self.assertEqual(query.headers,{'Authorization':'Bearer AT-secret','Content-Length':'0','Content-Range':'bytes */%d'%size})
                self.assertEqual(self.on_disk(),[])

    def test_unexpected_error_before_and_after_sending(self):
        out=io.StringIO()
        boom=RuntimeError('Bearer AT-secret '+LOCATION)
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            self.http.replies=[boom];before=self.submit()
            self.http.replies=[started(),boom];during=self.submit(data=OTHER)
            self.http.replies=[started(),NetError('x'),boom];query=self.submit(data=OTHER+b'2')
        self.assertEqual([j['state'] for j in (before,during,query)],['failed','unknown','unknown'])
        self.assertEqual((self.pub._running,self.on_disk()),({},[]))
        text=out.getvalue()+json.dumps([before,during,query])+str(self.audit())
        for secret in ('AT-secret','SESSION-secret'):self.assertNotIn(secret,text)

    def test_reconnect_error_is_visible(self):
        self.sns.mark_reconnect('youtube')
        job=self.submit()
        self.assertEqual((job['state'],job['note']),('failed',RECONNECT));self.assertEqual(self.http.calls,[])
        self.assertEqual(self.audit()[-1][3],'youtube/video reconnect')

    def test_actual_privacy_missing_or_odd(self):
        self.http.replies=[started(),reply(200,{'id':'abc','status':{'privacyStatus':'<script>'}})]
        job=self.submit()
        self.assertEqual(job['state'],'done');self.assertNotIn('<script>',job['note']);self.assertIn('유튜브에서 확인',job['note'])

    def test_file_gone_before_job_runs(self):
        """24시간 제한으로 지워진 파일은 아무것도 보내지 않고 실패로 끝난다."""
        pub=self.defer();job=self.submit(pub=pub)
        self.time+=86401;self.files.sweep();self.waiting.pop()()
        job=pub.status(self.manager,job['id'])
        self.assertEqual(job['state'],'failed');self.assertIn('다시 올려',job['note']);self.assertEqual(self.http.calls,[])

    def test_file_removed_after_open_is_still_sent_whole(self):
        def expire():
            self.time+=86401;self.files.sweep();self.assertEqual(self.on_disk(),[]);return started()
        self.link();self.http.replies=[expire,posted()]
        self.assertEqual(self.submit()['state'],'done');self.assertEqual(self.http.calls[1].data,MP4)


class DuplicateAndLimitTests(Base):
    def test_same_request_id_posts_once(self):
        self.http.replies=[started(),posted()]
        body=self.body(self.upload())
        first=self.pub.submit(self.manager,body);again=self.pub.submit(self.manager,body)
        self.assertEqual(first,again);self.assertEqual((len(self.http.calls),len(self.rows())),(2,1))
        # 파일이 이미 없어도, 확인 값이 빠져도 기존 작업을 돌려준다
        self.assertEqual(self.pub.submit(self.manager,{'request_id':body['request_id']}),first)
        self.fails(409,self.pub.submit,self.other,body)

    def race(self,pub,bodies,user=None):
        """첫 파일 가져가기를 느리게 만들어 겹칠 틈을 넓힌다."""
        gate=threading.Barrier(len(bodies));results=[None]*len(bodies);real=self.files.take
        def take(*args):
            result=real(*args);time.sleep(0.05);return result
        def send(i,who,body):
            gate.wait()
            try:results[i]=pub.submit(who,body)
            except Exception as e:results[i]=e
        threads=[threading.Thread(target=send,args=(i,*pair)) for i,pair in enumerate(bodies)]
        with patch.object(self.files,'take',take):
            for t in threads:t.start()
            for t in threads:t.join(30)
        return results

    def test_simultaneous_same_request_id_posts_once(self):
        pub=self.defer();body=self.body(self.upload())
        results=self.race(pub,[(self.manager,body)]*8)
        self.assertTrue(all(isinstance(r,dict) and r['id']==body['request_id'] for r in results),results)
        self.assertEqual((len(self.waiting),len(self.rows())),(1,1))
        self.http.replies=[started(),posted()];self.waiting.pop()()
        self.assertEqual(len(self.http.calls),2)

    def test_simultaneous_requests_respect_server_limit(self):
        pub=self.defer();users=[self.manager,self.other,self.third,self.owner]
        bodies=[(u,self.body(self.upload(u,MP4+bytes([i])))) for i,u in enumerate(users)]
        results=self.race(pub,bodies)
        self.assertEqual((len(self.waiting),len(self.rows()),len(pub._running)),(2,2,2),results)
        self.assertEqual(sorted(r.status for r in results if isinstance(r,Error)),[429,429])
        for (user,body),result in zip(bodies,results):
            if isinstance(result,Error):self.free(body['file_ids'][0],user)

    def test_simultaneous_requests_respect_user_limit(self):
        pub=self.defer()
        results=self.race(pub,[(self.manager,self.body(self.upload(data=MP4+bytes([i])))) for i in range(4)])
        self.assertEqual((len(self.waiting),len(self.rows())),(1,1),results)

    def test_limits_release_after_every_outcome(self):
        pub=self.defer();self.submit(pub=pub)
        file_id=self.upload(data=OTHER)
        self.assertIn('진행 중',self.fails(429,pub.submit,self.manager,self.body(file_id)));self.free(file_id)
        self.submit(self.other,MP4+b'2',pub=pub)
        self.fails(429,pub.submit,self.third,self.body(self.upload(self.third,MP4+b'3')))
        self.assertEqual(len(self.rows()),2)
        self.http.replies=[reply(500)];self.waiting.pop(0)()
        self.assertEqual(pub.submit(self.manager,self.body(file_id))['state'],'uploading')
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            while self.waiting:
                self.http.replies=[RuntimeError('x')];self.waiting.pop(0)()
        self.assertEqual(pub._running,{})

    def test_limit_does_not_hide_same_file_conflict(self):
        pub=self.defer();self.submit(pub=pub)
        again=self.upload()
        self.assertIn('같은 파일',self.fails(409,pub.submit,self.manager,self.body(again)));self.free(again)
        self.submit(self.other,OTHER,pub=pub)  # 서버 전체도 가득 참
        third=self.upload(self.third)
        self.assertIn('같은 파일',self.fails(409,pub.submit,self.third,self.body(third)));self.free(third,self.third)

    def test_same_file_while_active_or_unknown_is_409(self):
        self.sns.create_job('other-job-0000000001',self.other['id'],'youtube','video','UC1',P.fingerprint('youtube','UC1',[hashlib.sha256(MP4).hexdigest()]),'elsewhere')
        for state in ('uploading','processing','publishing','unknown'):
            with self.store.db() as db:db.execute('UPDATE sns_jobs SET state=?',(state,))
            file_id=self.upload()
            self.fails(409,self.pub.submit,self.manager,self.body(file_id));self.free(file_id);self.files.delete([file_id])
        self.assertEqual((self.http.calls,len(self.rows()),self.pub._running),([],1,{}))
        with self.store.db() as db:db.execute("UPDATE sns_jobs SET state='done'")
        self.http.replies=[started(),posted()]
        self.assertEqual(self.submit()['state'],'done')

    def test_database_failure_at_creation_leaves_nothing_locked_or_stuck(self):
        file_id=self.upload();body=self.body(file_id);real=self.sns.create_job
        def before(*args):raise RuntimeError('db down')
        def after(*args):
            real(*args);raise RuntimeError('connection lost after commit')
        for broken in (before,after):
            with patch.object(self.sns,'create_job',broken):
                with self.assertRaises(RuntimeError):self.pub.submit(self.manager,body)
            self.free(file_id);self.assertEqual(self.pub._running,{})
        self.assertEqual([r['state'] for r in self.rows()],['failed'])
        self.assertEqual(self.http.calls,[])

    def test_stale_pending_write_does_not_hit_retried_job(self):
        """작업을 만들지 못하고 실패 기록도 못 남긴 뒤, 같은 번호로 다시 눌러 만든 작업은 건드리지 않는다."""
        pub=self.defer();body=self.body(self.upload());real=self.sns.job;down=[]
        def create(*args):
            down.append(1);raise RuntimeError('db down')
        def job(job_id):
            if down:raise RuntimeError('db down')
            return real(job_id)
        out=io.StringIO()
        with patch.object(self.sns,'create_job',create),patch.object(self.sns,'job',job),contextlib.redirect_stdout(out):
            with self.assertRaises(RuntimeError):pub.submit(self.manager,body)
        self.assertEqual(pub.submit(self.manager,body)['state'],'uploading')
        self.assertEqual(pub.status(self.manager,body['request_id'])['state'],'uploading')
        self.http.replies=[started(),posted()];self.waiting.pop()()
        self.assertEqual(pub.status(self.manager,body['request_id'])['state'],'done')

    def test_job_created_elsewhere_meanwhile_is_returned(self):
        file_id=self.upload();body=self.body(file_id);real=self.sns.create_job
        def raced(job_id,user_id,*rest):
            real(job_id,user_id,'youtube','video','UC1','their-fingerprint','elsewhere');return real(job_id,user_id,*rest)
        with patch.object(self.sns,'create_job',raced):job=self.pub.submit(self.manager,body)
        self.assertEqual(job['id'],body['request_id']);self.assertEqual((self.http.calls,self.pub._running),([],{}));self.free(file_id)

    def test_spawn_failure_does_not_leave_job_stuck(self):
        def broken(f):raise RuntimeError('cannot start thread')
        out=io.StringIO()
        with contextlib.redirect_stdout(out):job=self.submit(pub=self.publisher(spawn=broken))
        self.assertEqual(job['state'],'failed');self.assertEqual((self.on_disk(),self.http.calls),([],[]))
        self.assertEqual(self.rows()[0]['state'],'failed')

    def test_lost_final_write_is_applied_later(self):
        """결과를 적는 순간 저장소가 끊겨도, 확인한 결과는 다음 조회 때 적는다."""
        real=self.sns.move
        def move(job_id,expect,state,**fields):
            if state=='done':raise RuntimeError('db down')
            return real(job_id,expect,state,**fields)
        self.http.replies=[started(),posted()];out=io.StringIO()
        with patch.object(self.sns,'move',move),contextlib.redirect_stdout(out):job=self.submit()
        self.assertEqual((job['state'],self.pub._running,self.on_disk()),('publishing',{},[]))
        job=self.pub.status(self.manager,job['id'])
        self.assertEqual((job['state'],job['link']),('done','https://youtu.be/VID_123-abc'))
        self.assertEqual(self.audit()[-1][1],'sns_publish_done')

    def test_confirmed_post_wins_over_other_servers_unknown(self):
        def other_server():
            self.sns.move(self.rows()[0]['id'],('publishing',),'unknown');return posted()
        self.http.replies=[started(),other_server]
        self.assertEqual(self.submit()['state'],'done')

    def test_default_spawn_runs_in_background(self):
        release=threading.Event();finished=threading.Event()
        def slow():
            release.wait(10);return started()
        def last():
            finished.set();return posted()
        self.http.replies=[slow,last]
        pub=P.Publisher(self.sns,self.connect,self.files,self.http,origin=lambda:'')
        job=pub.submit(self.manager,self.body(self.upload()))
        self.assertEqual(job['state'],'uploading');release.set();self.assertTrue(finished.wait(10))
        for _ in range(200):
            if not pub._running:break
            time.sleep(0.02)
        self.assertEqual(pub.status(self.manager,job['id'])['state'],'done')
        self.assertRegex(pub.instance,r'[0-9a-f]{16}');self.assertNotEqual(pub.instance,self.publisher().instance)


class ReadAndResolveTests(Base):
    def seed(self,job_id,state,instance='old-instance',user=None,fingerprint=None):
        self.sns.create_job(job_id,(user or self.manager)['id'],'youtube','video','UC1',fingerprint or job_id,instance)
        if state!='uploading':self.sns.move(job_id,('uploading',),state)

    def test_interrupted_after_restart(self):
        expected={'uploading':'failed','processing':'unknown','publishing':'unknown'}
        for state in expected:self.seed('job-'+state+'-000000000',state)
        self.seed('job-mine-0000000000000','publishing',instance=self.pub.instance)
        self.time+=900
        before={j['id']:j['state'] for j in self.pub.recent(self.manager)}
        self.assertEqual([before['job-'+s+'-000000000'] for s in expected],list(expected))
        self.time+=1
        after={j['id']:j for j in self.pub.recent(self.manager)}
        for state,result in expected.items():self.assertEqual(after['job-'+state+'-000000000']['state'],result,state)
        self.assertEqual(after['job-uploading-000000000']['note'],'서버가 다시 시작됐어요. 파일을 다시 올려 주세요.')
        self.assertEqual(after['job-mine-0000000000000']['state'],'publishing')
        self.assertEqual(sorted(a[1] for a in self.audit()),['sns_publish_failed','sns_publish_unknown','sns_publish_unknown'])
        self.assertTrue(all(a[3]=='youtube/video interrupted' for a in self.audit()))
        self.pub.recent(self.manager);self.assertEqual(len(self.audit()),3)
        self.assertEqual(self.http.calls,[])

    def test_interrupted_is_judged_by_status_and_resubmit(self):
        self.seed('job-publishing-0000000','publishing');self.seed('job-uploading-00000000','uploading')
        self.time+=901
        self.assertEqual(self.pub.status(self.manager,'job-publishing-0000000')['state'],'unknown')
        self.assertEqual(self.pub.submit(self.manager,{'request_id':'job-uploading-00000000'})['state'],'failed')

    def test_resolve(self):
        mark=P.fingerprint('youtube','UC1',[hashlib.sha256(MP4).hexdigest()])
        self.http.replies=[started(),NetError('x'),NetError('x')]
        job=self.submit();self.assertEqual(job['state'],'unknown')
        self.fails(404,self.pub.resolve,self.other,job['id']);self.fails(404,self.pub.resolve,self.manager,'no-such-job-0000000000')
        file_id=self.upload();self.fails(409,self.pub.submit,self.manager,self.body(file_id))
        resolved=self.pub.resolve(self.manager,job['id'])
        self.assertEqual(resolved['state'],'failed');self.assertEqual(set(resolved),PUBLIC)
        self.assertEqual(self.audit()[-1],(self.manager['id'],'sns_publish_failed',self.manager['id'],'youtube/video not_posted'))
        self.fails(409,self.pub.resolve,self.manager,job['id'])
        self.http.replies=[started(),posted()]
        self.assertEqual(self.pub.submit(self.manager,self.body(file_id))['state'],'done')
        self.assertEqual([r['fingerprint'] for r in self.rows()],[mark,mark])
        for state in ('uploading','processing','publishing','done','failed'):
            self.seed('job-state-%s-00000000'%state,state,instance=self.pub.instance)
            self.fails(409,self.pub.resolve,self.manager,'job-state-%s-00000000'%state)
        self.seed('job-owner-resolves-000','unknown')
        self.assertEqual(self.pub.resolve(self.owner,'job-owner-resolves-000')['state'],'failed')
        self.assertEqual(self.audit()[-1][:3],(self.owner['id'],'sns_publish_failed',self.manager['id']))

    def test_jobs_privacy(self):
        self.seed('job-of-manager-0000000','done');self.seed('job-of-other-000000000','done',user=self.other)
        self.assertEqual([j['id'] for j in self.pub.recent(self.manager)],['job-of-manager-0000000'])
        self.fails(404,self.pub.status,self.manager,'job-of-other-000000000')
        self.assertEqual(self.pub.status(self.owner,'job-of-other-000000000')['id'],'job-of-other-000000000')
        self.assertEqual(len(self.pub.recent(self.owner)),2)
        for job in self.pub.recent(self.owner)+[self.pub.status(self.manager,'job-of-manager-0000000')]:self.assertEqual(set(job),PUBLIC)
        suspended={**self.manager,'status':'suspended'}
        for call,args in ((self.pub.status,(suspended,'job-of-manager-0000000')),(self.pub.recent,(suspended,)),(self.pub.resolve,(suspended,'job-of-manager-0000000'))):
            self.fails(403,call,*args)

    def test_disabled_queries_no_sns_tables(self):
        off=Sns(self.store,env={})
        pub=P.Publisher(off,Connect(off,http=self.http,env={}),self.files,self.http,origin=lambda:'',spawn=lambda f:f())
        seen=[];real=self.store.db
        @contextlib.contextmanager
        def traced():
            with real() as db:
                db.set_trace_callback(seen.append);yield db
        with patch.object(self.store,'db',traced):
            self.assertEqual(pub.recent(self.owner),[])
            self.fails(404,pub.status,self.owner,'job-of-manager-0000000')
            self.fails(503,pub.resolve,self.owner,'job-of-manager-0000000')
            self.fails(503,pub.submit,self.owner,self.body('0'*32))
        self.assertEqual([s for s in seen if 'sns_' in s],[])


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);cls.srv.daemon_threads=True
        cls.base='http://127.0.0.1:%d'%cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):cls.srv.shutdown();cls.srv.server_close()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);root=Path(self.tmp.name)
        old=server.STORE;self.addCleanup(lambda:(setattr(server,'STORE',old),setattr(server,'_SNS',None)))
        server.STORE=Store(root/'db.sqlite3');server._SNS=None
        for p in (patch.object(server,'PUBLIC_ORIGIN_FILE',root/'no-origin.json'),patch.dict(os.environ,{'PUBLIC_ORIGIN':'','PUBLIC_WEB_ORIGINS':''})):
            p.start();self.addCleanup(p.stop)
        self.owner=server.STORE.provision_local_owner('김승희','Local-12345')
        with server.STORE.db() as db:db.execute("UPDATE users SET verified=1,status='approved' WHERE id=?",(self.owner['id'],))
        self.owner=server.STORE.user(self.owner['id'])
        self.manager=server.STORE.provision_manager('게시담당','Manager-test-2026!')
        self.root=root

    def inject(self,*replies,env=None):
        self.http=Http(*replies)
        self.app=server._SNS=sns_api_v06.App(server.STORE,env=app_env() if env is None else env,http=self.http,origin=server.public_origin,
                                              files=sns_media_v06.Files(root=self.root/'media'))
        return self.app

    def client(self,user,scope='normal'):
        raw,csrf=server.STORE.new_session(user['id'],scope=scope);return Client(self.base,raw,csrf)

    def test_publish_routes(self):
        app=self.inject(started(),NetError('x'),NetError('x'))
        app.sns.save_account('youtube','UC1','대사투 공식',{'access_token':'AT-secret','refresh_token':'RT-secret'},now()+10**7,self.owner['id'])
        app.sns.set_poster(self.owner,self.manager['id'],True)
        app.publisher.spawn=lambda f:f()
        self.assertIs(app.publisher,app.publisher);self.assertIs(app.publisher.origin,server.public_origin)
        manager,owner=self.client(self.manager),self.client(self.owner,'owner_mfa')
        made=app.files.create(self.manager['id'],'video',len(MP4));app.files.append(self.manager['id'],made['id'],0,MP4)
        body={'request_id':'route-request-000001','provider':'youtube','kind':'video','file_ids':[made['id']],'account_id':'UC1','confirmed':True,'ai':True,
              'title':'제목','description':'','privacy':'private','kids':False}
        anonymous=Client(self.base)
        for path in ('/api/sns/jobs','/api/sns/jobs/route-request-000001'):self.assertEqual(anonymous.call(path)[0],401,path)
        self.assertEqual(Client(self.base,manager.cookie,'wrong').call('/api/sns/publish',body)[0],403)
        self.assertEqual(self.http.calls,[])
        texts=[]
        def get(client,path,payload=None):
            status,raw,_=client.call(path,payload);texts.append(raw);return status,json.loads(raw)
        status,d=get(manager,'/api/sns/publish',body);self.assertEqual(status,200,d)
        self.assertEqual((set(d),set(d['job']),d['job']['state']),({'job'},PUBLIC,'unknown'))
        status,d=get(manager,'/api/sns/jobs');self.assertEqual((status,set(d),[j['id'] for j in d['jobs']]),(200,{'jobs'},['route-request-000001']))
        status,d=get(owner,'/api/sns/jobs/route-request-000001');self.assertEqual((status,d['job']['state']),(200,'unknown'))
        self.assertEqual(manager.call('/api/sns/jobs/route-request-999999')[0],404)
        self.assertEqual(manager.call('/api/sns/jobs/bad%2F..')[0],404)
        resolve='/api/sns/jobs/route-request-000001/resolve'
        for wrong in ({},{'not_posted':'true'},{'not_posted':1},{'not_posted':False}):self.assertEqual(manager.call(resolve,wrong)[0],400,wrong)
        self.assertEqual(get(manager,'/api/sns/jobs/route-request-000001')[1]['job']['state'],'unknown')
        status,d=get(manager,resolve,{'not_posted':True});self.assertEqual((status,d['job']['state']),(200,'failed'))
        texts.append(owner.call('/api/admin/audit')[1])
        for text in texts:
            for secret in ('AT-secret','RT-secret','SESSION-secret','fingerprint','instance','account_id'):self.assertNotIn(secret,text)

    def test_disabled_routes_leave_server_working(self):
        self.inject(env={});owner=self.client(self.owner,'owner_mfa')
        self.assertEqual(owner.json('/api/sns/jobs'),(200,{'jobs':[]}))
        self.assertEqual(owner.call('/api/sns/jobs/route-request-000001')[0],404)
        self.assertEqual(owner.call('/api/sns/publish',{'request_id':'route-request-000001'})[0],503)
        self.assertEqual(owner.call('/api/workspace')[0],200)

    def test_reading_jobs_does_not_create_file_folder(self):
        server._SNS=app=sns_api_v06.App(server.STORE,env=app_env(),http=Http(),origin=server.public_origin)
        with patch.object(sns_media_v06,'Files',side_effect=AssertionError('no files')):
            self.assertEqual(self.client(self.manager).json('/api/sns/jobs'),(200,{'jobs':[]}))
        self.assertIsNone(app._files)


class StreamingTests(unittest.TestCase):
    def test_http_call_streams_file_and_keeps_308(self):
        """진짜 sns_http_v06.call 을 이 컴퓨터 안의 서버에 대고 확인한다."""
        got={}
        class Sink(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_PUT(self):
                length=int(self.headers['Content-Length']);digest,left=hashlib.sha256(),length
                while left:
                    piece=self.rfile.read(min(65536,left))
                    if not piece:break
                    digest.update(piece);left-=len(piece)
                got.update(received=length-left,sha=digest.hexdigest(),chunked=self.headers.get('Transfer-Encoding'))
                self.send_response(308);self.send_header('Location','http://127.0.0.1:1/next');self.send_header('Content-Length','0');self.end_headers()
        srv=server.ThreadingHTTPServer(('127.0.0.1',0),Sink);threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        data=os.urandom(3*1024*1024)
        class Source(io.BytesIO):
            sizes=[]
            def read(self,size=-1):
                self.sizes.append(size);return super().read(size)
        response=sns_http_v06.call('PUT','http://127.0.0.1:%d/up'%srv.server_port,{'Content-Length':str(len(data)),'Content-Type':'video/mp4'},Source(data))
        self.assertEqual((response.status,response.headers['location']),(308,'http://127.0.0.1:1/next'))
        self.assertEqual(got,{'received':len(data),'sha':hashlib.sha256(data).hexdigest(),'chunked':None})
        self.assertTrue(all(0<size<=65536 for size in Source.sizes),Source.sizes[:3])


if __name__=='__main__':unittest.main()
