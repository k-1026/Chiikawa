/* SNS 마케팅 AI: 유튜브 쇼츠와 인스타 릴스. 트렌드 영상 링크 → 캐릭터 → 영상 만들기(비용 확인) → 쇼츠 업로드 또는 릴스용 내려받기. 두 곳은 같은 세로 영상을 쓴다. 도우미(el, api 등)는 app_v06.js 의 것을 쓴다. */
const MKT_CHARACTERS=[['daekimi','대키미'],['oejimong','외지몽'],['both','둘 다']];
const MKT_RUNNING=['queued','in_progress'];
const MKT_POLL_MS=8000;
const MKT_STATE={ready:'보내기 전',submitting:'접수 확인 필요',queued:'순서를 기다리는 중',in_progress:'만드는 중',completed:'완성',failed:'실패',nsfw:'검수에서 거절',ip_detected:'저작권 제한',canceled:'취소됨'};
// 영상이 실패한 이유. code 는 영상 서비스의 상태(failed·nsfw·ip_detected·canceled), reason 은 서비스가 보낸 안내 글.
const VIDEO_FAIL={ip_detected:'저작권 제한으로 거부됐어요. 따라 할 영상에 다른 사람의 영상·음악·캐릭터가 들어 있으면 이렇게 될 수 있어요. 직접 찍은 영상이나 저작권 걱정이 없는 영상으로 다시 만들어 주세요.',
 nsfw:'영상 서비스 검수에서 거절됐어요. 다른 영상이나 사진으로 다시 만들어 주세요.',
 failed:'영상 서비스에서 만들지 못했어요. 잠시 뒤 다시 만들어 주세요.',canceled:'취소된 작업이에요.'};
function videoFailBox(code,reason,extra){return el('div',{class:'info-box warning'},el('strong',{},'실패 이유'),p(VIDEO_FAIL[code]||'영상을 만들지 못했어요. 힉스필드의 생성 내역에서 이유를 확인해 주세요.'),
 reason?el('p',{class:'hint'},'영상 서비스 안내: '+reason):null,extra?el('p',{class:'hint'},extra):null)}
const MKT_PAGES=['refs','insta','mktmine'];
const mktReelCaption=job=>job.festival_name+'\n\n#대구 #대구사투리 #대키미 #외지몽';
const mktName=id=>(MKT_CHARACTERS.find(x=>x[0]===id)||[id,id])[1];
const mktVideo=id=>'https://www.youtube.com/watch?v='+encodeURIComponent(id);
const mktJobs=()=>S.w?.marketing?.jobs||[];
let mktTimer=null,mktRefresh=null;
/* 붙여 넣은 링크와 고른 값은 다른 화면에 다녀와도 남긴다. 계정이 바뀌면 버린다. */
function mktState(){if(!S.mkt||S.mkt.user!==S.user.id)S.mkt={user:S.user.id,insta:'reels',link:'',character:'both',busy:'',error:'',runs:{}};return S.mkt}
/* 쇼츠와 릴스는 따로 돈다. 만드는 중·오류·보고 있는 작업을 곳마다 따로 둬서, 쇼츠를 만드는 동안 릴스(와 카드뉴스·포스터)를 만들 수 있다. */
const MKT_WHERE={shorts:{bg:'youtube',label:'유튜브 쇼츠 영상',page:'refs'},reels:{bg:'reels',label:'인스타 릴스 영상',page:'insta'}};
const mktWhere=job=>job?.where==='reels'?'reels':'shorts';
function mktRun(where){const m=mktState();m.runs||={};return m.runs[where]||={busy:'',error:'',since:0,free:null,focus:null}}
/* 진행률(%)의 기준. 이 화면에서 만들기를 누른 때(분석+만들기) 또는 보낸 때(만들기만). 아래 '만드는 중' 표시와 같은 숫자를 보인다. */
const MKT_SEND_EXPECT=70,MKT_MAKE_EXPECT=230;
function mktClock(job){const t=mktState().started?.[job.id];return t?{since:t,expect:MKT_SEND_EXPECT+MKT_MAKE_EXPECT}:{since:(job.sent_at||job.at||Date.now()/1000)*1000,expect:MKT_MAKE_EXPECT}}
function mktApply(marketing){if(S.w)S.w.marketing=marketing}

/* 만드는 중인 영상이 있으면 마케팅 화면에 있는 동안 상태를 물어본다.
   '뒤에서 만드는 중' 표시가 있으면 다른 화면에서도 물어봐서, 완성되면 완료 표시로 바꾼다. */
function mktPoll(ms=MKT_POLL_MS){clearTimeout(mktTimer);if(!mktJobs().some(j=>MKT_RUNNING.includes(j.state)))return;
 const user=S.user?.id;mktTimer=setTimeout(async()=>{const bgAny=typeof bgRunning==='function'&&Object.values(MKT_WHERE).some(w=>bgRunning(w.bg));if(!S.w||S.user?.id!==user||(!MKT_PAGES.includes(S.page)&&!bgAny))return;
  try{for(const job of mktJobs().filter(j=>MKT_RUNNING.includes(j.state))){   // 쇼츠·릴스가 함께 돌면 둘 다 확인한다
    const r=await api('/api/marketing/status',{id:job.id});if(!S.w||S.user?.id!==user)return;const before=job.state;mktApply(r.marketing);const after=mktJobs().find(j=>j.id===job.id)?.state;
    if(after!==before){const w=MKT_WHERE[mktWhere(job)],bg=typeof bgRunning==='function'&&bgRunning(w.bg);
     if(bg&&!MKT_RUNNING.includes(after))bgEnd(w.bg,after==='completed'?w.label+'이 완성됐어요.':w.label+'을 만들지 못했어요.',undefined,after==='completed');else if(after==='completed')feedback('마스코트 영상이 완성됐어요.');
     if(typeof bgPaint==='function')bgPaint();mktRefresh?.()}}
   mktPoll()}catch(e){mktPoll(20000)}},ms)}

