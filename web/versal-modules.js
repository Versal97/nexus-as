(()=>{'use strict';
const $=s=>document.querySelector(s), panel=$('#versalModulesStatus');
const cfg=()=>({server:(localStorage.getItem('nexus_server')||'').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
function say(message){if(panel)panel.textContent=message}
async function api(path,auth=true){const {server,token}=cfg();if(!server)throw new Error('Сначала укажи адрес сервера в Профиле.');const headers={};if(auth){if(!token)throw new Error('Для защищённой диагностики сначала сохрани доступ в Профиле.');headers.Authorization='Bearer '+token;}const r=await fetch(server+path,{headers,cache:'no-store'});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.detail||'HTTP '+r.status);return d}
async function security(){say('Проверяю доступность API и зарегистрированные маршруты…');try{const health=await api('/health',false);const registry=await api('/v1/capabilities/registry');const items=Array.isArray(registry.items)?registry.items:[];const registered=items.reduce((n,x)=>n+(Array.isArray(x.registered_endpoints)?x.registered_endpoints.length:0),0);const missing=items.reduce((n,x)=>n+(Array.isArray(x.missing_endpoints)?x.missing_endpoints.length:0),0);say('Проверка завершена.\nAPI: '+(health.status||'ответ получен')+'\nВозможностей в реестре: '+items.length+'\nЗарегистрированных маршрутов: '+registered+'\nОтсутствующих маршрутов: '+missing+'\nЭто базовая проверка конфигурации, не полноценный тест на проникновение.');}catch(e){say('Проверка не завершена: '+e.message)}}
async function analytics(){say('Собираю сводку API…');try{const [status,registry]=await Promise.all([api('/v1/status'),api('/v1/capabilities/registry')]);const features=Array.isArray(status.features)?status.features:[];const items=Array.isArray(registry.items)?registry.items:[];const available=items.filter(x=>x.status==='available').length;const partial=items.filter(x=>x.status==='partial').length;const planned=items.filter(x=>x.status==='planned').length;say('Сводка VERSAL AI\nСервис: '+(status.service||'VERSAL AI')+'\nСтатус: '+(status.status||'ответ получен')+'\nМодель по умолчанию: '+(status.model||'не указана')+'\nФункций API: '+features.length+'\nДоступно: '+available+'\nЧастично доступно: '+partial+'\nЗапланировано: '+planned+'\nКлючи и секреты в отчёт не включаются.');}catch(e){say('Не удалось получить аналитику: '+e.message)}}
document.querySelectorAll('[data-versal-module]').forEach(button=>button.addEventListener('click',()=>{
 const name=button.dataset.versalModule;
 if(name==='security')security();
 if(name==='analytics')analytics();
 if(name==='avatar'){$('#toolsPanel').hidden=true;$('#chat')?.scrollTo({top:0,behavior:'smooth'});say('3D-модуль открыт на главном экране.');}
 if(name==='creative'){const target=$('.versal-image-studio');target?.scrollIntoView({behavior:'smooth',block:'start'});}
 if(name==='servers'){$('#toolsPanel').hidden=true;document.querySelector('[data-nav="servers"]')?.click();}
}));
})();