(()=> {
 const panel=document.getElementById('metaLearningPanel');if(!panel)return;
 const $=id=>document.getElementById(id);
 const ids=['metaAccuracy','metaRelevance','metaClarity','metaReasoning','metaSafety','metaLatency'];
 const session=()=>localStorage.getItem('nexus_profile_session_id')||(typeof sessionId==='string'?sessionId:'');
 const status=$('metaLearningStatus'),counts=$('metaLearningCounts'),result=$('metaLearningResult');
 const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
 const setStatus=(value,error=false)=>{status.textContent=value;status.dataset.state=error?'error':'ok';};
 const request=async(path,options={})=>{
  const {server,token}=config();if(!token)throw new Error('Сначала подключи VERSAL через настройки профиля.');
  const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})},cache:'no-store'});
  if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||('Ошибка API: HTTP '+response.status));}
  return response;
 };
 const node=(tag,cls,value)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=value;return el;};
 async function refresh(){
  try{const data=await (await request('/v1/meta-learning/status?session_id='+encodeURIComponent(session()))).json();counts.textContent='Наблюдений: '+data.observations+' · Стратегий: '+data.strategies+' · Обновление весов: выключено';}
  catch(error){counts.textContent=error.message||'Статистика недоступна.';}
 }
 async function record(){
  const strategy=$('metaStrategyId').value.trim();
  if(!/^[a-z0-9][a-z0-9_-]{0,47}$/.test(strategy)){setStatus('Укажи ID стратегии: латиница, цифры, дефис или подчёркивание.',true);return;}
  const scores={};
  for(const [id,key] of ids.map((id,i)=>[id,['accuracy','relevance','clarity','reasoning','safety','latency'][i]])){
   const raw=$(id).value;if(raw===''){setStatus('Заполни все шесть показателей от 0 до 100.',true);return;}
   const value=Number(raw);if(!Number.isFinite(value)||value<0||value>100){setStatus('Каждый показатель должен быть от 0 до 100.',true);return;}scores[key]=value;
  }
  const sample=Number($('metaSampleCount').value);
  if(!Number.isInteger(sample)||sample<1||sample>1000){setStatus('Размер выборки должен быть от 1 до 1000.',true);return;}
  const button=$('metaRecordObservation');button.disabled=true;
  try{
   const data=await (await request('/v1/meta-learning/observations',{method:'POST',body:JSON.stringify({
    session_id:session(),strategy_id:strategy,scores,sample_count:sample,evaluation_source:$('metaEvaluationSource').value
   })})).json();
   setStatus('Результат сохранён. Наблюдение '+data.id+'. Веса модели не менялись.');await refresh();
  }catch(error){setStatus(error.message||'Не удалось сохранить результат.',true);}
  finally{button.disabled=false;}
 }
 async function recommend(){
  const minimum=Number($('metaMinimumObservations').value);
  if(!Number.isInteger(minimum)||minimum<1||minimum>100){setStatus('Минимум наблюдений должен быть от 1 до 100.',true);return;}
  const button=$('metaGetRecommendation');button.disabled=true;result.replaceChildren(node('p','learning-empty','Сравниваю стратегии…'));
  try{
   const data=await (await request('/v1/meta-learning/recommendation',{method:'POST',body:JSON.stringify({
    session_id:session(),minimum_observations:minimum,baseline_strategy_id:$('metaBaselineStrategy').value.trim()||null
   })})).json();
   result.replaceChildren();
   if(data.status==='insufficient_data'){result.append(node('p','learning-empty',data.reason||'Недостаточно данных.'));setStatus('Пока недостаточно наблюдений.');return;}
   const best=data.recommended_strategy;
   const card=node('article','learning-proposal'),top=node('div','learning-proposal-top');
   top.append(node('span','learning-state','Рекомендация'),node('small','', 'Оценка '+best.score+'/100'));
   card.append(top,node('h4','',best.strategy_id),node('p','learning-rationale','Наблюдений: '+best.observations+' · выборка: '+best.samples));
   for(const [key,value] of Object.entries(best.metrics||{}))card.append(node('p','learning-content',key+': '+value+'/100'));
   if(data.baseline)card.append(node('p','learning-rationale','Разница с базовой стратегией: '+data.score_delta_vs_baseline));
   card.append(node('p','learning-safety','Только рекомендация. Автоматическое изменение стратегии и обновление весов отключены.'));
   result.append(card);setStatus('Сравнение завершено. Требуется человеческая проверка.');
  }catch(error){result.replaceChildren(node('p','learning-empty',error.message||'Не удалось сравнить стратегии.'));setStatus(error.message||'Ошибка сравнения.',true);}
  finally{button.disabled=false;}
 }
 $('metaRecordObservation').addEventListener('click',record);
 $('metaGetRecommendation').addEventListener('click',recommend);
 window.versalRefreshMetaLearning=refresh;
})();
