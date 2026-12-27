import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { IconBell, IconCheck, IconClock, IconDice, IconPlus, IconSkip, IconTrash, IconUsers } from "../components/Icons.jsx";
import RetoModal from "../components/RetoModal.jsx";
import CastYoutubeButton from "../components/CastYoutubeButton.jsx";
import { DueloEnCurso, DueloResultado, DueloSetup } from "../components/Duelo.jsx";
import YouTubePlayer from "../components/YouTubePlayer.jsx";
import { BotonesReaccion } from "../components/Reacciones.jsx";
import { useGroup } from "../lib/GroupContext.jsx";
import { useIdentity } from "../lib/IdentityContext.jsx";
import { useToast } from "../lib/ToastContext.jsx";
import { api } from "../lib/api.js";
import { formatCantantes } from "../lib/format.js";
import { POLL_MS } from "../lib/constants.js";

const TIMER_INICIAL = 240; // 4 minutos
const NOTIF_STORAGE_KEY = "kt_notif_enabled";

function cantantesDeTurno(t) {
  return (t.cantada_por || "")
    .split(",")
    .map((n) => n.trim().toLowerCase())
    .filter(Boolean);
}

function hashCadena(s) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (Math.imul(31, h) + s.charCodeAt(i)) | 0;
  return h >>> 0;
}

// Generador de umbrales "cada cuántas canciones cantadas toca un reto
// automático" (3 a 5, al azar) sembrado con el id de la sesión: dos
// celulares distintos conectados a la misma sesión calculan exactamente la
// misma secuencia de umbrales, así el reto dispara en el mismo punto sin
// importar desde qué dispositivo se fueron marcando las canciones como
// cantadas (antes el conteo era un estado local por pestaña, y si las
// canciones se marcaban desde celulares distintos ese contador nunca
// llegaba al umbral en ninguno de los dos).
function crearGeneradorUmbrales(idSesion) {
  let seed = hashCadena(idSesion) || 1;
  return function siguienteDelta() {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    const r = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    return 3 + Math.floor(r * 3);
  };
}

function reproducirBeep() {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.15, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5);
    osc.start();
    osc.stop(ctx.currentTime + 0.5);
  } catch {
    /* Web Audio no disponible en este navegador */
  }
}

function CrearSesion({ onCreada }) {
  const { usuario } = useIdentity();
  const { push } = useToast();
  const [participantes, setParticipantes] = useState([usuario.nombre]);
  const [nombre, setNombre] = useState("");
  const [creando, setCreando] = useState(false);

  function agregar() {
    const n = nombre.trim();
    if (!n || participantes.some((p) => p.toLowerCase() === n.toLowerCase())) return;
    setParticipantes([...participantes, n]);
    setNombre("");
  }

  async function crear() {
    if (participantes.length === 0) return;
    setCreando(true);
    try {
      const s = await api.crearSesion(participantes);
      push("¡Sesión creada! A cantar 🎤", "success");
      onCreada(s);
    } catch (e) {
      push(e.message, "error");
    } finally {
      setCreando(false);
    }
  }

  return (
    <div className="card p-5 max-w-md mx-auto mt-6">
      <h2 className="title-glow text-xl mb-1">Nueva sesión de karaoke</h2>
      <p className="text-white/50 text-sm mb-4">Agrega a quienes ya sepas que van a cantar hoy — cualquiera del grupo se suma solo en cuanto abre esta pestaña.</p>
      <div className="flex gap-2 mb-3">
        <input
          className="input"
          placeholder="Nombre del participante"
          value={nombre}
          onChange={(e) => setNombre(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), agregar())}
        />
        <button type="button" onClick={agregar} className="btn-ghost !px-3">
          <IconPlus />
        </button>
      </div>
      <div className="flex flex-wrap gap-2 mb-5 min-h-[2rem]">
        {participantes.map((p) => (
          <span key={p} className="chip-active flex items-center gap-1.5">
            {p}
            <button onClick={() => setParticipantes(participantes.filter((x) => x !== p))} className="opacity-70 hover:opacity-100">
              ×
            </button>
          </span>
        ))}
      </div>
      <button className="btn-primary w-full" onClick={crear} disabled={creando || participantes.length === 0}>
        {creando ? "Creando…" : "Comenzar karaoke 🎶"}
      </button>
    </div>
  );
}

function Puntuador({ onElegir, onCancelar }) {
  return (
    <div className="card p-4 mt-3">
      <p className="text-sm font-semibold mb-3 text-center">Nadie votó — elige una puntuación manual (1–10)</p>
      <div className="grid grid-cols-5 gap-2">
        {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
          <button
            key={n}
            onClick={() => onElegir(n)}
            className="btn-ghost !py-3 font-display font-bold hover:!bg-gradient-to-br hover:from-neon-purple hover:to-neon-pink hover:!border-transparent"
          >
            {n}
          </button>
        ))}
      </div>
      <button onClick={onCancelar} className="text-xs text-white/40 mt-3 w-full text-center hover:text-white/70">
        Cancelar
      </button>
    </div>
  );
}

