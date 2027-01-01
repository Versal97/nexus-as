(()=> {
  const panel=document.getElementById('selfLearningPanel');
  if(!panel)return;
  const list=document.getElementById('learningProposals');
  const status=document.getElementById('learningStatus');
  const filter=document.getElementById('learningFilter');
  const run=document.getElementById('runLearningReflection');
  const refresh=document.getElementById('refreshLearningProposals');
  const versionsList=document.getElementById('learningVersions');
  const refreshVersions=document.getElementById('refreshLearningVersions');
  const rollbackVersion=document.getElementById('rollbackLearningVersion');
  const autoEnabled=document.getElementById('learningAutoEnabled');
  const interval=document.getElementById('learningInterval');
  const saveSchedule=document.getElementById('saveLearningSchedule');
  const scheduleInfo=document.getElementById('learningScheduleInfo');
  const auditButton=document.getElementById('runLearningAudit');
  const auditReport=document.getElementById('learningAuditReport');
  const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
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
        }else if(item.status==='approved'){
          const actions=document.createElement('div');actions.className='learning-actions';
          actions.append(makeButton('Создать тестовую версию','approve',()=>createCandidate(item.id)));
          card.append(actions);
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


  async function createCandidate(id){
    if(!window.confirm('Создать из одобренного предложения изолированную тестовую версию? Она не изменит ответы, пока ты отдельно её не включишь.'))return;
    try{
      setStatus('Создаю кандидата и запускаю проверки…');
      const data=await request('/v1/learning/versions/candidates/'+encodeURIComponent(id),{
        method:'POST',body:JSON.stringify({session_id:session()})
      });
      setStatus('Тестовая версия №'+data.version_id+': '+data.evaluation.passed+'/'+data.evaluation.total+' проверок пройдено.');
      await loadVersions();
    }catch(error){setStatus(error.message||'Не удалось создать тестовую версию.',true);}
  }
  async function loadVersions(){
    if(!versionsList)return;
    try{
      const data=await request('/v1/learning/versions?session_id='+encodeURIComponent(session()));
      versionsList.replaceChildren();
      const items=Array.isArray(data.items)?data.items:[];
      if(!items.length){const empty=document.createElement('p');empty.className='learning-empty';empty.textContent='Тестовых версий пока нет.';versionsList.append(empty);return;}
      for(const item of items){
        const card=document.createElement('article');card.className='learning-proposal';
        const top=document.createElement('div');top.className='learning-proposal-top';
        const badge=document.createElement('span');badge.className='learning-state state-'+(item.status==='active'?'approved':'pending');
        badge.textContent=({candidate:'Тестовый кандидат',active:'Активная версия',archived:'Предыдущая версия',rolled_back:'Откат выполнен'})[item.status]||item.status;
        const date=document.createElement('small');date.textContent='Версия #'+item.id;
        top.append(badge,date);
        const content=document.createElement('p');content.className='learning-content';content.textContent=item.content||'';
        const score=document.createElement('p');score.className='learning-rationale';
        score.textContent='Проверки: '+(item.evaluation?.passed??0)+'/'+(item.evaluation?.total??0);
        card.append(top,content,score);
        if(item.status==='candidate')card.append(makeButton('Включить эту версию','approve',()=>promoteVersion(item.id)));
        versionsList.append(card);
      }
    }catch(error){versionsList.textContent=error.message||'Не удалось загрузить версии.';}
  }
  async function promoteVersion(id){
    if(!window.confirm('Включить эту проверенную версию для текущего диалога? Предыдущая версия останется доступна для отката.'))return;
    try{
      setStatus('Проверяю кандидата и включаю версию…');
      await request('/v1/learning/versions/'+encodeURIComponent(id)+'/promote',{
        method:'POST',body:JSON.stringify({session_id:session()})
      });
      setStatus('Версия включена для новых ответов в этом диалоге.');
      await loadVersions();
    }catch(error){setStatus(error.message||'Не удалось включить версию.',true);}
  }
  rollbackVersion.addEventListener('click',async()=>{
    if(!window.confirm('Вернуть предыдущую активную версию поведения?'))return;
    try{
      const data=await request('/v1/learning/versions/rollback',{
        method:'POST',body:JSON.stringify({session_id:session()})
      });
      setStatus('Восстановлена версия №'+data.restored_version_id+'.');
      await loadVersions();
    }catch(error){setStatus(error.message||'Не удалось выполнить откат.',true);}
  });
  refreshVersions.addEventListener('click',loadVersions);
  async function loadSchedule(){
    try{
      const data=await request('/v1/learning/schedule?session_id='+encodeURIComponent(session()));
      autoEnabled.checked=!!data.enabled;
      interval.value=String(data.interval_hours||24);
      const stateLabels={never:'ещё не запускался',running:'выполняется',ok:'успешно',error:'ошибка',disabled:'отключён во время выполнения'};
      const parts=['Автоанализ: '+(data.enabled?'включён':'выключен')];
      if(data.last_attempt_at)parts.push('Последняя попытка: '+new Date(data.last_attempt_at+'Z').toLocaleString('ru-RU'));
      parts.push('Статус цикла: '+(stateLabels[data.last_status]||'неизвестен'));
      if(data.last_status==='ok'){
        parts.push('Создано предложений: '+Number(data.last_created_count||0));
        if(Number.isFinite(Number(data.last_duration_ms)))parts.push('Время: '+Number(data.last_duration_ms)+' мс');
      }
      if(data.last_error)parts.push('Ошибка: '+data.last_error);
      parts.push('Предложения влияют на поведение только после ручного одобрения.');
      scheduleInfo.textContent=parts.join(' · ');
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
  async function loadAuditHistory(){
    if(!auditReport)return;
    try{
      const data=await request('/v1/learning/evaluations?session_id='+encodeURIComponent(session()||'default')+'&limit=5');
      auditReport.replaceChildren();
      const items=Array.isArray(data.items)?data.items:[];
      if(!items.length){const empty=document.createElement('p');empty.className='learning-empty';empty.textContent='Отчётов пока нет. Запусти оценку качества диалога.';auditReport.append(empty);return;}
      const labels={clarity:'Ясность',relevance:'Соответствие запросу',reasoning:'Рассуждение',calibration:'Работа с неопределённостью',usefulness:'Полезность'};
      for(const item of items){
        const card=document.createElement('article');card.className='learning-proposal';
        const title=document.createElement('strong');title.textContent='Качество диалога: '+item.overall_score+'/100';
        const date=document.createElement('small');date.textContent=item.created_at?new Date(item.created_at+'Z').toLocaleString('ru-RU'):'';
        const scores=document.createElement('p');scores.className='learning-content';
        scores.textContent=Object.entries(item.scores||{}).map(([key,value])=>(labels[key]||key)+': '+value+'/100').join(' · ');
        card.append(title,date,scores);
        if(item.summary){const summary=document.createElement('p');summary.className='learning-rationale';summary.textContent=item.summary;card.append(summary);}
        for(const [key,label] of [['strengths','Сильные стороны'],['improvements','Что улучшить']]){
          if(Array.isArray(item[key])&&item[key].length){const line=document.createElement('p');line.className='learning-rationale';line.textContent=label+': '+item[key].join('; ');card.append(line);}
        }
        auditReport.append(card);
      }
    }catch(error){
      auditReport.replaceChildren();
      const empty=document.createElement('p');empty.className='learning-empty';empty.textContent=error.message||'Не удалось загрузить отчёты.';auditReport.append(empty);
    }
  }
  auditButton?.addEventListener('click',async()=>{
    if(!window.confirm('Оценить последние сообщения этого диалога? Они будут переданы настроенному AI-провайдеру после маскировки распространённых секретов и контактных данных. Сам отчёт не меняет память или поведение модели.'))return;
    auditButton.disabled=true;
    const original=auditButton.textContent;auditButton.textContent='Оцениваю диалог…';
    try{
      const data=await request('/v1/learning/evaluate',{method:'POST',body:JSON.stringify({session_id:session()||'default',message_limit:20})});
      setStatus(data.note||'Оценка завершена.');await loadAuditHistory();
    }catch(error){setStatus(error.message||'Не удалось оценить диалог.',true);}
    finally{auditButton.disabled=false;auditButton.textContent=original;}
  });
  refresh.addEventListener('click',loadProposals);
  filter.addEventListener('change',loadProposals);
  window.versalRefreshSelfLearning=()=>{loadProposals();loadSchedule();loadVersions();loadAuditHistory();};
})();