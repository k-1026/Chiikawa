/* 휴대폰 접속 막기: 공공기관·축제 기획 업체의 업무용 서비스라 휴대폰에서는 안내 화면만 보여 준다.
   태블릿과 컴퓨터는 그대로 쓴다(컴퓨터에서 창을 좁게 써도 막지 않는다). 화면 폭이 아니라 기기 종류로 가린다.
   브라우저가 알려 주는 값(userAgentData.mobile)이 있으면 그것을, 없으면 사용자 에이전트 글자를 본다. */
function isPhone(nav=navigator){const d=nav&&nav.userAgentData;if(d&&typeof d.mobile==='boolean')return d.mobile;
 return /iPhone|iPod|Windows Phone|Android.+Mobile|Mobile.+Firefox|Opera Mini/i.test(String(nav&&nav.userAgent||''))}
function phoneScreen(){$('#sidebar').hidden=true;$('#lnb').hidden=true;$('#layout').classList.add('public');$('#session-info').replaceChildren();
 const main=$('#main');main.setAttribute('aria-busy','false');
 main.replaceChildren(el('section',{class:'card phone-block'},el('h1',{},'컴퓨터에서 접속해 주세요'),
  p('대사투! 페스티벌은 공공기관과 축제 기획 업체가 쓰는 업무용 서비스라 휴대폰에서는 쓸 수 없어요.'),
  p('PC·노트북이나 태블릿에서 아래 주소로 접속해 주세요.','hint'),el('p',{class:'phone-address'},location.origin)))}

