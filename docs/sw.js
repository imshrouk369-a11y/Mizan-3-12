/* Offline support for the installed website. Bump CACHE when the app files change. */
var CACHE='mizan-v8';
var FILES=['./','index.html','fonts.css','manifest.webmanifest','icons/icon-192.png','icons/icon-512.png','icons/icon-maskable-512.png','icons/apple-touch-icon.png','media/tutorial.mp4','media/tutorial-poster.jpg','fonts/ibm-plex-sans-arabic-arabic-400-normal.woff2','fonts/ibm-plex-sans-arabic-arabic-500-normal.woff2','fonts/ibm-plex-sans-arabic-arabic-600-normal.woff2','fonts/ibm-plex-sans-arabic-latin-400-normal.woff2','fonts/ibm-plex-sans-arabic-latin-500-normal.woff2','fonts/ibm-plex-sans-arabic-latin-600-normal.woff2','fonts/readex-pro-arabic-500-normal.woff2','fonts/readex-pro-arabic-600-normal.woff2','fonts/readex-pro-latin-500-normal.woff2','fonts/readex-pro-latin-600-normal.woff2'];
self.addEventListener('install',function(e){
  e.waitUntil(caches.open(CACHE).then(function(c){return c.addAll(FILES);}).then(function(){return self.skipWaiting();}));
});
self.addEventListener('activate',function(e){
  e.waitUntil(caches.keys().then(function(ks){
    return Promise.all(ks.filter(function(k){return k!==CACHE;}).map(function(k){return caches.delete(k);}));
  }).then(function(){return self.clients.claim();}));
});
self.addEventListener('fetch',function(e){
  if(e.request.method!=='GET') return;
  var range=e.request.headers.get('range');
  if(range){ /* video seeking: answer byte ranges from the cached file so it also plays offline */
    e.respondWith(caches.match(e.request,{ignoreSearch:true}).then(function(hit){
      if(!hit) return fetch(e.request);
      return hit.arrayBuffer().then(function(buf){
        var m=/bytes=(\d*)-(\d*)/.exec(range)||[],a=+m[1]||0,b=m[2]?Math.min(+m[2],buf.byteLength-1):buf.byteLength-1;
        return new Response(buf.slice(a,b+1),{status:206,headers:{'Content-Type':hit.headers.get('Content-Type')||'video/mp4','Content-Range':'bytes '+a+'-'+b+'/'+buf.byteLength,'Content-Length':String(b-a+1),'Accept-Ranges':'bytes'}});
      });
    }));
    return;
  }
  e.respondWith(caches.match(e.request,{ignoreSearch:true}).then(function(hit){
    var net=fetch(e.request).then(function(r){
      if(r&&r.ok&&new URL(e.request.url).origin===location.origin){var cp=r.clone();caches.open(CACHE).then(function(c){c.put(e.request,cp);});}
      return r;
    }).catch(function(){return hit;});
    return hit||net;
  }));
});
