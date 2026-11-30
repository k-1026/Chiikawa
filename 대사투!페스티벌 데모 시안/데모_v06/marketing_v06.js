/* 마케팅 AI: 유튜브 쇼츠와 인스타 릴스. 트렌드 영상 링크 → 캐릭터 → 영상 만들기(비용 확인) → 쇼츠 업로드 또는 릴스용 내려받기. 두 곳은 같은 세로 영상을 쓴다. 도우미(el, api 등)는 app_v06.js 의 것을 쓴다. */
const MKT_CHARACTERS=[['daekimi','대키미'],['oejimong','외지몽'],['both','둘 다']];
const MKT_RUNNING=['queued','in_progress'];
const MKT_POLL_MS=8000;
const MKT_STATE={ready:'비용 확인 전',submitting:'접수 확인 필요',queued:'순서를 기다리는 중',in_progress:'만드는 중',completed:'완성',failed:'실패',nsfw:'검수에서 거절',canceled:'취소됨'};
const MKT_PAGES=['refs','insta','mktmine'];
const mktReelCaption=job=>job.festival_name+'\n\n#대구 #대구사투리 #대키미 #외지몽';
const mktName=id=>(MKT_CHARACTERS.find(x=>x[0]===id)||[id,id])[1];
const mktVideo=id=>'https://www.youtube.com/watch?v='+encodeURIComponent(id);
const mktJobs=()=>S.w?.marketing?.jobs||[];
let mktTimer=null,mktRefresh=null;
/* 붙여 넣은 링크와 고른 값은 다른 화면에 다녀와도 남긴다. 계정이 바뀌면 버린다. */
function mktState(){if(!S.mkt||S.mkt.user!==S.user.id)S.mkt={user:S.user.id,insta:'reels',link:'',character:'both',focus:null,busy:'',error:''};return S.mkt}
function mktApply(marketing){if(S.w)S.w.marketing=marketing}

/* 만드는 중인 영상이 있으면 마케팅 화면에 있는 동안 상태를 물어본다. */
function mktPoll(ms=MKT_POLL_MS){clearTimeout(mktTimer);if(!mktJobs().some(j=>MKT_RUNNING.includes(j.state)))return;
 const user=S.user?.id;mktTimer=setTimeout(async()=>{if(!S.w||S.user?.id!==user||!MKT_PAGES.includes(S.page))return;const job=mktJobs().find(j=>MKT_RUNNING.includes(j.state));if(!job)return;
  try{const r=await api('/api/marketing/status',{id:job.id});if(!S.w||S.user?.id!==user)return;const before=job.state;mktApply(r.marketing);const after=mktJobs().find(j=>j.id===job.id)?.state;if(after!==before){if(after==='completed')feedback('마스코트 영상이 완성됐어요.');mktRefresh?.()}mktPoll()}catch(e){mktPoll(20000)}},ms)}

/* 완성한 영상을 업로드 화면의 게시 카드(쇼츠 'ytvideo', 릴스 'reel')에 넣는다. 보내지는 않는다.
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
 if(blocked){upOpenHand();feedback('지금은 이 화면에서 유튜브에 게시할 수 없어요. 업로드 화면의 안내대로 영상을 내려받아 직접 올려 주세요.',true);return}
 why=upHold(target);if(why){feedback(why,true);return}  /* 가져오는 사이에 카드를 쓰기 시작했을 수 있다 */
 if(upSnapshot(target)!==before){upKeep(target,job.video_url);feedback('영상을 가져오는 사이에 바꾼 내용이 있어 그대로 뒀어요. 완성 영상은 업로드 화면의 [영상 내려받기]로 저장한 뒤 파일 칸에서 골라 주세요.',true);return}
 const text=mktReelCaption(job);
 const fields=target==='reel'?{caption:text}:{title:Array.from(job.festival_name.replace(/[<>]/g,'')).slice(0,100).join(''),desc:text.replace(/[<>]/g,''),descFilled:true};
 upFill(target,file?[file]:[],fields,file?'':job.video_url);
 feedback(file?'영상을 게시 카드에 넣었어요. 내용을 확인한 뒤 업로드를 눌러 주세요.':'영상을 바로 가져오지 못했어요. 내려받은 뒤 업로드 화면에서 파일을 골라 주세요.',!file)}

async function mktConfirm(job,done){const m=mktState();if(m.busy)return;m.busy='confirm';m.error='';done();
 try{const r=await api('/api/marketing/confirm',{id:job.id},100000);mktApply(r.marketing)}
 catch(e){m.error=e.message;try{const w=await api('/api/workspace');mktApply(w.marketing)}catch(x){}}
 finally{m.busy=''}
 if(S.mkt===m&&S.w){mktRefresh?.();mktPoll()}}
