// Modo liviano para navegadores de televisores (Samsung Tizen, LG webOS y
// parecidos). Tienen muy poca memoria y GPU: con desenfoques, sombras,
// fondos fijos y animaciones encima de un video de YouTube, el navegador de
// la tele cerraba la página a mitad de canción ("Renderer process has
// crashed"). En esos navegadores se apaga todo eso solo.
//
// También se puede forzar desde cualquier equipo con ?liviano=1 en la
// dirección (y volver con ?liviano=0); queda guardado en ese navegador.

const CLAVE = "kt_liviano";
const TELE = /Tizen|SMART-TV|SmartTV|Web0S|webOS|NetCast|HbbTV|BRAVIA|VIDAA|AFT[A-Z]|CrKey|GoogleTV|Android TV/i;

function forzado() {
  const params = new URLSearchParams(
    window.location.search || (window.location.hash.split("?")[1] ?? "")
  );
  const valor = params.get("liviano");
  try {
    if (valor === "1" || valor === "0") localStorage.setItem(CLAVE, valor);
    return localStorage.getItem(CLAVE);
  } catch {
    return valor;
  }
}

function calcular() {
  const f = forzado();
  if (f === "1") return true;
  if (f === "0") return false;
  return TELE.test(navigator.userAgent || "");
}

export const modoLiviano = calcular();

if (modoLiviano) document.documentElement.classList.add("liviano");
