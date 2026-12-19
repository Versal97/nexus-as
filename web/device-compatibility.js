(()=>{'use strict';
const root=document.getElementById('deviceCompatibilityResult');
if(!root)return;
const byId=id=>document.getElementById(id);
const el=(tag,cls,text)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(text!==undefined)node.textContent=text;return node;};
const safeGet=key=>{try{return localStorage.getItem(key)||'';}catch{return '';}};
const DEFAULT_API_SERVER='https://nexus-ai-api-5zcj.onrender.com';
const apiConfig=()=>({server:(safeGet('nexus_server')||DEFAULT_API_SERVER).replace(/\/+$/,''),token:safeGet('nexus_token')});
const platformFromUA=()=>{
 const ua=navigator.userAgent||'';
 if(/iPhone|iPod/i.test(ua))return 'ios';
 if(/iPad/i.test(ua)||(/Macintosh/i.test(ua)&&navigator.maxTouchPoints>1))return 'ipados';
 if(/Android/i.test(ua))return 'android';
 if(/Windows/i.test(ua))return 'windows';
 if(/Macintosh|Mac OS X/i.test(ua))return 'macos';
 if(/Linux/i.test(ua))return 'linux';
 return 'unknown';
};
function renderChecks(){
 root.replaceChildren();
 const ua=navigator.userAgent||'',touch=Number(navigator.maxTouchPoints||0),platform=platformFromUA();
 const browser=/CriOS/i.test(ua)?'Chrome на iOS':/FxiOS/i.test(ua)?'Firefox на iOS':/Edg/i.test(ua)?'Microsoft Edge':/Chrome|Chromium/i.test(ua)?'Chrome / Chromium':/Firefox/i.test(ua)?'Firefox':/Safari/i.test(ua)?'Safari':'не определён';
 let storage=false;try{localStorage.setItem('versal_device_check','1');localStorage.removeItem('versal_device_check');storage=true;}catch{}
 const checks=[
  ['Локальное хранилище',storage,storage?'Доступно':'Недоступно или запрещено настройками'],
  ['Service Worker / PWA','serviceWorker'in navigator,'Поддержка офлайн-кэша браузером'],
  ['HTTPS / безопасный контекст',window.isSecureContext,'Нужен для защищённых API'],
  ['USB Web API',!!navigator.usb,navigator.usb?'Доступен ограниченный WebUSB':'Недоступен в этом браузере; на iPhone Safari это ожидаемо'],
  ['Сенсорный экран',touch>0||matchMedia('(pointer: coarse)').matches,touch+' точек касания']
 ];
 root.append(el('div','device-summary',platform+' · '+browser));
 root.append(el('p','device-meta','Экран: '+innerWidth+' × '+innerHeight+' · масштаб пикселей: '+(devicePixelRatio||1)));
 for(const [label,ok,detail] of checks){
  const row=el('div','device-check');row.append(el('span',ok?'device-pass':'device-warn',ok?'✓':'!'),el('strong','',label),el('small','',detail));root.append(row);
 }
 const note=el('p','device-meta','Проверка описывает текущий браузер. Она не доказывает совместимость всех моделей и не предоставляет системный доступ к устройству.');
 root.append(note);
 const platformSelect=byId('devicePlatform');if(platformSelect&&platformSelect.value==='unknown')platformSelect.value=platform;
}
async function requestApi(path,options={}){
 const {server,token}=apiConfig();
 if(!token)throw new Error('Сначала войди в VERSAL AI: для плана совместимости нужна авторизация.');
 const response=await fetch(server+path,{...options,headers:{'Authorization':'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
 let data={};try{data=await response.json();}catch{}
 if(!response.ok)throw new Error(data.detail||('Ошибка сервера HTTP '+response.status));
 return data;
}
function setStatus(target,message,isError=false){
 if(!target)return;target.textContent=message;target.classList.toggle('device-error',!!isError);
}
async function loadHardwareModules(){\n const target=root;\n try{\n  const data=await requestApi('/v1/device-fabric/modules');\n  const section=el('section','device-hardware-catalog');\n  section.append(el('h3','','Аппаратные модули VERSAL · '+data.count));\n  section.append(el('p','device-meta',data.note));\n  const grid=el('div','device-hardware-grid');\n  for(const item of data.items){\n   const card=el('article','device-hardware-card');\n   card.append(el('strong','',item.name));\n   card.append(el('p','',item.purpose));\n   card.append(el('small','', 'Интерфейсы: '+item.transports.join(' · ')));\n   card.append(el('small','device-meta','iPhone: '+item.iphone.replaceAll('_',' ')));\n   grid.append(card);\n  }\n  section.append(grid);target.append(section);\n }catch(error){\n  const section=el('p','device-meta','Каталог аппаратных модулей пока недоступен: '+(error.message||'ошибка сервера'));\n  target.append(section);\n }\n}\nasync function loadFabricStatus(){
 const target=byId('deviceFabricStatus');
 try{
  const data=await requestApi('/v1/device-fabric/status');
  setStatus(target,'Сервер VERSAL: '+data.status+' · версия '+data.version+' · режим: '+data.execution);
 }catch(error){setStatus(target,error.message||'Не удалось проверить серверный модуль.',true);}
}
async function createPlan(){
 const button=byId('createDevicePlan'),output=byId('devicePlanOutput');
 if(button)button.disabled=true;
 if(output)output.replaceChildren();
 try{
  const body={
   platform:byId('devicePlatform')?.value||'unknown',
   device_type:byId('deviceType')?.value||'other',
   connection:byId('deviceConnection')?.value||'unknown',
   goal:byId('deviceGoal')?.value||'integrate',
   model:(byId('deviceModel')?.value||'').trim()||null
  };
  const data=await requestApi('/v1/device-fabric/plan',{method:'POST',body:JSON.stringify(body)});
  const heading=el('strong','',data.integration.method+' · '+data.integration.availability);
  output.append(heading,el('p','',data.integration.warning));
  const list=el('ol','device-plan-steps');
  for(const step of data.integration.steps)list.append(el('li','',step));
  output.append(list);
  output.append(el('p','device-meta','Безопасность: только планирование. Никакое ПО не установлено, прошивка не записывалась.'));
 }catch(error){setStatus(output,error.message||'Не удалось построить план.',true);}
 finally{if(button)button.disabled=false;}
}
async function discoverUsb(){
 const output=byId('usbDiscoveryOutput'),button=byId('discoverUsbDevice');
 if(button)button.disabled=true;
 if(output)output.replaceChildren();
 try{
  if(!window.isSecureContext||!navigator.usb||typeof navigator.usb.requestDevice!=='function'){
   setStatus(output,'Этот браузер не предоставляет WebUSB. На iPhone/iPad используйте совместимое приложение или компьютерный VERSAL Device Bridge.');return;
  }
  setStatus(output,'Выбери совместимое USB-устройство в системном окне браузера. Доступ ограничен чтением идентификаторов.');
  const device=await navigator.usb.requestDevice({filters:[{classCode:0xff}]});
  const vendor=Number(device.vendorId).toString(16).padStart(4,'0');
  const product=Number(device.productId).toString(16).padStart(4,'0');
  const name=device.productName||'Название не предоставлено устройством';
  output.replaceChildren(el('strong','',name),el('p','device-meta','USB VID: '+vendor.toUpperCase()+' · PID: '+product.toUpperCase()),el('p','device-meta','Производитель: '+(device.manufacturerName||'не указан')),el('p','device-meta','Обнаружение выполнено. Прошивка и настройки устройства не изменялись.'));
 }catch(error){
  if(error&&error.name==='NotFoundError')setStatus(output,'Устройство не выбрано. Подключи совместимое устройство и повтори попытку.');
  else if(error&&error.name==='SecurityError')setStatus(output,'Браузер заблокировал USB-доступ. Проверь HTTPS и разрешения.',true);
  else setStatus(output,error.message||'USB-устройство не удалось обнаружить.',true);
 }finally{if(button)button.disabled=false;}
}
byId('runDeviceCompatibility')?.addEventListener('click',renderChecks);
byId('createDevicePlan')?.addEventListener('click',createPlan);
byId('discoverUsbDevice')?.addEventListener('click',discoverUsb);
const trigger=byId('openDeviceSupport');
trigger?.addEventListener('click',()=>{
 const section=byId('deviceCompatibility');if(!section)return;
 section.hidden=!section.hidden;trigger.setAttribute('aria-expanded',String(!section.hidden));
 if(!section.hidden){renderChecks();loadFabricStatus();loadHardwareModules();}
});
})();