/* ===== C3 유리 디자인 (원본: design_lab/glass_index_c3.html) ===== */
/* C3 가드: 화면(브라우저)이 있을 때만 돈다. 테스트처럼 화면 없이 읽을 때는 아무것도 하지 않는다 */
if(typeof window!=='undefined'&&typeof document!=='undefined'&&typeof MutationObserver!=='undefined'){
/* C3 유리: 판·단추를 골라 유리 표시를 붙이고, 테의 반짝임·모서리 빛점·안쪽 윤기만 마우스를 따라오게 한다(뒤의 색은 제자리).
   마우스를 멈추면 그 자리에 멈추고, 화면 밖으로 나가면 제자리로 천천히 돌아간다. '동작 줄이기'면 따라오지 않는다. */
(()=>{if(window.__c3)return;window.__c3=1;
 const KINDS=[['panel','.card,.lnb,.home-hero,dialog,.ai-dock-panel,.plan-actions,.goods-card,.mo-jobs'],['inner','.cond-group,.cond-fixed'],
  ['step','.nav-step'],['pill','.button,.nav-button,.choice-chip,.ai-dock-toggle,.cond-q,.cond-remain,.lnb-toggle'],['seg','#navigation,.area-tabs,.ig-kinds,.choice-chips']];
 const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const on=el=>{const c=el.getAttribute('aria-current');return !!(c&&c!=='false')||el.getAttribute('aria-pressed')==='true'||el.getAttribute('aria-selected')==='true'};
 const set=(el,c,v)=>{if(el.classList.contains(c)!==v)el.classList.toggle(c,v)};
 const items=new Map(),seen=new Set();
 /* 테 부분의 굴절(실험 페이지 그대로): 단추 가장자리에서 뒤에 비치는 것이 볼록 렌즈처럼 휘어 보인다(크롬). 크기마다 한 번만 만든다 */
 const LENS=(()=>{const ok=/Chrome\//.test(navigator.userAgent),NS='http://www.w3.org/2000/svg',made=new Map();let svg=null,n=0;
  function map(W,H,R,bev){const k=Math.min(1,220/Math.max(W,H)),w=Math.round(W*k),h=Math.round(H*k),c=document.createElement('canvas');c.width=w;c.height=h;
   const g=c.getContext('2d'),img=g.createImageData(w,h),d=img.data;
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){const x=(i+.5)/k,y=(j+.5)/k,px=x-Math.min(Math.max(x,R),W-R),py=y-Math.min(Math.max(y,R),H-R);let nx=0,ny=0,dist;
    if(px&&py){const l=Math.hypot(px,py);dist=R-l;nx=px/l;ny=py/l}else{const dx=Math.min(x,W-x),dy=Math.min(y,H-y);if(dx<dy){dist=dx;nx=x<W/2?-1:1}else{dist=dy;ny=y<H/2?-1:1}}
    const t=Math.max(0,1-Math.max(0,dist)/bev),m=Math.sqrt(1-(1-t)*(1-t)),o=(j*w+i)*4;
    d[o]=Math.round(255*(.5-nx*m*.5));d[o+1]=Math.round(255*(.5-ny*m*.5));d[o+2]=128;d[o+3]=255}
   g.putImageData(img,0,0);return c.toDataURL()}
  function id(W,H,R,bev){const key=W+'x'+H+'x'+R;if(made.has(key))return made.get(key);
   if(!svg){svg=document.createElementNS(NS,'svg');svg.setAttribute('width','0');svg.setAttribute('height','0');svg.setAttribute('aria-hidden','true');svg.style.cssText='position:absolute;width:0;height:0';document.body.append(svg)}
   const f=document.createElementNS(NS,'filter'),i='c3lens'+(n++);f.id=i;['filterUnits','primitiveUnits'].forEach(a=>f.setAttribute(a,'userSpaceOnUse'));
   f.setAttribute('color-interpolation-filters','sRGB');f.setAttribute('x',0);f.setAttribute('y',0);f.setAttribute('width',W);f.setAttribute('height',H);
   f.innerHTML=`<feImage href="${map(W,H,R,bev)}" x="0" y="0" width="${W}" height="${H}" preserveAspectRatio="none" result="m"/><feDisplacementMap in="SourceGraphic" in2="m" scale="${bev*2.2}" xChannelSelector="R" yChannelSelector="G"/>`;
   svg.append(f);made.set(key,i);return i}
  function apply(el){const W=el.offsetWidth,H=el.offsetHeight;if(!W||!H)return;const R=Math.min(W/2,H/2),bev=6,v=`url(#${id(W,H,R,bev)}) blur(2px)`;
   if(el.style.backdropFilter!==v){el.style.setProperty('backdrop-filter',v);el.style.setProperty('-webkit-backdrop-filter',v)}}
  const ro=ok?new ResizeObserver(es=>es.forEach(e=>apply(e.target))):null,on=new WeakSet();
  return {watch(el){if(!ok||on.has(el))return;on.add(el);ro.observe(el)}}})();
 const io=new IntersectionObserver(es=>es.forEach(e=>e.isIntersecting?seen.add(e.target):seen.delete(e.target)));
 function tag(el,kind){
  if(kind==='seg'&&!el.querySelector(':scope>.c3-rim')){const r=document.createElement('i');r.className='c3-rim';r.setAttribute('aria-hidden','true');el.append(r)}
  if(kind==='pill'||kind==='seg')LENS.watch(el);
  if(!items.has(el)){if(kind==='seg')set(el,'c3-segbg',true);else{set(el,'c3-g',true);set(el,'c3-'+kind,true);if(getComputedStyle(el).position==='static')set(el,'c3-rel',true)}
   items.set(el,{a:310,sx:30,sy:20,kind});io.observe(el)}
  if(kind==='seg')return;set(el,'c3-on',on(el));
  if(kind==='pill')set(el,'c3-primary',el.matches('.button')&&!el.matches('.secondary,.subtle,.ghost,.link'))}
 function scan(){for(const [k,s] of KINDS)document.querySelectorAll(s).forEach(el=>{if(!el.closest('#lg-svg'))tag(el,k)});
  for(const el of items.keys())if(!el.isConnected){items.delete(el);seen.delete(el);io.unobserve(el)}}
 let q=0;new MutationObserver(()=>{if(!q)q=requestAnimationFrame(()=>{q=0;scan();kick()})})
  .observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['aria-current','aria-pressed','aria-selected','open','hidden']});
 scan();
 if(still)return;
 /* 반짝임은 마우스를 따라가지 않고 혼자 천천히 돈다(한 바퀴 TURN초). 모든 판·단추가 같은 빛을 받는 것처럼 같이 돈다.
    화면에 보이는 것만 움직이고, 탭이 가려지면 쉰다. 너무 자주 칠하지 않게 초당 30번까지만 */
 const TURN=24,STEP=1000/30;let run=0,last=0;
 const rad=a=>a*Math.PI/180;
 const edge=a=>{const x=Math.sin(rad(a)),y=-Math.cos(rad(a)),k=48.5/Math.max(Math.abs(x),Math.abs(y));return [50+x*k,50+y*k]};
 function kick(){if(!run)run=requestAnimationFrame(frame)}
 function frame(now){run=0;if(document.hidden)return;
  if(now-last>=STEP){last=now;const a=310+(now/1000)*(360/TURN)%360,ang=((a-310)%360).toFixed(1)+'deg';
   const [x1,y1]=edge(a),[x2,y2]=edge(a+180);
   for(const el of seen){const it=items.get(el);if(!it)continue;const s=el.style;s.setProperty('--ang',ang);
    if(it.kind==='panel'){s.setProperty('--h1x',x1.toFixed(1)+'%');s.setProperty('--h1y',y1.toFixed(1)+'%');s.setProperty('--h2x',x2.toFixed(1)+'%');s.setProperty('--h2y',y2.toFixed(1)+'%')}}}
  kick()}
 document.addEventListener('visibilitychange',kick);kick();
})();
/* ── 로고 밑 대키미·외지몽 영상 ─────────────────────────────────────────────
   영상 두 개를 이어서 튼다: intro(한 번) → idle(대기 화면에서 계속 반복).
   · intro: 두 아이가 영상 양 끝에서 걸어 들어와 손 흔들고 앉는다
   · idle : 앉아서 눈 깜빡이며 기다린다. 첫 장면이 intro 끝 장면과 같아서 바로 이어 붙이고, 끝 장면도 첫 장면과 같아 반복 이음매가 안 보인다
   새로고침하거나 홈에 다시 들어오면 intro 부터. 홈에 머무는 동안은 idle 이 이어진다. 다른 화면으로 가면 멈춘다.
   '동작 줄이기'면 idle 첫 장면에 멈춰 있다.
   영상을 바꿀 때는 HERO_CFG 의 주소만 고친다. 배경은 흰색(사이트 바탕과 이어짐), idle 첫·끝 장면은 intro 끝 장면과 같게 만든다. */
