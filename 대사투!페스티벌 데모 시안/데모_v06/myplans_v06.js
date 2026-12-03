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
 return el('div',{},heading('내 기획안','우리 기관의 기획안을 연도별·버전별로 보관해요. 저장한 버전은 같은 기관이 함께 보고, 임시저장은 담당자만 봐요.'),now,el('div',{class:'plan-find'},search,years,hint),list)}

/* 버전 나란히 비교: 왼쪽은 고른 버전(읽기만), 오른쪽은 다른 버전이나 '지금 작업 중인 내용'.
   오른쪽이 지금 작업 중인 내용이면 그 자리에서 바로 고치고 저장할 수 있다. 달라진 칸에는 '달라짐' 표시와 '왼쪽 내용으로 바꾸기' 단추가 붙는다. */
const CMP_WORK='work';
function startCompare(pl){const vs=pl.versions;if(vs.length<1)return;
 const working=S.w.source?.plan_id===pl.id;   // 이 기획안을 작업 화면에 열어 둔 상태면 오른쪽은 바로 고칠 수 있는 '지금 작업 중'
 const last=vs[vs.length-1];
 S.compare={plan:pl,left:(working?last:vs[vs.length-2]||last).id,right:working?CMP_WORK:last.id,only:true,cache:{}};route('compare')}
function cmpText(v){if(Array.isArray(v))return v.map(r=>Array.isArray(r)?r.join(' | '):r&&typeof r==='object'?Object.values(r).filter(Boolean).join(' — '):String(r??'')).filter(x=>x.trim()).join('\n');return String(v??'').trim()}
function cmpRows(a,b){const tables=S.template.tables||{};const keys=S.template.sections.flatMap(s=>s.fields);
 const narr=[...NARR_BASE,...[a,b].flatMap(x=>(x?.form?.sections||[]).filter(s=>s.custom).map(s=>[s.custom,s.title]))].filter((c,i,all)=>all.findIndex(d=>d[0]===c[0])===i);
 return [...keys.map(k=>({key:k,label:LABELS[k]||k,table:!!tables[k],left:cmpText(a?.[k]),right:cmpText(b?.[k])})),
  ...narr.map(([k,t])=>({key:'narr.'+k,narr:k,label:'설명 글 · '+t,left:cmpText(a?.narr?.[k]),right:cmpText(b?.narr?.[k])}))]}
/* 다른 곳 찾기: 글을 문장(줄) 단위로 나눠('!' 는 '대사투!' 이름에 들어가서 문장 끝으로 보지 않는다) 같은 문장은 같다고 보고, 빠진 문장(del)·새 문장(add)을 찾는다. */
function cmpParts(text){const out=[];for(const line of String(text||'').split(/\n+/)){const ss=line.split(/(?<=[.?。])\s+/).map(x=>x.trim()).filter(Boolean);ss.forEach((x,i)=>out.push({s:x,nl:i===ss.length-1}))}return out}
function cmpDiff(a,b){const A=cmpParts(a),B=cmpParts(b),n=A.length,m=B.length;const L=Array.from({length:n+1},()=>new Array(m+1).fill(0));
 for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)L[i][j]=A[i].s===B[j].s?L[i+1][j+1]+1:Math.max(L[i+1][j],L[i][j+1]);
 const ops=[];let i=0,j=0;while(i<n&&j<m){if(A[i].s===B[j].s){ops.push({t:'same',s:B[j].s,nl:B[j].nl});i++;j++}else if(L[i+1][j]>=L[i][j+1])ops.push({t:'del',...A[i++]});else ops.push({t:'add',...B[j++]})}
 while(i<n)ops.push({t:'del',...A[i++]});while(j<m)ops.push({t:'add',...B[j++]});return ops}
const cmpClip=(t,n)=>{t=String(t).replace(/\s+/g,' ').trim();return t.length>n?t.slice(0,n-1)+'…':t};
/* 한 줄 요약: 짧은 칸은 '이전 → 이후', 긴 글은 바뀐·새·빠진 문장 수와 처음 바뀐 곳. */
function cmpBrief(r){if(!r.left)return '오른쪽에만 있어요: '+cmpClip(r.right,50);if(!r.right)return '왼쪽에만 있어요: '+cmpClip(r.left,50);
 if(r.left.length<=40&&r.right.length<=40&&cmpParts(r.left).length<=1&&cmpParts(r.right).length<=1)return r.left+' → '+r.right;
 const ops=cmpDiff(r.left,r.right);let changed=0,added=0,removed=0,d=0,a=0;const flush=()=>{const c=Math.min(d,a);changed+=c;added+=a-c;removed+=d-c;d=a=0};
 for(const o of ops){if(o.t==='same')flush();else if(o.t==='del')d++;else a++}flush();
 const first=ops.find(o=>o.t==='add')||ops.find(o=>o.t==='del');
 const counts=[changed&&'바뀐 문장 '+changed,added&&'새 문장 '+added,removed&&'빠진 문장 '+removed].filter(Boolean).join(' · ')||'띄어쓰기·줄바꿈만 달라요';
 return counts+(first?' — '+(first.t==='del'&&!ops.some(o=>o.t==='add')?'빠짐: ':'')+cmpClip(first.s,40):'')}