/* 완성한 영상을 올리기 화면의 게시 카드(쇼츠 'ytvideo', 릴스 'reel')에 넣는다. 보내지는 않는다.
   영상을 바로 가져오지 못하면(브라우저·서버 보안 설정, 만료된 주소 등) 카드에 내려받아 고르는 방법을 보여 준다. */
const MKT_FETCH_MS=60000;
async function mktFetchVideo(url,name){const stop=new AbortController(),timer=setTimeout(()=>stop.abort(),MKT_FETCH_MS);
 try{const r=await fetch(url,{referrerPolicy:'no-referrer',signal:stop.signal});if(!r.ok)return null;const blob=await r.blob();
  return blob.size&&(!blob.type||/^video\/|^application\/octet-stream/.test(blob.type))?new File([blob],name,{type:'video/mp4'}):null}
 catch(e){return null}finally{clearTimeout(timer)}}
async function mktToUpload(job,target='ytvideo'){const m=mktState();if(m.busy){feedback('다른 작업이 끝난 뒤에 눌러 주세요.',true);return}
 upSync();const mine=UP;let why=upHold(target);if(why){feedback(why,true);return}
 /* 기다리는 사이에 계정이 바뀌면(로그아웃 없이 다른 사람이 로그인한 것 포함) 아무것도 하지 않는다 */
 const gone=()=>!S.w||UP!==mine||S.mkt!==m||S.user?.id!==m.user;
 const before=upSnapshot(target);  /* 누를 때의 카드. 그 뒤에 손으로 바꾼 것은 덮지 않는다 */
 m.busy='upload';let file=null,blocked=false;
 try{if(target==='ytvideo')blocked=await upYoutubeBlocked();
  if(!blocked&&!gone()){feedback('영상을 가져오는 중이에요…');file=await mktFetchVideo(job.video_url,target==='reel'?'daesatu-reels.mp4':'daesatu-shorts.mp4')}}
 finally{m.busy=''}
 if(gone())return;
 if(blocked){upOpenHand();feedback('지금은 이 화면에서 유튜브에 게시할 수 없어요. 올리기 화면의 안내대로 영상을 내려받아 직접 올려 주세요.',true);return}
 why=upHold(target);if(why){feedback(why,true);return}  /* 가져오는 사이에 카드를 쓰기 시작했을 수 있다 */
 if(upSnapshot(target)!==before){upKeep(target,job.video_url);feedback('영상을 가져오는 사이에 바꾼 내용이 있어 그대로 뒀어요. 완성 영상은 올리기 화면의 [영상 내려받기]로 저장한 뒤 파일 칸에서 골라 주세요.',true);return}
 const text=mktReelCaption(job);
 const fields=target==='reel'?{caption:text}:{title:Array.from(job.festival_name.replace(/[<>]/g,'')).slice(0,100).join(''),desc:text.replace(/[<>]/g,''),descFilled:true};
 upFill(target,file?[file]:[],fields,file?'':job.video_url);
 feedback(file?'영상을 게시 카드에 넣었어요. 내용을 확인한 뒤 올리기 단추를 눌러 주세요.':'영상을 바로 가져오지 못했어요. 내려받은 뒤 올리기 화면에서 파일을 골라 주세요.',!file);return !!file}

/* 쇼츠와 릴스는 둘 다 세로 9:16 영상이라, 어디서 만들었든 완성 영상을 유튜브 쇼츠·인스타 릴스 중 골라(또는 둘 다) 올리기 카드에 넣는다.
   put(target) 은 그 카드에 넣고 성공하면 true. first 는 앞에 둘 곳(만든 화면의 플랫폼). */
const VID_PLACES={ytvideo:'유튜브 쇼츠로 올리기',reel:'인스타 릴스로 올리기'};
/* 내 결과물: 영상 바로 밑의 유튜브·인스타그램 단추. 누르면 그 SNS 의 게시 카드에 영상을 넣고 올리기 화면(그 SNS 탭)으로 간다.
   실제 게시는 올리기 화면에서 내용을 확인한 뒤 누른다. */
function vidSns(put,busy=false){const logo=k=>typeof upLogo==='function'?upLogo(k):null;
 return el('div',{class:'row vid-sns',role:'group','aria-label':'이 영상을 올릴 SNS'},
  button([logo('youtube'),'YouTube Shorts에 올리기'],()=>put('ytvideo'),'button vid-sns-btn',{disabled:busy}),
  button([logo('instagram'),'Instagram Reels에 올리기'],()=>put('reel'),'button vid-sns-btn',{disabled:busy}))}
function vidPick(put,first='ytvideo',busy=false,label=''){const order=first==='reel'?['reel','ytvideo']:['ytvideo','reel'];
 return [p('어디에 올릴까요? 쇼츠와 릴스는 둘 다 세로 영상이라 같은 영상을 그대로 올릴 수 있어요.','hint vid-pick-hint'),
  el('div',{class:'row vid-pick',role:'group','aria-label':'올릴 곳 고르기'},...order.map((t,i)=>button(label||VID_PLACES[t],()=>put(t),'button'+(i?' secondary':''),{disabled:busy})),button(label||'둘 다 올리기',()=>vidBoth(put),'button secondary',{disabled:busy}))]}
async function vidBoth(put){const yt=await put('ytvideo'),reel=await put('reel');   // 하나씩 차례로 넣는다(가져오는 중에 겹치지 않게)
 if(yt&&reel)feedback('유튜브 쇼츠와 인스타 릴스 게시 카드에 모두 넣었어요. 올리기 화면에서 각각 확인한 뒤 올리기 단추를 눌러 주세요.');
 else if(yt||reel)feedback((yt?'유튜브 쇼츠':'인스타 릴스')+' 카드에는 넣었지만 '+(yt?'인스타 릴스':'유튜브 쇼츠')+' 카드에는 넣지 못했어요. '+(yt?'인스타 릴스로':'유튜브 쇼츠로')+' 올리기를 다시 눌러 주세요.',true)}

