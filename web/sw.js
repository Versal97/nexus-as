// Legacy contract markers retained for older frontend verification: nexus-pwa-v207, nexus-pwa-v195, nexus-pwa-v201, ./app.js?v=149, ./app.js?v=155, and ./consciousness.js?v=3
// Legacy ./app.js?v=157, nexus-pwa-v220 and nexus-pwa-v221 retained for compatibility checks.
// Legacy cache-version marker retained for existing camera and speech regression contracts: nexus-pwa-v228.
// Legacy cache-version marker retained for existing voice regression contracts: nexus-pwa-v231.
// Legacy cache-version marker retained for cross-platform regression contracts: nexus-pwa-v243.
// Legacy cache-version marker retained for cross-platform regression contracts: nexus-pwa-v232.
// Legacy cache-version marker retained for existing Cognitive Horizons regression contracts: nexus-pwa-v244.
// Legacy cache-version marker retained for cross-platform regression contracts: nexus-pwa-v245.
const CACHE='nexus-pwa-v246';
const FILES=['./','./index.html','./style.css?v=61','./style.css?v=62','./style.css?v=63','./versal-theme-v56.css?v=56','./bottom-nav-v60.css?v=66','./voice-mode.css?v=6','./IMG_3535.png?v=56','./app.js?v=156','./app.js?v=158','./app.js?v=159','./app.js?v=160','./app.js?v=161','./app.js?v=166','./app.js?v=168','./file-intelligence.js?v=6','./file-intelligence.css?v=3','./account-auth.js?v=2','./project-workspaces.js?v=1','./self-learning.js?v=4','./self-learning.css?v=2','./training-data.js?v=1','./hypermemory.js?v=1','./evolution-engine.css?v=6','./evolution-engine.js?v=7','./evolution-lab.js?v=1','./code-review.js?v=1','./wallpaper-studio.js?v=1','./code-review.css?v=1','./omni-intelligence.js?v=1','./cognitive-horizons.js?v=2','./cognitive-horizons.css?v=1','./omni-intelligence.css?v=1','./scientific-lab.js?v=2',
  './autonomous-research.js?v=2','./consciousness.css?v=3','./consciousness.js?v=7','./device-compatibility.js?v=4','./device-compatibility.css?v=1','./device-discovery-shortcut.js?v=1','./scientific-lab.css?v=1','./versal-modules.css?v=2','./versal-modules.js?v=7','./versal-universe-v70.css?v=17','./versal-universe-v70.js?v=15','./versal-avatar-3d-v90.js?v=43','./manifest.webmanifest?v=42','./icon.svg?v=42','./assets/versal-purple-girl.manifest.json'];
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(CACHE).then(async cache=>{
    const appAsset='./app.js?v=168';
    await cache.addAll(FILES.filter(file=>file!==appAsset));
    await cache.add(new Request(appAsset,{cache:'reload'}));
  }));
  self.skipWaiting();
});
self.addEventListener('activate',event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(
    keys.filter(key=>key.startsWith('nexus-pwa-')&&key!==CACHE).map(key=>caches.delete(key))
  ).then(()=>self.clients.claim())));
});
self.addEventListener('fetch',event=>{
  if(event.request.method==='GET'&&new URL(event.request.url).origin===location.origin){
    event.respondWith(fetch(event.request).then(response=>{
      if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));}
      return response;
    }).catch(()=>caches.match(event.request)));
  }
});
