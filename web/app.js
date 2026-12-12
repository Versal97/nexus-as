const $=selector=>document.querySelector(selector);
const chat=$('#chat'), input=$('#message'), sendBtn=$('#send'), imageBtn=$('#generateImage');
const documentInput=$('#documentFile'), analyzeDocumentBtn=$('#analyzeDocument'), dlg=$('#settings');
const sessionKey='nexus_session_id';
const getServer=()=>localStorage.getItem('nexus_server')||'';
const getToken=()=>localStorage.getItem('nexus_token')||'';

function createSessionId(){
  return crypto.randomUUID
    ? crypto.randomUUID()
    : Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
}
let sessionId=localStorage.getItem(sessionKey);
if(!sessionId){sessionId=createSessionId();localStorage.setItem(sessionKey,sessionId)}

function bubble(text,who,messageId=null,feedbackSubmitted=false){
  const element=document.createElement('div');
  element.className='bubble '+who;
  element.textContent=text;
  chat.append(element);
  if(who==='assistant'&&messageId)addFeedbackActions(element,messageId,feedbackSubmitted);
  chat.scrollTop=chat.scrollHeight;
  return element;
}
function addFeedbackActions(message,messageId,submitted=false){
  const controls=document.createElement('div');
  controls.className='feedback-tools';
  const ratingButtons=document.createElement('div');
  ratingButtons.className='feedback-ratings';
  let rating=0;
  for(const [value,label] of [[5,'👍'],[1,'👎']]){
    const button=document.createElement('button');
    button.type='button';
    button.className='feedback-button';
    button.textContent=label;
    button.setAttribute('aria-label',value===5?'Полезный ответ':'Неполезный ответ');
    button.setAttribute('aria-pressed','false');
    button.disabled=submitted;
    button.onclick=()=>{
      rating=value;
      ratingButtons.querySelectorAll('button').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));
      updateSubmitState();
    };
    ratingButtons.append(button);
  }
  const submit=document.createElement('button');
  submit.type='button';
  submit.className='feedback-submit';
  submit.textContent='Учесть';
  submit.disabled=submitted||!rating;
  const status=document.createElement('span');
  status.className='feedback-status';
  status.textContent=submitted?'Учтено':'';
  const updateSubmitState=()=>{submit.disabled=submitted||!rating};
  submit.onclick=async()=>{
    const {server,token}=config();
    if(!server||!token){status.textContent='Сначала настрой подключение';return}
    submit.disabled=true;
    try{
      const response=await fetch(server+'/v1/feedback',{
        method:'POST',
        headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
        body:JSON.stringify({
          session_id:sessionId,
          message_id:messageId,
          rating,
          preference:null
        })
      });
      await responseJson(response);
      status.textContent='Учтено';
      ratingButtons.querySelectorAll('button').forEach(button=>button.disabled=true);
    }catch(error){
      status.textContent=error.message||'Не удалось сохранить оценку';
      submit.disabled=false;
    }
  };
  controls.append(ratingButtons,submit,status);
  message.append(controls);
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
  if(!server||!token)return;
  try{
    const response=await fetch(`${server}/v1/history?session_id=${encodeURIComponent(sessionId)}`,{
      headers:{'Authorization':'Bearer '+token}
    });
    const data=await responseJson(response);
    if(data.items?.length){
      chat.replaceChildren();
      for(const item of data.items)bubble(
        item.content,
        item.role==='user'?'user':'assistant',
        item.message_id,
        item.feedback_submitted
      );
    }
  }catch(error){
    console.error('Не удалось восстановить историю:',error);
  }
}

$('#settingsBtn').onclick=()=>{
  $('#server').value=getServer();
  $('#token').value=getToken();
  setSettingsStatus('');
  dlg.showModal();
};
$('#save').onclick=()=>{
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
  localStorage.setItem('nexus_server',server);
  localStorage.setItem('nexus_token',token);
  dlg.close();
  loadHistory();
};
$('#test').onclick=async()=>{
  const server=$('#server').value.trim().replace(/\/+$/,'');
  if(!validServerAddress(server)){
    setSettingsStatus('Укажи корректный HTTPS-адрес backend.');
    return;
  }
  setSettingsStatus('Проверяю сервер…');
  try{
    const response=await fetch(server+'/health');
    const data=await responseJson(response);
    setSettingsStatus(`Сервер отвечает: ${data.status}`);
  }catch(error){
    setSettingsStatus(error.message||'Не удалось подключиться к серверу.');
  }
};
$('#newChatBtn').onclick=()=>{
  if(chat.querySelector('.bubble')&&!window.confirm('Начать новый диалог? Текущая история останется на сервере.'))return;
  sessionId=createSessionId();
  localStorage.setItem(sessionKey,sessionId);
  showWelcome();
  input.focus();
};

