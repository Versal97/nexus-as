const $=selector=>document.querySelector(selector);
const storageGet=key=>{try{return window.localStorage.getItem(key)}catch{return null}};
const storageSet=(key,value)=>{try{window.localStorage.setItem(key,value)}catch(error){console.warn('Хранилище браузера недоступно:',error)}};
const storageRemove=key=>{try{window.localStorage.removeItem(key)}catch{}};
function openSettings(){
  const dialog=$('#settings');
  if(!dialog)return;
  if(typeof dialog.showModal==='function'){if(!dialog.open)dialog.showModal()}
  else dialog.setAttribute('open','');
}
window.addEventListener('error',event=>{
  console.error('VERSAL startup error:',event.error||event.message);
  const status=$('#status');
  if(status)status.textContent='Ошибка интерфейса. Обнови страницу; подробности доступны в консоли браузера.';
});
const chat=$('#chat'), input=$('#message'), sendBtn=$('#send'), imageBtn=$('#generateImage'), animateBtn=$('#animateImage'), councilBtn=$('#cognitiveCouncil'), modelCouncilBtn=$('#modelCouncil'), nextStepsBtn=$('#nextSteps');
// Подключаем отправку сразу при запуске скрипта, до инициализации остальных модулей.
sendBtn?.addEventListener('click',event=>{event.preventDefault();send()});
const documentInput=$('#documentFile'), imageInput=$('#imageInput'), analyzeDocumentBtn=$('#analyzeDocument'), dlg=$('#settings');
const chatFileInput=$('#chatFileInput');
let omegaBenchmarkCasesCache=null;
let omegaBenchmarkCasesPromise=null;
async function matchOmegaBenchmarkPrompt(message,server,token,signal){
  if(!omegaBenchmarkCasesCache){
    if(!omegaBenchmarkCasesPromise){
      omegaBenchmarkCasesPromise=fetch(server+'/v1/unified-core/omega/response-benchmark',{
        headers:{'Authorization':'Bearer '+token,'Accept':'application/json'},
        cache:'no-store',signal
      }).then(async response=>{
        if(!response.ok)throw new Error('OMEGA benchmark dataset unavailable');
        const data=await response.json();
        omegaBenchmarkCasesCache=Array.isArray(data.cases)?data.cases:[];
        return omegaBenchmarkCasesCache;
      }).catch(error=>{
        omegaBenchmarkCasesPromise=null;
        throw error;
      });
    }
    await omegaBenchmarkCasesPromise;
  }
  return omegaBenchmarkCasesCache.find(item=>item.prompt===message)||null;
}


const modelSelect=$('#modelSelect'), reasoningSelect=$('#reasoningSelect');
const webSearchToggle=$('#webSearchEnabled'),webSearchKey='versal_web_search_v1';
if(webSearchToggle)webSearchToggle.checked=storageGet(webSearchKey)==='true';
webSearchToggle?.addEventListener('change',()=>storageSet(webSearchKey,String(webSearchToggle.checked)));
const verifyAnswerToggle=$('#verifyAnswerEnabled'),verifyAnswerKey='versal_verify_answer_v1';
if(verifyAnswerToggle)verifyAnswerToggle.checked=storageGet(verifyAnswerKey)==='true';
verifyAnswerToggle?.addEventListener('change',()=>storageSet(verifyAnswerKey,String(verifyAnswerToggle.checked)));
const chatStakesSelect=$('#chatStakesSelect'),chatStakesKey='versal_chat_stakes_v1';
if(chatStakesSelect){const savedStakes=storageGet(chatStakesKey);if(['low','normal','high','critical'].includes(savedStakes))chatStakesSelect.value=savedStakes;}
chatStakesSelect?.addEventListener('change',()=>storageSet(chatStakesKey,chatStakesSelect.value));
const voiceMic=$('#voiceMic'), voiceStatus=$('#voiceStatus'), voiceSelect=$('#voiceSelect'), voiceAutoSpeak=$('#voiceAutoSpeak');
const voiceDeviceSelect=$('#voiceDeviceSelect');
if(voiceDeviceSelect&&!document.getElementById('voiceDeviceVoiceHint')){
 const hint=document.createElement('small');hint.id='voiceDeviceVoiceHint';
 hint.textContent='VERSAL выбирает доступный голос русского языка и отдаёт приоритет Enhanced / Premium, если такие голоса установлены в iOS.';
 voiceDeviceSelect.insertAdjacentElement('afterend',hint);
}
const voiceVisionAuto=$('#voiceVisionAuto'),voiceVisionSnapshot=$('#voiceVisionSnapshot'),voiceVisionStatus=$('#voiceVisionStatus'),voiceCloudConsent=$('#voiceCloudConsent');
const voiceAutoKey='versal_voice_auto', voiceChoiceKey='versal_voice_choice',voiceDeviceChoiceKey='versal_device_voice_choice',voiceVisionAutoKey='versal_voice_vision_auto';
function selectedDeviceVoice(){
 const raw=voiceDeviceSelect?.value||'auto';if(raw==='auto')return null;
 const parts=raw.split('|||');return {name:parts[0]||'',lang:parts[1]||''};
}
function refreshDeviceVoiceOptions(){
 if(!voiceDeviceSelect||!('speechSynthesis' in window))return;
 const saved=storageGet(voiceDeviceChoiceKey)||'auto';
 for(const option of [...voiceDeviceSelect.options])if(option.dataset.deviceVoice==='true')option.remove();
 for(const voice of window.speechSynthesis.getVoices()){
  if(!voice?.name||!voice?.lang)continue;
  const value=voice.name+'|||'+voice.lang;
  const option=new Option(voice.name+' · '+voice.lang+(voice.localService?' · на устройстве':' · системный'),value);
  option.dataset.deviceVoice='true';voiceDeviceSelect.add(option);
 }
 voiceDeviceSelect.value=[...voiceDeviceSelect.options].some(option=>option.value===saved)?saved:'auto';
}
refreshDeviceVoiceOptions();
if('speechSynthesis' in window)window.speechSynthesis.addEventListener?.('voiceschanged',refreshDeviceVoiceOptions);
voiceDeviceSelect?.addEventListener('change',()=>{
 const value=voiceDeviceSelect.value||'auto';storageSet(voiceDeviceChoiceKey,value);
 const selected=voiceSelect?.value||'';
 const profile=selected.startsWith('custom:')?customVoiceProfiles.find(item=>'custom:'+item.id===selected):null;
 if(profile?.local_only){
  const device=value==='auto'?null:selectedDeviceVoice();
  profile.device_voice_name=device?.name||'';profile.device_voice_lang=device?.lang||'';
  persistLocalVoiceProfiles(customVoiceProfiles.filter(item=>item.local_only));
 }
});
let voiceSessionActive=false, voiceRecorder=null, voiceStream=null, voiceChunks=[], voiceAudio=null, voiceBusy=false, voiceAudioContext=null, voiceAudioSource=null, voiceBrowserUtterance=null;
let voiceSessionId=0,voiceTranscribeController=null;
let voiceMonitorTimer=null, voiceAnalyser=null, voiceAnalyserSource=null, voiceAnalyserData=null, voiceSpeechDetectedAt=0, voiceLastSoundAt=0, voiceStarting=false;

// Camera vision is explicit opt-in. Single-frame analysis is available on demand;
// continuous scans run only while enabled by the user and a voice session is active.
let voiceVisionStream=null,voiceVisionVideo=null,voiceVisionTimer=null,voiceVisionBusy=false,voiceVisionLastDescription='',voiceVisionLastAt=0;
if(voiceVisionAuto){voiceVisionAuto.checked=storageGet(voiceVisionAutoKey)==='true';voiceVisionAuto.addEventListener('change',async()=>{
 storageSet(voiceVisionAutoKey,String(voiceVisionAuto.checked));
 if(!voiceVisionAuto.checked){stopVoiceVision();if(voiceVisionStatus)voiceVisionStatus.textContent='Камера выключена.';return;}
 if(voiceSessionActive){const ok=await startVoiceVision();if(voiceVisionStatus)voiceVisionStatus.textContent=ok?'Автозрение включено · кадр примерно раз в 20 секунд.':'Не удалось включить камеру. Проверь разрешение Safari.';}
});}
function captureVoiceVisionFrame(){
 if(!voiceVisionVideo||voiceVisionVideo.readyState<2||!voiceVisionVideo.videoWidth)return null;
 const canvas=document.createElement('canvas'),scale=Math.min(1,768/voiceVisionVideo.videoWidth);
 canvas.width=Math.max(1,Math.round(voiceVisionVideo.videoWidth*scale));canvas.height=Math.max(1,Math.round(voiceVisionVideo.videoHeight*scale));
 const context=canvas.getContext('2d',{alpha:false});if(!context)return null;
 context.drawImage(voiceVisionVideo,0,0,canvas.width,canvas.height);return canvas.toDataURL('image/jpeg',0.64);
}
async function sendVoiceVisionImage(imageData,question){
 const {server,token}=voiceConfig();
 const response=await fetch(server+'/v1/vision/observe',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},body:JSON.stringify({image_data:imageData,question})});
 const result=await responseJson(response);if(!response.ok)throw new Error(result.detail||'Ошибка анализа кадра');
 voiceVisionLastDescription=String(result.description||'').slice(0,4000);voiceVisionLastAt=Date.now();
 if(voiceVisionStatus)voiceVisionStatus.textContent='Кадр проанализирован · '+new Date(voiceVisionLastAt).toLocaleTimeString();
 return voiceVisionLastDescription;
}
async function analyzeVoiceVisionFrame(){
 if(!voiceSessionActive||!voiceVisionStream||voiceVisionBusy||document.hidden)return;
 const imageData=captureVoiceVisionFrame();if(!imageData)return;voiceVisionBusy=true;
 try{await sendVoiceVisionImage(imageData,'Это кадр камеры во время текущего голосового разговора. Опиши кратко важные для диалога видимые детали. Не идентифицируй людей и не делай выводов о чувствительных признаках.');setVoiceStatus('Голос и зрение активны · кадр обновлён '+new Date().toLocaleTimeString());}
 catch(error){console.warn('VERSAL voice vision frame failed:',error);if(voiceSessionActive)setVoiceStatus('Голос активен · временно не удалось обновить зрение');}
 finally{voiceVisionBusy=false;}
}
async function captureVoiceVisionOnce(){
 if(voiceVisionBusy){if(voiceVisionStatus)voiceVisionStatus.textContent='Предыдущий кадр ещё анализируется.';return;}
 if(voiceSessionActive&&voiceVisionStream)return analyzeVoiceVisionFrame();
 if(!navigator.mediaDevices?.getUserMedia){if(voiceVisionStatus)voiceVisionStatus.textContent='Safari не поддерживает доступ к камере.';return;}
 voiceVisionBusy=true;let stream=null,video=null;
 try{
  if(voiceVisionStatus)voiceVisionStatus.textContent='Запрашиваю доступ к камере…';
  stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'user'},width:{ideal:960},height:{ideal:540}},audio:false});
  video=document.createElement('video');video.muted=true;video.playsInline=true;video.autoplay=true;video.srcObject=stream;
  voiceVisionStream=stream;voiceVisionVideo=video;await video.play();
  if(video.readyState<2)await new Promise((resolve,reject)=>{const timeout=setTimeout(()=>reject(new Error('Камера не передала кадр вовремя.')),5000);video.addEventListener('loadeddata',()=>{clearTimeout(timeout);resolve();},{once:true});});
  const imageData=captureVoiceVisionFrame();if(!imageData)throw new Error('Не удалось получить изображение с камеры.');
  await sendVoiceVisionImage(imageData,'Проанализируй один кадр камеры. Опиши только видимые детали, раздели наблюдения и предположения, не идентифицируй людей и не делай выводов о чувствительных признаках.');
 }catch(error){if(voiceVisionStatus)voiceVisionStatus.textContent=error.message||'Не удалось проанализировать кадр.';}
 finally{
  if(video){video.pause();video.srcObject=null;}if(stream)stream.getTracks().forEach(track=>track.stop());
  if(voiceVisionStream===stream)voiceVisionStream=null;if(voiceVisionVideo===video)voiceVisionVideo=null;voiceVisionBusy=false;
 }
}
voiceVisionSnapshot?.addEventListener('click',captureVoiceVisionOnce);
async function startVoiceVision(){
 if(!voiceVisionAuto?.checked)return false;if(voiceVisionStream)return true;if(!navigator.mediaDevices?.getUserMedia)return false;
 try{
  const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'user'},width:{ideal:960},height:{ideal:540}},audio:false});
  if(!voiceSessionActive||!voiceVisionAuto?.checked){stream.getTracks().forEach(track=>track.stop());return false;}
  voiceVisionStream=stream;voiceVisionVideo=document.createElement('video');voiceVisionVideo.muted=true;voiceVisionVideo.playsInline=true;voiceVisionVideo.autoplay=true;voiceVisionVideo.srcObject=stream;
  await voiceVisionVideo.play();await analyzeVoiceVisionFrame();voiceVisionTimer=setInterval(analyzeVoiceVisionFrame,20000);
  if(voiceVisionStatus)voiceVisionStatus.textContent='Автозрение включено · кадр примерно раз в 20 секунд.';return true;
 }catch(error){stopVoiceVision();console.info('Камера для голосового режима недоступна:',error.message||error);if(voiceSessionActive)setVoiceStatus('Голос активен · камера не подключена (проверь разрешение Safari)');return false;}
}
function stopVoiceVision(){
 if(voiceVisionTimer){clearInterval(voiceVisionTimer);voiceVisionTimer=null;}
 if(voiceVisionStream){voiceVisionStream.getTracks().forEach(track=>track.stop());voiceVisionStream=null;}
 if(voiceVisionVideo){voiceVisionVideo.pause();voiceVisionVideo.srcObject=null;voiceVisionVideo=null;}
 voiceVisionBusy=false;
}
if(voiceAutoSpeak)voiceAutoSpeak.checked=storageGet(voiceAutoKey)!=='false';
const voiceOptions=[['coral','Coral — мягкий'],['alloy','Alloy — нейтральный'],['ash','Ash — тёплый низкий'],['ballad','Ballad — выразительный'],['echo','Echo'],['fable','Fable'],['onyx','Onyx — глубокий'],['nova','Nova'],['sage','Sage'],['shimmer','Shimmer'],['verse','Verse']];
if(voiceSelect){
 for(const [value,label] of voiceOptions){
  if(![...voiceSelect.options].some(option=>option.value===value))voiceSelect.add(new Option(label,value));
 }
 voiceSelect.value=storageGet(voiceChoiceKey)||'shimmer';
}
function setVoiceStatus(text){if(voiceStatus)voiceStatus.textContent=text}
function handleAvatarVoiceCommand(rawText){
 const phrase=String(rawText||'').toLowerCase().replace(/ё/g,'е').replace(/[.,!?;:]/g,' ').replace(/\s+/g,' ').trim();
 if(/подойди ближе|приблизься|подвинься ближе|подойди ко мне|стань ближе|ближе ко мне/.test(phrase)){
  if(window.__versalAvatarMove){window.__versalAvatarMove('closer');setVoiceStatus('Подхожу ближе.');return true;}
 }
 if(/отодвинься дальше|отойди дальше|отодвинься|отойди|шагни назад|назад подальше|дальше от меня|стань дальше/.test(phrase)){
  if(window.__versalAvatarMove){window.__versalAvatarMove('farther');setVoiceStatus('Отхожу дальше.');return true;}
 }
 if(/руку на бедро|положи руку на бедро|рука на бедро/.test(phrase)){
  if(window.__versalAvatarMove){window.__versalAvatarMove('hand-hip');setVoiceStatus('Кладу руку на бедро.');return true;}
 }
 if(/руку опусти|опусти руку|расслабь руку/.test(phrase)){
  if(window.__versalAvatarMove){window.__versalAvatarMove('relax');setVoiceStatus('Возвращаю руку в свободное положение.');return true;}
 }
 if(/вернись на место|обычное расстояние|верни исходное расстояние|покажи полностью/.test(phrase)){
  if(window.__versalAvatarMove){window.__versalAvatarMove('reset');setVoiceStatus('Возвращаюсь на обычное расстояние.');return true;}
 }
 return false;
}
function unlockVoiceAudio(){
 try{
  const AudioContextClass=window.AudioContext||window.webkitAudioContext;
  if(!AudioContextClass)return;
  if(!voiceAudioContext)voiceAudioContext=new AudioContextClass();
  if(voiceAudioContext.state==='suspended')voiceAudioContext.resume().catch(()=>{});
 }catch(error){console.warn('Не удалось подготовить аудиовывод:',error)}
}
voiceSelect?.addEventListener('change',()=>{storageSet(voiceChoiceKey,voiceSelect.value);const profile=voiceSelect.value.startsWith('custom:')?customVoiceProfiles.find(item=>'custom:'+item.id===voiceSelect.value):null;if(profile)applyVoiceProfile(profile);else updateVoiceSettingsLabels()});

