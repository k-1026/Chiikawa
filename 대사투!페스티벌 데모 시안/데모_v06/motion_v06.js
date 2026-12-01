/* 동작 따라 하기 (내 컴퓨터 전용). 마스코트 사진 + 따라 할 영상 → 준비(크레딧 안 씀) → 확인 후 영상 만들기(크레딧 씀).
   서버가 켜 둔 곳(LOCAL_MOTION=1, localhost)에서 최고관리자에게만 보인다. 도우미(el, api 등)는 app_v06.js 의 것을 쓴다. */
const MO_STATE={ready:'만들 준비 완료',submitting:'보내는 중',running:'만드는 중',completed:'완성',failed:'실패',unknown:'접수 확인 필요'};
const MO_TIMEOUT=300000,MO_POLL_MS=15000,MO_MAX_SECONDS=15;
const MO_LIMITS={image:10*1024*1024,video:50*1024*1024};
const MO_UNKNOWN='접수됐는지 알 수 없어요. 힉스필드의 생성 내역을 먼저 확인하세요. 다시 만들면 크레딧이 두 번 나갈 수 있어요.';
let MO=null,moTimer=null,moView=null,moPaint=null;

function moState(){if(!MO||MO.user!==S.user.id)MO={user:S.user.id,image:null,video:null,seconds:null,link:'',consent:false,resolution:'720p',scene:'video',jobs:null,busy:'',error:''};return MO}
function moPut(job){const m=moState();m.jobs=[job,...(m.jobs||[]).filter(j=>j.id!==job.id)]}
function moFail(text){moState().error=text;moPaint?.()}

async function moBase64(file){const bytes=new Uint8Array(await file.arrayBuffer());let out='';for(let i=0;i<bytes.length;i+=0x8000)out+=String.fromCharCode.apply(null,bytes.subarray(i,i+0x8000));return btoa(out)}
/* 영상 길이는 브라우저가 읽는다. 읽지 못하면 null(서버도 길이 없는 영상 파일은 받지 않는다). */
function moDuration(file){return new Promise(done=>{const v=document.createElement('video');const url=URL.createObjectURL(file);const end=s=>{URL.revokeObjectURL(url);done(s)};v.preload='metadata';v.onloadedmetadata=()=>end(Number.isFinite(v.duration)&&v.duration>0?v.duration:null);v.onerror=()=>end(null);v.src=url})}

async function moLoad(){const m=moState();try{const r=await api('/api/motion/list',{});if(MO===m){m.jobs=r.jobs;moPaint?.();moPoll()}}catch(e){if(MO===m){m.jobs=m.jobs||[];m.error=e.message;moPaint?.()}}}

/* 만드는 중인 영상이 있으면 이 칸이 화면에 있는 동안 15초마다 묻는다. */
function moPoll(){clearTimeout(moTimer);const m=MO;if(!m?.jobs?.some(j=>j.state==='running'))return;
 moTimer=setTimeout(async()=>{if(MO!==m||!moView?.isConnected)return;const job=m.jobs.find(j=>j.state==='running');if(!job)return;
  try{const r=await api('/api/motion/refresh',{id:job.id},MO_TIMEOUT);if(MO!==m)return;moPut(r.job);if(r.job.state==='completed')feedback('동작 따라 하기 영상이 완성됐어요.');moPaint?.()}catch(e){}
  moPoll()},MO_POLL_MS)}

async function moPrepare(){const m=moState();if(m.busy)return;m.error='';const link=m.link.trim();
 if(!m.consent)return moFail('확인란을 먼저 체크해 주세요.');
 if(!m.image)return moFail('마스코트 사진을 첨부해 주세요.');
 if(m.image.size>MO_LIMITS.image)return moFail('사진은 10MB 까지 넣을 수 있어요.');
 if(m.video&&link)return moFail('따라 할 영상은 파일과 링크 중 하나만 넣어 주세요.');
 if(!m.video&&!link)return moFail('따라 할 영상을 파일이나 링크로 넣어 주세요.');
 if(m.video){if(m.video.size>MO_LIMITS.video)return moFail('영상은 50MB 까지 넣을 수 있어요.');
  if(!(m.seconds>0))return moFail('영상 길이를 읽지 못했어요. MP4 파일로 바꿔서 다시 넣어 주세요.');
  if(m.seconds>MO_MAX_SECONDS)return moFail('영상은 15초까지 넣을 수 있어요. 앞부분만 잘라서 넣어 주세요.')}
 m.busy='prepare';moPaint?.();
 try{const body={image_id:(await api('/api/motion/file',{kind:'image',data:await moBase64(m.image)},MO_TIMEOUT)).file_id};
  if(m.video){body.video_id=(await api('/api/motion/file',{kind:'video',data:await moBase64(m.video)},MO_TIMEOUT)).file_id;body.seconds=m.seconds}else body.link=link;
  body.consent=true;
  const r=await api('/api/motion/prepare',body,MO_TIMEOUT);if(MO===m){moPut(r.job);feedback('준비됐어요. 예상 크레딧을 확인한 뒤 영상 만들기를 눌러 주세요.')}}
 catch(e){m.error=e.message}
 finally{m.busy=''}
 if(MO===m)moPaint?.()}

