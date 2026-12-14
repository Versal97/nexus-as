(()=>{
 const command=document.getElementById('phoneControlCommand');
 const shortcut=document.getElementById('phoneControlShortcut');
 const status=document.getElementById('phoneControlStatus');
 const run=document.getElementById('runPhoneShortcut');
 const copy=document.getElementById('copyPhoneCommand');
 if(!command||!shortcut||!status||!run||!copy)return;
 const setStatus=value=>{status.textContent=value;};
 const buildUrl=()=>{
  const name=shortcut.value.trim();
  const text=command.value.trim();
  if(!name)throw new Error('Укажи точное название команды в приложении «Команды».');
  if(!text)throw new Error('Сначала напиши команду для iPhone.');
  return 'shortcuts://run-shortcut?'+new URLSearchParams({name,input:text}).toString();
 };
 run.addEventListener('click',()=>{
  try{
   const url=buildUrl();
   setStatus('Открываю приложение «Команды». Проверь действие и подтверди его там.');
   window.location.href=url;
  }catch(error){setStatus(error.message);}
 });
 copy.addEventListener('click',async()=>{
  try{
   const text=command.value.trim();
   if(!text)throw new Error('Сначала напиши команду для iPhone.');
   if(!navigator.clipboard?.writeText)throw new Error('Копирование недоступно в этом браузере. Выдели текст вручную.');
   await navigator.clipboard.writeText(text);
   setStatus('Команда скопирована. Её можно вставить в приложение «Команды».');
  }catch(error){setStatus(error.message||'Не удалось скопировать команду.');}
 });
 document.querySelectorAll('[data-phone-example]').forEach(button=>button.addEventListener('click',()=>{
  command.value=button.getAttribute('data-phone-example')||'';
  setStatus('Пример загружен. Проверь текст перед запуском.');
 }));
})();