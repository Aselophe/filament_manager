import { test } from "node:test";
import assert from "node:assert/strict";
import { matcher } from "../../filament_manager_beta/app/static/js/text-search.js";

test("tous les mots, dans n'importe quel ordre, sans accents ni majuscules", () => {
  const label = "Polymaker PolyTerra PLA Vert forêt";
  for (const q of ["polymaker vert", "FORET polyterra", "vert  ", ""]) assert.equal(matcher(q)([label]), true, q);
  assert.equal(matcher("polymaker rouge")([label]), false);
});

test("les mots peuvent être dans des champs différents, vides compris", () => {
  assert.equal(matcher("vert 7612")(["Vert forêt", null, undefined, "7612345"]), true);
  assert.equal(matcher("l'etagere")(["Pour l’étagère"]), true);
});

test("numéro de bobine : exact, jamais une partie", () => {
  for (const q of ["1", "#1", "n°1", "n° 1", "vert n° 1"]) {
    assert.equal(matcher(q)(["Vert"], 1), true, q);
    assert.equal(matcher(q)(["Vert"], 12), false, q);
  }
  assert.equal(matcher("#175")(["PLA 175"], 3), false); // « # » : le numéro seulement
});

test("sans numéro, « null » n'est qu'un mot ; mêmes équivalences que le serveur", () => {
  assert.equal(matcher("null")(["Vert"]), false);
  assert.equal(matcher("strasse")(["Straße"]), true);
  assert.equal(matcher("nº 4,")(["Vert"], 4), true);
});
