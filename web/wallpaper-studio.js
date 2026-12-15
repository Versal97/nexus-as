(()=>{
 const promptNode=document.getElementById('wallpaperPrompt');
 const styleNode=document.getElementById('wallpaperStyle');
 const button=document.getElementById('createWallpaper');
 const result=document.getElementById('wallpaperResult');
 if(!promptNode||!styleNode||!button||!result)return;
 const config=()=>({server:(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
 button.addEventListener('click',async()=>{
  const description=promptNode.value.trim();
  if(!description){result.textContent='Сначала опиши, какую заставку создать.';promptNode.focus();return;}
  const {server,token}=config();
  if(!server||!token){result.textContent='Сначала настрой подключение к VERSAL AI в профиле.';return;}
  if(button.disabled)return;
  button.disabled=true;
  result.textContent='Создаю вертикальные обои для iPhone…';
  try{
   const prompt='Create a premium iPhone lock-screen wallpaper. Vertical portrait composition, 2:3 aspect ratio, designed to be cropped for a tall phone screen. Keep the main subject in the central safe area, leave clean uncluttered negative space near the top for the clock and near the bottom for lock-screen controls. No text, no letters, no logos, no watermark. Style: '+styleNode.value+'. User description: '+description;
   const response=await fetch(server+'/v1/images',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify({prompt,size:'1024x1536'})});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||'Ошибка генерации: HTTP '+response.status);
   if(!data.image_url)throw new Error('Сервер не вернул изображение.');
   result.replaceChildren();
   const image=document.createElement('img');
   image.className='wallpaper-preview';image.alt='Предпросмотр заставки VERSAL для iPhone';image.src=data.image_url;image.loading='eager';
   const link=document.createElement('a');
   link.className='wallpaper-save-link';link.href=data.image_url;link.target='_blank';link.rel='noopener';link.textContent='Открыть изображение и сохранить в Фото';
   const hint=document.createElement('p');hint.className='studio-note';hint.textContent='На iPhone: открой изображение → Поделиться → Сохранить изображение. Затем в Фото выбери «Использовать как обои».';
   result.append(image,link,hint);
  }catch(error){result.textContent=error.message||'Не удалось создать заставку.';}
  finally{button.disabled=false;}
 });
})();