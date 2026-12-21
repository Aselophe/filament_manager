import { test } from "node:test";
import assert from "node:assert/strict";
import { stateLabel, stateSummary } from "../../filament_manager/app/static/js/spool-state.js";

test("stateLabel : texte et classe de l'étiquette d'état", () => {
  assert.deepEqual(stateLabel({ status: "neuve" }), { text: "Neuve", cls: "neuve" });
  assert.deepEqual(stateLabel({ status: "entamee", percent: 45 }), { text: "Entamée · 45 %", cls: "entamee" });
  assert.deepEqual(stateLabel({ status: "terminee" }), { text: "Terminée", cls: "terminee" });
  assert.deepEqual(stateLabel({ status: "sortie", exit_type: "vendue" }), { text: "Vendue", cls: "sortie" });
  assert.deepEqual(stateLabel({ status: "sortie", exit_type: "jetee" }), { text: "Jetée", cls: "sortie" });
});

test("stateSummary : compte par état, dans l'ordre de vie d'une bobine, sans les états absents", () => {
  const s = (status, exit_type = null) => ({ status, exit_type });
  assert.equal(stateSummary([s("neuve"), s("neuve"), s("entamee"), s("sortie", "vendue"), s("terminee")]),
    "2 neuves · 1 entamée · 1 terminée · 1 vendue");
  assert.equal(stateSummary([s("sortie", "donnee"), s("sortie", "donnee")]), "2 données");
  assert.equal(stateSummary([]), "");
});

test("Commandée : étiquette et résumé, en premier", () => {
  assert.deepEqual(stateLabel({ status: "commandee" }), { text: "Commandée", cls: "commandee" });
  const s = (status) => ({ status, exit_type: null });
  assert.equal(stateSummary([s("neuve"), s("commandee"), s("commandee")]), "2 commandées · 1 neuve");
});

test("stateLabel : date de fin ou de sortie", () => {
  assert.deepEqual(stateLabel({ status: "terminee", finished_at: "2026-12-12T10:00:00" }),
    { text: "Terminée le 12.12.2026", cls: "terminee" });
  assert.deepEqual(stateLabel({ status: "sortie", exit_type: "donnee", exit_at: "2026-10-01T09:00:00" }),
    { text: "Donnée le 01.10.2026", cls: "sortie" });
});
