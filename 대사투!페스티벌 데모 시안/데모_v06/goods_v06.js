'use strict';
// 05. 굿즈 시안: 컨셉으로 시안 이미지를 만들고, 마음에 드는 시안에 맞춘 제작 계획서(md)를 받는다.
const GOODS={items:{},groups:{},designs:[],enabled:false,loaded:false,busy:false,concept:'',item:'keyring',recs:null,recBusy:false,poseMode:'auto',shown:[],who:'both',poseRequest:'',progress:null,started:0,redoing:''};
/* GPT(내 ChatGPT 계정)를 고르면 공식 성체 시트를 참고해 실물 같은 시안을 그린다. 그때만 자세·표정을 글로 적을 수 있다. */
const goodsPhotoMode=()=>AIC.picked.includes('gpt')&&AIC.info?.options?.find(o=>o.id==='gpt')?.via==='subscription';
async function goodsLoad(){try{const d=await api('/api/goods/list');GOODS.items=d.items;GOODS.groups=d.groups||{};GOODS.designs=d.designs;GOODS.enabled=d.enabled;GOODS.loaded=true}catch(e){feedback(e.message,true)}if(S.page==='goodsdesign')render()}
async function goodsMake(){if(GOODS.busy)return;const concept=(GOODS.concept||S.w.plan?.concept||S.w.conditions?.concept||'').trim();if(concept.length<2){feedback('컨셉을 입력해 주세요.',true);return}GOODS.busy=true;GOODS.progress={done:0,total:2};GOODS.started=Date.now();const tick=setInterval(goodsTick,1000);
 if(goodsPhotoMode())AIC.onProgress=p=>{if(p&&p.done>(GOODS.progress?.done||0)){GOODS.progress=p;goodsLoad()}};   // 먼저 끝난 시안부터 보여 준다
 render();try{const made=await api('/api/goods/design',{item:GOODS.item,concept,count:2,who:GOODS.who,pose_mode:GOODS.poseMode,...(goodsPhotoMode()&&GOODS.poseRequest.trim()?{pose_request:GOODS.poseRequest.trim()}:{})},120000);feedback((made.designs||[]).some(x=>x.bg_failed)?'시안을 만들었습니다. 배경 이미지는 이용 한도 때문에 만들지 못해 기본 배경을 썼어요(내일 오전 9시 이후 다시 만들면 달라집니다).':'시안을 만들었습니다.');await goodsLoad()}catch(e){feedback(e.message,true)}finally{AIC.onProgress=null;clearInterval(tick);GOODS.busy=false;GOODS.progress=null;render()}}
/* 진행 표시: 단계와 지난 시간. 1초마다 시간 글자만 바꾼다. */
function goodsElapsed(){return Math.max(0,Math.round((Date.now()-GOODS.started)/1000))}
function goodsTick(){const t=document.getElementById?.('g-progress-time');if(t)t.textContent=goodsElapsed()+'초 지남 · 보통 1~1분 30초'}
/* 기다리는 동안: 대키미·외지몽 달리기. 공식 시트를 참고해 그린 6동작 달리기 그림을 한 칸씩 넘긴다(만화영화 방식). */
function goodsRunner(){return el('div',{class:'run-stage','aria-hidden':'true'},el('div',{class:'run-sky'}),el('div',{class:'run-ground'}),
 el('div',{class:'run-pack'},el('span',{class:'run-frames run-daekimi'},el('img',{src:'assets_v06/run/daekimi_run_sprite.png',alt:''})),el('span',{class:'run-frames run-oejimong'},el('img',{src:'assets_v06/run/oejimong_run_sprite.png',alt:''}))),
 el('span',{class:'run-dust d1'}),el('span',{class:'run-dust d2'}))}
