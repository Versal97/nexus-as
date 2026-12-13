const $=selector=>document.querySelector(selector);
const storageGet=key=>{try{return window.localStorage.getItem(key)}catch{return null}};
const storageSet=(key,value)=>{try{window.localStorage.setItem(key,value)}catch(error){console.warn('Хранилище браузера недоступно:',error)}};
const storageRemove=key=>{try{window.localStorage.removeItem(key)}catch{}};
function openSettings(){
  const dialog=$('#settings');
  if(!dialog)return;
  if(typeof dialog.showModal==='function'){if(!dialog.open)dialog.showModal()}
  else dialog.setAttribute('open','');
}
window.addEventListener('error',event=>{
  console.error('VERSAL startup error:',event.error||event.message);
  const status=$('#status');
  if(status)status.textContent='Ошибка интерфейса. Обнови страницу; подробности доступны в консоли браузера.';
});
const chat=$('#chat'), input=$('#message'), sendBtn=$('#send'), imageBtn=$('#generateImage'), animateBtn=$('#animateImage');
const documentInput=$('#documentFile'), imageInput=$('#imageInput'), analyzeDocumentBtn=$('#analyzeDocument'), dlg=$('#settings');
const modelSelect=$('#modelSelect'), reasoningSelect=$('#reasoningSelect');
const voiceMic=$('#voiceMic'), voiceStatus=$('#voiceStatus'), voiceSelect=$('#voiceSelect'), voiceAutoSpeak=$('#voiceAutoSpeak');
const SpeechRecognitionAPI=window.SpeechRecognition||window.webkitSpeechRecognition;
let recognition=null, voiceListening=false, voiceSessionActive=false;
const voiceAutoKey='versal_voice_auto', voiceChoiceKey='versal_voice_choice';
if(voiceAutoSpeak)voiceAutoSpeak.checked=storageGet(voiceAutoKey)!=='false';
function setVoiceStatus(text){if(voiceStatus)voiceStatus.textContent=text}
function loadVoiceChoices(){
 if(!window.speechSynthesis||!voiceSelect)return;
 const selected=storageGet(voiceChoiceKey)||'', voices=window.speechSynthesis.getVoices();
 voiceSelect.replaceChildren(new Option('Автоматический',''));
 voices.forEach((v,i)=>voiceSelect.add(new Option(v.name+' · '+v.lang,v.voiceURI||String(i))));
 voiceSelect.value=selected;
 if(selected&&!voiceSelect.value)voiceSelect.value='';
}
if(window.speechSynthesis){loadVoiceChoices();window.speechSynthesis.onvoiceschanged=loadVoiceChoices;}
voiceSelect?.addEventListener('change',()=>storageSet(voiceChoiceKey,voiceSelect.value));
voiceAutoSpeak?.addEventListener('change',()=>storageSet(voiceAutoKey,String(voiceAutoSpeak.checked)));
function speakAnswer(text){
 if(!voiceAutoSpeak?.checked||!window.speechSynthesis||!text.trim())return;
 window.speechSynthesis.cancel();
 const utterance=new SpeechSynthesisUtterance(text.trim()), voices=window.speechSynthesis.getVoices();
 const selected=voiceSelect?.value;
 utterance.voice=voices.find(v=>(v.voiceURI||'')===selected)||voices.find(v=>v.lang.toLowerCase().startsWith('ru'))||null;
 utterance.lang=utterance.voice?.lang||'ru-RU';
 utterance.onstart=()=>setVoiceStatus('Озвучиваю ответ…');
 utterance.onend=()=>{setVoiceStatus('Готов к разговору');if(voiceSessionActive&&recognition){try{recognition.start()}catch(error){setVoiceStatus('Не удалось снова включить микрофон')}}};
 utterance.onerror=()=>setVoiceStatus('Не удалось озвучить ответ');
 window.speechSynthesis.speak(utterance);
}
if(SpeechRecognitionAPI&&voiceMic){
 recognition=new SpeechRecognitionAPI();recognition.lang='ru-RU';recognition.continuous=false;recognition.interimResults=true;
 let finalTranscript='';
 recognition.onstart=()=>{voiceListening=true;voiceMic.classList.add('listening');voiceMic.setAttribute('aria-label','Остановить запись');setVoiceStatus('Слушаю… Говори')};
 recognition.onresult=event=>{
  let interim='';
  for(let i=event.resultIndex;i<event.results.length;i++){const part=event.results[i][0].transcript;if(event.results[i].isFinal)finalTranscript+=part+' ';else interim+=part;}
  input.value=(finalTranscript+interim).trim();input.dispatchEvent(new Event('input',{bubbles:true}));
 };
 recognition.onerror=event=>setVoiceStatus(event.error==='not-allowed'?'Разреши доступ к микрофону':'Ошибка распознавания: '+event.error);
 recognition.onend=()=>{
  voiceListening=false;voiceMic.classList.remove('listening');voiceMic.setAttribute('aria-label','Начать распознавание речи');
  if(finalTranscript.trim()){input.value=finalTranscript.trim();input.dispatchEvent(new Event('input',{bubbles:true}));setVoiceStatus('Речь распознана — отправляю…');send();}
  else if(!voiceStatus.textContent.includes('Разреши'))setVoiceStatus('Готов к разговору');
 };
 voiceMic.addEventListener('click',()=>{
  if(voiceListening){voiceSessionActive=false;recognition.stop();window.speechSynthesis?.cancel();setVoiceStatus('Голосовой диалог остановлен');return;}
  if(voiceSessionActive){voiceSessionActive=false;window.speechSynthesis?.cancel();setVoiceStatus('Голосовой диалог остановлен');return;}
  voiceSessionActive=true;finalTranscript='';
  try{recognition.start()}catch(error){voiceSessionActive=false;setVoiceStatus('Микрофон уже используется')}
 });
}else if(voiceMic){
 voiceMic.addEventListener('click',()=>setVoiceStatus('Этот браузер не поддерживает голосовой ввод. На iPhone используй диктовку клавиатуры.'));
 setVoiceStatus('Голосовой ввод зависит от поддержки браузера');
}
const modelKey='nexus_model', reasoningKey='nexus_reasoning';
modelSelect.value=storageGet(modelKey)||'gpt-6.2-sol';
if(!modelSelect.value)modelSelect.value='gpt-6.2-sol';
reasoningSelect.value=storageGet(reasoningKey)||'medium';
if(!reasoningSelect.value)reasoningSelect.value='medium';
modelSelect.addEventListener('change',()=>storageSet(modelKey,modelSelect.value));
reasoningSelect.addEventListener('change',()=>storageSet(reasoningKey,reasoningSelect.value));
const sessionKey='nexus_session_id';
const chatsKey='nexus_recent_chats';
const historyPanel=$('#historyPanel'), historyList=$('#historyList');
let recentChats=[];
let historyLoadSeq=0;
let activeChatController=null;
try{
  const savedChats=JSON.parse(storageGet(chatsKey)||'[]');
  if(Array.isArray(savedChats))recentChats=savedChats.filter(item=>item&&typeof item.id==='string');
}catch(error){
  console.warn('Повреждённая локальная история очищена:',error);
  storageRemove(chatsKey);
}
function saveChats(){storageSet(chatsKey,JSON.stringify(recentChats.slice(0,30)))}
function rememberChat(title='Новый диалог'){
  const found=recentChats.find(item=>item.id===sessionId);
  if(found){if(title!=='Новый диалог'&&found.title==='Новый диалог')found.title=title;found.updated=Date.now()}
  else recentChats.unshift({id:sessionId,title,updated:Date.now()});
  recentChats.sort((a,b)=>b.updated-a.updated);saveChats();renderChatList();
}
function renderChatList(){
  historyList.replaceChildren();
  const query=($('#historySearch')?.value||'').trim().toLocaleLowerCase('ru-RU');
  const matches=recentChats.filter(item=>item.title.toLocaleLowerCase('ru-RU').includes(query));
  if(!recentChats.length||!matches.length){
    const empty=document.createElement('p');empty.className='history-empty';
    empty.textContent=recentChats.length?'По этому запросу ничего не найдено.':'Здесь появятся твои диалоги.';
    historyList.append(empty);return;
  }
  for(const item of matches){
    const button=document.createElement('button');button.type='button';button.className='history-item'+(item.id===sessionId?' active':'');
    const name=document.createElement('span');name.textContent=item.title;
    const date=document.createElement('small');date.textContent=new Date(item.updated).toLocaleDateString('ru-RU');
    button.append(name,date);button.onclick=()=>switchChat(item.id);historyList.append(button);
  }
}
window.renderHistoryList=renderChatList;
function switchChat(id){
  if(activeChatController){activeChatController.abort();activeChatController=null;}
  sessionId=id;storageSet(sessionKey,id);historyPanel.hidden=true;showWelcome();loadHistory();renderChatList();
}
$('#historySearch')?.addEventListener('input',renderChatList);
$('#historyBtn')?.addEventListener('click',()=>{historyPanel.hidden=!historyPanel.hidden;renderChatList()});
$('#closeHistory').onclick=()=>historyPanel.hidden=true;

