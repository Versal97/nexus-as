(()=>{
 const form=document.getElementById('musicSearchForm');
 if(!form)return;
 const queryInput=document.getElementById('musicSearchQuery');
 const button=document.getElementById('musicSearchButton');
 const status=document.getElementById('musicSearchStatus');
 const results=document.getElementById('musicSearchResults');
 const config=()=>{
  const server=(localStorage.getItem('nexus_server')||'').trim().replace(/\/+$/,'');
  const token=(localStorage.getItem('nexus_token')||'').trim();
  return {server,token};
 };
 const element=(tag,className,text)=>{
  const node=document.createElement(tag);
  if(className)node.className=className;
  if(text!==undefined)node.textContent=text;
  return node;
 };
 const render=items=>{
  results.replaceChildren();
  for(const track of items){
   const card=element('article','music-track-card');
   const cover=element('img','music-track-cover');
   if(track.artwork_url)cover.src=track.artwork_url;
   cover.alt='Обложка альбома';
   cover.loading='lazy';
   const details=element('div','music-track-details');
   details.append(element('strong','music-track-title',track.title),element('span','music-track-artist',track.artist));
   if(track.album)details.append(element('small','music-track-album',track.album));
   const audio=element('audio','music-track-audio');
   audio.controls=true;audio.preload='none';audio.src=track.preview_url;
   audio.setAttribute('aria-label','Прослушать превью: '+track.title);
   audio.addEventListener('play',()=>{
    results.querySelectorAll('audio').forEach(other=>{if(other!==audio)other.pause();});
   });
   const actions=element('div','music-track-actions');
   const open=element('a','music-track-open','Полная версия ↗');
   if(track.track_url){open.href=track.track_url;open.target='_blank';open.rel='noopener noreferrer';}
   else open.hidden=true;
   actions.append(open);
   details.append(audio,actions);
   card.append(cover,details);results.append(card);
  }
 };
 form.addEventListener('submit',async event=>{
  event.preventDefault();
  const q=queryInput.value.trim();
  if(q.length<2){status.textContent='Введи хотя бы два символа.';return;}
  const {server,token}=config();
  if(!server||!token){status.textContent='Сначала подключи сервер в настройках VERSAL AI.';return;}
  button.disabled=true;status.textContent='Ищу композиции…';results.replaceChildren();
  try{
   const response=await fetch(server+'/v1/music/search?q='+encodeURIComponent(q),{headers:{Authorization:'Bearer '+token},cache:'no-store'});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||'Не удалось выполнить поиск.');
   render(data.items||[]);
   status.textContent=data.count?'Найдено композиций: '+data.count:'Ничего не найдено с доступным превью. Попробуй другое написание.';
  }catch(error){status.textContent=error.message||'Ошибка поиска музыки.';}
  finally{button.disabled=false;}
 });
})();
