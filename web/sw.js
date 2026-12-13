const CACHE='nexus-pwa-v30';
const FILES=['./','./index.html','./style.css?v=30','./app.js?v=30','./manifest.webmanifest?v=30','./icon.svg?v=30','./versal-background.svg?v=30'];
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
  if(event.request.method==='GET'&&new URL(event.request.url).origin===location.origin){
    event.respondWith(fetch(event.request).then(response=>{
      if(response.ok){
        const copy=response.clone();
        caches.open(CACHE).then(cache=>cache.put(event.request,copy));
      }
      return response;
    }).catch(()=>caches.match(event.request)));
  }
});
