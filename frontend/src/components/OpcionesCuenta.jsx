import React, { useState } from "react";
import {
  crearCuentaConCorreo,
  cuentasDisponibles,
  entrarConCorreo,
  entrarConGoogle,
  entrarConSpotify,
  ultimoErrorCuenta,
} from "../lib/cuenta.js";

function LogoGoogle() {
  return (
    <svg viewBox="0 0 48 48" className="w-5 h-5" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}

// "Continuar con Spotify" queda apagado salvo VITE_LOGIN_SPOTIFY=1 en Vercel:
// con el plan Personal de Spotify solo entran 5 cuentas autorizadas. Se
// prende cuando haya un plan de Spotify abierto a cualquiera (hay que volver
// a publicar para que tome el cambio, porque Vite la lee al armar la app).
const SPOTIFY_ACTIVO = import.meta.env.VITE_LOGIN_SPOTIFY === "1";

// Ingreso con cuenta: Google, Spotify o correo y contraseña (Supabase Auth). La
// persona vuelve a la misma pantalla; IdentityContext la liga al grupo.
export default function OpcionesCuenta({ volverA = "/" }) {
  const [modo, setModo] = useState(""); // "" | "entrar" | "crear"
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [nombre, setNombre] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState(ultimoErrorCuenta);
  const [aviso, setAviso] = useState("");

  if (!cuentasDisponibles()) return null;

  async function enviar(e) {
    e.preventDefault();
    setEnviando(true);
    setError("");
    setAviso("");
    try {
      if (modo === "crear") {
        const r = await crearCuentaConCorreo(email.trim(), password, nombre.trim());
        if (r.confirmar) {
          setAviso(`Te enviamos un enlace a ${email.trim()}. Ábrelo desde este celular para terminar.`);
        }
      } else {
        await entrarConCorreo(email.trim(), password);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <button
        type="button"
        onClick={() => entrarConGoogle(volverA)}
        className="cuenta-boton w-full flex items-center justify-center gap-3 rounded-xl bg-white text-ink-950 font-semibold py-3"
      >
        <LogoGoogle />
        Continuar con Google
      </button>

      {SPOTIFY_ACTIVO && (
      <button
        type="button"
        onClick={() => entrarConSpotify(volverA)}
        className="cuenta-boton w-full flex items-center justify-center gap-3 rounded-xl bg-[#1ED760] text-black font-semibold py-3"
      >
        Continuar con Spotify
      </button>
      )}

      {modo === "" ? (
        <button
          type="button"
          onClick={() => setModo("entrar")}
          className="cuenta-boton w-full rounded-xl border border-white/15 bg-white/[0.04] font-semibold py-3"
        >
          Continuar con correo
        </button>
      ) : (
        <form onSubmit={enviar} className="flex flex-col gap-2.5">
          <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-white/[0.04] border border-white/10" role="tablist">
            {[
              ["entrar", "Entrar"],
              ["crear", "Crear cuenta"],
            ].map(([m, t]) => (
              <button
                key={m}
                type="button"
                role="tab"
                aria-selected={modo === m}
                onClick={() => {
                  setModo(m);
                  setError("");
                }}
                className={`rounded-lg py-1.5 text-sm font-semibold ${modo === m ? "bg-white/10 text-white" : "text-white/50"}`}
              >
                {t}
              </button>
            ))}
          </div>
          {modo === "crear" && (
            <input
              className="input"
              placeholder="Tu nombre en el grupo"
              value={nombre}
              onChange={(e) => setNombre(e.target.value)}
              maxLength={40}
              autoComplete="nickname"
            />
          )}
          <input
            className="input"
            type="email"
            placeholder="Correo"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            required
          />
          <input
            className="input"
            type="password"
            placeholder={modo === "crear" ? "Contraseña (mínimo 6)" : "Contraseña"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={modo === "crear" ? "new-password" : "current-password"}
            minLength={6}
            required
          />
          <button className="btn-primary w-full" disabled={enviando || !email.trim() || password.length < 6}>
            {enviando ? "Un momento…" : modo === "crear" ? "Crear cuenta" : "Entrar"}
          </button>
        </form>
      )}

      {aviso && <p className="text-sm text-emerald-300">{aviso}</p>}
      {error && (
        <p className="text-sm text-neon-pinklight" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
