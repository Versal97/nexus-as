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