const CACHE='nexus-pwa-v26';
const FILES=['./','./index.html','./style.css?v=26','./app.js?v=26','./manifest.webmanifest?v=26','./icon.svg?v=26'];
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
