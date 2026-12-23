// Service Worker — Italiennes
// Fonctionnement hors ligne :
//  - réseau d'abord pour la page (index.html, manifest.json) → les mises à jour arrivent toujours,
//    repli sur le cache si pas de connexion ;
//  - cache d'abord pour les répliques pré-générées (tts_cache/*.mp3) ;
//  - Google Fonts en stale-while-revalidate ;
//  - aucune autre requête externe n'est interceptée (Firebase, ElevenLabs, Azure, workers.dev…).

const CACHE = 'italiennes-v2';
const ASSETS = ['./', './index.html', './manifest.json'];

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE)
      .then(c => c.addAll(ASSETS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function putInCache(req, res) {
  if (res && (res.ok || res.type === 'opaque')) {
    const copy = res.clone();
    caches.open(CACHE).then(c => c.put(req, copy)).catch(() => {});
  }
  return res;
}

const DELAI_MS = 4000; // réseau très lent (loge, coulisses) : on ouvre la copie gardée, la mise à jour se fait derrière

async function networkFirst(e, fallbackUrl) {
  const req = e.request;
  const net = fetch(req).then(res => (res.ok ? putInCache(req, res) : res));
  const copie = async () => {
    const cache = await caches.open(CACHE);
    return await cache.match(req, { ignoreSearch: true })
      || (fallbackUrl && (await cache.match(fallbackUrl) || await cache.match('./')));
  };
  e.waitUntil(net.catch(() => {})); // laisse finir le téléchargement même si la copie a servi
  try {
    const res = await Promise.race([net, new Promise(ok => setTimeout(ok, DELAI_MS))]);
    return res || await copie() || await net;
  } catch (err) {
    const hit = await copie();
    if (hit) return hit;
    throw err;
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) putInCache(req, res);
  return res;
}

async function staleWhileRevalidate(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  const net = fetch(req).then(res => putInCache(req, res)).catch(() => null);
  if (hit) return hit;
  const res = await net;
  if (res) return res;
  return Response.error();
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Google Fonts : seule exception externe
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(staleWhileRevalidate(req));
    return;
  }

  // Toute autre requête externe → réseau direct, sans cache
  if (url.origin !== self.location.origin) return;

  // Répliques audio pré-générées : cache d'abord
  if (/\/tts_cache\/[^/]+\.mp3$/i.test(url.pathname)) {
    e.respondWith(cacheFirst(req));
    return;
  }

  // Navigation, index.html, manifest.json : réseau d'abord
  if (req.mode === 'navigate' || /\/(index\.html|manifest\.json)?$/i.test(url.pathname)) {
    e.respondWith(networkFirst(e, './index.html'));
    return;
  }

  // Autres ressources du même domaine : réseau d'abord avec repli cache
  e.respondWith(networkFirst(e));
});