function goodsProgress(){if(!(GOODS.busy||GOODS.redoing)||!goodsPhotoMode())return null;const pr=GOODS.progress||{done:0,total:2};
 const steps=GOODS.redoing&&!GOODS.busy?[el('li',{class:'done'},'공식 시트 확인 ✓'),el('li',{},'이 시안만 다시 만드는 중 (다른 구도)')]:
  [el('li',{class:'done'},'공식 시트 확인 ✓'),el('li',{class:pr.done?'done':''},'그리는 중 · '+pr.done+'/'+pr.total+' 완성'),el('li',{class:pr.done>=pr.total?'done':''},'저장')];
 return el('div',{class:'goods-progress info-box',role:'status'},goodsRunner(),el('ol',{class:'goods-steps'},...steps),el('span',{id:'g-progress-time'},goodsElapsed()+'초 지남 · 보통 1~1분 30초'),GOODS.busy&&pr.done?p('먼저 끝난 시안을 아래에 보여 드렸어요. 나머지도 곧 나와요.','hint'):null)}
/* 실물 시안 한 장만 다시 만든다(같은 조건, 다른 구도). */
async function goodsRedo(d){if(GOODS.busy||GOODS.redoing)return;if(d.selected&&!confirm('선택한 시안이에요. 다시 만들면 새 시안으로 바뀌고 선택이 풀려요. 다시 만들까요?'))return;GOODS.redoing=d.id;GOODS.started=Date.now();const tick=setInterval(goodsTick,1000);render();
 try{await api('/api/goods/design',{item:d.item,concept:d.concept,who:d.who,redo:d.id},120000);feedback('이 시안만 다시 만들었어요.');await goodsLoad()}catch(e){feedback(e.message,true)}finally{clearInterval(tick);GOODS.redoing='';render()}}
