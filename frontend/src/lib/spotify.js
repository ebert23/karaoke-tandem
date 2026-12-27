// Conexión con Spotify desde el navegador (Authorization Code + PKCE).
//
// Todo queda en este celular: el token vive en localStorage y las canciones
// que escucha la persona nunca se mandan al servidor de la app. Por eso no
// hace falta client secret: con PKCE alcanza el Client ID, que es público.
//
// Mientras la app de Spotify esté en el plan Personal, solo pueden conectarse
// las cuentas que el dueño agregó en el panel de Spotify (User Management).
// Al resto Spotify le responde 403, y acá se muestra un aviso claro.

// El Client ID es público (con PKCE no hay secreto en el navegador), así que
// va escrito acá. VITE_SPOTIFY_CLIENT_ID lo reemplaza si algún día se usa otra
// app de Spotify, por ejemplo una del plan Business.
const CLIENT_ID = import.meta.env.VITE_SPOTIFY_CLIENT_ID || "2496d31be4c846fc8953065407eadfbb";
const SCOPES = "user-top-read user-library-read playlist-read-private playlist-read-collaborative";
const TOKEN_KEY = "kt_spotify";
const CACHE_KEY = "kt_spotify_canciones";
const PKCE_KEY = "kt_spotify_pkce";
const ERROR_KEY = "kt_spotify_error";
const PKCE_VIGENCIA_MS = 15 * 60 * 1000;
const CACHE_MS = 60 * 60 * 1000; // una hora: si agrega canciones en Spotify, las ve pronto

export class SinAccesoSpotify extends Error {}

export function spotifyDisponible() {
  return Boolean(CLIENT_ID);
}

export function redirectUri() {
  return `${window.location.origin}/spotify`;
}

export function conectado() {
  return Boolean(leerToken());
}

function leerToken() {
  try {
    return JSON.parse(localStorage.getItem(TOKEN_KEY) || "null");
  } catch {
    return null;
  }
}

export function desconectar() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(CACHE_KEY);
}

// El último problema al conectar, para mostrarlo en el recuadro de Spotify
// aunque la persona no haya visto la página de vuelta. Se lee una sola vez.
export function ultimoError() {
  const e = localStorage.getItem(ERROR_KEY) || "";
  localStorage.removeItem(ERROR_KEY);
  return e;
}

function base64url(bytes) {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function aleatorio(n) {
  const bytes = new Uint8Array(n);
  crypto.getRandomValues(bytes);
  return base64url(bytes);
}

export async function iniciarConexion(volverA = "/") {
  const verifier = aleatorio(48);
  const state = aleatorio(16);
  const challenge = base64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  // localStorage y no sessionStorage: en el iPhone, Spotify puede devolver a
  // la persona en otra pestaña (o desde su app), y sessionStorage es por
  // pestaña. Con eso el código llegaba sin su verificador y no se conectaba.
  localStorage.setItem(PKCE_KEY, JSON.stringify({ verifier, state, volverA, creado: Date.now() }));
  localStorage.removeItem(ERROR_KEY);
  const params = new URLSearchParams({
    client_id: CLIENT_ID,
    response_type: "code",
    redirect_uri: redirectUri(),
    code_challenge_method: "S256",
    code_challenge: challenge,
    scope: SCOPES,
    state,
  });
  window.location.assign(`https://accounts.spotify.com/authorize?${params}`);
}

async function pedirToken(cuerpo) {
  const res = await fetch("https://accounts.spotify.com/api/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: CLIENT_ID, ...cuerpo }),
  });
  if (!res.ok) {
    let detalle = "";
    try {
      const b = await res.json();
      detalle = b.error_description || b.error || "";
    } catch {
      /* sin JSON */
    }
    throw new Error(`Spotify no aceptó la conexión${detalle ? ` (${detalle})` : ""}. Prueba conectarte de nuevo.`);
  }
  const t = await res.json();
  const previo = leerToken();
  const token = {
    access_token: t.access_token,
    // Spotify a veces no manda uno nuevo al refrescar: se conserva el anterior.
    refresh_token: t.refresh_token || previo?.refresh_token,
    expira: Date.now() + (t.expires_in - 60) * 1000,
  };
  localStorage.setItem(TOKEN_KEY, JSON.stringify(token));
  return token;
}

// Lo llama main.jsx cuando Spotify devuelve a la persona a /spotify.
// Devuelve la ruta de la app (sin #) a la que hay que volver.
export async function completarConexion(searchParams) {
  let guardado = null;
  try {
    guardado = JSON.parse(localStorage.getItem(PKCE_KEY) || "null");
  } catch {
    guardado = null;
  }
  localStorage.removeItem(PKCE_KEY);
  try {
    const error = searchParams.get("error");
    if (error) {
      throw new Error(
        error === "access_denied"
          ? "Cancelaste la conexión con Spotify."
          : `Spotify no dejó conectar la cuenta (${error}).`
      );
    }
    if (!guardado || Date.now() - (guardado.creado || 0) > PKCE_VIGENCIA_MS) {
      throw new Error("La conexión con Spotify venció. Toca Conectar Spotify de nuevo.");
    }
    if (searchParams.get("state") !== guardado.state) {
      throw new Error("La respuesta de Spotify no corresponde a este celular. Toca Conectar Spotify de nuevo.");
    }
    await pedirToken({
      grant_type: "authorization_code",
      code: searchParams.get("code") || "",
      redirect_uri: redirectUri(),
      code_verifier: guardado.verifier,
    });
  } catch (e) {
    localStorage.setItem(ERROR_KEY, e.message);
    throw e;
  }
  localStorage.removeItem(CACHE_KEY);
  return guardado.volverA || "/";
}

