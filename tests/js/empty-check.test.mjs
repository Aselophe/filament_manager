// Bobine à 0 g selon l'appli (bêta) : à vérifier, pas terminée.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";
import * as lines from "../../filament_manager_beta/app/static/js/print-lines.js";
import * as state from "../../filament_manager_beta/app/static/js/spool-state.js";

test("à vérifier : 0 g sans être terminée ni sortie", () => {
  const { stateLabel, toCheck } = state;
  const unsure = { status: "entamee", remaining_g: 0, percent: 0 };
  assert.deepEqual(stateLabel(unsure), { text: "À vérifier · 0 g", cls: "entamee" });
  assert.equal(toCheck(unsure), true);
  assert.equal(toCheck({ status: "entamee", remaining_g: 3, percent: 0 }), false);
  assert.equal(toCheck({ status: "terminee", remaining_g: 0 }), false);
  assert.equal(toCheck({ status: "sortie", remaining_g: 0 }), false);
});

test("impression à valider : ce qui arrivera à la bobine, en français et en anglais", () => {
  const { lineWarning } = lines;
  assert.equal(lineWarning(40, 500, false), null);
  assert.equal(lineWarning(0, 0, false), null);
  assert.equal(lineWarning(40, undefined, false), null); // bobine pas encore choisie
  const texts = [
    [lineWarning(40, 30, false), "Il n'en reste que 30 g selon l'appli : elle sera à vérifier."],
    [lineWarning(40, 0, false), "Déjà à 0 g selon l'appli : notez d'abord son vrai restant."],
    [lineWarning(40, 30, true), "L'AMS a vu cette bobine se vider : elle passera à « Terminée »."],
    [lineWarning(40, 0, true), "L'AMS a vu cette bobine se vider : elle passera à « Terminée »."],
    [lineWarning(40, 500, true), "L'AMS a vu cette bobine se vider, mais il en resterait 460 g selon l'appli. Si elle est finie, marquez-la « Terminée »."],
  ];
  for (const [got, expected] of texts) {
    assert.equal(got, expected);
    assert.notEqual(tr(got), got);
  }
});
