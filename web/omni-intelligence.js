(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('versalOmniPanel'),trigger=$('openOmniIntelligence');
if(!panel||!trigger)return;
const status=$('omniStatus'),runButton=$('omniRun'),refreshButton=$('omniRefresh');
const providers=[...panel.querySelectorAll('input[name="omniProvider"]')];
const config=()=>({
 server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,''),
 token:localStorage.getItem('nexus_service_token')||localStorage.getItem('nexus_token')||''
});
const setStatus=(message)=>{status.textContent=message;};
const make=(tag,className,text)=>{const node=document.createElement(tag);if(className)node.className=className;if(text!==undefined)node.textContent=text;return node;};
async function request(path,options={}){
 const {server,token}=config();
 if(!token)throw new Error('Сначала войди в VERSAL и сохрани доступ в профиле.');
 const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,'Accept':'application/json','Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('Ошибка API: HTTP '+response.status));
 return data;
}
function showPanel(open){
 panel.hidden=!open;
 trigger.setAttribute('aria-expanded',String(open));
 if(open)loadStatus();
}
trigger.addEventListener('click',()=>showPanel(panel.hidden));
$('closeOmni')?.addEventListener('click',()=>showPanel(false));
async function loadStatus(){
 refreshButton.disabled=true;setStatus('Проверяю модуль и доступность провайдеров…');
 try{
  const data=await request('/v1/omni-intelligence/status');
  const ready=(data.providers||[]).filter(item=>item.configured).map(item=>item.id);
  const configured=new Set(ready);
  providers.forEach(input=>{input.disabled=!configured.has(input.value);if(!configured.has(input.value))input.checked=false;});
  $('omniProviderStatus').textContent=(data.providers||[]).map(item=>(item.id||'провайдер')+': '+(item.configured?'подключён':'не настроен')).join(' · ')||'Нет данных о провайдерах';
  setStatus(data.available?'Модуль доступен. Выбери подключённые модели и запусти сравнение.':'Модуль работает, но ни один провайдер не настроен на сервере.');
 }catch(error){setStatus('Не удалось проверить модуль: '+error.message);}
 finally{refreshButton.disabled=false;}
}
refreshButton.addEventListener('click',loadStatus);
function renderResult(data){
 const output=$('omniResults');output.replaceChildren();
 const comparison=data.comparison||{};
 output.append(make('h4','omni-result-heading','Итог анализа'));
 output.append(make('p','omni-decision','Решение: '+(comparison.decision||'не определено')));
 if(comparison.agreement_signal!==null&&comparison.agreement_signal!==undefined)
  output.append(make('p','omni-similarity','Лексическое совпадение: '+Math.round(comparison.agreement_signal*100)+'%'));
 output.append(make('p','omni-caveat',comparison.reason||'Совпадение ответов не доказывает истинность.'));
 const observer=data.meta_observer||{};
 if(observer.observer){
  const audit=make('section','omni-observer');
  audit.append(make('h4','','Meta-Observer · '+String(observer.review_priority||'не оценено').toUpperCase()));
  audit.append(make('p','',observer.assessment||'Эвристическая проверка не предоставлена.'));
  if(observer.flags?.length)audit.append(make('p','omni-observer-flags','Сигналы: '+observer.flags.join(' · ')));
  if(observer.recommended_next_step)audit.append(make('p','omni-observer-next',observer.recommended_next_step));
  for(const signal of observer.signals||[]){
   audit.append(make('p','omni-observer-signal',String(signal.provider||'модель')+': '+String(signal.word_count)+' слов · '+(signal.source_language_detected?'упоминание источника есть':'источник не упомянут')+' · '+(signal.uncertainty_language_detected?'неопределённость обозначена':'маркер неопределённости не найден')+' · источники не проверялись'));
  }
  output.append(audit);
 }
 for(const item of data.results||[]){
  const card=make('article','omni-provider-result');
  card.append(make('strong','',String(item.provider||'Провайдер')+' · '+String(item.status||'нет статуса')));
  if(item.answer)card.append(make('p','',item.answer));
  if(item.error)card.append(make('p','omni-error','Ошибка провайдера: '+item.error));
  if(item.status==='not_configured')card.append(make('p','omni-error','Провайдер не настроен на сервере.'));
  output.append(card);
 }
 output.hidden=false;
}
runButton.addEventListener('click',async()=>{
 const task=$('omniTask').value.trim();
 const selected=providers.filter(input=>input.checked).map(input=>input.value);
 if(task.length<3){setStatus('Опиши задачу минимум тремя символами.');return;}
 if(!selected.length){setStatus('Выбери хотя бы одного подключённого провайдера.');return;}
 runButton.disabled=true;$('omniResults').hidden=true;setStatus('Запускаю параллельный анализ. Запросы к моделям могут тарифицироваться отдельно…');
 try{
  const data=await request('/v1/omni-intelligence/run',{method:'POST',body:JSON.stringify({task,providers:selected,stakes:$('omniStakes').value})});
  renderResult(data);
  setStatus(data.status==='completed'?'Анализ завершён. Проверь ответы и источники независимо.':'Запрос завершился со статусом: '+(data.status||'неизвестно'));
 }catch(error){setStatus('Не удалось выполнить анализ: '+error.message);}
 finally{runButton.disabled=false;}
});
})();
