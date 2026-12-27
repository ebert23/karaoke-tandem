// Cuentas con Supabase Auth (Google, Spotify o correo), sin librerías: se usa la API
// REST de Supabase Auth directamente.
//
// La sesión (token de acceso y de refresco) vive en localStorage. api.js la
// manda en Authorization a nuestro servidor, que la valida con Supabase.
//
// La URL del proyecto y la clave anon/publishable son públicas por diseño
// (van en cualquier app web que use Supabase).

const URL_SUPABASE = (import.meta.env.VITE_SUPABASE_URL || "https://fgryxtlphaucjqxyzjou.supabase.co").replace(/\/$/, "");
const ANON = import.meta.env.VITE_SUPABASE_ANON_KEY || "sb_publishable_KufsJUTRKkm-pAlsQ7NVTQ_avzsY9Z7";
const SESION_KEY = "kt_cuenta";
const PKCE_KEY = "kt_cuenta_pkce";
const ERROR_KEY = "kt_cuenta_error";

export function cuentasDisponibles() {
  return Boolean(URL_SUPABASE && ANON);
}

export function sesion() {
  try {
    return JSON.parse(localStorage.getItem(SESION_KEY) || "null");
  } catch {
    return null;
  }
}

export function ultimoErrorCuenta() {
  const e = localStorage.getItem(ERROR_KEY) || "";
  localStorage.removeItem(ERROR_KEY);
  return e;
}

function nombreDe(meta) {
  for (const clave of ["full_name", "name", "preferred_username", "user_name", "nickname"]) {
    const v = meta?.[clave];
    if (typeof v === "string" && v.trim()) return v.trim().replace(/\s+/g, " ").slice(0, 40);
  }
  return "";
}

function guardar(t) {
  const u = t.user;
  const meta = u?.user_metadata || {};
  // Solo se reusan los datos guardados cuando la respuesta no trae al
  // usuario (enlace de confirmación de correo). Con un ingreso nuevo nunca:
  // podría ser otra persona en el mismo celular.
  const previo = u ? null : sesion();
  const s = {
    access_token: t.access_token,
    refresh_token: t.refresh_token,
    expira: Date.now() + ((t.expires_in || 3600) - 60) * 1000,
    uid: u?.id || previo?.uid || "",
    // Spotify puede no mandar email: queda vacío y se muestra el nombre.
    email: u?.email || previo?.email || "",
    nombre: nombreDe(meta) || previo?.nombre || "",
    proveedor: u?.app_metadata?.provider || previo?.proveedor || "",
  };
  localStorage.setItem(SESION_KEY, JSON.stringify(s));
  // Avisa a la app (IdentityContext) que cambió la sesión.
  window.dispatchEvent(new Event("kt-cuenta"));
  return s;
}

