'use strict';
/* AI 선택: 무료 API(Gemini, 기본값) 또는 Claude·GPT(유료, 둘 다 가능).
   선택은 저장하지 않는다. 새로고침·로그아웃하면 무료 API 로 돌아가 모르는 사이에 유료로 쓰지 않는다. */
const AIC={picked:[],info:null,loading:null,notes:[],views:new Set(),open:false,dock:null};
const AI_NAME={claude:'Claude',gpt:'GPT'};
const AI_ROUTES=['/api/chat','/api/chat/edit','/api/plan','/api/plan/narrative','/api/marketing/carousel'];
const AI_POLL_MS=3000,AI_MAX_MS=20*60*1000,AI_MAX_DROPS=20;
function aiToggle(list,id){if(id==='free')return [];return list.includes(id)?list.filter(x=>x!==id):[...list,id]}
function aiBody(path,body){if(body!==undefined&&AIC.picked.length&&AI_ROUTES.includes(path)){AIC.notes=[];return {...body,ai:[...AIC.picked]}}if(body!==undefined&&AI_ROUTES.includes(path))AIC.notes=[];return body}
function aiKeepUsable(list,info){return info.allowed?list.filter(id=>info.options.some(o=>o.id===id&&o.connected)):[]}
function aiForget(){AIC.picked=[];AIC.info=null;AIC.loading=null;AIC.notes=[];AIC.open=false;AIC.dock=null;AIC.views.clear()}
/* 유료 작업은 서버가 뒤에서 처리한다(사이트 연결은 120초에 끊긴다). 끝날 때까지 몇 초마다 확인한다. */
async function aiWait(job,{get=url=>api(url),sleep=ms=>new Promise(r=>setTimeout(r,ms)),now=()=>Date.now()}={}){
 const started=now();let drops=0;
 for(;;){await sleep(AI_POLL_MS);let state;
  try{state=await get('/api/jobs/'+job);drops=0}
  catch(e){if([401,403,404].includes(e.status))throw e;if(++drops>=AI_MAX_DROPS)throw new Error('작업 결과를 확인하지 못했어요. 새로고침해 결과가 저장됐는지 확인해 주세요.');continue}
  if(state.state==='done')return state.result;
  if(state.state==='error'){const e=new Error(state.error);e.status=state.status;throw e}
  if(now()-started>AI_MAX_MS)throw new Error('작업이 너무 오래 걸려 확인을 멈췄어요. 잠시 후 새로고침해 결과가 저장됐는지 확인해 주세요.')}}
/* 결과를 받은 뒤: 검토 결과를 남기고, 남은 횟수를 다시 읽는다. */
function aiDone(result){if(result&&result.ai_notes){AIC.notes=result.ai_notes;if(AIC.notes.length)AIC.open=true;AIC.info=null;AIC.loading=null;aiRepaint();aiLoad().catch(()=>{})}return result}
function aiLoad(){if(AIC.info)return Promise.resolve(AIC.info);AIC.loading||=api('/api/ai/options').then(info=>{AIC.info=info;AIC.picked=aiKeepUsable(AIC.picked,info);aiRepaint();return info}).finally(()=>{AIC.loading=null});return AIC.loading}
function aiRepaint(){for(const view of AIC.views){if(view.node.isConnected){view.shown=true;view.paint()}else if(view.shown)AIC.views.delete(view)}}
function aiPick(id){AIC.picked=aiToggle(AIC.picked,id);aiRepaint()}
function aiNames(){return AIC.picked.length?AIC.picked.map(id=>AI_NAME[id]).join(' · '):'Google Gemini'}
/* 선택이 바뀔 때마다 화면의 다른 글(보내는 곳 안내 등)도 따라 바꾼다. */
function aiWatch(node,onchange){const view={node,shown:false,paint:onchange};AIC.views.add(view);onchange()}
function aiPanelRows(){
 const info=AIC.info,picked=AIC.picked;
 const choice=(id,label,on,off)=>button((on?'✓ ':'')+label+(off?' · '+off:''),()=>aiPick(id),'button small ai-option'+(on?' on':' secondary'),{'aria-pressed':String(on),disabled:!!off});
 const paid=Object.keys(AI_NAME).map(id=>{const option=info?.options.find(o=>o.id===id);const off=!info?'확인 중':!option?.connected?'연결 안 됨':!info.allowed?'허용 필요':'';return choice(id,AI_NAME[id],picked.includes(id),off)});
 const rows=[el('div',{class:'ai-row'},...paid),el('div',{class:'ai-row'},el('span',{class:'ai-or'},'또는'),choice('free','무료 API (Gemini)',!picked.length,''))];
 if(picked.length===2)rows.push(p(AI_NAME[picked[0]]+'가 쓰고 → '+AI_NAME[picked[1]]+'가 검토한 뒤 '+AI_NAME[picked[0]]+'가 한 번 고쳐요. 검토는 기획안 초안·설명 글·캐러셀 문구에만 해요.','hint'),el('div',{class:'ai-row'},button('역할 바꾸기',()=>{AIC.picked=[picked[1],picked[0]];aiRepaint()},'button secondary small')));
 if(picked.length)rows.push(p('유료 API · 24시간 안에 남은 횟수 '+(info?info.remaining+' / '+info.limit:'확인 중')+' · 웹 검색, 지침 문서 검색, 첨부 PDF·이미지 읽기, 영상 분석은 무료 API 를 써요.','hint'));
 for(const note of AIC.notes)rows.push(el('p',{class:'hint ai-note',role:'status'},'지난 작업: '+note));
 return rows}
/* 화면 왼쪽 아래의 선택 창. 평소에는 한 줄로 접혀 있고 화살표를 누르면 열린다.
   접혀 있어도 지금 고른 것은 보인다(모르고 유료를 쓰지 않게). */
function aiDock(host){
 if(AIC.dock?.node!==host)AIC.dock={node:host,shown:false,paint(){
  const now=AIC.picked.length?AIC.picked.map(id=>AI_NAME[id]).join(' → ')+' (유료)':'무료 API';
  const toggle=button('AI 선택: '+now+(AIC.open?'  ▼':'  ▲'),()=>{AIC.open=!AIC.open;aiRepaint();host.querySelector('.ai-dock-toggle')?.focus()},'ai-dock-toggle'+(AIC.picked.length?' paid':''),{'aria-expanded':String(AIC.open),'aria-controls':'ai-dock-panel'});
  host.replaceChildren(...(AIC.open?[el('div',{class:'ai-dock-panel',id:'ai-dock-panel',role:'group','aria-label':'AI 선택'},...aiPanelRows())]:[]),toggle)}};
 AIC.views.add(AIC.dock);host.hidden=false;AIC.dock.paint();aiLoad().catch(()=>{})}
function aiDockHide(host){host.hidden=true}
