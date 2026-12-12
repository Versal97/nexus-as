const $=s=>document.querySelector(s), chat=$('#chat'), input=$('#message'), sendBtn=$('#send'), dlg=$('#settings');
const getServer=()=>localStorage.getItem('nexus_server')||'', getToken=()=>localStorage.getItem('nexus_token')||'';
const sessionKey='nexus_session_id';
let sessionId=localStorage.getItem(sessionKey);
if(!sessionId){sessionId=crypto.randomUUID?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');localStorage.setItem(sessionKey,sessionId)}
function bubble(text,who){const d=document.createElement('div');d.className='bubble '+who;d.textContent=text;chat.append(d);chat.scrollTop=chat.scrollHeight;return d}
function config(){return {server:getServer().replace(/\/+$/,''),token:getToken()}}
$('#settingsBtn').onclick=()=>{ $('#server').value=getServer();$('#token').value=getToken();$('#status').textContent='';dlg.showModal() };
$('#save').onclick=()=>{localStorage.setItem('nexus_server',$('#server').value.trim().replace(/\/+$/,''));localStorage.setItem('nexus_token',$('#token').value.trim())};
$('#test').onclick=async()=>{const s=$('#server').value.trim().replace(/\/+$/,'');$('#status').textContent='Проверяю…';try{const r=await fetch(s+'/health');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();$('#status').textContent='Сервер отвечает: '+j.status}catch(e){$('#status').textContent='Не удалось подключиться. Проверь HTTPS-адрес и доступность сервера.'}};
async function send(){const message=input.value.trim();if(!message||sendBtn.disabled)return;const c=config();if(!c.server||!c.token){dlg.showModal();$('#status').textContent='Сначала укажи адрес backend и токен.';return}
bubble(message,'user');input.value='';sendBtn.disabled=true;const wait=bubble('NEXUS думает…','assistant');
try{const r=await fetch(c.server+'/v1/chat',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+c.token},body:JSON.stringify({message,session_id:sessionId})});const j=await r.json();if(!r.ok)throw Error(j.detail||'Ошибка сервера');wait.textContent=j.answer||'Пустой ответ'}catch(e){wait.textContent='Не удалось получить ответ. Проверь подключение, токен и настройки сервера.'}finally{sendBtn.disabled=false;input.focus()}}
sendBtn.onclick=send;input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}});
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js').catch(()=>{}));
