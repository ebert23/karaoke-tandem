import React, { useEffect, useMemo, useState } from "react";
import { formatCantantes } from "../lib/format.js";

const EASE_OUT = "cubic-bezier(0.23, 1, 0.32, 1)";

// Arma un duelo: cada participante va al lado A, al lado B o se queda
// mirando; la canción se elige de la lista o sale sorpresa.
export function DueloSetup({ participantes, canciones, creando, onCrear, onCancelar }) {
  const [lados, setLados] = useState({}); // nombre → "A" | "B"
  const [busqueda, setBusqueda] = useState("");
  const [idCancion, setIdCancion] = useState(null); // null = sorpresa

  const ladoA = participantes.filter((p) => lados[p] === "A");
  const ladoB = participantes.filter((p) => lados[p] === "B");
  const listo = ladoA.length > 0 && ladoB.length > 0;

  const resultados = useMemo(() => {
    const q = busqueda.trim().toLowerCase();
    if (!q) return [];
    return canciones
      .filter((c) => c.titulo.toLowerCase().includes(q) || c.artista.toLowerCase().includes(q))
      .slice(0, 6);
  }, [busqueda, canciones]);
  const elegida = canciones.find((c) => c.id === idCancion);

  function asignar(nombre, lado) {
    setLados((prev) => ({ ...prev, [nombre]: prev[nombre] === lado ? undefined : lado }));
  }

  return (
    <div className="card p-5 text-left duelo-entrada">
      <p className="text-xs uppercase tracking-widest text-neon-pinklight font-semibold mb-1">⚔️ Duelo</p>
      <h3 className="font-display font-bold text-xl mb-1">¿Quién se enfrenta?</h3>
      <p className="text-white/50 text-sm mb-4">
        Los dos lados cantan la misma canción, uno detrás del otro. El público vota y quien pierde saca un reto.
      </p>

      <div className="flex flex-col gap-2 mb-5">
        {participantes.map((p) => (
          <div key={p} className="flex items-center gap-3">
            <span className="text-sm font-medium flex-1 truncate">{p}</span>
            <div className="flex rounded-lg border border-white/10 overflow-hidden text-xs shrink-0" role="group" aria-label={`Lado de ${p}`}>
              <button
                type="button"
                onClick={() => asignar(p, "A")}
                aria-pressed={lados[p] === "A"}
                className={`px-3 py-1.5 font-semibold transition-colors duration-150 ${
                  lados[p] === "A" ? "bg-neon-pink text-white" : "text-white/50 hover:text-white"
                }`}
              >
                Lado A
              </button>
              <button
                type="button"
                onClick={() => asignar(p, "B")}
                aria-pressed={lados[p] === "B"}
                className={`px-3 py-1.5 font-semibold transition-colors duration-150 border-l border-white/10 ${
                  lados[p] === "B" ? "bg-neon-cyan text-ink-950" : "text-white/50 hover:text-white"
                }`}
              >
                Lado B
              </button>
            </div>
          </div>
        ))}
      </div>

      <label htmlFor="duelo-cancion" className="label">
        Canción
      </label>
      <div className="flex gap-2 mb-2">
        <input
          id="duelo-cancion"
          className="input"
          placeholder="Busca por título o artista"
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
        />
        <button
          type="button"
          onClick={() => {
            setIdCancion(null);
            setBusqueda("");
          }}
          className={`shrink-0 ${idCancion === null ? "chip-active" : "chip"}`}
        >
          🎲 Sorpresa
        </button>
      </div>
      {resultados.length > 0 && (
        <div className="flex flex-col gap-1 mb-2">
          {resultados.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => {
                setIdCancion(c.id);
                setBusqueda("");
              }}
              className="text-left text-sm rounded-lg px-2 py-1.5 hover:bg-white/5 truncate"
            >
              {c.titulo} <span className="text-white/40">— {c.artista}</span>
            </button>
          ))}
        </div>
      )}
      <p className="text-xs text-white/40 mb-5">
        {elegida ? (
          <>
            Elegida: <span className="text-white/80">{elegida.titulo}</span> — {elegida.artista}
          </>
        ) : (
          "Sale una canción sorpresa de la lista del grupo."
        )}
      </p>

      <div className="flex gap-2">
        <button
          className="btn-primary flex-1"
          disabled={!listo || creando}
          onClick={() => onCrear(ladoA, ladoB, idCancion)}
        >
          {creando ? "Armando el duelo…" : listo ? `${ladoA.join(", ")} vs ${ladoB.join(", ")}` : "Elige quién va en cada lado"}
        </button>
        <button type="button" onClick={onCancelar} className="btn-ghost">
          Cancelar
        </button>
      </div>
    </div>
  );
}