const HERO_CFG={intro:'assets_v06/hero_intro.mp4',idle:'assets_v06/hero_idle.mp4'};
const HERO=(()=>{const C=HERO_CFG,still=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const P={wrap:null,a:null,b:null,mode:'',away:true,tok:0};
 const mk=(src,loop)=>{const v=document.createElement('video');v.className='c3-hero-video';v.src=src;v.muted=true;v.defaultMuted=true;v.playsInline=true;v.loop=loop;v.preload='auto';
  v.disablePictureInPicture=true;['muted','playsinline'].forEach(a=>v.setAttribute(a,''));v.setAttribute('aria-hidden','true');v.setAttribute('tabindex','-1');return v};
 const play=v=>{const p=v.play();p&&p.catch(()=>{})};
 const show=v=>{P.a.classList.toggle('c3-on',v===P.a);P.b.classList.toggle('c3-on',v===P.b)};
 function toIdle(){if(P.mode!=='intro')return;P.mode='idle';const b=P.b,tok=P.tok;b.currentTime=0;play(b);
  const go=()=>{if(tok===P.tok&&P.mode==='idle')show(b)};                       // idle 첫 장면이 그려진 뒤에 바꿔 끼운다(빈 장면 없이)
  if(b.requestVideoFrameCallback)b.requestVideoFrameCallback(go);else b.addEventListener('playing',go,{once:true})}
 function build(){P.wrap=document.createElement('div');P.wrap.className='c3-hero-player';P.a=mk(C.intro,false);P.b=mk(C.idle,true);P.wrap.append(P.a,P.b);
  P.a.addEventListener('ended',toIdle)}
 function restart(){P.tok++;P.mode='intro';P.b.pause();P.b.currentTime=0;P.a.currentTime=0;show(P.a);play(P.a)}
 function mount(slot){if(!P.wrap)build();slot.append(P.wrap);
  if(still){P.mode='still';P.a.pause();P.b.pause();P.b.currentTime=0;show(P.b);return}
  if(P.away){P.away=false;restart()}else play(P.mode==='idle'?P.b:P.a)}
 const page=()=>(location.hash.slice(1)||'home').split(/[?/&]/)[0];
 addEventListener('hashchange',()=>{if(page()!=='home'&&P.wrap){P.away=true;P.a.pause();P.b.pause()}});
 return {mount,get wrap(){return P.wrap},get debug(){return P}}})();
