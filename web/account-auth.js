(()=> {
 const accountEmail=document.getElementById('accountEmail');
 const accountPassword=document.getElementById('accountPassword');
 const accountStatus=document.getElementById('accountStatus');
 const accountLogin=document.getElementById('accountLogin');
 const accountRegister=document.getElementById('accountRegister');
 const accountLogout=document.getElementById('accountLogout');
 const serverInput=document.getElementById('server');
 const DEFAULT_API_SERVER='https://nexus-ai-api-5zcj.onrender.com';
 const setStatus=value=>{if(accountStatus)accountStatus.textContent=value;};
 async function accountAction(action){
  const server=(serverInput?.value||localStorage.getItem('nexus_server')||DEFAULT_API_SERVER).trim().replace(/\/+$/,'');
  let parsedServer;
  try{parsedServer=new URL(server);}catch{setStatus('Укажи корректный адрес сервера.');return;}
  if(parsedServer.protocol!=='https:'&&parsedServer.hostname!=='localhost'&&parsedServer.hostname!=='127.0.0.1'){
   setStatus('Адрес сервера должен использовать HTTPS.');return;
  }
  const email=(accountEmail?.value||'').trim();
  const password=accountPassword?.value||'';
  if(!email||!password){setStatus('Введи электронную почту и пароль.');return;}
  if(action==='register'&&password.length<12){setStatus('Для нового аккаунта нужен пароль не короче 12 символов.');return;}
  accountLogin.disabled=true;accountRegister.disabled=true;
  setStatus(action==='register'?'Создаю защищённый аккаунт…':'Выполняю вход…');
  try{
   const response=await fetch(server+'/v1/auth/'+action,{
    method:'POST',
    headers:{'Content-Type':'application/json','Accept':'application/json'},
    body:JSON.stringify({email,password}),
    cache:'no-store'
   });
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||('Ошибка входа: HTTP '+response.status));
   if(!data.access_token)throw new Error('Сервер не вернул подтверждение входа.');
   const sessionResponse=await fetch(server+'/v1/auth/session',{
    method:'POST',
    headers:{Authorization:'Bearer '+data.access_token,'Content-Type':'application/json','Accept':'application/json'},
    body:JSON.stringify({}),
    cache:'no-store'
   });
   const sessionData=await sessionResponse.json().catch(()=>({}));
   if(!sessionResponse.ok||!sessionData.session_id||!sessionData.profile_session_id)
    throw new Error(sessionData.detail||'Не удалось создать защищённую сессию.');
   const normalizedEmail=(data.user?.email||email).toLowerCase();
   const previousEmail=(localStorage.getItem('nexus_account_email')||'').toLowerCase();
   const previousToken=localStorage.getItem('nexus_token')||'';
   if(!previousEmail&&previousToken&&!localStorage.getItem('nexus_service_token'))
    localStorage.setItem('nexus_service_token',previousToken);
   if(previousEmail!==normalizedEmail)localStorage.removeItem('nexus_recent_chats');
   localStorage.setItem('nexus_server',server);
   localStorage.setItem('nexus_token',data.access_token);
   localStorage.setItem('nexus_session_id',sessionData.session_id);
   localStorage.setItem('nexus_profile_session_id',sessionData.profile_session_id);
   localStorage.setItem('nexus_account_email',normalizedEmail);
   accountPassword.value='';
   setStatus('Вход выполнен. Загружаю личную память…');
   window.location.reload();
  }catch(error){setStatus(error.message||'Не удалось выполнить вход.');}
  finally{accountLogin.disabled=false;accountRegister.disabled=false;}
 }
 accountLogin?.addEventListener('click',()=>accountAction('login'));
 accountRegister?.addEventListener('click',()=>accountAction('register'));

 const accountSection=document.querySelector('.account-auth');
 const forgotButton=document.createElement('button');
 forgotButton.type='button';forgotButton.className='secondary';
 forgotButton.id='accountForgotPassword';forgotButton.textContent='Забыли пароль?';
 const resetPassword=document.createElement('input');
 resetPassword.type='password';resetPassword.autocomplete='new-password';
 resetPassword.minLength=12;resetPassword.maxLength=256;
 resetPassword.placeholder='Новый пароль — не менее 12 символов';
 resetPassword.setAttribute('aria-label','Новый пароль');resetPassword.hidden=true;
 const resetButton=document.createElement('button');
 resetButton.type='button';resetButton.className='send';
 resetButton.textContent='Сохранить новый пароль';resetButton.hidden=true;
 if(accountSection&&accountStatus)accountStatus.before(forgotButton,resetPassword,resetButton);
 function getServer(){
  const value=(serverInput?.value||localStorage.getItem('nexus_server')||DEFAULT_API_SERVER).trim().replace(/\/+$/, '');
  let parsed;try{parsed=new URL(value);}catch{throw new Error('Укажи корректный адрес сервера.');}
  if(parsed.protocol!=='https:'&&parsed.hostname!=='localhost'&&parsed.hostname!=='127.0.0.1')throw new Error('Адрес сервера должен использовать HTTPS.');
  return value;
 }
 forgotButton.addEventListener('click',async()=>{
  let server;try{server=getServer();}catch(e){setStatus(e.message);return;}
  const email=(accountEmail?.value||'').trim();
  if(!email){setStatus('Сначала введи электронную почту аккаунта.');return;}
  forgotButton.disabled=true;setStatus('Отправляю запрос на восстановление…');
  try{
   const response=await fetch(server+'/v1/auth/request-password-reset',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({email}),cache:'no-store'});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||'Не удалось отправить запрос.');
   setStatus(data.message||'Если аккаунт существует, письмо будет отправлено.');
  }catch(e){setStatus(e.message||'Восстановление временно недоступно.');}
  finally{forgotButton.disabled=false;}
 });
 const resetToken=new URLSearchParams(location.hash.startsWith('#')?location.hash.slice(1):location.hash).get('reset_token');
 if(resetToken){
  // Remove the one-time secret from browser history/address bar immediately.
  history.replaceState({},document.title,location.pathname+location.search);
  const settingsDialog=document.getElementById('settings');
  if(settingsDialog&&typeof settingsDialog.showModal==='function')settingsDialog.showModal();
  forgotButton.hidden=true;resetPassword.hidden=false;resetButton.hidden=false;
  setStatus('Создай новый пароль для аккаунта.');
  resetButton.addEventListener('click',async()=>{
   let server;try{server=getServer();}catch(e){setStatus(e.message);return;}
   const password=resetPassword.value;
   if(password.length<12){setStatus('Новый пароль должен содержать не менее 12 символов.');return;}
   resetButton.disabled=true;setStatus('Меняю пароль…');
   try{
    const response=await fetch(server+'/v1/auth/reset-password',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({token:resetToken,password}),cache:'no-store'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||'Ссылка недействительна или истекла.');
    resetPassword.value='';resetPassword.hidden=true;resetButton.hidden=true;
    history.replaceState({},document.title,location.pathname+location.hash);
    setStatus('Пароль изменён. Все прежние входы отключены. Войди с новым паролем.');
   }catch(e){setStatus(e.message||'Не удалось изменить пароль.');}
   finally{resetButton.disabled=false;}
  });
 }

 const savedAccount=localStorage.getItem('nexus_account_email');
 if(savedAccount&&accountStatus)accountStatus.textContent='Аккаунт подключён: '+savedAccount;
 if(accountLogout&&savedAccount)accountLogout.hidden=false;
 accountLogout?.addEventListener('click',async()=>{
  accountLogout.disabled=true;
  const token=localStorage.getItem('nexus_token')||'';
  const server=(localStorage.getItem('nexus_server')||DEFAULT_API_SERVER).replace(/\/+$/,'');
  try{
   if(token)await fetch(server+'/v1/auth/logout',{
    method:'POST',headers:{Authorization:'Bearer '+token,'Accept':'application/json'},cache:'no-store'
   });
  }catch(error){console.warn('Серверный выход не подтвердился; локальные данные будут очищены.',error);}
  finally{
   for(const key of ['nexus_token','nexus_session_id','nexus_profile_session_id','nexus_account_email','nexus_recent_chats'])
    localStorage.removeItem(key);
   window.location.reload();
  }
 });
})();