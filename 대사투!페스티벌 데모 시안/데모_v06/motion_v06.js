/* 마스코트 챌린지 영상 (쇼츠·릴스 시연, 내 컴퓨터 전용). 마스코트 사진 + 따라 할 세로 9:16 영상 + 모델 고르기 → 영상 만들기 한 번(올리기와 생성 요청을 이어서 한다, 크레딧 씀).
   서버가 켜 둔 곳(LOCAL_MOTION=1, localhost)에서 최고관리자에게만 보인다. 도우미(el, api 등)는 app_v06.js 의 것을 쓴다. */
const MO_STATE={ready:'보내기 전',submitting:'보내는 중',running:'만드는 중',completed:'완성',failed:'실패',unknown:'접수 확인 필요'};
const MO_SEND_EXPECT=90,MO_MAKE_EXPECT=300;   // 올리고 보내기 약 1분 30초, 힉스필드가 만들기 약 5분(진행률 어림용)
const MO_TIMEOUT=300000,MO_POLL_MS=15000,MO_MAX_SECONDS=50,MO_KLING_SECONDS=30;   // 따라 할 영상 50초까지. 한 캐릭터(Kling)는 30초까지만 받는다
const MO_LIMITS={image:10*1024*1024,video:100*1024*1024},MO_MAX_IMAGES=10;   // 사진은 여러 장, 모두 합쳐 10MB
function moMB(n){return (n/1048576).toFixed(1)+'MB'}
function moPhotoError(files){if(!files.length)return '마스코트 사진을 첨부해 주세요.';
 if(files.length>MO_MAX_IMAGES)return '사진은 '+MO_MAX_IMAGES+'장까지 넣을 수 있어요.';
 if(files.reduce((n,f)=>n+f.size,0)>MO_LIMITS.image)return '사진은 모두 합쳐 10MB 까지 넣을 수 있어요.';return ''}
const MO_UNKNOWN='접수됐는지 알 수 없어요. 힉스필드의 생성 내역을 먼저 확인하세요. 다시 만들면 크레딧이 두 번 나갈 수 있어요.';
let MO=null,moTimer=null,moView=null,moPaint=null;

function moState(){if(!MO||MO.user!==S.user.id)MO={user:S.user.id,video:null,seconds:null,width:null,height:null,link:'',consent:false,images:[],model:'genjutsu',resolution:'480p',prompt:'',jobs:null,busy:'',error:''};return MO}
function moPut(job){const m=moState();m.jobs=[job,...(m.jobs||[]).filter(j=>j.id!==job.id)]}
/* 진행률(%)의 기준. 화면·아래 '만드는 중' 표시가 같은 숫자를 보이게 한 곳에서 정한다. */
function moClock(job){const m=moState(),t=m.started?.[job.id];return t?{since:t,expect:MO_SEND_EXPECT+MO_MAKE_EXPECT}:{since:(job.sent_at||job.at)*1000,expect:MO_MAKE_EXPECT}}
/* 만드는 중인 영상을 화면 아래 '만드는 중' 표시에 올린다(다른 화면에 가도 진행률과 완성 여부가 보인다). */
function moBg(){if(typeof bgStart!=='function')return;const job=moState().jobs?.find(j=>j.state==='running');if(!job||bgRunning('motion'))return;const c=moClock(job);bgStart('motion','마스코트 챌린지 영상','motion','만드는 중',{expect:c.expect,since:c.since})}
function moFail(text){moState().error=text;moPaint?.()}

async function moBase64(file){const bytes=new Uint8Array(await file.arrayBuffer());let out='';for(let i=0;i<bytes.length;i+=0x8000)out+=String.fromCharCode.apply(null,bytes.subarray(i,i+0x8000));return btoa(out)}
/* 영상 길이와 가로·세로 크기는 브라우저가 읽는다. 읽지 못하면 null(서버도 받지 않는다). 링크는 영상 정보만 읽는다. */
function moMeta(source){return new Promise(done=>{const v=document.createElement('video');const url=typeof source==='string'?source:URL.createObjectURL(source);
 const end=meta=>{if(url!==source)URL.revokeObjectURL(url);v.removeAttribute('src');done(meta)};v.preload='metadata';
 v.onloadedmetadata=()=>end({seconds:Number.isFinite(v.duration)&&v.duration>0?v.duration:null,width:v.videoWidth||null,height:v.videoHeight||null});
 v.onerror=()=>end({seconds:null,width:null,height:null});v.src=url})}
