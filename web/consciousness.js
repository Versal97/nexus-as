(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('versalConsciousnessPanel');
const launcher=$('openConsciousness');
const status=$('versalConsciousnessStatus');
const goalsBox=$('versalConsciousnessGoals');
const experiencesBox=$('versalConsciousnessExperiences');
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
  if(goal.status==='active'){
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
async function refresh(){
 setStatus('Проверяю состояние функциональной модели…');
 try{
  const [state,goalData]=await Promise.all([
   api('/v1/consciousness/state'),
   api('/v1/consciousness/goals')
  ]);
  $('consciousnessGoalCount').textContent=String(state.counts?.active_goals??0);
  $('consciousnessExperienceCount').textContent=String(state.counts?.recent_experiences??0);
  $('consciousnessModelVersion').textContent=state.version||'—';
  renderGoals(goalData.goals||state.active_goals||[]);
  renderExperiences(state.recent_experiences||[]);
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
})();