function Temporizador({ turnoKey }) {
  const [segundos, setSegundos] = useState(TIMER_INICIAL);
  const [corriendo, setCorriendo] = useState(true);

  useEffect(() => {
    setSegundos(TIMER_INICIAL);
    setCorriendo(true);
  }, [turnoKey]);

  useEffect(() => {
    if (!corriendo) return;
    const id = setInterval(() => setSegundos((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(id);
  }, [corriendo]);

  const mm = String(Math.floor(segundos / 60)).padStart(2, "0");
  const ss = String(segundos % 60).padStart(2, "0");

  return (
    <div className="flex items-center justify-center gap-3 mb-4">
      <button onClick={() => setSegundos((s) => Math.max(0, s - 30))} className="btn-ghost !px-2.5 !py-1.5 !text-xs">
        −30s
      </button>
      <div
        className={`flex items-center gap-1.5 font-display font-extrabold text-2xl tabular-nums ${
          segundos === 0 ? "text-red-400 animate-pulseGlow" : "text-white"
        }`}
      >
        <IconClock /> {mm}:{ss}
      </div>
      <button onClick={() => setSegundos((s) => s + 30)} className="btn-ghost !px-2.5 !py-1.5 !text-xs">
        +30s
      </button>
      <button onClick={() => setCorriendo((c) => !c)} className="btn-ghost !px-2.5 !py-1.5 !text-xs">
        {corriendo ? "Pausar" : "Seguir"}
      </button>
    </div>
  );
}

function VotacionEnVivo({ sesion, pendiente, usuario, onListoParaMarcar }) {
  const { push } = useToast();
  const [votos, setVotos] = useState({ votos: [], promedio: null });
  const [votando, setVotando] = useState(false);

  const yaVoto = votos.votos.some((v) => v.id_usuario === usuario.id);

  useEffect(() => {
    let vivo = true;
    async function cargar() {
      try {
        const v = await api.votosTurno(sesion.id_sesion, pendiente.id_cancion);
        if (vivo) setVotos(v);
      } catch {
        /* silencioso: sigue con el estado anterior */
      }
    }
    cargar();
    const id = setInterval(cargar, 6000);
    return () => {
      vivo = false;
      clearInterval(id);
    };
  }, [sesion.id_sesion, pendiente.id_cancion]);

  useEffect(() => {
    onListoParaMarcar(votos.promedio !== null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [votos.promedio]);

  async function votar(puntuacion) {
    setVotando(true);
    try {
      const v = await api.votarTurno(sesion.id_sesion, pendiente.id_cancion, usuario.id, puntuacion);
      setVotos(v);
      push("¡Voto registrado! 🌟", "success");
    } catch (e) {
      push(e.message, "error");
    } finally {
      setVotando(false);
    }
  }

  return (
    <div className="card p-4 mt-3">
      <div className="flex items-center justify-between mb-2">
        <p className="text-sm font-semibold">Votación en vivo</p>
        <p className="text-xs text-white/40">
          {votos.votos.length} voto{votos.votos.length === 1 ? "" : "s"}
          {votos.promedio !== null && <> · promedio {votos.promedio}</>}
        </p>
      </div>
      {yaVoto ? (
        <p className="text-sm text-emerald-300 text-center py-2">¡Ya votaste esta interpretación! ✓</p>
      ) : (
        <div className="grid grid-cols-5 gap-1.5">
          {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
            <button
              key={n}
              onClick={() => votar(n)}
              disabled={votando}
              className="btn-ghost !py-2 !text-sm font-display font-bold hover:!bg-gradient-to-br hover:from-neon-purple hover:to-neon-pink hover:!border-transparent"
            >
              {n}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export default function Karaoke() {
  const { usuario } = useIdentity();
  const { grupo } = useGroup();
  const { push } = useToast();
  const navigate = useNavigate();
  const [sesion, setSesion] = useState(undefined); // undefined = cargando, null = sin sesión
  const [turnos, setTurnos] = useState([]);
  const [canciones, setCanciones] = useState([]);
  const [pidiendo, setPidiendo] = useState(false);
  const [puntuando, setPuntuando] = useState(false);
  const [hayVotos, setHayVotos] = useState(false);
  const [mostrarCola, setMostrarCola] = useState(false);
  const [cancionExpandida, setCancionExpandida] = useState(null);
  const [cantantesElegidos, setCantantesElegidos] = useState([]);
  const [notifActivas, setNotifActivas] = useState(() => localStorage.getItem(NOTIF_STORAGE_KEY) === "1");
  const [modo, setModo] = useState("aleatorio"); // "aleatorio" | "cola" — se carga por sesión al abrirla
  const [moviendoCola, setMoviendoCola] = useState("");
  const [marcando, setMarcando] = useState(false);
  const [mostrarReto, setMostrarReto] = useState(false);
  // Reto de fin de duelo: a quién le toca (los que perdieron, o todos si empate).
  const [retoPara, setRetoPara] = useState(null);
  const [armandoDuelo, setArmandoDuelo] = useState(false);
  const [creandoDuelo, setCreandoDuelo] = useState(false);
  const [dueloCerrado, setDueloCerrado] = useState(null); // id del resultado ya visto en este celular
  const [proximoUmbralReto, setProximoUmbralReto] = useState(null);
  const ultimoTurnoNotificado = useRef(null);
  // Guardia síncrona contra el doble toque: el estado de React se actualiza
  // recién en el próximo render, así que dos toques muy seguidos pasaban los
  // dos antes de que el botón se deshabilitara.
  const accionEnCurso = useRef(false);
  const generadorRetoRef = useRef(null);
  const sesionInicializadaRetoRef = useRef(null);
  const versionRef = useRef(0);
  const esAdmin = grupo.admins?.includes(usuario.id) ?? false;

  // Envuelve una acción que modifica los turnos, marcando la versión al
  // empezar Y al terminar. Las dos marcas son necesarias: con una sola, un
  // sondeo que arrancaba mientras la acción estaba en vuelo leía la misma
  // versión antes y después, no se descartaba, y pisaba el turno recién
  // promovido con datos viejos — de ahí que la canción apareciera y se
  // esfumara un segundo después, o que "marcar cantada" mostrara de nuevo
  // la canción que se acababa de cerrar.
  async function conAccionLocal(fn) {
    versionRef.current += 1;
    try {
      return await fn();
    } finally {
      versionRef.current += 1;
    }
  }

  // Si alguien abrió la puntuación manual (porque todavía nadie había
  // votado) y justo después entra un voto en vivo, hay que salir de ese
  // modo: si no, quedaba mostrando "Nadie votó" con los botones 1-10 a la
  // vez que la tarjeta de votación en vivo ya mostraba un voto real — y el
  // valor manual ni se iba a usar (el backend siempre prioriza el promedio
  // en vivo sobre la puntuación manual si hay al menos un voto).
  useEffect(() => {
    if (hayVotos) setPuntuando(false);
  }, [hayVotos]);

  async function cargarTodo() {
    try {
      let s = await api.sesionActiva();
      // Cualquiera del grupo que abra esta pestaña con una sesión activa se
      // suma solo — evita que alguien agregue canciones o vote sin figurar
      // como participante (antes había que apretar "Unirme" a mano).
      if (s && !s.participantes.some((p) => p.toLowerCase() === usuario.nombre.toLowerCase())) {
        try {
          s = await api.sesionUnirse(s.id_sesion, usuario.nombre);
        } catch {
          /* si falla el auto-join seguimos mostrando la sesión igual */
        }
      }
      setSesion(s);
      if (s) {
        const detalle = await api.detalleSesion(s.id_sesion);
        setTurnos(detalle);
        anclarReto(s.id_sesion, detalle);
        setCanciones(await api.canciones({ id_usuario: usuario.id }));
      }
    } catch (e) {
      push(e.message, "error");
      setSesion(null);
    }
  }

  useEffect(() => {
    cargarTodo();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!sesion) return;
    setModo(localStorage.getItem(`kt_modo_sesion_${sesion.id_sesion}`) === "cola" ? "cola" : "aleatorio");
  }, [sesion?.id_sesion]);

  function cambiarModo(nuevoModo) {
    setModo(nuevoModo);
    if (sesion) localStorage.setItem(`kt_modo_sesion_${sesion.id_sesion}`, nuevoModo);
  }

  // Arma el generador de umbrales sembrado con el id de sesión (una sola vez
  // por sesión) y fija el primer umbral relativo a las canciones que YA
  // estaban cantadas al entrar — así todos los celulares conectados a la
  // misma sesión coinciden en cuándo toca el próximo reto automático.
  //
  // Se llama con los turnos en la mano y no desde un useEffect a propósito.
  // Antes era un efecto que dependía de `turnos`, y como la sesión se guarda
  // en el estado ANTES de que llegue el detalle, corría con la lista vacía:
  // anclaba el umbral en 0 + 3, el ref lo dejaba fijo ahí, y al llegar los
  // turnos reales el disparador veía "58 cantadas >= 3" y sacaba un reto
  // apenas se abría la pantalla. Pasaba en cualquier noche con 3 o más
  // canciones ya cantadas.
  function anclarReto(idSesion, turnosIniciales) {
    if (sesionInicializadaRetoRef.current === idSesion) return;
    sesionInicializadaRetoRef.current = idSesion;
    generadorRetoRef.current = crearGeneradorUmbrales(idSesion);
    const cantadasAlEntrar = turnosIniciales.filter((t) => t.estado === "Cantada").length;
    setProximoUmbralReto(cantadasAlEntrar + generadorRetoRef.current());
  }

  // Dispara el reto automático en base a las canciones YA cantadas (dato
  // sincronizado por sondeo entre todos los dispositivos), no a un contador
  // local que solo subía si el reto lo marcaba cantada esta misma pestaña.
  useEffect(() => {
    if (proximoUmbralReto === null || !generadorRetoRef.current) return;
    const cantadas = turnos.filter((t) => t.estado === "Cantada").length;
    if (cantadas >= proximoUmbralReto) {
      setMostrarReto(true);
      setProximoUmbralReto(cantadas + generadorRetoRef.current());
    }
  }, [turnos, proximoUmbralReto]);

  // Sondeo corto mientras la sesión está activa: mantiene la cola/turno al
  // día entre participantes y detecta cuándo le toca cantar al usuario.
  useEffect(() => {
    if (!sesion || sesion.estado !== "Activa") return;
    const id = setInterval(async () => {
      const versionAlEmpezar = versionRef.current;
      try {
        const nuevosTurnos = await api.detalleSesion(sesion.id_sesion);
        // Si mientras esta lectura estaba en vuelo el propio usuario hizo
        // una acción local (siguiente/cantada/saltar/cola), esta respuesta
        // puede ser más vieja que lo que ya está en pantalla — aplicarla
        // pisaría el turno recién promovido y la pantalla "parpadeaba"
        // volviendo a "Listo para el siguiente turno". La descartamos: el
        // próximo sondeo, 20s después, ya trae el estado al día.
        if (versionRef.current !== versionAlEmpezar) return;
        setTurnos(nuevosTurnos);
        const miTurno = nuevosTurnos.find(
          (t) => t.estado === "Pendiente" && cantantesDeTurno(t).includes(usuario.nombre.toLowerCase())
        );
        if (notifActivas && miTurno && ultimoTurnoNotificado.current !== miTurno.turno) {
          ultimoTurnoNotificado.current = miTurno.turno;
          reproducirBeep();
          push(`¡Te toca cantar "${miTurno.cancion?.titulo}"! 🎤`, "success");
          if ("Notification" in window && Notification.permission === "granted") {
            new Notification("¡Te toca cantar! 🎤", { body: miTurno.cancion?.titulo || "" });
          }
        }
      } catch {
        /* sondeo silencioso: no interrumpe la sesión por un fallo puntual */
      }
    }, POLL_MS);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sesion?.id_sesion, sesion?.estado, notifActivas]);

  async function alternarNotificaciones() {
    if (!notifActivas) {
      if ("Notification" in window && Notification.permission !== "granted") {
        const permiso = await Notification.requestPermission();
        if (permiso !== "granted") {
          push("No se pudo activar: permiso denegado por el navegador", "error");
          return;
        }
      }
      localStorage.setItem(NOTIF_STORAGE_KEY, "1");
      setNotifActivas(true);
      push("Notificaciones activadas 🔔", "success");
    } else {
      localStorage.setItem(NOTIF_STORAGE_KEY, "0");
      setNotifActivas(false);
    }
  }

  const pendiente = turnos.find((t) => t.estado === "Pendiente");
  const cola = turnos.filter((t) => t.estado === "En cola");
  // "Espera" es el lado B de un duelo que todavía no canta: no va en la playlist.
  const resueltos = turnos.filter((t) => t.estado !== "En cola" && t.estado !== "Espera");
  const turnoADelDuelo = pendiente?.id_duelo
    ? turnos.find((t) => t.id_duelo === pendiente.id_duelo && t.lado === "A")
    : null;
  // El último duelo terminado, si es lo último que pasó en la noche: mientras
  // no se arme otro turno, todos los celulares muestran quién ganó.
  const ultimoResuelto = resueltos.reduce((m, t) => (!m || t.turno > m.turno ? t : m), null);
  const resultadoDuelo =
    !pendiente && ultimoResuelto?.id_duelo && ultimoResuelto.lado === "B" && ultimoResuelto.estado === "Cantada"
      ? {
          a: turnos.find((t) => t.id_duelo === ultimoResuelto.id_duelo && t.lado === "A"),
          b: ultimoResuelto,
        }
      : null;
  const mostrarResultadoDuelo = resultadoDuelo?.a?.estado === "Cantada" && dueloCerrado !== ultimoResuelto.id_duelo;
  // Quién canta el turno que viene: misma rotación que hace el backend, pero
  // contada sobre los turnos ya jugados en vez de sesion.turno_actual — ese
  // campo solo se refresca al recargar todo, y el sondeo trae los turnos.
  const turnosJugados = turnos.filter((t) => t.turno > 0).length;
  const proximoCantante = sesion?.participantes?.length
    ? sesion.participantes[turnosJugados % sesion.participantes.length]
    : null;
  // Para encolar solo estorba lo que ya está esperando turno: una canción que
  // ya se cantó se puede volver a pedir, igual que el sorteo puede repetirla
  // cuando se acabó el repertorio (mismo criterio que agregar_a_cola).
  const idsEsperando = new Set(
    turnos
      .filter((t) => t.estado === "En cola" || t.estado === "Pendiente" || t.estado === "Espera")
      .map((t) => t.id_cancion),
  );
  const disponiblesParaCola = canciones.filter((c) => !idsEsperando.has(c.id));
  // Cuando ya no queda nada sin cantar, el sorteo empieza a repetir. Conviene
  // decirlo: si no, parece que se rompió.
  const idsYaSalidas = new Set(turnos.map((t) => t.id_cancion));
  const quedanSinCantar = canciones.some((c) => !idsYaSalidas.has(c.id));

  async function agregarACola(idCancion, cantantes = []) {
    try {
      await conAccionLocal(async () => {
        const t = await api.agregarACola(sesion.id_sesion, idCancion, cantantes);
        setTurnos((prev) => [...prev, t]);
        push(cantantes.length >= 2 ? "¡Dueto agregado a la cola! 🎤🎤" : "Agregada a la cola 🎶", "success");
      });
    } catch (e) {
      push(e.message, "error");
    } finally {
      setCancionExpandida(null);
      setCantantesElegidos([]);
    }
  }

  async function moverEnCola(idCancion, direccion) {
    setMoviendoCola(idCancion);
    try {
      await conAccionLocal(async () => {
        const nuevaCola = await api.moverEnCola(sesion.id_sesion, idCancion, usuario.id, direccion);
        setTurnos((prev) => [...prev.filter((t) => t.estado !== "En cola"), ...nuevaCola]);
      });
    } catch (e) {
      push(e.message, "error");
    } finally {
      setMoviendoCola("");
    }
  }

  async function quitarDeCola(idCancion) {
    try {
      await conAccionLocal(async () => {
        await api.quitarDeCola(sesion.id_sesion, idCancion, usuario.id);
        setTurnos((prev) => prev.filter((t) => t.id_cancion !== idCancion));
        push("Sacada de la cola", "success");
      });
    } catch (e) {
      push(e.message, "error");
    }
  }

  function abrirSelectorCantantes(idCancion) {
    setCancionExpandida((actual) => (actual === idCancion ? null : idCancion));
    setCantantesElegidos([]);
  }

  function toggleCantante(nombre) {
    setCantantesElegidos((prev) => (prev.includes(nombre) ? prev.filter((n) => n !== nombre) : [...prev, nombre]));
  }

  async function siguiente() {
    if (accionEnCurso.current) return;
    accionEnCurso.current = true;
    setPidiendo(true);
    try {
      await conAccionLocal(async () => {
        const t = await api.siguienteCancion(sesion.id_sesion, usuario.id, modo);
        // Se filtra por id de fila, no por id_cancion: una canción se puede
        // repetir más tarde en la noche, y filtrar por canción borraba de la
        // lista la vuelta anterior. Sirve igual para la fila que venía de la
        // cola, porque "siguiente" la promueve manteniendo su id.
        setTurnos((prev) => [...prev.filter((x) => x.id !== t.id), t]);
      });
    } catch (e) {
      push(e.message, "error");
    } finally {
      setPidiendo(false);
      accionEnCurso.current = false;
    }
  }

  async function crearDuelo(ladoA, ladoB, idCancion) {
    setCreandoDuelo(true);
    try {
      await conAccionLocal(async () => {
        await api.crearDuelo(sesion.id_sesion, usuario.id, ladoA, ladoB, idCancion);
        setTurnos(await api.detalleSesion(sesion.id_sesion));
        setArmandoDuelo(false);
        push("¡Que empiece el duelo! ⚔️", "success");
      });
    } catch (e) {
      push(e.message, "error");
    } finally {
      setCreandoDuelo(false);
    }
  }

  async function marcarCantada(puntuacion) {
    if (marcando || accionEnCurso.current) return;
    accionEnCurso.current = true;
    setMarcando(true);
    const eraDuelo = Boolean(pendiente.id_duelo);
    try {
      await conAccionLocal(async () => {
        const actualizado = await api.marcarCantada(sesion.id_sesion, pendiente.id_cancion, puntuacion);
        if (eraDuelo) {
          // En un duelo, cerrar un lado arma el otro (o el resultado) del lado
          // del servidor: se trae la noche entera para mostrarlo ya mismo.
          setTurnos(await api.detalleSesion(sesion.id_sesion));
        } else {
          setTurnos((prev) => prev.map((t) => (t.turno === actualizado.turno ? actualizado : t)));
        }
        setPuntuando(false);
        push("¡Puntuación registrada! 🌟", "success");
      });
    } catch (e) {
      push(e.message, "error");
    } finally {
      setMarcando(false);
      accionEnCurso.current = false;
    }
  }

  async function saltar() {
    if (marcando) return;
    setMarcando(true);
    try {
      const eraDuelo = Boolean(pendiente.id_duelo);
      await conAccionLocal(async () => {
        const actualizado = await api.saltarCancion(sesion.id_sesion, pendiente.id_cancion);
        if (eraDuelo) setTurnos(await api.detalleSesion(sesion.id_sesion));
        else setTurnos((prev) => prev.map((t) => (t.turno === actualizado.turno ? actualizado : t)));
      });
    } catch (e) {
      push(e.message, "error");
    } finally {
      setMarcando(false);
    }
  }

  async function finalizar() {
    if (!confirm("¿Terminar la sesión de karaoke?")) return;
    try {
      await api.finalizarSesion(sesion.id_sesion);
      push("Sesión finalizada. ¡Buena noche! 🎉", "success");
      navigate("/ranking");
    } catch (e) {
      push(e.message, "error");
    }
  }

  if (sesion === undefined) return <p className="text-white/40 text-center py-10">Cargando…</p>;
  if (sesion === null) {
    return (
      <CrearSesion
        onCreada={async (s) => {
          setSesion(s);
          setTurnos([]);
          anclarReto(s.id_sesion, []);
          setCanciones(await api.canciones({ id_usuario: usuario.id }));
        }}
      />
    );
  }

  return (
    <>
      {mostrarReto && <RetoModal participantes={sesion.participantes} onClose={() => setMostrarReto(false)} />}
      {retoPara && <RetoModal participantes={retoPara} onClose={() => setRetoPara(null)} />}
      <div className="flex flex-col gap-4 max-w-xl mx-auto">
      {/* flex-wrap en las dos filas: son cuatro botones que en un celular no
          entran en la misma línea que el título, y sin wrap empujaban la
          página entera hacia la derecha. */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="title-glow text-2xl">Karaoke en vivo</h2>
        <div className="flex flex-wrap items-center gap-2">
          <a href="#/tv" target="_blank" rel="noreferrer" className="btn-ghost !text-xs !py-1.5">
            📺 Modo TV
          </a>
          <button onClick={() => setMostrarReto(true)} className="btn-ghost !text-xs !py-1.5" title="Sacar un reto ahora">
            <IconDice /> Reto
          </button>
          <button
            onClick={alternarNotificaciones}
            className={`btn-ghost !text-xs !py-1.5 ${notifActivas ? "!text-neon-pinklight !border-neon-pinklight/40" : ""}`}
            title={notifActivas ? "Notificaciones activadas" : "Avisarme cuando me toque cantar"}
          >
            <IconBell /> {notifActivas ? "Notif. ON" : "Notif."}
          </button>
          <button onClick={finalizar} className="btn-danger !text-xs !py-1.5">
            Finalizar
          </button>
        </div>
      </div>
      <div className="card p-3 flex items-center gap-2 flex-wrap">
        <span className="text-xs text-white/40 flex items-center gap-1 shrink-0">
          <IconUsers /> {sesion.participantes.length} participando
        </span>
        <span className="w-px h-4 bg-white/10 shrink-0" />
        {sesion.participantes.map((p) => (
          <span key={p} className="flex items-center gap-1.5 pl-1 pr-2.5 py-1 rounded-full bg-white/5 border border-white/10">
            <span className="w-5 h-5 rounded-full bg-gradient-to-br from-neon-purple to-neon-pink flex items-center justify-center font-display font-bold text-[10px] shrink-0">
              {p[0]?.toUpperCase()}
            </span>
            <span className="text-xs font-medium">{p}</span>
          </span>
        ))}
      </div>

      {pendiente ? (
        <>
          <div className="card p-6 text-center">
            {pendiente.id_duelo && <DueloEnCurso turno={pendiente} turnoA={turnoADelDuelo} />}
            <p className="text-xs uppercase tracking-widest text-neon-pinklight font-semibold mb-2">
              Turno de {formatCantantes(pendiente.cantada_por)}
            </p>
            <h3 className="font-display font-extrabold text-2xl mb-1">{pendiente.cancion?.titulo}</h3>
            <p className="text-white/60 mb-3">{pendiente.cancion?.artista}</p>
            <div className="mb-4">
              <YouTubePlayer linkYoutube={pendiente.cancion?.link_youtube} />
              <CastYoutubeButton linkYoutube={pendiente.cancion?.link_youtube} />
            </div>
            <Temporizador turnoKey={pendiente.turno} />
            {!puntuando ? (
              <div className="flex gap-2 justify-center mt-2">
                <button
                  onClick={() => (hayVotos ? marcarCantada(undefined) : setPuntuando(true))}
                  disabled={marcando}
                  className="btn-primary flex-1"
                >
                  <IconCheck /> {hayVotos ? "Cerrar y marcar cantada" : "Cantada"}
                </button>
                <button onClick={saltar} disabled={marcando} className="btn-ghost flex-1">
                  <IconSkip /> Saltar
                </button>
              </div>
            ) : (
              <Puntuador onElegir={marcarCantada} onCancelar={() => setPuntuando(false)} />
            )}
          </div>
          {/* key por fila: los dos lados de un duelo son la misma canción, y sin
              esto la votación del lado B arrancaba mostrando los votos del A. */}
          <BotonesReaccion key={`r-${pendiente.id}`} sesion={sesion} pendiente={pendiente} usuario={usuario} />
          <VotacionEnVivo key={pendiente.id} sesion={sesion} pendiente={pendiente} usuario={usuario} onListoParaMarcar={setHayVotos} />
        </>
      ) : armandoDuelo && esAdmin ? (
        <DueloSetup
          participantes={sesion.participantes}
          canciones={canciones}
          creando={creandoDuelo}
          onCrear={crearDuelo}
          onCancelar={() => setArmandoDuelo(false)}
        />
      ) : mostrarResultadoDuelo ? (
        <DueloResultado
          key={resultadoDuelo.b.id_duelo}
          turnoA={resultadoDuelo.a}
          turnoB={resultadoDuelo.b}
          puedeDarReto
          onReto={(perdedores) => setRetoPara(perdedores)}
          onCerrar={() => setDueloCerrado(resultadoDuelo.b.id_duelo)}
        />
      ) : (
        <div className="card p-8 text-center">
          <p className="text-white/50 mb-4">
            {modo === "cola"
              ? cola.length > 0
                ? `Sigue "${cola[0].cancion?.titulo}" (primera en la cola)`
                : "La cola está vacía — agregá canciones o cambiá a Aleatorio"
              : !proximoCantante
              ? "Listo para el siguiente turno"
              : quedanSinCantar
              ? `Modo aleatorio: le toca a ${proximoCantante} y se sortea entre las canciones que cargó`
              : `Ya se cantaron todas: le toca a ${proximoCantante} y se repite alguna de las suyas`}
          </p>
          {esAdmin ? (
            <div className="flex flex-wrap gap-2 justify-center">
              <button
                onClick={siguiente}
                className="btn-primary text-lg !px-8 !py-3"
                disabled={pidiendo || (modo === "cola" && cola.length === 0)}
              >
                {pidiendo ? "Eligiendo…" : modo === "cola" ? "▶ Siguiente de la cola" : "🎲 Siguiente canción"}
              </button>
              {sesion.participantes.length >= 2 && (
                <button onClick={() => setArmandoDuelo(true)} className="btn-ghost text-lg !px-6 !py-3">
                  ⚔️ Duelo
                </button>
              )}
            </div>
          ) : (
            <p className="text-white/30 text-sm">Esperando a que el admin elija la siguiente canción…</p>
          )}
        </div>
      )}

      <div className="card p-4">
        <div className="flex items-center justify-between mb-2 flex-wrap gap-2">
          <p className="label !mb-0">Cola ({cola.length})</p>
          <div className="flex items-center gap-1.5">
            <div className="flex rounded-lg border border-white/10 overflow-hidden text-xs">
              <button
                onClick={() => cambiarModo("aleatorio")}
                className={`px-2.5 py-1.5 font-semibold transition-colors ${
                  modo === "aleatorio" ? "bg-gradient-to-r from-neon-purple/80 to-neon-pink/80 text-white" : "text-white/50 hover:text-white"
                }`}
              >
                🎲 Aleatorio
              </button>
              <button
                onClick={() => cambiarModo("cola")}
                className={`px-2.5 py-1.5 font-semibold transition-colors ${
                  modo === "cola" ? "bg-gradient-to-r from-neon-purple/80 to-neon-pink/80 text-white" : "text-white/50 hover:text-white"
                }`}
              >
                📋 Cola
              </button>
            </div>
            <button onClick={() => setMostrarCola((m) => !m)} className="btn-ghost !text-xs !py-1.5">
              <IconPlus /> {mostrarCola ? "Cerrar" : "Agregar canción"}
            </button>
          </div>
        </div>
        {cola.length > 0 && (
          <div className="flex flex-col gap-1.5 mb-2">
            {cola.map((t, i) => (
              <div key={t.id} className="flex items-center gap-2 text-sm">
                <span className="text-white/30 text-xs w-4">{i + 1}.</span>
                <span className="truncate flex-1">
                  {t.cancion?.titulo} <span className="text-white/40">— {t.cancion?.artista}</span>
                  {t.cantada_por && <span className="text-white/40"> · {formatCantantes(t.cantada_por)}</span>}
                </span>
                {esAdmin && (
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      onClick={() => moverEnCola(t.id_cancion, "arriba")}
                      disabled={i === 0 || moviendoCola === t.id_cancion}
                      className="text-white/40 hover:text-white disabled:opacity-20 px-1"
                      title="Subir"
                    >
                      ↑
                    </button>
                    <button
                      onClick={() => moverEnCola(t.id_cancion, "abajo")}
                      disabled={i === cola.length - 1 || moviendoCola === t.id_cancion}
                      className="text-white/40 hover:text-white disabled:opacity-20 px-1"
                      title="Bajar"
                    >
                      ↓
                    </button>
                    <button onClick={() => quitarDeCola(t.id_cancion)} className="text-white/40 hover:text-red-400 px-1" title="Quitar de la cola">
                      <IconTrash />
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
        {mostrarCola && (
          <div className="flex flex-col gap-1.5 max-h-56 overflow-y-auto border-t border-white/10 pt-2 mt-1">
            {disponiblesParaCola.length === 0 ? (
              // Sin este atajo la pantalla quedaba sin salida: avisaba que no
              // quedaban canciones y no ofrecía cómo seguir (hay que cargar
              // temas nuevos desde la pestaña Canciones, no desde acá).
              <div className="text-center py-3">
                <p className="text-white/40 text-sm mb-3">
                  Ya usaron todas las canciones del grupo esta noche.
                </p>
                <button onClick={() => navigate("/")} className="btn-primary !py-1.5 !text-xs">
                  <IconPlus /> Cargar canciones nuevas
                </button>
              </div>
            ) : (
              disponiblesParaCola.map((c) => (
                <div key={c.id} className="rounded-lg hover:bg-white/5">
                  <button
                    type="button"
                    onClick={() => abrirSelectorCantantes(c.id)}
                    className="flex items-center justify-between gap-2 text-sm text-left p-1.5 w-full"
                  >
                    <span className="truncate">
                      {c.titulo} <span className="text-white/40">— {c.artista}</span>
                    </span>
                    <IconPlus className="shrink-0 text-white/40" />
                  </button>
                  {cancionExpandida === c.id && (
                    <div className="px-1.5 pb-2.5 flex flex-col gap-2">
                      <p className="text-[11px] text-white/40">¿Quién canta? (opcional — vacío = se asigna por turno)</p>
                      <div className="flex flex-wrap gap-1.5">
                        {sesion.participantes.map((p) => (
                          <button
                            key={p}
                            type="button"
                            onClick={() => toggleCantante(p)}
                            className={cantantesElegidos.includes(p) ? "chip-active" : "chip"}
                          >
                            {p}
                          </button>
                        ))}
                      </div>
                      <button onClick={() => agregarACola(c.id, cantantesElegidos)} className="btn-primary !py-1.5 !text-xs self-start">
                        <IconPlus /> {cantantesElegidos.length >= 2 ? "Agregar dueto" : "Agregar a la cola"}
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {resueltos.length > 0 && (
        <div className="mt-2">
          <p className="label mb-2">Playlist de la noche</p>
          <div className="flex flex-col gap-2">
            {[...resueltos].reverse().map((t) => (
              <div key={t.id} className="card p-3 flex items-center justify-between gap-3 text-sm">
                <div className="min-w-0">
                  <p className="font-medium truncate">
                    #{t.turno} {t.id_duelo ? "⚔️ " : ""}
                    {t.cancion?.titulo} <span className="text-white/40">— {formatCantantes(t.cantada_por)}</span>
                  </p>
                </div>
                <span
                  className={`chip shrink-0 ${
                    t.estado === "Cantada" ? "!bg-emerald-500/15 !text-emerald-300 !border-emerald-500/30" : t.estado === "Saltada" ? "!bg-white/5 !text-white/40" : ""
                  }`}
                >
                  {t.estado === "Cantada" ? `★ ${t.puntuacion}` : t.estado}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
      </div>
    </>
  );
}
