(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('autonomousResearchPanel');if(!panel)return;
const status=$('autonomousResearchStatus'),results=$('autonomousResearchResults'),synthesis=$('autonomousResearchSynthesis');
const approvedIds=new Set();
const server=()=>((localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,''));
const session=()=>localStorage.getItem('nexus_session_id')||'default';
const token=()=>localStorage.getItem('nexus_token')||'';
const say=(message,error=false)=>{status.textContent=message;status.dataset.state=error?'error':'ok';};
const el=(tag,cls,value)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(value!==undefined)n.textContent=String(value);return n;};
async function api(path,body){
 const key=token();if(!key)throw new Error('Сначала сохрани подключение к API в Профиле.');
 const response=await fetch(server()+path,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,cache:'no-store'});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||'Ошибка API: HTTP '+response.status);
 return data;
}
function renderSynthesis(data){
 synthesis.replaceChildren();
 const card=el('article','science-result-card');
 card.append(el('h4','','Результат Mind Forge · предложение #'+data.item_id));
 card.append(el('p','science-meta','Статус: '+data.status+'. Одобрение человека обязательно.'));
 if(data.synthesis)card.append(el('pre','science-meta',JSON.stringify(data.synthesis,null,2)));
 if(data.critique)card.append(el('pre','science-meta','Критическая проверка:\n'+JSON.stringify(data.critique,null,2)));
 if(data.status==='synthesis_pending_critique_failed')card.append(el('p','science-error','Синтез сохранён, критика не завершилась. Её можно повторить через API.'));
 card.append(el('p','science-meta','В память добавлено: нет · Код исполнен: нет · Production изменён: нет.'));
 synthesis.append(card);
}
function renderItems(items){
 approvedIds.clear();
 $('synthesizeAutonomousResearch').disabled=true;
 results.replaceChildren();
 if(!items.length){results.append(el('p','science-meta','Записей пока нет.'));return;}
 for(const item of items){
  const card=el('article','science-result-card');
  card.append(el('h4','','Исследование #'+item.id+' · '+item.question));
  card.append(el('p','science-meta','Статус: '+item.status+' · Источников: '+(item.sources||[]).length));
  card.append(el('p','',''+item.summary));
  const links=el('div','science-actions');
  for(const source of item.sources||[]){
   try{const u=new URL(source.url);if(!['http:','https:'].includes(u.protocol))continue;const a=el('a','',source.title||u.hostname);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';links.append(a);}catch{}
  }
  card.append(links);
  const actions=el('div','science-actions');
  if(item.status==='pending'){
   const approve=el('button','','Одобрить материал');approve.type='button';
   approve.addEventListener('click',()=>decide(item.id,'approve',approve));
   const reject=el('button','','Отклонить');reject.type='button';
   reject.addEventListener('click',()=>decide(item.id,'reject',reject));
   actions.append(approve,reject);
  }else if(item.status==='approved'){
   approvedIds.add(item.id);card.append(el('p','science-meta','Одобрено пользователем. Доступно для синтеза.'));
  }else card.append(el('p','science-meta','Отклонено пользователем.'));
  card.append(actions);results.append(card);
 }
 $('synthesizeAutonomousResearch').disabled=approvedIds.size===0;
}
async function decide(id,decision,button){
 button.disabled=true;
 try{
  await api('/v1/knowledge/items/'+id+'/decision',{session_id:session(),decision,note:decision==='approve'?'Проверено и одобрено пользователем.':'Отклонено пользователем.'});
  if(decision==='approve')approvedIds.add(id);else approvedIds.delete(id);
  say(decision==='approve'?'Материал одобрен. Его можно включить в синтез.':'Материал отклонён.');
  await refresh();
 }catch(error){button.disabled=false;say(error.message||'Не удалось сохранить решение.',true);}
}
async function refresh(){
 try{
  const data=await api('/v1/knowledge/items?session_id='+encodeURIComponent(session())+'&status=all&limit=50');
  renderItems(data.items||[]);
 }catch(error){say(error.message||'Не удалось загрузить исследовательские записи.',true);}
}
$('runAutonomousResearch')?.addEventListener('click',async()=>{
 const question=$('autonomousResearchQuestion').value.trim();if(question.length<8){say('Введи исследовательский вопрос длиной не менее 8 символов.',true);return;}
 const button=$('runAutonomousResearch');button.disabled=true;results.replaceChildren();synthesis.replaceChildren();say('VERSAL строит план и запускает независимые веб-исследования…');
 try{
  const data=await api('/v1/knowledge/autonomous-research',{session_id:session(),question,max_subquestions:Number($('autonomousResearchCount').value)});
  const summary=el('article','science-result-card');
  summary.append(el('h4','','План исследования · '+data.planned_count+' вопросов'));
  summary.append(el('p','science-meta','Сохранено для проверки: '+data.saved_pending_count+'. Автоматическое одобрение отключено.'));
  for(const q of data.plan||[])summary.append(el('p','science-metric',q.question+' — '+q.evidence_target));
  say(data.saved_pending_count?'Исследование завершено. Проверь источники и отдельно одобри подходящие материалы.':'Недостаточно независимых источников. Результаты не добавлены в базу знаний.',!data.saved_pending_count);
  await refresh();
  results.prepend(summary);
 }catch(error){say(error.message||'Автоисследование не завершилось.',true);}
 finally{button.disabled=false;}
});
$('refreshAutonomousResearch')?.addEventListener('click',refresh);
$('synthesizeAutonomousResearch')?.addEventListener('click',async()=>{
 const ids=Array.from(approvedIds).slice(0,12);if(!ids.length){say('Сначала одобри хотя бы один исследовательский материал.',true);return;}
 const button=$('synthesizeAutonomousResearch');button.disabled=true;say('Mind Forge синтезирует только одобренные материалы и проводит критическую проверку…');
 try{
  const data=await api('/v1/mind-forge/research-cycle',{
   session_id:session(),research_ids:ids,
   research_question:$('autonomousResearchQuestion').value.trim()||'Сопоставь одобренные исследовательские материалы.',
   objective:'Найди проверяемые закономерности, альтернативные объяснения, контрпримеры и предложи эксперимент с baseline, метриками и критериями опровержения.'
  });
  renderSynthesis(data);
  say('Синтез и критика завершены. Предложение ожидает отдельного решения человека.');
 }catch(error){say(error.message||'Синтез не завершился.',true);}
 finally{button.disabled=approvedIds.size===0;}
});
document.querySelector('[data-versal-module="autonomousResearch"]')?.addEventListener('click',()=>panel.scrollIntoView({behavior:'smooth',block:'start'}));
refresh();
})();