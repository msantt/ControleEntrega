/* Service worker do ControleEntrega (o que torna o app "instalável").
 *
 * Regras, de propósito simples:
 *  - API (tudo que não é arquivo do front): NUNCA passa pelo cache. Dado de
 *    expedição velho é pior que nenhum dado — sem rede, a tela avisa
 *    "Sem conexão com o servidor".
 *  - /assets/* (JS/CSS com hash no nome): cache primeiro. O nome muda a cada
 *    build, então nunca fica versão velha.
 *  - Navegação (abrir/F5): rede primeiro; sem rede, mostra a casca do app
 *    do cache (que por sua vez mostra o aviso de conexão).
 * Trocar CACHE (a cada versão) apaga os caches antigos no "activate".
 */
const CACHE = 'controle-entrega-v6.3.0'
const CASCA = ['/index.html', '/manifest.webmanifest', '/logo.png', '/icons/icon-192.png']

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CASCA)).then(() => self.skipWaiting()))
})

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((nomes) => Promise.all(nomes.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (e) => {
  const req = e.request
  const url = new URL(req.url)
  if (req.method !== 'GET' || url.origin !== self.location.origin) return

  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(() => caches.match('/index.html')))
    return
  }
  if (url.pathname.startsWith('/assets/') || url.pathname.startsWith('/icons/')) {
    e.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res.ok) { const copia = res.clone(); caches.open(CACHE).then((c) => c.put(req, copia)) }
        return res
      })),
    )
  }
  // qualquer outra coisa (API, WebSocket, /docs): segue direto para a rede
})
