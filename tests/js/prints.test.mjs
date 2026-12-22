// Fin d'impression (bêta) : poids exact retiré, lignes à valider, textes anglais.
import test from "node:test";
import assert from "node:assert/strict";
import { remainingAfter } from "../../filament_manager_beta/app/static/js/minus.js";
import { linesToApply, unassigned } from "../../filament_manager_beta/app/static/js/print-card.js";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";

test("poids exact : virgule acceptée, jamais plus que le restant", () => {
  assert.deepEqual(remainingAfter("36,6", 200), { removed: 37, left: 163 });
  assert.deepEqual(remainingAfter("200", 200), { removed: 200, left: 0 });
  assert.throws(() => remainingAfter("201", 200), /Il ne reste que 200/);
  for (const bad of ["", "0", "-5", "abc", "0,2"]) assert.throws(() => remainingAfter(bad, 200), /Indiquez un poids/);
});

test("impression terminée : un poids sans bobine est refusé, une ligne à 0 est laissée de côté", () => {
  const line = (place, spool_id, grams) => ({ place, spool_id, grams });
  assert.deepEqual(linesToApply([line("A", 1, 42), line("B", null, 0), line("C", 2, null)]), [{ spool_id: 1, grams: 42 }]);
  assert.throws(() => linesToApply([line("A", 1, 42), line("B", undefined, 8)]), /bobine de B/);
  assert.throws(() => linesToApply([line("A", 1, 0)]), /au moins un poids/);
  assert.throws(() => linesToApply([line("A", 1, 42), line("B", 2, -5)]), /nombre invalide/);
});

test("poids non attribué : signalé au-delà des arrondis", () => {
  const p = (total_g, ...g) => ({ total_g, lines: g.map((grams) => ({ grams })) });
  assert.equal(unassigned(p(60, 40)), 20);
  assert.equal(unassigned(p(51, 42, 8)), 0);
  assert.equal(unassigned(p(50, null, null)), 0); // à répartir : déjà dit
  assert.equal(unassigned(p(null, null)), 0);
});

test("anglais : messages avec un poids ou une place", () => {
  assert.equal(tr("Il ne reste que 200 g"), "Only 200 g left");
  assert.equal(tr("Retirer 58 g"), "Remove 58 g");
  assert.equal(tr("50 g à répartir : tapez les grammes de chaque bobine."), "50 g to split: enter the grams for each spool.");
  assert.equal(tr("Choisissez la bobine de AMS 1 · 3, ou mettez 0 g"), "Choose the spool in AMS 1 · 3, or enter 0 g");
});
