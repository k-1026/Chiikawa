'use strict';
/* 내 작업: 위쪽 메뉴 '내 작업'. 내가 만든 기획안(내가 담당한 것)·굿즈 시안·영상을 최근 순서로 한곳에 모아 보여 준다.
   새 데이터를 만들지 않고 이미 있는 목록(/api/plans, /api/goods/list, 작업공간의 영상 목록)을 모은다.
   여는 곳은 원래 화면(내 기획안·굿즈 시안·내 결과물)이라, 쓰던 방법은 그대로다. 캐러셀은 저장되지 않아 여기에 없다. */
const WORK_KINDS=[['all','전체'],['plan','기획안'],['goods','굿즈 시안'],['video','영상']];
const WORK_ICON={plan:'📄',goods:'🎁',video:'🎬'};
const VIDEO_STATE={ready:'만들기 전',queued:'만드는 중',in_progress:'만드는 중',completed:'완성',failed:'만들지 못함',expired:'기간 지남',running:'만드는 중',submitting:'보내는 중',unknown:'접수 확인 필요'};
/* 아직 저장 안 한 지금 작업. 작업이 없으면 null. */
function currentWork(){if(!hasWork())return null;const src=S.w.source,year=S.w.conditions?.year;
 return {title:(year?year+'년 ':'')+'지금 작업 중인 기획'+(src?' (v'+src.number+'에서 이어 씀)':''),step:flowStep()}}
/* 목록 한 줄씩. at 은 초 단위, 지금 작업은 맨 위. */
function workItems({plans=[],goods=[],jobs=[],motion=[],current=null}){const out=[];
 if(current)out.push({kind:'plan',act:'continue',title:current.title,sub:'기획안 · 저장 전 · '+current.step+'단계 진행 중',at:Infinity});
 for(const pl of plans){if(!pl.mine||!pl.versions?.length)continue;const v=pl.versions.reduce((a,b)=>b.number>a.number?b:a);
  out.push({kind:'plan',act:'open',version:v,title:pl.title+' v'+v.number,sub:'기획안 · '+(v.state==='saved'?'저장':'임시저장')+(v.final?' · ★ 최종 선정본':''),at:Math.max(...pl.versions.map(x=>x.updated_at||0))})}
 for(const g of goods)out.push({kind:'goods',act:'goods',title:'굿즈 시안 · '+(g.item_name||'굿즈'),sub:'굿즈 시안'+(g.selected?' · 선택함':'')+(g.concept?' · '+g.concept:''),at:g.created_at||0});
 for(const j of jobs)out.push({kind:'video',act:'video',job:j,title:'쇼츠·릴스 영상 · '+mktName(j.character)+(j.festival_name?' · '+j.festival_name:''),sub:'영상 · '+(VIDEO_STATE[j.state]||j.state),at:j.at||0});
 for(const j of motion)out.push({kind:'video',act:'motion',job:j,title:'마스코트 챌린지 영상',sub:'영상 · 내 컴퓨터 · '+(VIDEO_STATE[j.state]||j.state),at:j.at||0});
 return out.sort((a,b)=>b.at-a.at)}
function workActions(item,first){const kind=main=>main&&first?'button small':'button secondary small';
 if(item.act==='continue')return [button('이어하기',()=>route(entryPage()),kind(true))];
 if(item.act==='open')return [button(item.version.state==='draft'?'이어서 작성':'열기',()=>openVersion(item.version,true),kind(true)),button('버전 보기',()=>route('myplans'),kind(false))];
 if(item.act==='goods')return [button('보기',()=>route('goodsdesign'),kind(true))];
 const done=item.job.state==='completed'&&item.job.video_url;
 return [button('보기',()=>route(item.act==='motion'?'motion':'mktmine'),kind(true)),...(done?[el('a',{class:'button secondary small',href:item.job.video_url,target:'_blank',rel:'noopener',download:''},'내려받기')]:[])]}
function workRow(item,first){const day=item.at===Infinity?'작업 중':new Date(item.at*1000).toLocaleDateString('ko-KR',{month:'long',day:'numeric'});
 return el('li',{class:'work-row'},el('span',{class:'work-icon','aria-hidden':'true'},WORK_ICON[item.kind]),el('div',{class:'work-text'},el('strong',{},item.title),el('small',{},item.sub)),el('span',{class:'work-day'},day),el('div',{class:'work-actions'},...workActions(item,first)))}
function myWork(){const list=el('div',{},p('내 작업을 불러오고 있어요.')),filter=el('div',{class:'tabs work-filter',role:'tablist','aria-label':'종류'});let items=[];
 const paint=()=>{const kind=S.workFilter||'all',shown=items.filter(i=>kind==='all'||i.kind===kind);
  filter.replaceChildren(...WORK_KINDS.map(([id,label])=>button(label+' '+(id==='all'?items.length:items.filter(i=>i.kind===id).length),()=>{S.workFilter=id;paint()},'tab',{role:'tab','aria-selected':String(id===kind)})));
  if(!items.length){list.replaceChildren(el('section',{class:'card empty-state'},el('h2',{},'아직 만든 것이 없어요'),p('축제 기획이나 SNS 홍보 콘텐츠를 만들면 여기에 모여요.'),el('div',{class:'row'},button('축제 기획 시작하기',()=>route(entryPage()),'button'),button('SNS 마케팅 시작하기',()=>route('mktstart')))));return}
  list.replaceChildren(shown.length?el('ul',{class:'card work-list'},...shown.map((it,i)=>workRow(it,i===0&&it===items[0]))):el('section',{class:'card'},p('이 종류로 만든 것이 아직 없어요.')))};
 Promise.all([api('/api/plans').then(d=>d.plans).catch(()=>[]),api('/api/goods/list').then(d=>d.designs||[]).catch(()=>[]),typeof mktMotionOn==='function'&&mktMotionOn()?api('/api/motion/list',{}).then(d=>d.jobs||[]).catch(()=>[]):[]]).then(([plans,goods,motion])=>{if(!list.isConnected)return;items=workItems({plans,goods,jobs:S.w?.marketing?.jobs||[],motion,current:currentWork()});paint()});
 return el('div',{},heading('내 작업','기획안, 굿즈 시안, 영상을 최근 순서로 모아 봐요. 내가 담당한 것만 보여요. 캐러셀은 저장되지 않아 여기에 없어요.'),filter,list)}
