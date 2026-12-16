(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('scientificLabPanel');
if(!panel)return;
const status=$('scientificLabStatus');
const result=$('scientificLabResult');
const server=()=>((localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,''));
const token=()=>localStorage.getItem('nexus_token')||'';
const say=(message,error=false)=>{status.textContent=message;status.dataset.state=error?'error':'ok';};
const node=(tag,cls,value)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=String(value);return el;};
function parsePairs(source,label){
 const pairs={};
 for(const raw of source.split('\n')){
  const line=raw.trim();if(!line||line.startsWith('#'))continue;
  const at=line.indexOf('=');if(at<1)throw new Error(label+': используй формат имя = значение.');
  const key=line.slice(0,at).trim(),value=line.slice(at+1).trim();
  if(!/^[A-Za-z][A-Za-z0-9_]{0,39}$/.test(key))throw new Error(label+': неверное имя «'+key+'».');
  if(!value)throw new Error(label+': пустое значение для «'+key+'».');
  if(Object.prototype.hasOwnProperty.call(pairs,key))throw new Error(label+': повторяется имя «'+key+'».');
  pairs[key]=value;
 }
 return pairs;
}
function numericPairs(source,label){
 const raw=parsePairs(source,label),values={};
 for(const [key,value] of Object.entries(raw)){
  const number=Number(value);
  if(!Number.isFinite(number))throw new Error(label+': «'+key+'» должно быть конечным числом.');
  values[key]=number;
 }
 return values;
}
function readModel(){
 const variables=numericPairs($('scientificVariables').value,'Параметры');
 const outputs=parsePairs($('scientificOutputs').value,'Формулы');
 const overrides=numericPairs($('scientificScenario').value,'Изменения сценария');
 const actuals=numericPairs($('scientificActuals').value,'Фактические данные');
 if(!Object.keys(variables).length)throw new Error('Добавь хотя бы один параметр.');
 if(!Object.keys(outputs).length)throw new Error('Добавь хотя бы одну формулу.');
 for(const key of Object.keys(overrides))if(!Object.prototype.hasOwnProperty.call(variables,key))throw new Error('Сценарий меняет неизвестный параметр: '+key);
 for(const key of Object.keys(actuals))if(!(key in outputs))throw new Error('Фактическое значение относится к неизвестному выходу: '+key);
 const scenarioName=$('scientificScenarioName').value.trim()||'Альтернативный сценарий';
 return {variables,outputs,scenarios:Object.keys(overrides).length?[{name:scenarioName,overrides}]:[],actuals,sensitivity_pct:Number($('scientificSensitivity').value),session_id:localStorage.getItem('nexus_session_id')||'default'};
}
async function request(path,body){
 const key=token();if(!key)throw new Error('Сначала сохрани подключение к API в Профиле.');
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),30000);
 try{
  const response=await fetch(server()+path,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,signal:controller.signal,cache:'no-store'});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||'Ошибка API: HTTP '+response.status);
  return data;
 }catch(error){
  if(error.name==='AbortError')throw new Error('Сервер не ответил за 30 секунд. Повтори попытку.');
  if(error instanceof TypeError)throw new Error('Не удалось связаться с API. Проверь интернет, адрес сервера и авторизацию.');
  throw error;
 }finally{clearTimeout(timer);}
}
function format(value){if(value===null||value===undefined)return '—';if(typeof value!=='number')return String(value);return new Intl.NumberFormat('ru-RU',{maximumSignificantDigits:7}).format(value);}
function render(data){
 result.replaceChildren();
 if(data.status!=='calculated'){result.append(node('p','science-error','Модель отклонена: '+(data.error||'проверь формулы и параметры.')));return;}
 const base=node('article','science-result-card');base.append(node('h4','','Базовый расчёт'));
 for(const [name,value] of Object.entries(data.baseline.predictions))base.append(node('p','science-metric',name+' = '+format(value)));
 result.append(base);
 if(data.scenarios?.length){
  const scenarios=node('article','science-result-card');scenarios.append(node('h4','','Альтернативные сценарии'));
  for(const scenario of data.scenarios){
   scenarios.append(node('strong','',scenario.name+' · '+(scenario.status==='calculated'?'рассчитан':'отклонён')));
   if(scenario.status==='calculated')for(const [name,value] of Object.entries(scenario.predictions))scenarios.append(node('p','science-metric',name+' = '+format(value)));
   else scenarios.append(node('p','science-error',scenario.error||'Ошибка расчёта'));
  }
  result.append(scenarios);
 }
 const sensitivity=node('article','science-result-card');sensitivity.append(node('h4','','Анализ чувствительности'));
 for(const item of data.sensitivity||[]){
  if(item.status==='not_evaluable'){sensitivity.append(node('p','science-error',item.parameter+': '+item.reason));continue;}
  sensitivity.append(node('p','science-metric',item.parameter+' → '+item.output+': влияние до '+format(item.max_absolute_effect)+' (±'+format(item.step)+')'));
 }
 result.append(sensitivity);
 if(data.fit_metrics){
  const metrics=node('article','science-result-card');metrics.append(node('h4','','Сравнение с фактическими данными'));
  metrics.append(node('p','science-metric','MAE: '+format(data.fit_metrics.mae)));
  metrics.append(node('p','science-metric','RMSE: '+format(data.fit_metrics.rmse)));
  metrics.append(node('p','science-metric','MAPE: '+(data.fit_metrics.mape_percent===null?'не рассчитывается при нулевых фактических значениях':format(data.fit_metrics.mape_percent)+'%')));
  for(const [name,error] of Object.entries(data.fit_metrics.errors||{}))metrics.append(node('small','science-meta',name+': ошибка прогноза '+format(error)));
  result.append(metrics);
 }
 result.append(node('p','science-meta','Расчёт детерминированный. Результат зависит от заданных формул; это не научное доказательство и не гарантия будущей точности.'));
}
async function refreshHistory(){
 const host=$('scientificExperimentHistory');if(!host)return;
 host.replaceChildren(node('p','science-meta','Загружаю историю…'));
 try{
  const session=encodeURIComponent(localStorage.getItem('nexus_session_id')||'default');
  const data=await request('/v1/scientific-lab/experiments?session_id='+session+'&limit=30');
  host.replaceChildren();
  if(!data.items?.length){host.append(node('p','science-meta','В этой сессии пока нет сохранённых экспериментов.'));return;}
  for(const item of data.items){
   const card=node('article','science-result-card');
   const title=node('strong','', 'Эксперимент #'+item.id+' · '+(item.created_at||''));
   const state=node('p','science-meta',item.review_status==='validated_by_user'?'Проверено пользователем':item.review_status==='rejected_by_user'?'Отклонено пользователем':'Ожидает проверки');
   const summary=node('p','science-metric',Object.entries(item.result?.baseline?.predictions||{}).map(([k,v])=>k+' = '+format(v)).join(' · '));
   const actions=node('div','science-actions');
   const open=node('button','','Открыть');open.type='button';open.addEventListener('click',()=>restoreExperiment(item));
   const approve=node('button','','Отметить проверенным');approve.type='button';approve.disabled=item.review_status==='validated_by_user';approve.addEventListener('click',()=>markExperiment(item.id,'validated_by_user'));
   const reject=node('button','','Отклонить');reject.type='button';reject.disabled=item.review_status==='rejected_by_user';reject.addEventListener('click',()=>markExperiment(item.id,'rejected_by_user'));
   actions.append(open,approve,reject);card.append(title,state,summary,actions);
   if(item.review_note)card.append(node('small','science-meta','Комментарий: '+item.review_note));
   host.append(card);
  }
 }catch(error){host.replaceChildren(node('p','science-error',error.message||'Не удалось загрузить историю.'));}
}
function restoreExperiment(item){
 const model=item.model||{};
 $('scientificVariables').value=Object.entries(model.variables||{}).map(([k,v])=>k+' = '+v).join('\\n');
 $('scientificOutputs').value=Object.entries(model.outputs||{}).map(([k,v])=>k+' = '+v).join('\\n');
 $('scientificScenarioName').value=model.scenarios?.[0]?.name||'Альтернативный сценарий';
 $('scientificScenario').value=Object.entries(model.scenarios?.[0]?.overrides||{}).map(([k,v])=>k+' = '+v).join('\\n');
 $('scientificActuals').value=Object.entries(model.actuals||{}).map(([k,v])=>k+' = '+v).join('\\n');
 $('scientificSensitivity').value=String(model.sensitivity_pct||0.1);
 render(item.result);say('Эксперимент #'+item.id+' открыт из истории.');
}
async function markExperiment(id,decision){
 try{
  await request('/v1/scientific-lab/experiments/'+id+'/review',{
   session_id:localStorage.getItem('nexus_session_id')||'default',
   decision,
   note:decision==='validated_by_user'?'Отмечено пользователем как проверенное.':'Отклонено пользователем.'
  });
  say(decision==='validated_by_user'?'Отмечено как проверенное пользователем.':'Эксперимент отклонён пользователем.');
  await refreshHistory();
 }catch(error){say(error.message||'Не удалось сохранить отметку.',true);}
}
async function refresh(){
 const button=$('refreshScientificLab');button.disabled=true;say('Проверяю научную лабораторию на сервере…');
 try{const data=await request('/v1/scientific-lab/status');$('scientificLabVersion').textContent=data.version||'—';say('Научная лаборатория доступна. AI-провайдер не требуется.');}
 catch(error){$('scientificLabVersion').textContent='—';say(error.message||'Не удалось проверить лабораторию.',true);}
 finally{button.disabled=false;}
}
$('runScientificSimulation')?.addEventListener('click',async()=>{
 const button=$('runScientificSimulation');button.disabled=true;result.replaceChildren();say('Проверяю формулы и рассчитываю модель…');
 try{const data=await request('/v1/scientific-lab/simulate',readModel());render(data);say(data.status==='calculated'?'Расчёт завершён и сохранён в истории. Рабочая модель и база знаний не изменялись.':'Формула отклонена — проверь результат. ',data.status!=='calculated');if(data.status==='calculated')refreshHistory();}
 catch(error){say(error.message||'Не удалось выполнить расчёт.',true);result.replaceChildren(node('p','science-error',error.message||'Ошибка расчёта.'));}
 finally{button.disabled=false;}
});
$('refreshScientificLab')?.addEventListener('click',refresh);
$('refreshScientificHistory')?.addEventListener('click',refreshHistory);
$('scientificLoadExample')?.addEventListener('click',()=>{
 $('scientificVariables').value='price = 10\nunits = 5\ncost = 20';
 $('scientificOutputs').value='revenue = price * units\nprofit = price * units - cost';
 $('scientificScenarioName').value='Повышение цены';
 $('scientificScenario').value='price = 12';
 $('scientificActuals').value='revenue = 48';
 $('scientificSensitivity').value='0.1';
 say('Пример загружен. Нажми «Рассчитать модель».');
});
panel.querySelectorAll('[data-science-toggle]').forEach(button=>button.addEventListener('click',()=>{
 const target=$(button.dataset.scienceToggle);if(target)target.hidden=!target.hidden;
}));
document.querySelector('[data-versal-module="science"]')?.addEventListener('click',()=>{panel.scrollIntoView({behavior:'smooth',block:'start'});});
refresh();
refreshHistory();
})();