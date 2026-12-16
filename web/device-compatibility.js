(()=>{'use strict';
const root=document.getElementById('deviceCompatibilityResult');if(!root)return;
const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const check=(label,ok,detail)=>({label,ok,detail});
function run(){
 root.replaceChildren();
 const ua=navigator.userAgent||'',touch=Number(navigator.maxTouchPoints||0),ios=/iPhone|iPad|iPod/i.test(ua)||(/Macintosh/i.test(ua)&&touch>1),android=/Android/i.test(ua);
 const platform=ios?( /iPad/i.test(ua)||(/Macintosh/i.test(ua)&&touch>1)?'iPad / iPadOS':'iPhone / iOS'):android?'Android':/Windows/i.test(ua)?'Windows':/Macintosh|Mac OS X/i.test(ua)?'macOS':/Linux/i.test(ua)?'Linux':'Другое устройство';
 const browser=/CriOS/i.test(ua)?'Chrome на iOS':/FxiOS/i.test(ua)?'Firefox на iOS':/Edg/i.test(ua)?'Microsoft Edge':/Chrome|Chromium/i.test(ua)?'Chrome / Chromium':/Firefox/i.test(ua)?'Firefox':/Safari/i.test(ua)?'Safari':'не определён';
 const storage=(()=>{try{const k='versal_device_check';localStorage.setItem(k,'1');localStorage.removeItem(k);return true;}catch{return false;}})();
 const checks=[
  check('Локальное хранилище',storage,storage?'Доступно в текущем браузере':'Недоступно или запрещено настройками'),
  check('Service Worker / PWA','serviceWorker' in navigator,'Поддержка офлайн-кэша браузером'),
  check('HTTPS / безопасный контекст',window.isSecureContext,'Нужен для ряда возможностей браузера'),
  check('Сенсорный экран',touch>0||matchMedia('(pointer: coarse)').matches,touch+' точек касания'),
  check('Адаптивный viewport',!!document.querySelector('meta[name="viewport"]'),innerWidth+' × '+innerHeight+' CSS px'),
 ];
 root.append(el('div','device-summary',platform+' · '+browser));
 root.append(el('p','device-meta','Экран: '+innerWidth+' × '+innerHeight+' · масштаб пикселей: '+(devicePixelRatio||1)+' · сенсорных точек: '+touch));
 for(const item of checks){
  const row=el('div','device-check');row.append(el('span',item.ok?'device-pass':'device-warn',item.ok?'✓':'!'),el('div','',item.label),el('small','',item.detail));root.append(row);
 }
 const targets=el('div','device-targets');
 targets.append(el('h4','','Целевые платформы VERSAL AI'));
 for(const item of [
  ['iPhone / iOS','Адаптивный веб-интерфейс и установка через Safari → «На экран Домой».'],
  ['iPad / iPadOS','Планшетная ширина, ориентации и сенсорное управление.'],
  ['Android','Chrome и установка PWA при поддержке браузера.'],
  ['Windows / macOS / Linux','Настольные браузеры, мышь, клавиатура и масштабирование.']
 ]){const row=el('div','device-target');row.append(el('strong','',item[0]),el('small','',item[1]));targets.append(row);}
 root.append(targets);
 root.append(el('p','device-meta','Это диагностика текущего браузера, а не подтверждение тестирования всех моделей устройств. Полная совместимость требует проверки на физических устройствах и в разных браузерах.'));
}
document.getElementById('runDeviceCompatibility')?.addEventListener('click',run);
const deviceTrigger=document.getElementById('openDeviceSupport');
deviceTrigger?.addEventListener('click',()=>{
 const section=document.getElementById('deviceCompatibility');
 if(!section)return;
 section.hidden=!section.hidden;
 deviceTrigger.setAttribute('aria-expanded',String(!section.hidden));
 if(!section.hidden){run();section.scrollIntoView({behavior:'smooth',block:'start'});}
});
})();