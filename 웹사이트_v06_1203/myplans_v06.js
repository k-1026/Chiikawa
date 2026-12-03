'use strict';
/* 내 기획안: 맨 위 검색 → 연도 버튼(최근 4년, 그 이전은 '이전 연도' 목록) → 고른 연도의 기획안.
   검색은 모든 연도에서 기획안 이름·담당자·처음 작성자·버전 메모를 찾고, 연도 버튼 숫자를 찾은 개수로 바꾼다.
   지금 보던 연도에 결과가 없으면 결과가 있는 가장 최근 연도로 옮긴다. 기획안 카드(planCard)와 버전 동작은 app_v06.js 그대로. */
const PLAN_YEAR_BUTTONS=4;
function planMatch(pl,q){q=String(q||'').trim().toLowerCase();if(!q)return true;return [pl.title,pl.owner_name,pl.author_name,...(pl.versions||[]).map(v=>v.note)].some(x=>String(x||'').toLowerCase().includes(q))}
/* 연도별 [{year,count(찾은 개수),final(최종 선정본이 있는 해)}], 최근 연도부터. */
function planYears(plans,q){return [...new Set(plans.map(pl=>pl.year))].sort((a,b)=>b-a).map(year=>{const mine=plans.filter(pl=>pl.year===year);return {year,count:mine.filter(pl=>planMatch(pl,q)).length,final:mine.some(pl=>pl.versions.some(v=>v.final))}})}
function pickPlanYear(years,want,q){const has=years.find(y=>y.year===want);if(q&&!(has&&has.count)){const first=years.find(y=>y.count);if(first)return first.year}return has?want:years[0].year}
/* 찾은 글자를 <mark> 로 표시한다. */
function markText(text,q){text=String(text??'');q=String(q||'').trim();if(!q)return text;const i=text.toLowerCase().indexOf(q.toLowerCase());if(i<0)return text;return [text.slice(0,i),el('mark',{},text.slice(i,i+q.length)),markText(text.slice(i+q.length),q)]}
function myPlans(){const src=S.w.source;const now=el('section',{class:'card'},el('h2',{},'지금 작업 중인 내용'),p(src?'v'+src.number+(src.state==='saved'?' 저장본에서 이어 작성 중이에요. 저장하면 새 버전이 만들어져요.':' 임시저장을 이어서 작성 중이에요.'):'아직 기획안으로 저장하지 않았어요.'),el('div',{class:'row'},button('임시저장',()=>saveVersion('draft'),'button secondary'),button('저장',()=>saveVersion('saved'),'button'),button('새 기획 만들기',newWork,'button secondary')),el('p',{class:'plan-who'},'저장하려면 조건·기획봇의 조건에 개최 연도가 있어야 하고, 저장(완성본)은 기획안 초안이 있어야 해요.'));
 const search=el('input',{type:'search',class:'plan-search','aria-label':'기획안 찾기',placeholder:'기획안 이름, 담당자, 버전 메모로 찾기',value:S.planQuery||'',oninput:e=>{S.planQuery=e.target.value;if(data)paint()}});
 const years=el('div',{class:'tabs plan-years',role:'tablist','aria-label':'연도'}),hint=el('p',{class:'hint plan-year-hint'}),list=el('div',{},p('기획안 목록을 불러오고 있어요.'));let data=null;
 const paint=()=>{const q=String(S.planQuery||'').trim(),ys=planYears(data.plans,q);
  if(!ys.length){years.replaceChildren();hint.replaceChildren();list.replaceChildren(el('section',{class:'card'},p('저장한 기획안이 아직 없어요.')));return}
  const year=S.planYear=pickPlanYear(ys,S.planYear,q),label=y=>y.year+' ('+y.count+')'+(y.final?' ★':''),main=ys.slice(0,PLAN_YEAR_BUTTONS),old=ys.slice(PLAN_YEAR_BUTTONS);
  years.replaceChildren(...main.map(y=>button(label(y),()=>{S.planYear=y.year;paint()},'tab'+(q&&!y.count?' is-empty':''),{role:'tab','aria-selected':String(y.year===year)})),
   ...(old.length?[el('select',{class:'plan-older'+(old.some(y=>y.year===year)?' is-on':''),'aria-label':'이전 연도',onchange:e=>{if(e.target.value){S.planYear=Number(e.target.value);paint()}}},el('option',{value:''},'이전 연도 ('+old.reduce((n,y)=>n+y.count,0)+')'),...old.map(y=>el('option',{value:String(y.year),selected:y.year===year},label(y))))]:[]));
  const total=ys.reduce((n,y)=>n+y.count,0);hint.replaceChildren(q?'"'+q+'" 찾은 결과 '+total+'개'+(total?'':' · 다른 말로 찾아 보세요'):'가장 최근 연도부터 보여요. ★ 는 최종 선정본이 있는 해예요.');
  const shown=data.plans.filter(pl=>pl.year===year&&planMatch(pl,q));
  if(!shown.length){list.replaceChildren(el('section',{class:'card'},p(q?'이 연도에는 찾은 기획안이 없어요.':'이 연도의 기획안이 없어요.')));return}
  if(!data.people){list.replaceChildren(...shown.map(pl=>planCard(pl,data,q)));return}
  const groups=new Map();for(const pl of shown){const name=(S.status.orgs.find(o=>o.id===pl.org_id)||{}).name||pl.org_id;if(!groups.has(name))groups.set(name,[]);groups.get(name).push(pl)}
  list.replaceChildren(...[...groups].map(([name,items])=>el('div',{},el('h2',{},name),items.map(pl=>planCard(pl,data,q)))))};
 api('/api/plans').then(d=>{if(!list.isConnected)return;data=d;paint()}).catch(e=>list.replaceChildren(p(e.message)));
 return el('div',{},heading('내 기획안',isAgency()?'기관에서 맡긴 기획안과 내가 만든 기획안만 보여요. 최종 선정은 기관 담당자가 해요.':'우리 기관의 기획안을 연도별·버전별로 보관해요. 저장한 버전은 같은 기관이 함께 보고, 임시저장은 담당자만 봐요.'),now,isAgency()?'':agencyPanel(()=>{if(data)paint()}),el('div',{class:'plan-find'},search,years,hint),list)}
