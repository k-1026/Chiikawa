'use strict';
/* 메뉴: 위쪽(#navigation)은 영역(홈 · 축제 기획 AI · SNS 마케팅 AI · 내 작업), 왼쪽(#lnb)은 고른 영역의 단계, 본문 위에는 지금 위치(경로).
   왼쪽 메뉴와 경로는 넓은 화면에서만 보이고, 좁은 화면은 본문 위 단계 표시(app_v06.js areaHeader, marketing_v06.js mktHeader)를 쓴다.
   단계·잠금·이동 규칙은 본문 위 단계 표시와 같다. 두 영역 모두 앞 단계를 마쳐야 다음 단계가 열리고,
   잠긴 단계를 누르면 붉은 안내가 살짝 흔들리며 잠깐(1.2초) 떴다가 사라진다. 왼쪽 메뉴는 화살표로 접을 수 있고, 영역에 들어올 때마다 다시 펴진다. */
const NAV_AREAS=[['home','홈'],['plan','축제 기획 AI'],['mkt','SNS 마케팅 AI'],['mywork','내 작업']];
/* 축제 기획 AI 본문 위 탭. '새 기획 만들기'는 이름대로 새 기획을 시작한다(저장 안 한 내용이 있으면 newWork 가 먼저 묻는다).
   하던 작업으로 돌아갈 때는 위쪽 '축제 기획 AI' 메뉴나 홈의 '이전 기획 이어하기'를 쓴다. */
function planTabs(page){const list=page==='myplans'||page==='compare';return [['새 기획 만들기',!list,()=>newWork()],['내 기획안',list,'myplans']]}
function navAreas(){const area=areaOf(S.page);return NAV_AREAS.map(([id,label])=>button(label,()=>route(id==='plan'?entryPage():id==='mkt'?'mktstart':id==='mywork'?'mywork':'home'),'nav-button',{'aria-current':area===id?'page':false}))}
const STEP_NOTICE_MS=1200;
/* 잠긴 단계를 눌렀을 때 붉은 작은 안내. */
function stepLocked(msg){feedback(msg,true,STEP_NOTICE_MS,true)}
function planLockMsg(max){return max+'단계 ‘'+PLAN_STEPS[max-1].label+'’부터 마쳐 주세요.'}
function mktLockMsg(max){return max<2?'1단계에서 만들 것을 먼저 골라 주세요.':'2단계에서 먼저 만들어 주세요.'}
function mktStepOf(page){return mktSteps(page).findIndex(s=>s.pages.some(([id])=>id===page))+1}
/* 차례를 건너뛴 화면이면 {page: 돌아갈 화면, msg: 안내}, 아니면 null. */
function stepGate(page){const area=areaOf(page);
 if(area==='plan'){const n=stepOf(page),max=flowStep();if(n>max)return {page:PLAN_STEPS[max-1].pages[0][0],msg:planLockMsg(max)}}
 if(area==='mkt'){const n=mktStepOf(page),max=mktFlowStep();if(n>max)return {page:mktSteps(page)[max-1].pages[0][0],msg:mktLockMsg(max)}}
 return null}
/* 잠겼으면 누를 때 안내만, 열렸으면 그 화면으로. 잠긴 단추도 누를 수 있어야 안내가 뜨므로 disabled 대신 aria-disabled 를 쓴다. */
/* 좁은 화면(760px 이하)에서는 왼쪽 메뉴가 본문 위를 덮으므로, 갈 곳을 고르면 접어서 본문을 보여 준다. */
function narrowScreen(){return typeof matchMedia==='function'&&matchMedia('(max-width: 760px)').matches}
function stepGo(target,lockMsg){return ()=>{if(lockMsg)return stepLocked(lockMsg);if(narrowScreen())S.lnbClosed=true;route(target)}}
const lockAttrs=lockMsg=>lockMsg?{'aria-disabled':'true'}:{};
function navStep(label,hint,n,target,{current=false,done=false,locked=false,lockMsg=''}={}){const why=locked?lockMsg:'';
 return button(el('span',{class:'nav-step-text'},el('i',{'aria-hidden':'true'},done&&!current?'✓':String(n)),el('b',{},label),el('small',{},locked?'🔒 앞 단계를 마치면 열려요':hint)),stepGo(target,why),'nav-step'+(locked?' is-locked':''),{'aria-current':current?'step':false,...lockAttrs(why)})}
