import React, { useState } from "react";
import { api } from "../lib/api.js";
import { recomendar } from "../lib/spotifyMatch.js";

// Pegar el link de una playlist pública de Spotify y elegir qué canciones
// sumar a la lista. La lee el servidor con el permiso de la app, así que
// sirve para cualquiera del grupo, sin iniciar sesión en Spotify.
export default function ImportarPlaylist({ idUsuario, onAgregar, onVer }) {
  const [abierto, setAbierto] = useState(false);
  const [link, setLink] = useState("");
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const [resultado, setResultado] = useState(null); // {nombre, enLista, paraAgregar}

  async function leer(e) {
    e?.preventDefault();
    if (!link.trim()) return;
    setCargando(true);
    setError("");
    try {
      const [pl, catalogo] = await Promise.all([api.playlistSpotify(link.trim()), api.canciones({ id_usuario: idUsuario })]);
      const spotify = { canciones: pl.canciones.map((c) => ({ ...c, artistas: [c.artista] })), artistas: [] };
      const r = recomendar(spotify, catalogo, { maxAgregar: 200, maxEnLista: 200 });
      setResultado({ nombre: pl.nombre, total: pl.canciones.length, ...r });
    } catch (err) {
      setError(
        err.status === 503
          ? "La importación de playlists todavía no está configurada en el servidor (falta el Client Secret de Spotify)."
          : err.message
      );
    } finally {
      setCargando(false);
    }
  }

  if (!abierto) {
    return (
      <button
        type="button"
        onClick={() => setAbierto(true)}
        className="spotify-tarjeta self-start text-sm text-white/60 hover:text-white rounded-full border border-white/10 px-4 py-2"
      >
        <span className="inline-block w-2 h-2 rounded-full bg-[#1ed760] mr-2" aria-hidden="true" />
        Importar una playlist de Spotify
      </button>
    );
  }

  return (
    <section className="card p-4 flex flex-col gap-3" aria-label="Importar playlist de Spotify">
      <div className="flex items-center justify-between gap-2">
        <p className="font-semibold">Importar una playlist de Spotify</p>
        <button type="button" onClick={() => setAbierto(false)} className="text-xs text-white/40 hover:text-white/70">
          Cerrar
        </button>
      </div>
      <form onSubmit={leer} className="flex gap-2">
        <input
          className="input"
          placeholder="Pega el link de la playlist (Compartir > Copiar enlace)"
          value={link}
          onChange={(e) => setLink(e.target.value)}
          inputMode="url"
        />
        <button type="submit" className="btn-primary shrink-0" disabled={cargando || !link.trim()}>
          {cargando ? "Leyendo…" : "Ver canciones"}
        </button>
      </form>
      <p className="text-[11px] text-white/40 -mt-1">La playlist tiene que ser pública. Nadie tiene que iniciar sesión en Spotify.</p>

      {error && (
        <p className="text-sm text-neon-pinklight" role="alert">
          {error}
        </p>
      )}

      {resultado && (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-white/60">
            {resultado.nombre ? <span className="text-white font-semibold">{resultado.nombre}</span> : "La playlist"} ·{" "}
            {resultado.total} canciones · {resultado.enLista.length} ya están en la lista
          </p>

          {resultado.paraAgregar.length > 0 && (
            <ul className="flex flex-col gap-1.5 max-h-80 overflow-y-auto pr-1">
              {resultado.paraAgregar.map((t) => (
                <li key={`${t.titulo}-${t.artista}`}>
                  <button
                    type="button"
                    onClick={() => onAgregar(t)}
                    className="spotify-tarjeta w-full flex items-center gap-2.5 rounded-xl border border-white/10 bg-white/[0.04] p-2 text-left"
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
                    <span className="text-xs font-semibold text-white/70 shrink-0 px-2">Agregar</span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {resultado.enLista.length > 0 && (
            <div className="flex gap-1.5 overflow-x-auto no-scrollbar -mx-1 px-1">
              {resultado.enLista.map(({ cancion }) => (
                <button key={cancion.id} type="button" onClick={() => onVer(cancion)} className="chip shrink-0">
                  ✓ {cancion.titulo}
                </button>
              ))}
            </div>
          )}

          {resultado.total === 0 && <p className="text-sm text-white/50">Esa playlist no tiene canciones.</p>}
        </div>
      )}
    </section>
  );
}
