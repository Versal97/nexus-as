const $=selector=>document.querySelector(selector);
const chat=$('#chat'), input=$('#message'), sendBtn=$('#send'), dlg=$('#settings');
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
  chat.innerHTML='<div class="welcome"><div class="orb">✦</div><h1>Привет. Я NEXUS.</h1><p>Задай вопрос — начнём.</p></div>';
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
      for(const item of data.items)bubble(item.content,item.role==='user'?'user':'assistant');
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
  const waiting=bubble('NEXUS думает…','assistant');
  try{
    const response=await fetch(server+'/v1/chat',{
      method:'POST',
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
      body:JSON.stringify({message,session_id:sessionId})
    });
    const data=await responseJson(response);
    waiting.textContent=data.answer||'Пустой ответ';
  }catch(error){
    waiting.textContent=error.message||'Не удалось подключиться. Проверь сервер и токен.';
  }finally{
    sendBtn.disabled=false;
    input.focus();
  }
}
sendBtn.onclick=send;
input.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();send()}
});
loadHistory();
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js').catch(()=>{}));