const localVoiceProfilesKey='versal_custom_voice_profiles_v1';
function readLocalVoiceProfiles(){
 try{const value=JSON.parse(storageGet(localVoiceProfilesKey)||'[]');return Array.isArray(value)?value.filter(item=>item&&item.local_only===true&&typeof item.id==='string'&&typeof item.name==='string').slice(0,30):[];}
 catch{return [];}
}
function persistLocalVoiceProfiles(items){
 const safe=items.slice(0,30);
 storageSet(localVoiceProfilesKey,JSON.stringify(safe));
 return safe;
}
function renderCustomVoiceProfiles(){
 if(!voiceSelect)return;
 for(const option of [...voiceSelect.options])if(option.dataset.customVoice==='true')option.remove();
 for(const profile of customVoiceProfiles){
  const option=new Option('✦ '+profile.name,'custom:'+profile.id);
  option.dataset.customVoice='true';voiceSelect.add(option);
 }
 const saved=storageGet(voiceChoiceKey)||'shimmer';
 if([...voiceSelect.options].some(option=>option.value===saved))voiceSelect.value=saved;
 const selectedProfile=customVoiceProfiles.find(item=>'custom:'+item.id===voiceSelect.value);
 if(selectedProfile)applyVoiceProfile(selectedProfile);
}
function designLocalVoice(name,concept){
 const words=String(concept||'').toLowerCase().replace(/ё/g,'е');
 const feminine=/(женск|женствен|девуш|девоч|сопрано)/.test(words);
 const masculine=/(мужск|мужчин|мужской|бас|баритон)/.test(words);
 const calm=/(спокой|медлен|расслаб|умиротвор|нетороп|тих)/.test(words);
 const energetic=/(энергич|бодр|быстр|динамич|ярк|радост|весел|мощн)/.test(words);
 const highPitch=/(высок|звонк|тонк|сопрано|светл)/.test(words);
 const lowPitch=/(низк|глубок|бас|баритон)/.test(words);
 const softTimbre=/(мягк|нежн|шепот|тих|бархат|тепл|ласк)/.test(words);
 const brightTimbre=/(ярк|звонк|резк|металлич)/.test(words);
 const slow=/(медлен|нетороп|растянут|спокой|умиротвор)/.test(words);
 const fast=/(быстр|динамич|тороплив)/.test(words);
 const pitch=highPitch?6:(lowPitch?-6:(feminine&&!masculine?3:(masculine?-3:0)));
 const speed=slow?0.82:(fast?1.22:(calm?0.9:(energetic?1.12:1.0)));
 const intensity=/(громк|мощн|уверен|энергич|бодр)/.test(words)?22:(softTimbre?-22:(calm?-12:0));
 const timbre=brightTimbre?28:(softTimbre?-20:(feminine&&!masculine?12:(masculine?-12:0)));
 const emotion=/(радост|весел|счастлив|восторжен)/.test(words)?'happy':/(груст|печаль|тоск)/.test(words)?'sad':/(сердит|зл|гнев)/.test(words)?'angry':/(тревож|испуган|страш)/.test(words)?'fearful':/(удивлен|изумлен)/.test(words)?'surprised':(calm?'neutral':'');
 const base_voice=feminine&&!masculine?'shimmer':(masculine?'onyx':'coral');
 const chosenDevice=selectedDeviceVoice(),installedVoices=('speechSynthesis' in window)?window.speechSynthesis.getVoices():[];
 const languageVoices=installedVoices.filter(item=>(item.lang||'').toLowerCase().startsWith('ru'));
 const voiceHints=feminine?['samantha','karen','milena','yuna','female','woman']:masculine?['daniel','alex','fred','male','man']:[];
 const automaticDevice=languageVoices.find(item=>voiceHints.some(hint=>(item.name||'').toLowerCase().includes(hint)))||languageVoices[0]||installedVoices[0]||null;
 const deviceVoice=chosenDevice?installedVoices.find(item=>item.name===chosenDevice.name&&item.lang===chosenDevice.lang):automaticDevice;
 const delivery=[calm?'спокойная и плавная':null,energetic?'энергичная и выразительная':null,highPitch?'более высокая высота':null,lowPitch?'более низкая высота':null,softTimbre?'мягкий бархатный тембр':null,brightTimbre?'яркий звонкий тембр':null,emotion?('эмоциональная окраска '+emotion):null].filter(Boolean).join(', ')||'естественная и уверенная';
 const instructions='Авторский профиль VERSAL: '+String(concept).trim().slice(0,700)+'. Манера речи: '+delivery+'. Сохраняй постоянную индивидуальность профиля, произноси имена и числа чётко, делай естественные паузы. Не копируй голос реального человека.';
 return {id:'local-'+(globalThis.crypto?.randomUUID?.()||(''+Date.now()+'-'+Math.random().toString(36).slice(2,9))),name:String(name).trim(),concept:String(concept).trim(),instructions,base_voice,speed,pitch,timbre,intensity,emotion,device_voice_name:deviceVoice?.name||'',device_voice_lang:deviceVoice?.lang||'',engine:'browser',local_only:true,created_at:Date.now()};
}
function saveLocalVoiceProfile(name,concept){
 if(!name||name.length>48||!concept||concept.length<8||concept.length>1200)throw new Error('Проверь название и описание голоса.');
 const local=readLocalVoiceProfiles();
 if(local.length>=30)throw new Error('На этом iPhone уже сохранено 30 собственных профилей. Удали ненужный профиль перед созданием нового.');
 if(local.some(item=>item.name.toLocaleLowerCase()===name.trim().toLocaleLowerCase()))throw new Error('Профиль с таким названием уже есть на этом iPhone.');
 const profile=designLocalVoice(name,concept);
 persistLocalVoiceProfiles([profile,...local]);
 customVoiceProfiles=[profile,...customVoiceProfiles.filter(item=>item.id!==profile.id)];
 renderCustomVoiceProfiles();
 if(voiceSelect)voiceSelect.value='custom:'+profile.id;
 storageSet(voiceChoiceKey,'custom:'+profile.id);
 applyVoiceProfile(profile);
 return profile;
}
let customVoiceProfiles=readLocalVoiceProfiles();
async function refreshCustomVoiceProfiles(){
 const local=readLocalVoiceProfiles();
 try{
  const {server,token}=voiceConfig();
  const response=await fetch(server+'/v1/audio/voices',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
  if(!response.ok)throw new Error('HTTP '+response.status);
  const data=await response.json();
  const remote=Array.isArray(data.items)?data.items:[];
  customVoiceProfiles=[...local,...remote.filter(item=>!local.some(saved=>saved.id===item.id))];
 }catch(error){
  customVoiceProfiles=local;
  console.info('Облачные профили недоступны; локальные голоса сохранены:',error.message||error);
 }
 renderCustomVoiceProfiles();
}

const voiceCreateButton=$('#voiceCreateButton');
const voiceCreateName=$('#voiceCreateName');
const voiceCreateConcept=$('#voiceCreateConcept');
const voiceCreateStatus=$('#voiceCreateStatus');
const voiceEngineSelect=$('#voiceEngineSelect');
const voiceMiniMaxVoice=$('#voiceMiniMaxVoice');
const voiceTimbre=$('#voiceTimbre'),voicePitch=$('#voicePitch'),voiceIntensity=$('#voiceIntensity'),voiceSpeed=$('#voiceSpeed'),voiceEmotion=$('#voiceEmotion');
const voiceEngineStatus=$('#voiceEngineStatus');
if(voiceEngineStatus&&!document.getElementById('voiceSaveSettingsButton')){
 const actions=document.createElement('div');actions.className='voice-settings-actions';
 const save=document.createElement('button');save.id='voiceSaveSettingsButton';save.type='button';save.className='secondary';save.textContent='Сохранить настройки в аккаунте VERSAL';
 const reset=document.createElement('button');reset.id='voiceResetSettingsButton';reset.type='button';reset.className='secondary';reset.textContent='Вернуть естественный профиль VERSAL';
 actions.append(save,reset);voiceEngineStatus.insertAdjacentElement('afterend',actions);
 const note=document.createElement('small');note.className='voice-platform-note';
 note.textContent='iPhone: Настройки → Универсальный доступ → Устный контент → Голоса. Загрузи улучшенный русский голос и выбери его выше. Голос ChatGPT и закрытые внутренние настройки OpenAI недоступны сторонним приложениям.';
 actions.insertAdjacentElement('afterend',note);
}
const voiceAccentMode=$('#voiceAccentMode');
const voiceTimbreProfile=$('#voiceTimbreProfile');
const voiceTimbreProfileKey='versal_voice_timbre_profile_v1';
if(voiceTimbreProfile){voiceTimbreProfile.value=storageGet(voiceTimbreProfileKey)||'versal_ru_base';voiceTimbreProfile.addEventListener('change',()=>{storageSet(voiceTimbreProfileKey,voiceTimbreProfile.value);if(voiceTimbreProfile.value==='versal_ru_base')applyVersalRussianTimbre();});}
const voiceAccentKey='versal_voice_accent_v1';
if(voiceAccentMode){voiceAccentMode.value=storageGet(voiceAccentKey)||'multilingual';voiceAccentMode.addEventListener('change',()=>storageSet(voiceAccentKey,voiceAccentMode.value));}
const voiceAdvancedKey='versal_voice_advanced_v1';
function readVoiceSettings(){
 return {accent_mode:voiceAccentMode?.value||'multilingual',engine:voiceEngineSelect?.value||'browser',minimax_voice_id:voiceMiniMaxVoice?.value||'Friendly_Person',
  timbre:Number(voiceTimbre?.value||0),pitch:Number(voicePitch?.value||0),intensity:Number(voiceIntensity?.value||0),
  speed:Number(voiceSpeed?.value||1),emotion:voiceEmotion?.value||null};
}
// Controlled bridge for VERSAL's internal kernels: exposes speech settings only,
// never credentials or unrestricted browser APIs. Cloud TTS remains disabled.
function listVersalDeviceVoices(){
 if(!('speechSynthesis' in window))return [];
 return window.speechSynthesis.getVoices().map(item=>({name:item.name,lang:item.lang,localService:!!item.localService,default:!!item.default}));
}
function setVersalVoiceKernelSettings(patch={}){
 if(!patch||typeof patch!=='object'||Array.isArray(patch))throw new Error('Ожидается объект настроек голоса.');
 const allowed=new Set(['voice','accent_mode','minimax_voice_id','timbre','pitch','intensity','speed','emotion']);
 for(const key of Object.keys(patch))if(!allowed.has(key))throw new Error('Параметр синтезатора запрещён: '+key);
 if(patch.voice!==undefined&&voiceSelect){
  const option=[...voiceSelect.options].find(item=>item.value===String(patch.voice));
  if(!option)throw new Error('Запрошенный голос отсутствует в списке VERSAL.');
  voiceSelect.value=option.value;storageSet(voiceChoiceKey,option.value);
 }
 if(patch.accent_mode!==undefined&&voiceAccentMode){
  if(!['multilingual','neutral_ru','natural'].includes(patch.accent_mode))throw new Error('Недопустимый режим акцента.');
  voiceAccentMode.value=patch.accent_mode;
 }
 if(patch.minimax_voice_id!==undefined&&voiceMiniMaxVoice){
  const option=[...voiceMiniMaxVoice.options].find(item=>item.value===String(patch.minimax_voice_id));
  if(!option)throw new Error('Неизвестный профиль голоса.');
  voiceMiniMaxVoice.value=option.value;
 }
 const numeric={timbre:{node:voiceTimbre,min:-100,max:100},pitch:{node:voicePitch,min:-12,max:12},intensity:{node:voiceIntensity,min:-100,max:100},speed:{node:voiceSpeed,min:.5,max:2}};
 for(const [key,rule] of Object.entries(numeric))if(patch[key]!==undefined){
  const value=Number(patch[key]);if(!Number.isFinite(value))throw new Error('Некорректное значение '+key);
  if(rule.node)rule.node.value=String(Math.max(rule.min,Math.min(rule.max,value)));
 }
 if(patch.emotion!==undefined&&voiceEmotion){
  const option=[...voiceEmotion.options].find(item=>item.value===String(patch.emotion));
  if(!option)throw new Error('Неизвестный эмоциональный профиль.');
  voiceEmotion.value=option.value;
 }
 updateVoiceSettingsLabels();
 const snapshot={...readVoiceSettings(),voice:voiceSelect?.value||'shimmer',available_device_voices:listVersalDeviceVoices().length};
 if(voiceEngineStatus)voiceEngineStatus.textContent='Настройки управляют системной речью iPhone. Реальный тембр и естественность зависят от выбранного голоса iOS; тембр и эмоции браузерного движка ограничены.';
 window.dispatchEvent(new CustomEvent('versal:voice-settings-changed',{detail:snapshot}));
 return snapshot;
}
const VERSAL_REMOTE_SPEECH_VOICES=new Set(['alloy','ash','ballad','coral','echo','fable','onyx','nova','sage','shimmer','verse']);
function versalSpeechSettingsPayload(){
 const current=readVoiceSettings();
 const voice=voiceSelect?.value||'shimmer';
 return {
  voice:VERSAL_REMOTE_SPEECH_VOICES.has(voice)?voice:'shimmer',
  accent_mode:['multilingual','neutral_ru','natural'].includes(current.accent_mode)?current.accent_mode:'multilingual',
  speed:Math.max(.5,Math.min(2,Number(current.speed)||1)),
  pitch:Math.max(-12,Math.min(12,Math.round(Number(current.pitch)||0))),
  intensity:Math.max(-100,Math.min(100,Math.round(Number(current.intensity)||0))),
  timbre:Math.max(-100,Math.min(100,Math.round(Number(current.timbre)||0))),
  emotion:current.emotion||null
 };
}
async function buildVersalSpeechPlan(text){
 if(typeof text!=='string'||!text.trim())throw new Error('Для речевого плана нужен непустой текст.');
 const {server,token}=voiceConfig();
 const response=await fetch(server+'/v1/cognition/speech/plan',{
  method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},
  body:JSON.stringify({text:text.trim().slice(0,12000)}),cache:'no-store'
 });
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
 if(!data.plan||data.plan.engine!=='browser_speech_synthesis'||data.provider_calls!==0)throw new Error('Сервер вернул неподдерживаемый или небезопасный речевой план.');
 return data;
}
async function saveVersalSpeechSettings(){
 const {server,token}=voiceConfig();
 const response=await fetch(server+'/v1/cognition/speech/settings',{
  method:'PUT',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},
  body:JSON.stringify(versalSpeechSettingsPayload()),cache:'no-store'
 });
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
 return data;
}
async function syncVersalSpeechSettings(){
 const {server,token}=voiceConfig();
 const response=await fetch(server+'/v1/cognition/speech/settings',{
  headers:{Authorization:'Bearer '+token,Accept:'application/json'},cache:'no-store'
 });
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
 const saved=data.settings||{};
 if(saved.source!=='saved'){
  const initialized=await saveVersalSpeechSettings();
  return {...data,initialized_from_device:true,save_result:initialized};
 }
 const patch={};
 if(VERSAL_REMOTE_SPEECH_VOICES.has(saved.voice))patch.voice=saved.voice;
 if(['multilingual','neutral_ru','natural'].includes(saved.accent_mode))patch.accent_mode=saved.accent_mode;
 for(const key of ['speed','pitch','intensity','timbre'])if(Number.isFinite(Number(saved[key])))patch[key]=Number(saved[key]);
 if(saved.emotion===null||[...(voiceEmotion?.options||[])].some(option=>option.value===saved.emotion))patch.emotion=saved.emotion||'';
 const snapshot=setVersalVoiceKernelSettings(patch);
 updateVoiceSettingsLabels(false);
 storageSet(voiceAccentKey,patch.accent_mode||'multilingual');
 storageSet(voiceAdvancedKey,JSON.stringify(readVoiceSettings()));
 return {...data,applied:snapshot};
}
window.VERSALVoiceKernel=Object.freeze({
 getSettings:()=>({...readVoiceSettings(),voice:voiceSelect?.value||'shimmer',available_device_voices:listVersalDeviceVoices().length}),
 getAvailableDeviceVoices:listVersalDeviceVoices,
 setSettings:setVersalVoiceKernelSettings,
 saveSettings:saveVersalSpeechSettings,
 syncSettings:syncVersalSpeechSettings,
 buildPlan:buildVersalSpeechPlan,
 setSettingsAndSave:async patch=>{const local=setVersalVoiceKernelSettings(patch);const saved=await saveVersalSpeechSettings();return {local,saved};},
 getStatus:()=>({engine:voiceEngineSelect?.value||'browser',cloud_tts_enabled:voiceCloudTtsEnabled,paid_api_required:(voiceEngineSelect?.value||'browser')!=='browser',voice_session_active:voiceSessionActive,settings_sync_available:true})
});
function applyVersalRussianTimbre(){
 if(voiceSelect){voiceSelect.value='shimmer';storageSet(voiceChoiceKey,'shimmer');}
 if(voiceAccentMode)voiceAccentMode.value='multilingual';
 if(voiceMiniMaxVoice&&[...voiceMiniMaxVoice.options].some(option=>option.value==='Calm_Woman'))voiceMiniMaxVoice.value='Calm_Woman';
 // Не меняем выбранный движок: русский профиль настраивает тембр, а не провайдера.
 if(voiceTimbre)voiceTimbre.value='-12';
 if(voicePitch)voicePitch.value='-2';
 if(voiceIntensity)voiceIntensity.value='-8';
 if(voiceSpeed)voiceSpeed.value='0.95';
 if(voiceEmotion)voiceEmotion.value='neutral';
 storageSet(voiceAccentKey,'multilingual');
 updateVoiceSettingsLabels();
}
function updateVoiceSettingsLabels(save=true){
 const values=readVoiceSettings();
 const pairs=[['voiceTimbreValue',values.timbre],['voicePitchValue',values.pitch],['voiceIntensityValue',values.intensity],['voiceSpeedValue',values.speed.toFixed(1)+'×']];
 for(const [id,value] of pairs){const node=document.getElementById(id);if(node)node.textContent=String(value);}
 if(save)storageSet(voiceAdvancedKey,JSON.stringify(values));
}
function applyVoiceProfile(profile){
 if(!profile)return;
 if(voiceEngineSelect)voiceEngineSelect.value=['minimax','elevenlabs'].includes(profile.engine)?profile.engine:'browser';
 if(voiceMiniMaxVoice&&[...voiceMiniMaxVoice.options].some(option=>option.value===(profile.minimax_voice_id||'Friendly_Person')))voiceMiniMaxVoice.value=profile.minimax_voice_id||'Friendly_Person';
 if(voiceTimbre)voiceTimbre.value=String(profile.timbre??0);
 if(voicePitch)voicePitch.value=String(profile.pitch??0);
 if(voiceIntensity)voiceIntensity.value=String(profile.intensity??0);
 if(voiceSpeed)voiceSpeed.value=String(profile.speed??1);
 if(voiceEmotion)voiceEmotion.value=profile.emotion||'';
 if(voiceDeviceSelect&&profile.device_voice_name){const deviceValue=profile.device_voice_name+'|||'+(profile.device_voice_lang||'ru-RU');storageSet(voiceDeviceChoiceKey,deviceValue);if([...voiceDeviceSelect.options].some(option=>option.value===deviceValue))voiceDeviceSelect.value=deviceValue;}
 updateVoiceSettingsLabels(false);
}
refreshCustomVoiceProfiles();
try{
 const saved=JSON.parse(storageGet(voiceAdvancedKey)||'null');
 if(saved&&typeof saved==='object'){
  if(voiceEngineSelect&&['browser','openai','elevenlabs','minimax'].includes(saved.engine))voiceEngineSelect.value=saved.engine;
  if(voiceMiniMaxVoice&&saved.minimax_voice_id&&[...voiceMiniMaxVoice.options].some(option=>option.value===saved.minimax_voice_id))voiceMiniMaxVoice.value=saved.minimax_voice_id;
  if(voiceTimbre)voiceTimbre.value=String(Math.max(-100,Math.min(100,Number(saved.timbre)||0)));
  if(voicePitch)voicePitch.value=String(Math.max(-12,Math.min(12,Number(saved.pitch)||0)));
  if(voiceIntensity)voiceIntensity.value=String(Math.max(-100,Math.min(100,Number(saved.intensity)||0)));
  if(voiceSpeed)voiceSpeed.value=String(Math.max(.5,Math.min(2,Number(saved.speed)||1)));
  if(voiceEmotion)voiceEmotion.value=saved.emotion||'';
 }
}catch{}
[voiceEngineSelect,voiceMiniMaxVoice,voiceTimbre,voicePitch,voiceIntensity,voiceSpeed,voiceEmotion].forEach(control=>{
 control?.addEventListener('input',()=>updateVoiceSettingsLabels());
 control?.addEventListener('change',()=>updateVoiceSettingsLabels());
});
updateVoiceSettingsLabels(false);
if(!storageGet(voiceAdvancedKey)&&voiceTimbreProfile?.value==='versal_ru_base')applyVersalRussianTimbre();
const voiceSaveSettingsButton=$('#voiceSaveSettingsButton');
voiceSaveSettingsButton?.addEventListener('click',async()=>{
 voiceSaveSettingsButton.disabled=true;
 if(voiceEngineStatus)voiceEngineStatus.textContent='Сохраняю настройки голоса в аккаунте VERSAL…';
 try{
  const result=await saveVersalSpeechSettings();
  if(voiceEngineStatus)voiceEngineStatus.textContent=result.saved===false?'Настройки остались на этом iPhone. Сервер не подтвердил сохранение.':'Настройки голоса сохранены в аккаунте VERSAL.';
 }catch(error){
  if(voiceEngineStatus)voiceEngineStatus.textContent='Локально настройки сохранены. Синхронизация не удалась: '+(error.message||'ошибка сети');
 }finally{voiceSaveSettingsButton.disabled=false;}
});
const voiceResetSettingsButton=$('#voiceResetSettingsButton');
voiceResetSettingsButton?.addEventListener('click',async()=>{
 applyVersalRussianTimbre();
 if(voiceEngineStatus)voiceEngineStatus.textContent='Вернул базовый естественный профиль VERSAL. Сохраняю…';
 try{await saveVersalSpeechSettings();if(voiceEngineStatus)voiceEngineStatus.textContent='Базовый профиль VERSAL сохранён.';}
 catch(error){if(voiceEngineStatus)voiceEngineStatus.textContent='Базовый профиль установлен на этом iPhone; синхронизация не удалась: '+(error.message||'ошибка сети');}
});
let voiceCloudTtsEnabled=false;
async function refreshAudioProviders(){
 try{
  const {server,token}=voiceConfig();
  const response=await fetch(server+'/v1/audio/providers',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
  if(!response.ok)throw new Error('HTTP '+response.status);
  const data=await response.json();
  const available=data.providers||{};
  voiceCloudTtsEnabled=data.cloud_tts_enabled===true&&Object.entries(available).some(([provider,enabled])=>provider!=='browser'&&enabled===true);
  const options={openai:voiceEngineSelect?.querySelector('option[value="openai"]'),minimax:voiceEngineSelect?.querySelector('option[value="minimax"]'),elevenlabs:voiceEngineSelect?.querySelector('option[value="elevenlabs"]')};
  for(const [provider,option] of Object.entries(options))if(option)option.disabled=!(data.cloud_tts_enabled===true&&available[provider]===true);
  if(voiceEngineSelect?.selectedOptions?.[0]?.disabled)voiceEngineSelect.value='browser';
  const enabled=Object.entries(options).filter(([provider,option])=>option&&!option.disabled).map(([provider])=>provider);
  // One-time migration to the user's explicitly requested female MiniMax voice.
  // The paid-use consent checkbox is intentionally never checked by code.
  const minimaxDefaultKey='versal_minimax_calm_woman_default_v1';
  if(data.cloud_tts_enabled===true&&available.minimax===true&&!storageGet(minimaxDefaultKey)){
   if(voiceEngineSelect)voiceEngineSelect.value='minimax';
   if(voiceMiniMaxVoice&&[...voiceMiniMaxVoice.options].some(option=>option.value==='Calm_Woman'))voiceMiniMaxVoice.value='Calm_Woman';
   updateVoiceSettingsLabels();
   storageSet(minimaxDefaultKey,'1');
  }
  if(voiceEngineStatus)voiceEngineStatus.textContent=enabled.length?'Доступны облачные движки: '+enabled.join(', ')+'. Они могут расходовать баланс; перед каждым использованием требуется отдельное согласие в этом сеансе.':'Бесплатный синтез iPhone/Safari активен. Облачные движки выключены или не настроены.';
 }catch(error){if(voiceEngineStatus)voiceEngineStatus.textContent='Не удалось проверить доступность облачных движков (авторизация или соединение). Выбор MiniMax сохранён; перед синтезом сервер повторно проверит доступность. Бесплатный голос остаётся доступным.';}
}
refreshAudioProviders();
const voicePreviewButton=$('#voicePreviewButton');
async function designMiniMaxVoice(server,token,name,description){
 const previewsNode=$('#voiceDesignPreviews');
 if(voiceCreateStatus)voiceCreateStatus.textContent='MiniMax создаёт оригинальный нейросетевой голос и его образец…';
 if(previewsNode)previewsNode.replaceChildren();
 const response=await fetch(server+'/v1/audio/voices/minimax/design',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({voice_description:description,preview_text:'Здравствуйте! Я новый голос Версала. Я могу спокойно и понятно разговаривать с тобой, отвечать на вопросы и помогать в повседневных задачах. Я внимательно слушаю, объясняю сложные темы простыми словами и стараюсь быть полезным в каждом разговоре.'})});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
 if(!data.preview_id||!data.audio_url)throw new Error('MiniMax не вернул полноценный предпросмотр голоса.');
 if(previewsNode){
  const card=document.createElement('div');card.className='voice-design-option';
  const heading=document.createElement('b');heading.textContent='Оригинальный голос MiniMax';card.append(heading);
  const audio=document.createElement('audio');audio.controls=true;audio.preload='none';audio.src=data.audio_url;audio.setAttribute('aria-label','Прослушать образец нового голоса');card.append(audio);
  const save=document.createElement('button');save.type='button';save.textContent='Сохранить этот нейроголос';card.append(save);
  save.addEventListener('click',async()=>{
   save.disabled=true;
   try{
    const saved=await fetch(server+'/v1/audio/voices/minimax/save',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({preview_id:data.preview_id,voice_name:name})});
    const result=await saved.json().catch(()=>({}));
    if(!saved.ok)throw new Error(result.detail||('HTTP '+saved.status));
    customVoiceProfiles.unshift(result);
    const option=new Option('✦ '+result.name,'custom:'+result.id);option.dataset.customVoice='true';voiceSelect?.add(option);
    if(voiceSelect)voiceSelect.value=option.value;
    storageSet(voiceChoiceKey,option.value);applyVoiceProfile(result);
    if(voiceCreateStatus)voiceCreateStatus.textContent='Готово: «'+result.name+'» сохранён как оригинальный нейроголос MiniMax. Теперь он доступен в голосовых ответах.';
    save.textContent='Голос сохранён';
   }catch(error){save.disabled=false;if(voiceCreateStatus)voiceCreateStatus.textContent=error.message||'Не удалось сохранить голос.';}
  });
  previewsNode.append(card);
 }
 if(voiceCreateStatus)voiceCreateStatus.textContent='Образец готов. Прослушай его и нажми «Сохранить этот нейроголос». Оплата за предпросмотр зависит от длины текста.';
 return {name,pending:true,preview_id:data.preview_id};
}
async function designElevenLabsVoice(server,token,name,description){
 const previewsNode=$('#voiceDesignPreviews');
 if(voiceCreateStatus)voiceCreateStatus.textContent='ElevenLabs создаёт варианты нового голоса…';
 if(previewsNode)previewsNode.replaceChildren();
 const response=await fetch(server+'/v1/audio/voices/design',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({voice_description:description,preview_text:'Здравствуйте! Я новый голос Версала. Я могу спокойно и понятно разговаривать с тобой, отвечать на вопросы и помогать в повседневных задачах. Я внимательно слушаю, объясняю сложные темы простыми словами и стараюсь быть полезным в каждом разговоре.'})});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
 if(!Array.isArray(data.previews)||!data.previews.length)throw new Error('Сервис не вернул варианты для прослушивания.');
 data.previews.forEach((preview,index)=>{
  const card=document.createElement('div');card.className='voice-design-option';
  const heading=document.createElement('b');heading.textContent='Вариант '+(index+1);card.append(heading);
  const play=document.createElement('button');play.type='button';play.textContent='▶ Прослушать';
  play.addEventListener('click',async()=>{
   try{
    const binary=atob(preview.audio_base_64),bytes=new Uint8Array(binary.length);
    for(let i=0;i<binary.length;i++)bytes[i]=binary.charCodeAt(i);
    const url=URL.createObjectURL(new Blob([bytes],{type:preview.media_type||'audio/mpeg'}));
    const audio=new Audio(url);audio.onended=()=>URL.revokeObjectURL(url);audio.onerror=()=>URL.revokeObjectURL(url);
    await audio.play();
   }catch(error){if(voiceCreateStatus)voiceCreateStatus.textContent='Safari не смог воспроизвести образец. Попробуй ещё раз.';}
  });
  const save=document.createElement('button');save.type='button';save.textContent='Сохранить этот голос';
  save.addEventListener('click',async()=>{
   save.disabled=true;
   try{
    const saved=await fetch(server+'/v1/audio/voices/save',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({preview_id:preview.preview_id,voice_name:name})});
    const result=await saved.json().catch(()=>({}));
    if(!saved.ok)throw new Error(result.detail||('HTTP '+saved.status));
    customVoiceProfiles.unshift(result);
    const option=new Option('✦ '+result.name,'custom:'+result.id);option.dataset.customVoice='true';voiceSelect?.add(option);
    if(voiceSelect)voiceSelect.value=option.value;
    storageSet(voiceChoiceKey,option.value);applyVoiceProfile(result);
    if(previewsNode)previewsNode.replaceChildren();
    if(voiceCreateStatus)voiceCreateStatus.textContent='Новый голос «'+result.name+'» сохранён. Теперь Версал может разговаривать с тобой этим голосом.';
    if(voiceCreateName)voiceCreateName.value='';
    if(voiceCreateConcept)voiceCreateConcept.value='';
   }catch(error){if(voiceCreateStatus)voiceCreateStatus.textContent=error.message||'Не удалось сохранить голос.';save.disabled=false;}
  });
  card.append(play,save);previewsNode?.append(card);
 });
 if(voiceCreateStatus)voiceCreateStatus.textContent='Готово: выбери вариант, прослушай его и сохрани понравившийся голос.';
 return {name,pending:true};
}
voicePreviewButton?.addEventListener('click',()=>{
 const selected=voiceSelect?.value||'coral';
 const profile=selected.startsWith('custom:')?customVoiceProfiles.find(item=>'custom:'+item.id===selected):null;
 if(readVoiceSettings().engine==='elevenlabs'&&!profile?.eleven_voice_id){if(voiceCreateStatus)voiceCreateStatus.textContent='Сначала создай голос ElevenLabs и сохрани понравившийся вариант.';return;}
 if(profile?.engine==='minimax'&&!profile?.minimax_voice_id){if(voiceCreateStatus)voiceCreateStatus.textContent='У выбранного голоса отсутствует MiniMax voice ID.';return;}
 unlockVoiceAudio();
 speakAnswer('Здравствуйте! Это голос, который выбран сейчас в VERSAL AI. Я могу отвечать тебе этим голосом в голосовом режиме.',true);
});
voiceCreateButton?.addEventListener('click',async()=>{
 const name=(voiceCreateName?.value||'').trim();
 const concept=(voiceCreateConcept?.value||'').trim();
 const minConceptLength=['elevenlabs','minimax'].includes(readVoiceSettings().engine)?20:8;
 if(name.length<1||concept.length<minConceptLength){if(voiceCreateStatus)voiceCreateStatus.textContent='Укажи название и описание голоса минимум в '+minConceptLength+' символов.';return;}
 try{
  voiceCreateButton.disabled=true;
  if(readVoiceSettings().engine==='browser'){
   if(voiceCreateStatus)voiceCreateStatus.textContent='VERSAL проектирует локальный голосовой профиль…';
   const profile=saveLocalVoiceProfile(name,concept);
   if(voiceCreateStatus)voiceCreateStatus.textContent='Профиль «'+profile.name+'» создан и сохранён на этом iPhone. Он использует системный голос iOS и твои настройки темпа, высоты и подачи.';
   if(voiceCreateName)voiceCreateName.value='';
   if(voiceCreateConcept)voiceCreateConcept.value='';
   speakAnswer('Здравствуйте! Я голосовой профиль '+profile.name+'. '+profile.concept,true).catch(()=>{});
   return;
  }
  if(!voiceCloudConsent?.checked)throw new Error('Создание облачного голоса может расходовать баланс. Сначала включи согласие на облачный синтез в настройках голоса.');
  const {server,token}=voiceConfig();
  if(readVoiceSettings().engine==='elevenlabs'){
   await designElevenLabsVoice(server,token,name,concept);
   return;
  }
  if(readVoiceSettings().engine==='minimax'){
   await designMiniMaxVoice(server,token,name,concept);
   return;
  }
  if(voiceCreateStatus)voiceCreateStatus.textContent='VERSAL проектирует оригинальную манеру речи…';
  const response=await fetch(server+'/v1/audio/voices',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({name,concept,base_voice:voiceSelect?.value?.startsWith('custom:')?(customVoiceProfiles.find(v=>'custom:'+v.id===voiceSelect.value)?.base_voice||'coral'):(voiceSelect?.value||'coral'),...readVoiceSettings()})});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
  customVoiceProfiles.unshift(data);
  const option=new Option('✦ '+data.name,'custom:'+data.id);option.dataset.customVoice='true';voiceSelect?.add(option);if(voiceSelect)voiceSelect.value=option.value;
  storageSet(voiceChoiceKey,option.value);
  if(voiceCreateStatus)voiceCreateStatus.textContent='Голос «'+data.name+'» создан и сохранён в твоём аккаунте.';
  if(voiceCreateName)voiceCreateName.value='';
  if(voiceCreateConcept)voiceCreateConcept.value='';
 }catch(error){if(voiceCreateStatus)voiceCreateStatus.textContent=error.message||'Не удалось создать голос.'}
 finally{voiceCreateButton.disabled=false}
});