function moCost(job){const m=moState();const est=job.estimate?.[m.resolution];
 return '지금 크레딧 '+(job.balance??'확인 못 함')+' · 예상 약 '+(est??'(영상 길이를 몰라 계산 못 함)')+' (5초당 720p 7 · 1080p 12 기준, 실제와 다를 수 있어요)'}

async function moConfirm(job){const m=moState();if(m.busy)return;
 const est=job.estimate?.[m.resolution];
 if(!confirm('영상을 만들면 힉스필드 크레딧이 나가요. '+m.resolution+' · 예상 약 '+(est??'?')+'크레딧(실제와 다를 수 있어요).\n한 번 보내면 취소하거나 다시 보낼 수 없어요. 만들까요?'))return;
 m.busy='confirm';m.error='';moPaint?.();
 try{const r=await api('/api/motion/confirm',{id:job.id,resolution:m.resolution,scene:m.scene},MO_TIMEOUT);if(MO===m)moPut(r.job)}
 catch(e){m.error=e.message;m.busy='';await moLoad()}
 finally{m.busy=''}
 if(MO===m){moPaint?.();moPoll()}}

async function moDelete(job){const m=moState();if(m.busy)return;
 const warn=job.state==='unknown'?MO_UNKNOWN+'\n기록만 지워요. 그래도 지울까요?':job.state==='completed'?'완성한 영상 기록을 지울까요? 내려받지 않았다면 다시 볼 수 없어요.':'이 작업을 지울까요?';
 if(!confirm(warn))return;
 try{const r=await api('/api/motion/delete',{id:job.id});if(MO===m){m.jobs=r.jobs;moPaint?.()}}catch(e){moFail(e.message)}}

function moJob(job){const m=moState();const busy=!!m.busy;const remove=()=>button('지우기',()=>moDelete(job),'button subtle small',{disabled:busy});
 const card=el('section',{class:'card mkt-job'},el('span',{class:'pill'+(job.state==='completed'?' success':job.state==='unknown'||job.state==='failed'?' warn':'')},MO_STATE[job.state]||job.state),
  el('h2',{},'동작 따라 하기'),p((job.seconds?Math.round(job.seconds*10)/10+'초 영상 · ':'링크 영상 · ')+new Date(job.at*1000).toLocaleString('ko-KR'),'hint'));
 if(job.state==='ready'){
  const res=el('select',{id:'f-mo-res-'+job.id,onchange:e=>{m.resolution=e.target.value;moPaint?.()}},...[['720p','720p (기본)'],['1080p','1080p']].map(([v,t])=>el('option',{value:v,selected:m.resolution===v},t)));
  const scene=el('select',{id:'f-mo-scene-'+job.id,onchange:e=>{m.scene=e.target.value}},...[['video','참고 영상 배경'],['image','마스코트 사진 배경']].map(([v,t])=>el('option',{value:v,selected:m.scene===v},t)));
  const est=job.estimate?.[m.resolution];
  card.append(...[el('p',{class:'mkt-cost'},moCost(job)),
   job.balance!=null&&est!=null&&job.balance<est?el('div',{class:'info-box warning'},'크레딧이 모자랄 수 있어요. 힉스필드에서 잔액을 확인해 주세요.'):null,
   el('div',{class:'mo-options'},el('div',{class:'field'},el('label',{for:'f-mo-res-'+job.id},'화질'),res),el('div',{class:'field'},el('label',{for:'f-mo-scene-'+job.id},'배경'),scene)),
   p('참고 영상 배경을 고르면 분위기를 맞추기 쉬워요. 동작과 분위기가 똑같이 나온다고 보장하지는 않아요.','hint'),
   el('div',{class:'row'},button(m.busy==='confirm'?'보내는 중…':'영상 만들기',()=>moConfirm(job),'button',{disabled:busy}),remove())].filter(Boolean))}   // DOM append 는 null 을 글자로 넣는다
 else if(job.state==='submitting')card.append(el('p',{role:'status'},'힉스필드에 보내고 있어요. 이 화면을 닫지 말고 기다려 주세요.'))
 else if(job.state==='running')card.append(el('p',{role:'status'},'영상을 만들고 있어요. 몇 분 걸릴 수 있어요. 15초마다 확인해요.'))
 else if(job.state==='completed')card.append(el('video',{class:'up-preview',src:job.video_url,controls:true,playsinline:true,preload:'metadata',referrerpolicy:'no-referrer'}),
  el('div',{class:'info-box warning'},'올리기 전에 마스코트 생김새와 동작을 직접 확인해 주세요. 참고 영상의 안무·연출을 써도 되는지도 확인해 주세요.'),
  el('div',{class:'row'},el('a',{class:'button secondary',href:job.video_url,target:'_blank',rel:'noopener noreferrer'},'새 창에서 열기·내려받기'),remove()))
 else if(job.state==='unknown')card.append(el('div',{class:'info-box warning'},MO_UNKNOWN),el('div',{class:'row'},remove()))
 else card.append(p('영상을 만들지 못했어요. 힉스필드의 생성 내역에서 이유를 확인해 주세요.'),el('div',{class:'row'},remove()))
 return card}

