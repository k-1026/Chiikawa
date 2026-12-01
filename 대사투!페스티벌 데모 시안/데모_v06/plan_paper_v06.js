/* 최종 기획안을 제출 양식(A4) 모양으로 쪽마다 보여 준다.
   본문과 글꼴·표 모양은 서버가 PDF 를 만들 때 쓰는 것을 그대로 받는다. 쪽 나눔만 화면에서 계산한다. */
const PAPER={key:'',data:null,loading:null,page:0,scale:0};
const PAPER_W=794,PAPER_H=1123,PAPER_PAD={top:64,side:60,bottom:72};   // A4, @page 여백 17mm 16mm 19mm (96dpi)
const PAPER_CSS=`.stack{width:${PAPER_W}px;margin:0 auto}.doc{margin:0}
.sheet{position:relative;width:${PAPER_W}px;min-height:${PAPER_H}px;padding:${PAPER_PAD.top}px ${PAPER_PAD.side}px ${PAPER_PAD.bottom}px;background:#fff;box-shadow:0 2px 14px rgba(30,20,60,.18);margin:0 0 18px;text-align:left}
.sheet-body{display:flow-root}.sheet-no{position:absolute;left:0;right:0;bottom:26px;text-align:center;font-size:9pt;color:#81788D}
.sheet-body>.newpage:first-child,.sheet-body>h2:first-child{margin-top:0}`;

/* 쪽 나누기. 화면을 다루는 일은 모두 io 가 한다(시험에서는 가짜 io).
   장 제목은 새 쪽에서 시작하고, 제목은 쪽 끝에 혼자 남기지 않으며, 긴 표는 줄 단위로 나눈다. */
function paperPaginate(nodes,io){
 const pages=[io.newPage()];let page=pages[0],held=0;   // held: 이 쪽에 있는 것이 모두 제목이면 그 개수
 const turn=()=>{
  const carry=[];while(io.items(page)&&io.kind(io.last(page))!=='block'&&io.kind(io.last(page))!=='table')carry.unshift(io.pop(page));
  if(!io.items(page)){for(const n of carry)io.add(page,n);carry.length=0}
  page=io.newPage();pages.push(page);for(const n of carry)io.add(page,n);held=carry.length};
 const onlyHeads=()=>io.items(page)===held;
 const put=node=>{io.add(page,node);if(io.fits(page))return true;io.pop(page);return false};
 const split=table=>{
  let part=io.shell(table);io.add(page,part);
  for(const row of io.rows(table)){
   io.addRow(part,row);if(io.fits(page))continue;
   if(io.rowCount(part)>1){io.popRow(part);page=io.newPage();pages.push(page);held=0;part=io.shell(table);io.add(page,part);io.addRow(part,row);continue}
   io.popRow(part);io.pop(page);
   if(io.items(page)&&!onlyHeads())turn();
   part=io.shell(table);io.add(page,part);io.addRow(part,row)}};
 for(const node of nodes){
  const kind=io.kind(node);
  if(kind==='break'){if(io.items(page)){page=io.newPage();pages.push(page);held=0}continue}
  if(kind==='newpage'&&io.items(page)){page=io.newPage();pages.push(page);held=0}
  const isHead=kind==='head'||kind==='newpage';
  const placed=()=>{if(isHead&&held===io.items(page)-1)held++};
  if(put(node)){placed();continue}
  if(kind==='table'&&!io.keep(node)){split(node);continue}
  if(io.items(page)&&!onlyHeads()){turn();if(put(node)){placed();continue}}
  if(kind==='table'){split(node);continue}
  io.add(page,node);placed();   // 한 쪽보다 큰 것은 그대로 둔다
 }
 if(pages.length>1&&!io.items(pages[pages.length-1]))pages.pop();
 return pages;
}