/* 쇼츠·릴스는 세로 9:16 으로만 만든다. 결과는 참고 영상의 화면 비율을 따른다. */
function moVertical(w,h){return Number.isInteger(w)&&Number.isInteger(h)&&w>0&&h>0&&Math.abs(w/h-9/16)<=0.01}

async function moLoad(){const m=moState();try{const r=await api('/api/motion/list',{});if(MO===m){m.jobs=r.jobs;moPaint?.();moPoll()}}catch(e){if(MO===m){m.jobs=m.jobs||[];m.error=e.message;moPaint?.()}}}

/* 만드는 중인 영상이 있으면 이 칸이 화면에 있는 동안 15초마다 묻는다. */
function moPoll(){clearTimeout(moTimer);const m=MO;if(!m?.jobs?.some(j=>j.state==='running'))return;
 moBg();moTimer=setTimeout(async()=>{const away=!moView?.isConnected;if(MO!==m||S.user?.id!==m.user||(away&&!(typeof bgRunning==='function'&&bgRunning('motion'))))return;const job=m.jobs.find(j=>j.state==='running');if(!job)return;
  try{const r=await api('/api/motion/refresh',{id:job.id},MO_TIMEOUT);if(MO!==m)return;moPut(r.job);const st=r.job.state;
   if(st!=='running'&&typeof bgEnd==='function'&&BG.has('motion'))bgEnd('motion',st==='completed'?'마스코트 챌린지 영상이 완성됐어요.':'마스코트 챌린지 영상을 만들지 못했어요. 영상 화면에서 확인해 주세요.','motion',st==='completed');
   else if(st==='completed')feedback('마스코트 챌린지 영상이 완성됐어요.');moPaint?.()}catch(e){}
  moPoll()},MO_POLL_MS)}

async function moMake(){const m=moState();if(m.busy)return;m.error='';const link=m.link.trim();
 if(!m.consent)return moFail('확인란을 먼저 체크해 주세요.');
 const bad=moPhotoError(m.images);if(bad)return moFail(bad);
 if(m.video&&link)return moFail('따라 할 영상은 파일과 링크 중 하나만 넣어 주세요.');
 if(!m.video&&!link)return moFail('따라 할 영상을 파일이나 링크로 넣어 주세요.');
 if(m.video){if(m.video.size>MO_LIMITS.video)return moFail('영상은 100MB 까지 넣을 수 있어요.');
  if(!(m.seconds>0))return moFail('영상 길이를 읽지 못했어요. MP4 파일로 바꿔서 다시 넣어 주세요.');
  if(m.seconds>MO_MAX_SECONDS)return moFail('영상은 50초까지 넣을 수 있어요. 앞부분만 잘라서 넣어 주세요.');
  if(!m.width||!m.height)return moFail('영상의 화면 크기를 읽지 못했어요. 다른 MP4 파일로 다시 넣어 주세요.')}   // 가로 영상은 서버가 가운데를 잘라 9:16 으로 만든다
 else{if(!m.width||!m.height)return moFail('링크 영상의 화면 크기를 읽지 못했어요. 세로 9:16 영상 링크인지 확인해 주세요.');
  if(!moVertical(m.width,m.height))return moFail('링크 영상은 가운데를 자를 수 없어요. 세로 9:16 영상 링크만 넣거나, 영상 파일로 첨부해 주세요.')}
 if(m.images.length>1&&m.model==='kling')return moFail('사진이 여러 장이면 한 캐릭터(Kling) 모델은 쓸 수 없어요. 다른 모델을 골라 주세요.');
 const prompt=moPrompt();
 m.busy='prepare';m.since=Date.now();moPaint?.();const bgOn=typeof bgStart==='function';if(bgOn)bgStart('motion','마스코트 챌린지 영상','motion','보내는 중',{expect:MO_SEND_EXPECT+MO_MAKE_EXPECT,since:m.since});let sent=false;
 try{const body={image_ids:[]};
  for(const f of m.images)body.image_ids.push((await api('/api/motion/file',{kind:'image',data:await moBase64(f)},MO_TIMEOUT)).file_id);
  if(m.video){body.video_id=(await api('/api/motion/file',{kind:'video',data:await moBase64(m.video)},MO_TIMEOUT)).file_id;body.seconds=m.seconds}else body.link=link;
  body.width=m.width;body.height=m.height;body.consent=true;Object.assign(body,{model:m.model,resolution:m.resolution},prompt?{prompt}:{});
  const r=await api('/api/motion/make',body,MO_TIMEOUT);if(MO===m){(m.started||={})[r.job.id]=m.since;moPut(r.job);sent=r.job.state==='running';if(sent&&bgOn){const j=BG.get('motion');if(j)j.doing='만드는 중'}if(moView?.isConnected)feedback('영상 만들기를 보냈어요. 완성되면 오른쪽에 보여요.')}}
 catch(e){m.error=e.message;if(MO===m)await moLoad()}   // 올린 뒤 보내기만 실패했으면 '보내기 전' 작업이 목록에 남는다
 finally{m.busy='';if(bgOn&&!sent&&bgRunning('motion'))bgEnd('motion','마스코트 챌린지 영상을 보내지 못했어요. 영상 화면에서 확인해 주세요.','motion',false)}
 if(MO===m){moPaint?.();moPoll()}}

