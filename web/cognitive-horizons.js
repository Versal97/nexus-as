(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('cognitiveHorizonsPanel'),trigger=$('openCognitiveHorizons');
if(!panel||!trigger)return;
const status=$('horizonsStatus'),planButton=$('horizonsPlan'),refreshButton=$('horizonsRefresh');
const safeGet=key=>{try{return window.localStorage.getItem(key)||'';}catch{return '';}};
const config=()=>({server:(safeGet('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,''),token:safeGet('nexus_token')});
const node=(tag,cls,value)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(value!==undefined)n.textContent=value;return n;};
const checkpointButton=$('horizonsWorkflowCheckpoint');
const checkpointFeedback=node('p','horizon-policy','Готов к проверке выбранного этапа.');
checkpointFeedback.setAttribute('role','status');checkpointFeedback.setAttribute('aria-live','polite');
checkpointButton?.insertAdjacentElement('afterend',checkpointFeedback);
const setStatus=value=>{status.textContent=value;checkpointFeedback.textContent=value;};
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
function parseDiscoverySources(raw){
 const sources=[];
 for(const line of raw.split(/\n+/).map(value=>value.trim()).filter(Boolean)){
  const parts=line.split('|');
  if(parts.length<3)continue;
  const title=parts.shift().trim(),url=parts.shift().trim(),excerpt=parts.join('|').trim();
  let host='';
  try{const parsed=new URL(url);if(parsed.protocol!=='https:')continue;host=parsed.hostname.toLowerCase().replace(/^www\./,'');}catch{continue;}
  if(title.length>=2&&excerpt.length>=20)sources.push({title,url,excerpt,host});
 }
 if(new Set(sources.map(source=>source.host)).size<2)throw new Error('Нужно минимум два источника с разными HTTPS-доменами. Формат строки: Название | HTTPS-ссылка | выдержка не короче 20 символов.');
 return sources.slice(0,12).map(({title,url,excerpt})=>({title,url,excerpt}));
}
$('horizonsWorkflowCheckpoint').addEventListener('click',async()=>{
 const button=$('horizonsWorkflowCheckpoint');
 button.disabled=true;
 try{
  const id=$('horizonsWorkflowId').value.trim();
  if(!id)throw new Error('Сначала создай или загрузи рабочий процесс.');
  const stage=Number($('horizonsWorkflowStage').value);
  const decision=$('horizonsWorkflowDecision').value;
  const body={
   session_id:workflowSessionId(),
   stage,
   artifact_id:$('horizonsWorkflowArtifact').value.trim(),
   note:$('horizonsWorkflowNote').value.trim()
  };
  if(stage===7){
   if(!decision)throw new Error('Для этапа 7 выбери решение человека.');
   body.decision=decision;
  }else if(decision){
   throw new Error('Решение approve/reject допустимо только на этапе 7.');
  }
  if(stage===2&&!body.artifact_id){
   if(!body.session_id||body.session_id==='default')throw new Error('Нет действующей подписанной сессии. Войди в VERSAL заново.');
   setStatus('Проверяю источники и сохраняю бесплатное исследование…');
   const sourceText=$('horizonsWorkflowNote').value.trim()||$('horizonsEvidence').value;
   const sources=parseDiscoverySources(sourceText);
   const research=await request('/v1/unified-core/discovery/run',{method:'POST',body:JSON.stringify({
    session_id:body.session_id,
    question:$('horizonsObjective').value.trim()||'Исследование VERSAL AI',
    sources
   })});
   if(research.status!=='pending_review'||!research.run_persisted||!Number.isInteger(research.knowledge_id)
      ||research.provider_calls!==0||research.paid_api_required!==false
      ||research.automatic_approval!==false||research.memory_writes!==false){
    throw new Error('Сервер не подтвердил безопасное сохранение исследования. Этап не зафиксирован.');
   }
   body.artifact_id=String(research.knowledge_id);
   $('horizonsWorkflowArtifact').value=body.artifact_id;
   if(!body.note)body.note='Бесплатный Discovery Engine: pending_review. Источники требуют проверки человеком; память не изменялась.';
   setStatus('Исследование сохранено. Проверяю фиксацию этапа 2…');
  }
  const data=await request('/v1/horizons/workflows/'+encodeURIComponent(id)+'/checkpoint',{method:'POST',body:JSON.stringify(body)});
  renderWorkflow(data);
  setStatus(stage===2?'Этап 2 сохранён. Номер знания: '+body.artifact_id+'. Материал ожидает проверки человеком.':(data.note||'Этап зафиксирован.'));
 }catch(error){
  setStatus('Не удалось выполнить действие: '+(error?.message||String(error)));
 }finally{
  button.disabled=false;
 }
});
})();