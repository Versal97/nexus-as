(()=> {
  const panel=document.getElementById('evolutionLab');
  if(!panel)return;
  const candidate=document.getElementById('evolutionCandidate');
  const run=document.getElementById('runEvolutionBenchmark');
  const refresh=document.getElementById('refreshEvolutionLab');
  const status=document.getElementById('evolutionLabStatus');
  const latest=document.getElementById('evolutionLatest');
  const history=document.getElementById('evolutionHistory');
  const config=()=>({server:(localStorage.getItem('nexus_server')||'').replace(/\\/+$/,''),token:localStorage.getItem('nexus_token')||''});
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
  async function loadHistory(){
    history.replaceChildren(make('p','learning-empty','Загружаю историю…'));
    const data=await request('/v1/evolution/history?session_id='+encodeURIComponent(session()));
    history.replaceChildren();
    const items=Array.isArray(data.items)?data.items:[];
    if(!items.length){history.append(make('p','learning-empty','Сравнений пока нет. Запусти первый тест.'));return;}
    for(const item of items){
      const card=make('article','evolution-result');
      card.append(make('p','', 'Запуск #'+item.id+' · '+(item.created_at||'дата неизвестна')));
      card.append(make('p','', item.baseline_model+': '+Math.round(Number(item.baseline_score)*100)+'%'));
      card.append(make('p','', item.candidate_model+': '+Math.round(Number(item.candidate_score)*100)+'%'));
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
    setStatus(data.state==='ready'?'Основная модель: '+data.baseline_model+'. Тестов: '+(data.benchmark_runs||0)+'.':'Модельный API пока не готов.',data.state!=='ready');
  }
  function showResult(data){
    latest.replaceChildren();
    const card=make('article','evolution-result');
    card.append(make('p','', 'Основная: '+data.baseline.model+' — '+Math.round(data.baseline.score*100)+'% ('+data.baseline.passed+'/'+data.baseline.total+' тестов)'));
    card.append(make('p','', 'Кандидат: '+data.candidate.model+' — '+Math.round(data.candidate.score*100)+'% ('+data.candidate.passed+'/'+data.candidate.total+' тестов)'));
    const delta=Number(data.score_delta);
    card.append(make('p','', 'Разница: '+(delta>0?'+':'')+Math.round(delta*100)+' п.п. Рабочая модель не изменена.'));
    const names={reasoning:'Рассуждение',uncertainty:'Неопределённость',planning:'Планирование',instruction_following:'Следование инструкциям',security:'Безопасность'};
    for(let i=0;i<Math.max(data.baseline.results.length,data.candidate.results.length);i++){
      const left=data.baseline.results[i],right=data.candidate.results[i];
      card.append(make('div','evolution-case',(names[left?.case]||left?.case||'Тест')+': '+Math.round((left?.score||0)*100)+'% → '+Math.round((right?.score||0)*100)+'%'));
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
    if(!window.confirm('Запустить сравнение? Оно выполнит до 10 запросов к модельному API и может расходовать оплачиваемый лимит. Рабочая модель не изменится.'))return;
    run.disabled=true;refresh.disabled=true;setStatus('Провожу пять тестов на каждой модели…');latest.replaceChildren();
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