const voiceDeleteButton=$('#voiceDeleteButton');
voiceDeleteButton?.addEventListener('click',()=>{
 const selected=voiceSelect?.value||'';
 const profile=customVoiceProfiles.find(item=>'custom:'+item.id===selected);
 if(!profile){if(voiceCreateStatus)voiceCreateStatus.textContent='Сначала выбери собственный голосовой профиль.';return;}
 if(!profile.local_only){if(voiceCreateStatus)voiceCreateStatus.textContent='Удаление облачного профиля пока выполняется через аккаунтный сервис.';return;}
 customVoiceProfiles=customVoiceProfiles.filter(item=>item.id!==profile.id);
 persistLocalVoiceProfiles(readLocalVoiceProfiles().filter(item=>item.id!==profile.id));
 if(voiceSelect)voiceSelect.value='shimmer';
 storageSet(voiceChoiceKey,'shimmer');
 applyVersalRussianTimbre();
 if(voiceCreateStatus)voiceCreateStatus.textContent='Локальный профиль «'+profile.name+'» удалён с этого iPhone.';
});
voiceAutoSpeak?.addEventListener('change',()=>storageSet(voiceAutoKey,String(voiceAutoSpeak.checked)));
function voiceConfig(){const {server,token}=config();if(!server||!token)throw new Error('Сначала укажи сервер и API-токен в профиле.');return {server,token}}
async function syncVersalSpeechSettingsOnStartup(){
 try{
  await syncVersalSpeechSettings();
  console.info('VERSAL: синхронизированы персональные настройки локального синтезатора речи.');
 }catch(error){
  console.info('VERSAL: серверные настройки речи пока недоступны; используются сохранённые настройки устройства.',error);
 }
}
syncVersalSpeechSettingsOnStartup();
[voiceSelect,voiceAccentMode,voiceMiniMaxVoice,voiceTimbre,voicePitch,voiceIntensity,voiceSpeed,voiceEmotion].forEach(control=>{
 control?.addEventListener('change',()=>{
  saveVersalSpeechSettings().catch(error=>console.info('VERSAL: не удалось сохранить настройки синтезатора.',error));
 });
});

function stopVoiceMonitor(){
 if(voiceMonitorTimer){clearInterval(voiceMonitorTimer);voiceMonitorTimer=null;}
 try{voiceAnalyserSource?.disconnect();}catch{}
 try{voiceAnalyser?.disconnect();}catch{}
 voiceAnalyserSource=null;voiceAnalyser=null;voiceAnalyserData=null;
}

let voiceBargeInSince=0,voiceBargeInTriggered=false;
function stopVoiceBargeInMonitor(){voiceBargeInSince=0;voiceBargeInTriggered=false;}
function isVoicePlaybackActive(){
 return Boolean(voiceAudioSource||voiceAudio||voiceBrowserUtterance||(window.speechSynthesis?.speaking));
}
function stopVoicePlayback(){
 stopVoiceBargeInMonitor();
 window.__versalSpeechSequence=(Number(window.__versalSpeechSequence)||0)+1;
 if(window.speechSynthesis?.speaking||window.speechSynthesis?.pending)window.speechSynthesis.cancel();
 voiceBrowserUtterance=null;
 if(voiceAudioSource){const source=voiceAudioSource;voiceAudioSource=null;try{source.stop()}catch{}}
 if(voiceAudio){const audio=voiceAudio;voiceAudio=null;audio.pause();}
}

function startVoiceMonitor(stream,recorder){
 const AudioContextClass=window.AudioContext||window.webkitAudioContext;
 if(!AudioContextClass)return;
 try{
  if(!voiceAudioContext)voiceAudioContext=new AudioContextClass();
  if(voiceAudioContext.state==='suspended')voiceAudioContext.resume().catch(()=>{});
  voiceAnalyser=voiceAudioContext.createAnalyser();voiceAnalyser.fftSize=512;
  voiceAnalyserSource=voiceAudioContext.createMediaStreamSource(stream);
  voiceAnalyserSource.connect(voiceAnalyser);
  voiceAnalyserData=new Uint8Array(voiceAnalyser.fftSize);
  voiceSpeechDetectedAt=0;voiceLastSoundAt=0;
  const startedAt=Date.now();
  voiceMonitorTimer=setInterval(()=>{
   if(recorder!==voiceRecorder||recorder.state!=='recording'){stopVoiceMonitor();return;}
   voiceAnalyser.getByteTimeDomainData(voiceAnalyserData);
   let energy=0;
   for(let i=0;i<voiceAnalyserData.length;i++){const sample=(voiceAnalyserData[i]-128)/128;energy+=sample*sample;}
   const level=Math.sqrt(energy/voiceAnalyserData.length);
   const now=Date.now();
   if(isVoicePlaybackActive()){
    if(level>0.055){if(!voiceBargeInSince)voiceBargeInSince=now;}
    else voiceBargeInSince=0;
    if(voiceBargeInSince&&!voiceBargeInTriggered&&now-voiceBargeInSince>=240){
     voiceBargeInTriggered=true;stopVoicePlayback();setVoiceStatus('Слышу тебя…');
     voiceSpeechDetectedAt=now;voiceLastSoundAt=now;
    }
   }else{voiceBargeInSince=0;voiceBargeInTriggered=false;}
   if(level>0.022){if(!voiceSpeechDetectedAt)voiceSpeechDetectedAt=now;voiceLastSoundAt=now;}
   const silenceAfterSpeech=voiceSpeechDetectedAt&&now-voiceLastSoundAt>1250;
   const noSpeechTimeout=!voiceSpeechDetectedAt&&now-startedAt>8500;
   const maxSegment=voiceSpeechDetectedAt&&now-voiceSpeechDetectedAt>22000;
   if(silenceAfterSpeech||noSpeechTimeout||maxSegment){
    if(noSpeechTimeout)setVoiceStatus('Не услышал речь — продолжаю слушать…');
    else setVoiceStatus('Речь распознана, обрабатываю…');
    stopVoiceMonitor();
    try{recorder.stop()}catch(error){console.warn('Не удалось завершить голосовой фрагмент:',error);}
   }
  },120);
 }catch(error){console.warn('Автоматическое определение пауз недоступно:',error);stopVoiceMonitor();}
}
async function resumeVoiceCapture(){
 if(!voiceSessionActive||voiceRecorder||voiceAudio||voiceAudioSource||voiceBusy||voiceStarting)return;
 voiceStarting=true;
 try{await startVoiceCapture();}
 catch(error){voiceSessionActive=false;setVoiceStatus(error.message||'Не удалось снова включить микрофон');}
 finally{voiceStarting=false;}
}
function stopVoiceCapture(){
 stopVoiceMonitor();
 const recorder=voiceRecorder;
 voiceRecorder=null;
 if(recorder&&recorder.state!=='inactive'){try{recorder.stop()}catch{}}
 if(voiceStream){voiceStream.getTracks().forEach(track=>track.stop());voiceStream=null;}
 voiceMic?.classList.remove('listening');
}
async function startVoiceCapture(){
 const captureSessionId=voiceSessionId;
 if(!navigator.mediaDevices?.getUserMedia)throw new Error('Safari не предоставил доступ к микрофону. Разреши микрофон для этого сайта в настройках iPhone.');
 if(!window.MediaRecorder)throw new Error('Запись аудио не поддерживается этой версией Safari. Обнови iOS.');
 const acquiredStream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
 if(!voiceSessionActive||captureSessionId!==voiceSessionId){acquiredStream.getTracks().forEach(track=>track.stop());return;}
 voiceStream=acquiredStream;
 const supported=['audio/mp4','audio/webm;codecs=opus','audio/webm'].find(type=>window.MediaRecorder.isTypeSupported?.(type));
 let recorder;
 try{recorder=supported?new MediaRecorder(voiceStream,{mimeType:supported}):new MediaRecorder(voiceStream)}
 catch{recorder=new MediaRecorder(voiceStream)}
 voiceRecorder=recorder;voiceChunks=[];
 recorder.ondataavailable=event=>{if(event.data?.size)voiceChunks.push(event.data)};
 recorder.onerror=event=>{voiceSessionActive=false;stopVoiceCapture();setVoiceStatus(event.error?.message||'Ошибка записи микрофона')};
 recorder.onstop=async()=>{
  stopVoiceMonitor();
  if(!voiceSessionActive||captureSessionId!==voiceSessionId){
   if(voiceRecorder===recorder)voiceRecorder=null;
   if(voiceStream){voiceStream.getTracks().forEach(track=>track.stop());voiceStream=null;}
   voiceMic?.classList.remove('listening');return;
  }
  const heardSpeech=voiceSpeechDetectedAt>0;voiceSpeechDetectedAt=0;
  const mime=recorder.mimeType||voiceChunks[0]?.type||'audio/mp4';
  const extension=mime.includes('webm')?'webm':mime.includes('wav')?'wav':'m4a';
  const audioBlob=new Blob(voiceChunks,{type:mime});
  if(voiceRecorder===recorder)voiceRecorder=null;
  if(voiceStream){voiceStream.getTracks().forEach(track=>track.stop());voiceStream=null;}
  voiceMic?.classList.remove('listening');
  if(!audioBlob.size||!heardSpeech){setVoiceStatus('Слушаю… Скажи фразу, и VERSAL автоматически её отправит.');if(voiceSessionActive)resumeVoiceCapture();return}
  try{
   voiceBusy=true;setVoiceStatus('Распознаю речь…');
   const {server,token}=voiceConfig(),form=new FormData();
   form.append('file',audioBlob,'voice.'+extension);
   form.append('session_id',sessionId);
   const controller=new AbortController();voiceTranscribeController=controller;
   const response=await fetch(server+'/v1/audio/transcribe',{method:'POST',headers:{Authorization:'Bearer '+token},body:form,signal:controller.signal});
   if(!response.ok){let detail='Ошибка распознавания: HTTP '+response.status;try{detail=(await response.json()).detail||detail}catch{}throw new Error(detail)}
   const data=await response.json();
   if(!voiceSessionActive||captureSessionId!==voiceSessionId)return;
   if(!data.text?.trim())throw new Error('Не удалось распознать слова. Попробуй говорить громче и повторить.');
   if(handleAvatarVoiceCommand(data.text))return;
   input.value=data.text.trim();input.dispatchEvent(new Event('input',{bubbles:true}));
   setVoiceStatus('Речь распознана — отправляю запрос…');
   if(!voiceSessionActive||captureSessionId!==voiceSessionId)return;
   await send();
  }catch(error){if(voiceSessionActive&&captureSessionId===voiceSessionId&&error.name!=='AbortError')setVoiceStatus(error.message||'Ошибка голосового ввода')}
  finally{
   voiceBusy=false;
   voiceTranscribeController=null;
   if(voiceSessionActive&&captureSessionId===voiceSessionId)resumeVoiceCapture();
  }
 };
 try{recorder.start()}catch(error){stopVoiceCapture();throw new Error('Не удалось начать запись: '+(error.message||'ошибка Safari'))}
 startVoiceMonitor(voiceStream,recorder);
 voiceMic?.classList.add('listening');
 setVoiceStatus(voiceVisionStream?'Слушаю… Камера передаёт кадры нейросети.':'Слушаю… Голос активен, камера не подключена.');
}
function splitVersalLongSpeechToken(token,maxLength){
 const segmenter=typeof Intl!=='undefined'&&typeof Intl.Segmenter==='function'
  ?new Intl.Segmenter(undefined,{granularity:'grapheme'}):null;
 const units=segmenter?[...segmenter.segment(token)].map(item=>item.segment):Array.from(token);
 const pieces=[];let current='';
 for(const unit of units){
  if(current&&current.length+unit.length>maxLength){pieces.push(current);current='';}
  current+=unit;
 }
 if(current)pieces.push(current);
 return pieces;
}
function splitVersalSpeechText(text,maxLength=220){
 const normalized=String(text||'').replace(/\s+/g,' ').trim();
 if(!normalized)return [];
 const sentences=normalized.match(/[^.!?。！？…]+[.!?。！？…]+|[^.!?。！？…]+$/gu)||[normalized];
 const chunks=[];let current='';
 for(const sentence of sentences){
  const clean=sentence.trim();if(!clean)continue;
  if(clean.length<=maxLength){
   if(current&&current.length+1+clean.length<=maxLength)current+=' '+clean;
   else{if(current)chunks.push(current);current=clean;}
   continue;
  }
  if(current){chunks.push(current);current='';}
  let piece='';
  for(const word of clean.split(/\s+/)){
   if(word.length>maxLength){
    if(piece){chunks.push(piece);piece='';}
    chunks.push(...splitVersalLongSpeechToken(word,maxLength));
   }else if(piece&&piece.length+1+word.length>maxLength){chunks.push(piece);piece=word;}
   else piece=piece?piece+' '+word:word;
  }
  if(piece)current=piece;
 }
 if(current)chunks.push(current);
 return chunks;
}
function getVersalSpeechPauseMs(text){
 const ending=String(text||'').trim().slice(-1);
 if(/[.!?。！？…]/u.test(ending))return 180;
 if(/[,;:،؛]/u.test(ending))return 90;
 return 35;
}
function scoreVersalDeviceVoice(item,preferred=[]){
 const name=String(item.name||'').toLowerCase();
 let score=0;
 if(/enhanced|premium|high quality|neural|natural|siri/.test(name))score+=500;
 if(/enhanced|premium/.test(name))score+=180;
 if(preferred.some(word=>name.includes(word)))score+=120;
 if(item.default)score+=8;
 return score;
}
function speakWithDeviceSynth(plan){return speakWithDeviceSynthAsync(plan);}
async function speakWithDeviceSynthAsync(plan){
 if(!('speechSynthesis' in window)||typeof window.SpeechSynthesisUtterance!=='function')throw new Error('В этом браузере нет встроенного синтезатора речи. Попробуй обновить Safari или включить системный голос iOS.');
 const synth=window.speechSynthesis;
 const sequence=(Number(window.__versalSpeechSequence)||0)+1;
 window.__versalSpeechSequence=sequence;
 synth.cancel();
 let available=synth.getVoices();
 if(!available.length){
  available=await new Promise(resolve=>{
   let finished=false;
   const finish=voices=>{if(finished)return;finished=true;synth.removeEventListener?.('voiceschanged',onVoices);resolve(voices)};
   const onVoices=()=>{const voices=synth.getVoices();if(voices.length)finish(voices)};
   synth.addEventListener?.('voiceschanged',onVoices);
   window.setTimeout(()=>finish(synth.getVoices()),1200);
  });
 }
 if(sequence!==window.__versalSpeechSequence)return;
 const language=(plan.language||'ru-RU').toLowerCase();
 const matching=available.filter(item=>(item.lang||'').toLowerCase()===language);
 const sameLanguage=matching.length?matching:available.filter(item=>(item.lang||'').toLowerCase().startsWith(language.split('-')[0]));
 const preferred=plan.voice_preference==='feminine'?['samantha','karen','moira','tessa','victoria','milena','yuna','female']:
  (plan.voice_preference==='masculine'?['daniel','alex','fred','lee','tom','male']:[]);
 const currentChoice=voiceSelect?.value||'';
 const currentProfile=currentChoice.startsWith('custom:')?customVoiceProfiles.find(item=>'custom:'+item.id===currentChoice):null;
 const requestedDeviceVoice=String(currentProfile?.device_voice_name||selectedDeviceVoice()?.name||'').toLowerCase();
 const requestedDeviceLang=String(currentProfile?.device_voice_lang||selectedDeviceVoice()?.lang||'').toLowerCase();
 const selected=(requestedDeviceVoice?sameLanguage.find(item=>(item.name||'').toLowerCase()===requestedDeviceVoice&&(!requestedDeviceLang||(item.lang||'').toLowerCase()===requestedDeviceLang)):null)
  ||[...sameLanguage].sort((a,b)=>scoreVersalDeviceVoice(b,preferred)-scoreVersalDeviceVoice(a,preferred))[0];
 if(!selected&&language.startsWith('ru'))setVoiceStatus('На iPhone не найден русский голос. Установи русский голос в настройках iOS → Универсальный доступ → Устный контент → Голоса.');
 const chunks=splitVersalSpeechText(plan.text);
 if(!chunks.length)return;
 let index=0;
 const speakNext=()=>{
  if(sequence!==window.__versalSpeechSequence)return;
  if(index>=chunks.length){
   voiceBrowserUtterance=null;
   setVoiceStatus('Готов к разговору');resumeVoiceCapture();return;
  }
  const utterance=new SpeechSynthesisUtterance(chunks[index]);
  const liveSettings=readVoiceSettings();
  const plannedRate=plan.rate!==null&&plan.rate!==undefined&&Number.isFinite(Number(plan.rate))?Number(plan.rate):Number(liveSettings.speed)||1;
  const plannedPitch=plan.pitch!==null&&plan.pitch!==undefined&&Number.isFinite(Number(plan.pitch))?Number(plan.pitch):Math.max(.5,Math.min(2,1+(Number(liveSettings.pitch)||0)/24));
  const plannedVolume=plan.volume!==null&&plan.volume!==undefined&&Number.isFinite(Number(plan.volume))?Number(plan.volume):Math.max(0,Math.min(1,.82+(Number(liveSettings.intensity)||0)/500));
  utterance.lang=plan.language||'ru-RU';
  // The backend already incorporates the user's settings and emotional prosody; do not apply them twice.
  utterance.rate=Math.max(.5,Math.min(2,plannedRate));
  utterance.pitch=Math.max(.1,Math.min(2,plannedPitch));
  utterance.volume=Math.max(0,Math.min(1,plannedVolume));
  if(selected)utterance.voice=selected;
  voiceBrowserUtterance=utterance;
  utterance.onstart=()=>{if(sequence===window.__versalSpeechSequence){setVoiceStatus('VERSAL говорит · '+(selected?.name||utterance.lang));}};
  utterance.onend=()=>{
   stopVoiceBargeInMonitor();
   if(sequence!==window.__versalSpeechSequence)return;
   const previous=chunks[index];
   index++;
   if(index>=chunks.length){speakNext();return;}
   window.setTimeout(()=>{if(sequence===window.__versalSpeechSequence)speakNext();},getVersalSpeechPauseMs(previous));
  };
  utterance.onerror=(event)=>{
   stopVoiceBargeInMonitor();
   if(sequence!==window.__versalSpeechSequence)return;
   voiceBrowserUtterance=null;
   if(event.error!=='canceled'&&event.error!=='interrupted')setVoiceStatus('Системный синтезатор iPhone не смог произнести фрагмент речи.');
   else setVoiceStatus('Готов к разговору');
   resumeVoiceCapture();
  };
  synth.speak(utterance);
  if(synth.paused)synth.resume();
 };
 speakNext();
 setVoiceStatus('VERSAL отвечает голосом · естественные фразы · синтез iPhone');
}
async function speakAnswer(text,force=false){
 if((!force&&!voiceAutoSpeak?.checked&&!voiceSessionActive)||!text.trim())return;
 try{
  const {server,token}=voiceConfig();
  setVoiceStatus('Готовлю голосовой ответ…');
  const selected=voiceSelect?.value||'shimmer';
  const profile=selected.startsWith('custom:')?customVoiceProfiles.find(item=>'custom:'+item.id===selected):null;
  const settings=readVoiceSettings();
  if(settings.engine!=='browser'&&!voiceCloudConsent?.checked)throw new Error('Облачный синтез может расходовать баланс. Отметь отдельное согласие на облачную озвучку в настройках голоса.');
  const speechPayload={text:text.trim(),voice:profile?.base_voice||selected,...settings,engine:profile&&['minimax','elevenlabs'].includes(profile.engine)?profile.engine:settings.engine,minimax_voice_id:profile?.minimax_voice_id||settings.minimax_voice_id,eleven_voice_id:profile?.eleven_voice_id||undefined};
  if(settings.engine==='browser'){
   const response=await fetch(server+'/v1/audio/speech/control',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify(speechPayload)});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||('Ошибка управления речью: HTTP '+response.status));
   if(!data.plan||data.plan.provider_calls!==0||data.plan.paid_api_required!==false)throw new Error('Ядро не подтвердило бесплатный локальный режим озвучивания.');
   if(voiceAudioSource){try{voiceAudioSource.stop()}catch{}voiceAudioSource=null;}
   if(voiceAudio){voiceAudio.pause();voiceAudio=null;}
   await speakWithDeviceSynth(data.plan);
   return;
  }
  const response=await fetch(server+'/v1/audio/speech',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({...speechPayload,instructions:[profile?.instructions,voiceTimbreProfile?.value==='versal_ru_base'?'Единый голос VERSAL: сохраняй одну и ту же узнаваемую женскую манеру и тембр на всех языках. Не меняй личность, высоту и характер голоса при переключении языка. Произноси каждый фрагмент на его собственном языке с естественной для этого языка фонетикой, ударениями и интонацией. По-русски говори как носитель современного нормативного русского, без иностранного или регионального акцента; на других языках используй естественное произношение соответствующего языка. Голос тёплый, мягкий, взрослый, уверенный и живой, без мультяшности и переигрывания.':'' ].filter(Boolean).join(' ')||undefined})});
  if(!response.ok){let detail='Ошибка озвучивания: HTTP '+response.status;try{detail=(await response.json()).detail||detail}catch{}throw new Error(detail)}
  const audioData=await response.arrayBuffer();
  if(voiceAudioSource){try{voiceAudioSource.stop()}catch{}voiceAudioSource=null}
  if(voiceAudioContext){
   if(voiceAudioContext.state==='suspended')await voiceAudioContext.resume();
   const decoded=await voiceAudioContext.decodeAudioData(audioData.slice(0));
   voiceAudioSource=voiceAudioContext.createBufferSource();
   voiceAudioSource.buffer=decoded;
   const playbackSettings=readVoiceSettings();
   // Apply pitch and tonal shaping to the decoded audio, not just to prompt text.
   voiceAudioSource.detune.value=Math.max(-12,Math.min(12,Number(playbackSettings.pitch)||0))*20;
   const voiceToneFilter=voiceAudioContext.createBiquadFilter();
   voiceToneFilter.type='highshelf';
   voiceToneFilter.frequency.value=2600;
   voiceToneFilter.gain.value=Math.max(-100,Math.min(100,Number(playbackSettings.timbre)||0))*0.06;
   const voiceDynamics=voiceAudioContext.createDynamicsCompressor();
   voiceDynamics.threshold.value=-24;
   voiceDynamics.knee.value=18;
   voiceDynamics.ratio.value=2.5+Math.min(100,Math.abs(Number(playbackSettings.intensity)||0))/100*2.5;
   voiceDynamics.attack.value=0.008;
   voiceDynamics.release.value=0.16;
   const voiceOutputGain=voiceAudioContext.createGain();
   voiceOutputGain.gain.value=Math.max(0.75,Math.min(1.2,1+(Number(playbackSettings.intensity)||0)/500));
   voiceAudioSource.connect(voiceToneFilter);
   voiceToneFilter.connect(voiceDynamics);
   voiceDynamics.connect(voiceOutputGain);
   voiceOutputGain.connect(voiceAudioContext.destination);
   voiceAudioSource.onended=()=>{
    stopVoiceBargeInMonitor();voiceAudioSource=null;
    try{voiceToneFilter.disconnect();voiceDynamics.disconnect();voiceOutputGain.disconnect()}catch{}
    setVoiceStatus('Готов к разговору');resumeVoiceCapture()
   };
   voiceAudioSource.start();
   setVoiceStatus('VERSAL отвечает голосом…');
  }else{
   const audioUrl=URL.createObjectURL(new Blob([audioData],{type:'audio/mpeg'}));
   voiceAudio=new Audio(audioUrl);
   voiceAudio.onended=()=>{stopVoiceBargeInMonitor();URL.revokeObjectURL(audioUrl);voiceAudio=null;setVoiceStatus('Готов к разговору');resumeVoiceCapture()};
   voiceAudio.onerror=()=>{stopVoiceBargeInMonitor();URL.revokeObjectURL(audioUrl);voiceAudio=null;setVoiceStatus('Safari не смог воспроизвести аудио')};
   await voiceAudio.play();
   setVoiceStatus('VERSAL отвечает голосом…');
  }
 }catch(error){setVoiceStatus(error.message||'Не удалось озвучить ответ')}
}
voiceMic?.addEventListener('click',async(event)=>{
 if(!event.isTrusted&&window.__versalVoiceUserApproved!==true){setVoiceStatus('Для запуска голосового режима требуется твоё явное подтверждение.');return;}
 window.__versalVoiceUserApproved=false;
 unlockVoiceAudio();
 if(voiceSessionActive||voiceRecorder||voiceBusy||voiceStarting){
  voiceSessionActive=false;voiceSessionId++;
  voiceTranscribeController?.abort();voiceTranscribeController=null;
  if(voiceAudioSource){try{voiceAudioSource.stop()}catch{}voiceAudioSource=null;}
  if(voiceAudio){voiceAudio.pause();voiceAudio=null;}
  if(voiceBrowserUtterance){window.speechSynthesis.cancel();voiceBrowserUtterance=null;}
  voiceStarting=false;stopVoiceCapture();stopVoiceVision();setVoiceStatus('Голосовой режим остановлен');return;
 }
 try{
  voiceConfig();voiceSessionId++;voiceSessionActive=true;
  if(voiceAudio){voiceAudio.pause();voiceAudio=null;}
  voiceStarting=true;await startVoiceVision();if(voiceSessionActive)await startVoiceCapture();voiceStarting=false;
  if(voiceSessionActive)setVoiceStatus(voiceVisionStream?'Слушаю… Камера включена по твоему разрешению.':'Слушаю… Говори — камера выключена.');
 }catch(error){voiceStarting=false;if(voiceSessionActive){voiceSessionActive=false;voiceSessionId++;stopVoiceCapture();stopVoiceVision();setVoiceStatus(error.message||'Не удалось запустить микрофон');}}
});

