const CACHE='nexus-pwa-v163';
const FILES=['./','./index.html','./style.css?v=57','./versal-theme-v56.css?v=56','./bottom-nav-v60.css?v=66','./IMG_3535.png?v=56','./app.js?v=135','./account-auth.js?v=2','./project-workspaces.js?v=1','./self-learning.js?v=4','./self-learning.css?v=1','./evolution-engine.css?v=6','./evolution-engine.js?v=7','./evolution-lab.js?v=1','./code-review.js?v=1','./wallpaper-studio.js?v=1','./code-review.css?v=1','./scientific-lab.js?v=2',
  './autonomous-research.js?v=2','./device-compatibility.js?v=3','./scientific-lab.css?v=1','./versal-modules.css?v=2','./versal-modules.js?v=7','./versal-universe-v70.css?v=17','./versal-universe-v70.js?v=15','./versal-avatar-3d-v90.js?v=43','./manifest.webmanifest?v=42','./icon.svg?v=42','./assets/versal-purple-girl.manifest.json'];
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(FILES)));
  self.skipWaiting();
});
self.addEventListener('activate',event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(
    keys.filter(key=>key.startsWith('nexus-pwa-')&&key!==CACHE).map(key=>caches.delete(key))
  ).then(()=>self.clients.claim())));
});
self.addEventListener('fetch',event=>{
  const requestUrl=new URL(event.request.url);
  if(event.request.method==='GET'&&requestUrl.origin===location.origin){
    if(requestUrl.searchParams.has('reset_token')){
      event.respondWith(fetch(event.request,{cache:'no-store'}));
      return;
    }
    event.respondWith(fetch(event.request).then(response=>{
      if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));}
      return response;
    }).catch(()=>caches.match(event.request)));
  }
});
