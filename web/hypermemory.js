(()=> {
 const panel=document.getElementById('hyperMemoryPanel');if(!panel)return;
 const $=id=>document.getElementById(id);
 const content=$('hyperMemoryContent'),type=$('hyperMemoryType'),tags=$('hyperMemoryTags');
 const consent=$('hyperMemoryConsent'),save=$('hyperMemorySave'),query=$('hyperMemoryQuery');
 const searchButton=$('hyperMemorySearch'),refresh=$('hyperMemoryRefresh');
 const status=$('hyperMemoryStatus'),counts=$('hyperMemoryCounts'),results=$('hyperMemoryResults');
 const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
 const memorySession=()=>localStorage.getItem('nexus_profile_session_id')||(typeof sessionId==='string'?sessionId:'');
 const setStatus=(value,error=false)=>{status.textContent=value;status.dataset.state=error?'error':'ok';};
 const request=async(path,options={})=>{
  const {server,token}=config();if(!token)throw new Error('Сначала подключи VERSAL через настройки профиля.');
  const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})},cache:'no-store'});
  if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||('Ошибка API: HTTP '+response.status));}
  return response;
 };
 const node=(tag,cls,value)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=value;return el;};
 const action=(label,handler)=>{const b=node('button','learning-action reject',label);b.type='button';b.addEventListener('click',handler);return b;};
 async function loadStatus(){
  const sid=memorySession();if(!sid)throw new Error('Не удалось определить область памяти.');
  const data=await (await request('/v1/hypermemory/status?session_id='+encodeURIComponent(sid))).json();
  counts.textContent='Записей: '+data.records_total+' · Активно: '+data.records_active+' · Обращений к памяти: '+data.retrieval_accesses;
 }
 async function search(){
  const sid=memorySession(),term=query.value.trim();if(!sid)throw new Error('Не удалось определить область памяти.');
  if(!term){results.replaceChildren(node('p','learning-empty','Введи слова для поиска.'));return;}
  results.replaceChildren(node('p','learning-empty','Ищу в памяти…'));
  const data=await (await request('/v1/hypermemory/retrieve',{method:'POST',body:JSON.stringify({session_id:sid,query:term,limit:20,max_chars:9000})})).json();
  results.replaceChildren();
  if(!data.items?.length){results.append(node('p','learning-empty','Подходящих записей не найдено.'));return;}
  for(const item of data.items){
   const card=node('article','learning-proposal'),top=node('div','learning-proposal-top');
   top.append(node('span','learning-state',item.memory_type),node('small','', 'Важность '+item.importance+'/5 · уверенность '+Math.round(item.confidence*100)+'%'));
   card.append(top,node('p','learning-content',item.content));
   if(item.tags?.length)card.append(node('p','learning-rationale','Теги: '+item.tags.join(', ')));
   card.append(node('p','learning-rationale','Источник: '+item.source+' · добавлено: '+String(item.created_at||'').slice(0,10)));
   const archive=action('Архивировать',async()=>{
    if(!window.confirm('Архивировать эту запись? Она перестанет попадать в ответы VERSAL.'))return;
    archive.disabled=true;
    try{await request('/v1/hypermemory/records/'+encodeURIComponent(item.id)+'?session_id='+encodeURIComponent(sid),{method:'DELETE'});setStatus('Запись архивирована.');await search();await loadStatus();}
    catch(error){setStatus(error.message||'Не удалось архивировать запись.',true);archive.disabled=false;}
   });
   card.append(archive);results.append(card);
  }
 }
 async function saveRecord(){
  const text=content.value.trim(),sid=memorySession();
  if(!text){setStatus('Напиши, что нужно сохранить.',true);return;}
  if(!consent.checked){setStatus('Подтверди сохранение записи.',true);return;}
  if(!sid){setStatus('Не удалось определить область памяти.',true);return;}
  save.disabled=true;
  try{
   const data=await (await request('/v1/hypermemory/records',{method:'POST',body:JSON.stringify({
    session_id:sid,content:text,memory_type:type.value,tags:tags.value.split(',').map(x=>x.trim()).filter(Boolean).slice(0,12),
    confidence:0.9,importance:4,source:'user_confirmed'
   })})).json();
   content.value='';tags.value='';consent.checked=false;setStatus('Запись сохранена. VERSAL сможет учитывать её при подходящих вопросах. ID: '+data.id);
   await loadStatus();if(query.value.trim())await search();
  }catch(error){setStatus(error.message||'Не удалось сохранить запись.',true);}
  finally{save.disabled=false;}
 }
 async function refreshAll(){
  results.replaceChildren(node('p','learning-empty','Память готова к поиску.'));
  try{await loadStatus();if(query.value.trim())await search();}
  catch(error){counts.textContent='Статистика недоступна.';results.replaceChildren(node('p','learning-empty',error.message||'Не удалось подключиться к памяти.'));}
 }
 save.addEventListener('click',saveRecord);
 searchButton.addEventListener('click',()=>search().catch(e=>setStatus(e.message,true)));
 refresh.addEventListener('click',refreshAll);
 query.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();search().catch(error=>setStatus(error.message,true));}});
 window.versalRefreshHyperMemory=refreshAll;
})();
