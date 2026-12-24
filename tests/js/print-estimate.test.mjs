// Reste lu par l'AMS (bêta) : ce que dit la fiche de la bobine.
import test from "node:test";
import assert from "node:assert/strict";
import { estimateNote, estimateText } from "../../filament_manager_beta/app/static/js/print-estimate.js";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";

const e = { grams: 480, can_correct: true, wait: false, never_noted: false };

test("le chiffre de l'AMS est une estimation", () => {
  assert.equal(estimateText(e).replace(/\s/g, " "), "L'AMS estime environ 480 g");
  assert.notEqual(tr(estimateText(e)), estimateText(e));
});

test("dessous : quel chiffre croire, ou pourquoi attendre", () => {
  assert.equal(estimateNote(e), "Le calcul de l'application est en général plus juste.");
  assert.equal(estimateNote({ ...e, never_noted: true }), "Jamais notée : l'application la compte pleine.");
  assert.equal(estimateNote({ ...e, never_noted: true, wait: true, can_correct: false }), "Pour corriger, attendez que l'impression soit finie, et validée si l'accueil le demande.");
  for (const x of [e, { ...e, never_noted: true }, { ...e, wait: true }]) assert.notEqual(tr(estimateNote(x)), estimateNote(x));
});
