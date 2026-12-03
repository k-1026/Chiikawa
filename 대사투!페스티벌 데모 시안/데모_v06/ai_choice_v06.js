'use strict';
/* AI 선택: 고르지 않으면 기존 API 만 쓴다(기본값). 작업별 두 줄에서 따로 고른다.
   Claude 는 기획 글, GPT 는 마케팅 문구와 굿즈 시안 이미지를 맡고, 고르지 않은 쪽은 기존 API 가 맡는다.
   선택은 저장하지 않는다. 새로고침·로그아웃하면 해제되어 모르는 사이에 유료로 쓰지 않는다. */
const AIC={picked:[],info:null,loading:null,views:new Set(),open:false,dock:null};
const AI_NAME={claude:'Claude',gpt:'GPT'};
const AI_ROWS=[{id:'claude',label:'기획 글'},{id:'gpt',label:'마케팅·굿즈 이미지'}];
const AI_ROUTES=['/api/chat','/api/chat/edit','/api/plan','/api/plan/narrative','/api/marketing/carousel','/api/goods/design'];
const AI_POLL_MS=3000,AI_MAX_MS=20*60*1000,AI_MAX_DROPS=20;
/* 한 줄을 켜거나 끈다. 순서는 항상 줄 순서(claude, gpt)다. */
function aiSet(list,id,on){return AI_ROWS.map(r=>r.id).filter(x=>x===id?on:list.includes(x))}
function aiSummary(ids,local){return !ids.length?'무료 API':ids.length===AI_ROWS.length?ids.map(id=>AI_NAME[id]).join(' + ')+(local?' (내 구독)':' (유료)'):AI_NAME[ids[0]]+(local?' + API (내 구독 포함)':' + API (유료 포함)')}
/* 내 컴퓨터 전용 구독 연결(서버가 local 로 알려 준다). GPT 는 굿즈 시안 이미지만 맡는다. */
function aiLocal(){return !!AIC.info?.local}
/* 내 구독·계정으로 쓰는가(시뮬레이션). 이때는 유료·기관 비용이라고 보이지 않는다. */
function aiMine(id){return aiLocal()||AIC.info?.options?.find(o=>o.id===id)?.via==='subscription'}
function aiAllMine(ids=AIC.picked){return ids.length>0&&ids.every(aiMine)}
/* 시뮬레이션에서 내 구독·계정으로 쓰면 횟수를 세지 않는다(서버가 unlimited 로 알려 준다). */
function aiCount(info,ids=AIC.picked){return !info?'확인 중':ids.every(id=>info.unlimited?.includes(id))?'횟수 제한 없음':'24시간 안에 남은 횟수 '+info.remaining+' / '+info.limit}
const AI_COMMAND={claude:'Claude Code',gpt:'Codex'};
/* 기획봇 대화·기획안·설명 글은 무료 API 로도 몇 분 걸려서 언제나 서버가 뒤에서 처리하게 한다(화면 대기 시간에 끊기지 않게). */
const AI_LONG=['/api/chat','/api/chat/edit','/api/plan','/api/plan/narrative'];
function aiBody(path,body){if(body===undefined)return body;if(AI_LONG.includes(path))body={...body,background:true};return AIC.picked.length&&AI_ROUTES.includes(path)?{...body,ai:[...AIC.picked]}:body}
function aiKeepUsable(list,info){return info.allowed&&list.every(id=>info.options.some(o=>o.id===id&&o.connected))?list:[]}
function aiForget(){AIC.picked=[];AIC.info=null;AIC.loading=null;AIC.open=false;AIC.dock=null;AIC.views.clear()}
/* 유료 작업은 서버가 뒤에서 처리한다(사이트 연결은 120초에 끊긴다). 끝날 때까지 몇 초마다 확인한다. */
async function aiWait(job,{get=url=>api(url),sleep=ms=>new Promise(r=>setTimeout(r,ms)),now=()=>Date.now(),onProgress=null}={}){
 const started=now();let drops=0;
 for(;;){await sleep(AI_POLL_MS);let state;
  try{state=await get('/api/jobs/'+job);drops=0}
  catch(e){if([401,403,404].includes(e.status))throw e;if(++drops>=AI_MAX_DROPS)throw new Error('작업 결과를 확인하지 못했어요. 새로고침해 결과가 저장됐는지 확인해 주세요.');continue}
  if(state.state==='running'&&state.progress)onProgress?.(state.progress);   // 끝나기 전 진행 상황(예: 먼저 끝난 시안). 작업마다 따로 받아 동시에 돌아도 섞이지 않는다
  if(state.state==='done')return state.result;
  if(state.state==='error'){const e=new Error(state.error);e.status=state.status;throw e}
  if(now()-started>AI_MAX_MS)throw new Error('작업이 너무 오래 걸려 확인을 멈췄어요. 잠시 후 새로고침해 결과가 저장됐는지 확인해 주세요.')}}