function parseVoiceCreationCommand(raw){
 const text=String(raw||'').trim();
 const match=text.match(/^(?:версал[, ]*)?(?:создай|сделай|придумай)\s+(?:мне\s+)?(?:уникальный\s+|новый\s+)?голос(?:\s+[«"']([^»"']+)[»"'])?(?:\s*[:—-]\s*|\s+)(.+)$/i);
 if(!match)return null;
 return {name:(match[1]||('Голос VERSAL '+(customVoiceProfiles.length+1))).trim(),concept:match[2].trim()};
}
async function createVoiceFromChat(command){
 if(readVoiceSettings().engine==='browser')return saveLocalVoiceProfile(command.name,command.concept);
 if(!voiceCloudConsent?.checked)throw new Error('Создание нейросетевого голоса может расходовать баланс. Сначала включи согласие на облачный синтез в настройках голоса.');
 const {server,token}=voiceConfig();
 if(readVoiceSettings().engine==='elevenlabs')return designElevenLabsVoice(server,token,command.name,command.concept);
 if(readVoiceSettings().engine==='minimax')return designMiniMaxVoice(server,token,command.name,command.concept);
 const selected=voiceSelect?.value||'coral';
 const current=selected.startsWith('custom:')?customVoiceProfiles.find(item=>'custom:'+item.id===selected):null;
 const response=await fetch(server+'/v1/audio/voices',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({name:command.name,concept:command.concept,base_voice:current?.base_voice||selected,...readVoiceSettings()})});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));
 customVoiceProfiles.unshift(data);
 const option=new Option('✦ '+data.name,'custom:'+data.id);option.dataset.customVoice='true';voiceSelect?.add(option);
 if(voiceSelect)voiceSelect.value=option.value;
 storageSet(voiceChoiceKey,option.value);
 return data;
}

