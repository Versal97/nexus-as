(()=>{
 const $=id=>document.getElementById(id);
 const panel=$('versalCodeSkill');
 if(!panel)return;
 const status=$('codeSkillStatus'),reviewBox=$('codeSkillReview'),proposalBox=$('codePatchProposals');
 const cfg=()=>({
  server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),
  token:localStorage.getItem('nexus_token')||'',
  session_id:localStorage.getItem('nexus_session_id')||'default'
 });
 async function api(path,options={}){
  const {server,token}=cfg();
  if(!server||!token)throw new Error('Сначала сохрани адрес API и доступ в разделе «Профиль».');
  const response=await fetch(server+path,{
   ...options,
   headers:{Authorization:'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})},
   cache:'no-store'
  });
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||('Ошибка API HTTP '+response.status));
  return data;
 }
 const el=(tag,className,text)=>{const n=document.createElement(tag);if(className)n.className=className;if(text!==undefined)n.textContent=String(text);return n;};
 const button=(label,fn,kind='')=>{const b=el('button',kind,label);b.type='button';b.addEventListener('click',fn);return b;};
 const setStatus=message=>{status.textContent=message;};
 function renderReview(data){
  reviewBox.replaceChildren();
  const review=data.review||{};
  reviewBox.append(el('h4','', 'Результат анализа'));
  reviewBox.append(el('p','code-review-summary',review.summary||'Нет резюме.'));
  const check=data.static_check||{};
  reviewBox.append(el('p','code-review-check','Статическая проверка: '+(check.status||'неизвестно')+' — '+(check.message||'')));
  if(data.redacted_secret_count)reviewBox.append(el('p','code-review-check','Перед анализом скрыто возможных секретов: '+data.redacted_secret_count));
  const findings=Array.isArray(review.findings)?review.findings:[];
  if(findings.length){
   const list=el('div','code-review-findings');
   findings.forEach(item=>{
    const card=el('article','code-review-finding');
    card.append(el('b','',String(item.severity||'info').toUpperCase()+' · '+(item.title||'Замечание')));
    card.append(el('p','',item.details||''));
    if(item.line)card.append(el('small','', 'Строка '+item.line));
    list.append(card);
   });
   reviewBox.append(list);
  }else reviewBox.append(el('p','code-skill-empty','Существенных замечаний не возвращено.'));
  const tests=Array.isArray(review.tests_to_run)?review.tests_to_run:[];
  if(tests.length){reviewBox.append(el('h4','','Рекомендуемые тесты'));tests.forEach(test=>reviewBox.append(el('p','code-review-check','• '+test)));}
  if(review.suggested_patch){
   const patch=el('details','code-review-patch');
   patch.append(el('summary','','Предложение модели'));
   const pre=el('pre','',review.suggested_patch);
   patch.append(pre);
   const use=button('Перенести в поле предлагаемого кода',()=>{
    $('codePatchSource').value=review.suggested_patch;
    $('codePatchReason').value='Предложение из анализа VERSAL: '+(review.summary||'');
    $('codePatchSource').scrollIntoView({behavior:'smooth',block:'center'});
   });
   patch.append(use);reviewBox.append(patch);
  }
 }
 async function loadCatalog(){
  setStatus('Проверяю доступные навыки…');
  const data=await api('/v1/skills/catalog');
  const names=(data.items||[]).map(item=>item.name+' — '+item.status);
  setStatus(names.length?'Доступные навыки: '+names.join('; '):'Каталог пока пуст.');
 }
 async function runReview(){
  const source=$('codeSkillSource').value;
  if(!source.trim()){setStatus('Сначала вставь код для проверки.');return;}
  const b=$('runCodeReview');b.disabled=true;setStatus('VERSAL анализирует код…');reviewBox.replaceChildren();
  try{
   const data=await api('/v1/skills/code-review',{method:'POST',body:JSON.stringify({
    language:$('codeSkillLanguage').value,
    source,
    task:$('codeSkillTask').value.trim()||'Проведи безопасный анализ кода.'
   })});
   renderReview(data);
   setStatus('Анализ завершён. Исполнение кода и изменение файлов не выполнялись.');
  }catch(error){setStatus(error.message);}
  finally{b.disabled=false;}
 }
 async function createProposal(){
  const original=$('codeSkillSource').value,proposed=$('codePatchSource').value;
  const path=$('codePatchPath').value.trim();
  if(!path||!original.trim()||!proposed.trim()){setStatus('Нужны путь файла, исходный код и полный предлагаемый код.');return;}
  const b=$('createCodeProposal');b.disabled=true;setStatus('Сохраняю заявку на проверку…');
  try{
   const data=await api('/v1/skills/patch-proposals',{method:'POST',body:JSON.stringify({
    session_id:cfg().session_id,file_path:path,language:$('codeSkillLanguage').value,
    original_source:original,proposed_source:proposed,rationale:$('codePatchReason').value.trim()
   })});
   setStatus('Заявка создана: '+data.proposal_id+'. Файлы не изменены.');
   await loadProposals();
  }catch(error){setStatus(error.message);}
  finally{b.disabled=false;}
 }
 async function decide(id,decision){
  if(!window.confirm(decision==='approve'?'Одобрить эту заявку? Файлы пока не изменятся.':'Отклонить эту заявку?'))return;
  try{
   await api('/v1/skills/patch-proposals/'+encodeURIComponent(id)+'/decision',{method:'POST',body:JSON.stringify({
    session_id:cfg().session_id,decision
   })});
   setStatus(decision==='approve'?'Заявка одобрена. Для публикации потребуется отдельное подтверждение.':'Заявка отклонена.');
   await loadProposals();
  }catch(error){setStatus(error.message);}
 }
 async function publish(id){
  if(!window.confirm('Создать отдельную ветку GitHub и черновой Pull Request? Основная ветка не изменится, слияния и деплоя не будет.'))return;
  try{
   const data=await api('/v1/skills/patch-proposals/'+encodeURIComponent(id)+'/apply',{method:'POST',body:JSON.stringify({
    session_id:cfg().session_id,confirm:true
   })});
   setStatus('Черновой Pull Request создан: '+(data.pull_request_url||'ссылка не получена'));
   await loadProposals();
   if(data.pull_request_url)window.open(data.pull_request_url,'_blank','noopener');
  }catch(error){setStatus(error.message);}
 }
 async function loadProposals(){
  proposalBox.replaceChildren(el('p','code-skill-empty','Загружаю заявки…'));
  try{
   const data=await api('/v1/skills/patch-proposals?session_id='+encodeURIComponent(cfg().session_id));
   proposalBox.replaceChildren();
   const items=data.items||[];
   if(!items.length){proposalBox.append(el('p','code-skill-empty','Заявок пока нет.'));return;}
   items.forEach(item=>{
    const card=el('article','code-patch-card');
    const head=el('div','code-patch-card-head');
    head.append(el('b','',item.file_path));
    head.append(el('span','code-patch-state state-'+item.status,item.status==='pending'?'Ожидает':item.status==='approved'?'Одобрено':'Отклонено'));
    card.append(head);
    card.append(el('p','code-patch-meta','Язык: '+item.language+' · '+item.status+' · '+(item.created_at||'')));
    if(item.rationale)card.append(el('p','',item.rationale));
    const actions=el('div','code-patch-actions');
    actions.append(button('Показать diff',async()=>{
     try{const detail=await api('/v1/skills/patch-proposals/'+encodeURIComponent(item.id)+'?session_id='+encodeURIComponent(cfg().session_id));
      let pre=card.querySelector('pre');if(!pre){pre=el('pre','code-patch-diff');card.append(pre);}pre.textContent=detail.diff||'Diff не найден.';
     }catch(error){setStatus(error.message);}
    }));
    if(item.status==='pending'){
     actions.append(button('Одобрить',()=>decide(item.id,'approve'),'approve'));
     actions.append(button('Отклонить',()=>decide(item.id,'reject'),'reject'));
    }
    if(item.status==='approved'){
     actions.append(button('Опубликовать черновик PR',()=>publish(item.id),'publish'));
    }
    card.append(actions);
    if(item.application_pr_url){const a=el('a','code-patch-link','Открыть Pull Request');a.href=item.application_pr_url;a.target='_blank';a.rel='noopener noreferrer';card.append(a);}
    proposalBox.append(card);
   });
  }catch(error){proposalBox.replaceChildren(el('p','code-skill-empty',error.message));}
 }
 $('loadCodeSkills')?.addEventListener('click',()=>loadCatalog().catch(error=>setStatus(error.message)));
 $('loadCodeProposals')?.addEventListener('click',()=>loadProposals());
 $('runCodeReview')?.addEventListener('click',runReview);
 $('createCodeProposal')?.addEventListener('click',createProposal);
})();