/* 진짜 화면에서 쪽 나누기 */
function paperDomIo(stack){
 const make=tag=>document.createElement(tag);
 return {
  newPage(){const sheet=make('div');sheet.className='sheet';const body=make('div');body.className='sheet-body';sheet.append(body);stack.append(sheet);return body},
  items:page=>page.children.length,add:(page,n)=>page.append(n),last:page=>page.lastElementChild,
  pop(page){const n=page.lastElementChild;n.remove();return n},
  fits:page=>page.offsetHeight<=PAPER_H-PAPER_PAD.top-PAPER_PAD.bottom,
  kind:n=>n.matches('.pb')?'break':n.matches('h2.newpage')?'newpage':n.matches('h2,h3')?'head':n.matches('table')?'table':'block',
  keep:n=>n.classList.contains('keep'),
  rows:n=>Array.from(n.tBodies[0]?.rows||[]),
  shell(n){const t=n.cloneNode(false);for(const part of n.children)if(part.tagName!=='TBODY')t.append(part.cloneNode(true));t.append(make('tbody'));return t},
  addRow:(t,row)=>t.tBodies[0].append(row.cloneNode(true)),popRow:t=>t.tBodies[0].lastElementChild.remove(),rowCount:t=>t.tBodies[0].rows.length,
 };
}

/* 받은 본문을 종이에 올린다. 화면에 붙은 뒤에 불러야 높이를 잴 수 있다. */
async function paperRender(host,data){
 const root=host.shadowRoot||host.attachShadow({mode:'open'});
 const style=document.createElement('style');style.textContent=data.css+PAPER_CSS;
 const doc=document.createElement('div');doc.className='doc '+data.cls;
 const stack=document.createElement('div');stack.className='stack';doc.append(stack);
 const source=document.createElement('div');source.innerHTML=data.body;   // 서버가 글을 모두 이스케이프해 만든 HTML
 root.replaceChildren(style,doc,source);source.style.display='none';
 await Promise.all(Array.from(source.querySelectorAll('img'),img=>img.decode().catch(()=>{})));
 await document.fonts?.ready;
 const nodes=Array.from(source.children);source.remove();
 const pages=paperPaginate(nodes,paperDomIo(stack));
 pages.forEach((body,i)=>{const no=document.createElement('div');no.className='sheet-no';no.textContent=(i+1)+' / '+pages.length;body.parentNode.append(no)});
 return {stack,sheets:pages.map(body=>body.parentNode)};
}

function paperLoad(plan){
 const goods=typeof pickedGoods==='function'?pickedGoods().map(d=>d.id):[];
 const key=JSON.stringify([S.user?.id,plan,goods]);
 if(PAPER.key!==key){PAPER.key=key;PAPER.data=null;PAPER.loading=null}
 if(PAPER.data)return Promise.resolve(PAPER.data);
 return PAPER.loading||=api('/api/plan-preview',{fields:plan,paper:true},60000).then(data=>{if(PAPER.key===key)PAPER.data=data;return data}).catch(e=>{if(PAPER.key===key)PAPER.loading=null;throw e});
}
function paperForget(){PAPER.key='';PAPER.data=null;PAPER.loading=null;PAPER.page=0;PAPER.scale=0}