// 고를 수 있는 생성 모델: [값, 쉬운 이름, 힉스필드 모델 이름, 설명, 화질들]. 크레딧 숫자는 화면에 보여 주지 않는다
const MO_MODELS=[['genjutsu','두 캐릭터 함께','Genjutsu','사진 속 캐릭터가 함께 춤춰요',['480p','720p']],
 ['genjutsu_lite','두 캐릭터 함께 · 저렴','Genjutsu Lite','더 싸고 빨라요. 품질은 조금 낮을 수 있어요',['480p','720p']],
 ['kling','한 캐릭터','Kling 3.0','사진 1장일 때만 써요',['720p','1080p']],
 ['seedance','요청사항 반영','Seedance 2.5','아래 요청사항 글을 읽고 반영해요',['480p','720p']],
 ['seedance_flash','요청사항 반영 · 저렴','Seedance 2.5 Flash','요청사항을 반영하고 더 싸요',['480p','720p']]];
const MO_PROMPT=new Set(['seedance','seedance_flash']),MO_MAX_PROMPT=500;
function moName(model){const x=MO_MODELS.find(([v])=>v===model);return x?x[1]+' ('+x[2]+')':model}
function moPrompt(){const m=moState();return MO_PROMPT.has(m.model)?m.prompt.trim():''}

async function moConfirm(job){const m=moState();if(m.busy)return;
 const prompt=moPrompt();
 m.busy='confirm';m.error='';moPaint?.();
 try{const r=await api('/api/motion/confirm',{id:job.id,model:m.model,resolution:m.resolution,scene:'video',...(prompt?{prompt}:{})},MO_TIMEOUT);if(MO===m)moPut(r.job)}
 catch(e){m.error=e.message;m.busy='';await moLoad()}
 finally{m.busy=''}
 if(MO===m){moPaint?.();moPoll()}}

/* 모델마다 화질 단추. 만들기 전에 입력칸에서 고른다. 사진이 여러 장이면 한 캐릭터(Kling)는 뺀다. */
function moPicker(job){const m=moState();const busy=!!m.busy;const photos=job?job.images:m.images.length;
 const secs=(job?job.seconds:m.seconds)||0,long=secs>MO_KLING_SECONDS;
 const models=MO_MODELS.filter(([v])=>!((photos>1||long)&&v==='kling'));
 if((photos>1||long)&&m.model==='kling')Object.assign(m,{model:'genjutsu',resolution:'480p'});
 return el('fieldset',{class:'mo-models'},el('legend',{},'3. 생성 모델·화질'),
  ...models.map(([v,title,engine,desc,rates])=>el('div',{class:'mo-model'},
   el('div',{class:'mo-model-name'},el('strong',{},title),el('small',{},engine+' · '+desc)),
   el('div',{class:'mo-rates'},...rates.map(r=>el('label',{class:'mo-rate'},
    el('input',{type:'radio',name:'mo-pick-'+(job?job.id:'new'),value:v+'|'+r,checked:m.model===v&&m.resolution===r,disabled:busy,
     onchange:e=>{if(!e.target.checked)return;[m.model,m.resolution]=e.target.value.split('|');moPaint?.()}}),
    el('span',{},r)))))),
  photos>1?p('사진이 여러 장이라 한 캐릭터(Kling) 모델은 뺐어요.','hint'):long?p('따라 할 영상이 '+MO_KLING_SECONDS+'초보다 길어서 한 캐릭터(Kling) 모델은 뺐어요.','hint'):null,
  secs>15?p('영상 길이 안내: 저렴(Genjutsu Lite)은 15초까지, 요청사항 반영(Seedance)은 30초까지 만들어요. 그보다 긴 부분은 잘려요.','hint'):null)}