const getServer=()=>storageGet('nexus_server')||'';
const getToken=()=>storageGet('nexus_token')||'';

function createSessionId(){
  return crypto.randomUUID
    ? crypto.randomUUID()
    : Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
}
let sessionId=storageGet(sessionKey);
if(!sessionId){sessionId=createSessionId();storageSet(sessionKey,sessionId)}

function bubble(text,who){
  const element=document.createElement('div');
  element.className='bubble '+who;
  element.textContent=text;
  chat.append(element);
  chat.scrollTop=chat.scrollHeight;
  return element;
}
function config(){return {server:getServer().replace(/\/+$/,''),token:getToken()}}
function showWelcome(){
  chat.innerHTML='<div class="welcome"><div class="orb">✦</div><h1>Привет. Я VERSAL.</h1><p>Задай вопрос — начнём.</p></div>';
}
function setSettingsStatus(text){$('#status').textContent=text}
function validServerAddress(value){
  try{
    const url=new URL(value);
    return url.protocol==='https:'||url.hostname==='localhost'||url.hostname==='127.0.0.1';
  }catch{return false}
}
async function responseJson(response){
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||`Ошибка сервера: HTTP ${response.status}`);
  return data;
}
async function loadHistory(){
  const {server,token}=config();
  const requestedSession=sessionId;
  const requestSeq=++historyLoadSeq;
  if(!server||!token)return;
  try{
    const response=await fetch(`${server}/v1/history?session_id=${encodeURIComponent(requestedSession)}`,{
      headers:{'Authorization':'Bearer '+token},
      cache:'no-store'
    });
    const data=await responseJson(response);
    if(requestSeq!==historyLoadSeq||requestedSession!==sessionId)return;
    chat.replaceChildren();
    if(data.items?.length){
      for(const item of data.items)bubble(
        item.content,
        item.role==='user'?'user':'assistant'
      );
    }else{
      showWelcome();
    }
  }catch(error){
    if(requestSeq===historyLoadSeq)console.error('Не удалось восстановить историю:',error);
  }
}

