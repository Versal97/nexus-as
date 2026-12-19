(()=>{'use strict';
const byId=id=>document.getElementById(id);
const panel=byId('deviceCompatibility');
const composer=document.querySelector('.composer');
const attachWrap=byId('attachMenuToggle')?.closest('.attach-menu-wrap');
if(!panel||!composer||!attachWrap||byId('versalDeviceShortcut'))return;

// A direct shortcut to the existing device-fabric panel; no duplicate subsystem.
const shortcut=document.createElement('button');
shortcut.id='versalDeviceShortcut';
shortcut.type='button';
shortcut.className='versal-device-shortcut';
shortcut.title='Найти устройства и настроить VERSAL под их возможности';
shortcut.setAttribute('aria-label','Найти устройства и открыть интеграцию VERSAL');
shortcut.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="7" y="2.8" width="10" height="18.4" rx="2.2"></rect><path d="M10 5.7h4M10.5 18.2h3"></path><path d="M3 9.5h2.5M18.5 14.5H21"></path></svg>';
attachWrap.insertAdjacentElement('afterend',shortcut);

const style=document.createElement('style');
style.id='versal-device-shortcut-style';
style.textContent=`
.composer .versal-device-shortcut{flex:0 0 42px;width:42px;height:42px;display:grid;place-items:center;margin:0 5px 0 1px;padding:0;border:1px solid rgba(126,199,255,.28);border-radius:14px;background:linear-gradient(145deg,rgba(24,61,99,.8),rgba(12,28,51,.92));color:#a8ddff;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 4px 16px rgba(0,0,0,.18);cursor:pointer}
.composer .versal-device-shortcut svg{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.composer .versal-device-shortcut:focus-visible{outline:2px solid #8bd5ff;outline-offset:3px}
.device-discovery-card{margin-top:14px;padding:13px;border:1px solid rgba(115,183,255,.2);border-radius:14px;background:rgba(9,19,35,.58)}
.device-discovery-card h4{margin:0 0 6px;font-size:14px}
.device-discovery-card p{margin:0 0 10px;font-size:12px;line-height:1.45;color:rgba(220,232,255,.72)}
.device-discovery-actions{display:flex;flex-wrap:wrap;gap:8px}
.device-discovery-actions button{min-height:42px;padding:9px 12px;border:1px solid rgba(115,183,255,.3);border-radius:11px;background:rgba(52,108,190,.22);color:#f5f8ff;font:inherit;font-size:12px;font-weight:650}
.device-discovery-status{margin-top:9px;font-size:12px;overflow-wrap:anywhere}
@media(max-width:390px){.composer .versal-device-shortcut{width:38px;height:40px;flex-basis:38px;margin-right:3px}}
`;
document.head.append(style);

const card=document.createElement('section');
card.className='device-discovery-card';
card.setAttribute('aria-label','Обнаружение Bluetooth устройств');
const heading=document.createElement('h4');heading.textContent='Поиск устройств поблизости';
const note=document.createElement('p');
note.textContent='VERSAL может открыть системный список совместимых Bluetooth-устройств после твоего нажатия. Браузер покажет только устройства, доступные его API. Поиск не подключается скрытно и не меняет настройки или прошивку найденного устройства.';
const actions=document.createElement('div');actions.className='device-discovery-actions';
const bluetooth=document.createElement('button');bluetooth.type='button';bluetooth.textContent='Найти Bluetooth';
const status=document.createElement('div');status.className='device-discovery-status';status.setAttribute('role','status');status.setAttribute('aria-live','polite');
actions.append(bluetooth);card.append(heading,note,actions,status);
const usbPanel=panel.querySelector('.device-fabric-panel');
if(usbPanel)usbPanel.insertAdjacentElement('beforebegin',card);else panel.append(card);

bluetooth.addEventListener('click',async()=>{
 if(!window.isSecureContext||!navigator.bluetooth?.requestDevice){
  status.textContent='Bluetooth-поиск недоступен в этом браузере или на этой платформе. На iPhone/iPad Safari нужен отдельный VERSAL-компаньон на базе официальных системных API; можно использовать совместимое Android/настольное устройство.';
  return;
 }
 bluetooth.disabled=true;status.textContent='Открой системный выбор и выбери своё устройство…';
 try{
  const device=await navigator.bluetooth.requestDevice({acceptAllDevices:true});
  status.textContent='Обнаружено: '+(device.name||'Устройство без публичного имени')+'. Доступ выдан только для выбранного устройства. Для интеграции укажи модель в плане ниже; автоматические команды не отправлялись.';
 }catch(error){
  if(error?.name==='NotFoundError')status.textContent='Устройство не выбрано.';
  else if(error?.name==='NotAllowedError')status.textContent='Доступ отменён или запрещён. Никаких изменений не выполнено.';
  else status.textContent=error?.message||'Не удалось обнаружить Bluetooth-устройство.';
 }finally{bluetooth.disabled=false;}
});

shortcut.addEventListener('click',()=>{
 const tools=byId('toolsPanel');
 const nav= document.querySelector('.versal-bottom-nav [data-nav="tools"]');
 if(tools?.hidden)nav?.click();
 const launcher=byId('openDeviceSupport');
 if(panel.hidden)launcher?.click();
 panel.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'nearest'});
});
})();