/* 칸 안 표시: 한쪽(side)에서 보이는 문장만 그리고, 다른 문장은 색으로, 같은 문장이 4개 넘게 이어지면 가운데를 접는다. */
function cmpMarked(ops,side){const mine=ops.filter(o=>o.t==='same'||o.t===(side==='left'?'del':'add'));const box=el('div',{class:'cmp-text'});const out=[];
 const piece=o=>[el('span',{class:o.t==='same'?'':o.t==='del'?'cmp-del':'cmp-add'},o.s),o.nl?'\n':' '];
 for(let k=0;k<mine.length;){if(mine[k].t!=='same'){out.push(...piece(mine[k]));k++;continue}let e=k;while(e<mine.length&&mine[e].t==='same')e++;const run=mine.slice(k,e);
  if(run.length>=4){const hidden=run.slice(1,-1);const fold=button('… 같은 문장 '+hidden.length+'개 …',()=>fold.replaceWith(...hidden.flatMap(piece)),'cmp-fold');out.push(...piece(run[0]),fold,' ',...piece(run[run.length-1]))}else out.push(...run.flatMap(piece));k=e}
 box.append(...out);return box}
async function cmpLoad(id){const c=S.compare;if(id===CMP_WORK)return S.w.plan;if(!c.cache[id])c.cache[id]=(await api('/api/plans/view',{version_id:id})).plan;return c.cache[id]}
function cmpName(id){const v=S.compare.plan.versions.find(x=>x.id===id);return id===CMP_WORK?'지금 작업 중인 내용':v?'v'+v.number+(v.state==='saved'?' 저장':' 임시저장')+(v.final?' ★':''):'버전'}
async function cmpSave(box){const plan=JSON.parse(JSON.stringify(S.w.plan||{}));plan.narr=plan.narr||{};
 for(const t of box.querySelectorAll('textarea[data-cmp]')){const k=t.dataset.cmp;if(k.startsWith('narr.'))plan.narr[k.slice(5)]=t.value;else plan[k]=t.value}
 try{S.w=await api('/api/workspace',{plan});S.planDraft=null;feedback('고친 내용을 지금 작업에 저장했어요. 새 버전으로 남기려면 저장을 눌러 주세요.');render()}catch(e){feedback(e.message,true)}}
