(()=>{'use strict';
const $=s=>document.querySelector(s), panel=$('#versalModulesStatus');
const cfg=()=>({server:(localStorage.getItem('nexus_server')||'').replace(/\/+$/,''),token:localStorage.getItem('nexus_token')||''});
function say(message){if(panel)panel.textContent=message}
async function api(path,auth=true){const {server,token}=cfg();if(!server)throw new Error('Сначала укажи адрес сервера в Профиле.');const headers={};if(auth){if(!token)throw new Error('Для защищённой диагностики сначала сохрани доступ в Профиле.');headers.Authorization='Bearer '+token;}const r=await fetch(server+path,{headers,cache:'no-store'});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.detail||'HTTP '+r.status);return d}
async function security(){say('Проверяю доступность API и зарегистрированные маршруты…');try{const health=await api('/health',false);const registry=await api('/v1/capabilities/registry');const items=Array.isArray(registry.items)?registry.items:[];const registered=items.reduce((n,x)=>n+(Array.isArray(x.registered_endpoints)?x.registered_endpoints.length:0),0);const missing=items.reduce((n,x)=>n+(Array.isArray(x.missing_endpoints)?x.missing_endpoints.length:0),0);say('Проверка завершена.\nAPI: '+(health.status||'ответ получен')+'\nВозможностей в реестре: '+items.length+'\nЗарегистрированных маршрутов: '+registered+'\nОтсутствующих маршрутов: '+missing+'\nЭто базовая проверка конфигурации, не полноценный тест на проникновение.');}catch(e){say('Проверка не завершена: '+e.message)}}
async function analytics(){say('Собираю сводку API…');try{const [status,registry]=await Promise.all([api('/v1/status'),api('/v1/capabilities/registry')]);const features=Array.isArray(status.features)?status.features:[];const items=Array.isArray(registry.items)?registry.items:[];const available=items.filter(x=>x.status==='available').length;const partial=items.filter(x=>x.status==='partial').length;const planned=items.filter(x=>x.status==='planned').length;const total=items.length;const classified=available+partial+planned;say('Сводка VERSAL AI\nСервис: '+(status.service||'VERSAL AI')+'\nСтатус: '+(status.status||'ответ получен')+'\nМодель по умолчанию: '+(status.model||'не указана')+'\nФункций в API status: '+features.length+'\nВозможностей в реестре: '+total+'\nДоступно: '+available+'\nЧастично доступно: '+partial+'\nЗапланировано: '+planned+'\nПроверка суммы: '+classified+' из '+total+' классифицировано'+(classified===total?' — совпадает.':' — НЕ СОВПАДАЕТ!')+'\n\nДЕТАЛИ РЕЕСТРА:\n'+items.map(x=>{const missing=Array.isArray(x.missing_endpoints)?x.missing_endpoints:[];const registered=Array.isArray(x.registered_endpoints)?x.registered_endpoints:[];return (x.name||x.id)+' — '+(x.status_label||x.status)+'\n  Зарегистрировано: '+(registered.join(', ')||'нет')+'\n  Отсутствует: '+(missing.join(', ')||'нет')}).join('\n')+'\n\nЭто разные показатели: список функций API не равен числу возможностей.\nКлючи и секреты в отчёт не включаются.');}catch(e){say('Не удалось получить аналитику: '+e.message)}}
const PILLARS=[
 {name:'Долговременная память',ids:['memory','living_brain','project_workspaces'],note:'Проектная память и общая профильная память — разные уровни контекста.'},
 {name:'Интеллектуальное мышление',ids:['mathematical_reasoning','cognitive_council'],note:'Совет использует несколько проходов одной настроенной модели, а не независимые модели.'},
 {name:'Самостоятельные исследования',ids:['knowledge_research','research_cycle'],note:'Поиск зависит от провайдера; результаты проходят проверку и остаются на подтверждение.'},
 {name:'Саморазвитие',ids:['learning','evolution','mind_forge'],note:'Предложения можно анализировать автоматически, но применение требует человеческого решения.'},
 {name:'Мультиагентный анализ',ids:['cognitive_council'],note:'Роли разделяют задачи, но используют одну модель и не являются независимыми агентами.'},
 {name:'Научная лаборатория',ids:['scientific_modeling'],note:'Модели ограничены заданными формулами и параметрами; корректность исходной модели важна.'},
 {name:'Контроль ошибок',ids:['answer_verification','knowledge_auditor','code_review'],note:'Внутренняя проверка не заменяет независимую проверку фактов по первичным источникам.'},
 {name:'Персонализация',ids:['memory','project_workspaces'],forcePartial:true,note:'Текущая серверная профильная память не изолирована отдельными аккаунтами пользователей.'},
 {name:'Голосовой интеллект',ids:['speech'],note:'Обработка речи зависит от настроенного облачного провайдера.'},
 {name:'Мобильная оптимизация',ids:[],note:'Есть диагностика текущего браузера и PWA; это не нативное iOS-приложение и не доказательство тестирования всех устройств.'}
];
async function intelligenceCore(){
 const intelligenceStatus=$('#versalIntelligenceStatus');
 const intelligenceSay=message=>{if(intelligenceStatus)intelligenceStatus.textContent=message;};
 intelligenceSay('Проверяю десять направлений VERSAL Intelligence Core…');
 try{
  const registry=await api('/v1/capabilities/registry');
  const items=Array.isArray(registry.items)?registry.items:[];
  const lines=PILLARS.map((pillar,index)=>{
   const matched=pillar.ids.map(id=>items.find(item=>item.id===id)).filter(Boolean);
   let state='Не подтверждено API-реестром';
   if(matched.length){
    const states=matched.map(item=>item.status);
    if(states.every(value=>value==='available'))state='Доступно по API';
    if(pillar.forcePartial)state='Частично доступно';
    else if(states.some(value=>value==='available'||value==='partial'))state='Частично доступно';
    else if(states.some(value=>value==='planned'))state='Только планирование';
   }else if(index===9)state='Локальная диагностика устройства';
   const details=matched.map(item=>(item.name||item.id)+': '+(item.status_label||item.status)).join('; ');
   return (index+1)+'. '+pillar.name+' — '+state+'\n   '+(details||'Отдельная возможность не найдена в реестре.')+'\n   Ограничение: '+pillar.note;
  });
  intelligenceSay('VERSAL INTELLIGENCE CORE\nСверка с реальным API-реестром. Это диагностика, не обещание полной готовности.\n\n'+lines.join('\n\n')+'\n\nВозможностей в реестре: '+items.length+'. Неизвестные или неподтверждённые функции не помечаются как готовые.');
 }catch(e){intelligenceSay('Проверка Intelligence Core не завершена: '+e.message)}
}
window.versalRefreshIntelligenceCore=intelligenceCore;
$('#refreshIntelligenceCore')?.addEventListener('click',intelligenceCore);

document.querySelectorAll('[data-versal-module]').forEach(button=>button.addEventListener('click',()=>{
 const name=button.dataset.versalModule;
 if(name==='security')security();
 if(name==='analytics')analytics();

 if(name==='avatar'){$('#toolsPanel').hidden=true;$('#chat')?.scrollTo({top:0,behavior:'smooth'});say('3D-модуль открыт на главном экране.');}
 if(name==='creative'){const target=$('.versal-image-studio');target?.scrollIntoView({behavior:'smooth',block:'start'});}
 if(name==='servers'){$('#toolsPanel').hidden=true;document.querySelector('[data-nav="servers"]')?.click();}
}));
})();