async function send(){
  const message=input.value.trim();
  if(!message||sendBtn.disabled)return;
  const {server,token}=config();
  if(!server||!token){
    dlg.showModal();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  bubble(message,'user');
  input.value='';
  sendBtn.disabled=true;
  const waiting=bubble('VERSAL думает…','assistant');
  try{
    const response=await fetch(server+'/v1/chat',{
      method:'POST',
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'text/event-stream'},
      body:JSON.stringify({message,session_id:sessionId})
    });
    if(!response.ok){
      throw new Error((await responseJson(response)).detail||`Ошибка сервера: HTTP ${response.status}`);
    }
    if(!response.body){
      throw new Error('Backend не поддерживает потоковый ответ');
    }
    const reader=response.body.getReader();
    const decoder=new TextDecoder();
    let buffer='',started=false;
    while(true){
      const {value,done}=await reader.read();
      if(done)break;
      buffer+=decoder.decode(value,{stream:true});
      const blocks=buffer.split('\n\n');
      buffer=blocks.pop()||'';
      for(const block of blocks){
        const line=block.split('\n').find(item=>item.startsWith('data:'));
        if(!line)continue;
        const data=JSON.parse(line.slice(5).trim());
        if(data.error)throw new Error(data.error);
        if(data.delta){
          if(!started){waiting.textContent='';started=true}
          waiting.textContent+=data.delta;
          chat.scrollTop=chat.scrollHeight;
        }
        if(data.done&&data.message_id){
          addFeedbackActions(waiting,data.message_id);
        }
      }
    }
    if(!started)throw new Error('Пустой ответ модели');
  }catch(error){
    const detail=error.message||'';
    if(detail==='Failed to fetch'||detail==='Load failed'||detail==='NetworkError when attempting to fetch resource.'){
      waiting.textContent='Backend недоступен. Проверь HTTPS-адрес в ⚙ и убедись, что сервис запущен на Render. Если backend ещё не создан, сначала разверни его.';
    }else{
      waiting.textContent=detail||'Не удалось получить ответ от backend.';
    }
  }finally{
    sendBtn.disabled=false;
    input.focus();
  }
}
async function generateImage(){
  const prompt=input.value.trim();
  if(!prompt||imageBtn.disabled)return;
  const {server,token}=config();
  if(!server||!token){
    dlg.showModal();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  bubble(prompt,'user');
  input.value='';
  imageBtn.disabled=true;
  const waiting=bubble('Создаю изображение…','assistant');
  try{
    const response=await fetch(server+'/v1/images',{
      method:'POST',
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
      body:JSON.stringify({prompt})
    });
    const data=await responseJson(response);
    const image=document.createElement('img');
    image.className='generated-image';
    image.alt='Изображение по запросу: '+prompt;
    image.src=data.image_url;
    waiting.textContent='';
    waiting.append(image);
  }catch(error){
    waiting.textContent=error.message||'Не удалось создать изображение.';
  }finally{
    imageBtn.disabled=false;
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
    dlg.showModal();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const prompt=input.value.trim()||'Кратко проанализируй документ и выдели ключевые выводы.';
  bubble(`Файл: ${file.name}\n${prompt}`,'user');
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
sendBtn.onclick=send;
imageBtn.onclick=generateImage;
documentInput.addEventListener('change',()=>{
  const file=documentInput.files?.[0];
  $('#selectedDocument').textContent=file?file.name:'';
  analyzeDocumentBtn.disabled=!file;
});
analyzeDocumentBtn.onclick=analyzeDocument;
input.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();send()}
});
loadHistory();
const warmServer=config().server;
if(warmServer){
  fetch(warmServer+'/health',{cache:'no-store'}).catch(()=>{});
}
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js?v=13',{updateViaCache:'none'}).then(registration=>registration.update()).catch(error=>console.error('Не удалось обновить приложение:',error)));
