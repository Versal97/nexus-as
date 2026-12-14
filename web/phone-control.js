(()=>{
 const command=document.getElementById('phoneControlCommand');
 const shortcut=document.getElementById('phoneControlShortcut');
 const status=document.getElementById('phoneControlStatus');
 const run=document.getElementById('runPhoneShortcut');
 const copy=document.getElementById('copyPhoneCommand');
 const planButton=document.getElementById('planPhoneCommand');
 const dictateButton=document.getElementById('dictatePhoneCommand');
 const planNode=document.getElementById('phoneControlPlan');
 if(!command||!shortcut||!status||!run||!copy||!planButton||!planNode)return;
 const setStatus=value=>{status.textContent=value;};

 if(dictateButton){
  const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SpeechRecognition){dictateButton.addEventListener('click',()=>setStatus('Голосовой ввод недоступен в этом браузере. Используй голосовую кнопку VERSAL или введи команду текстом.'));}
  else{
   let recognition=null;
   dictateButton.addEventListener('click',()=>{
    if(recognition){try{recognition.stop();}catch(_){}return;}
    recognition=new SpeechRecognition();recognition.lang='ru-RU';recognition.interimResults=true;recognition.continuous=false;
    const before=command.value.trim();
    recognition.onstart=()=>{dictateButton.textContent='⏹ Остановить';setStatus('Слушаю команду…');};
    recognition.onresult=event=>{
     let transcript='';
     for(let i=event.resultIndex;i<event.results.length;i++)transcript+=event.results[i][0].transcript;
     command.value=(before?before+' ':'')+transcript;
    };
    recognition.onerror=event=>setStatus('Голосовой ввод: '+(event.error||'ошибка распознавания')+'. Можно ввести текстом.');
    recognition.onend=()=>{recognition=null;dictateButton.textContent='🎙 Диктовать';if(command.value.trim())setStatus('Команда распознана. Нажми «Разобрать запрос ИИ».');};
    try{recognition.start();}catch(error){recognition=null;dictateButton.textContent='🎙 Диктовать';setStatus('Не удалось включить микрофон. Проверь разрешение Safari.');}
   });
  }
 }
 const config=()=>{
  const server=(localStorage.getItem('nexus_server')||'').replace(/\\/+$/,'');
  const token=localStorage.getItem('nexus_token')||'';
  if(!server||!token)throw new Error('Сначала сохрани адрес API и токен в профиле VERSAL.');
  return {server,token};
 };
 const buildUrl=input=>{
  const name=shortcut.value.trim();
  if(!name)throw new Error('Укажи точное название команды в приложении «Команды».');
  return 'shortcuts://run-shortcut?'+new URLSearchParams({name,input}).toString();
 };
 const handoff=(payload,needsConfirm=false)=>{
  if(needsConfirm&&!window.confirm('Это действие может отправить сообщение или начать звонок. Продолжить передачу в Apple «Команды»?'))return;
  try{
   const url=buildUrl(typeof payload==='string'?payload:JSON.stringify(payload));
   setStatus('Передаю структурированное действие в Apple «Команды». Выполнение зависит от настроенной команды и разрешений iOS.');
   window.location.href=url;
  }catch(error){setStatus(error.message);}
 };
 run.addEventListener('click',()=>handoff(command.value.trim()));
 copy.addEventListener('click',async()=>{
  try{
   const text=command.value.trim();
   if(!text)throw new Error('Сначала напиши команду для iPhone.');
   if(!navigator.clipboard?.writeText)throw new Error('Копирование недоступно в этом браузере. Выдели текст вручную.');
   await navigator.clipboard.writeText(text);
   setStatus('Текст скопирован.');
  }catch(error){setStatus(error.message||'Не удалось скопировать текст.');}
 });
 document.querySelectorAll('[data-phone-example]').forEach(button=>button.addEventListener('click',()=>{
  command.value=button.getAttribute('data-phone-example')||'';
  setStatus('Пример загружен. Нажми «Разобрать запрос ИИ».');
 }));
 const makeNode=(tag,className,text)=>{
  const el=document.createElement(tag);if(className)el.className=className;
  if(text!==undefined)el.textContent=text;return el;
 };
 const labels={
  open_url:'Открыть ссылку',search_web:'Поиск в интернете',create_note:'Создать заметку',
  create_reminder:'Создать напоминание',set_timer:'Поставить таймер',
  compose_message:'Подготовить сообщение',make_call:'Подготовить звонок',unsupported:'Не поддерживается'
 };
 async function planCommand(){
  const text=command.value.trim();
  if(text.length<3){setStatus('Напиши, что нужно сделать на iPhone.');return;}
  let server,token;
  try{({server,token}=config());}catch(error){setStatus(error.message);return;}
  planButton.disabled=true;planNode.replaceChildren();setStatus('VERSAL анализирует просьбу и строит последовательность действий…');
  try{
   const response=await fetch(server+'/v1/phone/plan',{
    method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
    body:JSON.stringify({command:text}),cache:'no-store'
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||('Ошибка API '+response.status));
   const plan=data.plan||{};
   planNode.append(makeNode('h4','',plan.summary||'План VERSAL'));
   for(const action of (plan.actions||[])){
    const card=makeNode('article','phone-action-card');
    card.append(makeNode('strong','',action.id+'. '+(labels[action.type]||action.type)));
    card.append(makeNode('p','',action.details||action.title||''));
    const params=makeNode('pre','',JSON.stringify(action.params||{},null,2));
    card.append(params);
    if(action.type==='unsupported'){
     card.append(makeNode('p','phone-action-note','Этот шаг не будет передан в iPhone.'));
    }else{
     const button=makeNode('button','',action.requires_confirmation?'Подтвердить и передать':'Передать этот шаг в «Команды»');
     button.type='button';
     button.addEventListener('click',()=>handoff({versal_phone_action:action},!!action.requires_confirmation));
     card.append(button);
    }
    planNode.append(card);
   }
   planNode.append(makeNode('p','phone-action-note',plan.execution_note||'План составлен, действия ещё не выполнены.'));
   setStatus('План готов. Каждый шаг запускается отдельно по твоему нажатию.');
  }catch(error){setStatus(error.message||'Не удалось построить план.');}
  finally{planButton.disabled=false;}
 }
 planButton.addEventListener('click',planCommand);
})();