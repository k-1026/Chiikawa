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
   영상을 새로 만들어 바꿀 때는 아래 HERO_CFG 만 고치면 된다. (장면 번호 = 초 × fps)
   · src     영상 주소 (배경은 옅은 단색: 네 귀퉁이 색을 재서 투명하게 빼고, 그림자는 옅게 남긴다)
   · fps     영상의 초당 장면 수
   · split   왼쪽 아이(대키미)와 오른쪽 아이(외지몽)를 나누는 세로선(영상 너비 비율). 두 아이가 이 선을 넘지 않아야 한다
   · gait    걷는 장면 번호 [시작, 끝]: 시작 = 두 아이 몸(꼬리까지)이 영상 안에 다 들어온 장면, 끝 = 두 아이가 멈춰 선 장면
   · cycle   아이별 걸음 되풀이 [a, b]: b 장면 자세가 a 장면과 가장 닮은 곳. 이 걸음을 되풀이하며 모니터 끝 밖에서부터 걸어온다.
             몸은 영상 속 걸음만큼만 움직이므로 발이 미끄러지지 않는다
   · skip    아이별 [앞, 뒤] 또는 null: 멈추는 순간 모양이 이상하게 바뀌는 장면들(지금 영상: 대키미 꼬리가 왼쪽→오른쪽으로 넘어감)을
             건너뛰고 앞·뒤 장면을 부드럽게 섞는다
   · walkSeconds 걸어 들어오는 시간(초). 화면이 넓으면 걸음을 조금 빠르게 해서 맞춘다(0.85~1.6배)
   · loopFrom 반복 시작점(초): 인사가 끝난 뒤에서 영상 끝 장면과 가장 닮은 순간 (지금 영상: 8.78초 ≈ 끝 14.7초)
   · fade    반복 이음매에서 두 장면을 섞는 시간(초)
   흐름: 새로고침·홈에 다시 들어옴 → 걷는 장면을 한 장씩 떠 둠(같은 장면이 두 번 찍힌 곳은 빼고 시간을 바로잡음)
         → 두 아이가 모니터 양 끝 밖에서 걸어 들어와 멈춤(장면 사이는 몸 위치를 맞춰 섞어 60프레임처럼 부드럽게)
         → 멈춘 장면에서 영상으로 그대로 이어져 인사 → loopFrom~끝만 반복. 홈에 머무는 동안은 같은 장면이 그대로 이어진다.
         '동작 줄이기'면 loopFrom 장면에 멈춰 있다.
   다음 영상을 만들 때: 걷는 부분을 길게(4초 이상) 일정한 걸음으로, 꼬리 위치가 바뀌지 않게, 같은 장면이 겹치지 않게(24·30fps 그대로) 만들면 더 매끄럽다. */