async function auth(path, body) {
  const res = await fetch(`${URL_SUPABASE}/auth/v1${path}`, {
    method: "POST",
    headers: { apikey: ANON, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  let datos = {};
  try {
    datos = await res.json();
  } catch {
    /* sin cuerpo */
  }
  if (!res.ok) throw new Error(traducir(datos.error_description || datos.msg || datos.message || datos.error || ""));
  return datos;
}

function traducir(msg) {
  const m = msg.toLowerCase();
  if (m.includes("invalid login credentials")) return "Correo o contraseña incorrectos.";
  if (m.includes("email not confirmed")) return "Confirma tu correo con el enlace que te enviamos y vuelve a entrar.";
  if (m.includes("already registered") || m.includes("already been registered"))
    return "Ese correo ya tiene cuenta. Toca Entrar.";
  if (m.includes("password") && m.includes("6")) return "La contraseña tiene que tener al menos 6 caracteres.";
  if (m.includes("rate limit") || m.includes("too many")) return "Demasiados intentos. Espera unos minutos.";
  if (m.includes("invalid") && m.includes("email")) return "Ese correo no es válido.";
  return msg ? `No se pudo: ${msg}` : "No se pudo conectar con el servicio de cuentas.";
}

// Token de acceso vigente (lo refresca si venció), o "" si no hay sesión.
let refrescando = null;
export async function tokenVigente() {
  const s = sesion();
  if (!s) return "";
  if (Date.now() < s.expira) return s.access_token;
  if (!refrescando) {
    refrescando = auth("/token?grant_type=refresh_token", { refresh_token: s.refresh_token })
      .then((t) => guardar(t).access_token)
      .catch(() => {
        localStorage.removeItem(SESION_KEY);
        window.dispatchEvent(new Event("kt-cuenta"));
        return "";
      })
      .finally(() => {
        refrescando = null;
      });
  }
  return refrescando;
}

function base64url(bytes) {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

const NOMBRES = { google: "Google", spotify: "Spotify" };

// Ingreso con un proveedor externo (Google o Spotify) por PKCE: Supabase
// manda a la persona al proveedor y la devuelve a /auth?code=…
export async function entrarCon(proveedor, volverA = "/") {
  const bytes = new Uint8Array(48);
  crypto.getRandomValues(bytes);
  const verifier = base64url(bytes);
  const challenge = base64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  localStorage.setItem(PKCE_KEY, JSON.stringify({ verifier, volverA, proveedor, creado: Date.now() }));
  localStorage.removeItem(ERROR_KEY);
  const params = new URLSearchParams({
    provider: proveedor,
    redirect_to: `${window.location.origin}/auth`,
    code_challenge: challenge,
    code_challenge_method: "s256",
  });
  window.location.assign(`${URL_SUPABASE}/auth/v1/authorize?${params}`);
}

export const entrarConGoogle = (volverA = "/") => entrarCon("google", volverA);
export const entrarConSpotify = (volverA = "/") => entrarCon("spotify", volverA);

// main.jsx lo llama cuando Supabase devuelve a /auth?code=…
export async function completarGoogle(searchParams) {
  let guardado = null;
  try {
    guardado = JSON.parse(localStorage.getItem(PKCE_KEY) || "null");
  } catch {
    guardado = null;
  }
  localStorage.removeItem(PKCE_KEY);
  try {
    const error = searchParams.get("error_description") || searchParams.get("error");
    const nombre = NOMBRES[guardado?.proveedor] || "Google";
    if (error) {
      // Spotify en plan Personal solo deja entrar a las cuentas autorizadas
      // en el panel de la app (User Management): el resto vuelve con error.
      // Solo se culpa a la lista de cuentas autorizadas cuando Spotify lo
      // dice; cualquier otro error se muestra tal cual, para poder arreglarlo.
      if (guardado?.proveedor === "spotify" && /not registered|access_denied|user may not/i.test(error)) {
        throw new Error(
          `Spotify no dejó entrar con esa cuenta. Por ahora solo pueden entrar con Spotify las cuentas que autorizó el admin; entra con Google o con correo. (${error})`
        );
      }
      throw new Error(`No se pudo entrar con ${nombre} (${error}).`);
    }
    if (!guardado || Date.now() - (guardado.creado || 0) > 15 * 60 * 1000) {
      throw new Error(`El ingreso con ${nombre} venció. Prueba de nuevo.`);
    }
    const t = await auth("/token?grant_type=pkce", {
      auth_code: searchParams.get("code") || "",
      code_verifier: guardado.verifier,
    });
    guardar(t);
  } catch (e) {
    localStorage.setItem(ERROR_KEY, e.message);
  }
  return guardado?.volverA || "/";
}

// Enlace de confirmación de correo: Supabase vuelve con #access_token=… en
// el hash (que la app usa para sus rutas). main.jsx lo procesa antes.
export function completarDesdeHash(hash) {
  const p = new URLSearchParams(hash.replace(/^#/, ""));
  if (!p.get("access_token")) return false;
  guardar({
    access_token: p.get("access_token"),
    refresh_token: p.get("refresh_token"),
    expires_in: Number(p.get("expires_in") || 3600),
  });
  return true;
}

export async function entrarConCorreo(email, password) {
  return guardar(await auth("/token?grant_type=password", { email, password }));
}

// Devuelve {confirmar: true} si Supabase pide confirmar el correo antes.
export async function crearCuentaConCorreo(email, password, nombre) {
  const r = await fetch(
    `${URL_SUPABASE}/auth/v1/signup?redirect_to=${encodeURIComponent(`${window.location.origin}/`)}`,
    {
      method: "POST",
      headers: { apikey: ANON, "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, data: { full_name: nombre } }),
    }
  );
  let datos = {};
  try {
    datos = await r.json();
  } catch {
    /* sin cuerpo */
  }
  if (!r.ok) throw new Error(traducir(datos.error_description || datos.msg || datos.message || datos.error || ""));
  if (datos.access_token) {
    guardar(datos);
    return { confirmar: false };
  }
  return { confirmar: true };
}

export async function cerrarSesion() {
  const s = sesion();
  localStorage.removeItem(SESION_KEY);
  window.dispatchEvent(new Event("kt-cuenta"));
  if (s?.access_token && cuentasDisponibles()) {
    fetch(`${URL_SUPABASE}/auth/v1/logout`, {
      method: "POST",
      headers: { apikey: ANON, Authorization: `Bearer ${s.access_token}` },
    }).catch(() => {});
  }
}
