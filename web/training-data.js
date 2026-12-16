(()=> {
 const panel=document.getElementById('trainingDataPanel'); if(!panel)return;
 const $=id=>document.getElementById(id);
 const prompt=$('trainingPrompt'),answer=$('trainingAnswer'),provenance=$('trainingProvenance');
 const datasetTag=$('trainingDatasetTag'),consent=$('trainingConsent'),submit=$('trainingSubmit');
 const refresh=$('trainingRefresh'),exportButton=$('trainingExport'),status=$('trainingDataStatus');
 const counts=$('trainingDataCounts'),queue=$('trainingDataQueue');
 const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||localStorage.getItem('nexus_service_token')||''});
 const currentSession=()=>typeof sessionId==='string'?sessionId:'';
 const setStatus=(value,error=false)=>{status.textContent=value;status.dataset.state=error?'error':'ok';};
 const request=async(path,options={})=>{
  const {server,token}=config();if(!server||!token)throw new Error('Сначала настрой подключение к API в профиле.');
  const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})},cache:'no-store'});
  if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||('Ошибка API: HTTP '+response.status));}
  return response;
 };
 const node=(tag,cls,value)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=value;return el;};
 const action=(label,kind,handler)=>{const b=node('button','learning-action '+kind,label);b.type='button';b.addEventListener('click',handler);return b;};
 async function load(){
  queue.replaceChildren(node('p','learning-empty','Загружаю примеры…'));
  try{
   const sid=encodeURIComponent(currentSession());if(!sid)throw new Error('Не удалось определить текущую сессию.');
   const [listResponse,statusResponse]=await Promise.all([
    request('/v1/training-data/examples?session_id='+sid+'&status=pending&limit=50'),
    request('/v1/training-data/status?session_id='+sid)
   ]);
   const [listData,statusData]=await Promise.all([listResponse.json(),statusResponse.json()]);
   counts.textContent='Всего: '+statusData.total+' · Ожидают: '+statusData.pending_review+' · Одобрено: '+statusData.approved_for_export+' · Отклонено: '+statusData.rejected;
   exportButton.disabled=!statusData.approved_for_export;
   queue.replaceChildren();
   const items=Array.isArray(listData.items)?listData.items:[];
   if(!items.length){queue.append(node('p','learning-empty','Нет примеров, ожидающих проверки.'));return;}
   for(const item of items){
    const card=node('article','learning-proposal'),top=node('div','learning-proposal-top');
    top.append(node('span','learning-state','Ожидает проверки'),node('small','',item.dataset_tag||'default'));card.append(top);
    for(const message of item.messages||[]){
     const block=node('p','learning-content');block.append(node('strong','', (message.role==='user'?'Запрос: ':'Ответ: ')),document.createTextNode(message.content||''));card.append(block);
    }
    card.append(node('p','learning-rationale','Источник: '+(item.provenance||'не указан')));
    const actions=node('div','learning-actions');
    const approve=action('Одобрить','approve',()=>review(item.id,'approved',approve));
    const reject=action('Отклонить','reject',()=>review(item.id,'rejected',reject));
    actions.append(approve,reject);card.append(actions);queue.append(card);
   }
  }catch(error){queue.replaceChildren(node('p','learning-empty',error.message||'Не удалось загрузить очередь.'));counts.textContent='Статистика недоступна.';exportButton.disabled=true;}
 }
 async function review(id,decision,button){
  if(!window.confirm('Подтвердить: '+(decision==='approved'?'одобрить':'отклонить')+' этот пример?'))return;
  button.disabled=true;
  try{
   const response=await request('/v1/training-data/examples/'+encodeURIComponent(id)+'/review',{method:'POST',body:JSON.stringify({session_id:currentSession(),decision,note:''})});
   const result=await response.json();setStatus(result.status==='approved'?'Пример одобрен.':'Пример отклонён.');await load();
  }catch(error){setStatus(error.message||'Не удалось сохранить решение.',true);button.disabled=false;}
 }
 async function addExample(){
  const userText=prompt.value.trim(),assistantText=answer.value.trim();
  if(!userText||!assistantText){setStatus('Заполни запрос и ответ.',true);return;}
  if(!consent.checked){setStatus('Подтверди права и разрешение на использование данных.',true);return;}
  submit.disabled=true;
  try{
   const response=await request('/v1/training-data/examples',{method:'POST',body:JSON.stringify({
    session_id:currentSession(),messages:[{role:'user',content:userText},{role:'assistant',content:assistantText}],
    provenance:provenance.value,consent_confirmed:true,dataset_tag:datasetTag.value.trim()||'default'
   })});
   const result=await response.json();prompt.value='';answer.value='';consent.checked=false;
   setStatus('Пример добавлен в очередь проверки. ID: '+result.id);await load();
  }catch(error){setStatus(error.message||'Не удалось добавить пример.',true);}
  finally{submit.disabled=false;}
 }
 async function exportData(){
  exportButton.disabled=true;
  try{
   const response=await request('/v1/training-data/export?session_id='+encodeURIComponent(currentSession()));
   const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement('a');
   link.href=url;link.download='versal-approved-training.jsonl';document.body.append(link);link.click();link.remove();URL.revokeObjectURL(url);
   setStatus('Экспорт одобренных примеров подготовлен.');
  }catch(error){setStatus(error.message||'Не удалось экспортировать набор.',true);}
  finally{await load();}
 }
 submit.addEventListener('click',addExample);refresh.addEventListener('click',load);exportButton.addEventListener('click',exportData);
 window.versalRefreshTrainingData=load;
})();