async function mktDelete(job,done){const warn={submitting:'접수됐는지 확인하지 못한 작업이에요. 영상이 만들어지고 비용이 나갔을 수 있으니 Higgsfield 요청 내역을 먼저 확인해 주세요. 그래도 지울까요?',completed:'완성한 영상 기록을 지울까요? 내려받지 않았다면 다시 볼 수 없어요.'}[job.state];if(warn&&!confirm(warn))return;
 try{const r=await api('/api/marketing/delete',{id:job.id});mktApply(r.marketing);if(S.mkt?.focus===job.id)S.mkt.focus=null;if(S.mkt)S.mkt.error='';done()}catch(e){feedback(e.message,true)}}

function mktJob(job,done,where='all'){const shorts=where!=='reels',reels=where!=='shorts';const m=mktState();const busy=m.busy==='confirm';const remove=(text='지우기')=>button(text,()=>mktDelete(job,done),'button subtle small',{disabled:busy});
 const card=el('section',{class:'card mkt-job'},el('span',{class:'pill'+(job.state==='completed'?' success':'')},MKT_STATE[job.state]||job.state),el('h2',{},job.festival_name+' · '+mktName(job.character)),el('p',{class:'hint'},job.seconds+'초 · 세로 영상 · 소리 없음 · '+new Date(job.at*1000).toLocaleDateString('ko-KR')+' · ',outsideLink('참고 영상 열기',mktVideo(job.video_id))));
 if(job.state==='ready'){card.append(el('p',{class:'mkt-cost'},job.usd?'예상 비용 약 $'+job.usd:'예상 비용을 확인하지 못했어요. 만들 때마다 비용이 들어요.'),job.may_differ?el('div',{class:'info-box warning'},'빠르거나 복잡한 동작이 있어 원본과 많이 다를 수 있어요.'):'',p('누르면 비용이 드는 영상 생성이 시작돼요. 원본과 똑같은 동작은 보장하지 않아요.','hint'),el('div',{class:'row'},button(busy?'보내는 중…':'이 비용으로 만들기',()=>mktConfirm(job,done),'button',{disabled:busy}),remove('취소')))}
 else if(job.state==='submitting'){card.append(el('div',{class:'info-box warning'},'접수됐는지 확인하지 못했어요. ‘다시 확인’은 같은 요청을 다시 보내서 두 번 결제되지 않게 확인해요.'),el('div',{class:'row'},button(busy?'확인하는 중…':'다시 확인',()=>mktConfirm(job,done),'button',{disabled:busy}),remove()))}
 else if(MKT_RUNNING.includes(job.state)){card.append(el('p',{role:'status'},'영상을 만들고 있어요. 몇 분 걸릴 수 있어요. 다른 화면에 다녀와도 이어서 보여요.'))}
 else if(job.state==='completed'){card.append(el('video',{class:'up-preview',src:job.video_url,controls:true,playsinline:true,preload:'metadata',referrerpolicy:'no-referrer'}),el('div',{class:'info-box warning'},'올리기 전에 캐릭터 생김새(더듬이 2개, 귀·몸 색)와 내용을 직접 확인해 주세요. 안무·연출을 써도 되는지도 확인해 주세요.'),p((job.expires_at?'영상 주소는 '+new Date(job.expires_at).toLocaleDateString('ko-KR')+'에 만료돼요. ':'영상 주소는 며칠 뒤 만료돼요. ')+'그 전에 내려받아 두세요.','hint'),reels?p('릴스는 업로드 화면에서 연결된 인스타그램 계정에 게시할 수 있어요. 계정 연결 전이면 영상을 내려받아 인스타그램에서 릴스로 올리고, AI 로 만든 영상이라는 표시를 켜 주세요.','hint'):null,el('div',{class:'row'},shorts?button('쇼츠 업로드하기',()=>mktToUpload(job),'button'):null,reels?button('릴스 업로드하기',()=>mktToUpload(job,'reel'),'button'+(shorts?' secondary':'')):null,el('a',{class:'button'+(shorts?' secondary':''),href:job.video_url,target:'_blank',rel:'noopener noreferrer',download:'daesatu-shorts.mp4'},'영상 내려받기'),reels?button('릴스 게시 글 복사',()=>carCopy(mktReelCaption(job))):null,remove()))}
 else{card.append(p(job.state==='nsfw'?'영상 서비스 검수에서 거절됐어요. 다른 영상으로 만들어 주세요. 안내상 이 경우는 비용이 들지 않아요.':job.state==='failed'?'영상을 만들지 못했어요. 다시 만들어 주세요. 안내상 실패는 비용이 들지 않아요.':'취소된 작업이에요.'),el('div',{class:'row'},remove()))}
 return card}

function marketingStudio(){return videoStudio('shorts')}
/* 인스타그램은 릴스와 캐러셀 가운데 골라서 만든다. */
function instagramStudio(){const m=mktState();const kinds=[['reels','릴스 (세로 영상)'],['carousel','캐러셀 (넘겨 보는 이미지)']];
 const chooser=el('div',{class:'ig-kinds',role:'group','aria-label':'인스타그램 게시물 종류'},...kinds.map(([id,text])=>button(text,()=>{if(m.insta!==id){m.insta=id;render()}},'button'+(m.insta===id?'':' secondary'),{'aria-pressed':String(m.insta===id)})));
 return el('div',{},chooser,m.insta==='carousel'?carouselStudio():videoStudio('reels'))}
