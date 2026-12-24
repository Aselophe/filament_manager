import { test } from "node:test";
import assert from "node:assert/strict";
import { changeText, sortChoices } from "../../filament_manager_beta/app/static/js/print-spool.js";

const spool = (id, more) => ({ id, label: `Bobine ${id}`, status: "entamee", location: "STOCK", filament_id: 1, material_id: 1, ...more });

test("choix : même référence d'abord, puis même matière, les terminées à la fin ; ni la même ni celles hors du stock", () => {
  const old = spool(1);
  const all = [old, spool(2, { filament_id: 3, material_id: 2, location: "AMS1-1" }), spool(3, { filament_id: 2 }), spool(4), spool(5, { status: "terminee" }),
    spool(6, { status: "sortie" }), spool(7, { status: "commandee" })];
  assert.deepEqual(sortChoices(all, old).map((s) => s.id), [4, 3, 2, 5]);
  // bobine supprimée : celles en place sur l'imprimante d'abord
  assert.deepEqual(sortChoices(all, undefined).map((s) => s.id), [2, 1, 3, 4, 5]);
});

test("restant avant et après de chaque bobine, et ce qui le retient", () => {
  assert.equal(changeText({ before_g: 970, after_g: 1000, since: null }), "970 g → 1 000 g");
  assert.equal(changeText({ before_g: 900, after_g: 900, since: "notee" }), "reste à 900 g");
  assert.equal(changeText({ before_g: 0, after_g: 0, since: "finie" }), "terminée, reste à 0 g");
});
