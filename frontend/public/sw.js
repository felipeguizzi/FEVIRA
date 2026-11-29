/* Service worker do Fevira: permite instalar o app (PWA) e abrir a interface sem conexão.
   As chamadas à API nunca são armazenadas em cache (dados de saúde e pagamento). */
const CACHE = "fevira-v1";
const ESSENCIAIS = ["/", "/manifest.webmanifest", "/icone.svg", "/icone-192.png"];

self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(CACHE).then((c) => c.addAll(ESSENCIAIS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches.keys().then((chaves) => Promise.all(chaves.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (evento) => {
  const url = new URL(evento.request.url);
  if (evento.request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) {
    return;
  }
  if (evento.request.mode === "navigate") {
    evento.respondWith(fetch(evento.request).catch(() => caches.match("/")));
    return;
  }
  evento.respondWith(
    caches.match(evento.request).then((salvo) =>
      salvo || fetch(evento.request).then((resposta) => {
        if (resposta.ok && url.pathname.startsWith("/assets/")) {
          const copia = resposta.clone();
          caches.open(CACHE).then((c) => c.put(evento.request, copia));
        }
        return resposta;
      }),
    ),
  );
});
