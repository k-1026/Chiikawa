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
