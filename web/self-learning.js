(()=> {
  const panel=document.getElementById('selfLearningPanel');
  if(!panel)return;
  const list=document.getElementById('learningProposals');
  const status=document.getElementById('learningStatus');
  const filter=document.getElementById('learningFilter');
  const run=document.getElementById('runLearningReflection');
  const refresh=document.getElementById('refreshLearningProposals');
  const autoEnabled=document.getElementById('learningAutoEnabled');
  const interval=document.getElementById('learningInterval');
  const saveSchedule=document.getElementById('saveLearningSchedule');
  const auditButton=document.getElementById('runLearningAudit');
  const auditReport=document.getElementById('learningAuditReport');
  const scheduleInfo=document.getElementById('learningScheduleInfo');
  const config=()=>({server:(localStorage.getItem('nexus_server')||'').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
  const session=()=>typeof sessionId==='string'?sessionId:'';
  const setStatus=(message,isError=false)=>{status.textContent=message;status.dataset.state=isError?'error':'ok';};
  const request=async(path,options={})=>{
    const {server,token}=config();
    if(!server||!token)throw new Error('Сначала настрой подключение к API в профиле.');
    const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||'Ошибка API: HTTP '+response.status);
    return data;
  };
  const makeButton=(label,kind,action)=>{
    const button=document.createElement('button');button.type='button';button.className='learning-action '+kind;button.textContent=label;
    button.addEventListener('click',action);return button;
  };
  async function loadProposals(){
    list.replaceChildren();
    const loading=document.createElement('p');loading.className='learning-empty';loading.textContent='Загружаю предложения…';list.append(loading);
    try{
      const data=await request('/v1/learning/proposals?session_id='+encodeURIComponent(session())+'&status='+encodeURIComponent(filter.value));
      list.replaceChildren();
      const items=Array.isArray(data.items)?data.items:[];
      if(!items.length){const empty=document.createElement('p');empty.className='learning-empty';empty.textContent='Предложений пока нет. Запусти анализ диалога.';list.append(empty);return;}
      for(const item of items){
        const card=document.createElement('article');card.className='learning-proposal';
        const top=document.createElement('div');top.className='learning-proposal-top';
        const badge=document.createElement('span');badge.className='learning-state state-'+item.status;badge.textContent=({pending:'Ожидает проверки',approved:'Одобрено',rejected:'Отклонено'})[item.status]||item.status;
        const date=document.createElement('small');date.textContent=item.created_at?new Date(item.created_at+'Z').toLocaleString('ru-RU'):'';
        top.append(badge,date);
        const content=document.createElement('p');content.className='learning-content';content.textContent=item.content||'';
        card.append(top,content);
        if(item.rationale){const rationale=document.createElement('p');rationale.className='learning-rationale';rationale.textContent='Почему предложено: '+item.rationale;card.append(rationale);}
        if(item.review_note){const note=document.createElement('p');note.className='learning-rationale';note.textContent='Комментарий: '+item.review_note;card.append(note);}
        if(item.status==='pending'){
          const actions=document.createElement('div');actions.className='learning-actions';
          actions.append(
            makeButton('Одобрить','approve',()=>review(item.id,'approve')),
            makeButton('Отклонить','reject',()=>review(item.id,'reject'))
          );card.append(actions);
        }
        list.append(card);
      }
    }catch(error){list.replaceChildren();const empty=document.createElement('p');empty.className='learning-empty';empty.textContent=error.message||'Не удалось загрузить предложения.';list.append(empty);}
  }
  async function review(id,decision){
    const label=decision==='approve'?'одобрить':'отклонить';
    if(!window.confirm('Точно '+label+' это предложение?'))return;
    try{
      setStatus('Сохраняю решение…');
      await request('/v1/learning/proposals/'+encodeURIComponent(id)+'/'+decision,{method:'POST',body:JSON.stringify({session_id:session()})});
      setStatus(decision==='approve'?'Знание одобрено и добавлено в память этой сессии.':'Предложение отклонено.');
      await loadProposals();
    }catch(error){setStatus(error.message||'Не удалось сохранить решение.',true);}
  }

  async function loadSchedule(){
    try{
      const data=await request('/v1/learning/schedule?session_id='+encodeURIComponent(session()));
      autoEnabled.checked=!!data.enabled;
      interval.value=String(data.interval_hours||24);
      if(data.last_success_at)scheduleInfo.textContent='Последний успешный анализ: '+new Date(data.last_success_at+'Z').toLocaleString('ru-RU');
      else scheduleInfo.textContent='Автоматический анализ создаёт только предложения. Одобрение всегда вручную.';
      if(data.last_error)scheduleInfo.textContent+=' Последняя ошибка: '+data.last_error;
    }catch(error){scheduleInfo.textContent=error.message||'Не удалось загрузить расписание.';}
  }
  saveSchedule.addEventListener('click',async()=>{
    saveSchedule.disabled=true;
    try{
      const data=await request('/v1/learning/schedule',{method:'PUT',body:JSON.stringify({
        session_id:session(),enabled:autoEnabled.checked,interval_hours:Number(interval.value)
      })});
      setStatus(data.enabled?'Автоанализ включён для этого диалога.':'Автоанализ выключен для этого диалога.');
      await loadSchedule();
    }catch(error){setStatus(error.message||'Не удалось сохранить расписание.',true);}
    finally{saveSchedule.disabled=false;}
  });
  run.addEventListener('click',async()=>{
    run.disabled=true;refresh.disabled=true;setStatus('Анализирую последние сообщения и оценки…');
    try{
      const data=await request('/v1/learning/reflect',{method:'POST',body:JSON.stringify({session_id:session()})});
      setStatus(data.note||('Создано предложений: '+(data.created||0)));
      filter.value='pending';await loadProposals();
    }catch(error){setStatus(error.message||'Не удалось запустить анализ.',true);}
    finally{run.disabled=false;refresh.disabled=false;}
  });
  refresh.addEventListener('click',loadProposals);
  filter.addEventListener('change',loadProposals);
  document.querySelector('[data-nav="tools"]')?.addEventListener('click',()=>{if(!document.getElementById('toolsPanel').hidden)loadProposals();});
  async function loadAuditHistory(){
    try{
      const data=await request('/v1/learning/evaluations?session_id='+encodeURIComponent(session())+'&limit=5');
      auditReport.replaceChildren();
      const items=Array.isArray(data.items)?data.items:[];
      if(!items.length){const empty=document.createElement('p');empty.className='learning-empty';empty.textContent='Отчётов пока нет. Нажми «Проверить качество ответов».';auditReport.append(empty);return;}
      for(const item of items){
        const card=document.createElement('article');card.className='learning-proposal';
        const title=document.createElement('strong');title.textContent='Общая оценка: '+item.overall_score+'/100';
        const date=document.createElement('small');date.textContent=item.created_at?new Date(item.created_at+'Z').toLocaleString('ru-RU'):'';
        const scores=document.createElement('p');scores.className='learning-content';
        const labels={clarity:'Ясность',relevance:'Релевантность',reasoning:'Рассуждение',calibration:'Работа с неопределённостью',usefulness:'Полезность'};
        scores.textContent=Object.entries(item.scores||{}).map(([key,value])=>(labels[key]||key)+': '+value+'/100').join(' · ');
        card.append(title,date,scores);
        if(item.summary){const summary=document.createElement('p');summary.className='learning-rationale';summary.textContent=item.summary;card.append(summary);}
        for(const [key,label] of [['strengths','Сильные стороны'],['improvements','Что улучшить']]){
          if(Array.isArray(item[key])&&item[key].length){const line=document.createElement('p');line.className='learning-rationale';line.textContent=label+': '+item[key].join('; ');card.append(line);}
        }
        auditReport.append(card);
      }
    }catch(error){auditReport.replaceChildren();const empty=document.createElement('p');empty.className='learning-empty';empty.textContent=error.message||'Не удалось загрузить отчёты.';auditReport.append(empty);}
  }
  auditButton?.addEventListener('click',async()=>{
    auditButton.disabled=true;auditButton.textContent='Проверяю качество…';
    try{
      const data=await request('/v1/learning/evaluate',{method:'POST',body:JSON.stringify({session_id:session()})});
      setStatus(data.note||'Проверка завершена.');
      await loadAuditHistory();
    }catch(error){setStatus(error.message||'Не удалось выполнить проверку.',true);}
    finally{auditButton.disabled=false;auditButton.textContent='◎ Проверить качество ответов';}
  });
  loadProposals();
  loadSchedule();
  loadAuditHistory();
})();