function moRequest(job){const m=moState();const id='f-mo-prompt-'+(job?job.id:'new');
 return el('div',{class:'field'},el('label',{for:id},'요청사항 (선택, '+MO_MAX_PROMPT+'자까지)'),
  el('textarea',{id,maxlength:MO_MAX_PROMPT,rows:3,value:m.prompt,disabled:!!m.busy,placeholder:'예: 배경은 밤 축제처럼, 마지막에 두 캐릭터가 손을 흔들어요',oninput:e=>{m.prompt=e.target.value}}),
  MO_PROMPT.has(m.model)?p('요청사항은 생성 모델에 그대로 전달돼요. 크레딧은 늘지 않아요.','hint')
   :el('div',{class:'info-box'},'지금 고른 모델은 요청사항을 쓰지 않아요. 요청사항을 반영하려면 Seedance 모델을 골라 주세요.'))}

/* 완성 영상을 올리기 화면의 게시 카드(유튜브 쇼츠 'ytvideo' 또는 인스타 릴스 'reel')에 넣는다. 넣기만 하고 보내지 않는다. 순서는 marketing_v06.js 의 mktToUpload 와 같다. */
async function moToUpload(job,target='ytvideo'){const m=moState();if(m.busy){feedback('다른 작업이 끝난 뒤에 눌러 주세요.',true);return}
 upSync();const mine=UP;let why=upHold(target);if(why){feedback(why,true);return}
 const gone=()=>MO!==m||UP!==mine;  /* 기다리는 사이에 계정이 바뀌면 아무것도 하지 않는다 */
 const before=upSnapshot(target);m.busy='upload';moPaint?.();let file=null,blocked=false;
 try{if(target==='ytvideo')blocked=await upYoutubeBlocked();if(!blocked&&!gone())file=await mktFetchVideo(job.video_url,'daesatu-mascot-challenge.mp4')}finally{m.busy='';moPaint?.()}
 if(gone())return;
 if(blocked){upOpenHand();feedback('지금은 이 화면에서 유튜브에 게시할 수 없어요. 올리기 화면의 안내대로 영상을 내려받아 직접 올려 주세요.',true);return}
 why=upHold(target);if(why){feedback(why,true);return}
 if(upSnapshot(target)!==before){upKeep(target,job.video_url);feedback('영상을 가져오는 사이에 바꾼 내용이 있어 그대로 뒀어요. 완성 영상은 내려받은 뒤 파일 칸에서 골라 주세요.',true);return}
 upFill(target,file?[file]:[],target==='reel'?{caption:'대사투 마스코트 챌린지\n\n#대구 #대사투 #대키미 #외지몽'}:{title:'대사투 마스코트 챌린지',desc:'#대구 #대사투 #대키미 #외지몽',descFilled:true},file?'':job.video_url);
 feedback(file?'영상을 게시 카드에 넣었어요. 내용을 확인한 뒤 올리기 단추를 눌러 주세요.':'영상을 바로 가져오지 못했어요. 내려받은 뒤 올리기 화면에서 파일을 골라 주세요.',!file);return !!file}

async function moDelete(job){const m=moState();if(m.busy)return;
 const warn=job.state==='unknown'?MO_UNKNOWN+'\n기록만 지워요. 그래도 지울까요?':job.state==='completed'?'완성한 영상 기록을 지울까요? 내려받지 않았다면 다시 볼 수 없어요.':'이 작업을 지울까요?';
 if(!confirm(warn))return;
 try{const r=await api('/api/motion/delete',{id:job.id});if(MO===m){m.jobs=r.jobs;moPaint?.()}}catch(e){moFail(e.message)}}