function compareView(){const c=S.compare;if(!c)return el('div',{},heading('버전 비교','내 기획안에서 비교할 기획안을 골라 주세요.'),button('내 기획안으로',()=>route('myplans'),'button'));
 const working=S.w.source?.plan_id===c.plan.id;
 const options=(chosen,withWork)=>[...(withWork&&working?[el('option',{value:CMP_WORK,selected:chosen===CMP_WORK},'지금 작업 중인 내용 (바로 고칠 수 있어요)')]:[]),...[...c.plan.versions].reverse().map(v=>el('option',{value:v.id,selected:v.id===chosen},cmpName(v.id)+' · '+planDate(v.updated_at)+(v.note?' · '+v.note:'')))];
 const pickL=el('select',{'aria-label':'왼쪽 버전',onchange:e=>{c.left=e.target.value;render()}},...options(c.left,false));
 const pickR=el('select',{'aria-label':'오른쪽 버전',onchange:e=>{c.right=e.target.value;render()}},...options(c.right,true));
 const only=el('label',{class:'check-label'},el('input',{type:'checkbox',checked:c.only,onchange:e=>{c.only=e.target.checked;render()}}),'달라진 칸만 보기');
 const body=el('div',{class:'cmp-body'},p('두 버전을 불러오고 있어요…','hint'));
 const editable=c.right===CMP_WORK&&!!S.w.plan;
 (async()=>{try{const [a,b]=await Promise.all([cmpLoad(c.left),cmpLoad(c.right)]);if(!body.isConnected)return;
  const rows=cmpRows(a,b),shown=rows.filter(r=>!c.only||r.left!==r.right),diff=rows.filter(r=>r.left!==r.right).length;
  const cell=(text)=>text?el('div',{class:'cmp-text'},text):el('div',{class:'cmp-text is-empty'},'비어 있음');
  const changedRows=rows.filter(r=>r.left!==r.right);
  const summary=changedRows.length?el('nav',{class:'card cmp-summary','aria-label':'다른 곳 요약'},el('h2',{},'다른 곳 '+changedRows.length+'군데'),p('누르면 그 칸으로 가요. 왼쪽에만 있는 문장은 빨강, 오른쪽에만 있는 문장은 초록으로 표시해요.','hint'),
   el('ol',{},...changedRows.map(r=>el('li',{},button([el('b',{},r.label),' ',el('span',{},cmpBrief(r))],()=>document.getElementById('cmp-row-'+r.key)?.scrollIntoView({block:'start',behavior:'smooth'}),'cmp-jump'))))):null;
  body.replaceChildren(p(diff?'달라진 칸 '+diff+'개 · 전체 '+rows.length+'칸':'두 버전의 내용이 같아요.','hint cmp-count'),summary,
   el('div',{class:'cmp-grid cmp-head'},el('strong',{},'왼쪽 · '+cmpName(c.left)),el('strong',{},'오른쪽 · '+cmpName(c.right)+(editable?' (고칠 수 있어요)':''))),
   ...shown.map(r=>{const changed=r.left!==r.right;const edit=editable&&!r.table;const ops=changed&&r.left&&r.right?cmpDiff(r.left,r.right):null;
    const box=edit?el('textarea',{'data-cmp':r.narr?'narr.'+r.narr:r.key,'aria-label':r.label+' 고치기',rows:r.narr?10:3,maxlength:r.narr?7000:4000,value:r.right}):ops?cmpMarked(ops,'right'):cell(r.right);
    const back=edit&&changed?button('← 왼쪽 내용으로 바꾸기',()=>{box.value=r.left;box.focus()},'button subtle small'):null;
    /* 고칠 수 있는 칸도 달라진 곳은 먼저 색 표시로 보여 주고, [이 칸 고치기]를 누르면 고치는 칸이 열린다 */
    const right=edit&&ops?el('div',{},cmpMarked(ops,'right'),button('이 칸 고치기',()=>{right.replaceChildren(box,back);box.focus()},'button subtle small cmp-edit')):el('div',{},box,back);
    return el('section',{class:'cmp-row'+(changed?' is-changed':''),id:'cmp-row-'+r.key},el('div',{class:'cmp-label'},el('b',{},r.label),changed?el('span',{class:'pill warn'},'달라짐'):null,r.table&&editable?el('small',{class:'muted'},' 표는 「내용 고치기」에서 고쳐요'):null),
     el('div',{class:'cmp-grid'},ops?cmpMarked(ops,'left'):cell(r.left),right))}),
   editable?el('div',{class:'plan-actions'},el('span',{class:'save-status'},'오른쪽에서 고친 내용은 지금 작업에 저장돼요.'),el('div',{class:'row'},button('고친 내용 저장',()=>cmpSave(body),'button'),button('임시저장(새 버전)',()=>saveVersion('draft'),'button secondary small'),button('저장(새 버전)',()=>saveVersion('saved'),'button secondary small'))):
   el('div',{class:'info-box'},working?'오른쪽에서 「지금 작업 중인 내용」을 고르면 그 자리에서 바로 고칠 수 있어요.':'바로 고치려면 오른쪽 버전을 작업 화면에 열어 주세요. ',!working&&c.right!==CMP_WORK?button(cmpName(c.right)+' 열어서 고치기',async()=>{const v=c.plan.versions.find(x=>x.id===c.right);if(!v)return;await openVersion(v,c.plan.mine);if(S.w.source?.plan_id===c.plan.id){c.right=CMP_WORK;route('compare')}},'button small'):null))}
  catch(e){if(body.isConnected)body.replaceChildren(el('div',{class:'form-error',role:'alert'},e.message))}})();
 return el('div',{},heading('버전 나란히 비교',c.plan.title+' · 두 버전을 양쪽에 띄워 무엇이 바뀌었는지 보고, 오른쪽에서 바로 고쳐요.',[button('← 내 기획안',()=>route('myplans'),'button secondary small')]),
  el('section',{class:'card cmp-pick'},el('div',{class:'cmp-grid'},el('label',{},'왼쪽 (비교 기준)',pickL),el('label',{},'오른쪽',pickR)),only),body)}
