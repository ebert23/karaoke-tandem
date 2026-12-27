import React, { createContext, useContext, useEffect, useState } from "react";
import { useGroup } from "./GroupContext.jsx";
import { api } from "./api.js";
import { cerrarSesion, cuentasDisponibles, sesion } from "./cuenta.js";
import { usuarioStorageKey } from "./storageKeys.js";

const IdentityContext = createContext(null);

export function IdentityProvider({ children }) {
  const { grupo } = useGroup();
  const [usuario, setUsuario] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(usuarioStorageKey(grupo.id)) || "null");
    } catch {
      return null;
    }
  });
  const [cuenta, setCuenta] = useState(sesion);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (usuario) localStorage.setItem(usuarioStorageKey(grupo.id), JSON.stringify(usuario));
  }, [usuario, grupo.id]);

  // cuenta.js avisa cuando se inicia o se cierra sesión (o vence).
  useEffect(() => {
    const alCambiar = () => setCuenta(sesion());
    window.addEventListener("kt-cuenta", alCambiar);
    return () => window.removeEventListener("kt-cuenta", alCambiar);
  }, []);

  // Con sesión iniciada, la persona de este grupo es la de su cuenta. Si el
  // celular venía usando un usuario sin cuenta, se le liga (conserva sus
  // puntos y su rol de admin). Corre al volver de Google o al entrar con
  // correo, y al abrir la app en otro grupo con la misma cuenta.
  // Por uid y no por email: con Spotify el email puede venir vacío.
  const idCuenta = cuenta?.uid || cuenta?.email || "";
  const tieneSesion = Boolean(cuenta);
  useEffect(() => {
    if (!cuentasDisponibles() || !tieneSesion || usuario?.con_cuenta) return;
    let vivo = true;
    setLoading(true);
    setError("");
    api
      .entrarConCuenta("", usuario?.id || "")
      .then((u) => vivo && setUsuario(u))
      .catch((e) => vivo && setError(e.message || "No se pudo entrar con tu cuenta."))
      .finally(() => vivo && setLoading(false));
    return () => {
      vivo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tieneSesion, idCuenta, grupo.id, usuario?.con_cuenta]);

  async function ingresar(nombre) {
    setLoading(true);
    setError("");
    try {
      const u = await api.loginOCrear(nombre);
      setUsuario(u);
      return u;
    } catch (e) {
      setError(e.message || "No se pudo ingresar. Revisa tu conexión.");
      throw e;
    } finally {
      setLoading(false);
    }
  }

  function salir() {
    localStorage.removeItem(usuarioStorageKey(grupo.id));
    setUsuario(null);
    // Sin esto, la sesión de la cuenta volvería a entrar sola como la misma persona.
    if (sesion()) cerrarSesion();
  }

  return (
    <IdentityContext.Provider value={{ usuario, setUsuario, ingresar, salir, loading, error, setError, cuenta }}>
      {children}
    </IdentityContext.Provider>
  );
}

export function useIdentity() {
  const ctx = useContext(IdentityContext);
  if (!ctx) throw new Error("useIdentity debe usarse dentro de IdentityProvider");
  return ctx;
}