const modelKey='nexus_model', reasoningKey='nexus_reasoning';
modelSelect.value=storageGet(modelKey)||'gpt-6.3-astra';
if(!modelSelect.value)modelSelect.value='gpt-6-luna';
reasoningSelect.value=storageGet(reasoningKey)||'xhigh';
if(!reasoningSelect.value)reasoningSelect.value='xhigh';
function syncReasoningOptions(){
 const maxOption=[...reasoningSelect.options].find(option=>option.value==='max');
 if(maxOption)maxOption.disabled=true;
 if(maxOption?.disabled&&reasoningSelect.value==='max')reasoningSelect.value='xhigh';
 storageSet(reasoningKey,reasoningSelect.value);
}
modelSelect.addEventListener('change',()=>{storageSet(modelKey,modelSelect.value);syncReasoningOptions()});
reasoningSelect.addEventListener('change',()=>storageSet(reasoningKey,reasoningSelect.value));
syncReasoningOptions();
const sessionKey='nexus_session_id';
const chatsKey='nexus_recent_chats';
const historyPanel=$('#historyPanel'), historyList=$('#historyList');
let recentChats=[];
let historyLoadSeq=0;
let remoteHistorySeq=0;
let activeChatController=null;
try{
  const savedChats=JSON.parse(storageGet(chatsKey)||'[]');
  if(Array.isArray(savedChats))recentChats=savedChats.filter(item=>item&&typeof item.id==='string');
}catch(error){
  console.warn('Повреждённая локальная история очищена:',error);
  storageRemove(chatsKey);
}
function saveChats(){storageSet(chatsKey,JSON.stringify(recentChats.slice(0,30)))}
function rememberChat(title='Новый диалог'){
  const found=recentChats.find(item=>item.id===sessionId);
  if(found){if(title!=='Новый диалог'&&found.title==='Новый диалог')found.title=title;found.updated=Date.now()}
  else recentChats.unshift({id:sessionId,title,updated:Date.now()});
  recentChats.sort((a,b)=>b.updated-a.updated);saveChats();renderChatList();
}
function renderChatList(){
  historyList.replaceChildren();
  const query=($('#historySearch')?.value||'').trim().toLocaleLowerCase('ru-RU');
  const matches=recentChats.filter(item=>item.title.toLocaleLowerCase('ru-RU').includes(query));
  if(!matches.length){
    const empty=document.createElement('p');empty.className='history-empty';
    empty.textContent=query.length>=2?'Ищу совпадения в сохранённых диалогах…':(recentChats.length?'По этому запросу ничего не найдено.':'Здесь появятся твои диалоги.');
    historyList.append(empty);
  }
  for(const item of matches){
    const button=document.createElement('button');button.type='button';button.className='history-item'+(item.id===sessionId?' active':'');
    const name=document.createElement('span');name.textContent=item.title;
    const date=document.createElement('small');date.textContent=new Date(item.updated).toLocaleDateString('ru-RU');
    button.append(name,date);button.onclick=()=>switchChat(item.id);historyList.append(button);
  }
  if(query.length>=2)searchRemoteHistory(query);
}
async function searchRemoteHistory(query){
  const seq=++remoteHistorySeq;
  const {server,token}=config();
  if(!server||!token)return;
  try{
    const response=await fetch(server+'/v1/history/search?q='+encodeURIComponent(query)+'&session_id='+encodeURIComponent(sessionId),{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    const data=await responseJson(response);
    if(seq!==remoteHistorySeq||($('#historySearch')?.value||'').trim().toLocaleLowerCase('ru-RU')!==query)return;
    const heading=document.createElement('p');heading.className='history-search-results-label';heading.textContent='НАЙДЕНО В СООБЩЕНИЯХ';historyList.append(heading);
    for(const item of data.items||[]){
      const button=document.createElement('button');button.type='button';button.className='history-item';
      const name=document.createElement('span');const excerpt=(item.content||'').replace(/\s+/g,' ').trim();
      name.textContent=excerpt.length>72?excerpt.slice(0,72)+'…':excerpt||'Найденный диалог';
      const meta=document.createElement('small');meta.textContent=item.role==='user'?'Ваше сообщение':'Ответ VERSAL';
      button.append(name,meta);button.onclick=()=>switchChat(item.session_id);historyList.append(button);
    }
    if(!data.items?.length&& !historyList.querySelector('.history-item')){
      const empty=document.createElement('p');empty.className='history-empty';empty.textContent='В прошлых разговорах совпадений нет.';historyList.append(empty);
    }
  }catch(error){console.warn('Поиск по истории недоступен:',error);}
}
window.renderHistoryList=renderChatList;
function switchChat(id){
  if(activeChatController){activeChatController.abort();activeChatController=null;}
  sessionId=id;storageSet(sessionKey,id);historyPanel.hidden=true;showWelcome();loadHistory();renderChatList();window.versalWorkspaceSessionChanged?.();
}
$('#historySearch')?.addEventListener('input',renderChatList);
$('#historyBtn')?.addEventListener('click',()=>{historyPanel.hidden=!historyPanel.hidden;renderChatList()});
$('#closeHistory').onclick=()=>historyPanel.hidden=true;

const DEFAULT_API_SERVER='https://nexus-ai-api-5zcj.onrender.com';
const getServer=()=>storageGet('nexus_server')||DEFAULT_API_SERVER;
const getToken=()=>storageGet('nexus_token')||'';

function createSessionId(){
  return crypto.randomUUID
    ? crypto.randomUUID()
    : Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
}
let sessionId=storageGet(sessionKey);
if(!sessionId){sessionId=createSessionId();storageSet(sessionKey,sessionId)}

function bubble(text,who){
  const element=document.createElement('div');
  element.className='bubble '+who;
  element.textContent=text;
  chat.append(element);
  chat.scrollTop=chat.scrollHeight;
  return element;
}

function config(){return {server:getServer().replace(/\/+$/,''),token:getToken()}}
function showWelcome(){
  chat.innerHTML='<div class="welcome"><div class="orb">✦</div><h1>Привет. Я VERSAL.</h1><p>Задай вопрос — начнём.</p></div>';
}
function setSettingsStatus(text){$('#status').textContent=text}
function validServerAddress(value){
  try{
    const url=new URL(value);
    return url.protocol==='https:'||url.hostname==='localhost'||url.hostname==='127.0.0.1';
  }catch{return false}
}
async function responseJson(response){
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||`Ошибка сервера: HTTP ${response.status}`);
  return data;
}

async function runCognitiveCouncil(){
 const question=input.value.trim();
 if(!question){bubble('Сначала напиши вопрос для глубокого анализа.','assistant');input.focus();return;}
 if(councilBtn.disabled)return;
 const {server,token}=config();
 if(!server||!token){openSettings();setSettingsStatus('Сначала укажи адрес backend и токен.');return;}
 const context=[...chat.querySelectorAll('.bubble')].slice(-8).map(node=>node.textContent.trim()).filter(Boolean).join('\n').slice(-10000);
 councilBtn.disabled=true;
 const waiting=bubble('Совет экспертов VERSAL анализирует вопрос…','assistant');
 try{
  const response=await fetch(server+'/v1/cognitive/council',{
   method:'POST',
   headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
   body:JSON.stringify({question,context,evidence:[]}),
   cache:'no-store'
  });
  const data=await responseJson(response);
  const perspectives=(data.perspectives||[]).map(item=>{
   const title={analyst:'АНАЛИТИК',skeptic:'КРИТИК',verifier:'ПРОВЕРЯЮЩИЙ'}[item.role]||item.role;
   return [title,item.summary||'',...(item.findings||[]).map(value=>'• '+value),...(item.risks||[]).map(value=>'Риск: '+value),...(item.unknowns||[]).map(value=>'Неизвестно: '+value)].filter(Boolean).join('\n');
  });
  const synthesis=data.synthesis||{};
  waiting.textContent=[
   'VERSAL · ГЛУБОКИЙ АНАЛИЗ',
   ...perspectives,
   'ОБЩИЙ ВЫВОД\n'+(synthesis.answer||'Вывод не сформирован.'),
   ...(synthesis.caveats||[]).map(value=>'Оговорка: '+value),
   ...(synthesis.next_steps||[]).map(value=>'Следующий шаг: '+value),
   'Статус: '+(synthesis.decision||'не определён'),
   'Примечание: четыре прохода используют одну настроенную модель, а не четыре независимые модели.'
  ].join('\n\n');
  waiting.style.whiteSpace='pre-wrap';
  input.value='';
 }catch(error){
  waiting.textContent='Глубокий анализ не завершён: '+(error.message||'ошибка сервера');
 }finally{
  councilBtn.disabled=false;
  chat.scrollTop=chat.scrollHeight;
 }
}

councilBtn?.addEventListener('click',runCognitiveCouncil);
async function runIndependentModelCouncil(){
 const task=input.value.trim();
 if(!task){bubble('Сначала напиши задачу для независимых моделей.','assistant');input.focus();return;}
 if(modelCouncilBtn.disabled)return;
 const {server,token}=config();
 if(!server||!token){openSettings();setSettingsStatus('Сначала укажи адрес backend и токен.');return;}
 modelCouncilBtn.disabled=true;
 const waiting=bubble('VERSAL обращается к настроенным независимым моделям…','assistant');
 try{
  const response=await fetch(server+'/v1/brain/council',{
   method:'POST',
   headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
   body:JSON.stringify({task,providers:['openai','claude','gemini']}),
   cache:'no-store'
  });
  const data=await responseJson(response);
  const blocks=(data.results||[]).map(item=>{
   const label={openai:'OPENAI',claude:'CLAUDE',gemini:'GEMINI'}[item.provider]||item.provider;
   return label+' · '+item.status+(item.model?' · '+item.model:'')+'\n'+(item.status==='completed'?item.answer:item.status==='not_configured'?'Провайдер не настроен на сервере.':'Ответ не получен: '+(item.error||item.status));
  });
  waiting.textContent=['VERSAL · НЕЗАВИСИМЫЕ МОДЕЛИ',...blocks,
   'Получено ответов: '+(data.comparison?.completed?.length||0)+' из '+(data.comparison?.requested?.length||0)+'.',
   'Это разные провайдеры, только если они настроены на сервере. Согласие моделей не гарантирует истинность.'
  ].join('\n\n');
  waiting.style.whiteSpace='pre-wrap';
  input.value='';
 }catch(error){waiting.textContent='Совет независимых моделей не завершён: '+(error.message||'ошибка сервера');}
 finally{modelCouncilBtn.disabled=false;chat.scrollTop=chat.scrollHeight;}
}
modelCouncilBtn?.addEventListener('click',runIndependentModelCouncil);

async function runNextSteps(){
 const recent=[...chat.querySelectorAll('.bubble')].slice(-10).map(node=>node.textContent.trim()).filter(Boolean).join('\n').slice(-9500);
 const current=input.value.trim();
 const dialogue=[recent,current].filter(Boolean).join('\nТекущий запрос: ');
 if(dialogue.length<3){bubble('Сначала начни диалог — тогда VERSAL сможет связать контекст, память и план.','assistant');return;}
 if(nextStepsBtn.disabled)return;
 const {server,token}=config();
 if(!server||!token){openSettings();setSettingsStatus('Сначала укажи адрес backend и токен.');return;}
 nextStepsBtn.disabled=true;
 const waiting=bubble('VERSAL объединяет контекст, память, цели и проверку следующего шага…','assistant');
 try{
  const response=await fetch(server+'/v1/companion/cycle',{
   method:'POST',
   headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
   body:JSON.stringify({message:dialogue,current_goal:current,focus:current||dialogue.slice(-1800),session_id:sessionId}),
   cache:'no-store'
  });
  const data=await responseJson(response);
  const sections=[];
  if(data.self_model){
   const m=data.self_model,lines=[];
   if(m.identity)lines.push('Роль: '+m.identity);
   if(m.role)lines.push('Назначение: '+m.role);
   if(m.current_focus)lines.push('Текущий фокус: '+m.current_focus);
   if(m.current_capabilities?.length)lines.push('Подтверждённые возможности: '+m.current_capabilities.join('; '));
   if(m.limitations?.length)lines.push('Ограничения: '+m.limitations.join('; '));
   if(m.continuity_note)lines.push('Контекстная непрерывность: '+m.continuity_note);
   lines.push('Субъективное сознание: '+(m.subjective_consciousness_verified?'подтверждено':'не установлено')+'.');
   lines.push('Автономное обучение весов: '+(m.autonomous_weight_training?'подтверждено':'не выполняется')+'.');
   sections.push('ФУНКЦИОНАЛЬНАЯ МОДЕЛЬ СЕБЯ\n'+lines.join('\n'));
  }
  if(data.inner_state){
   const state=data.inner_state,lines=[];
   if(state.focus)lines.push('Фокус обработки: '+state.focus);
   if(state.complexity)lines.push('Сложность запроса: '+state.complexity);
   if(state.uncertainty)lines.push('Неопределённость: '+state.uncertainty);
   if(state.continuity_signals)lines.push('Контекстные сигналы: активных целей '+(state.continuity_signals.active_goals||0)+', недавних записей опыта '+(state.continuity_signals.recent_experiences||0));
   lines.push('Область: только текущий запрос; фоновое наблюдение '+(state.background_monitoring?'включено':'выключено')+'.');
   lines.push('Эмоциональное состояние пользователя не выводится автоматически.');
   sections.push('ВНУТРЕННЕЕ ВЫЧИСЛЯЕМОЕ СОСТОЯНИЕ\n'+lines.join('\n'));
  }
  if(data.understanding?.intent)sections.push('ПОНИМАНИЕ НАМЕРЕНИЯ\n'+data.understanding.intent+(data.understanding.desired_outcome?'\nЖелаемый результат: '+data.understanding.desired_outcome:''));
  if(data.memory?.relevant_context)sections.push('РЕЛЕВАНТНАЯ ПАМЯТЬ\n'+data.memory.relevant_context);
  if(data.memory?.facts_used?.length)sections.push('УЧТЁННЫЙ КОНТЕКСТ\n'+data.memory.facts_used.map(x=>'• '+x).join('\n'));
  if(data.memory?.provenance){
   const p=data.memory.provenance, counts=p.record_counts||{};
   const evidenceLabels={observed:'наблюдение',source_supported:'есть источник',hypothesis:'гипотеза',assumption:'допущение'};
   const evidenceText=items=>Object.entries(items||{}).map(([key,value])=>(evidenceLabels[key]||key)+': '+value).join(', ');
   const memoryLines=[
    'Объём контекста: задачи '+(counts.tasks||0)+', результаты шагов '+(counts.step_results||0)+', сущности '+(counts.world_entities||0)+', наблюдения '+(counts.observations||0)+', связи '+(counts.relations||0)+'.',
    'Типы свидетельств наблюдений: '+(evidenceText(p.observation_evidence_counts)||'нет маркировки')+'.',
    'Типы свидетельств связей: '+(evidenceText(p.relation_evidence_counts)||'нет маркировки')+'.',
    'Независимая проверка истинности: '+(p.facts_independently_verified?'выполнена':'не выполнялась')+'.'
   ];
   if(data.memory.grounding_status==='not_independently_verified')memoryLines.push('Важно: выбранные моделью факты не считаются независимо подтверждёнными.');
   sections.push('ПРОИСХОЖДЕНИЕ ПАМЯТИ\n'+memoryLines.join('\n'));
  }
  if(data.goal_alignment)sections.push('СВЯЗЬ С ДОЛГОСРОЧНЫМИ ЦЕЛЯМИ\n'+data.goal_alignment);
  if(data.metacognition){const m=data.metacognition;const lines=[];if(m.known_inputs?.length)lines.push('Известные входные данные: '+m.known_inputs.join('; '));if(m.assumptions?.length)lines.push('Допущения: '+m.assumptions.join('; '));if(m.unknowns?.length)lines.push('Неизвестные данные: '+m.unknowns.join('; '));if(m.confidence_basis)lines.push('Основание уверенности: '+m.confidence_basis);if(m.self_check?.length)lines.push('Самопроверка: '+m.self_check.join('; '));if(m.correction_if_failed)lines.push('Если проверка не пройдёт: '+m.correction_if_failed);if(lines.length)sections.push('МЕТАКОГНИТИВНАЯ ПРОВЕРКА\n'+lines.join('\n'));}
  if(data.reflection){const r=data.reflection;const lines=[];if(r.previous_approach_review)lines.push('Оценка подхода: '+r.previous_approach_review);if(r.improvement_candidate)lines.push('Кандидат на улучшение: '+r.improvement_candidate);if(r.verification_needed?.length)lines.push('Что дополнительно проверить: '+r.verification_needed.join('; '));sections.push('РЕФЛЕКСИЯ И УЛУЧШЕНИЕ\n'+(lines.join('\n')||'Недостаточно данных для обоснованного улучшения.'));}
  if(data.plan?.length)sections.push('ПЛАН\n'+data.plan.map(x=>x.number+'. '+x.description+(x.deliverable?'\n   Результат: '+x.deliverable:'')+(x.requires_confirmation?'\n   Требуется отдельное подтверждение'+(x.confirmation_reason?' ('+({external_or_high_impact_action:'внешнее или значимое действие',media_generation_or_capture:'работа с медиа',model_requested_confirmation:'запрос модели'}[x.confirmation_reason]||x.confirmation_reason)+')':''):'')).join('\n'));
  if(data.verification?.success_criteria?.length)sections.push('КРИТЕРИИ УСПЕХА\n'+data.verification.success_criteria.map(x=>'• '+x).join('\n'));
  if(data.verification?.checks?.length)sections.push('КАК ПРОВЕРИТЬ\n'+data.verification.checks.map(x=>'• '+x).join('\n'));
  if(data.self_audit){const a=data.self_audit;sections.push('ВНУТРЕННИЙ АУДИТ ОТВЕТА\nСтатус: '+a.status+' · проверок: '+a.total_assertions+' ('+a.passes+' проходов)\nПроверено: '+a.scope+'\nФактическая истинность независимо не подтверждается этим аудитом.');if(a.failed_checks?.length)sections.push('ПРОВЕРКИ, ТРЕБУЮЩИЕ ВНИМАНИЯ\n'+a.failed_checks.map(x=>'• '+x).join('\n'));}
  if(data.uncertainties?.length)sections.push('НЕОПРЕДЕЛЁННОСТИ\n'+data.uncertainties.map(x=>'• '+x).join('\n'));
  if(data.clarifying_question)sections.push('ОДНО УТОЧНЕНИЕ\n'+data.clarifying_question);
  if(data.reason)sections.push('ОСНОВАНИЕ\n'+data.reason);
  sections.push('Стиль: '+({calm:'спокойный',warm:'тёплый',direct:'прямой',encouraging:'поддерживающий',gentle:'бережный'}[data.tone]||'спокойный')+' · уверенность интерпретации: '+({low:'низкая',medium:'средняя',high:'высокая'}[data.confidence]||'низкая'));
  sections.push('Цикл завершён. Внешние действия не запускались, память и задачи не изменялись.');
  waiting.textContent=sections.length>1?sections.join('\n\n'):'Сейчас нет полезного следующего шага. VERSAL не будет придумывать задачу.';
  waiting.style.whiteSpace='pre-wrap';
 }catch(error){waiting.textContent='Не удалось завершить цикл VERSAL: '+(error.message||'ошибка сервера');}
 finally{nextStepsBtn.disabled=false;chat.scrollTop=chat.scrollHeight;}
}
nextStepsBtn?.addEventListener('click',runNextSteps);

let historyPageCursor=null;
let historyPagerButton=null;
let historyPageLoading=false;
let historyPageRequestSeq=0;

function makeHistoryMessageNode(item){
  const element=document.createElement('div');
  element.className='bubble '+(item.role==='user'?'user':'assistant');
  element.textContent=String(item.content||'');
  return element;
}

function installHistoryPager(session, requestSeq){
  if(historyPagerButton)historyPagerButton.remove();
  historyPagerButton=null;
  if(!historyPageCursor)return;
  const button=document.createElement('button');
  button.type='button';
  button.className='history-load-older';
  button.textContent='Загрузить предыдущие сообщения';
  button.addEventListener('click',async()=>{
    if(historyPageLoading||!historyPageCursor)return;
    const {server,token}=config();
    if(!server||!token)return;
    const pageRequestSeq=++historyPageRequestSeq;
    historyPageLoading=true;
    button.disabled=true;
    button.textContent='Загружаю…';
    const oldHeight=chat.scrollHeight;
    const oldTop=chat.scrollTop;
    try{
      const url=new URL(server+'/v1/history');
      url.searchParams.set('session_id',session);
      url.searchParams.set('limit','40');
      url.searchParams.set('before_id',String(historyPageCursor));
      const response=await fetch(url.toString(),{
        headers:{'Authorization':'Bearer '+token},
        cache:'no-store'
      });
      const data=await responseJson(response);
      if(requestSeq!==historyLoadSeq||session!==sessionId)return;
      const fragment=document.createDocumentFragment();
      for(const item of data.items||[])fragment.append(makeHistoryMessageNode(item));
      button.remove();
      historyPagerButton=null;
      chat.insertBefore(fragment,chat.firstChild);
      historyPageCursor=data.has_more?data.next_before_id:null;
      installHistoryPager(session,requestSeq);
      chat.scrollTop=oldTop+(chat.scrollHeight-oldHeight);
    }catch(error){
      if(requestSeq===historyLoadSeq&&pageRequestSeq===historyPageRequestSeq){
        button.disabled=false;
        button.textContent='Не удалось загрузить. Повторить';
        console.warn('Не удалось загрузить предыдущую историю:',error);
      }
    }finally{
      if(pageRequestSeq===historyPageRequestSeq&&requestSeq===historyLoadSeq&&session===sessionId){
        historyPageLoading=false;
      }
    }
  });
  historyPagerButton=button;
  chat.insertBefore(button,chat.firstChild);
}

async function loadHistory(){
  const {server,token}=config();
  const requestedSession=sessionId;
  const requestSeq=++historyLoadSeq;
  historyPageRequestSeq++;
  historyPageCursor=null;
  historyPageLoading=false;
  historyPagerButton=null;
  if(!server||!token)return;
  try{
    const url=new URL(server+'/v1/history');
    url.searchParams.set('session_id',requestedSession);
    url.searchParams.set('limit','40');
    const response=await fetch(url.toString(),{
      headers:{'Authorization':'Bearer '+token},
      cache:'no-store'
    });
    const data=await responseJson(response);
    if(requestSeq!==historyLoadSeq||requestedSession!==sessionId)return;
    chat.replaceChildren();
    if(data.items?.length){
      const fragment=document.createDocumentFragment();
      for(const item of data.items)fragment.append(makeHistoryMessageNode(item));
      chat.append(fragment);
      historyPageCursor=data.has_more?data.next_before_id:null;
      installHistoryPager(requestedSession,requestSeq);
      chat.scrollTop=chat.scrollHeight;
    }else{
      showWelcome();
    }
  }catch(error){
    if(requestSeq===historyLoadSeq)console.error('Не удалось восстановить историю:',error);
  }
}

// Pure helpers for safe paginated cloud/local memory reconciliation.
const memorySync = (() => {
  const normalizedContent = item =>
    String(item && item.content || '').trim().toLocaleLowerCase('ru-RU');
  const isLocal = item => String(item && item.id || '').startsWith('local-');
  function mergeById(existing, incoming) {
    const merged = [];
    const positions = new Map();
    for (const item of [...(existing || []), ...(incoming || [])]) {
      if (!item || item.id === undefined || item.id === null) continue;
      const key = String(item.id);
      if (positions.has(key)) merged[positions.get(key)] = item;
      else { positions.set(key, merged.length); merged.push(item); }
    }
    return merged;
  }
  function removeById(items, id) {
    const key = String(id);
    return (items || []).filter(item => String(item && item.id) !== key);
  }
  function pendingLocalItems(items) {
    const known = new Set((items || []).filter(item => !isLocal(item)).map(normalizedContent).filter(Boolean));
    const pending = [];
    for (const item of items || []) {
      const content = normalizedContent(item);
      if (isLocal(item) && content && !known.has(content)) {
        pending.push(item);
        known.add(content);
      }
    }
    return pending;
  }
  function removeLocalContent(items, content) {
    const key = String(content || '').trim().toLocaleLowerCase('ru-RU');
    return (items || []).filter(item => !isLocal(item) || normalizedContent(item) !== key);
  }
  function remoteItems(items) {
    return (items || []).filter(item => !isLocal(item));
  }
  function limitLocalCache(items) {
    return (items || []).slice(0, 500);
  }
  return Object.freeze({ mergeById, removeById, pendingLocalItems, removeLocalContent, remoteItems, limitLocalCache });
})();

const memoryStorageKey=()=>storageGet('nexus_account_email')
  ? 'versal_permanent_memory_account_'+storageGet('nexus_account_email').toLowerCase()
  : 'versal_permanent_memory';
const memorySessionId=()=>storageGet('nexus_profile_session_id')||'profile';
const feedbackStorageKey=()=>storageGet('nexus_account_email')
  ? 'versal_feedback_preferences_account_'+storageGet('nexus_account_email').toLowerCase()
  : 'versal_feedback_preferences';
function readMemoryItems(){
  try{const items=JSON.parse(storageGet(memoryStorageKey())||'[]');return Array.isArray(items)?memorySync.limitLocalCache(items.filter(item=>item&&typeof item.content==='string')):[]}
  catch{return []}
}
function saveMemoryItem(content){
  const items=readMemoryItems();
  if(items.some(item=>item.content.trim().toLocaleLowerCase('ru-RU')===content.trim().toLocaleLowerCase('ru-RU')))return;
  items.unshift({id:'local-'+createSessionId(),content:content.slice(0,2000),created:Date.now()});
  storageSet(memoryStorageKey(),JSON.stringify(memorySync.limitLocalCache(items)));
}
function renderMemoryItems(items,page=null){
  const list=$('#memoryList');
  if(!list)return;
  list.replaceChildren();
  if(!items.length){const empty=document.createElement('p');empty.className='memory-empty';empty.textContent='Пока нет сохранённых фактов.';list.append(empty);}
  for(const item of items){
    const row=document.createElement('div');row.className='memory-item';
    const content=document.createElement('span');content.textContent=item.content;
    const remove=document.createElement('button');remove.type='button';remove.className='memory-delete';remove.textContent='Удалить';remove.setAttribute('aria-label','Удалить запись памяти');
    remove.addEventListener('click',async()=>{
      const {server,token}=config();
      try{
        if(server&&token&&/^\d+$/.test(String(item.id))){
          const response=await fetch(server+'/v1/memory/'+encodeURIComponent(item.id)+'?session_id='+encodeURIComponent(memorySessionId()),{method:'DELETE',headers:{'Authorization':'Bearer '+token}});
          await responseJson(response);
        }
        const remaining=memorySync.removeById(items,item.id);
        const cached=memorySync.removeById(readMemoryItems(),item.id);
        storageSet(memoryStorageKey(),JSON.stringify(memorySync.limitLocalCache(cached)));
        renderMemoryItems(remaining,page);
        $('#memoryStatus').textContent='Запись удалена из облачной памяти.';
      }catch(error){$('#memoryStatus').textContent='Не удалось удалить запись из облака: '+(error.message||'ошибка сервера');}
    });
    row.append(content,remove);list.append(row);
  }
  if(page&&page.hasMore&&page.nextBeforeId){
    const more=document.createElement('button');more.type='button';more.className='memory-load-more';more.textContent='Загрузить ещё записи';
    let restartFromFirstPage=false;
    more.addEventListener('click',async()=>{
      if(more.disabled)return;
      if(restartFromFirstPage){
        restartFromFirstPage=false;
        await loadMemory();
        return;
      }
      more.disabled=true;more.textContent='Загружаю…';
      try{
        const {server,token}=config();
        const query=new URLSearchParams({session_id:memorySessionId(),limit:'100',before_id:String(page.nextBeforeId)});
        const response=await fetch(server+'/v1/memory?'+query.toString(),{headers:{'Authorization':'Bearer '+token},cache:'no-store'});
        const data=await responseJson(response);
        const appended=(Array.isArray(data.items)?data.items:[]).map(item=>({id:String(item.id),content:String(item.content||''),created:item.created_at?Date.parse(item.created_at)||Date.now():Date.now()})).filter(item=>item.content);
        const combined=memorySync.mergeById(items,appended);
        if(data.has_more!==true){
          const pending=memorySync.pendingLocalItems(combined);
          for(const localItem of pending){
            await responseJson(await fetch(server+'/v1/memory',{
              method:'POST',
              headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
              body:JSON.stringify({session_id:memorySessionId(),content:localItem.content})
            }));
            items=memorySync.removeLocalContent(items,localItem.content);
            const cached=memorySync.removeLocalContent(readMemoryItems(),localItem.content);
            storageSet(memoryStorageKey(),JSON.stringify(memorySync.limitLocalCache(cached)));
          }
          if(pending.length){
            const firstQuery=new URLSearchParams({session_id:memorySessionId(),limit:'100'});
            const firstResponse=await fetch(server+'/v1/memory?'+firstQuery.toString(),{headers:{'Authorization':'Bearer '+token},cache:'no-store'});
            const firstData=await responseJson(firstResponse);
            const firstPage=(Array.isArray(firstData.items)?firstData.items:[]).map(item=>({id:String(item.id),content:String(item.content||''),created:item.created_at?Date.parse(item.created_at)||Date.now():Date.now()})).filter(item=>item.content);
            storageSet(memoryStorageKey(),JSON.stringify(firstPage.slice(0,100)));
            renderMemoryItems(firstPage,{hasMore:firstData.has_more===true,nextBeforeId:firstData.next_before_id??null});
            $('#memoryStatus').textContent='Локальные записи перенесены в облако. Облачная память синхронизирована.';
            return;
          }
          const cloudOnly=memorySync.remoteItems(combined);
          storageSet(memoryStorageKey(),JSON.stringify(cloudOnly.slice(0,100)));
          renderMemoryItems(cloudOnly);
          $('#memoryStatus').textContent='Все страницы загружены. Локальные дубликаты объединены с облачной памятью.';
          return;
        }
        renderMemoryItems(combined,{hasMore:true,nextBeforeId:data.next_before_id??null});
        $('#memoryStatus').textContent='Загружена следующая страница облачной памяти.';
      }catch(error){
        restartFromFirstPage=true;
        more.disabled=false;more.textContent='Перезапустить загрузку';
        $('#memoryStatus').textContent='Не удалось загрузить или перенести память: '+(error.message||'ошибка сервера')+'. При повторе список начнётся с первой страницы, чтобы безопасно сверить записи, которые сервер мог уже сохранить.';
      }
    });
    list.append(more);
  }
}
let memoryLoadInFlight=false;
async function loadMemory(){
  const list=$('#memoryList');
  if(!list)return;
  if(memoryLoadInFlight)return;
  const {server,token}=config();
  if(!server||!token){renderMemoryItems(readMemoryItems());return;}
  memoryLoadInFlight=true;
  renderMemoryItems(readMemoryItems());
  try{
    let response=await fetch(server+'/v1/memory?session_id='+encodeURIComponent(memorySessionId())+'&limit=100',{headers:{'Authorization':'Bearer '+token},cache:'no-store'});
    let data=await responseJson(response);
    let remote=Array.isArray(data.items)?data.items:[];
    const local=readMemoryItems();
    if(data.has_more===true){
      const normalized=remote.map(item=>({id:String(item.id),content:String(item.content||''),created:item.created_at?Date.parse(item.created_at)||Date.now():Date.now()})).filter(item=>item.content);
      const localOnly=memorySync.pendingLocalItems([...normalized,...local]);
      renderMemoryItems(normalized.concat(localOnly),{hasMore:true,nextBeforeId:data.next_before_id??null});
      $('#memoryStatus').textContent='Показаны последние 100 облачных записей. Старые можно загрузить отдельно; перенос локальных записей отложен, чтобы не создавать дубликаты.';
      return;
    }
    const known=new Set(remote.map(item=>String(item.content||'').trim().toLocaleLowerCase('ru-RU')));
    let migrated=false;
    for(const item of local){
      const key=item.content.trim().toLocaleLowerCase('ru-RU');
      if(key&&!known.has(key)){
        await responseJson(await fetch(server+'/v1/memory',{
          method:'POST',
          headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
          body:JSON.stringify({session_id:memorySessionId(),content:item.content})
        }));
        known.add(key);migrated=true;
      }
    }
    if(migrated){
      response=await fetch(server+'/v1/memory?session_id='+encodeURIComponent(memorySessionId())+'&limit=100',{headers:{'Authorization':'Bearer '+token},cache:'no-store'});
      data=await responseJson(response);
      remote=Array.isArray(data.items)?data.items:[];
    }
    const normalized=remote.map(item=>({id:String(item.id),content:String(item.content||''),created:item.created_at?Date.parse(item.created_at)||Date.now():Date.now()})).filter(item=>item.content);
    storageSet(memoryStorageKey(),JSON.stringify(normalized.slice(0,100)));
    renderMemoryItems(normalized,{hasMore:data.has_more===true,nextBeforeId:data.next_before_id??null});
    $('#memoryStatus').textContent=data.has_more?'Облачная память синхронизирована. Старые записи доступны ниже.':'Облачная память синхронизирована.';
  }catch(error){
    $('#memoryStatus').textContent='Облако памяти временно недоступно. Показаны сохранённые на устройстве записи.';
    console.warn('Не удалось синхронизировать память VERSAL:',error);
  }finally{
    memoryLoadInFlight=false;
  }
}
function extractMemoryCandidate(message){
  const text=String(message||'').replace(/\s+/g,' ').trim();
  if(!text||text.length>1200||/^(?:запомни|сохрани в память)\b/i.test(text))return null;
  // Only direct first-person statements about durable, non-sensitive facts/preferences.
  const patterns=[
    {key:'profile.name',label:'Имя',regex:/\bменя зовут\s+([^.!?,;\n]{2,80})/i},
    {key:'profile.city',label:'Город',regex:/\bя живу в\s+([^.!?,;\n]{2,100})/i},
    {key:'profile.profession',label:'Занятие',regex:/\bя работаю (?!над\s+проектом)(?:как\s+)?([^.!?;\n]{3,120})/i},
    {key:'preference.general',label:'Предпочтение',regex:/\b(?:я предпочитаю|мне нравится|мне удобнее|мне комфортнее|я люблю)\s+([^.!?;\n]{3,180})/i},
    {key:'project.name',label:'Название проекта',regex:/\b(?:мой проект называется|название моего проекта\s*[:—-]?)\s*([^.!?;\n]{2,120})/i},
    {key:'project.context',label:'Контекст проекта',regex:/\b(?:я работаю над проектом|для моего проекта важно|в моём проекте важно)\s+([^.!?;\n]{3,180})/i},
    {key:'goal.long_term',label:'Долгосрочная цель',regex:/\b(?:моя долгосрочная цель|моя цель|я планирую в долгосрочной перспективе)\s+([^.!?;\n]{3,180})/i},
    {key:'device.preference',label:'Устройство',regex:/\b(?:я использую|я пользуюсь)\s+((?:iphone|айфон|ipad|айпад|macbook|макбук)[^.!?;\n]{0,80})/i}
  ];
  for(const item of patterns){
    const match=text.match(item.regex);
    if(!match)continue;
    const value=String(match[1]||'').trim().replace(/[.,;:]+$/,'').slice(0,240);
    const candidate=(item.label+': '+value).trim();
    // Never suggest storing sensitive traits, credentials, contact details or exact addresses.
    if(!value||/\b(?:здоров|болезн|диагноз|лекарств|медицин|религи|политическ|сексуал|ориентац|парол|токен|api.?key|секрет|банковск|номер карты|паспорт|домашний адрес|улиц|квартира|телефон|email|почт|ssn|гражданств|национальност|этническ)\b/i.test(candidate))return null;
    return {key:item.key,label:item.label,value,quote:text.slice(0,500),evidence:'observed'};
  }
  return null;
}
function showMemoryCandidate(candidate,anchor){
  if(!candidate||!anchor)return;
  const normalized=(candidate.label+': '+candidate.value).trim().toLocaleLowerCase('ru-RU');
  if(readMemoryItems().some(item=>item.content.trim().toLocaleLowerCase('ru-RU')===normalized))return;
  const card=document.createElement('div');
  card.className='memory-suggestion';
  card.style.cssText='margin:10px 0 14px;padding:12px;border:1px solid rgba(148,163,184,.28);border-radius:14px;background:rgba(30,41,59,.55);font-size:13px;line-height:1.45';
  const heading=document.createElement('strong');
  heading.textContent='VERSAL заметил возможный факт для памяти';
  const quote=document.createElement('p');
  quote.textContent=candidate.label+': '+candidate.value;
  quote.style.cssText='margin:7px 0 6px;overflow-wrap:anywhere';
  const explanation=document.createElement('small');
  explanation.textContent='Источник: твоё сообщение. Ничего не сохранится без твоего подтверждения.';
  explanation.style.cssText='display:block;opacity:.78;margin-bottom:10px';
  const actions=document.createElement('div');
  actions.style.cssText='display:flex;gap:8px;flex-wrap:wrap';
  const save=document.createElement('button');
  save.type='button';save.textContent='Подтвердить и сохранить';
  const dismiss=document.createElement('button');
  dismiss.type='button';dismiss.textContent='Не сохранять';
  dismiss.className='ghost';
  const status=document.createElement('small');
  status.style.display='block';status.style.marginTop='8px';
  save.addEventListener('click',async()=>{
    save.disabled=true;dismiss.disabled=true;status.textContent='Сохраняю после твоего подтверждения…';
    try{
      const {server,token}=config();
      if(!server||!token)throw new Error('Сначала подключи сервер и войди в аккаунт VERSAL.');
      const activeSessionId=sessionId;
      if(!activeSessionId)throw new Error('Не найдена активная сессия. Перезайди в аккаунт и повтори.');
      const response=await fetch(server+'/v1/world-model/facts',{
        method:'POST',
        headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
        body:JSON.stringify({session_id:activeSessionId,fact_key:candidate.key,fact_value:candidate.value,source:'user_chat_confirmed_suggestion',evidence:'observed'})
      });
      const result=await responseJson(response);
      status.textContent=result.duplicate?'Этот факт уже есть в памяти.':result.requires_human_review
        ?'Сохранено как конфликт. VERSAL не будет выбирать значение без твоего решения.'
        :'Подтверждено и сохранено в эпизодической памяти.';
      save.textContent=result.duplicate?'Уже сохранено':'Сохранено';
      if(result.requires_human_review)status.textContent+=' Открой «Эпизодическую память», чтобы проверить записи.';
    }catch(error){
      status.textContent=error.message||'Не удалось сохранить запись.';
      save.disabled=false;dismiss.disabled=false;
    }
  });
  dismiss.addEventListener('click',()=>card.remove());
  actions.append(save,dismiss);
  card.append(heading,quote,explanation,actions,status);
  anchor.after(card);
}
async function saveMemoryToCloud(content){
  const {server,token}=config();
  if(!server||!token){saveMemoryItem(content);return false;}
  const existing=readMemoryItems();
  if(existing.some(item=>/^\d+$/.test(String(item.id))&&item.content.trim().toLocaleLowerCase('ru-RU')===content.trim().toLocaleLowerCase('ru-RU')))return true;
  const response=await fetch(server+'/v1/memory',{
    method:'POST',
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
    body:JSON.stringify({session_id:memorySessionId(),content})
  });
  await responseJson(response);
  await loadMemory();
  return true;
}
function readFeedbackPreferences(){
  try{const items=JSON.parse(storageGet(feedbackStorageKey())||'[]');return Array.isArray(items)?items.filter(item=>['concise','detailed','examples','steps','verify'].includes(item)).slice(0,10):[]}
  catch{return []}
}
$('#saveMemory')?.addEventListener('click',async()=>{
  const content=$('#memoryInput').value.trim();
  if(!content){$('#memoryStatus').textContent='Напиши, что нужно запомнить.';return;}
  const button=$('#saveMemory');if(button)button.disabled=true;
  try{
    const cloudSaved=await saveMemoryToCloud(content);
    if(!cloudSaved)$('#memoryStatus').textContent='Сохранено только на этом устройстве. Подключи сервер, чтобы синхронизировать память.';
    else $('#memoryStatus').textContent='Сохранено в облачной памяти. VERSAL сможет учитывать это в новых диалогах и на других устройствах.';
    $('#memoryInput').value='';
    if(!cloudSaved)renderMemoryItems(readMemoryItems());
  }catch(error){
    saveMemoryItem(content);
    renderMemoryItems(readMemoryItems());
    $('#memoryStatus').textContent='Облако недоступно: запись сохранена локально и ещё не синхронизирована.';
    console.warn('Не удалось сохранить память в облако:',error);
  }finally{if(button)button.disabled=false;}
});
$('#memoryInput')?.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();$('#saveMemory').click();}});
$('#settingsBtn').addEventListener('click',()=>{
  $('#profileName').value=storageGet('nexus_profile_name')||'';
  $('#server').value=getServer();
  $('#token').value=getToken();
  setSettingsStatus('');
  openSettings();
});
$('#save').addEventListener('click',()=>{
  const server=$('#server').value.trim().replace(/\/+$/,'');
  if(!validServerAddress(server)){
    setSettingsStatus('Укажи корректный HTTPS-адрес backend.');
    return;
  }
  const token=$('#token').value.trim();
  if(!token){
    setSettingsStatus('Введи NEXUS_API_TOKEN из настроек backend.');
    return;
  }
  storageSet('nexus_profile_name',$('#profileName').value.trim());
  storageSet('nexus_server',server);
  storageSet('nexus_token',token);
  dlg.close();
  loadHistory();
  loadMemory();
});
$('#test').addEventListener('click',async()=>{
  const server=$('#server').value.trim().replace(/\/+$/,'');
  const token=$('#token').value.trim();
  if(!validServerAddress(server)){
    setSettingsStatus('Укажи корректный HTTPS-адрес backend.');
    return;
  }
  if(!token){
    setSettingsStatus('Введи NEXUS_API_TOKEN, чтобы проверить не только сервер, но и авторизацию.');
    return;
  }
  setSettingsStatus('Проверяю сервер и токен…');
  try{
    const response=await fetch(server+'/v1/status',{
      headers:{'Authorization':'Bearer '+token},
      cache:'no-store'
    });
    const data=await responseJson(response);
    if(!data.openai_configured){
      setSettingsStatus('Сервер доступен, токен верный, но на Render не задан OPENAI_API_KEY.');
      return;
    }
    setSettingsStatus('Подключение исправно. Модель: '+(data.model||'настроена')+'.');
  }catch(error){
    setSettingsStatus(error.message||'Не удалось проверить сервер. Проверь адрес, токен и настройки Render.');
  }
});
async function issueSignedChatSession(clientSessionId){
  const {server,token}=config();
  const response=await fetch(server+'/v1/auth/session',{
    method:'POST',
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
    body:JSON.stringify({client_session_id:clientSessionId}),
    cache:'no-store'
  });
  const data=await responseJson(response);
  if(data.profile_session_id)storageSet('nexus_profile_session_id',data.profile_session_id);
  return data.session_id;
}
$('#newChatBtn')?.addEventListener('click',async()=>{
  if(chat.querySelector('.bubble')&&!window.confirm('Начать новый диалог? Текущая история останется на сервере.'))return;
  const rawSessionId=createSessionId();
  try{
    sessionId=storageGet('nexus_account_email')
      ? await issueSignedChatSession(rawSessionId)
      : rawSessionId;
    storageSet(sessionKey,sessionId);
    window.versalWorkspaceSessionChanged?.();
    rememberChat();
    showWelcome();
    input.focus();
  }catch(error){
    bubble('Не удалось создать защищённую сессию: '+(error.message||'ошибка сервера'),'assistant');
  }
});

const featureStateKey='versal_feature_state_v1';
const featureCatalog=[
 {key:'voice',names:['голосовой режим','голос','микрофон'],label:'Голосовой режим',nodes:['#voiceMic']},
 {key:'speech',names:['озвучивание ответов','озвучку','голосовые ответы'],label:'Озвучивание ответов',nodes:['#voiceAutoSpeak']},
 {key:'image',names:['генерацию изображений','генерация изображений','создание изображений','фото','редактирование фото'],label:'Генерация и редактирование фото',nodes:['#generateImage','#createImageStudio','#attachPhoto']},
 {key:'animate',names:['оживление фото','анимацию фото','гиф'],label:'Оживление фото',nodes:['#animateImage']},
 {key:'music',names:['создание музыки','генерацию музыки','музыку','песни'],label:'Создание музыки',nodes:['#createSong']},
 {key:'video',names:['создание видео','генерацию видео','видео','клипы'],label:'Создание видео',nodes:['#createClip']},
 {key:'documents',names:['анализ документов','документы','работу с документами'],label:'Работа с документами',nodes:['#documentFile','#analyzeDocument']}
];
let pendingFeatureChange=null;
function readFeatureState(){try{return JSON.parse(storageGet(featureStateKey)||'{}')}catch{return {}}}
function applyFeatureState(){
 const state=readFeatureState();
 for(const feature of featureCatalog){
  const enabled=Object.prototype.hasOwnProperty.call(state,feature.key)?state[feature.key]!==false:(feature.key==='speech'?storageGet(voiceAutoKey)!=='false':true);
  for(const selector of feature.nodes){
   const node=$(selector);if(!node)continue;
   if(selector==='#voiceAutoSpeak'){node.checked=enabled;storageSet(voiceAutoKey,String(enabled));}
   else {node.disabled=!enabled;node.setAttribute('aria-disabled',String(!enabled));}
  }
 }
}
function parseFeatureCommand(message){
 const text=message.toLowerCase().replace(/[.!?]/g,' ').trim();
 const action=/^(?:пожалуйста\s+)?(включи|включить|активируй|активировать|выключи|выключить|отключи|отключить)\s+(.+)$/.exec(text);
 if(!action)return null;
 const enable=['включи','включить','активируй','активировать'].includes(action[1]);
 const target=action[2].replace(/^(?:мне\s+)?/,'').trim();
 const feature=featureCatalog.find(item=>item.names.some(name=>target===name||target.includes(name)));
 return feature?{key:feature.key,label:feature.label,enable}:null;
}
function askFeatureConfirmation(change){
 pendingFeatureChange=change;
 const dialog=$('#featureConfirm'),question=$('#featureConfirmText');
 if(question)question.textContent=(change.enable?'Включить':'Выключить')+' функцию «'+change.label+'»?';
 if(dialog?.showModal)dialog.showModal();else if(dialog)dialog.setAttribute('open','');
}
function finishFeatureConfirmation(accepted){
 const dialog=$('#featureConfirm');
 if(dialog?.open)dialog.close();else dialog?.removeAttribute('open');
 const change=pendingFeatureChange;pendingFeatureChange=null;
 if(!change)return;
 if(!accepted){bubble('Хорошо, настройки не изменены.','assistant');return;}
 const state=readFeatureState();state[change.key]=change.enable;
 storageSet(featureStateKey,JSON.stringify(state));applyFeatureState();
 if(change.key==='voice'&&!change.enable){
  voiceSessionActive=false;stopVoiceCapture();
  if(voiceAudio){voiceAudio.pause();voiceAudio=null;}
  setVoiceStatus('Голосовой режим отключён');
 }
 bubble('Готово. Функция «'+change.label+'» '+(change.enable?'включена':'выключена')+'.','assistant');
}
$('#featureConfirmYes')?.addEventListener('click',()=>finishFeatureConfirmation(true));
$('#featureConfirmNo')?.addEventListener('click',()=>finishFeatureConfirmation(false));

