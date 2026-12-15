/* VERSAL AVATAR + APP UNIVERSE v8.0 */
(()=> {
 if(window.__versalUniverseV70)return;window.__versalUniverseV70=true;
 // Stylesheet is loaded statically in index.html so the female avatar fallback is ready before this module runs.
 const launcher=document.createElement('button');launcher.type='button';launcher.className='versal-universe-launcher';launcher.innerHTML='<span class="vu-spark" aria-hidden="true">✦</span><span>VERSAL UNIVERSE</span>';launcher.setAttribute('aria-haspopup','dialog');launcher.setAttribute('aria-expanded','false');
 const panel=document.createElement('section');panel.className='versal-universe';panel.hidden=true;panel.setAttribute('role','dialog');panel.setAttribute('aria-modal','true');panel.setAttribute('aria-label','VERSAL Avatar и App Universe');
 panel.innerHTML=`
 <div class="vu-shell">
  <header class="vu-top"><div><div class="vu-kicker">VERSAL AI · VERSION 8.0</div><h2>Твоя цифровая экосистема</h2></div><button class="vu-close" type="button" aria-label="Закрыть">×</button></header>
  <div class="vu-tabs" role="tablist" aria-label="Разделы"><button class="vu-tab" type="button" role="tab" aria-selected="true" data-vu-tab="avatar">Аватар</button><button class="vu-tab" type="button" role="tab" aria-selected="false" data-vu-tab="apps">Приложения</button></div>
  <section data-vu-page="avatar">
   <div class="vu-avatar-card"><div class="vu-avatar-stage vu-avatar-purple-female" style="height:310px;min-height:270px;position:relative;display:block;overflow:hidden;isolation:isolate;border-radius:20px;background:radial-gradient(ellipse at 50% 45%,#54227d 0%,#17102c 52%,transparent 78%)" aria-label="Женский цифровой аватар VERSAL: чёрные волосы и фиолетовые глаза"><svg class="vu-avatar-inline-fallback" viewBox="0 0 360 310" role="img" aria-label="Девушка с длинными чёрными волосами и светящимися фиолетовыми глазами" style="position:absolute;inset:0;width:100%;height:100%;z-index:4;display:block;pointer-events:none" xmlns="http://www.w3.org/2000/svg"><defs><radialGradient id="vuf-halo"><stop stop-color="#c084fc" stop-opacity=".48"/><stop offset="1" stop-color="#8b5cf6" stop-opacity="0"/></radialGradient><linearGradient id="vuf-skin" x1="0" x2="1"><stop stop-color="#9b665b"/><stop offset=".28" stop-color="#e6b49b"/><stop offset=".55" stop-color="#f4cbb2"/><stop offset=".82" stop-color="#d69a82"/><stop offset="1" stop-color="#805044"/></linearGradient><linearGradient id="vuf-hair" x1="0" x2="1"><stop stop-color="#05040b"/><stop offset=".42" stop-color="#30213e"/><stop offset=".7" stop-color="#0b0813"/><stop offset="1" stop-color="#05040a"/></linearGradient><linearGradient id="vuf-coat" x1="0" x2="1"><stop stop-color="#160d25"/><stop offset=".5" stop-color="#624080"/><stop offset="1" stop-color="#100a1d"/></linearGradient><radialGradient id="vuf-iris"><stop stop-color="#f2d5ff"/><stop offset=".35" stop-color="#c16bff"/><stop offset=".72" stop-color="#7834c5"/><stop offset="1" stop-color="#28103e"/></radialGradient></defs><ellipse cx="180" cy="142" rx="143" ry="139" fill="url(#vuf-halo)"/><path d="M66 310c8-57 43-82 91-91h46c50 9 84 34 92 91" fill="url(#vuf-coat)" stroke="#b77aff" stroke-opacity=".35" stroke-width="2"/><path d="M146 207h68l8 49h-84z" fill="url(#vuf-skin)"/><path d="M96 148c-12-73 21-124 84-124s96 47 84 127l-5 75c-5 30-28 48-79 48s-75-18-80-48z" fill="url(#vuf-hair)"/><path d="M117 103c-8 39-9 111-1 159-27-16-40-54-36-103 3-49 14-88 38-105zM243 102c8 39 9 111 1 159 27-16 40-54 36-103-3-49-14-88-38-105z" fill="url(#vuf-hair)"/><ellipse cx="180" cy="133" rx="68" ry="91" fill="url(#vuf-skin)"/><path d="M111 111c2-68 33-98 72-98 43 0 69 36 67 91-20-10-32-29-39-48-20 25-53 40-100 42z" fill="url(#vuf-hair)"/><path d="M114 100c14-28 32-41 53-51-7 22-22 37-43 50M246 100c-14-28-32-41-53-51 7 22 22 37 43 50" fill="none" stroke="#674a7d" stroke-opacity=".65" stroke-width="5" stroke-linecap="round"/><path d="M133 124q19-13 37 0M190 124q18-13 37 0" fill="none" stroke="#442b31" stroke-width="5" stroke-linecap="round"/><path d="M132 139q18-13 36 0-18 17-36 0M192 139q18-13 36 0-18 17-36 0" fill="#fff1f6"/><ellipse cx="150" cy="139" rx="7" ry="9" fill="url(#vuf-iris)"/><ellipse cx="210" cy="139" rx="7" ry="9" fill="url(#vuf-iris)"/><circle cx="150" cy="139" r="3.5" fill="#160d25"/><circle cx="210" cy="139" r="3.5" fill="#160d25"/><circle cx="147" cy="135" r="2.2" fill="#fff"/><circle cx="207" cy="135" r="2.2" fill="#fff"/><path d="M180 142l-7 29q7 6 14 0" fill="none" stroke="#a66f67" stroke-width="3" stroke-linecap="round"/><path d="M162 190q18 12 36 0" fill="none" stroke="#994b68" stroke-width="4" stroke-linecap="round"/><path d="M157 191q23 7 46 0" fill="none" stroke="#f4c5bb" stroke-width="2" stroke-linecap="round"/><path d="M114 105c-2-49 24-83 66-88 42-5 68 27 68 77-18-4-35-22-43-42-25 29-52 45-91 53z" fill="url(#vuf-hair)"/><path d="M118 103c-7 50-7 112 4 157M242 103c7 50 7 112-4 157" fill="none" stroke="#76508d" stroke-opacity=".45" stroke-width="4"/><path d="M150 255q30 16 60 0" fill="none" stroke="#c28aff" stroke-opacity=".45" stroke-width="2"/></svg></div><h3>VERSAL · PURPLE INTELLIGENCE</h3><p class="vu-avatar-note">Реалистичный человекоподобный 3D-аватар · натуральная кожа, волосы и мимика.</p><div class="vu-actions"><button class="vu-action" type="button" data-vu-listen>🎙 Начать голосовой разговор</button><button class="vu-action secondary" type="button" data-vu-stop>Остановить</button></div><p class="vu-status" role="status" aria-live="polite">Готов к разговору</p></div>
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
  <p class="vu-footnote">Первая интеграция: карточки запускают уже существующие функции VERSAL. Search, Developer, Research и Games работают через основной чат; Studio, Memory, Control и Voice открывают подключённые модули. 3D-персонаж построен процедурно и работает в браузере через WebGL. Фотореалистичная модель с захватом мимики и полноценный realtime-голос требуют отдельных моделей и сервисов.</p>
 </div>`;
 document.body.append(launcher,panel);
 const status=panel.querySelector('.vu-status'),orb=panel.querySelector('.vu-avatar-stage'),listen=panel.querySelector('[data-vu-listen]');
 const setStatus=t=>status.textContent=t;
 const open=()=>{panel.hidden=false;launcher.setAttribute('aria-expanded','true');};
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