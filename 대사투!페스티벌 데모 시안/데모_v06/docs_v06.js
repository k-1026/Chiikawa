/* 만든 기획안 파일을 이 브라우저에 저장해 두고 다시 쓴다.
   열 때마다 서버에 저장본의 지문을 보내고, 내용이 그대로면 서버는 파일을 다시 만들지도 보내지도 않는다.
   저장본은 계정별로 나누고 로그아웃하면 지운다(공용 컴퓨터 대비). */
const DOC_WAIT='파일을 준비하고 있어요. 처음 만들 때는 1분 넘게 걸릴 수 있어요. 이 화면을 닫지 마세요.';
const DOC={disk:null,memory:new Map(),pending:new Map(),turn:0};
function docDisk(){
 if(DOC.disk)return DOC.disk;
 const open=()=>new Promise((ok,no)=>{const r=indexedDB.open('daesatu-docs',1);r.onupgradeneeded=()=>r.result.createObjectStore('files');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
 const run=async(mode,act)=>{const db=await open();try{return await new Promise((ok,no)=>{const tx=db.transaction('files',mode);const r=act(tx.objectStore('files'));tx.oncomplete=()=>ok(r.result);tx.onerror=tx.onabort=()=>no(tx.error)})}finally{db.close()}};
 return DOC.disk={get:k=>run('readonly',s=>s.get(k)),set:(k,v)=>run('readwrite',s=>s.put(v,k)),keys:()=>run('readonly',s=>s.getAllKeys()),del:k=>run('readwrite',s=>s.delete(k))};
}
async function docDrop(keep){
 for(const k of [...DOC.memory.keys()])if(!keep(k))DOC.memory.delete(k);
 try{const disk=docDisk();for(const k of await disk.keys())if(!keep(String(k)))await disk.del(k)}catch{}
}
function docForget(){DOC.turn++;DOC.pending.clear();return docDrop(()=>false)}
/* 돌려주는 값: {blob, saved}. saved 가 true 면 저장해 둔 파일이다. */
function planFile(fmt,body){
 const owner=String(S.user?.id??'')+'|';
 const slot=owner+[body.final?'final':'draft',body.part||'full',fmt].join('|');
 const same=slot+JSON.stringify(body);
 if(DOC.pending.has(same))return DOC.pending.get(same);
 const turn=DOC.turn;
 const work=(async()=>{
  await docDrop(k=>k.startsWith(owner));
  let kept=DOC.memory.get(slot);
  if(!kept)try{kept=await docDisk().get(slot)}catch{}
  const send=()=>fetch('/api/export?fmt='+fmt,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':S.csrf},body:JSON.stringify(kept?{...body,have:kept.key}:body)});
  let r=await send();
  /* Vercel 은 120초가 지나면 연결을 끊는다(502·504). 서버는 계속 만들어 보관하므로 다시 요청해 이어서 받는다. */
  for(let again=0;again<2&&(r.status===502||r.status===504)&&turn===DOC.turn;again++)r=await send();
  if(!r.ok){let m='문서를 만들지 못했습니다. 잠시 후 다시 시도해 주세요.';try{m=(await r.json()).error||m}catch{}throw new Error(m)}
  if(kept&&r.headers.get('x-doc-same')==='1'){if(turn===DOC.turn)DOC.memory.set(slot,kept);return {blob:kept.blob,saved:true}}
  const blob=await r.blob(),key=r.headers.get('x-doc-key');
  if(key&&turn===DOC.turn){DOC.memory.set(slot,{key,blob});try{await docDisk().set(slot,{key,blob})}catch{}}
  return {blob,saved:false};
 })().finally(()=>{if(DOC.pending.get(same)===work)DOC.pending.delete(same)});
 DOC.pending.set(same,work);
 return work;
}

/* 브라우저가 파일을 실제로 저장했는지는 알 수 없다. 저장을 한 번 시도하고, 직접 누르는 링크를 남긴다.
   파일을 오래 기다린 뒤의 자동 저장은 브라우저가 막을 수 있다. */
const SAVE={url:''};
function saveForget(){document.getElementById('save-ready')?.remove();if(SAVE.url)URL.revokeObjectURL(SAVE.url);SAVE.url=''}
function saveFile(blob,name){
 saveForget();SAVE.url=URL.createObjectURL(blob);
 const link={href:SAVE.url,download:name};
 const auto=el('a',link);document.body.append(auto);auto.click();auto.remove();
 /* 열려 있는 창 뒤의 내용은 누를 수 없어서, 창이 열려 있으면 창 안에 붙인다. */
 const dialog=document.getElementById('guide');const inside=!!dialog?.open;
 const box=el('div',{id:'save-ready',class:'save-ready'+(inside?'':' floating'),role:'status'},
  el('span',{},name+' 파일이 준비됐어요. 저장이 안 됐으면 눌러 주세요.'),
  el('div',{class:'row'},el('a',{class:'button small',...link},'파일 저장'),button('닫기',saveForget,'button secondary small')));
 ((inside&&(dialog.querySelector('.goods-downloads')||dialog))||document.body).append(box);
}

/* 오래 걸리는 작업의 기다림 표시(배포 사이트·시뮬레이션 공용): 달리는 대키미·외지몽, 원형 진행률(%), 지난 시간.
   진행률은 실제 진행(done/total)을 알면 그것을 쓰고, 모르면 예상 시간(expect, 초)으로 어림한다. 끝나기 전에는 95% 를 넘지 않는다.
   달리는 동안 가끔 한 명이 뒤처지거나 넘어져 화면 밖으로 사라졌다가 다시 따라온다. */
function waitPercent(elapsed,expect,progress){
 if(progress&&progress.total>0)return Math.round(100*Math.min(1,Math.max(0,progress.done/progress.total)));
 if(!(elapsed>0))return 0;
 return Math.min(95,Math.round(95*(1-Math.exp(-1.2*elapsed/Math.max(1,expect||60)))))}
function runnerStage(){return el('div',{class:'run-stage','aria-hidden':'true'},el('div',{class:'run-sky'}),el('div',{class:'run-ground'}),
 el('div',{class:'run-pack'},el('span',{class:'run-frames run-daekimi'},el('img',{src:'assets_v06/run/daekimi_run_sprite.png',alt:''})),el('span',{class:'run-frames run-oejimong'},el('img',{src:'assets_v06/run/oejimong_run_sprite.png',alt:''})),
  el('span',{class:'run-ship'},el('img',{class:'ride',src:'assets_v06/run/oejimong_ship_ride.png',alt:''}),el('img',{class:'empty',src:'assets_v06/run/oejimong_ship_empty.png',alt:''}))),
 el('span',{class:'run-dust d1'}),el('span',{class:'run-dust d2'}))}
const RUN_EVENTS=['lag','trip'];
const RUN_SLOTS={back:30,front:56};   // 자리(%): 오른쪽으로 달리므로 오른쪽이 앞
const RUN_MS=3800;
function runnerCalm(){try{return !!matchMedia('(prefers-reduced-motion: reduce)').matches}catch(e){return false}}
function runnerNode(stage,who){return stage.querySelectorAll('.run-'+who)[0]}
/* 순서(뒤, 앞)대로 자리를 정한다. */
function runnerPlace(stage,order){const back=runnerNode(stage,order[0]),front=runnerNode(stage,order[1]);if(!back||!front)return;stage._order=order;back.style.left=RUN_SLOTS.back+'%';front.style.left=RUN_SLOTS.front+'%'}
/* 한 명을 골라 뒤처지게(lag) 하거나 넘어지게(trip) 한다. 그 사람이 앞에 있었으면 뒷사람이 추월해 앞서고,
   사건을 겪은 사람은 화면 밖으로 밀려났다가 빠르게 달려와 뒤에 붙는다. 움직임 줄이기 설정이면 하지 않는다. */
function runnerMishap(stage,rand=Math.random){if(runnerCalm()||stage._busy)return null;
 const who=rand()<0.5?'daekimi':'oejimong',event=RUN_EVENTS[rand()<0.5?0:1];
 const other=who==='daekimi'?'oejimong':'daekimi',order=stage._order||['daekimi','oejimong'];
 const me=runnerNode(stage,who),them=runnerNode(stage,other);if(!me||!them)return null;
 const wasFront=order[1]===who,from=wasFront?RUN_SLOTS.front:RUN_SLOTS.back;
 // 외지몽은 뒤처지면 우주선을 타고 앞질러 가서 내린다 → 끝나면 외지몽이 앞
 const ship=who==='oejimong'&&event==='lag',next=ship?[other,who]:[who,other];
 stage._busy=true;runnerPlace(stage,next);me.classList.add('is-'+event);
 if(ship)runnerShip(stage,me,them,from,wasFront?RUN_SLOTS.back:RUN_SLOTS.front);else runnerMove(stage,me,them,event,from,wasFront);
 return {who,event,leader:next[1],...(ship?{ship:true}:{})}}
function runnerRecover(stage){stage._busy=false;for(const n of stage.querySelectorAll('.run-frames'))for(const c of ['is-lag','is-trip','is-down','is-tired','is-sprint'])n.classList.remove(c);
 for(const n of stage.querySelectorAll('.run-ship'))for(const c of ['is-flying','is-empty'])n.classList.remove(c)}
/* 실제 움직임(Web Animations). 자리는 이미 새 순서로 바꿨고, 옛 자리에서 출발하는 것처럼 보이게 transform 으로 옮긴다. */
function runnerMove(stage,me,them,event,from,wasFront){
 if(typeof me.animate!=='function')return;
 const W=stage.clientWidth||600,px=pct=>pct*W/100,dx0=px(from-RUN_SLOTS.back),off=-px(RUN_SLOTS.back)-180;
 const at=(f,ms)=>setTimeout(f,ms),cls=(n,c,on)=>n.classList[on?'add':'remove'](c);
 // 화면 밖(off)에서 잠깐 머물렀다가 빠르게 달려 들어온다. 흐리게 하지 않는다(화면 밖이라 안 보일 뿐).
 const sprintBack=[{transform:`translateX(${off}px)`,offset:.74,easing:'cubic-bezier(.12,.85,.3,1)'},{transform:'translateX(0)',offset:1}];
 const frames=event==='trip'?[
   {transform:`translateX(${dx0}px)`,offset:0},
   {transform:`translateX(${dx0+6}px) translateY(-8px) rotate(14deg)`,offset:.07},          // 발이 걸려 휘청
   {transform:`translateX(${dx0+16}px) translateY(12px) rotate(82deg)`,offset:.15,easing:'ease-out'},   // 앞으로 꽈당
   {transform:`translateX(${dx0+12}px) translateY(12px) rotate(80deg)`,offset:.3},           // 잠깐 엎어져 있음
   {transform:`translateX(${off}px) translateY(12px) rotate(80deg)`,offset:.6,easing:'ease-in'},   // 바닥이 흘러가 뒤로 밀려남
   ...sprintBack]:[
   {transform:`translateX(${dx0}px)`,offset:0,easing:'ease-in'},
   {transform:`translateX(${dx0-30}px)`,offset:.22,easing:'ease-in'},                         // 다리가 느려지며 서서히 처짐
   {transform:`translateX(${dx0-120}px)`,offset:.42,easing:'ease-in'},
   {transform:`translateX(${off}px)`,offset:.6},                                               // 화면 밖으로
   ...sprintBack];
 me.animate(frames,{duration:RUN_MS,fill:'none'});
 if(event==='trip'){at(()=>cls(me,'is-down',true),RUN_MS*.07);at(()=>cls(me,'is-down',false),RUN_MS*.73)}else{cls(me,'is-tired',true);at(()=>cls(me,'is-tired',false),RUN_MS*.6)}
 at(()=>cls(me,'is-sprint',true),RUN_MS*.73);at(()=>cls(me,'is-sprint',false),RUN_MS);
 if(wasFront){const back=-px(RUN_SLOTS.front-RUN_SLOTS.back);   // 뒤에 있던 사람이 추월해 앞으로
  them.animate([{transform:`translateX(${back}px)`,offset:0},{transform:`translateX(${back}px)`,offset:.12,easing:'ease-in-out'},{transform:'translateX(0)',offset:.55}],{duration:RUN_MS,fill:'none'});
  at(()=>cls(them,'is-sprint',true),RUN_MS*.12);at(()=>cls(them,'is-sprint',false),RUN_MS*.55)}
 at(()=>runnerRecover(stage),RUN_MS)}
/* 외지몽 우주선 복귀: 서서히 처져 화면 밖 → 우주선을 타고 쌩 날아와 대키미를 지나쳐 앞에서 멈춤 → 폴짝 내림(우주선은 위로 떠남)
   → 앞에서 서서히 처지며 대키미와 같은 속도가 되어 앞자리에 선다. 대키미는 그동안 앞으로 나갔다가 다시 뒷자리로. */
const SHIP_MS=5600,SHIP_LAND=82,SHIP_W=118;   // 착지 지점(가운데, %)·우주선 너비(px, CSS 와 같게)
function runnerShip(stage,me,them,fromMe,fromThem){
 const ship=stage.querySelectorAll('.run-ship')[0];
 if(typeof me.animate!=='function'||!ship||typeof ship.animate!=='function')return setTimeout(()=>runnerRecover(stage),SHIP_MS);
 const W=stage.clientWidth||600,px=pct=>pct*W/100,at=(f,ms)=>setTimeout(f,ms),cls=(n,c,on)=>n.classList[on?'add':'remove'](c);
 const half=(me.offsetWidth||60)/2;   // 외지몽 가운데가 착지 지점, 우주선 가운데도 같은 곳에서 멈춘다
 const F=RUN_SLOTS.front,B=RUN_SLOTS.back,d0=px(fromMe-F),off=-px(F)-180,land=px(SHIP_LAND-F)-half,hover=px(SHIP_LAND)-SHIP_W/2;
 me.animate([
  {transform:`translateX(${d0}px)`,offset:0,easing:'ease-in'},
  {transform:`translateX(${d0-30}px)`,offset:.09,easing:'ease-in'},               // 다리가 느려지며 처짐
  {transform:`translateX(${d0-120}px)`,offset:.2,easing:'ease-in'},
  {transform:`translateX(${off}px)`,offset:.36},                                 // 화면 밖
  {transform:`translateX(${off}px)`,offset:.545},
  {transform:`translateX(${land-24}px) translateY(-44px)`,offset:.55},           // 우주선에서 나옴
  {transform:`translateX(${land-12}px) translateY(-70px)`,offset:.575,easing:'ease-in'},   // 폴짝
  {transform:`translateX(${land}px) translateY(0)`,offset:.6,easing:'cubic-bezier(.25,.6,.35,1)'},   // 앞에서 착지
  {transform:'translateX(0)',offset:1}],{duration:SHIP_MS});                       // 서서히 처져 대키미와 속도를 맞춘다
 const fly=ship.animate([
  {transform:'translate(-240px,12px)',offset:0},{transform:'translate(-240px,12px)',offset:.36,easing:'cubic-bezier(.12,.85,.3,1)'},
  {transform:`translate(${hover}px,8px) rotate(-6deg)`,offset:.52},             // 쌩 지나쳐 앞에서 멈춤
  {transform:`translate(${hover}px,2px)`,offset:.56},{transform:`translate(${hover}px,8px)`,offset:.6,easing:'ease-in'},
  {transform:`translate(${hover+W*.5}px,-210px) rotate(-14deg)`,offset:.74},{transform:`translate(${hover+W*.5}px,-210px)`,offset:1}],{duration:SHIP_MS});
 const t0=px(fromThem-B),ahead=px(F-B);   // 대키미: 앞이 비면 앞으로 나갔다가, 외지몽이 앞에 내리면 다시 뒷자리로
 them.animate([{transform:`translateX(${t0}px)`,offset:0},{transform:`translateX(${t0}px)`,offset:.1,easing:'ease-in-out'},
  {transform:`translateX(${ahead}px)`,offset:.4},{transform:`translateX(${ahead}px)`,offset:.6,easing:'ease-in-out'},{transform:'translateX(0)',offset:1}],{duration:SHIP_MS});
 cls(me,'is-tired',true);
 // 그림 바꾸기는 움직임이 실제로 시작된 뒤에 맞춘다(탭이 뒤에 있으면 움직임 시작이 늦어져 '빈 우주선'이 먼저 보이던 문제)
 const go=f=>((fly&&fly.ready)||Promise.resolve()).then(f,f);
 go(()=>{at(()=>cls(me,'is-tired',false),SHIP_MS*.36);
  at(()=>cls(ship,'is-flying',true),SHIP_MS*.36);at(()=>cls(ship,'is-empty',true),SHIP_MS*.55);at(()=>{cls(ship,'is-flying',false);cls(ship,'is-empty',false)},SHIP_MS*.74);
  at(()=>runnerRecover(stage),SHIP_MS)})}
function runnerLoop(stage,alive){runnerPlace(stage,['daekimi','oejimong']);const next=()=>setTimeout(()=>{if(!alive())return;runnerMishap(stage);next()},6000+Math.random()*6000);next()}
/* ── 결승선: 기다림이 끝나 결과가 나오면, 달리던 자리 그대로 약 2초 동안 'FINISH!' 결승 테이프가 다가오고
   대키미·외지몽 중 한 명(각각 50%, 달리던 순서와 상관없음)이 먼저 지나가 테이프를 끊는다. 이긴 아이는 글로 보여 준다.
   결과 화면은 그 밑에 이미 그려져 있고, 결승 장면은 그 위에 잠깐 떠 있다가 사라진다(누를 수 없음).
   3초도 안 걸린 짧은 작업, 다른 화면으로 간 경우, 같은 작업을 다시 그린 경우(15초마다 새로 그리는 화면), 오류가 뜬 경우에는 보여 주지 않는다. */
const RUN_NAMES={daekimi:'대키미',oejimong:'외지몽'};
const FINISH_MS=2200,FINISH_MIN=3000,FINISH_AT=78;   // 보여 주는 시간·최소 기다림(ms)·결승선 자리(%)
function runnerWinner(rand=Math.random){return rand()<0.5?'daekimi':'oejimong'}
function runnerWinText(who){return RUN_NAMES[who]+' 승리!'}
function waitShouldFinish(s){return !!(s&&s.elapsed>=FINISH_MIN&&s.sameView&&!s.redrawn&&s.visible&&!s.alert)}
function finishStage(order,winner){
 const tape=el('div',{class:'run-tape'},el('span',{class:'run-tape-flag'},'FINISH!'),el('span',{class:'run-tape-line top'}),el('span',{class:'run-tape-line bottom'}));
 const runner=(who,i)=>{const n=el('span',{class:'run-frames run-'+who+(who===winner?' is-win':' is-lose')},el('img',{src:'assets_v06/run/'+who+'_run_sprite.png',alt:''}));n.style.left=(i?RUN_SLOTS.front:RUN_SLOTS.back)+'%';return n};
 return el('div',{class:'run-stage run-finish'},el('div',{class:'run-sky'}),el('div',{class:'run-ground'}),tape,el('div',{class:'run-pack'},...order.map(runner)),
  el('div',{class:'run-win',role:'status'},runnerWinText(winner)))}
/* 결승 장면 틀기(브라우저에서만). rect = 사라진 달리기 칸이 있던 자리(화면 좌표), host = 그 칸이 들어 있던 곳(창 안이면 그 창) */
function finishPlay(rect,order,host,rand=Math.random){
 const winner=runnerWinner(rand),loser=winner==='daekimi'?'oejimong':'daekimi',g=finishStage(order,winner),W=rect.width;
 if(host===document.body){g.style.left=rect.left+'px';g.style.top=rect.top+'px'}
 else{const h=host.getBoundingClientRect();g.style.position='absolute';g.style.left=(rect.left-h.left-host.clientLeft+host.scrollLeft)+'px';g.style.top=(rect.top-h.top-host.clientTop+host.scrollTop)+'px'}
 g.style.width=W+'px';g.style.height=rect.height+'px';host.append(g);
 const tape=g.querySelector('.run-tape'),win=g.querySelector('.run-win'),me=g.querySelector('.run-'+winner),them=g.querySelector('.run-'+loser);
 const done=()=>{g.classList.add('is-out');setTimeout(()=>g.remove(),350)};
 if(runnerCalm()||typeof me.animate!=='function'){tape.classList.add('is-broken');win.classList.add('is-on');setTimeout(done,FINISH_MS);return winner}
 const line=W*FINISH_AT/100,x0=me.offsetLeft,mw=me.offsetWidth||60,dx=W*1.1-x0,y0=them.offsetLeft,tw=them.offsetWidth||60;
 tape.animate([{transform:`translateX(${W*(100-FINISH_AT)/100+20}px)`},{transform:'translateX(0)'}],{duration:700,easing:'ease-out',fill:'backwards'});
 const START=450,RUN=1100;me.classList.add('is-sprint');
 me.animate([{transform:'translateX(0)'},{transform:`translateX(${dx}px)`}],{duration:RUN,delay:START,easing:'linear',fill:'forwards'});      // 이긴 아이: 쌩 달려 결승선을 지나 화면 밖으로
 them.animate([{transform:'translateX(0)'},{transform:`translateX(${Math.max(0,line-tw-10-y0)}px)`}],{duration:RUN+500,delay:START,easing:'ease-out',fill:'forwards'});   // 진 아이: 결승선 바로 앞까지
 const cross=START+RUN*Math.min(1,Math.max(0,(line-(x0+mw*.8))/dx));   // 이긴 아이 코끝이 결승선에 닿는 때
 setTimeout(()=>{tape.classList.add('is-broken');win.classList.add('is-on')},cross);
 setTimeout(done,FINISH_MS);return winner}
/* 기다림 표시를 지켜보다가 사라지면(결과로 바뀌면) 결승 장면을 띄운다 */
const WAITS=new Set();let waitWatch=null;
function waitTrack(node,stage,since){
 if(typeof MutationObserver==='undefined'||typeof document==='undefined'||!document.body||typeof requestAnimationFrame!=='function')return;
 const w={node,stage,since,rect:null,host:null,view:location.hash,at:0};WAITS.add(w);
 const look=()=>{if(!WAITS.has(w)||!node.isConnected)return;const r=stage.getBoundingClientRect();if(r.width&&r.height){w.rect=r;w.host=stage.closest('dialog[open]')||document.body;w.view=location.hash;w.at=Date.now()}requestAnimationFrame(look)};
 requestAnimationFrame(look);
 if(waitWatch)return;
 waitWatch=new MutationObserver(()=>{for(const x of [...WAITS]){if(x.node.isConnected)continue;WAITS.delete(x);waitEnded(x)}});
 waitWatch.observe(document.body,{childList:true,subtree:true})}
function waitEnded(w){if(w.node._noFinish)return;   // 사용자가 대기 화면만 닫음(작업은 계속) → 결승 아님
 const r=w.rect,live=[...WAITS].filter(x=>x.node.isConnected);
 const alert=!!r&&[...document.querySelectorAll('[role=alert],.error')].some(a=>{const b=a.getBoundingClientRect();return b.width&&b.bottom>r.top-40&&b.top<r.bottom+240&&b.right>r.left&&b.left<r.right});
 const s={elapsed:Date.now()-w.since,sameView:location.hash===w.view,redrawn:live.some(x=>x.since===w.since),
  visible:!!r&&document.visibilityState!=='hidden'&&Date.now()-w.at<1500&&r.bottom>0&&r.top<innerHeight&&(w.host===document.body||w.host.isConnected&&w.host.open),alert};
 if(!waitShouldFinish(s))return;
 finishPlay(r,w.stage._order||['daekimi','oejimong'],w.host)}
function waitBox(text,since=Date.now(),opts={}){
 const stage=runnerStage(),num=el('span',{class:'wait-ring-num'},'0%');
 const ring=el('div',{class:'wait-ring',role:'progressbar','aria-valuemin':'0','aria-valuemax':'100','aria-valuenow':'0','aria-label':'진행률'},num);
 const time=el('p',{class:'hint','aria-hidden':'true'});
 const node=el('div',{class:'wait-box'},stage,el('div',{class:'wait-row'},ring,el('div',{class:'wait-text'},el('strong',{role:'status'},text),time,el('p',{class:'hint'},'새로고침하거나 창을 닫지 마세요.'))));
 const tick=()=>{const s=Math.max(0,Math.floor((Date.now()-since)/1000));const pct=waitPercent(s,opts.expect,opts.progress?opts.progress():null);
  time.textContent=(s<60?'':Math.floor(s/60)+'분 ')+(s%60)+'초 지났어요'+waitEstimate(s,opts.expect,opts.progress?opts.progress():null);
  num.textContent=pct+'%';ring.setAttribute('aria-valuenow',pct);ring.style.setProperty('--p',pct)};
 let shown=false;tick();const timer=setInterval(()=>{if(node.isConnected){shown=true;tick()}else if(shown||Date.now()-since>600000)clearInterval(timer)},1000);
 runnerLoop(stage,()=>node.isConnected||(!shown&&Date.now()-since<600000));
 waitTrack(node,stage,since);
 return node;
}
/* 예상 시간 안내: '보통 약 N · 남은 시간 약 M'. 실제 진행(몇 개 중 몇 개)을 알면 지금까지 속도로 남은 시간을 다시 잰다. */
function waitEstimate(s,expect,progress){if(!expect)return '';
 const frac=progress&&progress.total?Math.min(1,progress.done/progress.total):0;
 let left=frac>0&&s>=10?s*(1-frac)/frac:expect-s;left=Math.round(Math.max(0,left)/5)*5;
 return ' · 보통 '+waitLabel(expect)+(left>=5?' · 남은 시간 '+waitLabel(left):' · 곧 끝나요')}
function waitLabel(sec){return sec<60?'약 '+sec+'초':sec%60?'약 '+Math.floor(sec/60)+'분 '+(sec%60)+'초':'약 '+sec/60+'분'}
/* 화면을 덮는 대기 표시. 돌려주는 함수를 부르면 사라진다. 응답이 늦어도 빠져나갈 수 있게 닫기 버튼을 둔다(작업은 계속된다). */
function waitOverlay(text){return waitOverlayIn(document.body,text)}
function waitOverlayIn(host,text){const box=waitBox(text);const node=el('div',{class:'wait-overlay'},box);box.append(button('대기 화면 닫기 (파일 준비는 계속돼요)',()=>{box._noFinish=true;node.remove()},'button secondary small'));host.append(node);return ()=>node.remove()}