function moJob(job){const m=moState();const busy=!!m.busy;const remove=()=>button('지우기',()=>moDelete(job),'button subtle small',{disabled:busy});
 const card=el('section',{class:'card mkt-job'},el('span',{class:'pill'+(job.state==='completed'?' success':job.state==='unknown'||job.state==='failed'?' warn':'')},MO_STATE[job.state]||job.state),
  el('h2',{},'마스코트 챌린지 영상'),p((job.seconds?Math.round(job.seconds*10)/10+'초 영상 · ':'링크 영상 · ')+new Date(job.at*1000).toLocaleString('ko-KR'),'hint'));
 if(job.state==='ready'){if(job.images>1&&m.model==='kling')Object.assign(m,{model:'genjutsu',resolution:'480p'});   // 사진이 여러 장이면 한 캐릭터(Kling)는 못 쓴다
  card.append(p('파일은 올렸는데 생성 요청을 보내지 못했어요. 다시 올리지 않고 바로 보낼 수 있어요.','hint'),moPicker(job),moRequest(job),
   el('div',{class:'row'},button(m.busy==='confirm'?'보내는 중…':'영상 만들기',()=>moConfirm(job),'button',{disabled:busy}),remove()))}
 else if(job.state==='submitting')card.append(el('p',{role:'status'},'힉스필드에 보내고 있어요. 이 화면을 닫지 말고 기다려 주세요.'))
 else if(job.state==='running')card.append(waitBox(job.sounding?'영상이 나왔어요. 따라 한 영상의 소리를 붙이고 있어요.':'마스코트 챌린지 영상을 만들고 있어요. 15초마다 확인해요.',moClock(job).since,{expect:moClock(job).expect}))
 else if(job.state==='completed')card.append(el('video',{class:'up-preview',src:job.video_url,controls:true,playsinline:true,preload:'metadata',referrerpolicy:'no-referrer'}),
  el('div',{class:'info-box warning'},'올리기 전에 마스코트 생김새와 동작을 직접 확인해 주세요. 참고 영상의 안무·연출을 써도 되는지도 확인해 주세요.'),
  ...vidPick(t=>moToUpload(job,t),'ytvideo',busy,m.busy==='upload'?'가져오는 중…':''),el('div',{class:'row'},el('a',{class:'button secondary',href:job.video_url,target:'_blank',rel:'noopener noreferrer'},'새 창에서 열기·내려받기'),remove()))
 else if(job.state==='unknown')card.append(el('div',{class:'info-box warning'},MO_UNKNOWN),el('div',{class:'row'},remove()))
 else card.append(videoFailBox(job.fail,job.reason),el('div',{class:'row'},remove()))
 return card}

