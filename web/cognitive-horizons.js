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
const knowledgeReview=node('section','horizons-results');
knowledgeReview.id='horizonsKnowledgeReview';knowledgeReview.hidden=true;
knowledgeReview.style.cssText='margin-top:14px;padding:14px;border:1px solid rgba(133,160,255,.3);border-radius:14px;background:rgba(9,20,43,.96)';
const knowledgeHeading=node('h4','','Проверка знания');
const knowledgeIntro=node('p','horizon-policy','Проверь сохранённый материал и источники. Одобрение добавляет его в постоянную память этой сессии.');
const knowledgeLoadWrap=node('div','horizons-actions');
const knowledgeLoad=node('button','secondary','Загрузить знание по ID результата');
knowledgeLoad.id='horizonsKnowledgeLoad';knowledgeLoad.type='button';
const knowledgeStatus=node('p','horizon-policy','Загрузи запись исследования для проверки.');
knowledgeStatus.id='horizonsKnowledgeStatus';knowledgeStatus.setAttribute('role','status');knowledgeStatus.setAttribute('aria-live','polite');
const knowledgeContent=node('div','horizons-results');
knowledgeContent.id='horizonsKnowledgeContent';knowledgeContent.hidden=true;
knowledgeReview.append(knowledgeHeading,knowledgeIntro,knowledgeLoadWrap,knowledgeStatus,knowledgeContent);
knowledgeLoadWrap.append(knowledgeLoad);
$('horizonsWorkflowState').insertAdjacentElement('afterend',knowledgeReview);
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
 try{const session_id=workflowSessionId();const data=await request('/v1/horizons/workflows/'+encodeURIComponent(id)+'?session_id='+encodeURIComponent(session_id));renderWorkflow(data);if(data.next_stage===3)await loadKnowledgeReview();setStatus('Рабочий процесс загружен. Следующий этап: '+(data.next_stage??'нет')+'.');}
 catch(error){setStatus('Не удалось загрузить процесс: '+error.message);}
}
function renderWorkflow(data){
 const box=$('horizonsWorkflowState');box.replaceChildren();
 box.append(node('h4','','Состояние процесса · '+data.status));
 box.append(node('p','', 'Завершено этапов: '+data.checkpoints.length+' из 7. Текущий этап: '+data.current_stage+'. Следующий: '+(data.next_stage??'нет')+'.'));
 for(const item of data.checkpoints||[]){const card=node('article','horizon-card');card.append(node('strong','',item.stage+'. '+item.name),node('p','',item.status+' · '+(item.artifact_type||'решение')),node('small','',item.note||''));box.append(card);}
 box.hidden=false;
 if(data.next_stage)$('horizonsWorkflowStage').value=String(data.next_stage);
 const researchCheckpoint=(data.checkpoints||[]).find(item=>item.stage===2);
 if(data.next_stage===3&&researchCheckpoint?.artifact_id){
  $('horizonsWorkflowArtifact').value=String(researchCheckpoint.artifact_id);
  $('horizonsKnowledgeReview').hidden=false;
 }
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

function renderKnowledgeItem(item){
 const box=$('horizonsKnowledgeContent');box.replaceChildren();
 box.append(node('h5','','Знание №'+item.id+' · '+item.status));
 box.append(node('p','horizon-policy',item.question));
 box.append(node('p','horizon-card',item.summary));
 const sources=node('div','horizons-actions');
 for(const source of item.sources||[]){
  let parsed;try{parsed=new URL(source.url);}catch{continue;}
  if(parsed.protocol!=='https:')continue;
  const link=node('a','',String(source.title||source.domain||source.url));link.style.cssText='color:#9edbff;font-size:12px;overflow-wrap:anywhere';
  link.href=parsed.href;link.target='_blank';link.rel='noopener noreferrer';
  sources.append(link);
 }
 if(sources.childNodes.length){sources.prepend(node('strong','','Источники'));box.append(sources);}
 if(item.decision_note)box.append(node('p','horizon-policy','Комментарий к решению: '+item.decision_note));
 if(item.status==='pending'){
  const actions=node('div','horizons-actions');
  const approve=node('button','','Одобрить и добавить в память');
  const reject=node('button','secondary','Отклонить материал');reject.style.cssText='background:#48252d;border-color:#ff9a9a55;color:#ffd9df';
  approve.type='button';reject.type='button';
  approve.addEventListener('click',()=>decideKnowledgeItem(item.id,'approve',approve,reject));
  reject.addEventListener('click',()=>decideKnowledgeItem(item.id,'reject',approve,reject));
  actions.append(approve,reject);box.append(actions);
 }else{
  box.append(node('p','horizon-policy',item.status==='approved'?'Материал одобрен и добавлен в память этой сессии.':'Материал отклонён и не добавлен в память.'));
 }
 box.hidden=false;
}
async function loadKnowledgeReview(){
 const status=$('horizonsKnowledgeStatus'),box=$('horizonsKnowledgeReview');
 const id=$('horizonsWorkflowArtifact').value.trim();
 box.hidden=false;
 if(!id){status.textContent='Укажи ID результата исследования в поле выше.';return;}
 status.textContent='Загружаю запись знания №'+id+'…';
 $('horizonsKnowledgeContent').hidden=true;
 try{
  const session_id=workflowSessionId();
  if(!session_id||session_id==='default')throw new Error('Нужна подписанная сессия аккаунта. Войди в VERSAL заново.');
  const result=await request('/v1/knowledge/items?session_id='+encodeURIComponent(session_id)+'&status=all&limit=100');
  const item=(result.items||[]).find(value=>String(value.id)===id);
  if(!item)throw new Error('Запись №'+id+' не найдена в текущей сессии. Проверь ID рабочего процесса и войди в тот же аккаунт.');
  renderKnowledgeItem(item);
  status.textContent='Материал загружен. Проверь вывод и источники, затем прими решение.';
 }catch(error){status.textContent='Не удалось загрузить знание: '+error.message;}
}
async function decideKnowledgeItem(id,decision,approve,reject){
 const status=$('horizonsKnowledgeStatus');
 if(decision==='approve'&&!window.confirm('Одобрить знание №'+id+'? Материал будет добавлен в постоянную память этой сессии.'))return;
 if(decision==='reject'&&!window.confirm('Отклонить знание №'+id+'? Оно не будет добавлено в память.'))return;
 approve.disabled=true;reject.disabled=true;status.textContent='Сохраняю решение человека…';
 try{
  const result=await request('/v1/knowledge/items/'+encodeURIComponent(id)+'/decision',{method:'POST',body:JSON.stringify({
   session_id:workflowSessionId(),decision,
   note:decision==='approve'?'Проверено человеком в управляемом цикле развития VERSAL.':'Отклонено человеком в управляемом цикле развития VERSAL.'
  })});
  if(result.status!==(decision==='approve'?'approved':'rejected'))throw new Error('Сервер не подтвердил решение.');
  if(decision==='approve'){
   $('horizonsWorkflowStage').value='3';
   if(!$('horizonsWorkflowNote').value.trim())$('horizonsWorkflowNote').value='Знание №'+id+' проверено и одобрено человеком; можно фиксировать этап 3.';
   status.textContent='Знание одобрено и добавлено в память. Теперь зафиксируй этап 3 кнопкой ниже.';
  }else{
   status.textContent='Знание отклонено. Этап 3 закрыт до появления и одобрения другого материала.';
  }
  await loadKnowledgeReview();
 }catch(error){
  status.textContent='Не удалось сохранить решение: '+error.message;
  approve.disabled=false;reject.disabled=false;
 }
}
$('horizonsKnowledgeLoad').addEventListener('click',loadKnowledgeReview);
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
  if(stage===2){$('horizonsKnowledgeReview').hidden=false;await loadKnowledgeReview();}
  setStatus(stage===2?'Этап 2 сохранён. Номер знания: '+body.artifact_id+'. Материал ожидает проверки человеком.':(data.note||'Этап зафиксирован.'));
 }catch(error){
  setStatus('Не удалось выполнить действие: '+(error?.message||String(error)));
 }finally{
  button.disabled=false;
 }
});
})();