/* 유료 작업이 끝난 뒤(성공·실패 모두) 남은 횟수를 다시 읽는다. */
function aiDone(){AIC.info=null;AIC.loading=null;aiLoad().catch(()=>{})}
function aiLoad(){if(AIC.info)return Promise.resolve(AIC.info);AIC.loading||=api('/api/ai/options').then(info=>{AIC.info=info;AIC.picked=aiKeepUsable(AIC.picked,info);aiRepaint();return info}).finally(()=>{AIC.loading=null});return AIC.loading}
function aiRepaint(){for(const view of AIC.views){if(view.node.isConnected){view.shown=true;view.paint()}else if(view.shown)AIC.views.delete(view)}}
function aiPick(id,on){AIC.picked=aiSet(AIC.picked,id,on);aiRepaint();if(id==='gpt'&&typeof S!=='undefined'&&S.page==='goodsdesign'&&typeof render==='function')render()}   // 굿즈 시안 화면은 GPT 선택에 따라 입력칸이 바뀐다
/* 마케팅 문구를 보내는 곳 */
function aiNames(){return AIC.picked.includes('gpt')&&!aiMine('gpt')?'OpenAI GPT':'Google Gemini'}   // 내 ChatGPT 계정은 굿즈 시안 그림에만 쓴다
/* 선택이 바뀔 때마다 화면의 다른 글(보내는 곳 안내 등)도 따라 바꾼다. */
function aiWatch(node,onchange){const view={node,shown:false,paint:onchange};AIC.views.add(view);onchange()}
/* 한 줄: 작업 이름 + [무료 API] [유료 AI]. 쓸 수 없으면 이유를 보여 주고 선택된 것처럼 칠하지 않는다. */
function aiRow({id,label}){
 const info=AIC.info,on=AIC.picked.includes(id);
 if(info?.local&&id==='gpt')label='굿즈 시안 이미지';
 const opt=info?.options.find(o=>o.id===id);
 // 배포 사이트: 기관이 API 키(기관 비용)를 서버에 등록하면 쓴다. 시뮬레이션: 본인 계정(구독)으로 비용 없이 시연한다.
 const link={claude:'Claude 미연결 · 배포 사이트는 기관이 Claude API 키를 등록하면 기관 비용으로 써요. 시뮬레이션에서는 내 Claude 구독으로 무료 시연해요',gpt:'GPT 미연결 · 배포 사이트는 기관이 OpenAI API 키를 등록하면 기관 비용으로 써요. 시뮬레이션에서는 내 ChatGPT 계정으로 굿즈 시안을 무료 시연해요'};
 const off=!info?'확인 중':!opt?.connected?(info.local?AI_COMMAND[id]+' 설치 필요':link[id]):!info.allowed?AI_NAME[id]+' 허용 필요':'';
 const choice=(kind,text,picked,disabled)=>button(text,()=>{aiPick(id,kind==='paid');AIC.dock?.node.querySelector('#ai-opt-'+id+'-'+kind)?.focus()},'ai-seg'+(picked?' on':''),{id:'ai-opt-'+id+'-'+kind,'aria-pressed':String(picked),disabled});
 return el('div',{class:'ai-row',role:'group','aria-label':label},el('span',{class:'ai-row-label'},label),
  el('div',{class:'ai-segs'},choice('free','무료 API',!on,false),choice('paid',AI_NAME[id]+(opt?.via==='subscription'?(id==='gpt'?' (내 계정)':' (내 구독)'):''),on,!!off)),
  ...(off?[p(off,'hint ai-reason')]:[]))}
function aiPanelRows(){
 const info=AIC.info,rows=AI_ROWS.map(aiRow);
 if(!AIC.picked.length)rows.push(p('지금은 무료 API 만 써요.','hint'));
 else if(aiLocal())rows.push(p('이 컴퓨터의 구독 사용 · '+aiCount(info),'hint'),
  p('구독 사용 한도를 함께 써요. GPT 는 굿즈 시안 이미지에만 써요. 캐러셀 문구, 웹 검색, 지침 문서 검색, 첨부 PDF·이미지 읽기, 영상 분석, 굿즈 추천은 무료 API 를 써요.','hint'));
 else rows.push(p((aiAllMine()?AIC.picked.map(id=>id==='claude'?'Claude 는 내 Claude 구독':'GPT 는 내 ChatGPT 계정').join(', ')+'으로 무료 시연(배포 사이트는 기관 API 비용)':AIC.picked.includes('claude')&&aiMine('claude')?'Claude 는 내 Claude 구독으로 무료 시연(배포 사이트는 기관 API 비용)':'유료 API(기관 비용)')+' · '+aiCount(info),'hint'),
  p((info?.options.find(o=>o.id==='gpt')?.via==='subscription'?'GPT 는 내 ChatGPT 계정으로 굿즈 시안 그림에만 무료 시연해요(캐러셀 문구는 무료 API, 배포 사이트는 기관 API 비용).':'GPT 는 캐러셀 문구와 굿즈 시안 이미지에만 써요.')+' 웹 검색, 지침 문서 검색, 첨부 PDF·이미지 읽기, 영상 분석, 굿즈 추천은 무료 API 를 써요.','hint'));
 return rows}
/* 화면 왼쪽 아래의 선택 창. 평소에는 한 줄로 접혀 있고 화살표를 누르면 열린다.
   접혀 있어도 지금 고른 것은 보인다(모르고 유료를 쓰지 않게). */
function aiDock(host){
 if(AIC.dock?.node!==host)AIC.dock={node:host,shown:false,paint(){
  const now=aiSummary(AIC.picked,aiAllMine());
  const toggle=button('AI 선택: '+now+(AIC.open?'  ▼':'  ▲'),()=>{AIC.open=!AIC.open;aiRepaint();host.querySelector('.ai-dock-toggle')?.focus()},'ai-dock-toggle'+(AIC.picked.length?' paid':''),{'aria-expanded':String(AIC.open),'aria-controls':'ai-dock-panel'});
  host.replaceChildren(...(AIC.open?[el('div',{class:'ai-dock-panel',id:'ai-dock-panel',role:'group','aria-label':'AI 선택'},...aiPanelRows())]:[]),toggle)}};
 AIC.views.add(AIC.dock);host.hidden=false;AIC.dock.paint();aiLoad().catch(()=>{})}
function aiDockHide(host){host.hidden=true}
