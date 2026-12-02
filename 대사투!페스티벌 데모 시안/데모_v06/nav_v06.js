'use strict';
/* 왼쪽 메뉴: 영역(홈 · 축제 기획 AI · SNS 마케팅 AI) 아래에 그 영역의 단계를 순서대로 보여 준다.
   넓은 화면에서는 이 메뉴가 본문 위 단계 표시를 대신하고, 좁은 화면에서는 영역 버튼만 보이고 본문 위 단계 표시를 쓴다.
   단계·잠금·이동은 본문 위 단계 표시(app_v06.js areaHeader, marketing_v06.js mktHeader)와 같은 규칙을 쓴다. */
function navStep(label,hint,n,target,{current=false,done=false,locked=false}={}){
 return button(el('span',{class:'nav-step-text'},el('i',{'aria-hidden':'true'},done&&!current?'✓':String(n)),el('b',{},label),el('small',{},locked?'🔒 앞 단계를 마치면 열려요':hint)),()=>route(target),'nav-step',{'aria-current':current?'step':false,disabled:locked})}
function navLink(label,target,on){return button(label,()=>route(target),'nav-step nav-sub',{'aria-current':on?'page':false})}
function navFlow(){const area=areaOf(S.page);const areaButton=(id,label,go)=>button(label,()=>route(go),'nav-button',{'aria-current':area===id?'page':false});
 const now=stepOf(S.page),max=flowStep();
 const plan=el('div',{class:'nav-steps'},...PLAN_STEPS.map((s,i)=>{const n=i+1;return navStep(s.label,s.hint,n,s.pages[0][0],{current:n===now,done:n<max||(n===4&&flowDone()),locked:n>max})}),navLink('내 기획안','myplans',S.page==='myplans'));
 const steps=mktSteps(),mnow=steps.findIndex(s=>s.pages.some(([id])=>id===S.page))+1;
 const mkt=el('div',{class:'nav-steps'},...steps.flatMap((s,i)=>[navStep(s.label,s.hint,i+1,s.pages[0][0],{current:i+1===mnow}),...(i===1?s.pages.map(([id,label])=>navLink(label,id,id===S.page)):[])]),navLink('내 결과물','mktmine',S.page==='mktmine'));
 return [areaButton('home','홈','home'),el('div',{class:'nav-group'},areaButton('plan','축제 기획 AI',entryPage()),plan),el('div',{class:'nav-group'},areaButton('mkt','SNS 마케팅 AI','mktstart'),mkt)]}
