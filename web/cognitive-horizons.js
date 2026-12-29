(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('cognitiveHorizonsPanel'),trigger=$('openCognitiveHorizons');
if(!panel||!trigger)return;
const status=$('horizonsStatus'),planButton=$('horizonsPlan'),refreshButton=$('horizonsRefresh');
const safeGet=key=>{try{return window.localStorage.getItem(key)||'';}catch{return '';}};
const config=()=>({server:(safeGet('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,''),token:safeGet('nexus_token')});
const node=(tag,cls,value)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(value!==undefined)n.textContent=value;return n;};
const setStatus=value=>{status.textContent=value;};
async function request(path,options={}){
 const {server,token}=config();if(!token)throw new Error('Сначала войди в VERSAL и сохрани доступ в профиле.');
 const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,'Accept':'application/json','Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
 const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||('Ошибка API: HTTP '+response.status));return data;
}
function renderInventory(data){
 const box=$('horizonsInventory');box.replaceChildren();
 box.append(node('h4','','Все 20 направлений'));
 for(const item of data.horizons||[]){const card=node('article','horizon-card');card.append(node('strong','',item.number+'. '+item.name),node('p','',item.purpose));box.append(card);}
 box.hidden=false;
}
function renderPipeline(items){
 const box=$('horizonsPipeline');box.replaceChildren();
 box.append(node('h4','','Маршрут выполнения между модулями VERSAL'));
 for(const item of items||[]){const card=node('article','horizon-card');card.append(node('strong','',item.stage+'. '+item.name),node('p','',item.endpoint),node('small','',item.gate));box.append(card);}
 box.hidden=!items?.length;
}
function renderPlan(data){
 const box=$('horizonsResults');box.replaceChildren();
 box.append(node('h4','','План развития · выбрано '+data.selected_count+' из 20'));
 for(const item of data.selected_horizons||[]){const card=node('article','horizon-card');card.append(node('strong','',item.number+'. '+item.name),node('p','',item.purpose),node('small','', 'Результат: '+item.deliverable));box.append(card);}
 renderPipeline(data.handoff_pipeline);
 if(data.uncertainty_register?.length)box.append(node('p','horizon-warning','Что нужно уточнить: '+data.uncertainty_register.join(' · ')));
 box.append(node('p','horizon-policy','Политика: без вызовов провайдеров, записи памяти, выполнения кода и изменений production. Одобрение человека обязательно.'));
 box.hidden=false;
}
let ai6ReadOnlyCheckDone=false;
let ai6ReadOnlyCheckInFlight=null;
async function runAI6ReadOnlyAdapters(){
 if(ai6ReadOnlyCheckDone)return 'AI6: память и контекст уже проверены в этой загрузке.';
 if(ai6ReadOnlyCheckInFlight)return ai6ReadOnlyCheckInFlight;
 const session_id=workflowSessionId();
 if(!session_id||session_id==='default')throw new Error('Нет подписанной сессии аккаунта.');
 ai6ReadOnlyCheckInFlight=(async()=>{
  const [memory,context]=await Promise.all([
   request('/v1/cognition/ai6/run/memory',{method:'POST',body:JSON.stringify({session_id,query:'Проверка доступности памяти VERSAL AI 6',limit:3,max_chars:512})}),
   request('/v1/cognition/ai6/run/context',{method:'POST',body:JSON.stringify({session_id,message:'Проверка доступности контекста VERSAL AI 6',max_chars:2000})})
  ]);
  const safe=result=>result?.execution?.memory_read===true
   &&result.execution.memory_write===false
   &&result.execution.access_analytics_write===false
   &&result.execution.provider_calls===0
   &&result.execution.code_execution===false
   &&result.execution.external_actions===false
   &&result.execution.model_training===false;
  if(memory.adapter_id!=='session_memory_retrieval'||context.adapter_id!=='session_context_retrieval'||!safe(memory)||!safe(context)){
   throw new Error('Ответ адаптера не прошёл проверку read-only гарантий.');
  }
  ai6ReadOnlyCheckDone=true;
  return 'AI6: память и контекст проверены; только чтение, без записей и внешних действий.';
 })();
 try{return await ai6ReadOnlyCheckInFlight;}
 finally{ai6ReadOnlyCheckInFlight=null;}
}
async function loadStatus(){
 refreshButton.disabled=true;setStatus('Проверяю API и загружаю 20 направлений…');
 try{
  const data=await request('/v1/horizons/status');renderInventory(data);
  let message='Модуль доступен: '+data.count+' направлений, версия '+data.version+'. Маршрут модулей: '+(data.integration?.handoff_pipeline_available?'подготовлен':'не подтверждён')+'.';
  try{message+=' '+await runAI6ReadOnlyAdapters();}
  catch(error){message+=' AI6 read-only тест заблокирован: '+error.message;}
  setStatus(message);
 }
 catch(error){setStatus('Не удалось проверить модуль: '+error.message);}
 finally{refreshButton.disabled=false;}
}
function show(open){panel.hidden=!open;trigger.setAttribute('aria-expanded',String(open));if(open)loadStatus();}
trigger.addEventListener('click',()=>show(panel.hidden));
$('closeCognitiveHorizons')?.addEventListener('click',()=>show(false));
refreshButton.addEventListener('click',loadStatus);
planButton.addEventListener('click',async()=>{
 const objective=$('horizonsObjective').value.trim();if(objective.length<3){setStatus('Опиши цель минимум тремя символами.');return;}
 planButton.disabled=true;$('horizonsResults').hidden=true;setStatus('Формирую план по 20 направлениям…');
 try{const evidence=$('horizonsEvidence').value.split(/\n+/).map(x=>x.trim()).filter(Boolean).slice(0,30);
 const data=await request('/v1/horizons/plan',{method:'POST',body:JSON.stringify({objective,context:$('horizonsContext').value,constraints:[],evidence,stakes:$('horizonsStakes').value,max_horizons:20})});
 renderPlan(data);setStatus('План сформирован. Это проектный план, а не результат уже выполненных исследований.');}
 catch(error){setStatus('Не удалось построить план: '+error.message);}
 finally{planButton.disabled=false;}
});

function workflowSessionId(){
 const id=safeGet('nexus_session_id');
 if(id)return id;
 if(safeGet('nexus_account_email'))throw new Error('Защищённая сессия аккаунта не найдена. Выйди и войди в VERSAL заново.');
 return 'default';
}
async function loadWorkflow(){
 const id=$('horizonsWorkflowId').value.trim();if(!id){setStatus('Укажи ID рабочего процесса.');return;}
 try{const session_id=workflowSessionId();const data=await request('/v1/horizons/workflows/'+encodeURIComponent(id)+'?session_id='+encodeURIComponent(session_id));renderWorkflow(data);setStatus('Рабочий процесс загружен. Следующий этап: '+(data.next_stage??'нет')+'.');}
 catch(error){setStatus('Не удалось загрузить процесс: '+error.message);}
}
function renderWorkflow(data){
 const box=$('horizonsWorkflowState');box.replaceChildren();
 box.append(node('h4','','Состояние процесса · '+data.status));
 box.append(node('p','', 'Завершено этапов: '+data.checkpoints.length+' из 7. Текущий этап: '+data.current_stage+'. Следующий: '+(data.next_stage??'нет')+'.'));
 for(const item of data.checkpoints||[]){const card=node('article','horizon-card');card.append(node('strong','',item.stage+'. '+item.name),node('p','',item.status+' · '+(item.artifact_type||'решение')),node('small','',item.note||''));box.append(card);}
 box.hidden=false;
 if(data.next_stage)$('horizonsWorkflowStage').value=String(data.next_stage);
}
$('horizonsWorkflowCreate').addEventListener('click',async()=>{
 const objective=$('horizonsObjective').value.trim();if(objective.length<3){setStatus('Сначала введи цель.');return;}
 const button=$('horizonsWorkflowCreate');button.disabled=true;setStatus('Создаю сохраняемый рабочий процесс…');
 try{const session_id=workflowSessionId();const data=await request('/v1/horizons/workflows',{method:'POST',body:JSON.stringify({session_id,objective,context:$('horizonsContext').value,evidence:$('horizonsEvidence').value.split(/\n+/).map(x=>x.trim()).filter(Boolean).slice(0,30),constraints:[],stakes:$('horizonsStakes').value})});
 $('horizonsWorkflowId').value=data.workflow_id;renderWorkflow(data);setStatus('Рабочий процесс создан. Исследование и другие действия не запускались автоматически.');}
 catch(error){setStatus('Не удалось создать процесс: '+error.message);}
 finally{button.disabled=false;}
});
$('horizonsWorkflowRefresh').addEventListener('click',loadWorkflow);
const workflowResearchButton=node('button','', 'Сохранить бесплатное исследование');
workflowResearchButton.type='button';workflowResearchButton.id='horizonsWorkflowResearch';
$('horizonsWorkflowRefresh').insertAdjacentElement('afterend',workflowResearchButton);

$('horizonsWorkflowResearch').addEventListener('click',async()=>{
 const workflowId=$('horizonsWorkflowId').value.trim();
 const objective=$('horizonsObjective').value.trim();
 if(!workflowId){setStatus('Сначала загрузи сохранённый рабочий процесс.');return;}
 if(objective.length<8){setStatus('Укажи исследовательскую задачу минимум из 8 символов.');return;}
 let session_id;
 try{session_id=workflowSessionId();if(!session_id||session_id==='default')throw new Error('Нет подписанной сессии аккаунта.');}
 catch(error){setStatus(error.message);return;}
 const button=$('horizonsWorkflowResearch');button.disabled=true;
 setStatus('Сохраняю бесплатное исследование по исходному коду VERSAL и стандарту NIST…');
 try{
  const research=await request('/v1/knowledge/discovery/run',{method:'POST',body:JSON.stringify({
   session_id,
   question:objective+'\nКонтекст: '+$('horizonsContext').value.trim()+'\nЦель: проверить архитектурные ограничения, безопасность, проверяемость и пробелы интеграции без дублирования модулей.',
   sources:[
    {title:'Исходный код VERSAL Discovery Engine',url:'https://github.com/Versal97/nexus-as/blob/main/backend/app/discovery_engine.py',excerpt:'Реализация Discovery Engine принимает от 2 до 12 материалов, удаляет дубликаты URL, требует минимум два различных домена, сохраняет выдержки в knowledge_research со статусом pending и возвращает pending_review. Модуль явно указывает provider_calls=0, paid_api_required=false, automatic_knowledge_approval=false, automatic_memory_writes=false, code_execution=false и production_changes=false. Самостоятельный веб-поиск этим модулем не выполняется.'},
    {title:'Правила переходов управляемого процесса VERSAL',url:'https://github.com/Versal97/nexus-as/blob/main/backend/app/horizon_workflows.py',excerpt:'В реализации управляемого процесса этап 2 принимается только при наличии записи knowledge_research в той же сессии со статусом pending или approved. Этап 3 допускает переход только для записи со статусом approved. Этапы идут строго по порядку, а решение о выпуске требует отдельного человеческого выбора и пояснения.'},
    {title:'NIST Secure Software Development Framework',url:'https://csrc.nist.gov/Projects/ssdf',excerpt:'NIST SSDF группирует практики в четыре области: подготовка организации, защита программного обеспечения, создание защищённого ПО и реагирование на уязвимости. Подход ориентирован на результаты, риск и применимость к конкретному проекту; он рекомендует проверку дизайна, кода и тестирование, а не универсальный чек-лист без адаптации.'}
   ]
  })});
  if(research.status!=='pending_review'||research.run_persisted!==true||research.provider_calls!==0||research.memory_writes!==false||research.production_changes!==false||research.distinct_domains<2||!research.knowledge_id){
   throw new Error('Discovery Engine вернул результат, не прошедший проверку сохранения и безопасности.');
  }
  $('horizonsWorkflowArtifact').value=String(research.knowledge_id);
  $('horizonsWorkflowStage').value='2';
  const checkpoint=await request('/v1/horizons/workflows/'+encodeURIComponent(workflowId)+'/checkpoint',{method:'POST',body:JSON.stringify({
   session_id,stage:2,artifact_id:String(research.knowledge_id),
   note:'Бесплатный Discovery Engine: запись pending сохранена; источники из 2 доменов; provider_calls=0; автоматическое одобрение и запись в память отсутствуют.'
  })});
  renderWorkflow(checkpoint);
  $('horizonsWorkflowStage').value='3';
  setStatus('Этап 2 выполнен и проверен. Knowledge ID: '+research.knowledge_id+'. Статус pending_review; источники: '+research.distinct_domains+' домена; платных вызовов и записи в память нет. Этап 3 требует твоего отдельного одобрения.');
 }catch(error){
  setStatus('Исследование не завершено: '+error.message);
 }finally{button.disabled=false;}
});

$('horizonsWorkflowCheckpoint').addEventListener('click',async()=>{
 const id=$('horizonsWorkflowId').value.trim();if(!id){setStatus('Сначала создай или загрузи рабочий процесс.');return;}
 const stage=Number($('horizonsWorkflowStage').value),decision=$('horizonsWorkflowDecision').value;
 const body={session_id:workflowSessionId(),stage,artifact_id:$('horizonsWorkflowArtifact').value.trim(),note:$('horizonsWorkflowNote').value.trim()};
 if(stage===7){if(!decision){setStatus('Для этапа 7 выбери решение человека.');return;}body.decision=decision;}
 else if(decision){setStatus('Решение approve/reject допустимо только на этапе 7.');return;}
 const button=$('horizonsWorkflowCheckpoint');button.disabled=true;
 try{const data=await request('/v1/horizons/workflows/'+encodeURIComponent(id)+'/checkpoint',{method:'POST',body:JSON.stringify(body)});renderWorkflow(data);setStatus(data.note||'Этап зафиксирован.');}
 catch(error){setStatus('Этап не принят: '+error.message);}
 finally{button.disabled=false;}
});
})();