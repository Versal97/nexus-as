(()=>{'use strict';
 const $=id=>document.getElementById(id);
 const panel=$('evolutionEnginePanel');if(!panel)return;
 const sessionId='versal-evolution-ui';
 const config=()=>({server:(localStorage.getItem('nexus_server')||'').replace(/\\/+$/,''),token:localStorage.getItem('nexus_token')||''});
 const message=text=>{const el=$('evolutionEngineMessage');if(el)el.textContent=text;};
 async function request(path,options={}){
  const {server,token}=config();if(!server||!token)throw new Error('Сначала сохрани подключение к серверу в настройках профиля.');
  const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
  const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||('Ошибка сервера: HTTP '+response.status));return data;
 }
 const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
 async function load(){
  const refresh=$('refreshEvolutionEngine');if(refresh)refresh.disabled=true;
  try{
   const [status,proposals,audit]=await Promise.all([
    request('/v1/evolution/engine/status?session_id='+encodeURIComponent(sessionId)),
    request('/v1/evolution/engine/proposals?session_id='+encodeURIComponent(sessionId)+'&status=all&limit=30'),
    request('/v1/evolution/engine/audit?session_id='+encodeURIComponent(sessionId)+'&limit=20')
   ]);
   $('evolutionEngineState').textContent=status.state==='operational'?'РАБОТАЕТ':'ОЖИДАНИЕ';
   $('evolutionEngineState').classList.toggle('ready',status.state==='operational');
   $('evolutionCycles').textContent=status.cycles_completed??0;
   $('evolutionPending').textContent=status.proposals?.pending??0;
   $('evolutionApproved').textContent=status.proposals?.approved??0;
   renderProposals(proposals.items||[]);renderAudit(audit.items||[]);
   message('Движок подключён · версия '+status.version+'. Автоматическое исполнение кода и деплой отключены.');
  }catch(error){$('evolutionEngineState').textContent='НЕТ СВЯЗИ';$('evolutionEngineState').classList.remove('ready');message(error.message||'Не удалось подключиться.');}
  finally{if(refresh)refresh.disabled=false;}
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
 load();
})();