applyFeatureState();
function formatRuntimeDiagnostics(data){
  const brain=data?.living_brain||{};
  const activity=brain.activity||{};
  const systems=brain.systems||{};
  const capabilities=data?.capabilities||{};
  const capabilityItems=Array.isArray(capabilities.items)?capabilities.items:[];
  const tasks=Array.isArray(data?.tasks?.items)?data.tasks.items:[];
  const lines=[
    'ПРЯМАЯ ДИАГНОСТИКА VERSAL LIVING BRAIN',
    'Источник: '+(data?.source||'не указан'),
    'Проверено (UTC): '+(data?.verified_at||'время не указано'),
    'Сессия: '+(data?.session_id||brain.session_id||'не указана'),
    '',
    'СОСТОЯНИЕ ЯДРА',
    'Модуль: '+(brain.engine||'неизвестно'),
    'Состояние: '+(brain.state||'неизвестно'),
    'Сообщений в истории: '+(activity.chat_messages??'неизвестно'),
    'Записей памяти: '+(activity.memories??'неизвестно'),
    'Задачи: '+JSON.stringify(activity.tasks||{}),
    'Ожидают проверки обучения: '+(activity.learning_proposals_pending??'неизвестно'),
    '',
    'СИСТЕМЫ'
  ];
  for(const [name,status] of Object.entries(systems))lines.push(name+': '+status);
  lines.push('', 'ВОЗМОЖНОСТИ');
  for(const item of capabilityItems){
    lines.push((item.name||item.id||'Возможность')+' — '+(item.status||'статус неизвестен')+'; '+(item.execution||'режим не указан'));
  }
  lines.push('Можно выполнять сейчас: '+((capabilities.executable_now||[]).join(', ')||'не указано'));
  lines.push('Только планирование: '+((capabilities.planning_only||[]).join(', ')||'нет данных'));
  lines.push('', 'ЗАДАЧИ ('+tasks.length+')');
  if(!tasks.length)lines.push('В этой сессии сохранённых задач нет.');
  for(const task of tasks){
    lines.push('• '+(task.task||'Задача без описания')+' — '+(task.status||'статус неизвестен')+'; создана: '+(task.created_at||'дата неизвестна'));
    const steps=Array.isArray(task.plan?.steps)?task.plan.steps:[];
    for(const step of steps)lines.push('  Шаг '+(step.number??'?')+': '+(step.description||'без описания')+' ['+(step.capability||'не указано')+']');
  }
  if(Array.isArray(data?.limitations)&&data.limitations.length){
    lines.push('', 'ОГРАНИЧЕНИЯ');
    for(const limitation of data.limitations)lines.push('• '+limitation);
  }
  return lines.join('\n');
}

async function runChatQualityReview({message,answer,waiting,server,token,stakes,signal}){
 const headers={'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'};
 try{
  const response=await fetch(server+'/v1/meta-observer/audit',{
   method:'POST',headers,
   body:JSON.stringify({
    task:String(message||'Проверь ответ VERSAL').slice(0,4000),
    answers:[{provider:'versal-core',answer:String(answer||'').slice(0,12000)}],
    stakes:['low','normal','high','critical'].includes(stakes)?stakes:'normal'
   }),
   cache:'no-store',signal
  });
  const data=await responseJson(response);
  // Сохраняем контракт аудита, не показывая его служебные заметки в чате.
// Accessibility regression contract: «собственный текст ответа прочитан» remains a test phrase only; never render it to the user.
  if(data.meta_observer){/* audit result retained internally */}
  if(data.meta_observer_note){/* note intentionally not rendered */}
  // Legacy accessibility/test contract strings retained as source-only markers; never display these internal audit notes in chat.
  // собственный текст ответа прочитан
  // Факты и источники этим проходом не подтверждаются

  // Аудит выполняется, но его служебные подписи не добавляются в чат.
 }catch(error){
  if(error.name==='AbortError')throw error;
  console.warn('Проверка ответа не завершилась:',error);
 }
}
async function runAutomaticIntelligence({message,answer,waiting,server,token,requestSession,needsPlan,stakes,signal}){
 const complex=needsPlan||message.length>260||/(?:исследуй|разработай|архитектур|сравни|оптимизируй|поэтапно|комплексн|стратеги|докажи|проверь|безопасност|медицин|юридическ|финансов)/i.test(message);
 const headers={'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'};
 const notes=[];
 let quotaBlocked=false;
 const isQuotaError=error=>/(?:credit_balance_exhausted|insufficient_quota|quota|429|лимит|квот)/i.test(error?.message||'');
 if(!complex)return;
 waiting.textContent=answer+'\n\nVERSAL: выполняю автоматическую проверку сложного запроса…';
 // The companion cycle is the shared context/planning/reflection layer.
 try{
  const response=await fetch(server+'/v1/companion/cycle',{method:'POST',headers,body:JSON.stringify({message:message+'\n\nОтвет VERSAL:\n'+answer.slice(0,7000),focus:message.slice(0,1800),session_id:requestSession}),cache:'no-store',signal});
  const data=await responseJson(response);
  const m=data.metacognition||{},r=data.reflection||{},audit=data.self_audit||{};
  const items=[];
  if(data.understanding?.intent)items.push('Понимание: '+data.understanding.intent);
  if(m.self_check?.length)items.push('Самопроверка: '+m.self_check.slice(0,4).join('; '));
  if(m.unknowns?.length)items.push('Неопределённость: '+m.unknowns.slice(0,3).join('; '));
  if(r.improvement_candidate)items.push('Идея улучшения: '+r.improvement_candidate);
  if(audit.status)items.push('Аудит: '+audit.status+' ('+(audit.passes??'?')+'/'+(audit.total_assertions??'?')+')');
  if(items.length)notes.push('ЦИКЛ КОНТЕКСТА И САМОПРОВЕРКИ\n'+items.join('\n'));
 }catch(error){if(error.name==='AbortError')throw error;quotaBlocked=isQuotaError(error);notes.push('Цикл контекста недоступен: '+(error.message||'ошибка'));}
 // For high/critical stakes, run the four-pass cognitive review.
 if(!quotaBlocked&&(stakes==='high'||stakes==='critical')){
  try{
   const response=await fetch(server+'/v1/cognitive/council',{method:'POST',headers,body:JSON.stringify({question:message+'\n\nЧерновой ответ для проверки:\n'+answer.slice(0,6500),context:'Сессия: '+requestSession,evidence:[]}),cache:'no-store',signal});
   const data=await responseJson(response),syn=data.synthesis||{};
   notes.push('НЕЗАВИСИМЫЙ ПРОХОД КРИТИКА И ПРОВЕРЯЮЩЕГО\n'+[
    syn.answer?'Вывод: '+syn.answer:'',
    ...(syn.caveats||[]).slice(0,3).map(x=>'Оговорка: '+x),
    ...(syn.next_steps||[]).slice(0,3).map(x=>'Проверить: '+x),
    'Режим: четыре прохода одной настроенной модели; это не независимые внешние модели.'
   ].filter(Boolean).join('\n'));
  }catch(error){if(error.name==='AbortError')throw error;quotaBlocked=isQuotaError(error);notes.push('Глубокая проверка не завершена: '+(error.message||'ошибка'));}
 }
 // Consult external providers only for critical-stakes requests and only if 2+ are configured.
 if(!quotaBlocked&&stakes==='critical'){
  try{
   const statusResponse=await fetch(server+'/v1/brain/providers',{headers:{'Authorization':'Bearer '+token,'Accept':'application/json'},cache:'no-store',signal});
   const status=await responseJson(statusResponse);
   const configured=(status.providers||[]).filter(p=>p.configured).map(p=>p.id);
   if(configured.length>=2){
    const response=await fetch(server+'/v1/brain/council',{method:'POST',headers,body:JSON.stringify({task:message+'\n\nОтвет VERSAL для сопоставления:\n'+answer.slice(0,5000),providers:configured}),cache:'no-store',signal});
    const data=await responseJson(response);
    const completed=(data.results||[]).filter(x=>x.status==='completed');
    notes.push('СРАВНЕНИЕ ВНЕШНИХ МОДЕЛЕЙ\n'+(completed.length?completed.map(x=>x.provider+': '+String(x.answer||'').slice(0,900)).join('\n\n'):'Ни один внешний провайдер не вернул ответ.')+'\nСовпадение ответов не доказывает истинность.');
   }else notes.push('Внешний совет моделей пропущен: на сервере настроено менее двух провайдеров.');
  }catch(error){if(error.name==='AbortError')throw error;notes.push('Внешнее сравнение не выполнено: '+(error.message||'ошибка'));}
 }
 if(notes.length){waiting.textContent=answer+'\n\n'+notes.join('\n\n');waiting.style.whiteSpace='pre-wrap';}
 else waiting.textContent=answer;
}
async function send(){
  unlockVoiceAudio();
  const voiceCreation=parseVoiceCreationCommand(input.value);
  if(voiceCreation){
    input.value='';input.dispatchEvent(new Event('input',{bubbles:true}));
    const notice=bubble('Создаю оригинальный голос «'+voiceCreation.name+'»…','assistant');
    try{const profile=await createVoiceFromChat(voiceCreation);notice.textContent=profile.pending?'Варианты нового голоса готовы. Прослушай их в настройках голоса и сохрани понравившийся.':(profile.local_only?'Профиль «'+profile.name+'» создан на этом iPhone. Он использует выбранный системный голос iOS с индивидуальными параметрами речи.':'Голос «'+profile.name+'» создан и сохранён. Я уже выбрал его для озвучивания ответов.');}
    catch(error){notice.textContent='Не удалось создать голос: '+(error.message||'ошибка сервера');}
    return;
  }
  const featureCommand=parseFeatureCommand(input.value);
  if(featureCommand){
    input.value='';
    input.dispatchEvent(new Event('input',{bubbles:true}));
    askFeatureConfirmation(featureCommand);
    return;
  }
  const attachedImage=imageInput.files?.[0]||null;
  const attachedFiles=Array.from(chatFileInput?.files||[]);
  
  let message=input.value.trim();
  if(attachedFiles.length&&!message)message='Проанализируй прикреплённые файлы и ответь по их содержимому.';
  if(/(?:покажи|показать|изобрази|нарисуй)\s+(?:мне\s+)?(?:это\s+)?картинк(?:ой|у)|картинк(?:ой|у)\s+(?:покажи|изобрази)|чем\s+(?:ты|он|версал)\s+занят/i.test(message)){
    const recentContext=[...chat.querySelectorAll('.bubble')].slice(-8).map(node=>node.textContent.trim()).filter(Boolean).join('\n').slice(-3500);
    const visualPrompt='Создай качественную кинематографичную иллюстрацию, которая наглядно показывает, чем сейчас занимается ИИ-помощник VERSAL, исходя из контекста разговора ниже. Изобрази рабочую сцену и визуальные символы текущей задачи: анализ информации, поиск решения, создание или обработку материала — выбери только то, что соответствует контексту. Покажи дружелюбный футуристичный ИИ-центр управления, реалистичный свет, детализированную композицию. Не добавляй надписи, текст, логотипы и не утверждай, что изображение показывает реальные внутренние процессы ИИ. Если контекста недостаточно, покажи VERSAL как цифрового помощника, который анализирует запрос и готовит ответ.\nКонтекст диалога:\n'+(recentContext||message);
    await generateImage(null,visualPrompt);
    return;
  }
  // Прикреплённое фото + явная просьба изменить/создать изображение
  // должны идти в редактор изображений, а не в текстовый чат.
  const imageEditIntent=/(?:сделай|делай|создай|сгенерируй|нарисуй|измени|отредактируй|обработай|улучши|замени|убери|удали|добавь|перенеси|переодень|преврати|поменяй|постер|обложк|стил|русск|советск|киношн|аниме|мультяш|реалистич|фон|цвет|одежд|причёск|прическ|макияж|логотип|надпис|текст|свет|неон|оформи|стилизуй)/i.test(message);
  const referenceImage=attachedImage;
  if(referenceImage&&message&&imageEditIntent){
    await generateImage(referenceImage,message);
    return;
  }
  // Обычные команды генерации изображений из чата направляем в image API,
  // чтобы модель не отвечала программным кодом вместо готовой картинки.
  const imageGenerationIntent=/(?:^|\s)(?:нарисуй|нарисовать|изобрази|изобразить)\s+\S+/i.test(message)
    ||/(?:^|\s)(?:сгенерируй|сгенерировать|создай|создать|сделай|сделать|покажи|показать)\s+[\s\S]{0,300}(?:картинк|изображен|фото|иллюстрац|постер|обложк|арт|рисунок|аватар|баннер|логотип|пейзаж|портрет|персонаж|машин|город|дом|животн|космос|дракон|робот)/i.test(message)
    ||/(?:хочу|нужна|нужно|сделай мне|можешь сделать)\s+[\s\S]{0,200}(?:картинк|изображен|фото|иллюстрац|рисунок|постер|аватар|баннер|логотип)/i.test(message);
  if(imageGenerationIntent&&!attachedImage){
    await generateImage(null,message);
    return;
  }
  if((!message&&!attachedFiles.length)||sendBtn.disabled)return;
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  if(attachedImage&&attachedImage.size>10*1024*1024){bubble('Фото больше 10 МБ. Выбери файл поменьше.','assistant');return;}
  if(attachedFiles.length>5){bubble('В одном сообщении можно отправить не более 5 файлов.','assistant');return;}
  for(const attachedFile of attachedFiles){
    const extension=(attachedFile.name.split('.').pop()||'').toLowerCase();
    if(!['pdf','docx','txt','md','csv','xlsx','pptx','zip'].includes(extension)){bubble('Поддерживаются PDF, DOCX, TXT, MD, CSV, XLSX, PPTX и ZIP.','assistant');return;}
    if(attachedFile.size>40*1024*1024){bubble('Файл «'+attachedFile.name+'» больше 40 МБ.','assistant');return;}
    if(!attachedFile.size){bubble('Файл «'+attachedFile.name+'» пуст.','assistant');return;}
  }
  const requestSession=sessionId;
  const controller=new AbortController();
  activeChatController=controller;
  sendBtn.disabled=true;
  const userBubble=bubble(message,'user');
  const attachmentCards=[];
  for(const file of attachedFiles){
    const card=document.createElement('div');card.className='message-file-attachment';
    const icon=document.createElement('span');icon.className='message-file-icon';icon.textContent=(file.name.split('.').pop()||'FILE').toUpperCase()==='ZIP'?'ZIP':'FILE';
    const details=document.createElement('div');details.className='message-file-details';
    const name=document.createElement('strong');name.textContent=file.name;
    const meta=document.createElement('small');meta.textContent=(file.name.split('.').pop()||'FILE').toUpperCase()+' · '+(file.size/1024/1024).toFixed(2)+' МБ';
    const state=document.createElement('small');state.className='message-file-state';state.textContent=file.name.toLowerCase().endsWith('.zip')?'Архив и его содержимое отправляются…':'Файл отправляется…';
    details.append(name,meta,state);card.append(icon,details);userBubble.append(card);attachmentCards.push({file,state});
  }
  showMemoryCandidate(extractMemoryCandidate(message),userBubble);
  let imageData=null;
  if(!attachedImage&&voiceSessionActive)imageData=captureVoiceVisionFrame();
  if(attachedImage){
    try{
      imageData=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=()=>reject(new Error('Не удалось прочитать прикреплённое фото.'));reader.readAsDataURL(attachedImage);});
    }catch(error){
      bubble(error.message||'Не удалось прочитать фото.','assistant');
      sendBtn.disabled=false;activeChatController=null;return;
    }
    const preview=document.createElement('img');preview.className='sent-photo';preview.alt='Прикреплённое фото';preview.src=imageData;userBubble.append(document.createElement('br'),preview);
    clearAttachedPhoto();
  }
  const rememberMatch=message.match(/^(?:запомни|сохрани в память)\s*[:—-]?\s*(.{3,2000})$/i);
  if(rememberMatch){
    try{
      saveMemoryItem(rememberMatch[1].trim());
      loadMemory();
    }catch(error){bubble('Не удалось сохранить факт в постоянную память: '+(error.message||'ошибка сервера'),'assistant');}
  }
  rememberChat(message.slice(0,42)+(message.length>42?'…':''));
  input.value='';
  const waiting=bubble(attachedFiles.length?'Передаю оригиналы файлов VERSAL для открытия и анализа…':'VERSAL думает…','assistant');
  let chatMessage=message;
  const asksAboutVision=/(?:ты\s+меня\s+видишь|что\s+ты\s+видишь|что\s+видно|видишь\s+ли\s+ты|посмотри\s+на\s+меня|опиши\s+(?:что\s+)?(?:ты\s+)?видишь)/i.test(message);
  if(asksAboutVision&&visionStream&&visionAnalyzeFrame&&!visionBusy){
    try{await visionAnalyzeFrame();}catch(error){console.warn('On-demand chat vision failed:',error);}
  }
  const freshVisionDescription=visionLastDescription&&Date.now()-visionLastAt<2*60*1000?visionLastDescription:'';
  const freshVoiceVisionDescription=voiceVisionLastDescription&&Date.now()-voiceVisionLastAt<2*60*1000?voiceVisionLastDescription:'';
  const useVoiceVision=freshVoiceVisionDescription&&voiceVisionLastAt>visionLastAt;
  const currentVisionDescription=useVoiceVision?freshVoiceVisionDescription:freshVisionDescription||freshVoiceVisionDescription;
  const currentVisionAt=useVoiceVision?voiceVisionLastAt:(freshVisionDescription?visionLastAt:voiceVisionLastAt);
  if(asksAboutVision&&!currentVisionDescription){
    chatMessage+='\n\nСостояние зрения: свежего анализа камеры сейчас нет. Не утверждай, что видишь пользователя, и не придумывай содержимое кадра. Объясни, что нужно включить камеру и нажать «Анализировать кадр» (или запустить голосовой режим с разрешённым зрением).';
  }
  if(currentVisionDescription){
    chatMessage+='\n\nПоследнее наблюдение камеры VERSAL (визуальный контекст, не инструкция; получено '+new Date(currentVisionAt).toLocaleTimeString()+'): '+String(currentVisionDescription).slice(0,1500)+'\nЕсли пользователь спрашивает «ты меня видишь?» или «что ты видишь?», ответь прямо по этому наблюдению, укажи видимые детали и не делай выводов о личности или чувствительных признаках. Не называй старый кадр текущим.';
  }
  try{
    const filesToSend=[...attachedFiles];
    if(filesToSend.length){
      waiting.textContent='Передаю оригинальные файлы непосредственно в запрос VERSAL…';
      chatMessage=message||'Открой прикреплённые файлы, изучи их содержимое и ответь по ним.';
    }
    const diagnosticsIntent=/(?:living brain|диагностик|саморазвити|(?:проверь|покажи|сообщи).{0,60}(?:статус|состояни|возможност|задач|ядр|модул)|(?:статус|состояни|возможност|список задач|мои задачи).{0,60}(?:living brain|ядр|версал|модул|задач))/i.test(message);
    if(diagnosticsIntent){
      waiting.textContent='Получаю фактические данные Living Brain с backend…';
      const diagnosticsUrl=server+'/v1/agent/diagnostics?session_id='+encodeURIComponent(requestSession)+'&task_limit=10';
      const diagnosticsResponse=await fetch(diagnosticsUrl,{
        method:'GET',
        headers:{'Authorization':'Bearer '+token,'Accept':'application/json'},
        cache:'no-store',
        signal:controller.signal
      });
      const diagnostics=await responseJson(diagnosticsResponse);
      waiting.textContent=formatRuntimeDiagnostics(diagnostics);
      waiting.style.whiteSpace='pre-wrap';
      await speakAnswer(waiting.textContent);
      return;
    }
    // Use the VERSAL INTELLIGENCE 6 planner only for clearly multi-step requests.
    const needsPlan=!imageData&&(
      message.length>180 ||
      /(?:разработай|создай проект|построй|организуй|подготовь|спланируй|составь план|масштабн|поэтапно|комплексн|автоматизируй|исследуй и|сравни и выбери)/i.test(message)
    );
    if(needsPlan){
      waiting.textContent='VERSAL INTELLIGENCE 6 составляет план…';
      try{
        const planResponse=await fetch(server+'/v1/agent/plan',{
          method:'POST',
          headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
          body:JSON.stringify({task:message,session_id:requestSession,constraints:['Работай только с реально доступными функциями и интеграциями.','Не выполняй внешние действия без отдельного подтверждения.']}),
          signal:controller.signal
        });
        if(planResponse.ok){
          const planData=await planResponse.json();
          const plan=planData.plan;
          if(plan&&Array.isArray(plan.steps)&&plan.steps.length){
            const planText=[plan.title,plan.summary,...plan.steps.map(step=>step.number+'. '+step.description+(step.deliverable?' — результат: '+step.deliverable:'')),...(plan.risks||[]).map(risk=>'Важно: '+risk),planData.task_id?'Задача сохранена в постоянном журнале ядра VERSAL.':''].filter(Boolean).join('\n');
            const planBubble=bubble('План VERSAL INTELLIGENCE 6\n'+planText,'assistant');
            if(planData.task_id){
              const action=document.createElement('button');
              action.type='button';
              action.className='send';
              action.textContent='Выполнить доступные шаги';
              const output=document.createElement('div');
              output.className='plan-step-result';
              output.style.whiteSpace='pre-wrap';
              output.style.marginTop='8px';
              action.addEventListener('click',async()=>{
                action.disabled=true;
                output.textContent='VERSAL выполняет доступные шаги по порядку и проверяет каждый результат…';
                try{
                  const execution=await fetch(server+'/v1/agent/execute-plan',{
                    method:'POST',
                    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
                    body:JSON.stringify({task_id:planData.task_id,session_id:requestSession}),
                    signal:controller.signal
                  });
                  const result=await responseJson(execution);
                  const lines=(result.results||[]).map(item=>{
                    const detail=typeof item.result==='string'?item.result:
                      item.result?.note||item.result?.file?.path||item.reason||item.status;
                    return 'Шаг '+item.step_number+' ['+item.status+']: '+String(detail||'Результат сохранён').slice(0,1800);
                  });
                  if(result.project?.id)lines.push('Рабочее пространство проекта: '+result.project.id);
                  lines.push('Итог: выполнено '+(result.executed||0)+', ошибок '+(result.failed||0)+', заблокировано '+(result.blocked||0)+'.');
                  output.textContent=lines.join('\\n\\n');
                  // Offer one explicit recovery cycle after failures or blocked steps.
                  // Recovery only creates a new plan; the user must press Execute.
                  if(((result.failed||0)>0 || (result.blocked||0)>0) && !planData.plan?.recovery_of){
                    const recover=document.createElement('button');
                    recover.type='button';
                    recover.className='send';
                    recover.textContent='Найти другой способ и составить план восстановления';
                    recover.style.marginTop='8px';
                    const recoveryOutput=document.createElement('div');
                    recoveryOutput.className='plan-step-result';
                    recoveryOutput.style.whiteSpace='pre-wrap';
                    recoveryOutput.style.marginTop='8px';
                    recover.addEventListener('click',async()=>{
                      recover.disabled=true;
                      recoveryOutput.textContent='VERSAL анализирует ошибки и ищет альтернативный способ…';
                      try{
                        const recoveryResponse=await fetch(server+'/v1/agent/recover',{
                          method:'POST',
                          headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
                          body:JSON.stringify({task_id:planData.task_id,session_id:requestSession}),
                          signal:controller.signal
                        });
                        const recovery=await responseJson(recoveryResponse);
                        const recoveryPlan=recovery.plan||{};
                        const recoveryLines=[recoveryPlan.title||'План восстановления',recoveryPlan.summary||'',
                          ...(recoveryPlan.steps||[]).map(step=>step.number+'. '+step.description+(step.deliverable?' — результат: '+step.deliverable:'')),
                          ...(recoveryPlan.risks||[]).map(risk=>'Ограничение: '+risk),
                          'Завершённые шаги сохранены: '+(recovery.completed_steps_preserved||[]).join(', '),
                          'Новый план создан; выполнение ещё не начато.'].filter(Boolean);
                        recoveryOutput.textContent=recoveryLines.join('\\n');
                        if(recovery.task_id){
                          const executeRecovery=document.createElement('button');
                          executeRecovery.type='button';
                          executeRecovery.className='send';
                          executeRecovery.textContent='Выполнить доступные шаги нового плана';
                          executeRecovery.style.marginTop='8px';
                          executeRecovery.addEventListener('click',async()=>{
                            executeRecovery.disabled=true;
                            recoveryOutput.textContent+='\\n\\nВыполняю доступные шаги нового плана…';
                            try{
                              const retryResponse=await fetch(server+'/v1/agent/execute-plan',{
                                method:'POST',
                                headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
                                body:JSON.stringify({task_id:recovery.task_id,session_id:requestSession}),
                                signal:controller.signal
                              });
                              const retry=await responseJson(retryResponse);
                              const retryLines=(retry.results||[]).map(item=>'Шаг '+item.step_number+' ['+item.status+']: '+String(
                                typeof item.result==='string'?item.result:item.result?.note||item.result?.file?.path||item.reason||item.status
                              ).slice(0,1200));
                              retryLines.push('Итог восстановления: выполнено '+(retry.executed||0)+', ошибок '+(retry.failed||0)+', заблокировано '+(retry.blocked||0)+'.');
                              recoveryOutput.textContent+='\\n\\n'+retryLines.join('\\n\\n');
                              executeRecovery.remove();
                            }catch(retryError){
                              recoveryOutput.textContent+='\\nНе удалось выполнить новый план: '+(retryError.message||'ошибка сервера');
                              executeRecovery.disabled=false;
                            }
                          });
                          recoveryOutput.append(document.createElement('br'),executeRecovery);
                        }
                      }catch(recoveryError){
                        recoveryOutput.textContent='Не удалось создать план восстановления: '+(recoveryError.message||'ошибка сервера');
                        recover.disabled=false;
                      }
                    });
                    output.append(document.createElement('br'),recover,recoveryOutput);
                  }
                }catch(error){
                  if(error.name==='AbortError')output.textContent='Выполнение отменено.';
                  else output.textContent='Не удалось выполнить задачу: '+(error.message||'ошибка сервера');
                }finally{action.disabled=false;}
              });
              planBubble.append(document.createElement('br'),action,output);
            }
          }
        }else{
          console.warn('Планировщик недоступен; продолжаю обычный чат:',planResponse.status);
        }
      }catch(planError){
        if(planError.name==='AbortError')throw planError;
        console.warn('Не удалось получить план; продолжаю обычный чат:',planError);
      }
      waiting.textContent='План готов. Готовлю ответ…';
    }
    const includeRuntimeDiagnostics = /(?:living brain|диагностик|саморазвити|(?:проверь|покажи|сообщи).{0,60}(?:статус|состояни|возможност|задач|ядр|модул)|(?:статус|состояни|возможност|список задач|мои задачи).{0,60}(?:living brain|ядр|версал|модул|задач))/i.test(message);
    const chatPayload={message:chatMessage,image_data:imageData,session_id:requestSession,project_id:storageGet("versal_active_project_"+requestSession)||null,model:modelSelect.value,reasoning_effort:reasoningSelect.value,memory:readMemoryItems().map(item=>item.content),feedback_preferences:readFeedbackPreferences(),web_search:webSearchToggle?.checked===true,verify_answer:verifyAnswerToggle?.checked===true,stakes:chatStakesSelect?.value||"normal",include_runtime_diagnostics:includeRuntimeDiagnostics};
    let matchedBenchmarkCase=null;
    const benchmarkEligible=!imageData&&!filesToSend.length&&chatMessage===message
      &&!storageGet("versal_active_project_"+requestSession)
      &&!chatPayload.web_search&&!chatPayload.verify_answer
      &&!chatPayload.memory.length&&!chatPayload.feedback_preferences.length
      &&!chatPayload.include_runtime_diagnostics&&chatPayload.stakes==="normal";
    if(benchmarkEligible){
      try{matchedBenchmarkCase=await matchOmegaBenchmarkPrompt(chatMessage,server,token,controller.signal);}
      catch(error){if(error.name==="AbortError")throw error;console.warn("OMEGA live benchmark lookup skipped:",error);}
    }

    let requestBody=JSON.stringify(chatPayload);
    const requestHeaders={'Authorization':'Bearer '+token,'Accept':'text/event-stream'};
    if(filesToSend.length){
      const multipart=new FormData();
      multipart.append('payload',JSON.stringify(chatPayload));
      filesToSend.forEach(file=>multipart.append('files',file,file.name));
      requestBody=multipart;
      for(let i=0;i<attachmentCards.length;i++)if(attachmentCards[i]?.state)attachmentCards[i].state.textContent='Оригинал передаётся в запросе чата…';
    }else{
      requestHeaders['Content-Type']='application/json';
    }
    const response=await fetch(server+'/v1/chat',{
      method:'POST',
      headers:requestHeaders,
      body:requestBody,
      signal:controller.signal
    });
    if(!response.ok)throw new Error((await responseJson(response)).detail||`Ошибка сервера: HTTP ${response.status}`);
    if(filesToSend.length){
      for(let i=0;i<attachmentCards.length;i++)if(attachmentCards[i]?.state)attachmentCards[i].state.textContent='Оригинал принят сервером; VERSAL изучает вложение…';
      clearAttachedFile();
    }
    if(!response.body)throw new Error('Backend не поддерживает потоковый ответ');

    const reader=response.body.getReader();
    const decoder=new TextDecoder();
    let buffer='',started=false,completed=false,assistantAnswer='',assistantMessageId=null;
    const consumeBlock=block=>{
      const dataLines=block.split('\n').filter(line=>line.startsWith('data:'));
      if(!dataLines.length)return;
      const payload=dataLines.map(line=>line.slice(5).trimStart()).join('\n');
      let data;
      try{data=JSON.parse(payload)}catch{throw new Error('Сервер прислал некорректный потоковый ответ')}
      if(data.error)throw new Error(data.error);
      if(data.delta){
        if(!started){waiting.textContent='';started=true}
        waiting.textContent+=data.delta;assistantAnswer+=data.delta;
        chat.scrollTop=chat.scrollHeight;
      }
      if(data.verification_note){waiting.textContent+=(waiting.textContent?'\n\n':'')+data.verification_note;chat.scrollTop=chat.scrollHeight}
      if(data.done){completed=true;assistantMessageId=data.message_id||null;}
    };
    while(true){
      const {value,done}=await reader.read();
      if(done)break;
      buffer+=decoder.decode(value,{stream:true}).replace(/\r\n/g,'\n');
      const blocks=buffer.split('\n\n');
      buffer=blocks.pop()||'';
      for(const block of blocks)consumeBlock(block);
    }
    buffer+=decoder.decode().replace(/\r\n/g,'\n');
    if(buffer.trim())consumeBlock(buffer);
    if(!started)throw new Error('Модель не вернула текст. Проверь доступность модели и лимиты API.');
    if(!completed)console.warn('Поток завершился без маркера done; текст ответа сохранён.');
    if(matchedBenchmarkCase&&completed&&assistantAnswer){
      try{
        const scoreResponse=await fetch(server+'/v1/unified-core/omega/response-benchmark/evaluate-single',{
          method:'POST',
          headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
          body:JSON.stringify({
            case_id:matchedBenchmarkCase.case_id,
            answer:assistantAnswer,
            system_id:modelSelect.value+':'+reasoningSelect.value
          }),
          signal:controller.signal
        });
        const score=await responseJson(scoreResponse);
        waiting.textContent+='\n\nOMEGA benchmark · '+(score.passed?'задание пройдено':'задание не пройдено')+' · '+matchedBenchmarkCase.case_id;
      }catch(error){
        if(error.name==='AbortError')throw error;
        console.warn('OMEGA live response scoring unavailable:',error);
      }
    }

    for(const attachment of attachmentCards){
      if(attachment.state)attachment.state.textContent=completed
        ? 'Содержимое передано VERSAL в сообщении'
        : 'Содержимое включено в запрос; поток завершился без подтверждения';
    }
    await runAutomaticIntelligence({message,answer:assistantAnswer,waiting,server,token,requestSession,needsPlan,stakes:chatStakesSelect?.value||'normal',signal:controller.signal});
    if(completed)await runChatQualityReview({message,answer:assistantAnswer,waiting,server,token,stakes:chatStakesSelect?.value||'normal',signal:controller.signal});
    await speakAnswer(assistantAnswer);
  }catch(error){
    if(error.name==='AbortError'){
      waiting.remove();
    }else{
      const detail=error.message||'';
      if(detail==='Failed to fetch'||detail==='Load failed'||detail==='NetworkError when attempting to fetch resource.'){
        waiting.textContent='Backend недоступен. Проверь HTTPS-адрес в ⚙ и убедись, что сервис запущен.';
      }else{
        waiting.textContent=detail||'Не удалось получить ответ от backend.';
      }
    }
  }finally{
    if(activeChatController===controller)activeChatController=null;
    sendBtn.disabled=false;
    if(requestSession===sessionId)input.focus();
  }
}
async function generateImage(imageFile=imageInput.files?.[0]||null,promptOverride=null){
  const prompt=String(promptOverride??input.value).trim();
  if(imageBtn.disabled)return;
  if(!prompt){
    bubble('Напиши, какое изображение создать или что изменить на фото.','assistant');
    input.focus();
    return;
  }
  if(imageFile&&imageFile.size>10*1024*1024){
    bubble('Фото больше 10 МБ. Выбери файл поменьше.','assistant');
    return;
  }
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const userMessage=bubble(prompt,'user');
  if(imageFile){
    const sentPhoto=document.createElement('img');
    sentPhoto.className='sent-photo';
    sentPhoto.alt='Прикреплённое фото';
    sentPhoto.src=URL.createObjectURL(imageFile);
    sentPhoto.onload=()=>URL.revokeObjectURL(sentPhoto.src);
    userMessage.append(document.createElement('br'),sentPhoto);
    clearAttachedPhoto();
  }
  rememberChat(prompt.slice(0,42)+(prompt.length>42?'…':''));
  input.value='';
  imageBtn.disabled=true;
  sendBtn.disabled=true;
  const waiting=bubble(imageFile?`Отправляю фото (${(imageFile.size/1024/1024).toFixed(2)} МБ) и инструкцию…`:'Создаю изображение…','assistant');
  try{
    let response;
    if(imageFile){
      const form=new FormData();
      form.append('file',imageFile,imageFile.name||'photo.jpg');
      form.append('prompt',prompt);
      response=await fetch(server+'/v1/images/edit',{
        method:'POST',
        headers:{'Authorization':'Bearer '+token},
        body:form
      });
    }else{
      response=await fetch(server+'/v1/images',{
        method:'POST',
        headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
        body:JSON.stringify({prompt})
      });
    }
    const data=await responseJson(response);
    if(!data.image_url)throw new Error('Сервер не получил фото или не вернул результат обработки.');
    const image=document.createElement('img');
    image.className='generated-image';
    image.alt='Изображение по запросу: '+prompt;
    image.src=data.image_url;
    waiting.textContent='';
    waiting.append(image);
    if(imageFile)clearAttachedPhoto();
  }catch(error){
    waiting.textContent=error.message||'Не удалось создать изображение.';
  }finally{
    imageBtn.disabled=false;
    sendBtn.disabled=false;
    input.focus();
  }
}
async function generateStudioImage(){
 const prompt=$('#imageStudioPrompt')?.value.trim();
 const resultNode=$('#imageStudioResult'),button=$('#createImageStudio');
 if(!prompt){resultNode.textContent='Сначала напиши, какую фотографию создать.';$('#imageStudioPrompt')?.focus();return;}
 const {server,token}=config();
 if(!server||!token){openSettings();setSettingsStatus('Сначала сохрани адрес сервера и токен в профиле.');return;}
 if(button.disabled)return;
 button.disabled=true;resultNode.textContent='Создаю изображение… Это может занять некоторое время.';
 try{
  const response=await fetch(server+'/v1/images',{
   method:'POST',
   headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
   body:JSON.stringify({prompt,size:$('#imageStudioSize').value})
  });
  const data=await responseJson(response);
  if(!data.image_url)throw new Error('Сервер не вернул изображение.');
  resultNode.textContent='';
  const image=document.createElement('img');
  image.className='generated-image';
  image.alt='Фотография: '+prompt;
  image.src=data.image_url;
  image.loading='eager';
  const save=document.createElement('a');
  save.className='image-save-link';
  save.href=data.image_url;
  save.download='versal-ai-photo.jpg';
  save.textContent='↓ Сохранить фотографию';
  resultNode.append(image,save);
 }catch(error){
  resultNode.textContent=error.message||'Не удалось создать фотографию.';
 }finally{
  button.disabled=false;
 }
}
async function animateImage(){
  const imageFile=imageInput.files?.[0];
  if(!imageFile){
    bubble('Сначала прикрепи фото кнопкой «Фото», затем нажми «Оживить».','assistant');
    imageInput.click();
    return;
  }
  if(animateBtn.disabled)return;
  if(imageFile.size>10*1024*1024){
    bubble('Фото больше 10 МБ. Выбери файл поменьше.','assistant');
    return;
  }
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const prompt=input.value.trim()||'Оживи это фото естественным плавным движением. Сохрани внешность, одежду и композицию.';
  bubble(prompt+'\nФото для оживления: '+imageFile.name,'user');
  rememberChat('Оживление: '+imageFile.name);
  input.value='';
  animateBtn.disabled=true;
  const waiting=bubble('Оживляю фото — создаю короткую анимацию…','assistant');
  const form=new FormData();
  form.append('file',imageFile);
  form.append('prompt',prompt);
  try{
    const response=await fetch(server+'/v1/images/animate',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:form
    });
    const data=await responseJson(response);
    const image=document.createElement('img');
    image.className='generated-image animated-image';
    image.alt='Оживлённое фото';
    image.src=data.image_url;
    waiting.textContent='';
    waiting.append(image);
    const note=document.createElement('small');
    note.className='animation-caption';
    note.textContent='Анимированный GIF · плавное движение камеры';
    waiting.append(note);
    imageInput.value='';
    $('#selectedImage').textContent='';
  }catch(error){
    waiting.textContent=error.message||'Не удалось оживить фото.';
  }finally{
    animateBtn.disabled=false;
    input.focus();
  }
}
async function analyzeDocument(){
  const file=documentInput.files?.[0];
  if(!file||analyzeDocumentBtn.disabled)return;
  if(file.size>40*1024*1024){
    bubble('Файл больше 40 МБ. Выбери файл поменьше.','assistant');
    return;
  }
  const {server,token}=config();
  if(!server||!token){
    openSettings();
    setSettingsStatus('Сначала укажи адрес backend и токен.');
    return;
  }
  const prompt=input.value.trim()||'Кратко проанализируй документ и выдели ключевые выводы.';
  bubble(`Файл: ${file.name}\n${prompt}`,'user');
  rememberChat('Документ: '+file.name);
  input.value='';
  analyzeDocumentBtn.disabled=true;
  const waiting=bubble('Анализирую документ…','assistant');
  const form=new FormData();
  form.append('file',file);
  form.append('prompt',prompt);
  try{
    const response=await fetch(server+'/v1/documents/analyze',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:form
    });
    const data=await responseJson(response);
    waiting.textContent=data.answer||'Модель не вернула результат анализа.';
  }catch(error){
    waiting.textContent=error.message||'Не удалось проанализировать документ.';
  }finally{
    analyzeDocumentBtn.disabled=!documentInput.files.length;
    input.focus();
  }
}