// Encabezado del turno en curso cuando es parte de un duelo.
export function DueloEnCurso({ turno, turnoA }) {
  const ronda = turno.lado === "A" ? 1 : 2;
  return (
    <div className="mb-3">
      <p className="text-xs uppercase tracking-widest font-semibold mb-1">
        <span className="text-neon-pinklight">⚔️ Duelo</span>
        <span className="text-white/40"> · ronda {ronda} de 2</span>
      </p>
      {ronda === 2 && turnoA && (
        <p className="text-sm text-white/60">
          {formatCantantes(turnoA.cantada_por)} sacó <span className="text-white font-semibold">★ {turnoA.puntuacion}</span>.
          ¿Lo superan?
        </p>
      )}
    </div>
  );
}

// Quién ganó: barras con los promedios exactos de votos y el reto para quien
// perdió. Es una pantalla que se ve pocas veces por noche, así que se puede
// dar el gusto de una entrada con algo de ceremonia.
export function DueloResultado({ turnoA, turnoB, puedeDarReto, onReto, onCerrar }) {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const id = requestAnimationFrame(() => setVisible(true));
    return () => cancelAnimationFrame(id);
  }, []);

  const a = turnoA.promedio_duelo ?? turnoA.puntuacion ?? 0;
  const b = turnoB.promedio_duelo ?? turnoB.puntuacion ?? 0;
  const ganador = a === b ? "Empate" : a > b ? "A" : "B";
  const nombresA = formatCantantes(turnoA.cantada_por);
  const nombresB = formatCantantes(turnoB.cantada_por);
  const perdedores =
    ganador === "Empate"
      ? [...nombres(turnoA), ...nombres(turnoB)]
      : nombres(ganador === "A" ? turnoB : turnoA);

  const filas = [
    { lado: "A", quien: nombresA, puntos: a, color: "bg-neon-pink" },
    { lado: "B", quien: nombresB, puntos: b, color: "bg-neon-cyan" },
  ];

  return (
    <div className="card p-6 text-center animate-retoEntrada shadow-neon">
      <p className="text-xs uppercase tracking-widest text-white/40 font-semibold mb-2">
        ⚔️ Resultado del duelo · {turnoA.cancion?.titulo}
      </p>
      <h3 className="font-display font-extrabold text-2xl mb-5">
        {ganador === "Empate" ? "¡Empate!" : `🏆 Gana ${ganador === "A" ? nombresA : nombresB}`}
      </h3>
      <div className="flex flex-col gap-3 mb-6 text-left">
        {filas.map((f, i) => (
          <div key={f.lado}>
            <div className="flex justify-between text-sm mb-1">
              <span className={`font-medium ${ganador === f.lado ? "text-white" : "text-white/60"}`}>
                {ganador === f.lado ? "👑 " : ""}
                {f.quien}
              </span>
              <span className="tabular-nums text-white/70">{f.puntos.toFixed(1)}</span>
            </div>
            <div className="h-2.5 rounded-full bg-white/[0.06] overflow-hidden">
              <div
                className={`h-full rounded-full origin-left ${f.color} motion-reduce:transition-none`}
                style={{
                  transform: `scaleX(${visible ? Math.max(0.04, f.puntos / 10) : 0.04})`,
                  transition: `transform 700ms ${EASE_OUT} ${120 + i * 90}ms`,
                }}
              />
            </div>
          </div>
        ))}
      </div>
      <div className="flex gap-2 justify-center flex-wrap">
        {puedeDarReto && (
          <button onClick={() => onReto(perdedores)} className="btn-primary">
            🎲 Reto para {perdedores.join(", ")}
          </button>
        )}
        <button onClick={onCerrar} className="btn-ghost">
          Seguir con la noche
        </button>
      </div>
    </div>
  );
}

function nombres(turno) {
  return (turno.cantada_por || "")
    .split(",")
    .map((n) => n.trim())
    .filter(Boolean);
}
