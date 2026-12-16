(()=>{'use strict';
const $=id=>document.getElementById(id);
const panel=$('cognitiveHorizonsPanel'),trigger=$('openCognitiveHorizons');
if(!panel||!trigger)return;
const status=$('horizonsStatus'),planButton=$('horizonsPlan'),refreshButton=$('horizonsRefresh');
const safeGet=key=>{try{return window.localStorage.getItem(key)||'';}catch{return '';}};
const config=()=>({server:(safeGet('nexus_server')||'https://nexus-ai-api-5zcj.onrender.com').trim().replace(/\/+$/,''),token:safeGet('nexus_token')});
const node=(tag,cls,value)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(value!==undefined)n.textContent=value;return n;};
const setStatus=value=>{status.textContent=value;};
async function request(path,options={}){
 const {server,token}=config();if(!token)throw new Error('Сначала войди в VERSAL и сохрани доступ в профиле.');
 const response=await fetch(server+path,{...options,headers:{Authorization:'Bearer '+token,'Accept':'application/json','Content-Type':'application/json',...(options.headers||{})},cache:'no-store'});
 const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail||('Ошибка API: HTTP '+response.status));return data;
}
function renderInventory(data){
 const box=$('horizonsInventory');box.replaceChildren();
 box.append(node('h4','','Все 20 направлений'));
 for(const item of data.horizons||[]){const card=node('article','horizon-card');card.append(node('strong','',item.number+'. '+item.name),node('p','',item.purpose));box.append(card);}
 box.hidden=false;
}
function renderPipeline(items){
 const box=$('horizonsPipeline');box.replaceChildren();
 box.append(node('h4','','Маршрут выполнения между модулями VERSAL'));
 for(const item of items||[]){const card=node('article','horizon-card');card.append(node('strong','',item.stage+'. '+item.name),node('p','',item.endpoint),node('small','',item.gate));box.append(card);}
 box.hidden=!items?.length;
}
function renderPlan(data){
 const box=$('horizonsResults');box.replaceChildren();
 box.append(node('h4','','План развития · выбрано '+data.selected_count+' из 20'));
 for(const item of data.selected_horizons||[]){const card=node('article','horizon-card');card.append(node('strong','',item.number+'. '+item.name),node('p','',item.purpose),node('small','', 'Результат: '+item.deliverable));box.append(card);}
 renderPipeline(data.handoff_pipeline);
 if(data.uncertainty_register?.length)box.append(node('p','horizon-warning','Что нужно уточнить: '+data.uncertainty_register.join(' · ')));
 box.append(node('p','horizon-policy','Политика: без вызовов провайдеров, записи памяти, выполнения кода и изменений production. Одобрение человека обязательно.'));
 box.hidden=false;
}
async function loadStatus(){
 refreshButton.disabled=true;setStatus('Проверяю API и загружаю 20 направлений…');
 try{const data=await request('/v1/horizons/status');renderInventory(data);setStatus('Модуль доступен: '+data.count+' направлений, версия '+data.version+'. Маршрут модулей: '+(data.integration?.handoff_pipeline_available?'подготовлен':'не подтверждён')+'.');}
 catch(error){setStatus('Не удалось проверить модуль: '+error.message);}
 finally{refreshButton.disabled=false;}
}
function show(open){panel.hidden=!open;trigger.setAttribute('aria-expanded',String(open));if(open)loadStatus();}
trigger.addEventListener('click',()=>show(panel.hidden));
$('closeCognitiveHorizons')?.addEventListener('click',()=>show(false));
refreshButton.addEventListener('click',loadStatus);
planButton.addEventListener('click',async()=>{
 const objective=$('horizonsObjective').value.trim();if(objective.length<3){setStatus('Опиши цель минимум тремя символами.');return;}
 planButton.disabled=true;$('horizonsResults').hidden=true;setStatus('Формирую план по 20 направлениям…');
 try{const evidence=$('horizonsEvidence').value.split(/\n+/).map(x=>x.trim()).filter(Boolean).slice(0,30);
 const data=await request('/v1/horizons/plan',{method:'POST',body:JSON.stringify({objective,context:$('horizonsContext').value,constraints:[],evidence,stakes:$('horizonsStakes').value,max_horizons:20})});
 renderPlan(data);setStatus('План сформирован. Это проектный план, а не результат уже выполненных исследований.');}
 catch(error){setStatus('Не удалось построить план: '+error.message);}
 finally{planButton.disabled=false;}
});
})();