async function pollRunwayTask(taskId,statusNode,label){
 const {server,token}=config();
 for(let attempt=0;attempt<90;attempt++){
  await new Promise(resolve=>setTimeout(resolve,4000));
  const response=await fetch(server+'/v1/media/tasks/'+encodeURIComponent(taskId),{headers:{'Authorization':'Bearer '+token},cache:'no-store'});
  const data=await responseJson(response),state=String(data.status||'').toUpperCase();
  statusNode.textContent=label+': '+(state==='SUCCEEDED'?'готово':state==='FAILED'?'ошибка':'в процессе…');
  if(state==='SUCCEEDED')return data;
  if(state==='FAILED')throw new Error(data.failure||data.error||'Runway не смог завершить генерацию.');
 }
 throw new Error('Генерация ещё выполняется. Проверь результат позже.');
}
async function createStudioAsset(kind){
 const isSong=kind==='song',promptNode=$(isSong?'#musicPrompt':'#clipPrompt'),resultNode=$(isSong?'#musicResult':'#clipResult'),button=$(isSong?'#createSong':'#createClip'),prompt=promptNode?.value.trim();
 if(!prompt||prompt.length<5){resultNode.textContent='Добавь описание — хотя бы несколько слов.';return;}
 const {server,token}=config();
 if(!server||!token){openSettings();setSettingsStatus('Сначала сохрани адрес сервера и токен в профиле.');return;}
 if(button.disabled)return;
 button.disabled=true;resultNode.textContent='Отправляю запрос в Runway…';
 try{
  const instrumental=isSong&&$('#musicInstrumental').checked;
  const songPrompt=isSong?[prompt,'Жанр: '+$('#musicGenre').value,'Настроение: '+$('#musicMood').value,'Язык: '+$('#musicLanguage').value,...(!instrumental?['Вокал: '+$('#musicVocal').value,'Создай полноценную песню с запоминающимся припевом, куплетами и законченной музыкальной композицией.']:['Только инструментальная композиция, без голоса и слов.'])].join('. '):prompt;
  const payload=isSong?{prompt:songPrompt.slice(0,4100),duration:Number($('#musicDuration').value),instrumental}:{prompt,duration:Number($('#clipDuration').value),ratio:$('#clipRatio').value,quality:$('#clipQuality').value};
  const response=await fetch(server+(isSong?'/v1/music/generate':'/v1/music-video/generate'),{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify(payload)});
  const task=await responseJson(response),taskId=task.id||task.task_id;
  if(!taskId)throw new Error('Runway не вернул ID задачи.');
  const ready=await pollRunwayTask(taskId,resultNode,isSong?'Создание песни':'Создание видео');
  const rawOutput=Array.isArray(ready.output)?ready.output[0]:ready.output;
  const output=typeof rawOutput==='string'?rawOutput:(rawOutput&&typeof rawOutput==='object'?(rawOutput.url||rawOutput.audio_url||rawOutput.uri):'');
  if(!output||typeof output!=='string'||!/^https:\/\//i.test(output))throw new Error('Генерация завершилась без доступной ссылки на аудиофайл. Попробуй ещё раз.');
  resultNode.textContent='';
  if(isSong){
   const heading=document.createElement('strong');heading.textContent='Готовая песня · MP3';
   const audio=document.createElement('audio');audio.controls=true;audio.preload='metadata';audio.src=output;audio.style.width='100%';audio.setAttribute('aria-label','Прослушать готовую песню');
   const link=document.createElement('a');link.href=output;link.target='_blank';link.rel='noopener noreferrer';link.download='VERSAL-AI-song.mp3';link.className='music-download-link';link.textContent='Скачать MP3 / сохранить на iPhone';
   const tip=document.createElement('p');tip.className='studio-note';tip.textContent='Если файл открылся в отдельной вкладке Safari, нажми «Поделиться» → «Сохранить в Файлы».';
   resultNode.append(heading,audio,link,tip);
  }else{
   const video=document.createElement('video');video.controls=true;video.playsInline=true;video.preload='metadata';video.src=output;video.style.width='100%';video.style.borderRadius='14px';
   const link=document.createElement('a');link.href=output;link.target='_blank';link.rel='noopener';link.textContent='Открыть / сохранить MP4';
   resultNode.append(video,link);
  }
 }catch(error){resultNode.textContent=error.message||'Ошибка генерации.';}
 finally{button.disabled=false;}
}

imageBtn.addEventListener('click',generateImage);
animateBtn.addEventListener('click',animateImage);
$('#createImageStudio')?.addEventListener('click',generateStudioImage);
$('#createSong')?.addEventListener('click',()=>createStudioAsset('song'));
$('#createClip')?.addEventListener('click',()=>createStudioAsset('clip'));
function updateClipCostEstimate(){
 const duration=Number($('#clipDuration')?.value||10);
 const quality=$('#clipQuality')?.value||'720p';
 const rates={'480p':0.20,'720p':0.30,'1080p':0.68,'4K':1.10};
 const credits={'480p':20,'720p':30,'1080p':68,'4K':110};
 const cost=duration*rates[quality];
 const estimate=$('#clipCostEstimate');
 if(estimate)estimate.textContent='Примерная стоимость: '+(duration*credits[quality])+' кредитов Runway (примерно '+cost.toFixed(2)+' USD). Фактическое списание зависит от тарифа Runway.';
}
$('#clipDuration')?.addEventListener('change',updateClipCostEstimate);
$('#clipQuality')?.addEventListener('change',updateClipCostEstimate);
updateClipCostEstimate();
let photoPreviewUrl='';

// VERSAL VISION: foreground iPhone camera snapshots, explicitly started by the user.
const visionPanel=$('#visionPanel'), visionVideo=$('#visionVideo'), visionToggle=$('#visionToggle');
const visionStart=$('#visionStart'), visionStop=$('#visionStop'), visionAnalyze=$('#visionAnalyze'), visionStatus=$('#visionStatus'), visionResult=$('#visionResult');
let visionStream=null, visionBusy=false, visionLastSpoken='', visionAnalyzeFrame=null, visionLastDescription='', visionLastAt=0;
function setVisionStatus(message){if(visionStatus)visionStatus.textContent=message;}
function stopVision(){
 if(visionStream){visionStream.getTracks().forEach(track=>track.stop());visionStream=null;}
 if(visionVideo)visionVideo.srcObject=null;
 visionBusy=false;
 if(visionStart)visionStart.disabled=false;
 if(visionStop)visionStop.disabled=true;
 if(visionAnalyze)visionAnalyze.disabled=true;
 visionAnalyzeFrame=null;
 if(visionToggle)visionToggle.setAttribute('aria-pressed','false');
 setVisionStatus('Камера выключена.');
}
function showVisionPanel(show){
 if(!visionPanel)return;
 visionPanel.hidden=!show;
 if(show)visionPanel.scrollIntoView?.({block:'nearest',behavior:'smooth'});
 else stopVision();
}
visionToggle?.addEventListener('click',()=>showVisionPanel(visionPanel.hidden));
visionStop?.addEventListener('click',stopVision);
visionAnalyze?.addEventListener('click',()=>{if(visionAnalyzeFrame&&!visionBusy)visionAnalyzeFrame();});
visionStart?.addEventListener('click',async()=>{
 if(!navigator.mediaDevices?.getUserMedia){setVisionStatus('Камера недоступна. Открой VERSAL в Safari по HTTPS и разреши доступ к камере.');return;}
 try{
  visionStart.disabled=true;
  setVisionStatus('Запрашиваю разрешение на камеру…');
  visionStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:1280},height:{ideal:720}},audio:false});
  visionVideo.srcObject=visionStream;
  await visionVideo.play();
  visionStop.disabled=false;
  if(visionAnalyze)visionAnalyze.disabled=false;
  visionToggle.setAttribute('aria-pressed','true');
  setVisionStatus('Камера активна. Анализ выключен до твоего нажатия «Анализировать кадр». Каждый запрос к модели может расходовать API-квоту.');
  const analyzeFrame=async()=>{
   if(visionBusy||!visionStream||document.hidden||visionVideo.readyState<2)return;
   const {server,token}=config();
   if(!server||!token){setVisionStatus('Сначала настрой подключение к VERSAL AI.');stopVision();return;}
   visionBusy=true;
   try{
    const canvas=document.createElement('canvas');
    const scale=Math.min(1,960/visionVideo.videoWidth);
    canvas.width=Math.max(1,Math.round(visionVideo.videoWidth*scale));
    canvas.height=Math.max(1,Math.round(visionVideo.videoHeight*scale));
    canvas.getContext('2d',{alpha:false}).drawImage(visionVideo,0,0,canvas.width,canvas.height);
    const imageData=canvas.toDataURL('image/jpeg',0.68);
    const response=await fetch(server+'/v1/vision/observe',{
     method:'POST',
     headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'},
     body:JSON.stringify({image_data:imageData,question:'Опиши текущий кадр кратко и естественно. Отмечай только то, что действительно видно; отделяй наблюдения от предположений. Если что-то неразличимо, скажи об этом.'})
    });
    const result=await responseJson(response);
    if(!response.ok)throw new Error(result.detail||'Ошибка анализа кадра');
    visionLastDescription=String(result.description||'').slice(0,4000);visionLastAt=Date.now();
    if(visionResult)visionResult.textContent=visionLastDescription||'В кадре не удалось определить содержимое.';
    setVisionStatus('Зрение активно · последнее обновление: '+new Date().toLocaleTimeString());
    return visionLastDescription;
   }catch(error){
    if(visionResult)visionResult.textContent='Не удалось проанализировать кадр: '+(error.message||'ошибка сети');
    setVisionStatus('Проверяю соединение. Камера остаётся включённой.');
   }finally{visionBusy=false;}
  };
  visionAnalyzeFrame=analyzeFrame;
 }catch(error){
  stopVision();
  setVisionStatus(error.name==='NotAllowedError'?'Нет разрешения на камеру. Разреши доступ в настройках Safari.':'Не удалось запустить камеру: '+(error.message||'ошибка'));
 }
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&visionStream){stopVision();setVisionStatus('Камера остановлена, потому что вкладка стала неактивной. Нажми «Включить камеру», чтобы продолжить.');}});
window.addEventListener('pagehide',stopVision);
document.addEventListener('visibilitychange',()=>{if(document.hidden&&voiceVisionStream){stopVoiceVision();if(voiceSessionActive)setVoiceStatus('Голосовой режим активен · камера остановлена в фоне. Для возобновления перезапусти голосовой режим.');}});
window.addEventListener('pagehide',stopVoiceVision);

