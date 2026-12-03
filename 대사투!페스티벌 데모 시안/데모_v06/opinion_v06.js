/* 의견 보내기: 위쪽 띠의 '의견 보내기' 단추와 창(종류·내용·내가 보낸 의견과 처리 상태),
   모니터링의 '받은 의견' 탭(최신순·상태별 거르기·상태 바꾸기). 사용자가 쓴 내용은 늘 글자로만 넣는다.
   (이름 feedback 은 화면 알림 함수가 이미 쓰고 있어 opinion 으로 짓는다.) */
const OPINION_KINDS={inconvenient:'불편해요',error:'오류가 나요',wish:'바라는 점'}
const OPINION_STATUS={new:'새 의견',seen:'확인함',done:'반영함'}
function opinionWhere(){const page=S.page||'',hit=typeof PAGES!=='undefined'&&PAGES.find(([id])=>id===page);return (hit?page+' · '+hit[1]:page).slice(0,120)}
function opinionWhen(at){return new Date(at*1000).toLocaleString('ko-KR')}
function opinionPill(status){return el('span',{class:'pill opinion-'+status},OPINION_STATUS[status]||status)}
function opinionButton(){return button('의견 보내기',()=>opinionDialog(),'button secondary small opinion-open',{'aria-haspopup':'dialog'})}
function opinionKinds(state){const box=el('div',{class:'choice-chips opinion-kinds',role:'group','aria-label':'의견 종류'});
 const paint=()=>box.replaceChildren(...Object.entries(OPINION_KINDS).map(([k,t])=>button(t,()=>{state.kind=k;paint()},'choice-chip',{'aria-pressed':String(state.kind===k)})));paint();return box}
function opinionMine(items){if(!items.length)return [p('아직 보낸 의견이 없어요.','hint')];
 return [el('ul',{class:'opinion-list'},...items.map(i=>el('li',{},el('div',{class:'opinion-meta'},opinionPill(i.status),el('b',{},OPINION_KINDS[i.kind]||i.kind),el('small',{},opinionWhen(i.created_at))),el('p',{},i.text))))]}
async function opinionLoad(list){try{const d=await api('/api/feedback/mine');list.replaceChildren(...opinionMine(d.items||[]))}catch(e){list.replaceChildren(p(e.message,'form-error'))}}
function opinionSay(note,msg,bad){note.className=bad?'form-error':'hint opinion-sent';note.textContent=msg}
async function opinionSend(state,area,send,note,list){const t=area.value.trim();if(!t)return opinionSay(note,'내용을 적어 주세요.',true);if(send.disabled)return;send.disabled=true;
 try{await api('/api/feedback',{kind:state.kind,text:t,page:opinionWhere()});area.value='';opinionSay(note,'보냈어요. 고맙습니다! 처리 상태는 아래에서 볼 수 있어요.');await opinionLoad(list)}
 catch(e){opinionSay(note,e.message,true)}finally{send.disabled=false}}
async function opinionDialog(){const d=$('#guide'),state={kind:'inconvenient'},where=opinionWhere();
 const area=el('textarea',{id:'f-opinion',name:'text',rows:5,maxlength:1000,required:true,placeholder:'어떤 점이 불편했는지, 어떻게 되면 좋을지 적어 주세요.'});
 const note=el('p',{class:'hint',role:'status'}),send=el('button',{type:'submit',class:'button wide'},'보내기'),list=el('div',{class:'opinion-mine'},p('불러오는 중이에요.','hint'));
 const form=el('form',{class:'opinion-form'},opinionKinds(state),el('div',{class:'field'},el('label',{for:'f-opinion'},'내용 · 1000자까지'),area),note,send);
 form.addEventListener('submit',e=>{e.preventDefault();opinionSend(state,area,send,note,list)});
 d.replaceChildren(el('div',{class:'guide-head'},el('h2',{id:'guide-title'},'의견 보내기'),button('닫기',()=>d.close(),'button subtle')),
  p('쓰다가 불편한 점, 오류, 바라는 점을 알려 주세요.'+(where?' 지금 보던 화면('+where+')이 함께 전달돼요.':''),'hint'),form,el('h3',{},'내가 보낸 의견'),list);
 d.showModal();await opinionLoad(list)}
async function opinionStatus(content,id,status){try{await api('/api/admin/feedback/'+id,{status});feedback('의견 상태를 ‘'+OPINION_STATUS[status]+'’(으)로 바꿨어요.')}catch(e){feedback(e.message,true)}await opinionAdmin(content)}
async function opinionAdmin(content){const d=await api('/api/admin/feedback');if(!content.isConnected)return;
 const filter=S.opinionFilter||'all',items=d.items||[],count=k=>k==='all'?items.length:items.filter(i=>i.status===k).length;
 const shown=items.filter(i=>filter==='all'||i.status===filter);
 const chips=el('div',{class:'choice-chips opinion-filter',role:'group','aria-label':'상태로 거르기'},...[['all','전체'],...Object.entries(OPINION_STATUS)].map(([k,t])=>button(t+' '+count(k),()=>{S.opinionFilter=k;opinionAdmin(content)},'choice-chip',{'aria-pressed':String(filter===k)})));
 const table=el('table',{class:'admin-table opinion-table'},el('thead',{},el('tr',{},...['보낸 때','보낸 사람','종류 · 화면','내용','상태'].map(t=>el('th',{scope:'col'},t))))),body=el('tbody');
 for(const i of shown)body.append(el('tr',{},el('td',{},opinionWhen(i.created_at)),el('td',{},el('strong',{},i.user_name||'알 수 없음'),el('br'),el('small',{},i.org_name||'')),
  el('td',{},OPINION_KINDS[i.kind]||i.kind,el('br'),el('small',{},i.page||'—')),el('td',{class:'opinion-text'},i.text),
  el('td',{},opinionPill(i.status),el('div',{class:'row'},...Object.keys(OPINION_STATUS).filter(s=>s!==i.status).map(s=>button(s==='new'?'새 의견으로':OPINION_STATUS[s],()=>opinionStatus(content,i.id,s),'button secondary small'))))));
 table.append(body);
 content.replaceChildren(el('h2',{},'받은 의견 · 새 의견 '+d.new+'개'),p('사용자가 보낸 불편한 점·오류·바라는 점이에요. 상태를 바꾸면 보낸 사람의 ‘내가 보낸 의견’에도 바로 보여요.','hint'),chips,
  shown.length?el('div',{class:'table-scroll'},table):p(items.length?'이 상태의 의견이 없어요.':'아직 받은 의견이 없어요.','hint'))}
