'use strict';
/* 메뉴: 위쪽(#navigation)은 영역(홈 · 축제 기획 AI · SNS 마케팅 AI · 내 작업), 왼쪽(#lnb)은 고른 영역의 단계, 본문 위에는 지금 위치(경로).
   왼쪽 메뉴와 경로는 넓은 화면에서만 보이고, 좁은 화면은 본문 위 단계 표시(app_v06.js areaHeader, marketing_v06.js mktHeader)를 쓴다.
   단계·잠금·이동 규칙은 본문 위 단계 표시와 같다. */
const NAV_AREAS=[['home','홈'],['plan','축제 기획 AI'],['mkt','SNS 마케팅 AI'],['mywork','내 작업']];
function navAreas(){const area=areaOf(S.page);return NAV_AREAS.map(([id,label])=>button(label,()=>route(id==='plan'?entryPage():id==='mkt'?'mktstart':id==='mywork'?'mywork':'home'),'nav-button',{'aria-current':area===id?'page':false}))}
function navStep(label,hint,n,target,{current=false,done=false,locked=false}={}){
 return button(el('span',{class:'nav-step-text'},el('i',{'aria-hidden':'true'},done&&!current?'✓':String(n)),el('b',{},label),el('small',{},locked?'🔒 앞 단계를 마치면 열려요':hint)),()=>route(target),'nav-step',{'aria-current':current?'step':false,disabled:locked})}
function navLink(label,target,on){return button(label,()=>route(target),'nav-step nav-sub',{'aria-current':on?'page':false})}
/* 왼쪽 메뉴에 넣을 것. 홈·모니터링처럼 단계가 없는 곳은 null. */
function navLocal(){const area=areaOf(S.page);
 if(area==='plan'){const now=stepOf(S.page),max=flowStep();
  return [el('div',{class:'lnb-title'},'축제 기획 AI'),el('div',{class:'nav-steps'},...PLAN_STEPS.map((s,i)=>{const n=i+1;return navStep(s.label,s.hint,n,s.pages[0][0],{current:n===now,done:n<max||(n===4&&flowDone()),locked:n>max})})),el('div',{class:'nav-more'},navLink('내 기획안','myplans',S.page==='myplans'))]}
 if(area==='mkt'){const steps=mktSteps(),now=steps.findIndex(s=>s.pages.some(([id])=>id===S.page))+1;
  return [el('div',{class:'lnb-title'},'SNS 마케팅 AI'),el('div',{class:'nav-steps'},...steps.flatMap((s,i)=>[navStep(s.label,s.hint,i+1,s.pages[0][0],{current:i+1===now}),...(i===1?s.pages.map(([id,label])=>navLink(label,id,id===S.page)):[])])),el('div',{class:'nav-more'},navLink('내 결과물','mktmine',S.page==='mktmine'))]}
 return null}
/* 본문 위 경로: "축제 기획 AI › 2단계 조건·기획봇 › 기획봇". 단계에 화면이 여럿이면 지금 화면 이름을 붙인다(단계 이름과 같으면 붙이지 않는다). */
function navCrumb(){const area=areaOf(S.page);if(area!=='plan'&&area!=='mkt')return null;
 const name=area==='plan'?'축제 기획 AI':'SNS 마케팅 AI',steps=area==='plan'?PLAN_STEPS:mktSteps();
 const i=steps.findIndex(s=>s.pages.some(([id])=>id===S.page));const parts=[name];
 if(i<0)parts.push(S.page==='myplans'?'내 기획안':S.page==='mktmine'?'내 결과물':'');
 else{const s=steps[i],page=s.pages.find(([id])=>id===S.page)[1];parts.push((i+1)+'단계 '+s.label);if(s.pages.length>1&&page!==s.label)parts.push(page)}
 return el('nav',{class:'crumb','aria-label':'지금 위치'},parts.filter(Boolean).join(' › '))}
