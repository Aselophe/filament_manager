import { test } from "node:test";
import assert from "node:assert/strict";
import { alertRule, currentText, previewAlert } from "../../filament_manager/app/static/js/alerts.js";

const materials = [{ id: 1, name: "PLA" }, { id: 2, name: "PETG" }];
const summaries = [
  { filament_id: 10, material_id: 1, label: "Bambu Lab PLA Basic Noir", counts: { neuve: 2, entamee: 1 }, remaining_g: 2400 },
  { filament_id: 11, material_id: 1, label: "Elegoo PLA+ Blanc", counts: { neuve: 1, entamee: 0 }, remaining_g: 1000 },
  { filament_id: 12, material_id: 2, label: "Polymaker PETG Noir", counts: { neuve: 0, entamee: 1 }, remaining_g: 300 },
];

test("alertRule : phrase de la règle, singulier et pluriel", () => {
  assert.equal(alertRule({ unit: "neuves", threshold: 2 }), "moins de 2 bobines neuves");
  assert.equal(alertRule({ unit: "neuves", threshold: 1 }), "moins de 1 bobine neuve");
  assert.equal(alertRule({ unit: "g", threshold: 2000 }), "moins de 2 000 g");
});

test("currentText : valeur actuelle", () => {
  assert.equal(currentText("neuves", 3), "3 bobines neuves");
  assert.equal(currentText("neuves", 1), "1 bobine neuve");
  assert.equal(currentText("neuves", 0), "aucune bobine neuve");
  assert.equal(currentText("g", 1400), "1 400 g");
});

test("previewAlert : matière, toutes marques", () => {
  assert.deepEqual(previewAlert({ material_id: 1, unit: "neuves", threshold: 4 }, summaries, materials),
    { target_label: "PLA (toutes marques)", current: 3, triggered: true });
  assert.deepEqual(previewAlert({ material_id: 1, unit: "g", threshold: 3400 }, summaries, materials),
    { target_label: "PLA (toutes marques)", current: 3400, triggered: false }); // au seuil : pas d'alerte
});

test("previewAlert : référence ; sans cible ou sans seuil : null", () => {
  assert.deepEqual(previewAlert({ filament_id: 12, unit: "neuves", threshold: 1 }, summaries, materials),
    { target_label: "Polymaker PETG Noir", current: 0, triggered: true });
  assert.equal(previewAlert({ unit: "g", threshold: 5 }, summaries, materials), null);
  assert.equal(previewAlert({ filament_id: 10, unit: "g", threshold: null }, summaries, materials), null);
});

test("restockText : phrase du tableau de bord, avec l'unité", async () => {
  const { restockText } = await import("../../filament_manager/app/static/js/alerts.js");
  assert.equal(restockText({ unit: "neuves", current: 0, threshold: 2 }), "il ne reste aucune bobine neuve (alerte sous 2 bobines neuves)");
  assert.equal(restockText({ unit: "neuves", current: 1, threshold: 2 }), "il reste 1 bobine neuve (alerte sous 2 bobines neuves)");
  assert.equal(restockText({ unit: "g", current: 1400, threshold: 2000 }), "il reste 1 400 g (alerte sous 2 000 g)");
});
