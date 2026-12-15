/* VERSAL AVATAR + APP UNIVERSE v8.0 */
(()=> {
 if(window.__versalUniverseV70)return;window.__versalUniverseV70=true;
 // Stylesheet is loaded statically in index.html so the female avatar fallback is ready before this module runs.
 const launcher=document.createElement('button');launcher.type='button';launcher.className='versal-universe-launcher';launcher.innerHTML='<span class="vu-spark" aria-hidden="true">✦</span><span>VERSAL UNIVERSE</span>';launcher.setAttribute('aria-haspopup','dialog');launcher.setAttribute('aria-expanded','false');
 const panel=document.createElement('section');panel.className='versal-universe';panel.hidden=true;panel.setAttribute('role','dialog');panel.setAttribute('aria-modal','true');panel.setAttribute('aria-label','VERSAL Avatar и App Universe');
 panel.innerHTML=`
 <div class="vu-shell">
  <header class="vu-top"><div><div class="vu-kicker">VERSAL AI · VERSION 9.1</div><h2>Твоя цифровая экосистема</h2></div><button class="vu-close" type="button" aria-label="Закрыть">×</button></header>
  <div class="vu-tabs" role="tablist" aria-label="Разделы"><button class="vu-tab" type="button" role="tab" aria-selected="true" data-vu-tab="avatar">Аватар</button><button class="vu-tab" type="button" role="tab" aria-selected="false" data-vu-tab="apps">Приложения</button></div>
  <section data-vu-page="avatar">
   <div class="vu-avatar-card"><div class="vu-avatar-stage vu-avatar-purple-female" style="height:430px;min-height:380px;position:relative;display:block;overflow:hidden;isolation:isolate;background:transparent" aria-label="Женский цифровой аватар VERSAL: чёрные волосы и фиолетовые глаза"></div><div class="vu-actions"><button class="vu-action" type="button" data-vu-listen>🎙 Начать голосовой разговор</button><button class="vu-action secondary" type="button" data-vu-stop>Остановить</button></div><p class="vu-status" role="status" aria-live="polite">Готов к разговору</p></div>
  </section>
  <section data-vu-page="apps" hidden><h3 class="vu-app-heading">Приложения VERSAL</h3><div class="vu-app-grid">
   <button class="vu-app" data-vu-app="browser"><span class="vu-app-icon">⌕</span><b>VERSAL Search</b><small>Веб-поиск через основной чат</small><span class="vu-app-state">Подключено</span></button>
   <button class="vu-app" data-vu-app="studio"><span class="vu-app-icon">✧</span><b>VERSAL Studio</b><small>Открывает генераторы в Инструментах</small><span class="vu-app-state">Подключено</span></button>
   <button class="vu-app" data-vu-app="developer"><span class="vu-app-icon">⌘</span><b>VERSAL Developer</b><small>Помощь с кодом в основном чате</small><span class="vu-app-state">Через чат</span></button>
   <button class="vu-app" data-vu-app="research"><span class="vu-app-icon">◎</span><b>VERSAL Research</b><small>Исследования и анализ в чате</small><span class="vu-app-state">Через чат</span></button>
   <button class="vu-app" data-vu-app="memory"><span class="vu-app-icon">▤</span><b>VERSAL Memory</b><small>Открывает существующую панель памяти</small><span class="vu-app-state">Подключено</span></button>
   <button class="vu-app" data-vu-app="control"><span class="vu-app-icon">◈</span><b>VERSAL Control</b><small>Панель управления серверами</small><span class="vu-app-state">Подключено</span></button>
   <button class="vu-app" data-vu-app="voice"><span class="vu-app-icon">♫</span><b>VERSAL Voice</b><small>Распознавание речи и озвучивание ответов</small><span class="vu-app-state">Подключено</span></button>
   <button class="vu-app" data-vu-app="games"><span class="vu-app-icon">▣</span><b>VERSAL Games</b><small>Разработка игровых проектов в чате</small><span class="vu-app-state">Через чат</span></button>
  </div></section>
  <p class="vu-footnote">VERSAL UNIVERS использует реалистичную 3D-модель человеческого персонажа на базе HumanForge / MakeHuman с текстурами высокого разрешения. Моргание, движение головы и базовая мимика синхронизируются с состояниями голосового режима. Полноценное отслеживание лица и синхронизация губ по фонемам пока не подключены.</p>
 </div>`;
 document.body.append(launcher,panel);
 const status=panel.querySelector('.vu-status'),orb=panel.querySelector('.vu-avatar-stage'),listen=panel.querySelector('[data-vu-listen]');
 const setStatus=t=>status.textContent=t;
 const open=()=>{panel.hidden=false;launcher.setAttribute('aria-expanded','true');window.dispatchEvent(new Event('versal-universe-open'));};
 const close=()=>{panel.hidden=true;launcher.setAttribute('aria-expanded','false');launcher.focus();};
 launcher.addEventListener('click',open);panel.querySelector('.vu-close').addEventListener('click',close);
 panel.addEventListener('click',e=>{if(e.target===panel)close()});
 panel.querySelectorAll('[data-vu-tab]').forEach(tab=>tab.addEventListener('click',()=>{
  const page=tab.dataset.vuTab;panel.querySelectorAll('[data-vu-tab]').forEach(x=>x.setAttribute('aria-selected',String(x===tab)));
  panel.querySelectorAll('[data-vu-page]').forEach(x=>x.hidden=x.dataset.vuPage!==page);
 }));
 const voiceButton=document.getElementById('voiceMic'),voiceStatus=document.getElementById('voiceStatus');
 const syncVoiceState=()=>{
  const micActive=!!voiceButton?.classList.contains('listening');
  const message=voiceStatus?.textContent||'';
  const speaking=message.includes('VERSAL отвечает голосом');
  const thinking=!micActive&&!speaking&&/запускается|обрабатываю|Распознаю|отправляю запрос|Готовлю голосовой ответ/i.test(message);
  const failed=/ошибка|не удалось|не поддерживается|не предоставил/i.test(message);
  const active=micActive||speaking||thinking;
  orb.classList.toggle('is-listening',micActive);
  orb.classList.toggle('is-speaking',speaking);
  orb.classList.toggle('is-thinking',thinking);
  orb.classList.toggle('is-concerned',failed);
  orb.classList.toggle('is-ready',!active&&!failed);
  listen.disabled=active;
  if(speaking)setStatus('VERSAL говорит. Можно слушать ответ.');
  else if(micActive)setStatus('Слушаю тебя. Говори — VERSAL обработает запрос.');
  else if(active)setStatus(message||'Обрабатываю голосовой запрос…');
  else if(/остановлен|ошибка|не удалось|не поддерживается|не предоставил/i.test(message))setStatus(message);
  else setStatus('Готов к разговору');
 };
 const voiceObserver=new MutationObserver(syncVoiceState);
 if(voiceButton)voiceObserver.observe(voiceButton,{attributes:true,attributeFilter:['class']});
 if(voiceStatus)voiceObserver.observe(voiceStatus,{childList:true,subtree:true,characterData:true});
 const stopVoice=()=>{
  if(voiceButton?.classList.contains('listening')){
   window.__versalVoiceUserApproved=true;
   voiceButton.click();
  }
  orb.classList.remove('is-listening','is-speaking');listen.disabled=false;setStatus('Голосовой режим остановлен.');
 };
 panel.querySelector('[data-vu-stop]').addEventListener('click',stopVoice);
 listen.addEventListener('click',()=>{
  if(!voiceButton){setStatus('Голосовой модуль ещё не загружен. Обнови страницу.');return;}
  if(!window.confirm('Разрешаешь VERSAL включить микрофон и начать голосовой разговор?'))return;
  setStatus('Голосовой режим запускается. Разреши доступ к микрофону, если Safari спросит.');
  window.__versalVoiceUserApproved=true;
  voiceButton.click();
  syncVoiceState();
 });
 const openTools=()=>{const p=document.getElementById('toolsPanel');if(p)p.hidden=false;};
 const ask=(prompt)=>{const input=document.getElementById('message');if(input){input.value=prompt;input.dispatchEvent(new Event('input',{bubbles:true}));document.getElementById('send')?.click();}close();};
 panel.querySelectorAll('[data-vu-app]').forEach(button=>button.addEventListener('click',()=>{
  const app=button.dataset.vuApp;
  if(app==='browser'){const search=document.getElementById('webSearchEnabled');if(search&&!search.checked){search.checked=true;search.dispatchEvent(new Event('change',{bubbles:true}));}ask('Найди в интернете актуальную информацию по моей задаче и приведи источники: ');return;}
  if(app==='studio'){openTools();close();document.querySelector('[data-nav="tools"]')?.classList.add('nav-active');document.querySelector('.tools-sheet')?.scrollTo({top:0,behavior:'smooth'});return;}
  if(app==='memory'){openTools();close();document.getElementById('memoryInput')?.scrollIntoView({behavior:'smooth',block:'center'});return;}
  if(app==='control'){close();document.querySelector('[data-nav="servers"]')?.click();return;}
  if(app==='voice'){close();const mic=document.getElementById('voiceMic');if(mic&&window.confirm('Разрешаешь VERSAL включить микрофон и начать голосовой разговор?')){window.__versalVoiceUserApproved=true;mic.click();}return;}
  const prompts={developer:'Помоги разработать программный проект: ',research:'Проведи исследование по теме: ',games:'Помоги разработать игру: '};
  ask(prompts[app]||'Помоги с задачей: ');
 }));
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)close();});
})();