/* 생성 모델·화질 고르기(힉스필드 API). 만들기 전에 입력칸 아래에서 고르고, 누르면 분석부터 생성까지 한 번에 간다. 비용 숫자는 보여 주지 않는다. */
const MKT_MODELS=[['seedance_2_5','Seedance 2.5','품질이 더 좋아요'],['seedance_2_0','Seedance 2.0','더 빠르고 가벼워요']],MKT_RATES=['480p','720p','1080p'];
function mktPick(job){const m=mktState();return job?(m.choice?.[job.id]||[job.model||m.model||'seedance_2_5',job.resolution||m.resolution||'720p']):[m.model||'seedance_2_5',m.resolution||'720p']}
function mktPicker(job,done){const m=mktState();const [cm,cr]=mktPick(job);const busy=!!m.busy;const name=job?'mkt-pick-'+job.id:'mkt-pick-new';
 return el('fieldset',{class:'mo-models'},el('legend',{},'생성 모델·화질'),
  ...MKT_MODELS.map(([v,title,desc])=>el('div',{class:'mo-model'},el('div',{class:'mo-model-name'},el('strong',{},title),el('small',{},desc)),
   el('div',{class:'mo-rates'},...MKT_RATES.map(r=>el('label',{class:'mo-rate'},
    el('input',{type:'radio',name,value:v+'|'+r,checked:cm===v&&cr===r,disabled:busy,
     onchange:e=>{if(!e.target.checked)return;const pick=e.target.value.split('|');if(job)m.choice={...(m.choice||{}),[job.id]:pick};else[m.model,m.resolution]=pick;done?.()}}),
    el('span',{},r)))))))}
async function mktConfirm(job,done){const m=mktState();if(m.busy)return;const run=mktRun(mktWhere(job));m.busy='confirm';run.error='';done();
 const [model,resolution]=mktPick(job);
 try{const r=await api('/api/marketing/confirm',job.state==='ready'?{id:job.id,model,resolution}:{id:job.id},100000);mktApply(r.marketing)}
 catch(e){run.error=e.message;try{const w=await api('/api/workspace');mktApply(w.marketing)}catch(x){}}
 finally{m.busy=''}
 if(S.mkt===m&&S.w){mktRefresh?.();mktPoll()}}
async function mktDelete(job,done){const warn={submitting:'접수됐는지 확인하지 못한 작업이에요. 영상이 만들어지고 비용이 나갔을 수 있으니 Higgsfield 요청 내역을 먼저 확인해 주세요. 그래도 지울까요?',completed:'완성한 영상 기록을 지울까요? 내려받지 않았다면 다시 볼 수 없어요.'}[job.state];if(warn&&!confirm(warn))return;
 try{const r=await api('/api/marketing/delete',{id:job.id});mktApply(r.marketing);for(const run of Object.values(S.mkt?.runs||{})){if(run.focus===job.id)run.focus=null;run.error=''}done()}catch(e){feedback(e.message,true)}}

function mktJob(job,done,where='all'){const shorts=where!=='reels',reels=where!=='shorts';const m=mktState();const busy=m.busy==='confirm';const remove=(text='지우기')=>button(text,()=>mktDelete(job,done),'button subtle small',{disabled:busy});
 const card=el('section',{class:'card mkt-job'},el('span',{class:'pill'+(job.state==='completed'?' success':'')},MKT_STATE[job.state]||job.state),el('h2',{},job.festival_name+' · '+mktName(job.character)),el('p',{class:'hint'},job.seconds+'초 · 세로 영상 · 소리 없음 · '+new Date(job.at*1000).toLocaleDateString('ko-KR')+' · ',outsideLink('참고 영상 열기',mktVideo(job.video_id))));
 if(job.state==='ready'){card.append(p('분석은 끝났는데 영상 서비스에 보내지 못했어요. 다시 분석하지 않고 바로 다시 보낼 수 있어요.','hint'),mktPicker(job,done),job.may_differ?el('div',{class:'info-box warning'},'빠르거나 복잡한 동작이 있어 원본과 많이 다를 수 있어요.'):'',el('div',{class:'row'},button(busy?'보내는 중…':'영상 만들기',()=>mktConfirm(job,done),'button',{disabled:busy}),remove('취소')))}
 else if(job.state==='submitting'){card.append(el('div',{class:'info-box warning'},'접수됐는지 확인하지 못했어요. ‘다시 확인’은 같은 요청을 다시 보내서 두 번 결제되지 않게 확인해요.'),el('div',{class:'row'},button(busy?'확인하는 중…':'다시 확인',()=>mktConfirm(job,done),'button',{disabled:busy}),remove()))}
 else if(MKT_RUNNING.includes(job.state)){const c=mktClock(job);card.append(waitBox('영상을 만들고 있어요. 다른 화면에 다녀와도 이어서 보여요.',c.since,{expect:c.expect}))}
 else if(job.state==='completed'){card.append(el('video',{class:'up-preview',src:job.video_url,controls:true,playsinline:true,preload:'metadata',referrerpolicy:'no-referrer'}),...(where==='all'?[vidSns(t=>mktToUpload(job,t))]:[]),el('div',{class:'info-box warning'},'올리기 전에 캐릭터 생김새(더듬이 2개, 귀·몸 색)와 내용을 직접 확인해 주세요. 안무·연출을 써도 되는지도 확인해 주세요.'),p((job.expires_at?'영상 주소는 '+new Date(job.expires_at).toLocaleDateString('ko-KR')+'에 만료돼요. ':'영상 주소는 며칠 뒤 만료돼요. ')+'그 전에 내려받아 두세요.','hint'),...(reels?[p('릴스는 올리기 화면에서 연결된 인스타그램 계정에 게시할 수 있어요. 계정 연결 전이면 영상을 내려받아 인스타그램에서 릴스로 올리고, AI 로 만든 영상이라는 표시를 켜 주세요.','hint')]:[]),...(where==='all'?[]:vidPick(t=>mktToUpload(job,t),shorts?'ytvideo':'reel')),el('div',{class:'row'},el('a',{class:'button secondary',href:job.video_url,target:'_blank',rel:'noopener noreferrer',download:'daesatu-shorts.mp4'},'영상 내려받기'),reels?button('릴스 게시 글 복사',()=>carCopy(mktReelCaption(job))):null,remove()))}
 else{card.append(videoFailBox(job.state,job.reason,job.state==='nsfw'||job.state==='failed'?'안내상 이 경우는 비용이 들지 않아요.':''),el('div',{class:'row'},remove()))}
 return card}

