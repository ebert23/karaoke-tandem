import React, { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { modoLiviano } from "../lib/liviano.js";

// Mismo orden y mismos tipos que backend/app/services/reacciones.py.
export const REACCIONES = [
  { tipo: "aplauso", emoji: "👏", nombre: "Aplausos" },
  { tipo: "fuego", emoji: "🔥", nombre: "Fuego" },
  { tipo: "corazon", emoji: "❤️", nombre: "Amor" },
  { tipo: "risa", emoji: "😂", nombre: "Risa" },
];
const OTRA = { tipo: "otra", nombre: "¡Otra!" };
const EMOJI = Object.fromEntries(REACCIONES.map((r) => [r.tipo, r.emoji]));

// Con cuántos "¡otra!" la TV dice que el público pide otra.
const UMBRAL_OTRA = 3;

let siguienteId = 0;

// ---------------------------------------------------------------------------
// Celular: la fila de botones debajo de "Cantando ahora".
//
// El toque responde al instante en pantalla (el emoji sale volando del botón)
// y el pedido viaja de fondo: si el servidor descarta uno por el tope de 8 en
// 10 segundos, no tiene sentido decírselo a quien está aplaudiendo.
// ---------------------------------------------------------------------------
export function BotonesReaccion({ sesion, pendiente, usuario }) {
  const [totales, setTotales] = useState({});
  const [chispas, setChispas] = useState([]); // [{id, tipo, x}]
  const [sinBase, setSinBase] = useState(false);
  const ultimoToque = useRef(0);

  useEffect(() => {
    let vivo = true;
    async function cargar() {
      try {
        // desde = un número alto: acá solo interesan los totales.
        const r = await api.reacciones(sesion.id_sesion, pendiente.id, Number.MAX_SAFE_INTEGER);
        if (vivo) setTotales(r.totales);
      } catch (e) {
        if (vivo && e.status === 503) setSinBase(true);
      }
    }
    cargar();
    const id = setInterval(cargar, 6000);
    return () => {
      vivo = false;
      clearInterval(id);
    };
  }, [sesion.id_sesion, pendiente.id]);

  function reaccionar(tipo, e) {
    const ahora = Date.now();
    if (ahora - ultimoToque.current < 180) return; // un toque doble del dedo no cuenta dos
    ultimoToque.current = ahora;
    navigator.vibrate?.(8);

    const rect = e.currentTarget.getBoundingClientRect();
    const padre = e.currentTarget.parentElement.getBoundingClientRect();
    const chispa = { id: ++siguienteId, tipo, x: rect.left - padre.left + rect.width / 2 };
    setChispas((c) => [...c.slice(-11), chispa]);
    setTimeout(() => setChispas((c) => c.filter((x) => x.id !== chispa.id)), 900);
    setTotales((t) => ({ ...t, [tipo]: (t[tipo] || 0) + 1 }));

    api.reaccionar(sesion.id_sesion, pendiente.id, usuario.id, tipo).catch((err) => {
      if (err.status === 503) setSinBase(true);
    });
  }

  if (sinBase) return null; // falta la migración: mejor no mostrar botones que no hacen nada

  const otras = totales.otra || 0;

  return (
    <div className="card p-3 mt-3">
      <div className="relative flex items-center gap-2">
        {REACCIONES.map((r) => (
          <button
            key={r.tipo}
            type="button"
            onClick={(e) => reaccionar(r.tipo, e)}
            aria-label={`${r.nombre}${totales[r.tipo] ? `, ${totales[r.tipo]}` : ""}`}
            className="reaccion-boton relative flex-1 aspect-square max-w-[64px] rounded-full bg-white/[0.06] border border-white/10 flex items-center justify-center text-[26px]"
          >
            <span aria-hidden="true">{r.emoji}</span>
            {totales[r.tipo] > 0 && (
              <span className="absolute -bottom-1 -right-1 min-w-[22px] h-[22px] px-1 rounded-full bg-ink-800 border border-white/15 text-[11px] font-semibold tabular-nums flex items-center justify-center text-white/80">
                {totales[r.tipo]}
              </span>
            )}
          </button>
        ))}
        <button
          type="button"
          onClick={(e) => reaccionar(OTRA.tipo, e)}
          className="reaccion-boton flex-[1.6] h-14 rounded-full font-display font-bold text-base bg-gradient-to-r from-neon-pink to-neon-pinklight text-ink-950 shadow-neon-sm"
        >
          ¡Otra!{otras > 0 && <span className="ml-1.5 tabular-nums opacity-70">{otras}</span>}
        </button>

        {chispas.map((c) => (
          <span
            key={c.id}
            aria-hidden="true"
            className="reaccion-chispa pointer-events-none absolute bottom-full text-2xl"
            style={{ left: c.x }}
          >
            {EMOJI[c.tipo] || "🔁"}
          </span>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// TV: las reacciones de todos suben flotando sobre el video, y arriba a la
// izquierda queda el marcador. Pide solo las nuevas cada 2,5 s.
// ---------------------------------------------------------------------------
export function LluviaReacciones({ sesion, pendiente }) {
  const [totales, setTotales] = useState({});
  const [flotando, setFlotando] = useState([]); // [{id, tipo, nombre, x, tam, deriva, dur}]
  const ultimo = useRef(null); // null = todavía no se hizo la primera consulta
  const timers = useRef([]);

  useEffect(() => {
    let vivo = true;
    ultimo.current = null;
    setTotales({});
    setFlotando([]);

    async function cargar() {
      try {
        const r = await api.reacciones(sesion.id_sesion, pendiente.id, ultimo.current ?? 0);
        if (!vivo) return;
        setTotales(r.totales);
        // La primera vez solo se toma el punto de partida: al recargar la TV
        // no se repite la lluvia de lo que ya pasó.
        const nuevas = ultimo.current === null ? [] : r.reacciones;
        ultimo.current = r.ultimo;
        // Se reparten en el intervalo en vez de salir todas juntas.
        const paso = Math.min(160, 2200 / Math.max(1, nuevas.length));
        nuevas.slice(modoLiviano ? -6 : -30).forEach((n, i) => {
          programar(() => lanzar(n), i * paso);
        });
      } catch {
        /* silencioso: el próximo sondeo vuelve a intentar */
      }
    }

    // Cada timer se saca de la lista al dispararse: antes la lista solo
    // crecía durante toda la canción.
    function programar(fn, ms) {
      const t = setTimeout(() => {
        timers.current = timers.current.filter((x) => x !== t);
        fn();
      }, ms);
      timers.current.push(t);
    }

    function lanzar(n) {
      const item = {
        id: ++siguienteId,
        tipo: n.tipo,
        nombre: n.nombre,
        x: 6 + Math.random() * 88, // % del ancho
        tam: n.tipo === "otra" ? 1 : 0.8 + Math.random() * 0.6,
        deriva: (Math.random() - 0.5) * 80, // px de vaivén
        dur: 2400 + Math.random() * 900,
      };
      setFlotando((f) => [...f.slice(modoLiviano ? -7 : -39), item]);
      programar(() => setFlotando((f) => f.filter((x) => x.id !== item.id)), item.dur + 50);
    }

    cargar();
    const id = setInterval(cargar, modoLiviano ? 5000 : 2500);
    return () => {
      vivo = false;
      clearInterval(id);
      timers.current.forEach(clearTimeout);
      timers.current = [];
    };
  }, [sesion.id_sesion, pendiente.id]);

  const marcador = REACCIONES.filter((r) => totales[r.tipo] > 0);
  const otras = totales.otra || 0;

  return (
    <div className="pointer-events-none absolute inset-0 z-20 overflow-hidden" aria-hidden="true">
      {(marcador.length > 0 || otras > 0) && (
        <div className="absolute top-4 left-4 flex items-center gap-2">
          {marcador.map((r) => (
            <span
              key={r.tipo}
              className="flex items-center gap-1.5 rounded-full bg-ink-950/70 border border-white/10 backdrop-blur px-3 py-1.5 text-xl"
            >
              {r.emoji}
              <span className="font-display font-bold tabular-nums text-lg text-white/85">{totales[r.tipo]}</span>
            </span>
          ))}
          {otras >= UMBRAL_OTRA && (
            <span key={otras} className="reaccion-otra-badge rounded-full bg-gradient-to-r from-neon-pink to-neon-pinklight text-ink-950 font-display font-bold text-lg px-4 py-1.5">
              El público pide otra · {otras}
            </span>
          )}
        </div>
      )}

      {flotando.map((f) => (
        <span
          key={f.id}
          className="reaccion-flota absolute bottom-0"
          style={{
            left: `${f.x}%`,
            "--deriva": `${f.deriva}px`,
            animationDuration: `${f.dur}ms`,
            fontSize: `${3.2 * f.tam}rem`,
          }}
        >
          {f.tipo === "otra" ? (
            <span className="whitespace-nowrap rounded-full bg-gradient-to-r from-neon-pink to-neon-pinklight text-ink-950 font-display font-bold text-2xl px-4 py-1.5 shadow-neon">
              ¡Otra!{f.nombre && <span className="font-semibold opacity-70"> · {f.nombre}</span>}
            </span>
          ) : (
            EMOJI[f.tipo]
          )}
        </span>
      ))}
    </div>
  );
}
