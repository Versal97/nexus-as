(()=> {
  'use strict';
  const state={instance:null,configurePromise:null,activeTrackId:null};
  const el=(tag,className,text)=>{const node=document.createElement(tag);if(className)node.className=className;if(text!==undefined)node.textContent=text;return node;};
  async function getDeveloperToken(server,token){
    const response=await fetch(server+'/v1/music/apple/developer-token',{headers:{Authorization:'Bearer '+token,Accept:'application/json'},cache:'no-store'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||'Не удалось подготовить Apple MusicKit.');
    if(!data.developer_token)throw new Error('Сервер не вернул ключ Apple MusicKit.');
    return data;
  }
  function loadMusicKit(){
    if(window.MusicKit)return Promise.resolve();
    return new Promise((resolve,reject)=>{
      const existing=document.querySelector('script[data-versal-musickit]');
      const timer=setTimeout(()=>reject(new Error('Apple MusicKit не загрузился. Проверь интернет-соединение.')),15000);
      document.addEventListener('musickitloaded',()=>{clearTimeout(timer);resolve();},{once:true});
      if(!existing){
        const script=document.createElement('script');
        script.src='https://js-cdn.music.apple.com/musickit/v1/musickit.js';
        script.async=true;script.dataset.versalMusickit='true';
        script.onerror=()=>{clearTimeout(timer);reject(new Error('Не удалось загрузить библиотеку Apple MusicKit.'));};
        document.head.append(script);
      }
    });
  }
  async function getInstance(server,token){
    if(state.instance)return state.instance;
    if(!state.configurePromise){
      state.configurePromise=(async()=>{
        const config=await getDeveloperToken(server,token);
        await loadMusicKit();
        await window.MusicKit.configure({developerToken:config.developer_token,app:config.app||{name:'VERSAL AI',build:'6'}});
        state.instance=window.MusicKit.getInstance();
        return state.instance;
      })().catch(error=>{state.configurePromise=null;throw error;});
    }
    return state.configurePromise;
  }
  function songResults(payload){
    const root=payload?.data||payload;
    const songs=root?.results?.songs?.data||root?.results?.songs||[];
    return Array.isArray(songs)?songs:[];
  }
  function artworkUrl(song){
    return (song?.attributes?.artwork?.url||'').replace('{w}','300').replace('{h}','300');
  }
  function renderResults(container,songs,server,token){
    container.replaceChildren();
    if(!songs.length){container.append(el('p','apple-music-note','В Apple Music ничего не найдено. Попробуй другое название или исполнителя.'));return;}
    container.append(el('p','apple-music-note','Нашёл композиции в каталоге Apple Music. Нажми «Воспроизвести полностью» — Apple попросит войти и подтвердить доступ. Для полной версии нужна активная подписка Apple Music.'));
    songs.slice(0,5).forEach(song=>{
      const attrs=song.attributes||{};
      const card=el('article','apple-music-track');
      const cover=el('img');cover.alt='Обложка альбома';cover.loading='lazy';cover.src=artworkUrl(song);
      const info=el('div','apple-music-track-info');
      info.append(el('strong','apple-music-track-title',attrs.name||'Без названия'),el('span','apple-music-track-artist',(attrs.artistName||'Исполнитель неизвестен')+(attrs.albumName?' · '+attrs.albumName:'')));
      const play=el('button','apple-music-play','▶ Воспроизвести полностью');play.type='button';
      play.addEventListener('click',async()=>{
        play.disabled=true;play.textContent='Подключаю Apple Music…';
        try{
          const music=await getInstance(server,token);
          if(state.activeTrackId===song.id){await music.pause();state.activeTrackId=null;play.textContent='▶ Воспроизвести полностью';return;}
          await music.authorize();
          await music.setQueue({song:song.id});
          await music.play();
          state.activeTrackId=song.id;
          play.textContent='Ⅱ Пауза';
        }catch(error){
          play.textContent='Повторить воспроизведение';
          card.append(el('p','apple-music-note',(error?.message||'Не удалось запустить Apple Music.')+' Для полной песни нужна активная подписка Apple Music.'));
        }finally{play.disabled=false;}
      });
      card.append(cover,info,play);container.append(card);
    });
  }
  window.versalSearchAppleMusic=async function(query,container,server,token){
    container.textContent='Подключаю каталог Apple Music…';
    try{
      const music=await getInstance(server,token);
      const payload=await music.api.search(query,{types:'songs',limit:5});
      renderResults(container,songResults(payload),server,token);
    }catch(error){
      container.replaceChildren(el('p','apple-music-note',error?.message||'Не удалось выполнить поиск Apple Music.'));
      container.append(el('p','apple-music-note','Владельцу проекта нужно настроить Apple MusicKit в панели Render. Секретный ключ Apple нельзя отправлять в чат или добавлять в GitHub.'));
    }
  };
})();