function videoStudio(where){const m=mktState();const connected=!!S.status?.features?.video;const status=el('div',{role:'status'});const current=el('div',{});
 const input=el('input',{id:'f-mkt-link',type:'url',inputmode:'url',maxlength:500,value:m.link,placeholder:'https://youtube.com/shorts/…',autocomplete:'off',oninput:e=>{m.link=e.target.value}});
 const chips=el('div',{class:'choice-chips',role:'group','aria-label':'등장 캐릭터'});const paintChips=()=>chips.replaceChildren(...MKT_CHARACTERS.map(([id,text])=>button(text,()=>{m.character=id;paintChips()},'choice-chip',{'aria-pressed':String(m.character===id)})));paintChips();
 const make=button('영상 만들기',run,'button');
 function paintStatus(){make.disabled=!connected||m.busy==='prepare';status.replaceChildren(...(m.busy==='prepare'?[p('영상을 보고 동작을 분석하고 있어요. 1~2분쯤 걸려요. 아직 비용은 들지 않아요.','hint')]:m.error?[el('div',{class:'form-error',role:'alert'},m.error)]:[]))}
 function paintCurrent(){const job=mktJobs().find(j=>j.id===m.focus)||mktJobs().find(j=>j.state!=='completed'&&['submitting',...MKT_RUNNING].includes(j.state));current.replaceChildren(...(job?[mktJob(job,refresh,where)]:[]))}
 function refresh(){paintStatus();paintCurrent()}
 async function run(){if(m.busy)return;m.error='';if(!m.link.trim()){m.error='YouTube 영상 링크를 붙여 넣어 주세요.';paintStatus();return}m.busy='prepare';paintStatus();let made=false;
  try{const r=await api('/api/marketing/prepare',{link:m.link,character:m.character},150000);if(S.mkt!==m||!S.w)return;mktApply(r.marketing);m.focus=r.id;made=true}
  catch(e){m.error=e.message}
  finally{m.busy=''}
  if(S.mkt!==m||!S.w)return;
  if(current.isConnected){refresh();if(made)current.scrollIntoView({block:'start'})}
  else{if(made)feedback('분석이 끝났어요. 영상 만들던 화면에서 비용을 확인해 주세요.');if(MKT_PAGES.includes(S.page))render()}}
 mktRefresh=refresh;
 const form=el('section',{class:'card'},connected?null:el('div',{class:'info-box warning'},'영상 생성 연결 전이라 ‘영상 만들기’가 꺼져 있어요. 운영자가 Higgsfield 키를 서버에 넣으면 켜져요.'),
  el('div',{class:'field'},el('label',{for:'f-mkt-link'},'1. 트렌드 영상 링크 붙여넣기'),input),el('div',{class:'field'},el('label',{},'2. 캐릭터'),chips),make,status,
  p('누르면 영상 주소를 AI(Google Gemini)에 보내 동작을 분석하고, 고른 캐릭터 자료를 영상 서비스(Higgsfield)에 올려 예상 비용을 확인해요. 영상 생성은 비용을 확인한 뒤에 시작해요. 앞 15초의 흐름과 동작만 참고하고, 원본 영상·음원은 가져오지 않아요.','hint'));
 refresh();mktPoll();
 return el('div',{},where==='reels'?heading('인스타 릴스 만들기','트렌드 영상의 흐름과 동작을 대키미·외지몽 릴스로 만들어요. 유튜브 쇼츠와 같은 세로 영상이에요.'):heading('유튜브 쇼츠 만들기','트렌드 영상의 흐름과 동작을 대키미·외지몽 쇼츠로 만들어요.'),form,current,referenceSearch(v=>{m.link=v.url;input.value=v.url;m.error='';paintStatus();form.scrollIntoView({block:'start'});feedback('링크를 넣었어요.')}))}

function marketingResults(){const box=el('div',{},heading('내 마케팅 결과물','마케팅 AI 로 만든 영상이에요. 쇼츠와 릴스에 같은 영상을 쓸 수 있어요. 캐러셀은 저장되지 않아요.'));const list=el('div',{});
 const paint=()=>list.replaceChildren(...(mktJobs().length?mktJobs().map(j=>mktJob(j,paint)):[el('section',{class:'card empty-state'},el('h2',{},'아직 만든 영상이 없어요'),p('트렌드 영상 링크를 붙여 넣어 만들어 보세요.'),button('유튜브 쇼츠 만들기',()=>route('refs'),'button'),button('인스타그램 만들기',()=>route('insta')))]));
 mktRefresh=()=>{paint();const e=mktState().error;if(e)feedback(e,true)};paint();mktPoll();box.append(list);return box}
