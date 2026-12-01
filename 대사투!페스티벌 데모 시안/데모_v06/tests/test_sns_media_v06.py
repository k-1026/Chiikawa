import hashlib
import io
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from PIL import Image,ImageFile
import server_v06 as server
import sns_api_v06
import sns_media_v06 as M
from auth_v06 import Store,Error
from test_sns_http_v06 import Client,app_env

MP4=b'\x00\x00\x00\x18ftypmp42'+bytes(range(256))*4


def encode(image,fmt='PNG',**options):
    out=io.BytesIO();image.save(out,fmt,**options);return out.getvalue()

def header_only_png(width,height):
    """화소 수만 크게 적은 아주 작은 PNG. 실제로 큰 그림을 만들지 않는다."""
    def part(name,body):return struct.pack('>I',len(body))+name+body+struct.pack('>I',zlib.crc32(name+body))
    return b'\x89PNG\r\n\x1a\n'+part(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+part(b'IDAT',zlib.compress(b''))+part(b'IEND',b'')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.time=1_000_000
        self.files=M.Files(root=self.root/'media',clock=lambda:self.time)
        self.dir=self.root/'media'/'daesatu_sns'
    def put(self,data,kind='video',user=1,piece=None):
        made=self.files.create(user,kind,len(data));piece=piece or len(data)
        for at in range(0,len(data),piece):result=self.files.append(user,made['id'],at,data[at:at+piece])
        return made['id'],result
    def fails(self,status,fn,*args):
        with self.assertRaises(Error) as caught:fn(*args)
        self.assertEqual(caught.exception.status,status,str(caught.exception));return str(caught.exception)
    def on_disk(self):return sorted(p.name for p in self.dir.iterdir())


class FilesTests(Base):
    def test_constants(self):
        self.assertEqual((M.CHUNK,M.VIDEO_MAX,M.IMAGE_MAX,M.TOTAL_MAX),(3*1024*1024,100*1024*1024,8*1024*1024,300*1024*1024))
        self.assertEqual(M.PIXEL_MAX,16_000_000)

    def test_chunks_assemble_and_hash(self):
        made=self.files.create(1,'video',len(MP4))
        self.assertEqual(made['chunk'],M.CHUNK)
        self.assertEqual(self.files.append(1,made['id'],0,MP4[:600]),{'received':600,'ready':False})
        self.assertEqual(self.files.append(1,made['id'],600,MP4[600:]),{'received':len(MP4),'ready':True})
        [taken]=self.files.take(1,[made['id']],'video')
        self.assertEqual(set(taken),{'id','path','size','sha256','mime'})
        self.assertEqual((taken['id'],taken['size'],taken['mime']),(made['id'],len(MP4),'video/mp4'))
        self.assertEqual(taken['sha256'],hashlib.sha256(MP4).hexdigest())
        self.assertEqual(Path(taken['path']).read_bytes(),MP4)
        self.assertEqual(self.dir.stat().st_mode&0o777,0o700)
        self.assertEqual(Path(taken['path']).stat().st_mode&0o777,0o600)

    def test_offset_rules(self):
        made=self.files.create(1,'video',len(MP4));fid=made['id']
        self.files.append(1,fid,0,MP4[:100])
        self.assertIn('100',self.fails(409,self.files.append,1,fid,200,MP4[200:300]))
        self.fails(409,self.files.append,1,fid,50,MP4[50:150])
        self.assertEqual(self.files.append(1,fid,0,MP4[:100]),{'received':100,'ready':False})
        self.assertEqual((self.dir/fid).stat().st_size,100)
        self.fails(409,self.files.append,1,fid,0,b'x'*100)  # 같은 자리, 다른 내용
        self.fails(413,self.files.append,1,fid,100,MP4[100:]+b'x')
        self.assertEqual((self.dir/fid).stat().st_size,100)
        done=self.files.append(1,fid,100,MP4[100:])
        self.assertEqual(self.files.append(1,fid,100,MP4[100:]),done)  # 마지막 조각 재전송
        self.assertEqual((self.dir/fid).read_bytes(),MP4)
        for offset in (-1,'0',None,True,1.0):self.fails(400,self.files.append,1,fid,offset,b'a')
        self.fails(400,self.files.append,1,fid,len(MP4),b'')
        with patch.object(M,'CHUNK',10):self.fails(413,self.files.append,1,fid,len(MP4),b'x'*11)

    def test_limits(self):
        for kind,top in (('video',M.VIDEO_MAX),('image',M.IMAGE_MAX)):
            self.fails(413,self.files.create,1,kind,top+1)
            for size in (0,-1,'10',None,True,1.5):self.fails(400,self.files.create,1,kind,size)
        for kind in ('audio','',None,['video']):self.fails(400,self.files.create,1,kind,10)
        self.assertEqual(self.on_disk(),[])
        for user in (1,2,3):self.files.create(user,'video',M.VIDEO_MAX)  # 크기만 알리고 쓰지 않는다
        self.fails(429,self.files.create,4,'image',1)

    def test_pending_limit_per_user(self):
        made=[self.files.create(1,'image',10)['id'] for _ in range(10)]
        self.fails(429,self.files.create,1,'image',10)
        self.files.create(2,'image',10)
        self.files.delete(made[:1]);self.files.create(1,'image',10)

    def test_taken_files_are_not_pending(self):
        ids=[self.put(MP4)[0] for _ in range(10)]
        self.files.take(1,ids[:1],'video');self.files.create(1,'video',10)

    def test_video_must_be_mp4(self):
        for data in (b'not a video at all',b'ftyp',b'abc'):
            made=self.files.create(1,'video',len(data))
            self.assertIn('MP4',self.fails(400,self.files.append,1,made['id'],0,data))
            self.fails(404,self.files.append,1,made['id'],0,data)
        self.assertEqual(self.on_disk(),[])

    def result_image(self,data):
        fid,result=self.put(data,'image',piece=M.CHUNK)
        self.assertEqual(result,{'received':len(data),'ready':True})
        [taken]=self.files.take(1,[fid],'image')
        raw=Path(taken['path']).read_bytes()
        self.assertEqual((taken['mime'],taken['size'],taken['sha256']),('image/jpeg',len(raw),hashlib.sha256(raw).hexdigest()))
        self.assertEqual(self.on_disk().count(fid),1)
        image=Image.open(io.BytesIO(raw));image.load()
        self.assertEqual((image.format,image.mode,image.size),('JPEG','RGB',(1080,1350)))
        self.assertFalse(image.getexif().get(0x0112))
        return image

    def near(self,pixel,want):
        for a,b in zip(pixel,want):self.assertLess(abs(a-b),12,(pixel,want))

    def test_image_normalised(self):
        source=Image.new('RGBA',(2160,2700),(0,0,0,0));source.paste((200,0,0,255),(0,0,2160,1350))
        image=self.result_image(encode(source))
        self.near(image.getpixel((540,300)),(200,0,0));self.near(image.getpixel((540,1100)),(255,255,255))

    def test_palette_transparency_is_white(self):
        source=Image.new('P',(400,500),0);source.putpalette([0,0,0]+[0,0,0]*255);source.info['transparency']=0
        self.near(self.result_image(encode(source,transparency=0)).getpixel((10,10)),(255,255,255))

    def test_large_image_keeps_layout(self):
        source=Image.new('RGBA',(3456,4320),(0,0,255,255));source.paste((0,160,0,255),(0,2160,3456,4320))
        image=self.result_image(encode(source,compress_level=1))
        for y,want in ((10,(0,0,255)),(660,(0,0,255)),(690,(0,160,0)),(1340,(0,160,0))):self.near(image.getpixel((540,y)),want)

    def test_exif_rotation_applied_before_ratio(self):
        source=Image.new('RGB',(1350,1080),(0,0,255));source.paste((255,0,0),(0,0,675,1080))  # 왼쪽 빨강
        exif=Image.Exif();exif[0x0112]=6  # 시계 방향 90도로 돌려 봐야 하는 사진: 왼쪽이 위가 된다
        image=self.result_image(encode(source,'JPEG',exif=exif.tobytes()))
        self.near(image.getpixel((540,200)),(255,0,0));self.near(image.getpixel((540,1150)),(0,0,255))
        upright=Image.new('RGB',(1080,1350))
        data=encode(upright,'JPEG',exif=exif.tobytes())  # 돌리면 5:4 가 된다
        made=self.files.create(1,'image',len(data));self.fails(400,self.files.append,1,made['id'],0,data)

    def test_image_rejections(self):
        cases=[encode(Image.new('RGB',(1080,1080))),encode(Image.new('RGB',(1080,1350)),'GIF'),
               encode(Image.new('RGB',(1080,1350)),'WEBP'),b'photo.jpg but only text',
               header_only_png(5660,7075),header_only_png(40000,50000),
               encode(Image.new('RGB',(1080,1350)),'JPEG')[:300],encode(Image.new('I;16',(400,500)))]
        for data in cases:
            made=self.files.create(1,'image',len(data))
            text=self.fails(400,self.files.append,1,made['id'],0,data)
            self.assertTrue('1080×1350' in text or 'JPEG' in text,text)
            self.fails(404,self.files.take,1,[made['id']],'image')
        self.assertEqual(self.on_disk(),[])

    def test_pixel_limit_checked_before_decoding(self):
        """화소 수가 넘으면 화소를 풀지 않고 거절한다(EXIF 없는 PNG 는 getexif() 만으로도 전체를 푼다)."""
        data=encode(Image.new('RGB',(3584,4480)),compress_level=1)  # 4:5, 약 1606만 화소
        for case in (data,header_only_png(3584,4480)):
            made=self.files.create(1,'image',len(case))
            with patch.object(ImageFile.ImageFile,'load',side_effect=AssertionError('decoded')) as load:
                self.assertEqual(self.fails(400,self.files.append,1,made['id'],0,case),M.BIG_IMAGE)
            load.assert_not_called()

    def test_decoded_image_released_inside_lock(self):
        """성공·거절 모두, 변환 잠금을 풀기 전에 원본을 닫는다. 거절 때는 오류 추적이 이미지를 붙들고 있을 수 있다."""
        real=Image.open;cut=encode(Image.new('RGB',(1080,1350)),'JPEG')  # 열리지만 푸는 중에 실패하게 자른다
        for data,ok in ((encode(Image.new('RGB',(1080,1350))),True),(encode(Image.new('RGB',(1080,1080))),False),
                        (encode(Image.new('I;16',(400,500))),False),(cut[:len(cut)//2],False),
                        (header_only_png(3584,4480),False)):
            opened=[];closed_locked=[]
            def spy(*args,**kwargs):
                image=real(*args,**kwargs);close=image.close
                def recording():
                    closed_locked.append(M._IMAGE_LOCK.locked());close()
                image.close=recording;opened.append(image);return image
            source=self.root/'source';source.write_bytes(data)
            with patch.object(Image,'open',spy):
                if ok:M._to_jpeg(source,self.root/'out')
                else:
                    with self.assertRaises(Error):M._to_jpeg(source,self.root/'out')
            self.assertEqual((len(opened),closed_locked[:1]),(1,[True]),ok)
            with self.assertRaises(ValueError):opened[0].getpixel((0,0))

    def test_other_users_file(self):
        fid=self.files.create(1,'video',len(MP4))['id']
        self.fails(404,self.files.append,2,fid,0,MP4)
        self.files.append(1,fid,0,MP4)
        self.fails(404,self.files.take,2,[fid],'video')
        self.fails(404,self.files.append,2,fid,0,MP4)
        for bad in ('../x','',None,5,['a']):self.fails(404,self.files.append,1,bad,0,MP4)

    def test_take_is_all_or_nothing_and_locks(self):
        first,_=self.put(MP4);second,_=self.put(MP4)
        waiting=self.files.create(1,'video',10)['id']
        self.fails(409,self.files.take,1,[first,waiting],'video')
        self.fails(400,self.files.take,1,[first],'image')
        self.fails(400,self.files.take,1,[first,first],'video')
        for bad in ([],None,first):self.fails(400,self.files.take,1,bad,'video')
        self.fails(404,self.files.take,1,[first,'0'*32],'video')
        self.assertEqual([f['id'] for f in self.files.take(1,[second,first],'video')],[second,first])
        self.fails(409,self.files.take,1,[first],'video')
        self.files.unlock([first,'0'*32]);self.files.take(1,[first],'video')

    def test_public_url_lifecycle(self):
        fid,_=self.put(MP4)
        name=self.files.expose(fid)
        self.assertGreaterEqual(len(name),40);self.assertTrue(name.endswith('.mp4'));self.assertNotIn(fid,name)
        self.assertEqual(self.files.expose(fid),name)
        path,mime=self.files.resolve(name)
        self.assertEqual((path.read_bytes(),mime),(MP4,'video/mp4'))
        for bad in ('../x',name[:-4],name+'x',name.upper(),fid,fid+'.mp4','',None,'../daesatu_sns/'+fid):self.assertIsNone(self.files.resolve(bad),bad)
        picture,_=self.put(encode(Image.new('RGB',(1080,1350))),'image')
        self.assertTrue(self.files.expose(picture).endswith('.jpg'))
        self.fails(404,self.files.expose,self.files.create(1,'video',10)['id'])
        self.files.delete([fid,'0'*32])
        self.assertIsNone(self.files.resolve(name));self.assertFalse(path.exists());self.fails(404,self.files.expose,fid)

    def test_sweep_removes_old(self):
        """게시에 쓰는 중인 파일은 쉬어도 남지만 24시간은 넘기지 못한다."""
        busy,_=self.put(MP4);self.files.take(1,[busy],'video');name=self.files.expose(busy)
        self.time+=86399;new,_=self.put(MP4)  # create 가 먼저 sweep 한다
        self.assertEqual(self.on_disk(),sorted([busy,new]));self.assertIsNotNone(self.files.resolve(name))
        self.time+=2;self.files.sweep()
        self.assertEqual(self.on_disk(),[new]);self.assertIsNone(self.files.resolve(name))

    def test_abandoned_uploads_free_space(self):
        for user in (1,2,3):self.files.create(user,'video',M.VIDEO_MAX)  # 크기만 알리고 쓰지 않는다
        self.fails(429,self.files.create,4,'video',M.VIDEO_MAX)
        self.time+=900;self.fails(429,self.files.create,4,'video',M.VIDEO_MAX)
        self.time+=1;made=self.files.create(4,'video',M.VIDEO_MAX)
        self.assertEqual(self.on_disk(),[made['id']])

    def test_progressing_upload_survives_then_idles_out(self):
        fid=self.files.create(1,'video',len(MP4))['id']
        for at in range(0,500,100):
            self.time+=899;self.files.sweep();self.files.append(1,fid,at,MP4[at:at+100])
        self.time+=899
        self.assertEqual(self.files.append(1,fid,500,MP4[500:]),{'received':len(MP4),'ready':True})
        self.time+=7200;self.files.sweep();self.assertEqual(self.on_disk(),[fid])  # 완성 파일은 2시간
        self.time+=1;self.files.sweep();self.assertEqual(self.on_disk(),[])
        self.fails(404,self.files.take,1,[fid],'video')

    def test_started_upload_idles_out_from_last_chunk(self):
        fid=self.files.create(1,'video',len(MP4))['id'];self.time+=600
        self.files.append(1,fid,0,MP4[:100]);self.time+=900;self.files.sweep();self.assertEqual(self.on_disk(),[fid])
        self.files.append(1,fid,0,MP4[:100])  # 재전송은 새로 받은 조각이 아니다
        self.time+=1;self.files.sweep();self.assertEqual(self.on_disk(),[])
        self.fails(404,self.files.append,1,fid,100,MP4[100:]);self.assertEqual(self.on_disk(),[])

    def test_taken_file_survives_idle_rules(self):
        fid,_=self.put(MP4);self.files.take(1,[fid],'video')
        self.time+=7201;self.files.sweep();self.assertEqual(self.on_disk(),[fid])
        self.time+=79000;self.files.sweep();self.assertEqual(self.on_disk(),[fid])

    def test_unlock_restarts_idle_time(self):
        """오래 게시에 쓰다 돌려준 파일은 바로 다음 sweep 에 지워지지 않고, 돌려준 때부터 다시 센다."""
        fid,_=self.put(MP4);idle,_=self.put(MP4+b'x');self.files.take(1,[fid],'video')
        self.time+=7000;self.files.unlock([idle])  # 잠기지 않은 파일은 시각이 새로 적히지 않는다
        self.time+=201;self.files.unlock([fid]);self.files.sweep();self.assertEqual(self.on_disk(),[fid])
        self.time+=7200;self.files.sweep();self.assertEqual(self.on_disk(),[fid])
        self.time+=1;self.files.sweep();self.assertEqual(self.on_disk(),[])

    def during_write(self,action):
        """조각 파일을 연 직후(쓰기 전)에 action 을 끼워 넣는다."""
        def opening(path,mode='r',*args,**kwargs):
            f=open(path,mode,*args,**kwargs)
            if mode=='r+b':action()
            return f
        return patch.object(M,'open',opening,create=True)

    def test_sweep_during_accepted_chunk_keeps_file(self):
        """15분이 지나기 직전·직후에 받기 시작한 조각은 쓰는 동안이나 검사하는 동안의 sweep 에 지워지지 않는다."""
        fid=self.files.create(1,'video',len(MP4))['id']
        def later():
            self.time+=5;self.files.sweep()
        self.time+=899
        with self.during_write(later):self.assertEqual(self.files.append(1,fid,0,MP4[:100])['received'],100)
        real=self.files._finish
        def finish(*args):
            later();real(*args)
        self.time+=890
        with patch.object(self.files,'_finish',finish):self.assertTrue(self.files.append(1,fid,100,MP4[100:])['ready'])
        self.assertEqual((self.dir/fid).read_bytes(),MP4)

    def test_removed_during_write_is_not_reported_as_received(self):
        for jump in (lambda fid:self.files.delete([fid]),lambda fid:(setattr(self,'time',self.time+86401),self.files.sweep())):
            fid=self.files.create(1,'video',len(MP4))['id']
            with self.during_write(lambda:jump(fid)):self.fails(404,self.files.append,1,fid,0,MP4[:100])
            self.assertEqual(self.on_disk(),[])
            self.fails(404,self.files.append,1,fid,0,MP4[:100])

    def test_expired_address_stops_without_new_upload(self):
        fid,_=self.put(MP4);name=self.files.expose(fid);self.time+=86401
        self.assertIsNone(self.files.resolve(name));self.assertEqual(self.on_disk(),[])

    def race(self,fid,offset,pieces):
        """같은 자리의 조각을 동시에 보낸다. 완료 처리는 느리게 만들어 겹칠 틈을 넓히고, 실행 횟수를 센다."""
        gate=threading.Barrier(len(pieces));results=[None]*len(pieces);finished=[];real=self.files._finish
        def finish(*args):
            finished.append(1);time.sleep(0.05);real(*args)
        def send(i):
            gate.wait()
            try:results[i]=self.files.append(1,fid,offset,pieces[i])
            except Exception as e:results[i]=e
        threads=[threading.Thread(target=send,args=(i,)) for i in range(len(pieces))]
        with patch.object(self.files,'_finish',finish):
            for t in threads:t.start()
            for t in threads:t.join(30)
        return results,len(finished)

    def test_concurrent_duplicate_chunk(self):
        for kind,data in (('video',MP4),('image',encode(Image.new('RGB',(1080,1350),(9,99,9))))):
            fid=self.files.create(1,kind,len(data))['id'];half=len(data)//2
            self.files.append(1,fid,0,data[:half])
            results,finished=self.race(fid,half,[data[half:]]*8)
            self.assertEqual((results,finished),([{'received':len(data),'ready':True}]*8,1))
            [taken]=self.files.take(1,[fid],kind)
            self.assertEqual(taken['sha256'],hashlib.sha256(Path(taken['path']).read_bytes()).hexdigest())
            if kind=='video':self.assertEqual(Path(taken['path']).read_bytes(),data)

    def test_concurrent_different_chunks_one_wins(self):
        fid=self.files.create(1,'video',len(MP4))['id']
        pieces=[MP4[:12]+bytes([i])*(len(MP4)-12) for i in range(8)]
        results,finished=self.race(fid,0,pieces)
        winners=[i for i,r in enumerate(results) if isinstance(r,dict)]
        self.assertEqual((len(winners),finished),(1,1),results)
        self.assertEqual([r.status for r in results if not isinstance(r,dict)],[409]*7)
        self.assertEqual((self.dir/fid).read_bytes(),pieces[winners[0]])

    def test_delete_while_converting_leaves_nothing(self):
        data=encode(Image.new('RGB',(1080,1350)));fid=self.files.create(1,'image',len(data))['id']
        real=M._to_jpeg
        def convert(source,target):
            real(source,target);self.files.delete([fid])
        with patch.object(M,'_to_jpeg',convert):self.fails(404,self.files.append,1,fid,0,data)
        self.assertEqual(self.on_disk(),[])

    def test_clearing_stays_inside_own_directory(self):
        outside=self.root/'keep.txt';outside.write_text('keep')
        base=self.root/'again';own=base/'daesatu_sns';own.mkdir(parents=True)
        (base/('a'*32)).write_text('sibling');(own/'notes.txt').write_text('not ours')
        (own/('d'*32)).mkdir();(own/('d'*32)/('e'*32)).write_text('nested')
        (own/('b'*32)).write_text('left over');(own/('b'*32+'.out')).write_text('left over')
        (own/('c'*32)).symlink_to(outside)
        M.Files(root=base)
        self.assertEqual(sorted(p.name for p in own.iterdir()),['d'*32,'notes.txt'])
        self.assertEqual((outside.read_text(),(base/('a'*32)).read_text(),(own/('d'*32)/('e'*32)).read_text()),('keep','sibling','nested'))
        linked=self.root/'linked';linked.mkdir();victim=self.root/'victim';victim.mkdir();(victim/('a'*32)).write_text('keep')
        (linked/'daesatu_sns').symlink_to(victim)
        self.fails(503,M.Files,linked)
        self.assertTrue((victim/('a'*32)).exists())

    def test_default_root_is_system_temp(self):
        with patch.object(M.tempfile,'gettempdir',return_value=str(self.root/'system')):
            (self.root/'system').mkdir();M.Files()
        self.assertTrue((self.root/'system'/'daesatu_sns').is_dir())


class MediaHttpTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.srv=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);cls.srv.daemon_threads=True
        cls.port=cls.srv.server_port;cls.base='http://127.0.0.1:%d'%cls.port
        threading.Thread(target=cls.srv.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):cls.srv.shutdown();cls.srv.server_close()

    def setUp(self):
        super().setUp()
        old=server.STORE;self.addCleanup(lambda:(setattr(server,'STORE',old),setattr(server,'_SNS',None)))
        server.STORE=Store(self.root/'db.sqlite3');server._SNS=None
        for p in (patch.object(server,'PUBLIC_ORIGIN_FILE',self.root/'no-origin.json'),
                  patch.dict(os.environ,{'PUBLIC_ORIGIN':'','PUBLIC_WEB_ORIGINS':''}),
                  patch.object(M.tempfile,'gettempdir',return_value=str(self.root/'system'))):
            p.start();self.addCleanup(p.stop)
        (self.root/'system').mkdir()
        owner=server.STORE.provision_local_owner('김승희','Local-12345')
        with server.STORE.db() as db:db.execute("UPDATE users SET verified=1,status='approved' WHERE id=?",(owner['id'],))
        self.owner=server.STORE.user(owner['id'])
        self.manager=server.STORE.provision_manager('게시담당','Manager-test-2026!')
        self.app=sns_api_v06.App(server.STORE,env=app_env(),origin=server.public_origin,files=self.files);server._SNS=self.app

    def client(self,user,scope='normal'):
        raw,csrf=server.STORE.new_session(user['id'],scope=scope);return Client(self.base,raw,csrf)
    def poster(self):
        self.app.sns.set_poster(self.owner,self.manager['id'],True);return self.client(self.manager)
    def raw(self,path,method='GET',data=None,headers=None):
        try:
            with urlopen(Request(self.base+path,data=data,headers=headers or {},method=method),timeout=20) as res:return res.status,res.read(),res.headers
        except HTTPError as e:
            with e:return e.code,e.read(),e.headers
    def chunk_headers(self,who,**extra):
        h={'Origin':self.base,'Cookie':'daesatu_session='+who.cookie,'X-CSRF-Token':who.csrf,'Content-Type':'application/octet-stream'}
        h.update({k.replace('_','-'):v for k,v in extra.items()});return h
    def send(self,who,fid,offset,data,**extra):
        status,raw,_=self.raw('/api/sns/files/%s?offset=%s'%(fid,offset),'POST',data,self.chunk_headers(who,**extra))
        return status,json.loads(raw)
    def wire(self,path,headers,body=b'',close_write=False):
        """Content-Length 와 실제로 보내는 양이 다른 요청. 서버가 연결을 닫을 때까지 읽는다."""
        lines=['POST %s HTTP/1.1'%path,'Host: 127.0.0.1:%d'%self.port]+['%s: %s'%kv for kv in headers.items()]
        with socket.create_connection(('127.0.0.1',self.port),timeout=15) as s:
            s.sendall(('\r\n'.join(lines)+'\r\n\r\n').encode()+body)
            if close_write:s.shutdown(socket.SHUT_WR)
            got=b''
            while True:
                piece=s.recv(65536)
                if not piece:break
                got+=piece
        head,_,tail=got.partition(b'\r\n\r\n')
        return int(head.split()[1]),tail

    def test_upload_through_http(self):
        who=self.poster()
        status,made=who.json('/api/sns/files',{'kind':'video','size':len(MP4)});self.assertEqual(status,200,made)
        self.assertEqual(self.send(who,made['id'],0,MP4[:500]),(200,{'received':500,'ready':False}))
        status,d=self.send(who,made['id'],0,MP4[:100]);self.assertEqual(status,409);self.assertIn('500',d['error'])
        self.assertEqual(self.send(who,made['id'],500,MP4[500:]),(200,{'received':len(MP4),'ready':True}))
        self.assertEqual((self.dir/made['id']).read_bytes(),MP4)

    def test_create_requires_permission_and_is_rate_limited(self):
        body={'kind':'video','size':10}
        self.assertEqual(self.client(self.manager).call('/api/sns/files',body)[0],403)
        who=self.poster()
        self.assertEqual(Client(self.base,who.cookie,'wrong').call('/api/sns/files',body)[0],403)
        for _ in range(40):
            status,d=who.json('/api/sns/files',body)
            if status==200:self.files.delete([d['id']])
            self.assertEqual(status,200,d)
        self.assertEqual(who.call('/api/sns/files',body)[0],429)

    def test_chunk_rejections(self):
        who=self.poster();fid=who.json('/api/sns/files',{'kind':'video','size':len(MP4)})[1]['id']
        self.assertEqual(self.send(who,fid,0,MP4,X_CSRF_Token='wrong')[0],403)
        self.assertEqual(self.send(who,fid,0,MP4,Origin='https://attacker.example')[0],403)
        self.assertEqual(self.send(who,fid,0,MP4,Content_Type='application/json')[0],415)
        self.assertEqual(self.send(who,fid,0,b'x'*(M.CHUNK+1))[0],413)
        self.assertEqual(self.send(who,fid,0,b'')[0],400)
        for offset in ('','-1','abc','1.5','9'*30):self.assertEqual(self.send(who,fid,offset,MP4)[0],400,offset)
        self.assertEqual(self.raw('/api/sns/files/'+fid,'POST',MP4,self.chunk_headers(who))[0],400)  # offset 없음
        self.assertEqual(self.send(who,'..%2Fx',0,MP4)[0],404)
        self.assertEqual(self.send(who,'0'*32,0,MP4)[0],404)
        self.assertEqual((self.dir/fid).stat().st_size,0)
        self.app.sns.set_poster(self.owner,self.manager['id'],False)
        self.assertEqual(self.send(who,fid,0,MP4)[0],403)  # 올리는 사이 권한이 꺼짐
        self.assertEqual(self.send(Client(self.base),fid,0,MP4)[0],403)

    def test_large_rejected_body_still_gets_reply(self):
        who=self.client(self.manager)  # 권한 없음
        for extra in ({},{'X_CSRF_Token':'wrong'},{'Origin':'https://attacker.example'}):
            self.assertEqual(self.send(who,'0'*32,0,b'x'*M.CHUNK,**extra)[0],403,extra)

    def test_rejected_before_body_is_read(self):
        """본문을 하나도 보내지 않아도 거절 응답이 온다(본문을 먼저 읽는 서버라면 멈춘다)."""
        poster=self.poster();other=self.client(self.owner)  # 2단계 인증을 거치지 않은 최고관리자 세션
        base=lambda who,**extra:{**self.chunk_headers(who),'Content-Length':str(M.CHUNK),**extra}
        path='/api/sns/files/'+'0'*32+'?offset=0'
        with patch.object(server,'DRAIN_SECONDS',0.3):
            cases=[(403,base(poster,**{'X-CSRF-Token':'wrong'})),(403,base(poster,Origin='https://attacker.example')),
                   (401,base(other)),(413,base(poster,**{'Content-Length':str(M.CHUNK+1)})),
                   (413,base(poster,**{'Content-Length':'999999999999'})),
                   (400,base(poster,**{'Content-Length':'-1'})),(400,base(poster,**{'Content-Length':'abc'})),
                   (400,base(poster,**{'Content-Length':'0'}))]
            for status,headers in cases:self.assertEqual(self.wire(path,headers)[0],status,headers)
            self.app.sns.set_poster(self.owner,self.manager['id'],False)
            self.assertEqual(self.wire(path,base(poster))[0],403)

    def test_short_body_is_not_accepted(self):
        who=self.poster();fid=who.json('/api/sns/files',{'kind':'video','size':len(MP4)})[1]['id']
        headers={**self.chunk_headers(who),'Content-Length':str(len(MP4))};path='/api/sns/files/'+fid+'?offset=0'
        self.assertEqual(self.wire(path,headers,MP4[:50],close_write=True)[0],400)
        with patch.object(sns_api_v06,'BODY_IDLE',0.3):self.assertEqual(self.wire(path,headers,MP4[:50])[0],408)
        with patch.object(sns_api_v06,'BODY_TOTAL',0):self.assertEqual(self.wire(path,headers,MP4[:50])[0],408)
        self.assertEqual((self.dir/fid).stat().st_size,0)
        self.assertEqual(self.send(who,fid,0,MP4),(200,{'received':len(MP4),'ready':True}))

    def test_media_route(self):
        fid,_=self.put(MP4);name=self.files.expose(fid);url='/sns/media/'+name
        status,body,headers=self.raw(url)
        self.assertEqual((status,body),(200,MP4))
        self.assertEqual((headers['Content-Type'],headers['Content-Length'],headers['X-Content-Type-Options'],headers['Accept-Ranges']),('video/mp4',str(len(MP4)),'nosniff','bytes'))
        self.assertIsNone(headers['Set-Cookie'])
        size=len(MP4)
        for asked,start,end in (('bytes=0-3',0,3),('bytes=10-',10,size-1),('bytes=-5',size-5,size-1),('bytes=100-999999',100,size-1)):
            status,body,headers=self.raw(url,headers={'Range':asked})
            self.assertEqual((status,body,headers['Content-Range']),(206,MP4[start:end+1],'bytes %d-%d/%d'%(start,end,size)),asked)
        for asked in ('bytes=%d-'%size,'bytes=5-1','bytes=-0','bytes=-','items=0-1','bytes=0-1,3-4'):
            self.assertEqual(self.raw(url,headers={'Range':asked})[0],416,asked)
        status,body,headers=self.raw(url,'HEAD')
        self.assertEqual((status,body,headers['Content-Length'],headers['Content-Type']),(200,b'',str(size),'video/mp4'))
        status,body,headers=self.raw(url,'HEAD',headers={'Range':'bytes=0-3'})
        self.assertEqual((status,body,headers['Content-Length']),(206,b'','4'))
        for missing in ('/sns/media/'+'a'*43+'.mp4','/sns/media/','/sns/media/../x','/sns/media/'+fid,url+'/x',url.replace('.mp4','%2Emp4')):
            self.assertEqual(self.raw(missing)[0],404,missing)
            self.assertEqual(self.raw(missing,'HEAD')[:2],(404,b''),missing)
        self.files.delete([fid]);self.assertEqual(self.raw(url)[0],404)

    def test_media_is_streamed_in_pieces_and_jpeg_supports_range(self):
        data=b'\x00\x00\x00\x18ftyp'+os.urandom(500_000);fid,_=self.put(data);url='/sns/media/'+self.files.expose(fid)
        with patch.object(Path,'read_bytes',side_effect=AssertionError('whole file read')):
            self.assertEqual(self.raw(url)[1],data)
        picture,_=self.put(encode(Image.new('RGB',(1080,1350))),'image')
        status,body,headers=self.raw('/sns/media/'+self.files.expose(picture),headers={'Range':'bytes=0-3'})
        self.assertEqual((status,len(body),headers['Content-Type'],headers['Accept-Ranges']),(206,4,'image/jpeg','bytes'))
        self.assertTrue(headers['Content-Range'].startswith('bytes 0-3/'))

    def test_media_host_check(self):
        self.assertEqual(self.raw('/sns/media/x',headers={'Host':'evil.example'})[0],403)
        self.assertEqual(self.raw('/sns/media/x','HEAD',headers={'Host':'evil.example'})[:2],(403,b''))

    def test_files_directory_made_only_when_used(self):
        self.app=sns_api_v06.App(server.STORE,env=app_env(),origin=server.public_origin);server._SNS=self.app
        own=self.root/'system'/'daesatu_sns'
        who=self.client(self.owner,'owner_mfa')
        self.assertEqual(who.call('/api/sns/status')[0],200)
        self.assertEqual(self.raw('/sns/media/'+'a'*43+'.mp4')[0],404)
        self.assertFalse(own.exists())
        self.assertEqual(who.call('/api/sns/files',{'kind':'video','size':10})[0],200)
        self.assertTrue(own.is_dir());self.assertEqual(len(list(own.iterdir())),1)

    def test_other_routes_unchanged(self):
        who=self.poster()
        self.assertEqual(who.call('/api/workspace',{},{'Content-Type':'application/octet-stream'})[0],415)
        self.assertEqual(who.call('/api/sns/files',{},{'Content-Type':'application/octet-stream'})[0],415)
        self.assertEqual(self.raw('/api/status','HEAD')[0],501)
        self.assertEqual(self.raw('/index_v06.html','HEAD')[0],501)
        with patch.object(server,'sns_app',side_effect=RuntimeError('broken')):
            self.assertEqual(self.raw('/api/status')[0],200)
            self.assertEqual(who.call('/api/workspace',{})[0],200)
            self.assertEqual(self.send(who,'0'*32,0,MP4)[0],500)
            self.assertEqual(self.raw('/sns/media/x')[0],500)
            self.assertEqual(self.raw('/sns/media/x','HEAD')[:2],(500,b''))


if __name__=='__main__':unittest.main()