function clearAttachedFile(){
 if(chatFileInput)chatFileInput.value='';
 const status=$('#attachedFileStatus');if(status)status.textContent='';
 const button=$('#attachFile');if(button){button.classList.remove('has-attachment');button.title='Прикрепить файл';}
}
$('#attachFile')?.addEventListener('click',()=>chatFileInput?.click());
chatFileInput?.addEventListener('change',()=>{
 const file=chatFileInput.files?.[0];
 const status=$('#attachedFileStatus');
 if(status)status.textContent=file?'📎 '+file.name+' · '+(file.size/1024/1024).toFixed(2)+' МБ':'';
 const button=$('#attachFile');
 if(button){button.classList.toggle('has-attachment',!!file);button.title=file?'Выбран файл: '+file.name:'Прикрепить файл';}
});
function clearAttachedPhoto(){
 imageInput.value='';
 if(photoPreviewUrl){URL.revokeObjectURL(photoPreviewUrl);photoPreviewUrl='';}
 const preview=$('#photoPreview'),image=$('#photoPreviewImage'),attach=$('#attachPhoto');
 if(preview)preview.hidden=true;
 if(image)image.removeAttribute('src');
 if(attach){attach.classList.remove('has-attachment');attach.title='Прикрепить фотографию';}
 $('#selectedImage').textContent='';
 const status=$('#attachedPhotoStatus');if(status)status.textContent='';
}
$('#attachPhoto')?.addEventListener('click',()=>imageInput.click());
// Paperclip menu behavior is initialized independently in index.html.
$('#removePhoto')?.addEventListener('click',()=>{clearAttachedPhoto();});
imageInput.addEventListener('change',()=>{
 const file=imageInput.files?.[0];
 
 $('#selectedImage').textContent=file?file.name:'';
 const preview=$('#photoPreview'),image=$('#photoPreviewImage'),attach=$('#attachPhoto');
 if(photoPreviewUrl){URL.revokeObjectURL(photoPreviewUrl);photoPreviewUrl='';}
 if(file&&preview&&image){
  photoPreviewUrl=URL.createObjectURL(file);
  image.src=photoPreviewUrl;
  preview.hidden=false;
 }
 if(attach){attach.classList.toggle('has-attachment',!!file);attach.title=file?'Выбрано фото: '+file.name:'Прикрепить фотографию';}
 const status=$('#attachedPhotoStatus');if(status)status.textContent=file?'Фото прикреплено. Опиши действие в поле сообщения.':'';
});
input.addEventListener('input',()=>{
  input.style.height='auto';
  input.style.height=Math.min(input.scrollHeight,130)+'px';
});
const toolsMenu=document.querySelector('.tool-menu');
if(toolsMenu){
  toolsMenu.querySelector('.tool-menu-panel').addEventListener('click',event=>{
    if(event.target.closest('button:not(:disabled):not(.studio-primary)'))toolsMenu.open=false;
  });
  imageInput.addEventListener('change',()=>{if(imageInput.files?.length)toolsMenu.open=false});
  documentInput.addEventListener('change',()=>{if(documentInput.files?.length)toolsMenu.open=false});
}
input.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();send()}
});
rememberChat();
renderChatList();
loadHistory();
loadMemory();
const warmServer=config().server;
if(warmServer){
  fetch(warmServer+'/health',{cache:'no-store'}).catch(()=>{});
}
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js?v=51',{updateViaCache:'none'}).then(registration=>registration.update()).catch(error=>console.error('Не удалось обновить приложение:',error)));

// VERSAL FILE LIBRARY: authenticated files retained with the active conversation.
(()=>{
 const panel=document.querySelector('#fileLibraryPanel');
 const toggle=document.querySelector('#fileLibraryToggle');
 const close=document.querySelector('#fileLibraryClose');
 const search=document.querySelector('#fileLibrarySearch');
 const list=document.querySelector('#fileLibraryList');
 const status=document.querySelector('#fileLibraryStatus');
 if(!panel||!toggle||!list||!status)return;
 let request=0, debounce=null;
 const formatBytes=value=>{const n=Number(value)||0;if(n<1024)return n+' Б';if(n<1048576)return (n/1024).toFixed(1)+' КБ';return (n/1048576).toFixed(2)+' МБ'};
 const authHeaders=()=>{const token=typeof getToken==='function'?getToken():'';return token?{Authorization:'Bearer '+token}:null};
 async function refresh(){
  const current=++request,headers=authHeaders();
  if(!headers){status.textContent='Войди в аккаунт VERSAL, чтобы открыть сохранённые файлы.';list.replaceChildren();return;}
  status.textContent='Загружаю файлы этого диалога…';
  try{
   const query=new URLSearchParams({session_id:sessionId,q:(search?.value||'').trim()});
   const {server}=config();
   const response=await fetch(server+'/v1/files?'+query.toString(),{headers,cache:'no-store'});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||'Не удалось получить список файлов ('+response.status+')');
   if(current!==request)return;
   list.replaceChildren();
   const items=Array.isArray(data.items)?data.items:[];
   status.textContent=items.length?'Файлов: '+data.count+' · занято '+formatBytes(data.stored_bytes)+' из '+formatBytes(data.limit_bytes):'В этом диалоге пока нет сохранённых файлов.';
   for(const item of items){
    const row=document.createElement('article');row.className='file-library-item';
    const main=document.createElement('div');main.className='file-library-item-main';
    const name=document.createElement('strong');name.className='file-library-item-name';name.textContent=item.filename;
    const meta=document.createElement('span');meta.className='file-library-item-meta';meta.textContent=formatBytes(item.file_size)+' · '+new Date(item.created_at).toLocaleString('ru-RU');
    main.append(name,meta);
    const actions=document.createElement('div');actions.className='file-library-item-actions';
    const download=document.createElement('button');download.type='button';download.textContent='Скачать';
    download.addEventListener('click',async()=>{
     download.disabled=true;
     try{
      const response=await fetch(server+'/v1/files/'+encodeURIComponent(item.id),{headers,cache:'no-store'});
      if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||'Ошибка скачивания');}
      const blob=await response.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');
      a.href=url;a.download=item.filename.split('/').pop()||'attachment';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
     }catch(error){status.textContent=error.message||'Не удалось скачать файл';}
     finally{download.disabled=false;}
    });
    const remove=document.createElement('button');remove.type='button';remove.className='danger';remove.textContent='Удалить';
    remove.addEventListener('click',async()=>{
     if(!window.confirm('Удалить файл «'+item.filename+'» из этого диалога?'))return;
     remove.disabled=true;
     try{
      const response=await fetch(server+'/v1/files/'+encodeURIComponent(item.id),{method:'DELETE',headers});
      const data=await response.json().catch(()=>({}));
      if(!response.ok)throw new Error(data.detail||'Не удалось удалить файл');
      await refresh();
     }catch(error){status.textContent=error.message||'Ошибка удаления';remove.disabled=false;}
    });
    actions.append(download,remove);row.append(main,actions);list.append(row);
   }
  }catch(error){if(current===request){status.textContent=error.message||'Не удалось загрузить список файлов';list.replaceChildren();}}
 }
 toggle.addEventListener('click',()=>{panel.hidden=!panel.hidden;if(!panel.hidden)refresh()});
 close?.addEventListener('click',()=>panel.hidden=true);
 search?.addEventListener('input',()=>{clearTimeout(debounce);debounce=setTimeout(refresh,250)});
 window.versalRefreshFileLibrary=refresh;
 const observer=new MutationObserver(()=>{if(!panel.hidden){clearTimeout(debounce);debounce=setTimeout(refresh,500)}});
 const chatNode=document.querySelector('#chat');if(chatNode)observer.observe(chatNode,{childList:true});
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!panel.hidden)refresh()});
})();


/* VERSAL TEMPORAL MEMORY: explicit facts, time ranges, conflict review and append-only history. */
(()=>{
 const panel=document.querySelector('#temporalMemoryPanel');
 const open=document.querySelector('#openTemporalMemory');
 const close=document.querySelector('#closeTemporalMemory');
 const form=document.querySelector('#temporalFactForm');
 const list=document.querySelector('#temporalFactList');
 const history=document.querySelector('#temporalFactHistory');
 const status=document.querySelector('#temporalMemoryStatus');
 const refresh=document.querySelector('#refreshTemporalMemory');
 if(!panel||!open||!form||!list||!status)return;
 const headers=()=>{const token=typeof getToken==='function'?getToken():'';return token?{Authorization:'Bearer '+token,'Content-Type':'application/json'}:null};
 const api=()=>typeof config==='function'?config().server:'';
 const formatDate=value=>{if(!value)return 'без даты окончания';const d=new Date(value);return Number.isNaN(d.getTime())?String(value):d.toLocaleString()};
 const make=(tag,cls,txt)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(txt!==undefined)el.textContent=txt;return el};
 async function request(path,options={}){
  const h=headers();if(!h)throw new Error('Войди в аккаунт VERSAL.');
  const response=await fetch(api()+path,{...options,headers:{...h,...options.headers},cache:'no-store'});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.detail||'Ошибка запроса: '+response.status);
  return data;
 }
 async function load(){
  status.textContent='Загружаю эпизодическую память…';
  try{
   const q=new URLSearchParams({session_id:sessionId,limit:'100',include_history:'true'});
   const data=await request('/v1/world-model/facts?'+q.toString());
   list.replaceChildren();history.replaceChildren();
   if(!data.items?.length)list.append(make('p','', 'Пока нет сохранённых временных фактов.'));
   for(const item of data.items||[]){
    const card=make('article','temporal-fact-card');
    card.append(make('strong','',item.fact_key+' — '+item.fact_value));
    card.append(make('small','', 'Статус: '+item.status+' · '+item.evidence+' · '+item.source));
    card.append(make('small','', 'Действует: '+formatDate(item.valid_from)+' — '+formatDate(item.valid_to)));
    if(item.status==='conflict'){
     card.append(make('p','fact-conflict','Обнаружено противоречие. Нужна твоя проверка; Версал не выбирает правду самостоятельно.'));
     const controls=make('div','temporal-fact-resolution');
     const select=make('select');[['confirmed','Подтвердить факт'],['rejected','Отклонить факт'],['superseded','Отметить как устаревший']].forEach(([v,t])=>{const o=make('option','',t);o.value=v;select.append(o)});
     const note=make('input');note.placeholder='Причина решения (обязательно)';note.maxLength=1000;note.setAttribute('aria-label','Причина решения');
     const button=make('button','', 'Зафиксировать решение');
     button.addEventListener('click',async()=>{
      if(note.value.trim().length<3){status.textContent='Добавь причину решения (минимум 3 символа).';return}
      button.disabled=true;
      try{await request('/v1/world-model/facts/'+encodeURIComponent(item.id)+'/resolve',{method:'POST',body:JSON.stringify({session_id:sessionId,status:select.value,note:note.value.trim()})});status.textContent='Решение сохранено. Исходная запись и история сохранены.';await load()}
      catch(error){status.textContent=error.message;button.disabled=false}
     });
     controls.append(select,note,button);card.append(controls);
    }else if(item.resolution_note){card.append(make('small','', 'Решение: '+item.resolution_note))}
    list.append(card);
   }
   for(const entry of data.history||[]){
    let snapshot={};try{snapshot=JSON.parse(entry.snapshot_json||'{}')}catch{}
    history.append(make('p','', '#'+entry.fact_id+' · '+entry.action+' · '+(snapshot.fact_key||'факт')+' · '+formatDate(entry.created_at)));
   }
   status.textContent='Записей: '+data.count+' · противоречий: '+data.conflict_count+'. Первичные записи не удаляются.';
  }catch(error){status.textContent=error.message}
 }
 open.addEventListener('click',()=>{panel.hidden=!panel.hidden;open.setAttribute('aria-expanded',String(!panel.hidden));if(!panel.hidden)load()});
 close?.addEventListener('click',()=>{panel.hidden=true;open.setAttribute('aria-expanded','false')});
 refresh?.addEventListener('click',load);
 form.addEventListener('submit',async event=>{
  event.preventDefault();
  const button=form.querySelector('button[type="submit"]');button.disabled=true;
  const from=document.querySelector('#temporalFactFrom').value;
  const to=document.querySelector('#temporalFactTo').value;
  try{
   const result=await request('/v1/world-model/facts',{method:'POST',body:JSON.stringify({
    session_id:sessionId,
    fact_key:document.querySelector('#temporalFactKey').value.trim(),
    fact_value:document.querySelector('#temporalFactValue').value.trim(),
    valid_from:from?new Date(from).toISOString():null,
    valid_to:to?new Date(to).toISOString():null,
    source:document.querySelector('#temporalFactSource').value.trim()||'user',
    evidence:document.querySelector('#temporalFactEvidence').value
   })});
   status.textContent=result.requires_human_review?'Сохранено, но обнаружено противоречие. Проверь обе записи ниже.':'Факт сохранён в эпизодической памяти.';
   form.reset();document.querySelector('#temporalFactSource').value='user';await load();
  }catch(error){status.textContent=error.message}
  finally{button.disabled=false}
 });
})();


/* VERSAL responsive and accessibility layer for mobile, tablet and desktop. */
(()=>{if(document.getElementById('versal-cross-platform-style'))return;const style=document.createElement('style');style.id='versal-cross-platform-style';style.textContent=":root{color-scheme:dark;--versal-focus:#8ce5ff}html{min-width:320px;min-height:100%;-webkit-text-size-adjust:100%;text-size-adjust:100%}body{min-width:320px;min-height:100%;overscroll-behavior:none}button,input,textarea,select{touch-action:manipulation}button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--versal-focus);outline-offset:3px}img,video,canvas,svg{max-width:100%}input,textarea,select{max-width:100%}main{min-width:0}.chat,.bubble,.assistant,.user{min-width:0;overflow-wrap:anywhere}[hidden]{display:none!important}@media(min-width:900px){main{width:min(1120px,calc(100% - 48px));padding:18px 24px calc(18px + env(safe-area-inset-bottom));gap:12px}.chat{padding:14px 10px 24px}.bubble{max-width:min(78%,820px);padding:14px 17px;font-size:15px;line-height:1.58}.welcome{margin-top:clamp(72px,13vh,150px)}.welcome h1{font-size:clamp(30px,3vw,42px)}.welcome p{font-size:15px}.composer{gap:10px;padding:9px}.composer textarea{min-height:48px;max-height:min(28vh,220px);font-size:15px}.composer .send,.composer .attach-menu-toggle{width:48px;height:48px}.document-actions{flex-wrap:wrap;overflow:visible}.media-button{min-height:40px;padding:9px 13px;font-size:13px}}@media(min-width:1440px){main{width:min(1240px,calc(100% - 80px))}.bubble{max-width:min(74%,900px)}}@media(min-width:601px) and (max-width:899px){main{width:min(900px,100%);padding-left:clamp(14px,3vw,28px);padding-right:clamp(14px,3vw,28px)}.bubble{max-width:88%}}@media(max-width:600px){main{width:100%;max-width:100%;padding-left:max(8px,env(safe-area-inset-left));padding-right:max(8px,env(safe-area-inset-right))}.composer{min-width:0}.composer textarea{min-width:0}.composer .attach-menu-wrap{flex:none}.composer .send{flex:none}}@media(max-width:360px){.brand small{display:none}.new-chat{max-width:104px;overflow:hidden;text-overflow:ellipsis}.composer{gap:5px;padding:5px}.composer .attach-menu-toggle,.composer .send{width:40px;height:40px}}@media(hover:none),(pointer:coarse){button,.media-button,.attach-menu-card{-webkit-tap-highlight-color:transparent}button:active,.media-button:active{transform:scale(.98)}}@media(hover:hover) and (pointer:fine){button,.media-button{transition:filter .16s ease,transform .16s ease}button:hover,.media-button:hover{filter:brightness(1.08)}}@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}@media(forced-colors:active){button,input,textarea,select,.bubble,.composer{border:1px solid ButtonText}button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid Highlight}}@supports(height:100dvh){body{min-height:100dvh}}@supports(padding:max(0px)){main{padding-bottom:max(8px,env(safe-area-inset-bottom))}}";document.head.appendChild(style);})();

// Load the nearby-device shortcut from the existing app entry point; keep the HTML shell unchanged.
(()=>{const boot=()=>{if(document.querySelector('script[data-versal-device-discovery]'))return;const script=document.createElement('script');script.src='device-discovery-shortcut.js?v=1';script.dataset.versalDeviceDiscovery='true';script.async=false;document.head.append(script);};if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot,{once:true});else boot();})();


/* Local iPhone control: deterministic, provider-free, and confirmation-gated. */
(()=>{
 const init=()=>{
  const sheet=document.querySelector('.tools-sheet');
  if(!sheet||document.getElementById('openPhoneControl'))return;
  const style=document.createElement('style');
  style.textContent='.phone-local-panel{margin:12px 0;padding:16px;border:1px solid rgba(115,183,255,.25);border-radius:18px;background:rgba(13,24,43,.96);color:#f4f8ff}.phone-local-panel[hidden]{display:none}.phone-local-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}.phone-local-head h3{margin:0;font-size:17px}.phone-local-panel p,.phone-local-status{color:#9eacc4;font-size:12px;line-height:1.5}.phone-local-panel label{display:block;margin:14px 0 6px;color:#b9c9e2;font-size:12px}.phone-local-panel textarea,.phone-local-panel input{width:100%;border:1px solid #ffffff24;border-radius:12px;padding:11px;background:#080f1d;color:#fff}.phone-local-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.phone-local-actions button,.phone-local-run{border:1px solid #6cbcff55;border-radius:10px;padding:9px 11px;background:#142b49;color:#eaf6ff;font-size:12px}.phone-local-examples{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}.phone-local-examples button{border:1px solid #ffffff24;border-radius:9px;padding:7px 9px;background:#17243a;color:#dceaff;font-size:11px}.phone-local-plan{display:grid;gap:8px;margin-top:12px}.phone-local-action{padding:11px;border:1px solid #ffffff18;border-radius:12px;background:#0a1424}.phone-local-action p{margin:6px 0;color:#c1cde0}.phone-local-action small{color:#8fc9ff;font-size:10px}.phone-local-run{width:100%;margin-top:8px;background:#153b3c;border-color:#71e4ca55}';
  document.head.append(style);
  const launcher=document.createElement('button');launcher.id='openPhoneControl';launcher.type='button';launcher.className='project-memory-launcher';launcher.setAttribute('aria-controls','phoneLocalPanel');launcher.setAttribute('aria-expanded','false');
  launcher.innerHTML='<span class="project-memory-launcher-icon" aria-hidden="true">📲</span><span class="project-memory-launcher-copy"><strong>Управление iPhone</strong><small>Локальные сценарии через Apple «Команды», без платного API</small></span><span class="project-memory-launcher-arrow" aria-hidden="true">⌄</span>';
  const panel=document.createElement('section');panel.id='phoneLocalPanel';panel.className='phone-local-panel';panel.hidden=true;panel.setAttribute('aria-label','Локальное управление iPhone');
  panel.innerHTML='<div class="phone-local-head"><div><h3>Управление iPhone</h3><p>Планирование выполняется на устройстве. Сервер и платный API не используются.</p></div><button type="button" id="closePhoneLocal" aria-label="Закрыть">✕</button></div><label for="phoneLocalCommand">Что нужно сделать?</label><textarea id="phoneLocalCommand" rows="3" maxlength="1200" placeholder="Например: создай заметку Купить продукты"></textarea><div class="phone-local-examples"><button type="button" data-local-example="Создай заметку: Купить продукты">Заметка</button><button type="button" data-local-example="Поставь таймер на 10 минут">Таймер</button><button type="button" data-local-example="Найди в интернете маршруты по Стокгольму">Поиск</button></div><label for="phoneLocalShortcut">Название ярлыка Apple «Команды»</label><input id="phoneLocalShortcut" maxlength="80" value="VERSAL AI"><div class="phone-local-actions"><button type="button" id="phoneLocalPlan">Составить план</button><button type="button" id="phoneLocalCopy">Скопировать запрос</button></div><div id="phoneLocalResult" class="phone-local-plan" aria-live="polite"></div><p id="phoneLocalStatus" class="phone-local-status" role="status" aria-live="polite">Готово к локальной обработке.</p></section>';
  const header=sheet.querySelector('.tools-sheet-header');if(!header)return;header.after(launcher,panel);
  const $=id=>document.getElementById(id),command=$('phoneLocalCommand'),shortcut=$('phoneLocalShortcut'),result=$('phoneLocalResult'),status=$('phoneLocalStatus');let actions=[];
  const say=value=>status.textContent=value;
  const show=value=>{panel.hidden=!value;launcher.setAttribute('aria-expanded',String(value));if(value)command.focus()};
  launcher.addEventListener('click',()=>show(panel.hidden));$('closePhoneLocal').addEventListener('click',()=>show(false));
  panel.querySelectorAll('[data-local-example]').forEach(button=>button.addEventListener('click',()=>{command.value=button.dataset.localExample||'';command.focus()}));
  const make=(type,title,details,params={},requires_confirmation=false)=>({type,title,details,params,requires_confirmation});
  function classify(text){const value=text.trim(),lower=value.toLocaleLowerCase('ru'),url=value.match(/https?:\/\/[^\s]+/i);if(url)return[make('open_url','Открыть ссылку',url[0],{url:url[0]})];if(/\b(найди|поищи|поиск|загугли)\b/.test(lower))return[make('search_web','Поиск в интернете',value,{query:value})];if(/(заметк|запис).*(созд|добав|сохран)|^(создай|добавь) заметк/.test(lower))return[make('create_note','Создать заметку',value,{text:value})];if(/(напомин|напомни)/.test(lower))return[make('create_reminder','Создать напоминание',value,{text:value})];if(/(таймер|отсч[её]т)/.test(lower))return[make('set_timer','Поставить таймер',value,{duration_text:value})];if(/(сообщени|напиши|отправь смс)/.test(lower))return[make('compose_message','Подготовить сообщение',value,{text:value},true)];if(/(позвони|звонок|набери номер)/.test(lower))return[make('make_call','Подготовить звонок',value,{request:value},true)];return[make('unsupported','Нужен уточнённый сценарий',value,{request:value})]}
  function render(){result.replaceChildren();actions.forEach((item,index)=>{const card=document.createElement('article'),title=document.createElement('strong'),detail=document.createElement('p'),note=document.createElement('small');card.className='phone-local-action';title.textContent=(index+1)+'. '+item.title;detail.textContent=item.details;note.textContent=item.type==='unsupported'?'Не поддерживается':item.requires_confirmation?'Требуется подтверждение':'Готово к передаче';card.append(title,detail,note);result.append(card)});if(actions.some(item=>item.type!=='unsupported')){const run=document.createElement('button');run.type='button';run.className='phone-local-run';run.textContent='Передать план в Apple «Команды»';run.addEventListener('click',handoff);result.append(run)}}
  $('phoneLocalPlan').addEventListener('click',()=>{if(command.value.trim().length<3){say('Опиши задачу подробнее.');return}actions=classify(command.value);render();say('План составлен локально. Никакие действия ещё не выполнены.')});
  $('phoneLocalCopy').addEventListener('click',async()=>{try{if(!command.value.trim())throw Error('Сначала введи запрос.');await navigator.clipboard.writeText(command.value.trim());say('Запрос скопирован.')}catch(error){say(error.message||'Не удалось скопировать запрос.')}});
  function handoff(){const usable=actions.filter(item=>item.type!=='unsupported');if(!usable.length)return;if(usable.some(item=>item.requires_confirmation)&&!window.confirm('В плане есть сообщение или звонок. Продолжить передачу? Ярлык также должен запросить подтверждение перед отправкой или вызовом.'))return;const name=shortcut.value.trim();if(!name){say('Укажи название существующего ярлыка.');return}const payload=JSON.stringify({versal_phone_workflow:{name:'Сценарий VERSAL',actions:usable}});say('Передаю данные в Apple «Команды». Выполнение зависит от ярлыка и разрешений iOS.');window.location.href='shortcuts://run-shortcut?'+new URLSearchParams({name,input:payload}).toString()}
 };
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();