/* 드리미나에서 직접 만들기: 사이트는 지시문과 캐릭터 자료를 준비하고, 영상은 담당자가 드리미나에서 만든다. 사이트가 드리미나에 접속하지 않는다. */
const MKT_DREAMINA='https://dreamina.capcut.com';
function mktFreeCard(made,where){const order=made.images.map(i=>i.name).join(' → ');
 return el('section',{class:'card mkt-job mkt-free'},el('h2',{},'드리미나에서 직접 만들기'),
  made.may_differ?el('div',{class:'info-box warning'},'빠르거나 복잡한 동작이 있어 원본과 많이 다를 수 있어요.'):null,
  el('h3',{},'① 마스코트 이미지 내려받기'),el('div',{class:'row'},...made.images.map(i=>el('a',{class:'button secondary',href:i.url,download:i.url.split('/').pop()},i.name+' 이미지 내려받기'))),
  el('h3',{},'② 지시문 복사'),el('textarea',{readonly:true,rows:8,'aria-label':'영상 지시문'},made.prompt),el('div',{class:'row'},button('지시문 복사',()=>carCopy(made.prompt),'button')),
  p(made.prompt.length+'자예요. 드리미나 입력칸에 끝까지 들어갔는지 확인해 주세요.','hint'),
  el('h3',{},'③ 드리미나에서 만들기'),el('ul',{},el('li',{},'영상 생성에서 Seedance 모델과 참고 이미지 방식을 골라요.'),el('li',{},'참고 이미지는 '+order+' 순서로 올려요.'),el('li',{},'화면 비율 9:16, 길이는 '+made.seconds+'초에 가깝게 맞춰요.')),
  el('div',{class:'row'},el('a',{class:'button',href:MKT_DREAMINA,target:'_blank',rel:'noopener noreferrer'},'드리미나 열기 (새 창)')),
  el('div',{class:'info-box warning'},'무료 크레딧 양과 고를 수 있는 모델은 드리미나에서 확인해 주세요. 무료로 만든 영상은 워터마크가 붙거나 상업적 이용이 제한될 수 있어요. 홍보에 올리기 전에 이용약관을 확인해 주세요.'),
  el('h3',{},'④ 확인하고 올리기'),p('캐릭터 생김새(더듬이 2개, 귀·몸 색)와 내용을 확인한 뒤 영상을 내려받아 주세요.','hint'),
  where==='reels'?p('인스타그램에서 릴스로 올리고, AI 로 만든 영상이라는 표시를 켜 주세요.','hint'):el('div',{class:'row'},button('올리기 화면에서 파일 고르기',()=>route('upload'),'button secondary')),
  p('이 준비 내용은 새로고침하면 사라져요.','hint'))}

function marketingStudio(){const studio=videoStudio('shorts');const [head,...rest]=[...studio.children];return el('div',{},head,typeof bgSide==='function'?bgSide(['youtube']):null,...rest)}
/* 옆 작업 안내에 보일 영상 서비스 상태(순서 기다림·만드는 중). 분석 중이면 빈 글. */
function mktBgDetail(where){const job=mktJobs().find(j=>mktWhere(j)===where&&['submitting',...MKT_RUNNING].includes(j.state));return job?MKT_STATE[job.state]:''}
/* 인스타그램은 릴스 / 카드뉴스(캐러셀) / 포스터 가운데 골라서 만든다. 1단계에서 이미 골랐으므로, 바꾸는 단추는 제목 바로 아래에 작게 둔다. */
function instagramStudio(){const m=mktState();const kinds=[['reels','릴스 영상'],['carousel','카드뉴스'],['poster','포스터']];
 const chooser=el('div',{class:'row ig-switch'},el('small',{class:'muted'},'다른 것 만들기'),el('div',{class:'ig-kinds',role:'group','aria-label':'인스타그램 게시물 종류'},...kinds.map(([id,text])=>button(text,()=>{if(m.insta!==id){m.insta=id;render()}},'button small'+(m.insta===id?'':' secondary'),{'aria-pressed':String(m.insta===id)}))));
 const studio=m.insta==='carousel'?carouselStudio():m.insta==='poster'?posterStudio():videoStudio('reels');const [head,...rest]=[...studio.children];
 const skip={reels:['reels'],carousel:['instagram'],poster:['poster']}[m.insta]||[];
 return el('div',{},head,chooser,typeof bgSide==='function'?bgSide(skip):null,...rest)}
