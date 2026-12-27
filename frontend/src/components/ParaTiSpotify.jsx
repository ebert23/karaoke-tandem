import React, { useEffect, useState } from "react";
import { api } from "../lib/api.js";
import { conectado, desconectar, iniciarConexion, misCanciones, spotifyDisponible, ultimoError } from "../lib/spotify.js";
import { recomendar } from "../lib/spotifyMatch.js";

// Recomendaciones a partir de lo que la persona escucha en Spotify: qué
// canciones de la lista del grupo ya se sabe, y cuáles le faltaría agregar.
// Lo que escucha se lee y se cruza acá, en el celular; no se guarda en el
// servidor.
export default function ParaTiSpotify({ idUsuario, version, onAgregar, onVer }) {
  const [estaConectado, setEstaConectado] = useState(conectado);
  const [estado, setEstado] = useState("listo"); // listo | cargando | error
  // Si la vuelta desde Spotify falló, el motivo se muestra acá.
  const [error, setError] = useState(ultimoError);
  const [recs, setRecs] = useState(null);
  const [leidas, setLeidas] = useState(0);
  const [refrescar, setRefrescar] = useState(0);

  useEffect(() => {
    if (!estaConectado) return;
    let vivo = true;
    setEstado((e) => (recs ? e : "cargando"));
    Promise.all([misCanciones({ refrescar: refrescar > 0 }), api.canciones({ id_usuario: idUsuario })])
      .then(([spotify, catalogo]) => {
        if (!vivo) return;
        setLeidas(spotify.canciones.length);
        setRecs(recomendar(spotify, catalogo));
        setEstado("listo");
      })
      .catch((e) => {
        if (!vivo) return;
        setError(e.message);
        setEstado("error");
        if (!conectado()) setEstaConectado(false);
      });
    return () => {
      vivo = false;
    };
    // version: Semana la sube al agregar una canción, para recalcular.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [estaConectado, idUsuario, version, refrescar]);

  if (!spotifyDisponible()) return null;

  if (!estaConectado) {
    return (
      <div className="card p-4 flex items-center gap-3 flex-wrap">
        <div className="flex-1 min-w-[200px]">
          <p className="font-semibold">¿Qué canciones ya te sabes?</p>
          <p className={`text-sm ${error ? "text-neon-pinklight" : "text-white/50"}`} role={error ? "alert" : undefined}>
            {error || "Conecta tu Spotify y te mostramos las que escuchas, para cantarlas o agregarlas."}
          </p>
        </div>
        <button
          type="button"
          // La app usa HashRouter: la pantalla actual está en el hash (#/…).
          onClick={() => iniciarConexion(window.location.hash.replace(/^#/, "") || "/")}
          className="spotify-boton rounded-full bg-[#1ed760] text-black font-semibold px-5 py-2.5 text-sm"
        >
          Conectar Spotify
        </button>
      </div>
    );
  }

  const sinNada = recs && recs.enLista.length === 0 && recs.paraAgregar.length === 0;

  return (
    <section className="card p-4 flex flex-col gap-3" aria-label="Recomendaciones según tu Spotify">
      <div className="flex items-center justify-between gap-2">
        <p className="font-semibold flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-[#1ed760]" aria-hidden="true" />
          Para ti, según tu Spotify
        </p>
        <span className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => setRefrescar((n) => n + 1)}
          disabled={estado === "cargando"}
          className="text-xs text-white/40 hover:text-white/70 disabled:opacity-40"
        >
          Actualizar
        </button>
        <button
          type="button"
          onClick={() => {
            desconectar();
            setRecs(null);
            setError("");
            setEstaConectado(false);
          }}
          className="text-xs text-white/40 hover:text-white/70"
        >
          Desconectar
        </button>
        </span>
      </div>

      {estado === "cargando" && (
        <div className="flex gap-2" aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="h-14 w-44 shrink-0 rounded-xl bg-white/[0.05] animate-pulse" />
          ))}
        </div>
      )}

      {estado === "error" && <p className="text-sm text-white/50">{error}</p>}

      {sinNada && (
        <p className="text-sm text-white/50">
          {leidas === 0
            ? "Spotify no nos devolvió canciones tuyas todavía. Si recién empezaste a usar esta cuenta, dale \"Me gusta\" a unas canciones o arma una playlist y toca Actualizar."
            : `Leímos ${leidas} canciones de tu Spotify, pero todas ya están en la lista y no encontramos más para sugerirte.`}
        </p>
      )}

      {recs?.enLista.length > 0 && (
        <div>
          <p className="text-[11px] uppercase tracking-widest text-white/40 mb-1.5">Ya están en la lista</p>
          <div className="flex gap-1.5 overflow-x-auto no-scrollbar -mx-1 px-1">
            {recs.enLista.map(({ cancion, porque }) => (
              <button
                key={cancion.id}
                type="button"
                onClick={() => onVer(cancion)}
                className="chip shrink-0 hover:!border-[#1ed760]/50"
                title={porque === "artista" ? `Escuchas a ${cancion.artista}` : "La escuchas en Spotify"}
              >
                {cancion.titulo} <span className="text-white/40">— {cancion.artista}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {recs?.paraAgregar.length > 0 && (
        <div>
          <p className="text-[11px] uppercase tracking-widest text-white/40 mb-1.5">Te las sabes, agrégalas</p>
          <div className="flex gap-2 overflow-x-auto no-scrollbar -mx-1 px-1 pb-0.5">
            {recs.paraAgregar.map((t) => (
              <button
                key={`${t.titulo}-${t.artista}`}
                type="button"
                onClick={() => onAgregar(t)}
                className="spotify-tarjeta shrink-0 w-52 flex items-center gap-2.5 rounded-xl border border-white/10 bg-white/[0.04] p-2 text-left"
              >
                {t.imagen ? (
                  <img src={t.imagen} alt="" className="w-10 h-10 rounded-md object-cover shrink-0" loading="lazy" />
                ) : (
                  <span className="w-10 h-10 rounded-md bg-white/10 shrink-0" aria-hidden="true" />
                )}
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold truncate">{t.titulo}</span>
                  <span className="block text-xs text-white/50 truncate">{t.artista}</span>
                </span>
                <span className="text-lg text-white/60 shrink-0" aria-hidden="true">
                  +
                </span>
                <span className="sr-only">Agregar</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
