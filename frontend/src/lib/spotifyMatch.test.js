import test from "node:test";
import assert from "node:assert/strict";

import { normalizar, recomendar } from "./spotifyMatch.js";

test("normalizar quita tildes, versiones y feat", () => {
  assert.equal(normalizar("Corazón Partío - Remastered 2005"), "corazon partio");
  assert.equal(normalizar("Tusa (feat. Nicki Minaj)"), "tusa");
  assert.equal(normalizar("Despacito ft. Daddy Yankee"), "despacito");
});

test("recomendar separa lo que ya está en la lista de lo que falta agregar", () => {
  const spotify = {
    canciones: [
      { titulo: "Vivir Mi Vida", artistas: ["Marc Anthony"] },
      { titulo: "Tusa", artistas: ["KAROL G", "Nicki Minaj"] },
      { titulo: "Tusa", artistas: ["KAROL G"] },
    ],
    artistas: ["Juan Gabriel"],
  };
  const catalogo = [
    { id: "C1", titulo: "Vivir mi vida", artista: "Marc Anthony" },
    { id: "C2", titulo: "Querida", artista: "Juan Gabriel" },
    { id: "C3", titulo: "Otra", artista: "Nadie" },
  ];
  const r = recomendar(spotify, catalogo);
  assert.deepEqual(r.enLista.map((x) => [x.cancion.id, x.porque]), [["C1", "cancion"], ["C2", "artista"]]);
  assert.deepEqual(r.paraAgregar.map((x) => [x.titulo, x.artista]), [["Tusa", "KAROL G"]]);
});

test("el mismo título de otro artista no cuenta como la misma canción", () => {
  const r = recomendar(
    { canciones: [{ titulo: "Hello", artistas: ["Adele"] }], artistas: [] },
    [{ id: "C1", titulo: "Hello", artista: "Lionel Richie" }]
  );
  assert.equal(r.enLista.length, 0);
  assert.equal(r.paraAgregar.length, 1);
});