function videoStudio(where){const m=mktState(),r=mktRun(where),W=MKT_WHERE[where];const connected=!!S.status?.features?.video;const status=el('div',{role:'status'});const current=el('div',{});
 const input=el('input',{id:'f-mkt-link',type:'url',inputmode:'url',maxlength:500,value:m.link,placeholder:'https://youtube.com/shorts/…',autocomplete:'off',oninput:e=>{m.link=e.target.value}});
 const chips=el('div',{class:'choice-chips',role:'group','aria-label':'등장 캐릭터'});const paintChips=()=>chips.replaceChildren(...MKT_CHARACTERS.map(([id,text])=>button(text,()=>{m.character=id;paintChips()},'choice-chip',{'aria-pressed':String(m.character===id)})));paintChips();
 const picker=mktPicker(null);const free=button('무료로 만들기 (드리미나에서 직접)',runFree,'button');const make=button(connected?'자동으로 만들기 (유료)':'자동으로 만들기 (유료 · 준비 중)',run,'button secondary');
 function paintStatus(){const waiting=r.busy==='prepare'||r.busy==='free';free.disabled=waiting;make.disabled=!connected||waiting;picker.disabled=waiting;status.replaceChildren(...(waiting?[waitBox(r.busy==='free'?'영상을 보고 동작을 분석하고 있어요.':'영상을 분석하고 바로 만들기를 보내고 있어요. 한 번만 기다리면 돼요.',r.since||Date.now(),{expect:r.busy==='free'?90:120})]:r.error?[el('div',{class:'form-error',role:'alert'},r.error)]:[]))}
 function paintCurrent(){const mine=mktJobs().filter(j=>mktWhere(j)===where);const job=mine.find(j=>j.id===r.focus)||mine.find(j=>j.state!=='completed'&&['submitting',...MKT_RUNNING].includes(j.state));current.replaceChildren(...(r.free?[mktFreeCard(r.free,where)]:[]),...(job?[mktJob(job,refresh,where)]:[]))}
 async function runFree(){if(r.busy)return;r.error='';if(!m.link.trim()){r.error='YouTube 영상 링크를 붙여 넣어 주세요.';paintStatus();return}r.busy='free';r.since=Date.now();r.free=null;refresh();let made=false;const bgOn=typeof bgStart==='function',bgPage=S.page;if(bgOn)bgStart(W.bg,W.label+' 분석',bgPage,'중',{expect:90});
  try{const res=await api('/api/marketing/free',{link:m.link,character:m.character},150000);if(S.mkt!==m||!S.w)return;r.free=res;made=true}
  catch(e){r.error=e.message}
  finally{r.busy='';if(bgOn)bgEnd(W.bg,made?'':W.label+'을 분석하지 못했어요.',bgPage,made)}   // 끝난 알림은 아래에서 한 번만
  if(S.mkt!==m||!S.w)return;
  if(current.isConnected){refresh();if(made)current.scrollIntoView({block:'start'})}
  else{if(made)feedback('분석이 끝났어요. 영상 만들던 화면에서 이어서 해 주세요.');if(MKT_PAGES.includes(S.page))render()}}
 function refresh(){paintStatus();paintCurrent()}
 async function run(){if(r.busy)return;r.error='';if(!m.link.trim()){r.error='YouTube 영상 링크를 붙여 넣어 주세요.';paintStatus();return}r.busy='prepare';r.since=Date.now();paintStatus();let made=false;const bgOn=typeof bgStart==='function',bgPage=S.page;if(bgOn)bgStart(W.bg,W.label,bgPage,'만드는 중',{expect:MKT_SEND_EXPECT+MKT_MAKE_EXPECT,since:r.since,detail:()=>mktBgDetail(where)});
  const [model,resolution]=mktPick();
  try{const res=await api('/api/marketing/make',{link:m.link,character:m.character,model,resolution,where},250000);if(S.mkt!==m||!S.w)return;mktApply(res.marketing);(m.started||={})[res.id]=r.since;r.focus=res.id;r.free=null;made=true}
  catch(e){r.error=e.message}
  finally{r.busy='';if(bgOn&&!made)bgEnd(W.bg,W.label+'을 만들지 못했어요. 영상 화면에서 확인해 주세요.',bgPage,false)}   // 보냈으면 영상이 완성될 때까지 '만드는 중'으로 둔다(mktPoll 이 완료로 바꾼다)
  if(made)mktPoll();
  if(S.mkt!==m||!S.w)return;
  if(r.error&&!made){try{const w=await api('/api/workspace');if(S.mkt===m&&S.w){mktApply(w.marketing);const left=mktJobs().find(j=>j.state==='ready'&&mktWhere(j)===where);if(left)r.focus=left.id}}catch(x){}}   // 분석 뒤 보내기만 실패했으면 그 작업을 보여 준다
  if(current.isConnected){refresh();if(made)current.scrollIntoView({block:'start'})}
  else{if(made)feedback('영상 만들기를 보냈어요. 몇 분 뒤 마케팅 화면에서 확인해 주세요.');if(MKT_PAGES.includes(S.page))render()}
  mktPoll()}
 mktRefresh=refresh;   // 마지막으로 연 영상 화면만 다시 그린다(다른 곳의 작업은 위 '옆에서 만들고 있는 작업'에서 보인다)
 const ownerNote=!connected&&S.user?.role==='owner'?el('div',{class:'info-box warning'},'최고관리자만 보는 안내: 자동으로 만들기(힉스필드)는 아직 연결 전이에요. 서버에 Higgsfield 키를 넣으면 켜져요. 무료로 만들기는 지금 쓸 수 있어요.'):null;
 const guide=el('details',{class:'info-box mkt-guide'},el('summary',{},'두 방법은 어떻게 다른가요?'),
  p('무료로 만들기: AI가 영상의 흐름과 동작을 분석해 지시문과 마스코트 그림을 준비해 줘요. 영상은 드리미나 사이트에서 직접 만들고, 이 사이트에서는 결제되지 않아요.','hint'),
  p('자동으로 만들기(유료): 아래에서 고른 모델로, 분석이 끝나면 바로 영상 서비스(힉스필드)에 만들기를 보내요. 한 번 누르면 비용이 들어요.','hint'),
  p('두 방법 모두 영상 주소를 분석하려고 AI(Google Gemini)에 보내요. 앞 15초의 흐름과 동작만 참고하고, 원본 영상·음원은 가져오지 않아요.','hint'));
 const form=el('section',{class:'card'},ownerNote,
  el('div',{class:'field'},el('label',{for:'f-mkt-link'},'2. 영상 링크 (위에서 고르면 자동으로 들어가요)'),input),el('div',{class:'field'},el('label',{},'3. 캐릭터'),chips),connected?el('div',{class:'field'},picker):null,el('div',{class:'row'},free,make),status,guide);
 refresh();mktPoll();
 return el('div',{},where==='reels'?heading('릴스 영상 만들기','트렌드 영상을 찾아 고르면, 그 흐름과 동작으로 대키미·외지몽 릴스를 만들어요.'):heading('쇼츠 영상 만들기','트렌드 영상을 찾아 고르면, 그 흐름과 동작으로 대키미·외지몽 쇼츠를 만들어요.'),referenceSearch(v=>{m.link=v.url;input.value=v.url;r.error='';paintStatus();form.scrollIntoView({block:'start'});feedback('링크를 넣었어요.')}),form,current)}