function moForm(){const m=moState();const busy=!!m.busy;
 const pick=(kind,accept,label,id)=>{const input=el('input',{id,type:'file',accept,multiple:kind==='image',onchange:async e=>{const f=e.target.files?.[0]||null;m.error='';
   if(kind==='image'){   // 고를 때마다 더한다(같은 사진은 한 번만). 합계가 넘으면 더하지 않고 알려 준다
    const key=f=>f.name+'|'+f.size;const have=new Set(m.images.map(key));
    const files=m.images.concat(Array.from(e.target.files||[]).filter(f=>!have.has(key(f))&&have.add(key(f))));
    m.error=files.length?moPhotoError(files):'';if(!m.error)m.images=files;try{e.target.value=''}catch{}}else{m.video=f;Object.assign(m,{seconds:null,width:null,height:null});if(f){m.busy='read';moPaint?.();Object.assign(m,await moMeta(f));m.busy=''}}moPaint?.()}});
  const chosen=kind==='image'?null:m.video;
  // 사진마다 × 로 하나씩 뺄 수 있다(채팅 첨부와 같은 모양)
  const photos=kind==='image'&&m.images.length?el('div',{},p('선택한 사진 '+m.images.length+'장 (합계 '+moMB(m.images.reduce((n,f)=>n+f.size,0))+'): '+m.images.map(f=>f.name).join(', '),'hint'),
   el('div',{class:'attachment-list'},...m.images.map(f=>el('div',{class:'attachment-chip'},el('span',{},el('strong',{},f.name),el('small',{},moMB(f.size))),
    button('×',()=>{m.images=m.images.filter(x=>x!==f);m.error='';moPaint?.()},'attachment-remove',{type:'button','aria-label':f.name+' 빼기',title:'이 사진 빼기',disabled:busy})))),
   button('사진 모두 빼기',()=>{m.images=[];m.error='';moPaint?.()},'button subtle small',{disabled:busy})):null;
  return el('div',{class:'field'},el('label',{for:id},label),input,photos,chosen?p('선택한 파일: '+chosen.name+(kind==='video'&&m.seconds?' · '+Math.round(m.seconds*10)/10+'초':'')+(kind==='video'&&m.width?' · '+m.width+'×'+m.height+(moVertical(m.width,m.height)?' (세로 9:16)':' · 가운데를 잘라 9:16으로 만들어요'):''),'hint'):null)};
 const link=el('input',{id:'f-mo-link',type:'url',inputmode:'url',maxlength:2000,value:m.link,placeholder:'https://…/dance.mp4',autocomplete:'off',oninput:e=>{m.link=e.target.value;m.width=m.height=null},onchange:async e=>{const url=e.target.value.trim();if(!url||m.video)return;m.busy='read';moPaint?.();const meta=await moMeta(url);if(MO!==m||m.link.trim()!==url){m.busy='';return}Object.assign(m,{width:meta.width,height:meta.height});m.busy='';moPaint?.()}});
 const prep=button(m.busy==='prepare'?'만드는 중…':'영상 만들기 (크레딧 사용)',moMake,'button');prep.disabled=!m.consent||busy;
 const box=el('input',{type:'checkbox',checked:m.consent,onchange:e=>{m.consent=e.target.checked;prep.disabled=!m.consent||!!m.busy}});
 return el('section',{class:'card'},
  pick('image','image/png,image/jpeg','1. 마스코트 디자인 사진 (PNG·JPG, 한 장씩 골라도 계속 더해져요 · 모두 합쳐 10MB 까지)','f-mo-image'),
  pick('video','video/mp4,video/quicktime','2. 따라 할 영상 파일 (MP4·MOV, 100MB·50초 까지)','f-mo-video'),
  p('가로 영상(예: 16:9)은 가운데를 잘라 세로 9:16으로 만들어 올려요.','hint'),
  el('div',{class:'field'},el('label',{for:'f-mo-link'},'또는 영상 파일 링크 (https 로 시작하고 .mp4·.mov 로 끝나는 주소)'),link,p('YouTube·인스타·틱톡 게시물 주소는 넣을 수 없어요.','hint')),
  moPicker(null),moRequest(null),
  el('div',{class:'field'},el('label',{},'화면'),p('세로 9:16 · 배경은 참고 영상','mo-fixed')),
  el('label',{class:'check-label'},box,'직접 찍었거나 사용 허락을 받은 영상이에요. 파일이 힉스필드로 전송되는 것에 동의해요.'),
  el('div',{class:'row'},prep),
  m.busy==='prepare'?waitBox('파일을 힉스필드에 올리고 바로 영상 만들기를 보내고 있어요. 한 번만 기다리면 돼요.',m.since||Date.now(),{expect:MO_SEND_EXPECT+MO_MAKE_EXPECT}):null,
  m.error?el('div',{class:'form-error',role:'alert'},m.error):null,
  p('영상 만들기를 누르면 바로 힉스필드 크레딧이 나가요. 한 번 보내면 취소할 수 없어요.','hint'))}

/* 기능이 꺼져 있거나 최고관리자가 아니면 아무것도 보이지 않는다. */
function motionSection(){if(!S.status?.features?.local_motion||S.user?.role!=='owner')return null;const m=moState();
 const view=el('div',{class:'motion-studio'});moView=view;
 const paint=()=>{if(moView!==view)return;const jobs=m.jobs===null?[p('작업 목록을 불러오고 있어요.','hint')]:m.jobs.map(moJob);
  view.replaceChildren(...(typeof bgSide==='function'?[bgSide(['motion'])]:[]),el('h2',{},'마스코트 챌린지 영상 (쇼츠·릴스 시연)'),p('미리 받아 둔 세로 9:16 영상과 마스코트 사진을 넣으면, 이 컴퓨터의 Claude 가 내 힉스필드 계정으로 마스코트가 같은 동작을 하는 쇼츠·릴스 영상을 만들어요. 내 컴퓨터에서만 보여요.','hint'),
  el('div',{class:'mo-grid'},moForm(),el('div',{class:'mo-jobs'},el('h3',{},'만든 영상'),...(m.jobs&&!m.jobs.length?[p('아직 만든 영상이 없어요. 왼쪽에서 영상 만들기를 눌러 시작하세요.','hint')]:jobs))))};
 moPaint=paint;paint();
 if(m.jobs===null)moLoad();else moPoll();
 return view}
