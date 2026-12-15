(()=>{
 const command=document.getElementById('phoneControlCommand');
 const shortcut=document.getElementById('phoneControlShortcut');
 const status=document.getElementById('phoneControlStatus');
 const runText=document.getElementById('runPhoneShortcut');
 const copy=document.getElementById('copyPhoneCommand');
 const planButton=document.getElementById('planPhoneCommand');
 const planNode=document.getElementById('phoneControlPlan');
 const saveButton=document.getElementById('savePhoneRoutine');
 const runPlanButton=document.getElementById('runPhonePlan');
 const routineName=document.getElementById('phoneRoutineName');
 const routinesNode=document.getElementById('phoneRoutinesList');
 const refreshRoutines=document.getElementById('refreshPhoneRoutines');
 if(!command||!shortcut||!status||!runText||!copy||!planButton||!planNode||!saveButton||!runPlanButton||!routineName||!routinesNode)return;
 let currentPlan=null;
 let currentRoutineId=null;
 const setStatus=value=>{status.textContent=value;};
 const config=()=>{
  const server=(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,'');
  const token=localStorage.getItem('nexus_token')||'';
  const sessionId=localStorage.getItem('nexus_session_id')||'default';
  if(!server||!token)throw new Error('Сначала сохрани настройки API в профиле VERSAL.');
  return {server,token,sessionId};
 };
 const buildUrl=input=>{
  const name=shortcut.value.trim();
  if(!name)throw new Error('Укажи точное название команды в приложении «Команды».');
  return 'shortcuts://run-shortcut?'+new URLSearchParams({name,input}).toString();
 };
 const handoff=(payload,needsConfirm=false)=>{
  if(needsConfirm&&!window.confirm('В сценарии есть сообщение или звонок. Передать его в Apple «Команды»? Само действие всё равно должно запросить отдельное подтверждение в ярлыке.'))return;
  try{
   const url=buildUrl(typeof payload==='string'?payload:JSON.stringify(payload));
   setStatus('Передаю данные в Apple «Команды». Выполнение зависит от настройки ярлыка и разрешений iOS.');
   window.location.href=url;
  }catch(error){setStatus(error.message);}
 };
 runText.addEventListener('click',()=>handoff(command.value.trim()));
 copy.addEventListener('click',async()=>{
  try{
   const text=command.value.trim();
   if(!text)throw new Error('Сначала напиши команду для iPhone.');
   if(!navigator.clipboard?.writeText)throw new Error('Копирование недоступно в этом браузере.');
   await navigator.clipboard.writeText(text);setStatus('Текст скопирован.');
  }catch(error){setStatus(error.message||'Не удалось скопировать текст.');}
 });
 document.querySelectorAll('[data-phone-example]').forEach(button=>button.addEventListener('click',()=>{
  command.value=button.getAttribute('data-phone-example')||'';setStatus('Пример загружен. Нажми «Разобрать запрос ИИ».');
 }));
 const makeNode=(tag,className,text)=>{
  const el=document.createElement(tag);if(className)el.className=className;
  if(text!==undefined)el.textContent=text;return el;
 };
 const labels={open_url:'Открыть ссылку',search_web:'Поиск в интернете',create_note:'Создать заметку',create_reminder:'Создать напоминание',set_timer:'Поставить таймер',compose_message:'Подготовить сообщение',make_call:'Подготовить звонок',unsupported:'Не поддерживается'};
 const hasSensitive=plan=>(plan?.actions||[]).some(a=>a.requires_confirmation);
 function renderPlan(plan){
  currentPlan=plan;currentRoutineId=null;planNode.replaceChildren();
  saveButton.disabled=!(plan?.actions?.length);runPlanButton.disabled=!(plan?.actions?.length);
  planNode.append(makeNode('h4','',plan.summary||'План VERSAL'));
  for(const action of (plan.actions||[])){
   const card=makeNode('article','phone-action-card');
   card.append(makeNode('strong','',action.id+'. '+(labels[action.type]||action.type)));
   card.append(makeNode('p','',action.details||action.title||''));
   card.append(makeNode('pre','',JSON.stringify(action.params||{},null,2)));
   if(action.type==='unsupported')card.append(makeNode('p','phone-action-note','Этот шаг не будет передан в iPhone.'));
   else{
    const button=makeNode('button','',action.requires_confirmation?'Подтвердить и передать шаг':'Передать шаг в «Команды»');
    button.type='button';button.addEventListener('click',()=>handoff({versal_phone_action:action},!!action.requires_confirmation));card.append(button);
   }
   planNode.append(card);
  }
  planNode.append(makeNode('p','phone-action-note',plan.execution_note||'План готов. Ничего ещё не выполнено.'));
 }
 async function api(path,options={}){
  const {server,token}=config();
  const response=await fetch(server+path,{...options,headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,...(options.headers||{})},cache:'no-store'});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||('Ошибка API '+response.status));
  return data;
 }
 async function planCommand(){
  const text=command.value.trim();if(text.length<3){setStatus('Напиши, что нужно сделать на iPhone.');return;}
  planButton.disabled=true;planNode.replaceChildren();setStatus('VERSAL анализирует просьбу и строит последовательность…');
  try{const data=await api('/v1/phone/plan',{method:'POST',body:JSON.stringify({command:text})});renderPlan(data.plan);setStatus('План готов. Можно сохранить его или передать весь сценарий в один ярлык.');}
  catch(error){setStatus(error.message||'Не удалось построить план.');}
  finally{planButton.disabled=false;}
 }
 planButton.addEventListener('click',planCommand);
 runPlanButton.addEventListener('click',()=>{
  if(!currentPlan?.actions?.length)return;
  const usable=currentPlan.actions.filter(a=>a.type!=='unsupported');
  if(!usable.length){setStatus('В плане нет поддерживаемых действий.');return;}
  const extra=hasSensitive(currentPlan)?' Внутри Apple «Команды» обязательно оставь ещё одно подтверждение для отправки сообщений и звонков.':'';
  if(!window.confirm('Передать '+usable.length+' шаг(а/ов) одним запуском в Apple «Команды»?'+extra))return;
  handoff({versal_phone_workflow:{name:routineName.value.trim()||'Сценарий VERSAL',actions:usable}},false);
 });
 saveButton.addEventListener('click',async()=>{
  if(!currentPlan?.actions?.length)return;
  const name=routineName.value.trim();if(!name){setStatus('Дай сценарию название.');return;}
  saveButton.disabled=true;
  try{
   const {sessionId}=config();
   const data=await api('/v1/phone/routines',{method:'POST',body:JSON.stringify({session_id:sessionId,name,plan:currentPlan})});
   setStatus('Сценарий «'+data.routine.name+'» сохранён в памяти VERSAL.');
   await loadRoutines();
  }catch(error){setStatus(error.message||'Не удалось сохранить сценарий.');}
  finally{saveButton.disabled=false;}
 });
 async function loadRoutines(){
  routinesNode.replaceChildren();
  try{
   const {sessionId}=config();
   const data=await api('/v1/phone/routines?session_id='+encodeURIComponent(sessionId));
   if(!data.routines?.length){routinesNode.append(makeNode('p','phone-action-note','Пока нет сохранённых сценариев. Сначала разбери запрос и нажми «Сохранить сценарий».'));return;}
   data.routines.forEach(routine=>{
    const card=makeNode('article','phone-routine-card');
    const heading=makeNode('strong','',routine.name);card.append(heading);
    card.append(makeNode('p','',((routine.plan?.actions)||[]).length+' шаг(а/ов)'));
    const controls=makeNode('div','phone-control-actions');
    const use=makeNode('button','primary','Открыть сценарий');use.type='button';
    use.addEventListener('click',()=>{routineName.value=routine.name;currentRoutineId=routine.id;renderPlan(routine.plan);currentRoutineId=routine.id;setStatus('Сценарий загружен. Проверь шаги перед запуском.');});
    const remove=makeNode('button','','Удалить');remove.type='button';
    remove.addEventListener('click',async()=>{
     if(!window.confirm('Удалить сценарий «'+routine.name+'»?'))return;
     try{const {sessionId}=config();await api('/v1/phone/routines/'+encodeURIComponent(routine.id)+'?session_id='+encodeURIComponent(sessionId),{method:'DELETE'});setStatus('Сценарий удалён.');await loadRoutines();}
     catch(error){setStatus(error.message||'Не удалось удалить сценарий.');}
    });
    controls.append(use,remove);card.append(controls);routinesNode.append(card);
   });
  }catch(error){routinesNode.append(makeNode('p','phone-action-note',error.message||'Не удалось загрузить сценарии.'));}
 }
 refreshRoutines?.addEventListener('click',loadRoutines);
 loadRoutines();
})();