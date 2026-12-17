(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('versalConsciousnessPanel');
const launcher=$('openConsciousness');
const status=$('versalConsciousnessStatus');
let activeForecastId = null;
const goalsBox=$('versalConsciousnessGoals');
const experiencesBox=$('versalConsciousnessExperiences');
const timelineBox=$('versalConsciousnessTimeline');
const DEFAULT_SERVER='https://nexus-ai-api-5zcj.onrender.com';
const config=()=>({
 server:(localStorage.getItem('nexus_server')||DEFAULT_SERVER).replace(/\/+$/,''),
 token:localStorage.getItem('nexus_token')||localStorage.getItem('nexus_service_token')||''
});
const setStatus=value=>{if(status)status.textContent=value};
const make=(tag,className,text)=>{const el=document.createElement(tag);if(className)el.className=className;if(text!==undefined)el.textContent=text;return el};
async function api(path,method='GET',body){
 const {server,token}=config();
 if(!token)throw new Error('Сначала открой настройки профиля и сохрани доступ VERSAL.');
 const headers={Authorization:'Bearer '+token,Accept:'application/json'};
 if(body!==undefined)headers['Content-Type']='application/json';
 const response=await fetch(server+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('Ошибка API HTTP '+response.status));
 return data;
}
function renderGoals(goals){
 goalsBox.replaceChildren();
 if(!goals.length){goalsBox.append(make('p','consciousness-note','Пока нет сохранённых целей. Добавь первую цель выше.'));return;}
 for(const goal of goals){
  const card=make('article','consciousness-entry');
  card.append(make('strong','',goal.title));
  if(goal.description)card.append(make('p','',goal.description));
  card.append(make('small','',('Приоритет: '+goal.priority+'/5')+' · '+(goal.status==='active'?'Активна':goal.status==='paused'?'Приостановлена':goal.status==='completed'?'Завершена':'Отменена')));
  card.append(make('small','', 'Прогресс: '+Number(goal.progress||0)+'%'));
  if(goal.status==='active'){
   const progress=make('input','');progress.type='range';progress.min='0';progress.max='100';progress.step='5';progress.value=String(Number(goal.progress||0));progress.setAttribute('aria-label','Прогресс цели '+goal.title);
   const next=make('input','');next.type='text';next.maxLength=500;next.placeholder='Следующий шаг';next.value=goal.next_step||'';next.setAttribute('aria-label','Следующий шаг по цели '+goal.title);
   const saveProgress=make('button','','Сохранить прогресс');
   saveProgress.type='button';
   saveProgress.addEventListener('click',async()=>{
    saveProgress.disabled=true;
    try{await api('/v1/consciousness/goals/'+encodeURIComponent(goal.id),'PATCH',{progress:Number(progress.value),next_step:next.value});await refresh();}
    catch(error){setStatus(error.message);saveProgress.disabled=false;}
   });
   card.append(progress,next,saveProgress);
   const finish=make('button','','Завершить цель');
   finish.type='button';
   finish.addEventListener('click',async()=>{
    finish.disabled=true;
    try{await api('/v1/consciousness/goals/'+encodeURIComponent(goal.id),'PATCH',{status:'completed'});await refresh();}
    catch(error){setStatus(error.message);finish.disabled=false;}
   });
   card.append(finish);
  }
  goalsBox.append(card);
 }
}
function renderExperiences(items){
 experiencesBox.replaceChildren();
 if(!items.length){experiencesBox.append(make('p','consciousness-note','Журнал пока пуст. Записывай важные наблюдения, решения и исправления.'));return;}
 for(const item of items){
  const card=make('article','consciousness-entry');
  const labels={observation:'Наблюдение',decision:'Решение',outcome:'Результат',correction:'Исправление',reflection:'Размышление'};
  card.append(make('strong','',labels[item.event_type]||item.event_type));
  card.append(make('p','',item.summary));
  if(item.outcome)card.append(make('p','', 'Итог: '+item.outcome));
  if(item.created_at)card.append(make('small','',item.created_at));
  experiencesBox.append(card);
 }
}
function renderForecastChoices(items){
 const select=$('consciousnessForecastToEvaluate');
 if(!select)return;
 const previous=activeForecastId||select.value;
 select.replaceChildren();
 const placeholder=make('option','','Выбери сохранённый прогноз');
 placeholder.value='';
 select.append(placeholder);
 for(const item of items){
  const option=make('option','',String(item.scenario||'Сценарий').slice(0,100)+' · '+(item.horizon||'medium')+' · проверок: '+Number(item.evaluation_count||0));
  option.value=item.id;
  select.append(option);
 }
 if(previous&&items.some(item=>item.id===previous))select.value=previous;
 else if(items.length)select.value=items[0].id;
 activeForecastId=select.value||null;
}
function renderTimeline(events){
 if(!timelineBox)return;
 timelineBox.replaceChildren();
 if(!events.length){timelineBox.append(make('p','consciousness-note','История развития пока пуста. Изменения целей и записи опыта появятся здесь.'));return;}
 const labels={goal_created:'Создана цель',goal_updated:'Изменена цель',experience_observation:'Наблюдение',experience_decision:'Решение',experience_outcome:'Результат',experience_correction:'Исправление',experience_reflection:'Размышление'};
 for(const event of events){
  const card=make('article','consciousness-entry');
  card.append(make('strong','',labels[event.kind]||event.kind||'Событие'));
  if(event.title)card.append(make('p','',event.title));
  if(event.summary)card.append(make('p','',event.summary));
  if(event.outcome)card.append(make('p','','Итог: '+event.outcome));
  if(event.status)card.append(make('small','', 'Статус: '+event.status+' · Прогресс: '+Number(event.progress||0)+'%'));
  if(event.next_step)card.append(make('small','', 'Следующий шаг: '+event.next_step));
  if(event.created_at)card.append(make('small','',event.created_at));
  card.append(make('small','',event.source==='owner_confirmed_goal_change'?'Источник: подтверждённое изменение цели':'Источник: запись владельца'));
  timelineBox.append(card);
 }
}
async function refresh(){
 setStatus('Проверяю состояние функциональной модели…');
 try{
  const [state,goalData,timelineData,forecastData]=await Promise.all([
   api('/v1/consciousness/state'),
   api('/v1/consciousness/goals'),
   api('/v1/consciousness/timeline?limit=100'),
   api('/v1/consciousness/forecasts')
  ]);
  renderForecastChoices(forecastData.items||[]);
  $('consciousnessGoalCount').textContent=String(state.counts?.active_goals??0);
  $('consciousnessExperienceCount').textContent=String(state.counts?.recent_experiences??0);
  $('consciousnessModelVersion').textContent=state.version||'—';
  renderGoals(goalData.goals||state.active_goals||[]);
  renderExperiences(state.recent_experiences||[]);
  renderTimeline(timelineData.events||[]);
  setStatus('Состояние обновлено. Цели и журнал сохраняются на сервере.');
 }catch(error){setStatus('Не удалось загрузить модель состояния: '+error.message);}
}
launcher?.addEventListener('click',()=>{
 if(!panel){setStatus('Панель разума не найдена в разметке. Обнови страницу или сообщи об ошибке.');return;}
 panel.hidden=!panel.hidden;
 launcher.setAttribute('aria-expanded',String(!panel.hidden));
 if(!panel.hidden)refresh();
});
$('closeConsciousness')?.addEventListener('click',()=>{
 panel.hidden=true;
 launcher?.setAttribute('aria-expanded','false');
});
$('refreshConsciousness')?.addEventListener('click',refresh);
$('versalConsciousnessGoalForm')?.addEventListener('submit',async event=>{
 event.preventDefault();
 const title=$('consciousnessGoalTitle').value.trim();
 if(!title){setStatus('Напиши название цели.');return;}
 const button=$('consciousnessGoalSave');button.disabled=true;
 try{
  await api('/v1/consciousness/goals','POST',{
   title,
   description:$('consciousnessGoalDescription').value.trim(),
   priority:Number($('consciousnessGoalPriority').value||3)
  });
  $('versalConsciousnessGoalForm').reset();
  $('consciousnessGoalPriority').value='3';
  await refresh();
 }catch(error){setStatus(error.message);}
 finally{button.disabled=false;}
});
$('versalConsciousnessExperienceForm')?.addEventListener('submit',async event=>{
 event.preventDefault();
 const summary=$('consciousnessExperienceSummary').value.trim();
 const sessionId=localStorage.getItem('nexus_session_id')||'';
 if(!summary){setStatus('Добавь короткую запись.');return;}
 if(sessionId.length<32){setStatus('Сначала открой диалог, чтобы получить идентификатор сессии.');return;}
 const button=$('consciousnessExperienceSave');button.disabled=true;
 try{
  await api('/v1/consciousness/experiences','POST',{
   session_id:sessionId,
   event_type:$('consciousnessExperienceType').value,
   summary,
   outcome:$('consciousnessExperienceOutcome').value.trim()||null
  });
  $('versalConsciousnessExperienceForm').reset();
  await refresh();
 }catch(error){setStatus(error.message);}
 finally{button.disabled=false;}
});

function renderReport(container,report,kind){
 container.replaceChildren();
 const summary=make('p','consciousness-report-summary',report.summary||'Отчёт без итогового резюме.');
 container.append(summary);
 const groups=kind==='analysis'
  ? [['Сильные стороны',report.strengths],['Повторяющиеся ошибки и риски',report.failure_patterns],['Извлечённые уроки',report.lessons],['Следующие действия',report.next_actions]]
  : [['Предположения',report.assumptions],['Неизвестные факторы',report.unknowns]];
 for(const [heading,items] of groups){
  if(!Array.isArray(items)||!items.length)continue;
  container.append(make('strong','consciousness-report-heading',heading));
  const list=make('ul','consciousness-report-list');
  for(const item of items)list.append(make('li','',item));
  container.append(list);
 }
 if(kind==='analysis'&&report.evidence_assessment){
  const evidence=report.evidence_assessment;
  container.append(make('strong','consciousness-report-heading','Качество доказательств'));
  container.append(make('p','consciousness-note','Уровень опоры на записи: '+({low:'низкий',medium:'средний',high:'высокий'}[evidence.confidence]||'низкий')+'. '+(evidence.basis||'Оценка только по сохранённой выборке.')));
  for(const [heading,items] of [['Подтверждается записями',evidence.supported_claims],['Чего не хватает',evidence.evidence_gaps],['Противоречия',evidence.contradictions]]){
   if(!Array.isArray(items)||!items.length)continue;
   container.append(make('strong','consciousness-report-heading',heading));
   const list=make('ul','consciousness-report-list');
   for(const item of items)list.append(make('li','',item));
   container.append(list);
  }

  if(Array.isArray(report.forecast_learning)&&report.forecast_learning.length){
   container.append(make('strong','consciousness-report-heading','Уроки из проверки прогнозов'));
   for(const item of report.forecast_learning){
    const card=make('article','consciousness-entry');
    card.append(make('strong','',item.pattern||'Наблюдение по прогнозам'));
    if(item.adjustment)card.append(make('p','','Как скорректировать подход: '+item.adjustment));
    card.append(make('small','', 'Подтверждающих оценок: '+(item.evidence_record_ids?.length||0)+' · уверенность: '+(item.confidence||'низкая')));
    const sources=(item.evidence_record_ids||[]).map(id=>report.evidence_index?.[id]).filter(Boolean);
    if(sources.length)card.append(make('small','', 'Источники: '+sources.map(source=>(source.date||'дата неизвестна')+' — '+(source.summary||source.kind)).join(' · ')));
    container.append(card);
   }
  }
  const longitudinalGroups=[
   ['Изменение долгосрочных целей',report.goal_evolution,'goal'],
   ['Повторяющиеся и устойчивые интересы',report.interest_signals,'interest'],
   ['Повторяющиеся исправления',report.correction_patterns,'correction']
  ];
  for(const [heading,items,kind] of longitudinalGroups){
   if(!Array.isArray(items)||!items.length)continue;
   container.append(make('strong','consciousness-report-heading',heading));
   for(const item of items){
    const card=make('article','consciousness-entry');
    if(kind==='goal'){
     card.append(make('strong','',item.goal_title||'Цель'));
     card.append(make('p','',item.change_summary||'Изменения зафиксированы в истории.'));
     const trajectories={advancing:'Развивается',stalled:'Застой',regressing:'Откат',mixed:'Смешанная динамика',unclear:'Недостаточно данных'};
     card.append(make('small','', 'Динамика: '+(trajectories[item.trajectory]||'Не определена')+' · Уверенность: '+(item.confidence||'низкая')));
    }else if(kind==='interest'){
     const classes={single_occurrence:'Единичный сигнал',repeated:'Повторяется',long_term_pattern:'Длительный повторяющийся сигнал',unclear:'Неясно'};
     card.append(make('strong','',item.signal||'Сигнал'));
     card.append(make('p','',classes[item.classification]||'Не классифицировано'));
     card.append(make('small','', 'Записи охватывают '+Number(item.evidence_span_days||0)+' дней · уверенность: '+(item.confidence||'низкая')));
     if(item.caveat)card.append(make('p','consciousness-note',item.caveat));
    }else{
     card.append(make('strong','',item.pattern||'Повторяющаяся ошибка'));
     if(item.prevention)card.append(make('p','','Предотвращение: '+item.prevention));
     card.append(make('small','', 'Подтверждений: '+(item.evidence_record_ids?.length||0)+' · уверенность: '+(item.confidence||'низкая')));
    }
    const ids=Array.isArray(item.evidence_record_ids)?item.evidence_record_ids:[];
    const sources=ids.map(id=>report.evidence_index?.[id]).filter(Boolean);
    if(sources.length){
     card.append(make('small','', 'Источники: '+sources.map(source=>(source.date||'дата неизвестна')+' — '+(source.summary||source.kind)).join(' · ')));
    }
    container.append(card);
   }
  }
  if(Array.isArray(report.self_model_proposals)&&report.self_model_proposals.length){
   container.append(make('strong','consciousness-report-heading','Предложения по развитию модели'));
   for(const proposal of report.self_model_proposals){
    const card=make('article','consciousness-entry');
    card.append(make('strong','',proposal.area||'Предложение'));
    if(proposal.current_limit)card.append(make('p','','Текущее ограничение: '+proposal.current_limit));
    if(proposal.proposed_change)card.append(make('p','','Предлагаемое улучшение: '+proposal.proposed_change));
    if(proposal.verification)card.append(make('p','','Проверка: '+proposal.verification));
    card.append(make('small','','Не применено автоматически · требуется одобрение владельца'));
    container.append(card);
   }
  }
  if(Array.isArray(report.verification_plan)&&report.verification_plan.length){
   container.append(make('strong','consciousness-report-heading','План проверки'));
   const list=make('ul','consciousness-report-list');
   for(const item of report.verification_plan)list.append(make('li','',item));
   container.append(list);
  }
 }
 if(kind==='forecast'&&Array.isArray(report.outcomes)){
  container.append(make('strong','consciousness-report-heading','Возможные исходы'));
  for(const outcome of report.outcomes){
   const card=make('article','consciousness-entry');
   card.append(make('strong','',outcome.title+' · вероятность: '+({low:'низкая',medium:'средняя',high:'высокая'}[outcome.likelihood]||'не определена')));
   if(outcome.impact)card.append(make('p','',outcome.impact));
   if(outcome.signals?.length)card.append(make('p','','Ранние сигналы: '+outcome.signals.join('; ')));
   if(outcome.mitigation)card.append(make('p','','Снижение риска: '+outcome.mitigation));
   container.append(card);
  }
  container.append(make('p','consciousness-note','Это сценарная оценка, а не гарантия будущего.'));
 }
}
$('runConsciousnessAnalysis')?.addEventListener('click',async()=>{
 const button=$('runConsciousnessAnalysis');button.disabled=true;
 const target=$('consciousnessAnalysisReport');target.replaceChildren(make('p','consciousness-note','Анализирую сохранённые цели и опыт…'));
 try{
  const result=await api('/v1/consciousness/analyze','POST',{max_records:20});
  if(!result.analyzed){target.replaceChildren(make('p','consciousness-note',result.note||'Недостаточно данных для анализа.'));}
  else{renderReport(target,result.report,'analysis');setStatus('Самоанализ сохранён. Выводы основаны на '+result.report.evidence_count+' записях опыта и '+result.report.goal_count+' целях.');}
 }catch(error){target.replaceChildren(make('p','consciousness-note',error.message));setStatus(error.message);}
 finally{button.disabled=false;}
});
$('runConsciousnessForecast')?.addEventListener('click',async()=>{
 const button=$('runConsciousnessForecast');button.disabled=true;
 const target=$('consciousnessForecastReport');target.replaceChildren(make('p','consciousness-note','Оцениваю сценарий…'));
 try{
  const scenario=$('consciousnessForecastScenario').value.trim();
  const result=await api('/v1/consciousness/forecast','POST',{scenario,horizon:$('consciousnessForecastHorizon').value});
  renderReport(target,result.forecast,'forecast');
  await refresh();
  const choice=$('consciousnessForecastToEvaluate');
  if(choice&&result.id){choice.value=result.id;activeForecastId=result.id;}
  setStatus('Прогноз сохранён. После появления фактического результата его можно проверить и использовать для обучения.');
 }catch(error){target.replaceChildren(make('p','consciousness-note',error.message));setStatus(error.message);}
 finally{button.disabled=false;}
});
$('saveConsciousnessForecastEvaluation')?.addEventListener('click',async()=>{
 const button=$('saveConsciousnessForecastEvaluation');
 const forecastId=$('consciousnessForecastToEvaluate')?.value||'';
 const observedOutcome=$('consciousnessForecastObservedOutcome')?.value.trim()||'';
 const target=$('consciousnessForecastEvaluationStatus');
 if(!forecastId){if(target)target.textContent='Сначала выбери сохранённый прогноз.';return;}
 if(!observedOutcome){if(target)target.textContent='Опиши фактический результат.';return;}
 button.disabled=true;
 try{
  const result=await api('/v1/consciousness/forecasts/'+encodeURIComponent(forecastId)+'/evaluate','POST',{
   outcome_status:$('consciousnessForecastOutcomeStatus').value,
   observed_outcome:observedOutcome,
   evidence_note:$('consciousnessForecastEvidenceNote').value.trim()
  });
  $('consciousnessForecastObservedOutcome').value='';
  $('consciousnessForecastEvidenceNote').value='';
  if(target)target.textContent='Результат сохранён в истории. Исходный прогноз не изменён; независимая проверка не заявляется.';
  await refresh();
  const choice=$('consciousnessForecastToEvaluate');
  if(choice)choice.value=forecastId;
  activeForecastId=forecastId;
  setStatus('Обратная связь по прогнозу сохранена. Запусти самоанализ, чтобы выявить повторяющиеся ошибки прогнозирования.');
 }catch(error){if(target)target.textContent=error.message;setStatus(error.message);}
 finally{button.disabled=false;}
});
$('runConsciousnessLearningCycle')?.addEventListener('click',async()=>{
 const button=$('runConsciousnessLearningCycle');button.disabled=true;
 const sessionId=localStorage.getItem('nexus_session_id')||'';
 try{
  if(!sessionId)throw new Error('Сначала открой диалог VERSAL.');
  setStatus('Провожу регрессионную проверку и анализирую диалог…');
  const tests=await api('/v1/learning/experiments/run','POST',{session_id:sessionId});
  const reflection=await api('/v1/learning/reflect','POST',{session_id:sessionId});
  setStatus('Проверки: '+tests.passed+'/'+tests.total+'. Предложений для ручной проверки: '+(reflection.created||0)+'. Рабочая версия не менялась.');
 }catch(error){setStatus('Цикл улучшения не завершён: '+error.message);}
 finally{button.disabled=false;}
});
$('openSelfLearningFromConsciousness')?.addEventListener('click',()=>{
 $('openSelfLearning')?.click();
});
})();
