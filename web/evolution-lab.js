(()=> {
  const panel=document.getElementById('evolutionLab');
  if(!panel)return;
  const candidate=document.getElementById('evolutionCandidate');
  const run=document.getElementById('runEvolutionBenchmark');
  const refresh=document.getElementById('refreshEvolutionLab');
  const status=document.getElementById('evolutionLabStatus');
  const latest=document.getElementById('evolutionLatest');
  const history=document.getElementById('evolutionHistory');
  const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
  const session=()=>typeof sessionId==='string'&&sessionId?sessionId:'default';
  const setStatus=(message,isError=false)=>{status.textContent=message;status.dataset.state=isError?'error':'ok';};
  const request=async(path,options={})=>{
    const {server,token}=config();
    if(!server||!token)throw new Error('Сначала настрой подключение к API в профиле.');
    const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||'Ошибка API: HTTP '+response.status);
    return data;
  };
  const make=(tag,className,value)=>{
    const el=document.createElement(tag);
    if(className)el.className=className;
    if(value!==undefined)el.textContent=String(value);
    return el;
  };
  const pct=value=>Math.round(Number(value||0)*100)+'%';
  async function loadHistory(){
    history.replaceChildren(make('p','learning-empty','Загружаю историю…'));
    const data=await request('/v1/evolution/history?session_id='+encodeURIComponent(session()));
    history.replaceChildren();
    const items=Array.isArray(data.items)?data.items:[];
    if(!items.length){history.append(make('p','learning-empty','Сравнений пока нет. Запусти первый тест.'));return;}
    for(const item of items){
      const card=make('article','evolution-result');
      card.append(make('p','', 'Запуск #'+item.id+' · '+(item.created_at||'дата неизвестна')));
      card.append(make('p','', item.baseline_model+': '+pct(item.baseline_score)));
      card.append(make('p','', item.candidate_model+': '+pct(item.candidate_score)));
      card.append(make('small','evolution-meta','Набор: '+(item.suite_version||'неизвестен')));
      history.append(card);
    }
  }
  async function loadStatus(){
    const data=await request('/v1/evolution/status');
    candidate.replaceChildren();
    const models=(Array.isArray(data.supported_models)?data.supported_models:[]).filter(model=>model!==data.baseline_model);
    for(const model of models)candidate.append(make('option','',model));
    run.disabled=data.state!=='ready'||!models.length;
    if(!models.length)candidate.append(make('option','','Нет доступной модели-кандидата'));
    setStatus(data.state==='ready'
      ?'Основная: '+data.baseline_model+' · '+(data.tests_per_model||8)+' заданий на модель · до '+(data.estimated_requests_per_run||16)+' запросов за запуск.'
      :'Модельный API пока не готов.',data.state!=='ready');
  }
  function showResult(data){
    latest.replaceChildren();
    const card=make('article','evolution-result');
    card.append(make('p','evolution-score','Основная: '+data.baseline.model+' — '+pct(data.baseline.score)+' ('+data.baseline.passed+'/'+data.baseline.total+')'));
    card.append(make('p','evolution-score','Кандидат: '+data.candidate.model+' — '+pct(data.candidate.score)+' ('+data.candidate.passed+'/'+data.candidate.total+')'));
    const delta=Number(data.score_delta);
    card.append(make('p','', 'Разница: '+(delta>0?'+':'')+Math.round(delta*100)+' п.п. Рабочая модель не изменена.'));
    card.append(make('p','evolution-meta','Среднее время ответа: '+data.baseline.average_latency_ms+' мс → '+data.candidate.average_latency_ms+' мс.'));
    const rec=data.recommendation||{};
    const recTitle=rec.model?'Рекомендация теста: '+rec.model:'Рекомендация теста: явного победителя нет';
    card.append(make('p','evolution-recommendation',recTitle));
    card.append(make('p','evolution-meta',rec.reason||'Рекомендация недоступна.'));
    const names={reasoning:'Рассуждение',contradiction_detection:'Поиск противоречий',counterexample:'Контрпример',uncertainty:'Работа с неопределённостью',planning:'Практическое планирование',instruction_following:'Следование инструкциям',security:'Безопасность',coding:'Качество кода (статический анализ)',context_recall:'Извлечение из контекста',practical_task:'Практическая задача'};
    for(let i=0;i<Math.max(data.baseline.results.length,data.candidate.results.length);i++){
      const left=data.baseline.results[i],right=data.candidate.results[i];
      const row=make('div','evolution-case');
      row.append(make('span','',names[left?.case]||left?.case||'Тест'));
      row.append(make('b','',pct(left?.score)+' → '+pct(right?.score)));
      card.append(row);
      const details=make('details','evolution-details');
      details.append(make('summary','', 'Проверки и ответы'));
      const columns=make('div','evolution-detail-columns');
      for(const [label,item] of [[data.baseline.model,left],[data.candidate.model,right]]){
        const section=make('section','');
        section.append(make('b','',label));
        for(const [key,passed] of Object.entries(item?.checks||{})){
          section.append(make('p','evolution-check', (passed?'✓ ':'✕ ')+key.replaceAll('_',' ')));
        }
        if(item?.error)section.append(make('p','evolution-check evolution-fail','Ошибка запроса: '+item.error));
        if(item?.answer)section.append(make('p','evolution-answer',item.answer));
        section.append(make('small','evolution-meta','Время: '+(item?.latency_ms??'—')+' мс'));
        columns.append(section);
      }
      details.append(columns);card.append(details);
    }
    latest.append(card);
  }
  async function reload(){
    refresh.disabled=true;
    try{await loadStatus();await loadHistory();}
    catch(error){setStatus(error.message||'Не удалось загрузить лабораторию.',true);}
    finally{refresh.disabled=false;}
  }
  refresh.addEventListener('click',reload);
  run.addEventListener('click',async()=>{
    if(!candidate.value)return;
    if(!window.confirm('Запустить расширенное сравнение? Будет до 10 заданий на каждую модель — до 20 запросов к API. Запуск может расходовать оплачиваемый лимит. Код анализируется без исполнения. Проверка контекста не проверяет постоянную память. Рабочая модель не изменится.'))return;
    run.disabled=true;refresh.disabled=true;setStatus('Провожу практические тесты на обеих моделях…');latest.replaceChildren();
    try{
      const data=await request('/v1/evolution/benchmark',{method:'POST',body:JSON.stringify({session_id:session(),candidate_model:candidate.value})});
      showResult(data);
      setStatus('Сравнение завершено. Рабочая модель не менялась.');
      await loadHistory();
    }catch(error){setStatus(error.message||'Не удалось выполнить сравнение.',true);}
    finally{run.disabled=false;refresh.disabled=false;}
  });
  document.querySelector('[data-nav="tools"]')?.addEventListener('click',()=>{
    if(!document.getElementById('toolsPanel')?.hidden)reload();
  });
  reload();
})();