function navLink(label,target,on,lockMsg=''){return button(label,stepGo(target,lockMsg),'nav-step nav-sub'+(lockMsg?' is-locked':''),{'aria-current':on?'page':false,...lockAttrs(lockMsg)})}
/* 왼쪽 메뉴 접기·펴기. 다시 그리지 않고 바깥 틀의 class 와 단추만 바꾼다(쓰던 글이 지워지지 않게). */
function lnbSet(closed){S.lnbClosed=closed;$('#layout').classList.toggle('lnb-closed',closed);const b=$('#lnb .lnb-toggle');if(b){b.setAttribute('aria-expanded',String(!closed));b.setAttribute('aria-label',closed?'왼쪽 메뉴 펴기':'왼쪽 메뉴 접기');b.textContent=closed?'›':'‹'}}
/* 영역에 새로 들어오면 펴고, 같은 영역 안에서는 접은 그대로 둔다. */
function navLnbClosed(){const area=areaOf(S.page);if(S.lnbArea!==area){S.lnbArea=area;S.lnbClosed=false}return !!S.lnbClosed}
function lnbToggle(){const closed=!!S.lnbClosed;return button(closed?'›':'‹',()=>lnbSet(!S.lnbClosed),'lnb-toggle',{type:'button','aria-controls':'lnb','aria-expanded':String(!closed),'aria-label':closed?'왼쪽 메뉴 펴기':'왼쪽 메뉴 접기',title:'왼쪽 메뉴 접기·펴기'})}
/* 왼쪽 메뉴에 넣을 것. 홈·모니터링처럼 단계가 없는 곳은 null. */
function navLocal(){const area=areaOf(S.page);
 if(area==='plan'){const now=stepOf(S.page),max=flowStep();
  return [lnbToggle(),el('div',{class:'lnb-title'},'축제 기획 AI'),el('div',{class:'nav-steps'},...PLAN_STEPS.map((s,i)=>{const n=i+1;return navStep(s.label,s.hint,n,s.pages[0][0],{current:n===now,done:n<max||(n===4&&flowDone()),locked:n>max,lockMsg:planLockMsg(max)})})),el('div',{class:'nav-more'},navLink('내 기획안','myplans',S.page==='myplans'))]}
 if(area==='mkt'){const steps=mktSteps(),now=steps.findIndex(s=>s.pages.some(([id])=>id===S.page))+1,max=mktFlowStep(),msg=mktLockMsg(max);
  return [lnbToggle(),el('div',{class:'lnb-title'},'SNS 마케팅 AI'),el('div',{class:'nav-steps'},...steps.flatMap((s,i)=>[navStep(s.label,s.hint,i+1,s.pages[0][0],{current:i+1===now,done:i+1<max&&i+1!==now,locked:i+1>max,lockMsg:msg}),...(i===1?s.pages.map(([id,label])=>navLink(label,id,id===S.page,2>max?msg:'')):[])])),el('div',{class:'nav-more'},navLink('내 결과물','mktmine',S.page==='mktmine'))]}
 return null}
/* 본문 위 경로: "축제 기획 AI › 2단계 조건·기획봇 › 기획봇". 단계에 화면이 여럿이면 지금 화면 이름을 붙인다(단계 이름과 같으면 붙이지 않는다). */
function navCrumb(){const area=areaOf(S.page);if(area!=='plan'&&area!=='mkt')return null;
 const name=area==='plan'?'축제 기획 AI':'SNS 마케팅 AI',steps=area==='plan'?PLAN_STEPS:mktSteps();
 const i=steps.findIndex(s=>s.pages.some(([id])=>id===S.page));const parts=[name];
 if(i<0)parts.push(S.page==='myplans'?'내 기획안':S.page==='compare'?'내 기획안 › 버전 비교':S.page==='mktmine'?'내 결과물':'');
 else{const s=steps[i],page=s.pages.find(([id])=>id===S.page)[1];parts.push((i+1)+'단계 '+s.label);if(s.pages.length>1&&page!==s.label)parts.push(page)}
 return el('nav',{class:'crumb','aria-label':'지금 위치'},parts.filter(Boolean).join(' › '))}
/* 뒤에서 만드는 작업(유튜브 영상·카드뉴스). 다른 화면에 가도 계속 돌고, 화면 아래에 작게 '만드는 중'을 보여 준다.
   끝나면 '완료'(또는 '실패')로 바뀌고, 누르면 그 작업 화면으로 가며 표시가 사라진다.
   끝났을 때 그 작업 화면(page)이 아니면 알림으로도 알려 준다. */
