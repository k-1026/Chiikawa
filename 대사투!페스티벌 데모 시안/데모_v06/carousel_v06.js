/* 마케팅 AI: 인스타 게시물(캐러셀). 문구 만들기 → 고치기 → 브라우저에서 이미지 만들기 → 내려받기. 도우미(el, api 등)는 app_v06.js 의 것을 쓴다. */
const CAR_FIELDS=[['topic','알리고 싶은 주제 (필수)','예: 대구 사투리로 축제 알리기',100],['name','행사 이름','',100],['date','날짜·시간','확정한 것만',100],['place','장소','확정한 것만',200],['price','요금','확정한 것만',100],['join','참여 방법','확정한 것만',200],['extra','더 알릴 내용','AI 는 여기 적은 사실만 써요',500]];
const CAR_ROLE={cover:'표지',stake:'왜 봐야 하나',idea:'핵심',recap:'요약',cta:'행동 요청'};
const CAR_W=1080,CAR_H=1350;
const CAR_ACCENT='#2457d6',CAR_INK='#101828',CAR_PAPER='#fffaf0';
const CAR_FONT="'Pretendard','Noto Sans KR','Apple SD Gothic Neo',sans-serif";

const carNumbers=text=>(String(text).replace(/(\d),(?=\d{3})/g,'$1').match(/\d+/g)||[]).map(n=>n.replace(/^0+(?=\d)/,''));
const carLength=text=>Array.from(String(text).trim()).length;
/* 시뮬레이션 트렌디 카드뉴스에서 고칠 수 있는 칸(장 형식마다 원래 글이 있는 칸만 보여 준다) */
const CAR_EDIT_LABEL={cover:'표지',explain:'설명',list:'목록',grid:'4칸 정보',highlight:'강조',closing:'마무리'};
const CAR_EDIT_FIELDS=[['kicker','작은 머리글',30],['title','제목 (줄바꿈은 두 줄까지)',40],['accent','제목에서 색으로 강조할 낱말',20],['body','본문',140],['banner','띠 문구',30],['value','크게 쓰는 글자',14],['value_sub','그 아래 설명',40],['button','버튼 글',24]];
const carBlank=/○|◯|\{\{|\}\}|\[[^\]]*\]|OO/;
function carTags(text){return [...new Set(String(text).split(/[\s,]+/).map(w=>w.replace(/^#+/,'')).filter(Boolean).map(w=>'#'+w))]}
function carCaption(c){return [c.text.trim(),c.hashtags.join(' ')].filter(Boolean).join('\n\n')}
function carLimits(role){return role==='cover'?[18,40]:role==='recap'?[22,160]:[22,70]}

/* 이미지를 만들기 전에 고쳐야 할 점. 담당자가 고친 글도 다시 본다. */
function carProblems(draft,input){const out=[];const known=new Set(carNumbers(Object.values(input).join(' ')));
 const facts=(where,text)=>{const unknown=[...new Set(carNumbers(text).filter(n=>!known.has(n)))];if(unknown.length)out.push(where+': 입력에 없는 숫자('+unknown.join(', ')+')가 있어요. 지우거나 위 입력 칸에 적고 문구를 다시 만들어 주세요.');if(carBlank.test(text))out.push(where+': 채우지 않은 빈칸이 있어요.')};
 draft.slides.forEach((s,i)=>{const at=(i+1)+'번째 장';const [head,body]=carLimits(s.role);
  if(!s.headline.trim())out.push(at+' 제목이 비었어요.');if(carLength(s.headline)>head)out.push(at+' 제목은 '+head+'자 이하로 줄여 주세요.');
  else if(s.role==='cover'&&s.headline.trim().split(/\s+/).length>6)out.push(at+' 제목은 6어절 이하로 줄여 주세요.');
  if(carLength(s.body)>body)out.push(at+' 본문은 '+body+'자 이하로 줄여 주세요.');facts(at,s.headline+'\n'+s.body)});
 const c=draft.caption;if(!c.text.trim())out.push('게시 글이 비었어요.');if(/https?:\/\/|www\./i.test(c.text))out.push('게시 글의 링크는 눌리지 않아요. 링크를 지워 주세요.');
 if(c.hashtags.length>5)out.push('해시태그는 5개까지만 쓸 수 있어요.');if(carLength(carCaption(c))>2200)out.push('게시 글은 2200자 이하로 줄여 주세요.');
 facts('게시 글',carCaption(c));facts('대체 글',draft.alt);return out}

/* 어절 단위 줄바꿈. 한 줄보다 긴 낱말만 글자 단위로 자른다. */
function carWrap(measure,text,width){const lines=[];for(const paragraph of String(text).split('\n')){let line='';for(const word of paragraph.split(/\s+/).filter(Boolean)){const next=line?line+' '+word:word;if(measure(next)<=width){line=next;continue}if(line){lines.push(line);line=''}for(const ch of Array.from(word)){if(line&&measure(line+ch)>width){lines.push(line);line=ch}else line+=ch}}if(line)lines.push(line)}return lines}

/* 정한 칸에 들어갈 때까지 글자를 줄인다. 가장 작은 크기에서도 안 들어가면 오류. */
function carBlock(ctx,text,{x,y,width,height,size,min,weight,color,align='left'}){let lines,line;for(;;size-=2){ctx.font=weight+' '+size+'px '+CAR_FONT;lines=carWrap(s=>ctx.measureText(s).width,text,width);line=Math.round(size*1.35);if(lines.length*line<=height)break;if(size-2<min)throw new Error('글이 칸보다 길어요. 줄을 줄여 주세요.')}
 ctx.fillStyle=color;ctx.textAlign=align;ctx.textBaseline='top';lines.forEach((t,i)=>ctx.fillText(t,x,y+i*line));return y+lines.length*line}

/* 캐릭터 그림은 성체 최종 디자인의 정면 두 장만 쓴다. 배경이 흰색이라 흰 칸 위에 놓는다. */
const CAR_ART=['assets_v06/marketing/daekimi_front.png','assets_v06/marketing/oejimong_front.png'];
function carLoadArt(){return Promise.all(CAR_ART.map(src=>new Promise((done,fail)=>{const img=new Image();img.onload=()=>done(img);img.onerror=()=>fail(new Error('캐릭터 이미지를 불러오지 못했어요. 다시 눌러 주세요.'));img.src=src})))}
function carPanel(ctx,art){ctx.fillStyle='#ffffff';ctx.beginPath();if(ctx.roundRect)ctx.roundRect(96,790,888,440,48);else ctx.rect(96,790,888,440);ctx.fill();art.forEach((img,i)=>ctx.drawImage(img,110+i*430,795,430,430))}

/* 표지·마지막 장은 글을 가운데에 두고 아래에 캐릭터를 놓는다. 나머지 장은 글과 색으로만 그린다. */
function carDraw(canvas,slide,index,total,handle,art){canvas.width=CAR_W;canvas.height=CAR_H;const ctx=canvas.getContext('2d');const bold=slide.role==='cover'||slide.role==='cta';
 ctx.fillStyle=bold?CAR_ACCENT:CAR_PAPER;ctx.fillRect(0,0,CAR_W,CAR_H);const ink=bold?'#ffffff':CAR_INK;
 if(!bold){ctx.fillStyle=CAR_ACCENT;ctx.fillRect(0,0,CAR_W,24)}
 try{
  if(bold){const cover=slide.role==='cover';const end=carBlock(ctx,slide.headline,{x:CAR_W/2,y:180,width:840,height:330,size:cover?112:88,min:cover?64:56,weight:800,color:ink,align:'center'});ctx.fillStyle=ink;ctx.fillRect(CAR_W/2-60,end+30,120,10);carBlock(ctx,slide.body,{x:CAR_W/2,y:end+76,width:840,height:750-end-76,size:48,min:30,weight:500,color:ink,align:'center'});carPanel(ctx,art)}
  else{const end=carBlock(ctx,slide.headline,{x:96,y:230,width:888,height:260,size:80,min:52,weight:800,color:ink});ctx.fillStyle=CAR_ACCENT;ctx.fillRect(96,end+28,120,10);
   carBlock(ctx,slide.body,{x:96,y:end+90,width:888,height:1170-end-90,size:slide.role==='recap'?48:54,min:32,weight:500,color:ink})}
 }catch(e){throw new Error((index+1)+'번째 장: '+e.message)}
 ctx.textBaseline='alphabetic';ctx.fillStyle=ink;ctx.font='700 34px '+CAR_FONT;   // 장 번호(몇 번째 장/전체)는 넣지 않는다
 if(handle){ctx.textAlign='left';ctx.fillText(handle,72,CAR_H-52)}}

function carState(){if(!S.car||S.car.user!==S.user.id)S.car={user:S.user.id,input:Object.fromEntries(CAR_FIELDS.map(f=>[f[0],''])),handle:'',draft:null,used:null,files:[],busy:'',error:''};return S.car}
function carDropFiles(c){for(const f of c.files)URL.revokeObjectURL(f.url);c.files=[]}
function carForget(){if(S.car)carDropFiles(S.car);S.car=null}

async function carRender(c){try{await document.fonts?.ready}catch(e){}
 const art=await carLoadArt();
 const draft=c.draft,handle=c.handle.trim()?'@'+c.handle.trim().replace(/^@+/,''):'';const files=[];
 for(const [i,slide] of draft.slides.entries()){const canvas=document.createElement('canvas');carDraw(canvas,slide,i,draft.slides.length,handle,art);const blob=await new Promise(done=>canvas.toBlob(done,'image/jpeg',0.92));if(!blob)throw new Error('이미지를 만들지 못했어요.');canvas.className='car-shot';canvas.setAttribute('role','img');canvas.setAttribute('aria-label',(i+1)+'번째 장: '+slide.headline);files.push({canvas,blob,url:URL.createObjectURL(blob),name:'daesatu-insta-'+String(i+1).padStart(2,'0')+'.jpg'})}
 return files}

/* 만든 이미지를 번호 순서 그대로 올리기 화면의 캐러셀 게시 카드에 넣는다. 보내지는 않는다. 장 수·크기·글자 수는 게시 카드가 확인한다. */
/* 시뮬레이션(내 Claude 구독)이면 트렌디 카드뉴스(약 1분 40초), 배포 사이트면 이미지 에이전트+무료 Gemini(약 13분). */
/* 보내는 곳 안내. 시뮬레이션(내 Claude 구독)에서는 이미지 에이전트가 Claude·GPT 를 쓰므로 따로 알린다. */
function carSendNote(){return (carAgentLocal()?'‘카드뉴스 만들기’는 Claude(내 구독)·GPT(내 ChatGPT 계정)에 보내요. 문구를 고쳐 다시 찍을 때는 AI 에 보내지 않아요.':'누르면 위에 적은 내용을 AI('+aiNames()+')에 보내요.')+' 공개하면 안 되는 정보는 적지 마세요. 계정 이름은 보내지 않아요.'}
function carAgentLocal(){return !!(typeof AIC!=='undefined'&&AIC.info&&(AIC.info.options||[]).some(o=>o.id==='claude'&&o.via==='subscription'))}
function carPostText(c){return c.agentCaption!=null?c.agentCaption:carCaption(c.draft.caption)}
/* 이미지 에이전트 결과(PNG base64) → 화면에 보일 캔버스 + 게시용 JPEG(1080x1350). */
async function carFromAgent(slides){const files=[];for(const [i,s] of slides.entries()){const img=new Image();await new Promise((done,fail)=>{img.onload=done;img.onerror=()=>fail(new Error('카드 이미지를 읽지 못했어요. 다시 눌러 주세요.'));img.src='data:image/png;base64,'+s.data});
 const canvas=document.createElement('canvas');canvas.width=CAR_W;canvas.height=CAR_H;canvas.getContext('2d').drawImage(img,0,0,CAR_W,CAR_H);const blob=await new Promise(done=>canvas.toBlob(done,'image/jpeg',0.92));if(!blob)throw new Error('이미지를 만들지 못했어요.');
 canvas.className='car-shot';canvas.setAttribute('role','img');canvas.setAttribute('aria-label',(i+1)+'번째 장');files.push({canvas,blob,url:URL.createObjectURL(blob),name:'daesatu-cardnews-'+String(i+1).padStart(2,'0')+'.jpg'})}
 return files}
function carToUpload(){const c=carState();if(!c.files.length){feedback('먼저 캐러셀 이미지를 만들어 주세요.',true);return}
 upSync();const why=upHold('carousel');if(why){feedback(why,true);return}
 upFill('carousel',c.files.map(f=>new File([f.blob],f.name,{type:'image/jpeg'})),{caption:carPostText(c)});
 for(const item of UP.cards.carousel.items){item.width=CAR_W;item.height=CAR_H}
 feedback('이미지를 게시 카드에 넣었어요. 순서와 게시 문구를 확인해 주세요.')}

async function carSaveAll(files){for(const f of files){const a=el('a',{href:f.url,download:f.name});document.body.append(a);a.click();a.remove();await new Promise(done=>setTimeout(done,400))}}
async function carCopy(text){try{await navigator.clipboard.writeText(text);feedback('복사했어요.')}catch(e){feedback('복사하지 못했어요. 글을 직접 선택해 복사해 주세요.',true)}}

function carouselStudio(){const c=carState();const status=el('div',{role:'status'});const editor=el('div',{});const output=el('div',{});
 const here=()=>S.car===c&&S.w;
 const local=carAgentLocal();   // 시뮬레이션: 버튼 하나로 만들고, 다 된 뒤 문구만 고쳐 다시 찍는다
 const make=button('문구 만들기',generate,'button');
 const agentMake=button(local?'카드뉴스 만들기':'이미지 에이전트로 디자인까지 자동 만들기',runAgent,local?'button':'button secondary');
 const inputs=CAR_FIELDS.map(([key,label,hint,max])=>{const attrs={id:'f-car-'+key,maxlength:max,placeholder:hint,value:c.input[key],oninput:e=>{c.input[key]=e.target.value}};const node=key==='extra'?el('textarea',{...attrs,rows:3},c.input[key]):el('input',{type:'text',...attrs});return el('div',{class:'field'},el('label',{for:'f-car-'+key},label),node)});
 const handle=el('input',{id:'f-car-handle',type:'text',maxlength:30,placeholder:'예: daesatu_official (비워도 돼요)',value:c.handle,oninput:e=>{c.handle=e.target.value;changed()}});
 let notes=null,drawButton=null;
 function paintStatus(){make.disabled=c.busy!=='';agentMake.disabled=c.busy!=='';make.textContent=c.draft?'문구 다시 만들기':'문구 만들기';status.replaceChildren(...(c.busy==='write'?[waitBox('캐러셀 문구를 쓰고 있어요.',c.since||Date.now(),{expect:60})]:c.busy==='redraw'?[waitBox('고친 문구로 카드를 다시 찍고 있어요. 그림은 그대로 둬요.',c.since||Date.now(),{expect:20})]:c.busy==='agent'?[waitBox(carAgentLocal()?'Claude 가 카드뉴스를 기획하고, GPT 가 캐릭터를 그리고 있어요.':'이미지 에이전트가 카드뉴스를 만들고 있어요. 문구 → 디자인 추천안 3개 → 1안 최종본 순서라 몇 분 걸려요.',c.since||Date.now(),{expect:carAgentLocal()?100:780,progress:()=>c.agentProgress}),...(c.agentPreview?[el('div',{class:'car-preview'},p('⚡ 공식 포즈로 먼저 만든 미리보기예요. GPT 가 캐릭터를 다 그리면 완성본으로 바뀌어요.','hint'),el('div',{class:'car-preview-row'},...c.agentPreview.map((src,i)=>el('img',{src:'data:image/jpeg;base64,'+src,alt:'미리보기 '+(i+1)+'장'}))))]:[])]:c.error?[el('div',{class:'form-error',role:'alert'},c.error)]:[]))}
 function check(){if(!notes)return;const found=carProblems(c.draft,c.used);notes.replaceChildren(...(found.length?[el('div',{class:'info-box warning'},el('strong',{},'이미지를 만들기 전에 고쳐 주세요'),el('ul',{},...found.map(t=>el('li',{},t))))]:[]));drawButton.disabled=found.length>0||c.busy!==''}
 function changed(){if(c.files.length){carDropFiles(c);paintOutput()}check()}
 function paintEditor(){notes=null;editor.replaceChildren();if(!c.draft){if(c.edit)paintAgentEditor();return}const d=c.draft;
  const field=(id,label,value,set,rows)=>el('div',{class:'field'},el('label',{for:id},label),rows?el('textarea',{id,rows,oninput:e=>{set(e.target.value);changed()}},value):el('input',{id,type:'text',value,oninput:e=>{set(e.target.value);changed()}}));
  const cards=d.slides.map((s,i)=>el('fieldset',{class:'car-slide'},el('legend',{},(i+1)+' / '+d.slides.length+' · '+CAR_ROLE[s.role]),field('f-car-h'+i,'제목',s.headline,v=>{s.headline=v}),field('f-car-b'+i,'본문',s.body,v=>{s.body=v},s.role==='recap'?5:2)));
  notes=el('div',{role:'status'});drawButton=button('이 문구로 이미지 만들기',draw,'button');
  editor.append(el('section',{class:'card'},el('h2',{},'2. 문구 고치기'),p('날짜·장소·금액·이름이 맞는지 직접 확인해 주세요. 입력에 없는 숫자는 걸러지지만, 지어낸 말까지는 자동으로 찾지 못해요.','hint'),...cards,
   field('f-car-caption','게시 글',d.caption.text,v=>{d.caption.text=v},8),field('f-car-tags','해시태그 (5개까지)',d.caption.hashtags.join(' '),v=>{d.caption.hashtags=carTags(v)}),field('f-car-alt','표지 대체 글 (화면을 읽어 주는 도구용)',d.alt,v=>{d.alt=v},2),notes,drawButton));check()}
 /* 시뮬레이션 트렌디 카드뉴스: 장별 문구를 고쳐 글자만 다시 찍는다(GPT 그림은 그대로, AI 를 다시 부르지 않는다). */
 function paintAgentEditor(){const e=c.edit;let again=null;
  const mark=()=>{if(again)again.disabled=c.busy!==''};
  const field=(id,label,value,set,max,rows)=>el('div',{class:'field'},el('label',{for:id},label),rows?el('textarea',{id,rows,maxlength:max,oninput:ev=>{set(ev.target.value)}},value):el('input',{id,type:'text',maxlength:max,value,oninput:ev=>{set(ev.target.value)}}));
  const cards=e.slides.map((s,i)=>{const kids=[];
   for(const [k,label,max] of CAR_EDIT_FIELDS){if(k!=='title'&&!String(e.orig[i][k]||'').trim())continue;
    if(k==='title')kids.push(field('f-ce-'+k+i,label,String(s.title).replace(/\\n/g,'\n'),v=>{s.title=v},max,2));
    else kids.push(field('f-ce-'+k+i,label,s[k],v=>{s[k]=v},max,k==='body'?3:0))}
   s.items.forEach((t,j)=>kids.push(field('f-ce-it'+i+'-'+j,'목록 '+(j+1),t,v=>{s.items[j]=v},24)));
   return el('fieldset',{class:'car-slide'},el('legend',{},(i+1)+'번째 장 · '+(CAR_EDIT_LABEL[s.layout]||'내용')),...kids)});
  again=button('고친 문구로 다시 찍기',redraw,'button');mark();
  editor.append(el('section',{class:'card'},el('h2',{},'2. 문구 고치기'),p('그림은 그대로 두고 글자만 다시 올려요. AI 를 다시 부르지 않아서 몇 초면 끝나요. 날짜·장소·금액이 맞는지 직접 확인해 주세요.','hint'),...cards,
   field('f-ce-caption','게시 글',c.agentCaption||'',v=>{c.agentCaption=v},2200,8),again))}
 async function redraw(){if(c.busy||!c.edit)return;c.busy='redraw';c.since=Date.now();c.error='';paintStatus();paintEditor();
  const e=c.edit;const slides=e.slides.map(s=>({...s,title:String(s.title).split('\n').map(t=>t.trim()).filter(Boolean).slice(0,2).join('\n')}));
  try{const r=await api('/api/marketing/cardnews-redraw',{id:e.id,slides},120000);const files=await carFromAgent(r.slides||[]);if(!files.length)throw new Error('카드 이미지를 받지 못했어요. 다시 눌러 주세요.');carDropFiles(c);c.files=files}
  catch(err){c.error=err.message}finally{c.busy=''}
  if(!here())return;paintStatus();paintEditor();paintOutput();if(!c.error&&c.files.length)output.scrollIntoView({block:'start'})}
 function paintOutput(){output.replaceChildren();if(!c.files.length)return;
  output.append(el('section',{class:'card'},el('h2',{},'3. 내려받기'),el('div',{class:'car-grid'},...c.files.map(f=>el('figure',{},f.canvas,el('figcaption',{},el('a',{class:'button secondary small',href:f.url,download:f.name},'내려받기'))))),
   el('div',{class:'row'},button('카드뉴스 올리기',carToUpload,'button'),button('전부 내려받기',()=>carSaveAll(c.files)),button('게시 글 복사',()=>carCopy(carPostText(c))),c.draft?button('대체 글 복사',()=>carCopy(c.draft.alt)):null),
   p('올리기 화면에서 연결된 인스타그램 계정에 게시할 수 있어요. 계정 연결 전이면 내려받아 번호 순서대로 직접 올리고, AI 를 썼다는 표시를 켜 주세요. 이 결과는 저장되지 않아서 새로고침하면 사라져요.','hint')))}
 async function generate(){if(c.busy)return;c.error='';if(c.input.topic.trim().length<2){c.error='알리고 싶은 주제를 2자 이상 적어 주세요.';paintStatus();return}
  if(c.draft&&!confirm('지금 문구를 버리고 새로 만들까요?'))return;c.busy='write';c.since=Date.now();paintStatus();check();const sent={...c.input};const bgOn=typeof bgStart==='function';if(bgOn)bgStart('instagram','캐러셀 문구','insta','쓰는 중',{expect:60,since:c.since});
  try{const r=await api('/api/marketing/carousel',sent,100000);carDropFiles(c);c.draft=r;c.used=sent;c.agentCaption=null;c.edit=null}catch(e){c.error=e.message}finally{c.busy='';if(bgOn)bgEnd('instagram',c.error?'캐러셀 문구를 쓰지 못했어요: '+c.error:'캐러셀 문구가 다 됐어요. 인스타그램 화면에서 확인해 주세요.','insta',!c.error)}   // 쇼츠를 만드는 동안에도 따로 돈다
  if(!here())return;if(editor.isConnected){paintStatus();paintEditor();paintOutput()}else if(S.page==='insta')render()}
 async function draw(){if(c.busy||carProblems(c.draft,c.used).length)return;c.busy='draw';c.error='';carDropFiles(c);paintOutput();paintStatus();check();const draft=c.draft,before=JSON.stringify([draft,c.handle]);
  try{const files=await carRender(c);if(c.draft!==draft||JSON.stringify([draft,c.handle])!==before){for(const f of files)URL.revokeObjectURL(f.url)}else c.files=files}catch(e){c.error=e.message}finally{c.busy=''}
  if(!here())return;paintStatus();check();paintOutput();if(c.files.length)output.scrollIntoView({block:'start'})}
 /* 이미지 에이전트(king 브랜치에서 가져온 디자인 스튜디오): 문구·디자인·캡션을 한 번에. 끝나면 바로 업로드할 수 있다. */
 async function runAgent(){if(c.busy)return;c.error='';if(c.input.topic.trim().length<2){c.error='알리고 싶은 주제를 2자 이상 적어 주세요.';paintStatus();return}
  if((c.draft||c.files.length)&&!confirm('지금 만든 내용을 버리고 이미지 에이전트로 새로 만들까요?'))return;
  c.busy='agent';c.since=Date.now();c.agentProgress=null;c.agentPreview=null;paintStatus();check();const sent={...c.input};if(typeof bgStart==='function')bgStart('instagram','카드뉴스','insta','만드는 중',{expect:carAgentLocal()?100:780,since:c.since,progress:()=>c.agentProgress});
  const onProgress=p=>{c.agentProgress=p;if(p?.preview&&!c.agentPreview){c.agentPreview=p.preview;paintStatus()}};   // 미리보기는 한 번만 그린다
  try{const r=await api('/api/marketing/cardnews-agent',sent,100000,{onProgress});const files=await carFromAgent(r.slides||[]);if(!files.length)throw new Error('카드 이미지를 받지 못했어요. 다시 눌러 주세요.');
   carDropFiles(c);c.draft=null;c.used=sent;c.files=files;c.agentCaption=String(r.caption||'');
   c.edit=r.edit&&Array.isArray(r.edit.slides)?{id:r.edit.id,slides:r.edit.slides.map(s=>({...s,items:[...(s.items||[])]})),orig:r.edit.slides}:null}
  catch(e){c.error=e.message}finally{c.busy='';c.agentPreview=null;if(typeof bgEnd==='function')bgEnd('instagram',c.error?'카드뉴스를 만들지 못했어요: '+c.error:'카드뉴스가 다 됐어요. 인스타그램 화면에서 확인해 주세요.','insta',!c.error)}   // 유튜브 영상을 만드는 동안에도 따로 돈다
  if(!here())return;if(editor.isConnected){paintStatus();paintEditor();paintOutput();if(c.files.length)output.scrollIntoView({block:'start'})}else if(S.page==='insta')render()}
 paintStatus();paintEditor();paintOutput();
 const sendNote=el('p',{class:'hint'});
 aiWatch(sendNote,()=>{sendNote.textContent=carSendNote()});
 return el('div',{},heading('카드뉴스 만들기','넘겨 보는 게시물의 문구를 AI 가 쓰고, 이미지로 만들어요.'),
  el('section',{class:'card'},el('h2',{},'1. 알릴 내용'),...inputs,el('div',{class:'field'},el('label',{for:'f-car-handle'},'계정 이름 (이미지 아래에 표시)'),handle),el('div',{class:'row'},...(local?[agentMake]:[make,agentMake])),p(local?'Claude 가 문구·구성을, GPT 가 그림을 그려 카드뉴스와 게시 글까지 만들어요. 보통 약 1분 40초 걸려요. 다 되면 장별 문구를 고쳐 글자만 다시 찍을 수 있어요.':'이미지 에이전트가 문구부터 디자인과 게시 글까지 자동으로 만들어요. 무료 AI 라 보통 약 13분 걸려요.','hint'),status,sendNote),editor,output)}