/* 캐릭터 무대: 첫 화면이 그려질 때마다 유리판 앞에 붙인다(화면을 다시 그려도 다시 붙음) */
(()=>{const P='assets_v06/poses/';
 const CAST=[['oejimong_02',6,170,-4],['daekimi_01',18,195,3],['oejimong_06',30,160,-2],['daekimi_11',44,185,2],['oejimong_05',58,175,-3],['daekimi_10',71,180,4],['oejimong_08',84,165,-2],['daekimi_02',95,150,3]];
 function stage(){const s=document.createElement('div');s.className='c3-stage';s.setAttribute('aria-hidden','true');
  for(const [n,left,h,t] of CAST){const i=new Image();i.src=P+n+'.png';i.alt='';i.className='c3-ch';i.style.left=left+'%';i.style.height=h+'px';i.style.setProperty('--tilt',t+'deg');i.style.marginLeft=(-h*.45)+'px';s.append(i)}
  return s}
 function buddy(card,n){if(card.querySelector('.c3-buddy'))return;const i=new Image();i.src=P+n+'.png';i.alt='';i.className='c3-buddy';i.setAttribute('aria-hidden','true');card.classList.add('c3-has-buddy');card.append(i)}
 /* 큰 제목·설명은 유리판 바로 밑으로 옮기고, 원래 자리는 대키미·외지몽 영상 자리로 비워 둔다 */
 function head(h){const t=h.querySelector(':scope>h1');if(!t)return;const d=t.nextElementSibling&&t.nextElementSibling.tagName==='P'?t.nextElementSibling:null;
  const box=document.createElement('div');box.className='c3-head';box.append(t);if(d)box.append(d);
  const slot=document.createElement('div');slot.className='c3-video-slot';slot.setAttribute('aria-hidden','true');
  const logo=h.querySelector(':scope>.hero-logo');(logo||h.firstElementChild).after(slot);h.after(box)}
 function place(){const h=document.querySelector('.home-hero');if(h){head(h);const sl=h.querySelector('.c3-video-slot');if(sl&&!sl.contains(HERO.wrap))HERO.mount(sl)}  /* 뒤에서 빼꼼 보던 캐릭터 줄은 영상으로 대신해서 뺐다 */
  /* 기능 카드 위 대키미·외지몽 스티커는 뺐다(사용자 요청). 다시 넣으려면 buddy(카드,'daekimi_04') */}
 let q=0;new MutationObserver(()=>{if(!q)q=requestAnimationFrame(()=>{q=0;place()})}).observe(document.body,{subtree:true,childList:true});place()})();