const BG=new Map();
const BG_STATE={running:['⏳','만드는 중'],done:['✅','완료'],failed:['⚠️','실패']};
function bgPaint(){for(const box of BG_SIDES){if(box.isConnected)bgSidePaint(box);else BG_SIDES.delete(box)}const n=$('#bg-work');if(!n)return;n.hidden=!BG.size;
 n.replaceChildren(...[...BG].map(([key,j])=>{const [icon,w]=BG_STATE[j.state],word=j.state==='running'?j.doing:w;
  const text=el('span',{},bgChipText(j));j.chip=text;
  return button(text,()=>{if(j.state==='running'){route(j.page);return}BG.delete(key);bgPaint();route(j.page)},'bg-chip is-'+j.state,{title:j.state==='running'?'그 화면 보기':'눌러서 확인하기'})}))}
function bgStart(key,label,page,doing='만드는 중',opts={}){BG.set(key,{label,page,doing,state:'running',at:opts.since||Date.now(),expect:opts.expect||0,detail:opts.detail||null,progress:opts.progress||null});bgPaint()}
/* 진행률(%). 실제 진행(몇 단계 중 몇 단계)을 알면 그것을, 모르면 예상 시간으로 어림한다(waitBox 와 같은 계산). 예상 시간도 진행도 없으면 '' */
function bgPct(j){if(j.state!=='running'||typeof waitPercent!=='function')return '';const pr=j.progress?j.progress():null;if(!j.expect&&!(pr&&pr.total))return '';
 return waitPercent(Math.max(0,Math.floor((Date.now()-j.at)/1000)),j.expect,pr)+'%'}
function bgChipText(j){const [icon,w]=BG_STATE[j.state],pct=bgPct(j);return icon+' '+j.label+' '+(j.state==='running'?j.doing:w)+(pct?' '+pct:'')}
/* 화면 아래 표시의 %를 1초마다 고친다. 단추는 다시 만들지 않고 글자만 바꾼다(누르는 중에 단추가 사라지지 않게). */
if(typeof setInterval==='function')setInterval(()=>{for(const j of BG.values())if(j.state==='running'&&j.chip?.isConnected){const t=bgChipText(j);if(j.chip.textContent!==t)j.chip.textContent=t}},1000)
function bgEnd(key,done,page,ok=true){page=page||BG.get(key)?.page;const j=BG.get(key),here=S.page===page;if(j){j.state=ok?'done':'failed';if(page)j.page=page;if(here)BG.delete(key)}bgPaint();if(done&&!here)feedback(done,!ok)}   // 지금 그 화면이면 결과가 바로 보이니 표시를 치운다
function bgRunning(key){return BG.get(key)?.state==='running'}
/* 작업 화면 위쪽 '옆에서 만들고 있는 작업': 먼저 시작해 다른 곳에서 돌고 있는 작업의 진행 상태(지난 시간·남은 시간·서비스 상태)를 보여 준다.
   skip 은 지금 화면에서 이미 크게 보이는 작업이다. 작업이 끝나면 완료·실패로 바뀌고, 누르면 그 화면으로 간다. */
const BG_SIDES=new Set();
function bgSide(skip=[]){const box=el('section',{class:'card bg-side','aria-live':'polite'});box.bgSkip=skip;BG_SIDES.add(box);bgSidePaint(box);
 let shown=false;const timer=typeof setInterval==='function'&&setInterval(()=>{if(!box.isConnected){if(shown||!BG_SIDES.has(box))clearInterval(timer);return}shown=true;bgSidePaint(box)},1000);return box}   // 1초마다 지난 시간·남은 시간을 고친다
function bgTime(j){if(j.state!=='running')return '';const s=Math.max(0,Math.floor((Date.now()-j.at)/1000));
 return (s<60?'':Math.floor(s/60)+'분 ')+(s%60)+'초 지났어요'+(typeof waitEstimate==='function'?waitEstimate(s,j.expect,j.progress?j.progress():null):'')}
function bgSidePaint(box){const skip=box.bgSkip||[];const items=[...BG].filter(([key])=>!skip.includes(key));box.hidden=!items.length;
 box.replaceChildren(...(items.length?[el('h2',{class:'bg-side-title'},'옆에서 만들고 있는 작업'),p('먼저 시작한 작업은 뒤에서 계속 돌아요. 그동안 여기서 다른 것을 만들어도 돼요.','hint'),
  ...items.map(([key,j])=>{const [icon,w]=BG_STATE[j.state],word=j.state==='running'?j.doing:w,detail=j.state==='running'&&j.detail?j.detail():'';
   return el('div',{class:'bg-side-item is-'+j.state},el('div',{class:'bg-side-text'},el('strong',{},icon+' '+j.label+' '+word+(bgPct(j)?' '+bgPct(j):'')+(detail?' · '+detail:'')),el('small',{class:'hint'},bgTime(j))),
    button(j.state==='running'?'그 화면 보기':'확인하기',()=>{if(j.state!=='running')BG.delete(key);bgPaint();route(j.page)},'button small secondary'))})]:[]))}
