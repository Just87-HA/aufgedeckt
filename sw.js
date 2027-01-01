// Seite: erst Netz, sonst Speicher. Bilder und Schrift: erst Speicher.
const CACHE="aufgedeckt-v2";
const FILES=["./","index.html","peerjs.min.js","qrcode.js","fonts/montserrat900.woff2"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting()))});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n.startsWith("aufgedeckt-")&&n!==CACHE).map(n=>caches.delete(n)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{
  const r=e.request,u=new URL(r.url);
  if(r.method!=="GET"||u.origin!==location.origin)return;
  const key=u.origin+u.pathname;
  const net=()=>fetch(r).then(res=>{if(res.ok){const k=res.clone();caches.open(CACHE).then(c=>c.put(key,k))}return res});
  const hit=()=>caches.match(key,{cacheName:CACHE});
  if(/\/(bilder|fonts)\//.test(u.pathname))e.respondWith(hit().then(s=>s||net()));
  else e.respondWith(net().catch(()=>hit().then(s=>s||Response.error())));
});
