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
 /* 창 위 '닫기' 단추 → 맥 창처럼 왼쪽 위 빨간 동그라미 × + 노랑·초록 동그라미(모양만)(글자는 화면 읽기용으로 남김). 유리 단추로 꾸미기 전에 바꾼다 */
 function closers(){document.querySelectorAll('.guide-head>button').forEach(b=>{if(b.classList.contains('c3-close')||b.textContent.trim()!=='닫기')return;
  b.className='c3-close';b.setAttribute('aria-label','닫기');b.title='닫기';b.parentElement.classList.add('c3-has-close');
  const l=document.createElement('span');l.className='c3-lights';l.setAttribute('aria-hidden','true');b.after(l)})}   // 옆 노랑·초록 동그라미는 모양만(눌리지 않음)
 function scan(){closers();for(const [k,s] of KINDS)document.querySelectorAll(s).forEach(el=>{if(!el.closest('#lg-svg'))tag(el,k)});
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
   흐름: 새로고침·홈에 다시 들어옴 → 두 아이가 모니터 양 끝 밖에서 걸어 들어옴(캔버스)
         → 멈춘 장면에서 intro 영상으로 그대로 이어져 손 흔들고 앉음 → idle 영상(앉아서 기다림)을 계속 반복.
   걸어오는 부분: intro 영상의 걷는 장면을 한 장씩 떠서(배경 빼기) 아이별로 잘라 두고, 영상 속 실제 한 걸음(cycle)을 되풀이해
   모니터 끝 밖에서부터 걸어온다. 몸은 영상 속 걸음만큼만 움직여서 발이 미끄러지지 않는다.
   영상 가장자리에 몸이 조금 잘린 장면은 같은 걸음 자세인 한 걸음 뒤 장면(cycle 길이만큼 뒤)에서 잘린 부분을 채운다.
   홈에 머무는 동안은 idle 이 이어진다. 다른 화면으로 가면 멈춘다. '동작 줄이기'면 idle 첫 장면에 멈춰 있다.
   영상을 바꿀 때는 HERO_CFG 만 고친다. (장면 번호 = 초 × fps)
   · intro / idle  영상 주소. 배경은 흰색, idle 첫·끝 장면은 intro 끝 장면과 같게 만든다
   · split  왼쪽 아이(대키미)와 오른쪽 아이(외지몽)를 나누는 세로선(영상 너비 비율)
   · walk   [걷는 장면 시작, 멈춘 장면]: 멈춘 장면에서 영상으로 넘어간다
   · cycle  아이별 [a, b]: b 장면 자세가 a 장면과 같은 한 걸음
   · walkSeconds 걸어 들어오는 시간(초). 화면 너비에 따라 걸음 빠르기를 0.9~1.2배 안에서 맞춘다
   · slow   [시작 장면, 끝 장면, 빠르기]: 앉는 동작이 갑자기 작아져 보이지 않게 그 구간만 천천히 튼다(지금 영상: 123~146장면을 0.75배, 털썩 앉는 137~144장면은 0.55배) */
const HERO_CFG={intro:'assets_v06/hero_intro.mp4',idle:'assets_v06/hero_idle.mp4',fps:24,split:.5,walk:[36,62],cycle:[[36,46],[37,47]],walkSeconds:5,fade:.3,slow:[[122,148,.75],[137,144,.55]]};
const HERO=(()=>{const C=HERO_CFG,PW=800,PH=450,SX=Math.round(PW*C.split),KW=380,still=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const P={wrap:null,cv:null,ctx:null,a:null,b:null,gc:null,kc:[],mode:'',away:true,tok:0,raf:0,L:null,W:null,plan:null,w0:0,h0:0};
 const mk=(src,loop)=>{const v=document.createElement('video');v.className='c3-hero-video';v.src=src;v.muted=true;v.defaultMuted=true;v.playsInline=true;v.loop=loop;v.preload='auto';
  v.disablePictureInPicture=true;['muted','playsinline'].forEach(a=>v.setAttribute(a,''));v.setAttribute('aria-hidden','true');v.setAttribute('tabindex','-1');return v};
 const cvs=(w=PW)=>{const c=document.createElement('canvas');c.width=w;c.height=PH;return {c,g:c.getContext('2d',{willReadFrequently:true})}};
 const play=v=>{const p=v.play();p&&p.catch(()=>{})};
 const show=v=>{P.a.classList.toggle('c3-on',v===P.a);P.b.classList.toggle('c3-on',v===P.b)};
 const seek=(v,t)=>new Promise(r=>{v.addEventListener('seeked',()=>r(),{once:true});v.currentTime=t});
 const ready=v=>v.readyState>=2?Promise.resolve():new Promise(r=>v.addEventListener('loadeddata',r,{once:true}));
 function toIdle(){if(P.mode!=='intro')return;P.mode='idle';const b=P.b,tok=P.tok;b.currentTime=0;play(b);
  const go=()=>{if(tok===P.tok&&P.mode==='idle')show(b)};                       // idle 첫 장면이 그려진 뒤에 바꿔 끼운다(빈 장면 없이)
  if(b.requestVideoFrameCallback)b.requestVideoFrameCallback(go);else b.addEventListener('playing',go,{once:true})}
 /* 앉는 구간 천천히: intro 가 도는 동안 장면마다 빠르기를 맞춘다 */
 function pace(){const a=P.a;if(P.mode!=='intro'){a.playbackRate=1;return}const f=a.currentTime*C.fps;let r=1;for(const [x,y,v] of C.slow)if(f>=x&&f<y)r=Math.min(r,v);
  if(a.playbackRate!==r)a.playbackRate=r;if(a.requestVideoFrameCallback)a.requestVideoFrameCallback(pace);else setTimeout(pace,40)}
 function intro(){P.mode='intro';P.a.playbackRate=1;play(P.a);pace()}
 function build(){P.wrap=document.createElement('div');P.wrap.className='c3-hero-player';
  P.cv=document.createElement('canvas');P.cv.className='c3-hero-canvas';P.cv.setAttribute('aria-hidden','true');P.ctx=P.cv.getContext('2d');
  P.a=mk(C.intro,false);P.b=mk(C.idle,true);P.gc=cvs();P.kc=[cvs(KW),cvs(KW)];P.wrap.append(P.cv,P.a,P.b);
  P.a.addEventListener('ended',toIdle);new ResizeObserver(layout).observe(P.wrap);addEventListener('resize',layout)}
 /* 배경(흰색) 빼기 + 몸 양옆으로 길게 깔린 바닥 그림자 흐리게 지우기 */
 function keyInto(g,v){g.drawImage(v,0,0,PW,PH);const im=g.getImageData(0,0,PW,PH),d=im.data;
  let br=0,bg=0,bb=0;for(const [x,y] of [[3,3],[PW-4,3],[3,PH-4],[PW-4,PH-4],[PW>>1,2]]){const o=(y*PW+x)*4;br+=d[o];bg+=d[o+1];bb+=d[o+2]}br/=5;bg/=5;bb/=5;
  for(let o=0;o<d.length;o+=4){const m=Math.max(br-d[o],bg-d[o+1],bb-d[o+2]);d[o+3]=(m<=5?0:m>=27?1:(m-5)/22)*255}
  const box=[];
  for(const [h0,h1] of [[0,SX],[SX,PW]]){let x0=h1,x1=h0;
   for(let y=0;y<PH;y+=2)for(let x=h0;x<h1;x+=2)if(d[(y*PW+x)*4+3]>200){if(x<x0)x0=x;if(x>x1)x1=x}
   box.push(x1<x0?null:[x0,x1]);if(x1<x0)continue;x0-=14;x1+=14;
   for(let y=0;y<PH;y++)for(let x=h0;x<h1;x++){const k=x<x0?x0-x:x>x1?x-x1:0;if(!k)continue;const o=(y*PW+x)*4+3;if(!d[o])continue;
    const t=Math.max(0,1-k/46);d[o]=d[o]*t*t*(3-2*t)}}
  g.putImageData(im,0,0);return {d,box}}
 function headX(d,x0,x1){let top=-1;for(let y=0;y<PH&&top<0;y++)for(let x=x0;x<x1;x+=2)if(d[(y*PW+x)*4+3]>128){top=y;break}
  if(top<0)return null;let s=0,n=0;for(let y=top;y<Math.min(PH,top+28);y++)for(let x=x0;x<x1;x++)if(d[(y*PW+x)*4+3]>128){s+=x;n++}return n?s/n:null}
 /* 걷는 장면 떠 두기: 장면마다 배경을 빼서 아이별로 몸 가운데(머리 위치)에 맞춰 잘라 둔다 */
 async function grab(){const v=P.a,raw=new Map();await ready(v);
  for(let n=C.walk[0];n<=C.walk[1];n++){await seek(v,(n+.5)/C.fps);const {d,box}=keyInto(P.gc.g,v);
   const c=document.createElement('canvas');c.width=PW;c.height=PH;c.getContext('2d').drawImage(P.gc.c,0,0);
   raw.set(n,{c,cx:[headX(d,0,SX),headX(d,SX,PW)],box})}
  return [0,1].map(k=>{const h0=k?SX:0,h1=k?PW:SX,T=C.cycle[k][1]-C.cycle[k][0],out=[];
   for(const [n,r] of raw){const cx=r.cx[k];if(cx==null||!r.box[k])continue;const x0=Math.round(cx)-KW/2,c=document.createElement('canvas');c.width=KW;c.height=PH;const g=c.getContext('2d');
    const cut=(src,sx0,sx1,dx)=>{const a=Math.max(sx0,h0),b=Math.min(sx1,h1);if(b>a)g.drawImage(src,a,0,b-a,PH,a-dx,0,b-a,PH)};
    cut(r.c,x0,x0+KW,x0);
    const q=raw.get(n+T);                                                       // 영상 끝에 잘린 몸: 한 걸음 뒤 같은 자세에서 채움
    if(q&&q.cx[k]!=null){const s=Math.round(q.cx[k])-KW/2;
     if(!k&&x0<0)cut(q.c,s,s+(-x0),s);
     if(k&&x0+KW>PW){const j=PW-x0,sx=s+j,w=Math.min(KW-j,PW-sx);if(w>0)g.drawImage(q.c,sx,0,w,PH,j,0,w,PH)}}
    out.push({n,cx,x0,c,l:r.box[k][0]-cx,r:r.box[k][1]-cx})}
   return out})}
 function layout(){if(!P.wrap||!P.wrap.isConnected)return;const r=P.wrap.getBoundingClientRect(),vw=document.documentElement.clientWidth,dpr=Math.min(2,devicePixelRatio||1);
  P.L={x:r.left,w:r.width,h:r.height,vw,dpr};const c=P.cv;c.style.left=(-r.left)+'px';c.style.width=vw+'px';c.style.height=r.height+'px';
  const W=Math.round(vw*dpr),H=Math.round(r.height*dpr);if(c.width!==W||c.height!==H){c.width=W;c.height=H}draw()}
 /* 걸어올 길: 한 걸음 되풀이 → 마지막 걸음 → 멈춤. 몸 위치는 영상 속 걸음 그대로(되풀이할 때마다 한 걸음만큼 앞으로) */
 function plan(W){const L=P.L,s=L.w/PW;
  const kids=[0,1].map(k=>{const F=W[k],[a,b]=C.cycle[k];
   const fa=F.find(f=>f.n>=a),fb=F.find(f=>f.n>=b),cyc=F.filter(f=>f.n>=a&&f.n<b),T=fb.n-fa.n,D=fb.cx-fa.cx,fin=F.filter(f=>f.n>=a);
   const ext=k?Math.min(...F.map(f=>f.l))-30:Math.max(...F.map(f=>f.r))+30;     // 몸 끝(꼬리·그림자 여유 포함)
   const goal=k?(L.vw-L.x)/s-ext:-L.x/s-ext;                                     // 몸이 모니터 밖에 다 숨는 자리(영상 좌표)
   const N=Math.max(0,Math.ceil((fa.cx-goal)/D)),keys=[];
   for(let i=0;i<N;i++)for(const f of cyc)keys.push({f,g:(i-N)*T+f.n-fa.n,x:f.cx+(i-N)*D});
   for(const f of fin)keys.push({f,g:f.n-fa.n,x:f.cx});
   let g0=keys[0].g;for(let i=0;i+1<keys.length;i++){const p=keys[i],q=keys[i+1];if(p.x!==q.x&&(goal-p.x)*(goal-q.x)<=0){g0=p.g+(q.g-p.g)*(goal-p.x)/(q.x-p.x);break}}
   return {keys,g0,g1:keys[keys.length-1].g,steps:N}});
  const span=Math.max(...kids.map(q=>q.g1-q.g0)),rate=Math.min(1.2,Math.max(.9,span/(C.fps*C.walkSeconds)));
  return {kids,rate,T:span/(C.fps*rate)}}
 /* 한 아이 그리기: 앞뒤 장면을 몸 위치에 맞춰 겹쳐 섞는다(장면 사이도 부드럽게) */
 function drawKid(k,t){const Q=P.plan,q=Q.kids[k],g=Math.min(q.g1,q.g1-(Q.T-t)*C.fps*Q.rate);if(g<q.g0)return;const K=q.keys;
  let i=0;while(i+1<K.length&&K[i+1].g<=g)i++;const A=K[i],B=K[Math.min(i+1,K.length-1)],u=B.g>A.g?Math.min(1,Math.max(0,(g-A.g)/(B.g-A.g))):0,x=A.x+(B.x-A.x)*u;
  const m=P.kc[k],o=Math.floor(x)-KW/2,G=m.g;G.clearRect(0,0,KW,PH);
  G.globalAlpha=1-u;G.drawImage(A.f.c,A.f.x0-A.f.cx+x-o,0);
  if(u>0){G.globalCompositeOperation='lighter';G.globalAlpha=u;G.drawImage(B.f.c,B.f.x0-B.f.cx+x-o,0);G.globalCompositeOperation='source-over'}G.globalAlpha=1;
  const L=P.L,s=L.w/PW,d=L.dpr;P.ctx.drawImage(m.c,0,0,KW,PH,(L.x+o*s)*d,0,KW*s*d,L.h*d)}
 function draw(){if(!P.L||!P.ctx)return;P.ctx.clearRect(0,0,P.cv.width,P.cv.height);
  if(P.mode==='walk'||P.mode==='hand'){const t=(performance.now()-P.w0)/1000;drawKid(0,t);drawKid(1,t)}}
 function tick(){P.raf=0;if(!P.wrap||!P.wrap.isConnected||P.away)return;const now=performance.now();
  if(P.mode==='walk'&&(now-P.w0)/1000>=P.plan.T){P.mode='hand';P.h0=now;P.a.classList.add('c3-fade');show(P.a)}  // 다 걸어와 멈춘 장면 → 같은 장면의 영상을 겹쳐 띄움
  else if(P.mode==='hand'&&now-P.h0>=C.fade*1000){P.a.classList.remove('c3-fade');intro();draw();return} // 영상으로 이어서 인사
  draw();if(P.mode==='walk'||P.mode==='hand')P.raf=requestAnimationFrame(tick)}
 async function restart(){const tok=++P.tok;P.mode='wait';P.a.pause();P.a.playbackRate=1;P.b.pause();P.b.currentTime=0;show(null);draw();
  try{if(!P.W)P.W=grab();const W=await P.W;await seek(P.a,(C.walk[1]+.5)/C.fps);if(tok!==P.tok||P.away)return;
   layout();P.plan=plan(W);P.w0=performance.now();P.mode='walk';if(!P.raf)P.raf=requestAnimationFrame(tick)}
  catch(e){if(tok!==P.tok)return;P.a.currentTime=0;show(P.a);intro()}}  // 떠 두기가 안 되면 영상만 튼다
 function mount(slot){if(!P.wrap)build();slot.append(P.wrap);layout();
  if(still){P.mode='still';P.a.pause();P.b.pause();P.b.currentTime=0;show(P.b);return}
  if(P.away){P.away=false;restart()}
  else if(P.mode==='idle')play(P.b);else if(P.mode==='intro'){play(P.a);pace()}else if(!P.raf&&(P.mode==='walk'||P.mode==='hand'))P.raf=requestAnimationFrame(tick)}
 const page=()=>(location.hash.slice(1)||'home').split(/[?/&]/)[0];
 addEventListener('hashchange',()=>{if(page()!=='home'&&P.wrap){P.away=true;P.tok++;P.a.pause();P.b.pause()}});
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