$('#settingsBtn').addEventListener('click',()=>{
  $('#profileName').value=storageGet('nexus_profile_name')||'';
  $('#server').value=getServer();
  $('#token').value=getToken();
  setSettingsStatus('');
  openSettings();
});
$('#save').addEventListener('click',()=>{
  const server=$('#server').value.trim().replace(/\/+$/,'');
  if(!validServerAddress(server)){
    setSettingsStatus('Укажи корректный HTTPS-адрес backend.');
    return;
  }
  const token=$('#token').value.trim();
  if(!token){
    setSettingsStatus('Введи NEXUS_API_TOKEN из настроек backend.');
    return;
  }
  storageSet('nexus_profile_name',$('#profileName').value.trim());
  storageSet('nexus_server',server);
  storageSet('nexus_token',token);
  dlg.close();
  loadHistory();
});
$('#test').addEventListener('click',async()=>{
  const server=$('#server').value.trim().replace(/\/+$/,'');
  const token=$('#token').value.trim();
  if(!validServerAddress(server)){
    setSettingsStatus('Укажи корректный HTTPS-адрес backend.');
    return;
  }
  if(!token){
    setSettingsStatus('Введи NEXUS_API_TOKEN, чтобы проверить не только сервер, но и авторизацию.');
    return;
  }
  setSettingsStatus('Проверяю сервер и токен…');
  try{
    const response=await fetch(server+'/v1/status',{
      headers:{'Authorization':'Bearer '+token},
      cache:'no-store'
    });
    const data=await responseJson(response);
    if(!data.openai_configured){
      setSettingsStatus('Сервер доступен, токен верный, но на Render не задан OPENAI_API_KEY.');
      return;
    }
    setSettingsStatus('Подключение исправно. Модель: '+(data.model||'настроена')+'.');
  }catch(error){
    setSettingsStatus(error.message||'Не удалось проверить сервер. Проверь адрес, токен и настройки Render.');
  }
});
$('#newChatBtn')?.addEventListener('click',()=>{
  if(chat.querySelector('.bubble')&&!window.confirm('Начать новый диалог? Текущая история останется на сервере.'))return;
  sessionId=createSessionId();
  storageSet(sessionKey,sessionId);
  rememberChat();
  showWelcome();
  input.focus();
});