async function tokenVigente() {
  let t = leerToken();
  if (!t) return null;
  if (Date.now() > t.expira) {
    if (!t.refresh_token) {
      desconectar();
      return null;
    }
    try {
      t = await pedirToken({ grant_type: "refresh_token", refresh_token: t.refresh_token });
    } catch {
      desconectar();
      return null;
    }
  }
  return t.access_token;
}

async function api(path) {
  const token = await tokenVigente();
  if (!token) throw new SinAccesoSpotify("Conéctate a Spotify de nuevo.");
  const res = await fetch(`https://api.spotify.com/v1${path}`, { headers: { Authorization: `Bearer ${token}` } });
  if (res.status === 401) {
    desconectar();
    throw new SinAccesoSpotify("Conéctate a Spotify de nuevo.");
  }
  if (res.status === 403) {
    // Plan Personal de Spotify: la cuenta no está en la lista de usuarios,
    // o al dueño de la app le falta Premium. Spotify dice cuál en el cuerpo.
    let motivo = "";
    try {
      motivo = (await res.json())?.error?.message || "";
    } catch {
      /* sin JSON */
    }
    desconectar();
    if (/scope/i.test(motivo)) {
      // Se pidieron permisos nuevos (p. ej. leer playlists): hay que aceptar de nuevo.
      throw new SinAccesoSpotify("Toca Conectar Spotify de nuevo para darle permiso a la app de leer tus playlists.");
    }
    throw new SinAccesoSpotify(
      `Tu cuenta de Spotify todavía no tiene acceso. Pídele al admin del grupo que te agregue.${
        motivo ? ` Spotify dice: "${motivo}"` : ""
      }`
    );
  }
  if (!res.ok) throw new Error("Spotify no respondió. Prueba en un rato.");
  return res.json();
}

function pista(t) {
  return {
    titulo: t?.name || "",
    artistas: (t?.artists || []).map((a) => a.name),
    imagen: t?.album?.images?.at(-1)?.url || "",
  };
}

// En las respuestas de biblioteca y playlists la canción viene en `track`, y
// en la versión nueva de la API en `item`: se aceptan las dos.
const cancionDe = (i) => i?.track || i?.item || {};

// Si una consulta falla por otra cosa que no sea permisos (p. ej. Spotify
// cambió un endpoint), se sigue con las demás en vez de no mostrar nada.
async function opcional(path) {
  try {
    return await api(path);
  } catch (e) {
    if (e instanceof SinAccesoSpotify) throw e;
    return { items: [] };
  }
}

async function cancionesDePlaylists() {
  const listas = await opcional("/me/playlists?limit=20");
  const propias = (listas.items || []).filter(Boolean).slice(0, 8);
  const respuestas = await Promise.all(
    propias.map(async (pl) => {
      const r = await opcional(`/playlists/${pl.id}/items?limit=50`);
      if (r.items?.length) return r;
      return opcional(`/playlists/${pl.id}/tracks?limit=50`);
    })
  );
  return respuestas.flatMap((r) => (r.items || []).map((i) => pista(cancionDe(i))));
}

// {canciones: [{titulo, artistas, imagen}], artistas: [nombre]}: lo que más
// escuchó en los últimos meses, sus canciones guardadas y sus playlists.
export async function misCanciones({ refrescar = false } = {}) {
  if (!refrescar) {
    try {
      const c = JSON.parse(localStorage.getItem(CACHE_KEY) || "null");
      if (c && Date.now() - c.guardado < CACHE_MS && c.version === 2) return c.datos;
    } catch {
      /* cache dañado: se vuelve a pedir */
    }
  }
  const [corto, medio, guardadas, artistas, deListas] = await Promise.all([
    opcional("/me/top/tracks?limit=50&time_range=short_term"),
    opcional("/me/top/tracks?limit=50&time_range=medium_term"),
    opcional("/me/tracks?limit=50"),
    opcional("/me/top/artists?limit=30&time_range=medium_term"),
    cancionesDePlaylists(),
  ]);
  const canciones = [
    ...(corto.items || []).map(pista),
    ...(medio.items || []).map(pista),
    ...(guardadas.items || []).map((i) => pista(cancionDe(i))),
    ...deListas,
  ].filter((t) => t.titulo);
  const datos = { canciones, artistas: (artistas.items || []).map((a) => a?.name).filter(Boolean) };
  localStorage.setItem(CACHE_KEY, JSON.stringify({ guardado: Date.now(), version: 2, datos }));
  return datos;
}
