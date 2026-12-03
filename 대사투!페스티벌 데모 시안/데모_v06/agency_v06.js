'use strict';
/* 외주업체: 기관 직원이 초대 링크를 만들고(#join=코드), 외주 담당자는 그 링크로 가입·연락처 인증을 마치면 바로 쓴다.
   외주 계정은 맡긴 기획안만 보고, 최종 선정·SNS 게시·외주 초대는 못 한다. 계약 종료일이 지나면 서버가 막는다.
   초대 코드는 주소의 # 뒤에만 있어 서버 기록에 남지 않고, 가입이 끝나면 주소에서 지운다. */
function joinCode(){const m=/^#join=([A-Za-z0-9_-]{20,64})$/.exec(location.hash);return m?m[1]:''}
function isAgency(){return !!(S.user&&S.user.agency)}
function joinView(code){publicLayout();const card=el('section',{class:'card status-card'},el('h2',{},'외주업체 담당자 가입'),p('초대 정보를 확인하고 있어요.','hint'));
 $('#main').replaceChildren(card);
 api('/api/invite',{code}).then(info=>{
  const method=el('select',{id:'f-method',name:'method'},el('option',{value:'email'},'회사 이메일 인증'),el('option',{value:'phone'},'휴대폰 문자 인증'));
  const contact=field('회사 이메일','contact','email',{maxlength:254,autocomplete:'email'});
  method.addEventListener('change',()=>{contact.input.type=method.value==='email'?'email':'tel';contact.input.value='';contact.wrap.querySelector('label').textContent=method.value==='email'?'회사 이메일':'본인 휴대폰 번호'});
  const form=el('form',{class:'auth-form'},field('로그인 아이디 (영문·숫자)','employee_id','text',{maxlength:40,autocomplete:'username'}).wrap,field('담당자 이름','name','text',{maxlength:50,autocomplete:'name'}).wrap,field('비밀번호 · 12자 이상','password','password',{minlength:12,maxlength:128,autocomplete:'new-password'}).wrap,el('div',{class:'field'},el('label',{for:'f-method'},'인증 방법'),method),contact.wrap,
   el('label',{class:'check-label'},el('input',{name:'consent',type:'checkbox',required:true}),el('span',{},'기관 담당자와 최고관리자가 가입정보·대화·기획안을 열람할 수 있고, 계약 종료일이 지나면 이용이 끝난다는 안내를 확인했습니다.')),submit('가입하고 연락처 인증하기'));
  submitForm(form,async data=>{data.consent=true;data.invite=code;const d=await api('/api/register',data);history.replaceState(null,'','#login');S.user=d.user;render()});
  card.replaceChildren(el('h2',{},'외주업체 담당자 가입'),el('div',{class:'info-box'},info.org_name+'에서 '+info.agency+'에 보낸 초대예요. 이용 기간: '+info.access_until+'까지'),p('로그인할 때 소속 기관은 「'+info.org_name+'」로 고르고, 아이디는 앞에 AG- 를 붙여 입력해요. 예: festa01 → AG-FESTA01','hint'),form)
 }).catch(e=>card.replaceChildren(el('h2',{},'초대 링크를 쓸 수 없어요'),p(e.message),button('로그인 화면으로',()=>{history.replaceState(null,'','#login');S.mode='login';render()},'button secondary')))}
/* 내 기획안 위: 기관 직원이 외주업체를 초대하고, 외주 계정 이용을 끝낸다. */
function agencyPanel(onChange){const box=el('section',{class:'card agency-panel'},el('h2',{},'외주업체'),p('외주업체 담당자를 초대하면, 내가 맡긴 기획안만 보고 함께 작업해요. 최종 선정과 SNS 게시는 기관 담당자만 할 수 있어요.','hint'));
 const owner=S.user.role==='owner';const org=owner?orgField():null;const name=field('외주업체 이름','agency','text',{maxlength:60});
 const max=new Date(Date.now()+365*864e5).toISOString().slice(0,10),min=new Date(Date.now()+864e5).toISOString().slice(0,10);
 const until=field('계약 종료일 (이날까지 이용)','access_until','date',{min,max});
 const out=el('div',{});const form=el('form',{class:'agency-invite'},...(org?[org.wrap]:[]),name.wrap,until.wrap,submit('초대 링크 만들기'));
 submitForm(form,async b=>{const d=await api('/api/agency/invite',b);const link=location.origin+location.pathname+'#join='+d.code;const input=el('input',{readonly:true,value:link,'aria-label':'초대 링크',onfocus:e=>e.target.select()});
  out.replaceChildren(el('div',{class:'info-box'},el('strong',{},d.agency+' 초대 링크'),' · '+d.expires_in_days+'일 안에 한 번만 쓸 수 있어요. 메일·메신저로 담당자에게만 보내 주세요.',input,button('링크 복사',async()=>{try{await navigator.clipboard.writeText(link);feedback('초대 링크를 복사했어요.')}catch{input.select();feedback('표시된 링크를 직접 복사해 주세요.')}},'button secondary small')));form.reset()});
 const list=el('div',{},p('외주 계정을 불러오고 있어요.','hint'));
 const paint=members=>{S.agencyMembers=members;onChange&&onChange();list.replaceChildren(members.length?el('ul',{class:'agency-list'},...members.map(m=>el('li',{},el('span',{},m.name+' · '+m.agency+(owner?' · '+m.org_name:'')+' · ~'+m.access_until+(m.active?'':m.status==='suspended'?' · 이용 끝남':!m.verified?' · 인증 전':' · 기간 끝남')),m.active?button('이용 끝내기',async()=>{if(!confirm(m.name+'('+m.agency+')님의 이용을 지금 끝낼까요? 바로 로그아웃되고, 맡긴 기획안은 되찾아 주세요.'))return;try{paint((await api('/api/agency/end',{user_id:m.id})).members);feedback('이용을 끝냈어요.')}catch(e){feedback(e.message,true)}},'button secondary small'):''))):p('아직 초대한 외주 계정이 없어요.','hint'))};
 api('/api/agency').then(d=>{if(list.isConnected)paint(d.members)}).catch(e=>list.replaceChildren(p(e.message)));
 box.append(form,out,el('h3',{},'초대한 외주 계정'),list);return box}
/* 기획안 카드 아래: 외주에 맡기기 / 되찾기 */
function delegateRow(pl){if(isAgency())return '';
 if(pl.owner_agency)return pl.can_take_back===false?el('p',{class:'hint'},'외주 '+pl.owner_agency+'에 맡긴 기획안이에요.'):el('div',{class:'row plan-assign'},el('span',{class:'hint'},'외주 '+pl.owner_agency+'에 맡긴 기획안이에요.'),button('되찾기',()=>{if(confirm('이 기획안을 외주업체에서 되찾아 내가 담당할까요?'))planAction('/api/plans/delegate',{plan_id:pl.id,user_id:S.user.id},'기획안을 되찾았어요.')},'button secondary small'));
 if(!(pl.mine||S.user.role==='owner'))return '';
 const people=(S.agencyMembers||[]).filter(m=>m.active&&m.org_id===pl.org_id);if(!people.length)return '';
 const select=el('select',{'aria-label':pl.title+' 맡길 외주 담당자'},el('option',{value:''},'맡길 외주 담당자'),people.map(m=>el('option',{value:String(m.id)},m.name+' · '+m.agency)));
 return el('div',{class:'row plan-assign'},select,button('외주에 맡기기',()=>{if(!select.value){feedback('외주 담당자를 선택해 주세요.',true);return}if(confirm('이 기획안을 외주 담당자에게 맡길까요? 맡기는 동안 담당자는 외주 담당자로 바뀌고, 임시저장도 함께 넘어가요.'))planAction('/api/plans/delegate',{plan_id:pl.id,user_id:Number(select.value)},'외주업체에 맡겼어요.')},'button secondary small'))}