const HERO_CFG={src:'assets_v06/hero_mascots.mp4',fps:24,split:.494,gait:[48,72],cycle:[[48,56],[48,59]],skip:[null,null],walkSeconds:5,loopFrom:8.78,fade:.25};
const HERO=(()=>{const C=HERO_CFG,PW=800,PH=450,SX=Math.round(PW*C.split),KW=480;
 const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const P={wrap:null,cv:null,ctx:null,v:[],img:[],mix:null,gc:null,kc:[],cur:0,fading:false,f0:0,away:true,raf:0,L:null,mode:'wait',W:null,plan:null,w0:0,tok:0};
 const mk=()=>{const v=document.createElement('video');v.className='c3-hero-video';v.src=C.src;v.muted=true;v.playsInline=true;v.preload='auto';
  v.setAttribute('aria-hidden','true');v.setAttribute('tabindex','-1');return v};
 const cvs=(w=PW)=>{const c=document.createElement('canvas');c.width=w;c.height=PH;return {c,g:c.getContext('2d',{willReadFrequently:true})}};
 function build(){P.wrap=document.createElement('div');P.wrap.className='c3-hero-player';
  P.cv=document.createElement('canvas');P.cv.className='c3-hero-canvas';P.cv.setAttribute('aria-hidden','true');P.ctx=P.cv.getContext('2d');
  P.v=[mk(),mk()];P.img=[0,1].map(()=>({a:cvs(),b:cvs(),idx:-1,at:0}));P.mix=cvs();P.gc=cvs();P.kc=[cvs(KW),cvs(KW)];
  P.wrap.append(P.cv,...P.v);new ResizeObserver(layout).observe(P.wrap);addEventListener('resize',layout)}
 /* 배경 빼기 */
 function keyInto(g,v){g.drawImage(v,0,0,PW,PH);const im=g.getImageData(0,0,PW,PH),d=im.data;
  let br=0,bg=0,bb=0;for(const [x,y] of [[3,3],[PW-4,3],[3,PH-4],[PW-4,PH-4],[PW>>1,2]]){const o=(y*PW+x)*4;br+=d[o];bg+=d[o+1];bb+=d[o+2]}br/=5;bg/=5;bb/=5;
  for(let o=0;o<d.length;o+=4){const m=Math.max(br-d[o],bg-d[o+1],bb-d[o+2]);d[o+3]=(m<=5?0:m>=27?1:(m-5)/22)*255}
  /* 바닥 그림자 정리: 영상 속 그림자가 옆으로 길게 깔려 있어, 아이를 잘라 옮기면 끝이 뚝 잘린 회색 띠가 따라다닌다.
     아이 몸(진한 부분) 양옆 바깥으로 갈수록 그림자를 부드럽게 지운다(몸은 그대로, 발밑 그림자만 남김) */
  for(const [h0,h1] of [[0,SX],[SX,PW]]){let x0=h1,x1=h0;
   for(let y=0;y<PH;y+=2)for(let x=h0;x<h1;x+=2)if(d[(y*PW+x)*4+3]>200){if(x<x0)x0=x;if(x>x1)x1=x}
   if(x1<x0)continue;x0-=14;x1+=14;
   for(let y=0;y<PH;y++)for(let x=h0;x<h1;x++){const k=x<x0?x0-x:x>x1?x-x1:0;if(!k)continue;const o=(y*PW+x)*4+3;if(!d[o])continue;
    const t=Math.max(0,1-k/46);d[o]=d[o]*t*t*(3-2*t)}}
  g.putImageData(im,0,0);return d}
 /* 새 장면이 나왔을 때만 배경을 뺀다(무거운 계산은 장면당 한 번). 직전 장면은 남겨 두어 부드럽게 섞는다 */
 function key(i){const v=P.v[i],m=P.img[i];if(v.readyState<2)return false;const idx=Math.floor(v.currentTime*C.fps+1e-3);
  if(idx!==m.idx){const t=m.a;m.a=m.b;m.b=t;keyInto(m.b.g,v);if(m.idx<0)m.a.g.drawImage(m.b.c,0,0);m.idx=idx;m.at=performance.now()}return true}
 /* 두 그림을 정확히 섞기(더하기 섞기라 투명해지는 순간이 없다) */
 function lerp(A,B,t){const g=P.mix.g;g.globalCompositeOperation='copy';g.globalAlpha=1-t;g.drawImage(A,0,0);
  g.globalCompositeOperation='lighter';g.globalAlpha=t;g.drawImage(B,0,0);g.globalCompositeOperation='source-over';g.globalAlpha=1;return P.mix.c}
 function frame(i){const m=P.img[i],v=P.v[i],dur=1000/(C.fps*(v.playbackRate||1)),t=Math.min(1,(performance.now()-m.at)/dur);return t>=1?m.b.c:lerp(m.a.c,m.b.c,t)}
 function layout(){if(!P.wrap||!P.wrap.isConnected)return;const r=P.wrap.getBoundingClientRect(),vw=document.documentElement.clientWidth,dpr=Math.min(2,devicePixelRatio||1);
  P.L={x:r.left,w:r.width,h:r.height,vw,dpr};const c=P.cv;c.style.left=(-r.left)+'px';c.style.width=vw+'px';c.style.height=r.height+'px';
  const W=Math.round(vw*dpr),H=Math.round(r.height*dpr);if(c.width!==W||c.height!==H){c.width=W;c.height=H}draw()}
 /* 걷는 장면 떠 두기: 아이별로 잘라 두고, 머리 가운데(몸 위치)를 재 둔다 */
 function headX(d,x0,x1){let top=-1;for(let y=0;y<PH&&top<0;y++)for(let x=x0;x<x1;x+=2)if(d[(y*PW+x)*4+3]>128){top=y;break}
  if(top<0)return null;let s=0,n=0;for(let y=top;y<Math.min(PH,top+28);y++)for(let x=x0;x<x1;x++)if(d[(y*PW+x)*4+3]>128){s+=x;n++}return n?s/n:null}
 async function grab(){const v=P.v[1],g=P.gc.g,out=[[],[]];await ready(v);let prev=null,lag=false;
  for(let n=C.gait[0];n<=C.gait[1];n++){await seek(v,(n+.5)/C.fps);const d=keyInto(g,v);
   if(prev){let s=0,c=0;for(let o=0;o<d.length;o+=4*37){s+=Math.abs(d[o]-prev[o])+Math.abs(d[o+1]-prev[o+1])+Math.abs(d[o+2]-prev[o+2]);c++}
    if(s/c<1.5){lag=true;continue}}                 // 같은 장면이 한 번 더 찍힌 곳: 빼고, 다음 장면의 시간을 한 칸 당긴다
   prev=d.slice();const tau=lag?n-1:n;lag=false;
   [[0,SX],[SX,PW]].forEach(([x0,x1],k)=>{const cx=headX(d,x0,x1);if(cx==null)return;
    const a=Math.max(x0,Math.floor(cx-190)),b=Math.min(x1,Math.ceil(cx+190)),c=document.createElement('canvas');c.width=b-a;c.height=PH;
    c.getContext('2d').drawImage(P.gc.c,a,0,b-a,PH,0,0,b-a,PH);out[k].push({n,tau,cx,x0:a,c})})}
  return out}
 /* 걸어올 길: 걸음 되풀이 → 마지막 걸음 → 멈춤. 몸 위치는 영상 속 걸음 그대로(되풀이할 때마다 한 걸음만큼 앞으로) */
 function plan(W){const L=P.L,s=L.w/PW;
  const kids=[0,1].map(k=>{const F=W[k],[a,b]=C.cycle[k],sk=C.skip[k];
   const fa=F.find(f=>f.n>=a),fb=F.find(f=>f.n>=b),cyc=F.filter(f=>f.n>=a&&f.n<b),T=fb.tau-fa.tau,D=fb.cx-fa.cx;
   const fin=F.filter(f=>f.n>=a&&!(sk&&f.n>sk[0]&&f.n<sk[1]));
   const ext=k?Math.min(...F.map(f=>f.x0-f.cx)):Math.max(...F.map(f=>f.x0+f.c.width-f.cx));
   const goal=k?(L.vw-L.x)/s-ext+4:-L.x/s-ext-4;                       // 몸이 모니터 밖에 다 숨는 자리(영상 좌표)
   const N=Math.max(0,Math.ceil((fa.cx-goal)/D)),keys=[];
   for(let i=0;i<N;i++)for(const f of cyc)keys.push({f,g:(i-N)*T+f.tau-fa.tau,x:f.cx+(i-N)*D});
   for(const f of fin)keys.push({f,g:f.tau-fa.tau,x:f.cx});
   let g0=keys[0].g;for(let i=0;i+1<keys.length;i++){const p=keys[i],q=keys[i+1];if(p.x!==q.x&&(goal-p.x)*(goal-q.x)<=0){g0=p.g+(q.g-p.g)*(goal-p.x)/(q.x-p.x);break}}
   return {keys,g0,g1:keys[keys.length-1].g}});
  const span=Math.max(...kids.map(q=>q.g1-q.g0)),rate=Math.min(1.6,Math.max(.85,span/(C.fps*C.walkSeconds)));
  return {kids,rate,T:span/(C.fps*rate)}}
 /* 한 아이 그리기: 앞뒤 장면을 몸 위치에 맞춰 겹쳐 섞는다(몸은 또렷, 팔다리만 자연스럽게 이어짐) */
 function drawKid(k,t){const Q=P.plan,q=Q.kids[k],g=q.g1-(Q.T-t)*C.fps*Q.rate;if(g<q.g0)return;const K=q.keys;
  let i=0;while(i+1<K.length&&K[i+1].g<=g)i++;const A=K[i],B=K[Math.min(i+1,K.length-1)],u=B.g>A.g?Math.min(1,Math.max(0,(g-A.g)/(B.g-A.g))):0,x=A.x+(B.x-A.x)*u;
  const m=P.kc[k],o=Math.floor(x)-KW/2,G=m.g;G.clearRect(0,0,KW,PH);
  G.globalAlpha=1-u;G.drawImage(A.f.c,A.f.x0-A.f.cx+x-o,0);
  if(u>0){G.globalCompositeOperation='lighter';G.globalAlpha=u;G.drawImage(B.f.c,B.f.x0-B.f.cx+x-o,0);G.globalCompositeOperation='source-over'}G.globalAlpha=1;
  const L=P.L,s=L.w/PW,d=L.dpr;P.ctx.drawImage(m.c,0,0,KW,PH,(L.x+o*s)*d,0,KW*s*d,L.h*d)}
 function paint(c){const L=P.L,k=L.dpr;P.ctx.drawImage(c,0,0,PW,PH,L.x*k,0,L.w*k,L.h*k)}
 function draw(){if(!P.L)return;P.ctx.clearRect(0,0,P.cv.width,P.cv.height);if(P.mode==='wait')return;
  if(P.mode==='walk'){const t=(performance.now()-P.w0)/1000;drawKid(0,t);drawKid(1,t);return}
  const a=P.cur,b=1-a;
  if(P.fading){const f=Math.min(1,(performance.now()-P.f0)/(C.fade*1000)),ka=key(a),kb=key(b);
   if(ka&&kb)paint(lerp(P.img[a].b.c,P.img[b].b.c,f));else if(ka)paint(P.img[a].b.c)}
  else if(key(a))paint(frame(a))}
 const play=v=>{const p=v.play();p&&p.catch(()=>{})};
 function swap(){P.fading=true;P.f0=performance.now();const b=P.v[1-P.cur];b.playbackRate=1;b.currentTime=C.loopFrom;play(b);
  setTimeout(()=>{P.v[P.cur].pause();P.cur=1-P.cur;P.fading=false;P.v[1-P.cur].currentTime=C.loopFrom},C.fade*1000+40)}
 function tick(){P.raf=0;if(!P.wrap||!P.wrap.isConnected)return;const a=P.v[P.cur];
  if(P.mode==='walk'&&(performance.now()-P.w0)/1000>=P.plan.T){P.mode='play';P.img[P.cur].idx=-1;play(a)}   // 다 걸어와 멈춘 장면 → 영상으로 이어서 인사
  else if(P.mode==='play'&&!P.fading&&!a.paused&&a.duration&&a.currentTime>=a.duration-C.fade-.08)swap();
  draw();P.raf=requestAnimationFrame(tick)}
 const seek=(v,t)=>new Promise(r=>{v.addEventListener('seeked',()=>r(),{once:true});v.currentTime=t});
 const ready=v=>v.readyState>=2?Promise.resolve():new Promise(r=>v.addEventListener('loadeddata',r,{once:true}));
 async function restart(){const tok=++P.tok,[a,b]=P.v;P.cur=0;P.fading=false;a.pause();b.pause();P.mode='wait';P.img.forEach(m=>m.idx=-1);draw();
  if(!P.W)P.W=grab();const W=await P.W;b.currentTime=C.loopFrom;
  await ready(a);await seek(a,(C.gait[1]+.5)/C.fps);a.playbackRate=1;if(tok!==P.tok)return;
  layout();P.plan=plan(W);P.w0=performance.now();P.mode='walk';if(!P.raf)P.raf=requestAnimationFrame(tick)}
 function mount(slot){if(!P.wrap)build();slot.append(P.wrap);layout();
  if(still){const a=P.v[0];P.mode='play';ready(a).then(()=>seek(a,C.loopFrom)).then(()=>{P.img[0].idx=-1;draw()});return}
  if(P.away){P.away=false;restart()}else if(P.mode==='play')play(P.v[P.cur]);
  if(!P.raf)P.raf=requestAnimationFrame(tick)}
 const page=()=>(location.hash.slice(1)||'home').split(/[?/&]/)[0];
 addEventListener('hashchange',()=>{if(page()!=='home')P.away=true});
 return {mount,get wrap(){return P.wrap},get debug(){return P},at(t){P.w0=performance.now()-t*1000;draw();return P.cv}}})();   // at: 점검용(그 순간 장면 그리기)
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
