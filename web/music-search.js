(()=>{
 'use strict';
 const form=document.getElementById('musicSearchForm');
 if(!form)return;
 const queryInput=document.getElementById('musicSearchQuery');
 const button=document.getElementById('musicSearchButton');
 const status=document.getElementById('musicSearchStatus');
 const results=document.getElementById('musicSearchResults');
 const fileInput=document.getElementById('localMusicFile');
 const localStatus=document.getElementById('localMusicStatus');
 const localPlayer=document.getElementById('localMusicPlayer');
 let selectedFile=null,selectedUrl=null;
 const config=()=>{
  const server=(localStorage.getItem('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,'');
  const token=(localStorage.getItem('nexus_token')||'').trim();
  return {server,token};
 };
 const element=(tag,className,text)=>{
  const node=document.createElement(tag);
  if(className)node.className=className;
  if(text!==undefined)node.textContent=text;
  return node;
 };
 const stopOtherPlayers=audio=>{
  document.querySelectorAll('audio').forEach(other=>{if(other!==audio)other.pause();});
 };
 const makeCard=(track)=>{
  const card=element('article','music-track-card');
  const cover=element('img','music-track-cover');
  if(track.artwork_url)cover.src=track.artwork_url;
  cover.alt='Обложка композиции';cover.loading='lazy';
  const details=element('div','music-track-details');
  details.append(element('strong','music-track-title',track.title||'Без названия'),element('span','music-track-artist',track.artist||'SoundFreely'));
  if(track.album)details.append(element('small','music-track-album',track.album));
  details.append(element('span','music-free-badge','ПОЛНАЯ ВЕРСИЯ · БЕСПЛАТНО'));
  const player=element('div','music-free-player');
  const audio=element('audio','music-free-audio');audio.controls=true;audio.preload='none';audio.src=track.stream_url;
  audio.setAttribute('aria-label','Полная композиция: '+(track.title||''));
  audio.addEventListener('play',()=>stopOtherPlayers(audio));
  player.append(audio);
  const credit=element('small','local-music-credit',track.credit||'Music by SoundFreely — soundfreely.com');
  const actions=element('div','music-free-actions');
  if(track.track_url){const link=element('a','','О композиции ↗');link.href=track.track_url;link.target='_blank';link.rel='noopener noreferrer';actions.append(link);}
  const license=element('a','','Лицензия');license.href='https://soundfreely.com/license';license.target='_blank';license.rel='noopener noreferrer';actions.append(license);
  details.append(player,credit,actions);card.append(cover,details);return card;
 };
 const render=(items,target)=>{items.forEach(track=>target.append(makeCard(track)));};
 window.versalSearchFreeMusic=async function(query,container,server,token){
  container.replaceChildren(element('p','music-search-status','Ищу полные композиции в бесплатном каталоге…'));
  try{
   const response=await fetch(server+'/v1/music/free/search?q='+encodeURIComponent(query),{headers:{Authorization:'Bearer '+token,Accept:'application/json'},cache:'no-store'});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||'Не удалось выполнить поиск.');
   if(!Array.isArray(data.items)||!data.items.length){
    container.replaceChildren(element('p','music-search-status','Ничего не найдено. Попробуй жанр, настроение или другое название.'));
    return;
   }
   container.replaceChildren(element('p','music-search-intro','Нашёл полные композиции. Нажми ▶ в плеере — музыка играет прямо в VERSAL AI.'));
   render(data.items.slice(0,10),container);
  }catch(error){container.replaceChildren(element('p','music-search-status',error.message||'Ошибка поиска музыки.'));}
 };
 window.versalRenderLocalMusic=function(container){
  container.replaceChildren();
  if(!selectedFile||!selectedUrl){
   container.append(element('p','music-search-status','Сначала выбери MP3-файл в разделе «Мои MP3-файлы» в инструментах VERSAL.'));
   return;
  }
  const card=element('article','music-track-card');
  const cover=element('div','music-track-cover','♫');cover.style.display='grid';cover.style.placeItems='center';cover.style.color='#9edbff';cover.style.fontSize='30px';
  const details=element('div','music-track-details');
  details.append(element('strong','music-track-title',selectedFile.name),element('span','music-track-artist','Локальный файл · не загружается на сервер'));
  const audio=element('audio','music-free-audio');audio.controls=true;audio.preload='metadata';audio.src=selectedUrl;
  audio.addEventListener('play',()=>stopOtherPlayers(audio));
  details.append(audio);card.append(cover,details);container.append(card);
 };
 fileInput?.addEventListener('change',()=>{
  const file=fileInput.files?.[0]||null;
  if(selectedUrl){URL.revokeObjectURL(selectedUrl);selectedUrl=null;}
  selectedFile=file;localPlayer.replaceChildren();
  if(!file){localStatus.textContent='Файл не выбран.';return;}
  if(!file.type.startsWith('audio/')&&!/\.(mp3|m4a|aac|wav|ogg|flac)$/i.test(file.name)){
   selectedFile=null;localStatus.textContent='Этот файл не похож на аудио. Выбери MP3, M4A, WAV, OGG или FLAC.';return;
  }
  selectedUrl=URL.createObjectURL(file);
  localStatus.textContent='Выбран файл: '+file.name+'. Можно слушать здесь или написать в чате «Включи мою музыку».';
  window.versalRenderLocalMusic(localPlayer);
 });
 form.addEventListener('submit',async event=>{
  event.preventDefault();
  const q=queryInput.value.trim();
  if(q.length<2){status.textContent='Введи хотя бы два символа.';return;}
  const {server,token}=config();
  if(!server||!token){status.textContent='Сначала подключи сервер в настройках VERSAL AI.';return;}
  button.disabled=true;status.textContent='Ищу полные композиции…';results.replaceChildren();
  try{
   await window.versalSearchFreeMusic(q,results,server,token);
   status.textContent=results.querySelectorAll('.music-track-card').length?'Готово. Найдены полные композиции.':'По запросу нет доступных композиций.';
  }catch(error){status.textContent=error.message||'Ошибка поиска музыки.';}
  finally{button.disabled=false;}
 });
 window.addEventListener('beforeunload',()=>{if(selectedUrl)URL.revokeObjectURL(selectedUrl);});
})();