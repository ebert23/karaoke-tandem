import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { completarConexion } from "../lib/spotify.js";

// Spotify devuelve a la persona acá (/spotify?code=…&state=…) después de que
// acepta conectar su cuenta. Se canjea el código y se vuelve a donde estaba.
export default function SpotifyCallback() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const hecho = useRef(false); // StrictMode monta dos veces: el código sirve una sola

  useEffect(() => {
    if (hecho.current) return;
    hecho.current = true;
    completarConexion(new URLSearchParams(window.location.search))
      .then((volverA) => navigate(volverA, { replace: true }))
      .catch((e) => setError(e.message));
  }, [navigate]);

  return (
    <div className="min-h-screen flex flex-col items-center justify-center gap-4 p-8 text-center">
      {error ? (
        <>
          <p className="text-white/70">{error}</p>
          <Link to="/" className="btn-ghost">
            Volver a las canciones
          </Link>
        </>
      ) : (
        <p className="text-white/50">Conectando con Spotify…</p>
      )}
    </div>
  );
}