/* 고르기 묶음: 하나만 고르는 한 줄 묶음이면 민트 손잡이가 고른 칸으로 미끄러진다.
   미끄러지는 동안 손잡이는 색이 빠진 맑은 유리 렌즈가 되어 살짝 커지고(글씨를 비추며 지나감), 도착하면 튕기듯 멈추고 다시 색이 찬다.
   누르면 화면 전체를 새로 그리는 묶음(예: 새 기획 만들기 / 내 기획안)도 직전 자리를 기억해 두었다가 거기서부터 미끄러진다.
   여러 줄이거나 여러 개를 고르는 묶음은 칸마다 따로 유리 알약(고른 칸은 민트). */
(()=>{const G='#navigation,.area-tabs,.ig-kinds,.choice-chips',MEM=new Map(),MOVE=560;
 const pressed=b=>b.getAttribute('aria-pressed')==='true'||b.getAttribute('aria-selected')==='true'||((b.getAttribute('aria-current')||'false')!=='false');
 const set=(el,c,v)=>{if(el.classList.contains(c)!==v)el.classList.toggle(c,v)};
 const gkey=g=>g.id||g.getAttribute('aria-label')||[...g.classList].filter(c=>!c.startsWith('c3-')).join('.');
 const put=(g,v)=>{const s=g.style;['--kx','--ky','--kw','--kh'].forEach((p,i)=>{if(s.getPropertyValue(p)!==v[i])s.setProperty(p,v[i])})};
 function move(g){set(g,'c3-moving',true);clearTimeout(g.__mt);g.__mt=setTimeout(()=>set(g,'c3-moving',false),MOVE)}
 function fit(g){const kids=[...g.children].filter(c=>c.matches('button,a'));if(!kids.length)return;
  const one=kids.filter(pressed),rows=new Set(kids.map(k=>Math.round(k.offsetTop/8))).size;
  const seg=(one.length===1||g.matches('#navigation,.area-tabs,.ig-kinds'))&&rows===1&&one.length<=1;
  set(g,'c3-seg',seg);if(!seg){set(g,'c3-has-knob',false);return}
  const k=one[0];set(g,'c3-has-knob',!!k);if(!k)return;
  const idx=kids.indexOf(k),v=[k.offsetLeft+'px',k.offsetTop+'px',k.offsetWidth+'px',k.offsetHeight+'px'],key=gkey(g),mem=MEM.get(key);
  MEM.set(key,{idx,v});if(g.__wait)return;                                    // 출발 준비 중엔 손잡이를 건드리지 않는다
  if(!g.__seen){g.__seen=1;g.__idx=idx;
   if(mem&&mem.idx!==idx){put(g,mem.v);g.__wait=1;requestAnimationFrame(()=>requestAnimationFrame(()=>{g.__wait=0;set(g,'c3-ready',true);move(g);fit(g)}));return}   // 새로 그린 묶음: 직전 자리에서 출발
   put(g,v);requestAnimationFrame(()=>requestAnimationFrame(()=>set(g,'c3-ready',true)));return}
  if(g.__idx!==idx&&g.classList.contains('c3-ready'))move(g);g.__idx=idx;put(g,v)}
 const all=()=>document.querySelectorAll(G).forEach(fit);
 let q=0;const go=()=>{if(!q)q=requestAnimationFrame(()=>{q=0;all()})};
 new MutationObserver(go).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['aria-pressed','aria-selected','aria-current']});
 addEventListener('resize',go);document.fonts&&document.fonts.ready.then(go);all()})();

/* 메뉴마다 색: 지금 고른 메뉴가 SNS 쪽이면 파랑, 아니면 민트 */
(()=>{const SNS=new Set(['refs','upload','insta','poster','mktmine','mktstart','motion']);
 const tone=()=>{const pg=(location.hash.slice(1)||'home').split(/[?/]/)[0],cur=document.querySelector('#navigation [aria-current=page]');
  const sky=SNS.has(pg)||(cur&&/SNS/.test(cur.textContent));const v=sky?'sky':'mint';
  if(document.documentElement.dataset.c3tone!==v)document.documentElement.dataset.c3tone=v};
 addEventListener('hashchange',tone);new MutationObserver(tone).observe(document.body,{subtree:true,attributes:true,attributeFilter:['aria-current']});tone()})();
}