/* 포스터: 홍보 포스터 한 장. 이미지 에이전트(king 브랜치)의 포스터 디자인 스튜디오가 만든다(/api/marketing/poster-agent).
   인스타그램 화면 안의 세 번째 종류(릴스 / 카드뉴스 / 포스터)다. 적은 내용과 결과는 mktState().poster 에 남아 다른 화면에 다녀와도 그대로다.
   뒤에서 만드는 작업이라 유튜브 영상·카드뉴스와 동시에 돌 수 있고, 다른 화면에 가 있으면 아래 '뒤에서 만드는 중' 표시로 알린다. */
const POSTER_FIELDS=[['topic','1. 알리고 싶은 내용','예: 사투리 퀴즈 무대, 대키미 포토존',100],['name','2. 행사 이름 (있으면)','예: 대사투 페스티벌 2027',100],['date','3. 날짜·시간 (있으면)','예: 10월 3일(토) 오후 2시',100],['place','4. 장소 (있으면)','예: 동성로 야외무대',200],['extra','5. 더 알릴 내용 (있으면)','예: 무료 입장, 선착순 기념품',300]];
function posterState(){const m=mktState();if(!m.poster||typeof m.poster!=='object')m.poster={};const ps=m.poster;for(const [k] of POSTER_FIELDS)if(typeof ps[k]!=='string')ps[k]='';return ps}
function posterStudio(){const ps=posterState();const status=el('div',{role:'status'}),result=el('div',{});
 const local=typeof carAgentLocal==='function'&&carAgentLocal();
 const fields=POSTER_FIELDS.map(([k,label,ph,max])=>el('div',{class:'field'},el('label',{for:'f-poster-'+k},label),el(k==='extra'?'textarea':'input',{id:'f-poster-'+k,...(k==='extra'?{}:{type:'text',value:ps[k]}),maxlength:max,placeholder:ph,autocomplete:'off',oninput:e=>{ps[k]=e.target.value}},k==='extra'?ps[k]:null)));
 const make=button('포스터 만들기',run,'button');
 function paintStatus(){make.disabled=!!ps.busy;const pr=ps.progress;
  status.replaceChildren(...(ps.busy?[p('포스터를 만드는 중이에요'+(pr?.total?' ('+pr.done+'/'+pr.total+' 단계)':'')+'. 다른 화면에 다녀와도 뒤에서 계속 만들어요.','hint')]:ps.error?[el('p',{class:'error'},ps.error)]:[]))}
 function paintResult(){const r=ps.result;if(!r){result.replaceChildren(el('section',{class:'card empty-state poster-result'},el('h2',{},'만든 포스터'),p('만든 포스터가 여기에 보여요.')));return}
  const src='data:image/png;base64,'+r.data;
  result.replaceChildren(el('section',{class:'card poster-result'},el('h2',{},'만든 포스터'),el('img',{src,alt:'만든 홍보 포스터',style:'max-width:100%;max-height:640px;display:block;margin:0 auto'}),
   el('div',{class:'row'},el('a',{class:'button small',href:src,download:r.name||'daesatu-poster.png'},'내려받기')),p('내려받은 그림을 [올리기] 단계에서 인스타그램에 올릴 수 있어요.','hint')))}
 const paint=()=>{paintStatus();paintResult()};
 async function run(){if(ps.busy)return;ps.error='';if(!(ps.topic.trim()||ps.name.trim())){ps.error='알리고 싶은 내용이나 행사 이름을 적어 주세요.';paintStatus();return}
  if(ps.result&&typeof confirm==='function'&&!confirm('지금 포스터를 버리고 새로 만들까요?'))return;
  const sent={};for(const [k] of POSTER_FIELDS)sent[k]=ps[k];ps.busy=true;ps.progress=null;paintStatus();
  if(typeof bgStart==='function')bgStart('poster','포스터','insta','만드는 중',{since:Date.now(),progress:()=>ps.progress});
  try{const r=await api('/api/marketing/poster-agent',sent,100000,{onProgress:pr=>{ps.progress=pr;if(status.isConnected!==false)paintStatus()}});
   if(!r?.poster?.data)throw new Error('포스터 그림을 받지 못했어요. 다시 눌러 주세요.');ps.result=r.poster}
  catch(e){ps.error=e.message}finally{ps.busy=false;ps.progress=null;if(typeof bgEnd==='function')bgEnd('poster',ps.error?'포스터를 만들지 못했어요: '+ps.error:'포스터가 다 됐어요. 인스타그램 화면에서 확인해 주세요.','insta',!ps.error)}
  if(status.isConnected!==false)paint()}
 paint();
 const form=el('section',{class:'card'},...fields,el('div',{class:'row'},make),
  p(local?'Claude 가 구성과 문구를, GPT(내 ChatGPT 구독)가 배경 그림을 그려 대사투 양식의 포스터 한 장을 만들어요. 몇 분 걸려요.':'이미지 에이전트가 대사투 색·글꼴·마스코트로 포스터 한 장을 만들어요. 추가 비용이 들지 않게 AI 그림 대신 코드로 그린 배경을 써요. 몇 분 걸려요.','hint'),
  p('적은 사실만 쓰고, 없는 날짜·요금은 지어내지 않아요.','hint'),status);
 return el('div',{},heading('포스터 만들기','축제 홍보 포스터 한 장을 대키미·외지몽 마스코트로 만들어요.'),form,result)}