function moForm(){const m=moState();const busy=!!m.busy;
 const pick=(kind,accept,label,id)=>{const input=el('input',{id,type:'file',accept,onchange:async e=>{const f=e.target.files?.[0]||null;m.error='';
   if(kind==='image')m.image=f;else{m.video=f;m.seconds=null;if(f){m.busy='read';moPaint?.();m.seconds=await moDuration(f);m.busy=''}}moPaint?.()}});
  const chosen=kind==='image'?m.image:m.video;
  return el('div',{class:'field'},el('label',{for:id},label),input,chosen?p('선택한 파일: '+chosen.name+(kind==='video'&&m.seconds?' · '+Math.round(m.seconds*10)/10+'초':''),'hint'):null)};
 const link=el('input',{id:'f-mo-link',type:'url',inputmode:'url',maxlength:2000,value:m.link,placeholder:'https://…/dance.mp4',autocomplete:'off',oninput:e=>{m.link=e.target.value}});
 const prep=button(m.busy==='prepare'?'준비하는 중…':'준비하기',moPrepare,'button');prep.disabled=!m.consent||busy;
 const box=el('input',{type:'checkbox',checked:m.consent,onchange:e=>{m.consent=e.target.checked;prep.disabled=!m.consent||!!m.busy}});
 return el('section',{class:'card'},
  pick('image','image/png,image/jpeg','1. 마스코트 디자인 사진 (PNG·JPG, 10MB 까지)','f-mo-image'),
  pick('video','video/mp4,video/quicktime','2. 따라 할 영상 파일 (MP4·MOV, 50MB·15초 까지)','f-mo-video'),
  el('div',{class:'field'},el('label',{for:'f-mo-link'},'또는 영상 파일 링크 (https 로 시작하고 .mp4·.mov 로 끝나는 주소)'),link,p('YouTube·인스타·틱톡 게시물 주소는 넣을 수 없어요.','hint')),
  el('label',{class:'check-label'},box,'직접 찍었거나 사용 허락을 받은 영상이에요. 파일이 힉스필드로 전송되는 것에 동의해요.'),
  el('div',{class:'row'},prep),
  m.busy==='prepare'?p('파일을 힉스필드에 올리고 잔액을 확인하고 있어요. 아직 크레딧은 쓰지 않아요.','hint'):null,
  m.error?el('div',{class:'form-error',role:'alert'},m.error):null,
  p('준비하기는 크레딧을 쓰지 않아요. 영상 만들기를 한 번 더 확인해야 크레딧이 나가요.','hint'))}

/* 기능이 꺼져 있거나 최고관리자가 아니면 아무것도 보이지 않는다. */
function motionSection(){if(!S.status?.features?.local_motion||S.user?.role!=='owner')return null;const m=moState();
 const view=el('div',{class:'motion-studio'});moView=view;
 const paint=()=>{if(moView!==view)return;const jobs=m.jobs===null?[p('작업 목록을 불러오고 있어요.','hint')]:m.jobs.map(moJob);
  view.replaceChildren(el('h2',{},'동작 따라 하기 (내 컴퓨터 전용)'),p('마스코트 사진과 따라 할 영상을 넣으면, 이 컴퓨터의 Claude 가 내 힉스필드 계정으로 동작을 옮긴 영상을 만들어요.','hint'),
  el('div',{class:'mo-grid'},moForm(),el('div',{class:'mo-jobs'},el('h3',{},'만든 영상'),...(m.jobs&&!m.jobs.length?[p('아직 만든 영상이 없어요. 왼쪽에서 준비하기를 눌러 시작하세요.','hint')]:jobs))))};
 moPaint=paint;paint();
 if(m.jobs===null)moLoad();else moPoll();
 return view}
