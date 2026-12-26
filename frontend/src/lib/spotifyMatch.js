// Cruce entre lo que la persona escucha en Spotify y la lista de canciones del
// grupo. Sin dependencias del navegador para poder probarlo con node --test.

export function normalizar(s) {
  return (s || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    // "Tusa - Remix", "Vivir Mi Vida (Live)", "feat. X": lo que va después
    // de un guion o entre paréntesis no ayuda a reconocer la canción.
    .replace(/\s+[-–—]\s+.*$/, "")
    .replace(/[([].*?[)\]]/g, "")
    .replace(/\b(feat|ft)\b.*$/, "")
    .replace(/[^a-z0-9ñ ]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function mismoArtista(a, b) {
  const x = normalizar(a);
  const y = normalizar(b);
  if (!x || !y) return false;
  return x === y || x.includes(y) || y.includes(x);
}

// spotify: {canciones: [{titulo, artistas: [..], imagen}], artistas: [nombre]}
// catalogo: canciones del grupo [{id, titulo, artista, ...}]
// Devuelve {enLista: [{cancion, porque}], paraAgregar: [{titulo, artista, imagen}]}
export function recomendar(spotify, catalogo, { maxAgregar = 12, maxEnLista = 12 } = {}) {
  const enLista = [];
  const vistos = new Set();
  const paraAgregar = [];

  for (const t of spotify.canciones) {
    const titulo = normalizar(t.titulo);
    if (!titulo) continue;
    const enCatalogo = catalogo.find(
      (c) => normalizar(c.titulo) === titulo && t.artistas.some((a) => mismoArtista(a, c.artista))
    );
    if (enCatalogo) {
      if (!vistos.has(enCatalogo.id)) {
        vistos.add(enCatalogo.id);
        enLista.push({ cancion: enCatalogo, porque: "cancion" });
      }
    } else if (!paraAgregar.some((p) => normalizar(p.titulo) === titulo)) {
      paraAgregar.push({ titulo: t.titulo, artista: t.artistas[0] || "", imagen: t.imagen || "" });
    }
  }

  // Después, canciones de la lista de artistas que escucha aunque no esa canción.
  for (const nombre of spotify.artistas) {
    for (const c of catalogo) {
      if (!vistos.has(c.id) && mismoArtista(nombre, c.artista)) {
        vistos.add(c.id);
        enLista.push({ cancion: c, porque: "artista" });
      }
    }
  }

  return { enLista: enLista.slice(0, maxEnLista), paraAgregar: paraAgregar.slice(0, maxAgregar) };
}
