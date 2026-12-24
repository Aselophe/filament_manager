// Nouvelle bobine d'un « nouveau filament » : reprise de la référence si elle existe déjà.
import test from "node:test";
import assert from "node:assert/strict";
import { knownFilament } from "../../filament_manager_beta/app/static/js/known-filament.js";

const ref = (id, more = {}) => ({ id, brand_id: 1, material_id: 2, model: "PLA Basic", color_name: "Noir", translucent: false, diameter_mm: 1.75, ...more });
const typed = ref(undefined);

test("même marque, matière, modèle et couleur : référence reprise, sans tenir compte des majuscules ni des accents", () => {
  assert.equal(knownFilament([ref(1, { color_name: "Rouge" }), ref(2)], typed).id, 2);
  assert.equal(knownFilament([ref(3, { model: "pla basic", color_name: "NOIR" })], typed).id, 3);
  assert.equal(knownFilament([ref(4, { color_name: "Vert forêt" })], { ...typed, color_name: "vert foret" }).id, 4);
});

test("une différence suffit pour une nouvelle référence", () => {
  for (const other of [{ brand_id: 9 }, { material_id: 9 }, { model: "PLA Matte" }, { model: "" }, { color_name: "Gris" }, { translucent: true }, { diameter_mm: 2.85 }]) {
    assert.equal(knownFilament([ref(1, other)], typed), null);
  }
});
