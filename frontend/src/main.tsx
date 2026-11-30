import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { ProvedorAuth } from "./auth";
import { ProvedorToast } from "./components/ui";
import { ehAppNativo } from "./plataforma";
import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "@fontsource-variable/bricolage-grotesque/opsz.css";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <ProvedorToast>
        <ProvedorAuth>
          <App />
        </ProvedorAuth>
      </ProvedorToast>
    </BrowserRouter>
  </StrictMode>,
);

// PWA: registra o service worker somente na versão compilada (permite instalar no Android/iOS/desktop).
// No aplicativo Android a interface já vem instalada no APK, então o service worker não é usado.
if ("serviceWorker" in navigator && import.meta.env.PROD && !ehAppNativo()) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
