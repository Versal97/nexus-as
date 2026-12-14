(()=> {
 const picker=document.getElementById('songAudioFile');
 const button=document.getElementById('identifySong');
 const status=document.getElementById('songIdentifyStatus');
 const result=document.getElementById('songIdentifyResult');
 if(!picker||!button||!status||!result)return;
 const setStatus=value=>{status.textContent=value;};
 const config=()=>{
  const server=(localStorage.getItem('nexus_server')||'').replace(/\\/+$/,'');
  const token=localStorage.getItem('nexus_token')||'';
  if(!server||!token)throw new Error('Сначала подключи сервер VERSAL в настройках.');
  return {server,token};
 };
 button.addEventListener('click',async()=>{
  const file=picker.files?.[0];
  if(!file){setStatus('Сначала выбери аудиофайл.');return;}
  if(file.size>20*1024*1024){setStatus('Файл больше 20 МБ. Выбери запись покороче.');return;}
  let server,token;
  try{({server,token}=config());}catch(error){setStatus(error.message);return;}
  button.disabled=true;result.replaceChildren();setStatus('Слушаю фрагмент и ищу совпадение…');
  try{
   const form=new FormData();form.append('file',file,file.name);
   const response=await fetch(server+'/v1/music/identify',{method:'POST',headers:{Authorization:'Bearer '+token},body:form});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||('Ошибка поиска: HTTP '+response.status));
   if(!data.matched){setStatus(data.message||'Совпадение не найдено. Попробуй другой фрагмент.');return;}
   const heading=document.createElement('h4');heading.textContent=data.title+' — '+data.artist;result.append(heading);
   if(data.album){const album=document.createElement('p');album.textContent='Альбом: '+data.album;result.append(album);}
   if(data.release_date){const date=document.createElement('p');date.textContent='Дата: '+data.release_date;result.append(date);}
   for(const item of (Array.isArray(data.links)?data.links:[])){
    try{const url=new URL(item.url);if(url.protocol!=='https:')continue;const link=document.createElement('a');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Открыть: '+item.label;result.append(link);}catch{}
   }
   setStatus('Песня найдена. Проверь совпадение по ссылкам.');
  }catch(error){setStatus(error.message||'Не удалось распознать песню.');}
  finally{button.disabled=false;}
 });
})();
