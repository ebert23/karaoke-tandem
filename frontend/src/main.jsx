import React from "react";
import ReactDOM from "react-dom/client";
import { HashRouter } from "react-router-dom";
import { registerSW } from "virtual:pwa-register";
import App from "./App.jsx";
import { completarConexion } from "./lib/spotify.js";
import "./index.css";

const actualizarApp = registerSW({
  immediate: true,
  onNeedRefresh() {
    actualizarApp(true);
  },
});

// Spotify devuelve a la persona a /spotify?code=…&state=… (una ruta real del
// servidor), pero la app usa HashRouter (#/…): esa ruta nunca llegaba a
// React Router y la conexión se perdía. Se resuelve acá, antes de montar la
// app, y se vuelve a la pantalla de la app. Si falla, el motivo queda
// guardado y lo muestra el recuadro de Spotify.
if (window.location.pathname === "/spotify") {
  document.getElementById("root").innerHTML =
    '<p style="min-height:100vh;display:flex;align-items:center;justify-content:center;color:rgba(255,255,255,.55);font-family:system-ui">Conectando con Spotify…</p>';
  completarConexion(new URLSearchParams(window.location.search))
    .then((volverA) => window.location.replace(`/#${volverA}`))
    .catch(() => window.location.replace("/#/"));
} else {
  ReactDOM.createRoot(document.getElementById("root")).render(
    <React.StrictMode>
      <HashRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <App />
      </HashRouter>
    </React.StrictMode>
  );
}