/* 보기 창: 목차로 이동, 쪽 넘기기, 크기 조절. fallback 은 미리보기를 못 만들 때 보여 줄 화면이다. */
function paperViewer(plan,fallback,big=false){
 const status=p('제출 양식 모양을 준비하고 있어요…','hint');status.setAttribute('role','status');
 const host=el('div',{class:'paper-host'});const scroll=el('div',{class:'paper-scroll',tabindex:'0','aria-label':'기획안 A4 미리보기'},host);
 const jump=el('select',{class:'paper-jump','aria-label':'목차에서 이동',disabled:true});const where=el('span',{class:'paper-where','aria-live':'polite'},'– / –쪽');
 let view=null;
 const fit=()=>Math.min(1.25,Math.max(.3,(scroll.clientWidth-24)/PAPER_W));
 const topOf=i=>view.sheets[i].getBoundingClientRect().top-scroll.getBoundingClientRect().top+scroll.scrollTop;
 const show=i=>{where.textContent=(i+1)+' / '+view.sheets.length+'쪽';PAPER.page=i};
 const go=i=>{if(!view)return;const n=Math.max(0,Math.min(view.sheets.length-1,i));scroll.scrollTop=topOf(n)-8;show(n)};
 const zoom=scale=>{if(!view)return;const at=PAPER.page;view.stack.style.zoom=scale||fit();PAPER.scale=scale;go(at)};
 const step=d=>zoom(Math.round(Math.max(.3,Math.min(2,(PAPER.scale||fit())+d))*100)/100);
 scroll.addEventListener('scroll',()=>{if(!view)return;const line=scroll.scrollTop+scroll.clientHeight*.35;let i=0;while(i+1<view.sheets.length&&topOf(i+1)<=line)i++;show(i)},{passive:true});
 jump.addEventListener('change',()=>{if(jump.value!=='')go(Number(jump.value));jump.value=''});
 const tools=el('div',{class:'paper-tools'},jump,
  el('div',{class:'paper-group'},button('◀',()=>go(PAPER.page-1),'button secondary small',{'aria-label':'이전 쪽'}),where,button('▶',()=>go(PAPER.page+1),'button secondary small',{'aria-label':'다음 쪽'})),
  el('div',{class:'paper-group'},button('−',()=>step(-.15),'button secondary small',{'aria-label':'작게'}),button('폭 맞춤',()=>zoom(0),'button secondary small'),button('+',()=>step(.15),'button secondary small',{'aria-label':'크게'}),
   big?null:button('크게 보기',()=>paperBig(plan,fallback),'button small')));
 const node=el('section',{class:'card paper-card'+(big?' big':'')},tools,status,scroll,
  p('제출 양식(A4) 모양이에요. 쪽 나눔과 쪽수는 실제 PDF 와 조금 다를 수 있어요. 지금은 검토용 초안이라, 최종 검토를 마친 제출본에서는 초안 안내가 빠지고 검토 담당자·확인일이 들어가요.','hint'),
  el('div',{class:'row'},button('실제 PDF 로 확인',()=>planDoc('full'),'button secondary small')));
 const start=async()=>{
  for(let i=0;i<50&&!node.isConnected;i++)await new Promise(r=>setTimeout(r,20));
  if(!node.isConnected)return;
  try{const data=await paperLoad(plan);if(!node.isConnected)return;const at=PAPER.page;view=await paperRender(host,data);
   const chapters=[el('option',{value:''},'목차에서 이동')];
   view.sheets.forEach((sheet,i)=>{const names=Array.from(sheet.querySelectorAll('h2'),h=>h.textContent);if(i===0)names.unshift('표지');for(const name of names)chapters.push(el('option',{value:String(i)},name+' · '+(i+1)+'쪽'))});
   jump.replaceChildren(...chapters);jump.disabled=false;status.remove();PAPER.page=at;zoom(PAPER.scale);
  }catch(e){if(!node.isConnected)return;status.textContent='A4 모양 미리보기를 만들지 못했어요. 아래는 글만 보는 화면이에요. ('+e.message+')';status.className='form-error';tools.hidden=true;scroll.replaceChildren(fallback())}};
 start();
 return node;
}
function paperBig(plan,fallback){const dialog=$('#guide');dialog.classList.add('paper-dialog');
 dialog.addEventListener('close',()=>dialog.classList.remove('paper-dialog'),{once:true});
 dialog.replaceChildren(el('div',{class:'guide-head'},el('h2',{id:'guide-title'},'기획안 미리보기'),button('닫기',()=>dialog.close(),'button secondary')),paperViewer(plan,fallback,true));dialog.showModal()}