/* 내 컴퓨터(시뮬레이션)에서 만든 마스코트 챌린지 영상 한 장. 만들기·지우기는 챌린지 화면에서 한다. */
const MOTION_STATE={ready:'만들기 전',submitting:'보내는 중',running:'만드는 중',completed:'완성',failed:'만들지 못함',unknown:'접수 확인 필요'};
function mktMotionCard(j){const done=j.state==='completed'&&j.video_url,day=j.at?new Date(j.at*1000).toLocaleDateString('ko-KR',{month:'long',day:'numeric'}):'';
 return el('section',{class:'card'},el('h2',{},'마스코트 챌린지 영상'),p([MOTION_STATE[j.state]||j.state,day,'내 컴퓨터에서 만든 영상'].filter(Boolean).join(' · '),'hint'),
  ...(done?[el('video',{src:j.video_url,controls:'',playsinline:'',preload:'metadata',style:'max-width:100%;max-height:420px'}),...(typeof moToUpload==='function'?[vidSns(t=>moToUpload(j,t))]:[]),el('div',{class:'row'},el('a',{class:'button secondary small',href:j.video_url,target:'_blank',rel:'noopener',download:''},'내려받기'))]:[]))}
function marketingResults(){const box=el('div',{},heading('내 결과물','SNS 마케팅 AI 로 만든 영상이에요. 쇼츠와 릴스에 같은 영상을 쓸 수 있어요. 캐러셀은 저장되지 않아요.'));const list=el('div',{});let motion=[];
 const motionPart=()=>motion.length?[el('h2',{},'마스코트 챌린지 영상 (내 컴퓨터)'),...motion.slice().sort((a,b)=>(b.at||0)-(a.at||0)).map(mktMotionCard),el('div',{class:'row'},button('챌린지 영상 화면으로',()=>route('motion')))]:[];
 const paint=()=>list.replaceChildren(...(mktJobs().length||motion.length?[...mktJobs().map(j=>mktJob(j,paint)),...motionPart()]:[el('section',{class:'card empty-state'},el('h2',{},'아직 만든 영상이 없어요'),p('트렌드 영상 링크를 붙여 넣어 만들어 보세요.'),button('유튜브 쇼츠 만들기',()=>mktChoose('refs'),'button'),button('인스타그램 만들기',()=>mktChoose('insta')))]));
 if(mktMotionOn())api('/api/motion/list',{}).then(d=>{motion=d.jobs||[];if(list.isConnected!==false)paint()}).catch(()=>{});
 mktRefresh=()=>{paint();const e=mktState().error;if(e)feedback(e,true)};paint();mktPoll();box.append(list,snsPostedCard());return box}

/* SNS 마케팅 AI 의 단계. 축제 기획 AI 처럼 번호로 보여 주고, 차례대로 열린다.
   1 만들 것 고르기 → (고르면) 2 만들기 → (영상·카드뉴스를 만들었거나 게시 카드에 넣었으면) 3 올리기. */
function mktFlowStep(){
 const made=mktJobs().some(j=>j.state==='completed')||!!S.car?.files?.length||(typeof UP!=='undefined'&&!!UP?.cards&&Object.values(UP.cards).some(c=>c.items?.length));
 if(made)return 3;return mktState().picked||mktJobs().length?2:1}
/* 만들 것을 고르고 그 만들기 화면으로 간다. */
function mktChoose(page,upTab){mktState().picked=true;if(upTab&&typeof UP!=='undefined'&&UP)UP.tab=upTab;route(page)}
const mktMotionOn=()=>!!(S.status?.features?.local_motion&&S.user?.role==='owner');   // 내 컴퓨터 시뮬레이션(최고관리자)에서만
/* 고른 SNS 에 맞춰 2단계(만드는 화면)와 3단계 설명을 바꾼다. 고르기 전이거나, 다른 SNS 의 만드는 화면(page)에 있으면 모두 보인다.
   그래서 그 화면도 늘 2단계로 잠긴다. */
function mktSteps(page=S.page){const sns=typeof S.mkt?.sns==='string'&&typeof MKT_SNS!=='undefined'&&MKT_SNS[S.mkt.sns]?S.mkt.sns:null,name=sns?MKT_SNS[sns].name:'',motion=mktMotionOn()?[['motion','마스코트 챌린지 영상']]:[];
 const every=[['refs','쇼츠·릴스 영상'],['insta','인스타그램']],chosen=sns==='youtube'?[['refs','쇼츠 영상']]:sns==='instagram'?[['insta','릴스·카드뉴스·포스터']]:every;
 const making=every.some(([id])=>id===page)&&!chosen.some(([id])=>id===page)?every:chosen;
 return [{label:'만들 것 고르기',hint:sns?name+' 고름':'YouTube · Instagram 고르기',pages:[['mktstart','만들 것 고르기']]},
 {label:'만들기',hint:'트렌드 분석 · AI 제작',pages:[...making,...motion]},
 {label:'올리기',hint:(sns?name+'에 ':'')+'올리기 · 내려받기',pages:[['upload','올리기']]}]}