async function goodsSelect(d){try{const r=await api('/api/goods/select',{id:d.id,selected:!d.selected},20000);d.selected=r.selected;feedback(r.selected?'이 시안을 선택했습니다. 기획안의 굿즈 파트에 들어갑니다.':'선택을 해제했습니다.')}catch(e){feedback(e.message,true)}render()}
async function goodsRecommend(more=false){const concept=(GOODS.concept||S.w.plan?.concept||S.w.conditions?.concept||'').trim();if(concept.length<2){feedback('컨셉을 먼저 입력해 주세요.',true);return}GOODS.recBusy=true;render();try{const d=await api('/api/goods/recommend',{concept,exclude:more?GOODS.shown:[]},40000);GOODS.shown=d.reset||!more?d.recommendations.map(r=>r.item):[...GOODS.shown,...d.recommendations.map(r=>r.item)];if(d.reset)feedback('모든 종류를 한 번씩 보여드렸어요. 처음부터 다시 추천합니다.');GOODS.recs=d;if(d.recommendations[0])GOODS.item=d.recommendations[0].item}catch(e){feedback(e.message,true)}finally{GOODS.recBusy=false;render()}}
function goodsDownload(r){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([r.markdown],{type:'text/markdown;charset=utf-8'}));a.download=r.filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
async function goodsFile(d,qty,fmt){const r=await fetch('/api/goods/export?fmt='+fmt,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':S.csrf},body:JSON.stringify({id:d.id,quantity:qty})});if(!r.ok){let m='문서를 만들지 못했습니다.';try{m=(await r.json()).error||m}catch{}throw new Error(m)}return r.blob()}
function goodsSave(blob,name){saveFile(blob,name)}
async function goodsPlan(d){const dialog=$('#guide');let pdfUrl='';const qty=el('input',{type:'number',min:1,max:100000,value:500,id:'g-qty'});
  const frame=el('iframe',{class:'goods-pdf',title:'제작 계획서 PDF 미리보기'});const status=p('PDF 미리보기를 만들고 있어요…','hint');
  const preview=async()=>{status.textContent='PDF 미리보기를 만들고 있어요…';status.className='hint';try{const blob=await goodsFile(d,qty.value,'pdf');if(pdfUrl)URL.revokeObjectURL(pdfUrl);pdfUrl=URL.createObjectURL(blob);frame.src=pdfUrl+'#view=FitH';status.textContent='아래 버튼으로 파일을 내려받을 수 있어요.'}catch(e){status.textContent=e.message;status.className='form-error'}};
  const dl=(fmt,label,ext)=>button(label,async()=>{try{goodsSave(await goodsFile(d,qty.value,fmt),'제작계획서_'+d.item_name+'.'+ext);feedback(label+' 파일을 준비했어요.')}catch(e){feedback(e.message,true)}},'button');
  const md=button('md 파일',async()=>{try{const r=await api('/api/goods/plan',{id:d.id,quantity:qty.value},40000);goodsDownload(r)}catch(e){feedback(e.message,true)}},'button secondary');
  dialog.classList.add('goods-dialog');dialog.addEventListener('close',()=>{saveForget();if(pdfUrl)URL.revokeObjectURL(pdfUrl);dialog.classList.remove('goods-dialog')},{once:true});
  dialog.replaceChildren(el('div',{class:'guide-head'},el('h2',{id:'guide-title'},d.item_name+' 제작 계획서'),button('닫기',()=>dialog.close(),'button secondary')),
    el('div',{class:'field'},el('label',{for:'g-qty'},'제작 수량'),qty,button('이 수량으로 다시 만들기',preview,'button secondary small')),
    status,frame,
    el('div',{class:'goods-downloads'},el('strong',{},'파일로 내려받기'),el('div',{class:'row'},dl('pdf','PDF','pdf'),dl('docx','Word','docx'),dl('hwpx','한글(.hwpx)','hwpx'),md),p('한글 파일은 .hwpx 형식입니다(그림은 PDF·Word에만 들어갑니다). 한글에서 열었을 때 서식이 어긋나면 PDF를 기준으로 확인해 주세요.','hint')));
  dialog.showModal();preview()}
function goodsDesign(){
  if(!GOODS.loaded)goodsLoad();
  const concept=GOODS.concept||S.w.plan?.concept||S.w.conditions?.concept||'';
  const artist=p('','hint');
  aiWatch(artist,()=>{artist.textContent=AIC.picked.includes('gpt')?'배경 그림: GPT(유료). 누르면 컨셉으로 만든 지시문을 OpenAI 에 보내요. 몇 분 걸릴 수 있어요.':'배경 그림: 기존 이미지 API. 왼쪽 아래 AI 선택에서 GPT 를 고르면 GPT 로 만들어요.'});
  const top=heading('굿즈 시안','축제 컨셉에 맞춘 굿즈 시안 이미지를 만들고, 마음에 드는 시안의 제작 계획서를 받아요.');
  const form=el('form',{class:'card'},
    el('div',{class:'field'},el('label',{for:'g-item'},'굿즈 종류'),el('select',{id:'g-item',onchange:e=>GOODS.item=e.target.value},...[['신규 후보 (추천 대상)',(GOODS.groups||{}).new||[]],['기본 품목',(GOODS.groups||{}).basic||Object.keys(GOODS.items)]].map(([label,keys])=>el('optgroup',{label},...keys.filter(k=>GOODS.items[k]).map(k=>el('option',{value:k,selected:k===GOODS.item},GOODS.items[k])))))),
    el('div',{class:'field'},el('label',{for:'g-who'},'캐릭터'),el('select',{id:'g-who',onchange:e=>GOODS.who=e.target.value},...[['both','대키미 + 외지몽'],['daekimi','대키미'],['oejimong','외지몽']].map(([k,v])=>el('option',{value:k,selected:k===GOODS.who},v)))),
    goodsPhotoMode()?null:el('div',{class:'field'},el('label',{for:'g-pose'},'포즈·표정'),el('select',{id:'g-pose',onchange:e=>GOODS.poseMode=e.target.value},...[['auto','올해 추천 포즈 (공식 표정·자세에서 매년 다르게)'],['default','기본 포즈 (공식 대표 이미지)']].map(([k,v])=>el('option',{value:k,selected:k===GOODS.poseMode},v))),p('생김새와 색은 공식 원본 그대로이고, 포즈·표정만 공식 표정·자세 시트의 승인된 그림에서 골라 올해 다르게 씁니다. 이미 쓴 포즈는 피합니다.','hint')),
    goodsPhotoMode()?el('div',{class:'field'},el('label',{for:'g-pose-request'},'자세·표정 요청 (GPT · 실물 시안)'),el('textarea',{id:'g-pose-request',maxlength:200,rows:2,placeholder:'예) 대키미는 윙크하며 손 흔들기, 외지몽은 두 팔 들고 신나게 웃기',value:GOODS.poseRequest,oninput:e=>GOODS.poseRequest=e.target.value}),p('공식 성체 디자인 시트를 참고해 생김새는 그대로 두고 자세·표정만 바꿔 실제 상품 사진처럼 만들어요. 비워 두면 컨셉에 맞게 정해요. 외지몽의 말은 표준어로만 넣어요.','hint')):null,
    el('div',{class:'field'},el('label',{for:'g-concept'},'컨셉'),el('textarea',{id:'g-concept',maxlength:300,rows:3,placeholder:'예) 우주 정거장에서 만나는 대구 사투리 파티',value:concept,oninput:e=>GOODS.concept=e.target.value})),
    el('div',{class:'field'},el('div',{class:'row'},button(GOODS.recBusy?'추천을 고르는 중…':'굿즈 종류 추천받기',()=>goodsRecommend(false),'button secondary',{disabled:GOODS.recBusy}),GOODS.recs?button('🔄',()=>goodsRecommend(true),'button secondary goods-refresh',{disabled:GOODS.recBusy,title:'다른 굿즈로 다시 추천','aria-label':'다른 굿즈로 다시 추천'}):null),GOODS.recs?el('div',{class:'goods-recs'},...GOODS.recs.recommendations.map((r,i)=>el('button',{type:'button',class:'goods-rec'+(r.item===GOODS.item?' on':''),onclick:()=>{GOODS.item=r.item;render()}},el('strong',{},(i+1)+'. '+r.name+' · '+(r.yoy||'신규')),el('small',{},'컨셉 연결: '+(r.conn||r.reason)),el('small',{},'제작 전 확인: '+(r.check||'업체 확인 필요'))))):null,GOODS.recs?p((GOODS.recs.by==='ai'?'AI가 컨셉과 조건을 보고 고른 후보예요. ':'컨셉 키워드로 고른 후보예요(AI 연결 시 더 정교해져요). ')+'팀 규칙: 고정 8종과 다른 새 품목 후보 5종 중 사람이 2종을 골라요. 눌러서 선택하세요.','hint'):null),
    artist,
    el('button',{type:'submit',class:'button',disabled:GOODS.busy||!GOODS.enabled},GOODS.busy?'시안을 만드는 중…'+(goodsPhotoMode()?' (실물 시안 2장 동시에 · 보통 1~1분 30초)':AIC.picked.includes('gpt')?' (GPT 는 몇 분 걸릴 수 있어요)':' (약 30초)'):'시안 2장 만들기'),
    goodsProgress(),
    GOODS.enabled?null:p('시안 이미지 서비스가 아직 연결되지 않았습니다. 운영자의 서비스 설정 후 이용할 수 있습니다.','hint'),
    p('시안은 공식 캐릭터 원본 이미지를 그대로 사용하고, 배경·제품 사진만 AI가 만듭니다. 인쇄용 고해상도 파일은 디자이너가 원본으로 다시 정리해야 해요.','hint'));
  form.addEventListener('submit',e=>{e.preventDefault();goodsMake()});
  const grid=el('div',{class:'goods-grid'});
  if(!GOODS.designs.length)grid.append(p(GOODS.loaded?'아직 만든 시안이 없습니다.':'불러오는 중…','hint'));
  for(const d of GOODS.designs)grid.append(el('figure',{class:'card goods-card'+(d.selected?' selected':'')},el('img',{src:'/api/goods/image?id='+d.id,alt:d.item_name+' 시안 · '+d.concept,loading:'lazy'}),el('figcaption',{},el('strong',{},d.item_name),el('small',{},d.concept),el('small',{},'포즈: '+((d.pose_names&&d.pose_names.length)?d.pose_names.join(' + '):'기본 포즈'))),el('div',{class:'row'},button(d.selected?'✓ 선택됨 (해제)':'이 시안 선택',()=>goodsSelect(d),d.selected?'button small':'button secondary small'),button('제작 계획서 보기',()=>goodsPlan(d),'button secondary small'),d.photo&&goodsPhotoMode()?button(GOODS.redoing===d.id?'다시 만드는 중… (보통 1분 안팎)':'이 시안만 다시 만들기',()=>goodsRedo(d),'button secondary small',{disabled:!!GOODS.redoing||GOODS.busy}):null)));
  return el('div',{},top,el('div',{class:'stack'},form,grid));
}

// 축제 기획안: 요약본(A4 1~2쪽)과 본문을 따로 PDF로 미리 보고, PDF·Word·한글로 내려받는다.
async function planDoc(part){
  const dialog=$('#guide');let pdfUrl='';const label=part==='summary'?'요약본 (A4 1~2쪽)':'본문';
  const fields=S.planDraft||S.w.plan;if(!fields){feedback('먼저 기획안을 작성해 주세요.',true);return}
  const get=fmt=>planFile(fmt,{fields,part});
  const frame=el('iframe',{class:'goods-pdf',title:'기획안 PDF 미리보기'});const status=p('PDF 미리보기를 만들고 있어요…','hint');
  /* 알림창(#notice)은 이 창 뒤에 가려지므로 진행 상황과 오류는 창 안에 쓴다. */
  const note=p('','hint');note.setAttribute('role','status');const say=(m,bad)=>{note.textContent=m;note.className=bad?'form-error':'hint'};
  const preview=async()=>{status.textContent='처음 만들 때는 1분 넘게 걸릴 수 있어요. 한 번 만들면 내용이 바뀌기 전까지 빨리 열려요.';const waiting=waitBox('PDF 미리보기를 준비하고 있어요');status.after(waiting);frame.hidden=true;try{const {blob,saved}=await get('pdf');if(pdfUrl)URL.revokeObjectURL(pdfUrl);pdfUrl=URL.createObjectURL(blob);frame.src=pdfUrl+'#view=FitH';status.textContent=(saved?'저장해 둔 미리보기를 열었어요. ':'')+(S.planDraft?'저장하지 않은 편집 내용을 기준으로 보여줍니다. 아래 버튼으로 내려받을 수 있어요.':'아래 버튼으로 파일을 내려받을 수 있어요.');status.className='hint'}catch(e){status.textContent=e.message;status.className='form-error'}finally{waiting.remove();frame.hidden=false}};
  const dl=(fmt,text,ext)=>button(text,async()=>{say(text+' 파일을 준비하고 있어요…');saveForget();const done=waitOverlayIn(dialog,text+' 파일을 준비하고 있어요');try{const {blob}=await get(fmt);goodsSave(blob,'대사투_기획안_'+(part==='summary'?'요약본':'본문')+'.'+ext);say(text+' 파일을 준비했어요.')}catch(e){say(e.message,true)}finally{done()}},'button');
  dialog.classList.add('goods-dialog');dialog.addEventListener('close',()=>{saveForget();if(pdfUrl)URL.revokeObjectURL(pdfUrl);dialog.classList.remove('goods-dialog')},{once:true});
  dialog.replaceChildren(el('div',{class:'guide-head'},el('h2',{id:'guide-title'},'축제 기획안 · '+label),button('닫기',()=>dialog.close(),'button secondary')),
    el('div',{class:'row'},button(part==='summary'?'본문 보기':'요약본 보기',()=>{dialog.close();planDoc(part==='summary'?'full':'summary')},'button secondary small')),
    status,frame,
    el('div',{class:'goods-downloads'},el('strong',{},'파일로 내려받기'),el('div',{class:'row'},dl('pdf','PDF','pdf'),dl('docx','Word','docx'),dl('hwpx','한글(.hwpx)','hwpx')),note,p('한글 파일은 .hwpx 형식입니다. 한글에서 열었을 때 서식이 어긋나면 PDF를 기준으로 확인해 주세요.','hint')));
  dialog.showModal();preview()}
