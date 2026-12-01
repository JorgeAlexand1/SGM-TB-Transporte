/* Service worker de la app pública SGM-TB: permite instalarla y abrirla sin conexión con los últimos datos. */
const CACHE = 'sgmtb-app-v2';
const ARCHIVOS = ['./index.html', './app.css', './app.js', './manifest.json',
                  './icono.svg', './icono-192.png', './icono-512.png'];
const URL_DATOS = '/transporte/consulta/datos';

self.addEventListener('install', (ev) => {
    ev.waitUntil(caches.open(CACHE).then((c) => c.addAll(ARCHIVOS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (ev) => {
    ev.waitUntil(caches.keys()
        .then((claves) => Promise.all(claves.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
        .then(() => self.clients.claim()));
});

// Red primero (siempre datos y versión nuevos); si no hay red, lo último guardado.
self.addEventListener('fetch', (ev) => {
    const url = new URL(ev.request.url);
    if (ev.request.method !== 'GET' || url.origin !== self.location.origin) { return; }
    const esApp = url.pathname.startsWith(new URL('./', self.registration.scope).pathname);
    const esDatos = url.pathname === URL_DATOS;
    if (!esApp && !esDatos) { return; }
    ev.respondWith(fetch(ev.request).then((resp) => {
        if (resp.ok) {
            const copia = resp.clone();
            caches.open(CACHE).then((c) => c.put(ev.request, copia));
        }
        return resp;
    }).catch(() => caches.match(ev.request, { ignoreSearch: true })));
});