function mktHeader(page){const top=areaTabs('SNS 마케팅 AI',[['새로 만들기',page!=='mktmine','mktstart'],['내 결과물',page==='mktmine','mktmine']]);if(page==='mktmine')return [top];
 const steps=mktSteps(page);const now=steps.findIndex(s=>s.pages.some(([id])=>id===page))+1;
 const max=mktFlowStep(),msg=mktLockMsg(max);
 const bar=el('ol',{class:'plan-steps mkt-steps'},...steps.map((s,i)=>{const locked=i+1>max;return el('li',{},button(el('span',{},el('i',{'aria-hidden':'true'},String(i+1)),el('b',{},s.label),el('small',{},locked?'🔒 앞 단계를 마치면 열려요':s.hint)),stepGo(s.pages[0][0],locked?msg:''),'plan-step'+(locked?' is-locked':''),{'aria-current':i+1===now?'step':false,...lockAttrs(locked?msg:'')}))}));
 const sub=now===2?el('div',{class:'row plan-sub mkt-sub'},...steps[1].pages.map(([id,label])=>button(label,()=>route(id),'button small'+(id===page?'':' secondary'),{'aria-current':id===page?'page':false}))):null;
 return [top,bar,...(sub?[sub]:[])]}
/* 1단계: 어디에 올릴지(YouTube / Instagram) 먼저 고르고, 같은 화면에서 그 SNS 에 맞는 만들 것을 고른다.
   고른 SNS 는 화면 상태에만 둔다(새로고침하면 처음부터). 만들 것을 골라야 2단계가 열린다. */
const MKT_SNS={youtube:{name:'YouTube',desc:'세로 쇼츠 영상을 올려요.'},instagram:{name:'Instagram',desc:'릴스 영상, 카드뉴스(캐러셀), 포스터를 올려요.'}}
function mktLogo(sns){return typeof upLogo==='function'?upLogo(sns):null}
function mktStart(){const m=mktState(),sns=MKT_SNS[m.sns]?m.sns:null;
 const card=(pill,title,desc,cta,go,cls='card')=>el('section',{class:cls},pill,el('h2',{},title),p(desc),button(cta,go,cls.includes('recommended')?'button':'button secondary'));
 if(!sns)return el('div',{},heading('만들 것 고르기','먼저 어디에 올릴지 골라요. 대키미·외지몽 마스코트로 만들어요.'),el('div',{class:'template-cards mkt-start mkt-sns'},
  ...Object.entries(MKT_SNS).map(([id,s])=>el('section',{class:'card mkt-sns-card'},el('h2',{},mktLogo(id),' ',s.name),p(s.desc),button(s.name+' 고르기 →',()=>{m.sns=id;render()},'button')))));
 const motion=tab=>mktMotionOn()?card(el('span',{class:'pill warn'},'쇼츠·릴스 시연'),'마스코트 챌린지 영상','미리 받아 둔 영상과 마스코트 사진을 넣으면 마스코트가 같은 동작을 하는 세로 9:16 영상을 만들어요. 시연용이라 내 힉스필드 계정(Claude 연결)으로 만들고, 배포 사이트에서는 기관 힉스필드 API(기관 비용)로 쇼츠·릴스를 만들어요.','챌린지 영상 만들기 →',()=>mktChoose('motion',tab)):null;
 const cards=sns==='youtube'?[
  card(el('span',{class:'pill success'},'추천'),'쇼츠 영상','트렌드 영상 링크를 붙여 넣으면 AI(Gemini)가 흐름과 동작을 분석하고, 마스코트로 새 세로 영상을 만들어요. 원본 영상과 음원은 쓰지 않아요.','쇼츠 영상 만들기 →',()=>mktChoose('refs','shorts'),'card recommended'),motion('shorts')]:[
  card(el('span',{class:'pill success'},'추천'),'릴스 영상','트렌드 영상 링크를 바탕으로 마스코트가 나오는 세로 영상을 만들어 릴스로 올려요. 원본 영상과 음원은 쓰지 않아요.','릴스 영상 만들기 →',()=>{m.insta='reels';mktChoose('insta','reels')},'card recommended'),
  card(el('span',{class:'pill'},'이미지'),'카드뉴스','넘겨 보는 카드뉴스(캐러셀)를 만들어요.','카드뉴스(캐러셀) 만들기 →',()=>{m.insta='carousel';mktChoose('insta','carousel')}),
  card(el('span',{class:'pill'},'이미지'),'포스터','한 장짜리 홍보 포스터를 만들어요.','포스터 만들기 →',()=>{m.insta='poster';mktChoose('insta')}),motion('reels')];
 return el('div',{},heading('만들 것 고르기',MKT_SNS[sns].name+'에 올릴 것을 골라요. 대키미·외지몽 마스코트로 만들어요.'),
  el('div',{class:'row mkt-sns-picked'},el('span',{class:'pill'},mktLogo(sns),' ',MKT_SNS[sns].name),button('← SNS 다시 고르기',()=>{m.sns=null;render()},'button subtle small')),
  el('div',{class:'template-cards mkt-start'},...cards))}
function mktMotionPage(){if(mktMotionOn()&&typeof motionSection==='function')return motionSection();
 return el('div',{},heading('마스코트 챌린지 영상','이 기능은 내 컴퓨터의 시뮬레이션 사이트에서만 쓸 수 있어요.'),el('section',{class:'card'},p('시뮬레이션_켜기 파일로 내 컴퓨터에서 사이트를 켜고 최고관리자로 로그인하면 보여요.'),button('만들 것 고르기로',()=>route('mktstart'),'button')))}
