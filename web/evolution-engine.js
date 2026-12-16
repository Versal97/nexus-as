(()=>{'use strict';
 const $=id=>document.getElementById(id);
 const panel=$('evolutionEnginePanel');if(!panel)return;
 const sessionId=localStorage.getItem('nexus_session_id')||'default';
 const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
 const message=text=>{const el=$('evolutionEngineMessage');if(el)el.textContent=text;};
 async function request(path,options={}){
  const {server,token}=config();
  if(!server||!token)throw new Error('Сначала сохрани подключение к серверу в настройках профиля.');
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),20000);
  try{
   const response=await fetch(server+path,{...options,signal:controller.signal,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||('Ошибка сервера: HTTP '+response.status));
   return data;
  }catch(error){
   if(error.name==='AbortError')throw new Error('Сервер не ответил за 20 секунд. Проверь доступность Render и нажми «Обновить».');
   if(error instanceof TypeError)throw new Error('Не удалось связаться с сервером. Проверь адрес API, доступность Render и настройки CORS.');
   throw error;
  }finally{clearTimeout(timeout);}
 }
 const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
 async function load(){
  const refresh=$('refreshEvolutionEngine');if(refresh)refresh.disabled=true;
  const state=$('evolutionEngineState');if(state)state.textContent='ПОДКЛЮЧЕНИЕ…';
  message('Проверяю связь с сервером…');
  try{
   const status=await request('/v1/evolution/engine/status?session_id='+encodeURIComponent(sessionId));
   state.textContent=status.state==='operational'?'РАБОТАЕТ':'ОЖИДАНИЕ';
   state.classList.toggle('ready',status.state==='operational');
   $('evolutionCycles').textContent=status.cycles_completed??0;
   $('evolutionPending').textContent=status.proposals?.pending??0;
   $('evolutionApproved').textContent=status.proposals?.approved??0;
   message('Сервер подключён. Загружаю предложения и журнал…');
   const results=await Promise.allSettled([
    request('/v1/evolution/engine/proposals?session_id='+encodeURIComponent(sessionId)+'&status=all&limit=30'),
    request('/v1/evolution/engine/audit?session_id='+encodeURIComponent(sessionId)+'&limit=20'),
    request('/v1/capabilities/registry'),
    request('/v1/evolution/recursive/report?session_id='+encodeURIComponent(sessionId))
   ]);
   if(results[0].status==='fulfilled')renderProposals(results[0].value.items||[]);
   else $('evolutionEngineProposals').replaceChildren(el('p','',results[0].reason.message||'Не удалось загрузить предложения.'));
   if(results[1].status==='fulfilled')renderAudit(results[1].value.items||[]);
   else $('evolutionEngineAudit').textContent=results[1].reason.message||'Не удалось загрузить журнал.';
   if(results[2].status==='fulfilled')renderRegistry(results[2].value);
   else $('evolutionCapabilityRegistry').replaceChildren(el('p','',results[2].reason.message||'Не удалось загрузить реестр возможностей.'));
   if(results[3].status==='fulfilled')renderRecursiveEvolution(results[3].value);
   else $('recursiveEvolutionScorecard').replaceChildren(el('p','',results[3].reason.message||'Контур эволюции пока недоступен.'));
   const failed=results.filter(x=>x.status==='rejected').length;
   const labReady=status.automation?.isolated_candidate_validation===true;
   message(failed?'Движок подключён, но не все данные удалось загрузить. Нажми «Обновить».':'Движок подключён · версия '+status.version+'. Лаборатория кандидатов: '+(labReady?'сравнение базовой и новой версии в отдельном CI-окружении':'не подключена')+'. Production-секреты в испытания не передаются; слияние и деплой вручную.');
  }catch(error){
   state.textContent='НЕТ СВЯЗИ';state.classList.remove('ready');
   message(error.message||'Не удалось подключиться к серверу.');
   $('evolutionEngineProposals').replaceChildren(el('p','', 'Предложения пока недоступны: нет связи с сервером.'));
   $('evolutionEngineAudit').textContent='Журнал недоступен: нет связи с сервером.';
  }finally{if(refresh)refresh.disabled=false;}
 }
 function renderProposals(items){
  const root=$('evolutionEngineProposals');root.replaceChildren();
  if(!items.length){root.append(el('p','', 'Пока нет предложений. Нажми «Запустить анализ».'));return;}
  for(const item of items){
   const card=el('article','evolution-proposal'),title=el('h5','',item.title),meta=el('p','evolution-proposal-meta',(item.risk||'').toUpperCase()+' · '+item.status);
   card.append(title,meta,el('p','',item.problem||''),el('p','',item.proposal||''));
   if(Array.isArray(item.acceptance_criteria)&&item.acceptance_criteria.length){const ul=el('ul');for(const criterion of item.acceptance_criteria)ul.append(el('li','',criterion));card.append(ul);}
   if(item.status==='pending'){
    const actions=el('div','evolution-proposal-actions'),approve=el('button','','Одобрить подготовку'),reject=el('button','reject','Отклонить');
    approve.type=reject.type='button';
    approve.addEventListener('click',()=>decide(item.id,'approve',approve,reject));
    reject.addEventListener('click',()=>decide(item.id,'reject',reject,approve));
    actions.append(approve,reject);card.append(actions);
   }
   root.append(card);
  }
 }
 async function decide(id,decision,button,other){
  button.disabled=true;other.disabled=true;message('Сохраняю решение…');
  try{const data=await request('/v1/evolution/engine/proposals/'+encodeURIComponent(id)+'/decision',{method:'POST',body:JSON.stringify({session_id:sessionId,decision,note:''})});message(data.note||'Решение сохранено.');await load();}
  catch(error){message(error.message||'Не удалось сохранить решение.');button.disabled=false;other.disabled=false;}
 }
 function renderRegistry(data){
  const root=$('evolutionCapabilityRegistry');if(!root)return;root.replaceChildren();
  const counts=data.counts||{};
  root.append(el('p','evolution-registry-counts','Доступно: '+(counts.available??0)+' · Частично: '+(counts.partial??0)+' · Планируется: '+(counts.planned??0)));
  for(const item of data.items||[]){
   const card=el('article','evolution-registry-item'),head=el('div','evolution-registry-head');
   head.append(el('strong','',item.name),el('span','evolution-registry-status status-'+item.status,item.status_label||item.status));
   card.append(head,el('p','',item.execution||''),el('small','', 'Источник: '+(item.source||'не указан')));
   if(item.registered_endpoints?.length)card.append(el('small','', 'API: '+item.registered_endpoints.join(', ')));
   if(item.missing_endpoints?.length)card.append(el('small','', 'Не найдено: '+item.missing_endpoints.join(', ')));
   if(item.test_evidence?.length){
    const evidence=item.test_evidence.map(test=>test.path+' — CI: '+(test.latest_result||'нет данных')+(test.run_url?' · '+test.run_url:'')).join('; ');
    card.append(el('small','', 'Тесты: '+evidence));
   }else card.append(el('small','', 'Автоматический тест: доказательство не подключено.'));
   card.append(el('small','', 'Проверено: '+(item.last_checked_at||data.checked_at||'неизвестно')));
   if(item.conditions?.length)card.append(el('small','evolution-registry-condition','Условия: '+item.conditions.join(' ')));
   root.append(card);
  }
  const ci=data.ci||{};
  if(ci.state==='available'){
   const run=ci.latest_run||{};
   const last=ci.last_successful_run||{};
   root.append(el('p','evolution-registry-note','GitHub Actions: '+(run.conclusion||run.status||'выполняется')+' · последний запуск: '+(run.updated_at||run.created_at||'дата неизвестна')+' · последний успешный: '+(last.updated_at||'ещё не было')));
  }else{
   root.append(el('p','evolution-registry-note','GitHub Actions: результат пока недоступен ('+(ci.message||'источник не ответил')+'). Даты успешного теста не подставляются.'));
  }
  if(data.note)root.append(el('p','evolution-registry-note',data.note));
  const strategyButton=$('runGlobalStrategy');
  if(strategyButton)strategyButton.addEventListener('click',runGlobalStrategy);
 }
 function renderRecursiveEvolution(data){
  const stage=$('recursiveEvolutionStage'),score=$('recursiveEvolutionScorecard'),next=$('recursiveEvolutionNext'),findings=$('recursiveEvolutionFindings');
  if(!stage||!score||!next||!findings)return;
  const labels={stabilize:'СТАБИЛИЗАЦИЯ',instrument:'ИЗМЕРЕНИЕ БАЗОВОГО УРОВНЯ',experiment:'ЗАПУСК ЭКСПЕРИМЕНТОВ',learn_from_results:'АНАЛИЗ РЕЗУЛЬТАТОВ',measured_improvement:'ИЗМЕРЯЕМОЕ УЛУЧШЕНИЕ'};
  stage.textContent=labels[data.stage]||String(data.stage||'СТАТУС НЕИЗВЕСТЕН').toUpperCase();
  score.replaceChildren();
  const c=data.scorecard||{},caps=c.capabilities||{},bench=c.benchmark||{},experiments=c.experiments||{};
  const metrics=[
   ['CI',c.ci==='passed'?'Успешно':c.ci==='attention'?'Требует внимания':'Нет данных'],
   ['Возможности',(caps.available??0)+' / '+(caps.total??0)+' доступны'],
   ['Benchmark',bench.runs?('Δ '+(bench.delta??'—')+' · '+(bench.suite_version||'версия неизвестна')):'Базовая линия отсутствует'],
   ['Эксперименты',(experiments.validated??0)+' подтверждено · '+(experiments.rejected??0)+' отклонено']
  ];
  for(const [name,value] of metrics){const card=el('div','evolution-recursive-metric');card.append(el('small','',name),el('strong','',value));score.append(card);}
  const action=data.next_best_action||{};
  next.replaceChildren(el('strong','', 'Следующий приоритет: '+(action.id||'не определён')),el('p','',action.evidence||''),el('p','',action.action||''),el('small','', 'Приоритет: '+(action.priority??'—')+' · Дополнительные запросы к ИИ: '+(action.provider_calls??0)));
  findings.replaceChildren();
  for(const item of data.ranked_findings||[]){const row=el('article','evolution-registry-item');row.append(el('strong','',item.id+' · '+item.state),el('p','',item.evidence),el('small','',item.action));findings.append(row);}
  const button=$('refreshRecursiveEvolution');
  if(button)button.disabled=false;
 }
 async function refreshRecursiveEvolution(){
  const button=$('refreshRecursiveEvolution'),score=$('recursiveEvolutionScorecard');
  if(button)button.disabled=true;
  if(score)score.replaceChildren(el('p','','Собираю доказательства CI, benchmark и экспериментов…'));
  try{
   const data=await request('/v1/evolution/recursive/report?session_id='+encodeURIComponent(sessionId));
   renderRecursiveEvolution(data);
   message('Контур Recursive Evolution обновлён. Следующий приоритет рассчитан по сохранённым результатам; запросы к модели не выполнялись.');
  }catch(error){if(score)score.replaceChildren(el('p','',error.message||'Не удалось обновить контур эволюции.'));}
  finally{if(button)button.disabled=false;}
 }
 async function runGlobalStrategy(){
  const button=$('runGlobalStrategy'),root=$('globalEvolutionResult');
  if(!button||!root)return;
  button.disabled=true;root.replaceChildren(el('p','evolution-registry-note','VERSAL анализирует глобальные направления развития…'));
  try{
   const data=await request('/v1/evolution/global/strategy',{method:'POST',body:JSON.stringify({focus:'Глобально масштабная эволюция интеллекта, надёжности и архитектуры VERSAL AI'})});
   const report=data.report||{};
   root.replaceChildren(el('h4','',report.title||'Стратегический отчёт'),el('p','',report.summary||''));
   for(const item of report.priorities||[]){
    const card=el('article','evolution-registry-item');
    card.append(el('strong','',item.name),el('p','',item.rationale),el('p','','Следующий шаг: '+item.next_step),el('small','','Горизонт: '+item.horizon+' · Успех: '+(item.success_measure||'не задан')+' · Риск: '+(item.risk||'не оценён')));
    root.append(card);
   }
   root.append(el('p','evolution-registry-note','Отчёт сохранён. Использованы только метаданные возможностей; код не исполнялся, production не менялся. Реализация приоритетов требует отдельного подтверждения.'));
  }catch(error){root.replaceChildren(el('p','',error.message||'Не удалось сформировать стратегический отчёт.'));}
  finally{button.disabled=false;}
 }

 async function loadExperiments(){
  const root=$('evolutionExperiments');if(!root)return;
  try{
   const data=await request('/v1/evolution/lab/experiments?limit=20');
   renderExperiments(data.items||[]);
  }catch(error){root.replaceChildren(el('p','',error.message||'Не удалось загрузить эксперименты.'));}
 }
 function renderExperiments(items){
  const root=$('evolutionExperiments');if(!root)return;root.replaceChildren();
  if(!items.length){root.append(el('p','evolution-registry-note','Экспериментов пока нет. Запусти совет специалистов.'));return;}
  for(const item of items){
   const card=el('article','evolution-registry-item');
   card.append(el('strong','',item.name+' · '+item.status),el('p','',item.hypothesis),el('p','','Метрика: '+item.metric),el('p','','Метод: '+item.method),el('small','','Критерий успеха: '+item.success_threshold));
   if(item.status==='proposed'||item.status==='testing'){
    const evidence=el('textarea','evolution-evidence-input');evidence.placeholder='Что фактически произошло?';evidence.rows=2;
    const metric=el('input','evolution-metric-input');metric.placeholder='Измеренное значение метрики';
    const note=el('textarea','evolution-evidence-input');note.placeholder='Доказательство: ссылка на CI, лог или отчёт';note.rows=2;
    const actions=el('div','evolution-proposal-actions');
    for(const [status,label] of [['testing','Идёт проверка'],['validated','Подтвердить'],['rejected','Отклонить']]){
     const button=el('button',status==='rejected'?'reject':'',label);button.type='button';
     button.addEventListener('click',async()=>{
      if(evidence.value.trim().length<3||note.value.trim().length<3){message('Добавь наблюдаемый результат и доказательство.');return;}
      if(status!=='testing'&&!metric.value.trim()){message('Для итогового решения нужна измеренная метрика.');return;}
      button.disabled=true;
      try{
       await request('/v1/evolution/lab/experiments/'+encodeURIComponent(item.id)+'/result',{method:'POST',body:JSON.stringify({status,observed_result:evidence.value,evidence:note.value,metric_value:metric.value})});
       message('Результат эксперимента сохранён. Следующий совет учтёт это доказательство.');await loadExperiments();
      }catch(error){message(error.message||'Не удалось сохранить результат.');button.disabled=false;}
     });
     actions.append(button);
    }
    card.append(evidence,metric,note,actions);
   }else{
    card.append(el('p','', 'Наблюдение: '+(item.observed_result||'—')),el('small','','Метрика: '+(item.metric_value||'—')+' · Доказательство: '+(item.evidence||'—')));
   }
   root.append(card);
  }
 }
 async function runEvolutionCouncil(){
  const button=$('runEvolutionCouncil'),root=$('evolutionCouncilResult');if(!button||!root)return;
  button.disabled=true;root.replaceChildren(el('p','evolution-registry-note','Три независимых специалиста анализируют задачу; затем председатель сопоставит выводы…'));
  try{
   const data=await request('/v1/evolution/lab/council/review',{method:'POST',body:JSON.stringify({objective:'Развивать VERSAL как глобально масштабную, проверяемую и безопасную интеллектуальную систему'})});
   const report=data.report||{};
   root.replaceChildren(el('h4','',report.title||'Совет специалистов'),el('p','',report.consensus||''));
   for(const role of report.perspectives||[]){const card=el('article','evolution-registry-item');card.append(el('strong','',role.name),el('p','',role.assessment));if(role.risks?.length)card.append(el('small','','Риски: '+role.risks.join(' · ')));root.append(card);}
   if(report.disagreements?.length)root.append(el('p','evolution-registry-note','Разногласия: '+report.disagreements.join(' · ')));
   const experiment=report.experiment||{};
   root.append(el('p','evolution-registry-note','Создан проверяемый эксперимент: '+(experiment.name||'—')+'. Он пока только предложен; выполнение не запускалось.'));
   await loadExperiments();
   message('Совет завершён. Эксперимент сохранён со статусом «предложен».');
  }catch(error){root.replaceChildren(el('p','',error.message||'Не удалось завершить совет специалистов.'));}
  finally{button.disabled=false;}
 }
 function renderAudit(items){
  const root=$('evolutionEngineAudit');root.replaceChildren();
  if(!items.length){root.textContent='Записей пока нет.';return;}
  for(const item of items.slice(0,20)){const row=el('p','',item.event+' · '+item.created_at);root.append(row);}
 }
 $('runEvolutionCycle')?.addEventListener('click',async()=>{
  const button=$('runEvolutionCycle');button.disabled=true;message('VERSAL анализирует состояние системы…');
  try{const data=await request('/v1/evolution/engine/cycles',{method:'POST',body:JSON.stringify({session_id:sessionId})});message('Анализ завершён. Создано новых предложений: '+data.created_count+'.');await load();}
  catch(error){message(error.message||'Не удалось запустить анализ.');}
  finally{button.disabled=false;}
 });
 $('refreshEvolutionEngine')?.addEventListener('click',load);
 $('refreshRecursiveEvolution')?.addEventListener('click',refreshRecursiveEvolution);
 $('runEvolutionCouncil')?.addEventListener('click',runEvolutionCouncil);
 loadExperiments();
 load();
})();