async function send(){
  const message=input.value.trim();
  if(!message||sendBtn.disabled)return;
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const requestSession=sessionId;
  const controller=new AbortController();
  activeChatController=controller;
  bubble(message,'user');
  rememberChat(message.slice(0,42)+(message.length>42?'…':''));
  input.value='';
  sendBtn.disabled=true;
  const waiting=bubble('VERSAL думает…','assistant');
  try{
    const response=await fetch(server+'/v1/chat',{
      method:'POST',
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'text/event-stream'},
      body:JSON.stringify({message,session_id:requestSession,model:modelSelect.value,reasoning_effort:reasoningSelect.value}),
      signal:controller.signal
    });
    if(!response.ok)throw new Error((await responseJson(response)).detail||`Ошибка сервера: HTTP ${response.status}`);
    if(!response.body)throw new Error('Backend не поддерживает потоковый ответ');

    const reader=response.body.getReader();
    const decoder=new TextDecoder();
    let buffer='',started=false,completed=false,assistantAnswer='';
    const consumeBlock=block=>{
      const dataLines=block.split('\n').filter(line=>line.startsWith('data:'));
      if(!dataLines.length)return;
      const payload=dataLines.map(line=>line.slice(5).trimStart()).join('\n');
      let data;
      try{data=JSON.parse(payload)}catch{throw new Error('Сервер прислал некорректный потоковый ответ')}
      if(data.error)throw new Error(data.error);
      if(data.delta){
        if(!started){waiting.textContent='';started=true}
        waiting.textContent+=data.delta;assistantAnswer+=data.delta;
        chat.scrollTop=chat.scrollHeight;
      }
      if(data.done)completed=true;
    };
    while(true){
      const {value,done}=await reader.read();
      if(done)break;
      buffer+=decoder.decode(value,{stream:true}).replace(/\r\n/g,'\n');
      const blocks=buffer.split('\n\n');
      buffer=blocks.pop()||'';
      for(const block of blocks)consumeBlock(block);
    }
    buffer+=decoder.decode().replace(/\r\n/g,'\n');
    if(buffer.trim())consumeBlock(buffer);
    if(!started)throw new Error('Модель не вернула текст. Проверь доступность модели и лимиты API.');
    if(!completed)console.warn('Поток завершился без маркера done; текст ответа сохранён.');
    speakAnswer(assistantAnswer);
  }catch(error){
    if(error.name==='AbortError'){
      waiting.remove();
    }else{
      const detail=error.message||'';
      if(detail==='Failed to fetch'||detail==='Load failed'||detail==='NetworkError when attempting to fetch resource.'){
        waiting.textContent='Backend недоступен. Проверь HTTPS-адрес в ⚙ и убедись, что сервис запущен.';
      }else{
        waiting.textContent=detail||'Не удалось получить ответ от backend.';
      }
    }
  }finally{
    if(activeChatController===controller)activeChatController=null;
    sendBtn.disabled=false;
    if(requestSession===sessionId)input.focus();
  }
}
async function generateImage(){
  const prompt=input.value.trim();
  if(imageBtn.disabled)return;
  if(!prompt){
    bubble('Напиши, какое изображение создать или что изменить на фото.','assistant');
    input.focus();
    return;
  }
  const imageFile=imageInput.files?.[0];
  if(imageFile&&imageFile.size>10*1024*1024){
    bubble('Фото больше 10 МБ. Выбери файл поменьше.','assistant');
    return;
  }
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  bubble(imageFile?`${prompt}\nФото: ${imageFile.name}`:prompt,'user');
  rememberChat(prompt.slice(0,42)+(prompt.length>42?'…':''));
  input.value='';
  imageBtn.disabled=true;
  const waiting=bubble(imageFile?'Изменяю фото…':'Создаю изображение…','assistant');
  try{
    let response;
    if(imageFile){
      const form=new FormData();
      form.append('file',imageFile);
      form.append('prompt',prompt);
      response=await fetch(server+'/v1/images/edit',{
        method:'POST',
        headers:{'Authorization':'Bearer '+token},
        body:form
      });
    }else{
      response=await fetch(server+'/v1/images',{
        method:'POST',
        headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
        body:JSON.stringify({prompt})
      });
    }
    const data=await responseJson(response);
    const image=document.createElement('img');
    image.className='generated-image';
    image.alt='Изображение по запросу: '+prompt;
    image.src=data.image_url;
    waiting.textContent='';
    waiting.append(image);
    if(imageFile){
      imageInput.value='';
      $('#selectedImage').textContent='';
    }
  }catch(error){
    waiting.textContent=error.message||'Не удалось создать изображение.';
  }finally{
    imageBtn.disabled=false;
    input.focus();
  }
}
async function animateImage(){
  const imageFile=imageInput.files?.[0];
  if(!imageFile){
    bubble('Сначала прикрепи фото кнопкой «Фото», затем нажми «Оживить».','assistant');
    imageInput.click();
    return;
  }
  if(animateBtn.disabled)return;
  if(imageFile.size>10*1024*1024){
    bubble('Фото больше 10 МБ. Выбери файл поменьше.','assistant');
    return;
  }
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const prompt=input.value.trim()||'Оживи это фото естественным плавным движением. Сохрани внешность, одежду и композицию.';
  bubble(prompt+'\\nФото для оживления: '+imageFile.name,'user');
  rememberChat('Оживление: '+imageFile.name);
  input.value='';
  animateBtn.disabled=true;
  const waiting=bubble('Оживляю фото — создаю короткую анимацию…','assistant');
  const form=new FormData();
  form.append('file',imageFile);
  form.append('prompt',prompt);
  try{
    const response=await fetch(server+'/v1/images/animate',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:form
    });
    const data=await responseJson(response);
    const image=document.createElement('img');
    image.className='generated-image animated-image';
    image.alt='Оживлённое фото';
    image.src=data.image_url;
    waiting.textContent='';
    waiting.append(image);
    const note=document.createElement('small');
    note.className='animation-caption';
    note.textContent='Анимированный GIF · плавное движение камеры';
    waiting.append(note);
    imageInput.value='';
    $('#selectedImage').textContent='';
  }catch(error){
    waiting.textContent=error.message||'Не удалось оживить фото.';
  }finally{
    animateBtn.disabled=false;
    input.focus();
  }
}
async function analyzeDocument(){
  const file=documentInput.files?.[0];
  if(!file||analyzeDocumentBtn.disabled)return;
  if(file.size>10*1024*1024){
    bubble('Файл больше 10 МБ. Выбери файл поменьше.','assistant');
    return;
  }
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const prompt=input.value.trim()||'Кратко проанализируй документ и выдели ключевые выводы.';
  bubble(`Файл: ${file.name}\n${prompt}`,'user');
  rememberChat('Документ: '+file.name);
  input.value='';
  analyzeDocumentBtn.disabled=true;
  const waiting=bubble('Анализирую документ…','assistant');
  const form=new FormData();
  form.append('file',file);
  form.append('prompt',prompt);
  try{
    const response=await fetch(server+'/v1/documents/analyze',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:form
    });
    const data=await responseJson(response);
    waiting.textContent=data.answer||'Модель не вернула результат анализа.';
  }catch(error){
    waiting.textContent=error.message||'Не удалось проанализировать документ.';
  }finally{
    analyzeDocumentBtn.disabled=!documentInput.files.length;
    input.focus();
  }
}
sendBtn.addEventListener('click',send);
imageBtn.addEventListener('click',generateImage);
animateBtn.addEventListener('click',animateImage);
imageInput.addEventListener('change',()=>{
  const file=imageInput.files?.[0];
  $('#selectedImage').textContent=file?file.name:'';
});
input.addEventListener('input',()=>{
  input.style.height='auto';
  input.style.height=Math.min(input.scrollHeight,130)+'px';
});
documentInput.addEventListener('change',()=>{
  const file=documentInput.files?.[0];
  $('#selectedDocument').textContent=file?file.name:'';
  analyzeDocumentBtn.disabled=!file;
});
analyzeDocumentBtn.addEventListener('click',analyzeDocument);
const toolsMenu=document.querySelector('.tool-menu');
if(toolsMenu){
  toolsMenu.querySelector('.tool-menu-panel').addEventListener('click',event=>{
    if(event.target.closest('button:not(:disabled)'))toolsMenu.open=false;
  });
  imageInput.addEventListener('change',()=>{if(imageInput.files?.length)toolsMenu.open=false});
  documentInput.addEventListener('change',()=>{if(documentInput.files?.length)toolsMenu.open=false});
}
input.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();send()}
});
rememberChat();
renderChatList();
loadHistory();
const warmServer=config().server;
if(warmServer){
  fetch(warmServer+'/health',{cache:'no-store'}).catch(()=>{});
}
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js?v=38',{updateViaCache:'none'}).then(registration=>registration.update()).catch(error=>console.error('Не удалось обновить приложение:',error)));
