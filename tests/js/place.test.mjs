import { test } from "node:test";
import assert from "node:assert/strict";
import { spoolPlace } from "../../filament_manager/app/static/js/format.js";

const label = (code) => ({ STOCK: "Stock", "STO-1": "Cave", "AMS1-2": "AMS 1 · 2" })[code];

test("spoolPlace : bobine sortie → type de sortie, pas l'emplacement", () => {
  assert.deepEqual(spoolPlace({ status: "sortie", exit_type: "vendue", location: "STOCK" }, label), { text: "Vendue", out: true });
  assert.deepEqual(spoolPlace({ status: "sortie", exit_type: "donnee", location: "STOCK" }, label), { text: "Donnée", out: true });
  assert.deepEqual(spoolPlace({ status: "sortie", exit_type: "jetee", location: "STOCK" }, label), { text: "Jetée", out: true });
});

test("spoolPlace : bobine terminée → « Terminée », même rangée à la cave", () => {
  assert.deepEqual(spoolPlace({ status: "terminee", location: "STO-1" }, label), { text: "Terminée", out: true });
});

test("spoolPlace : bobine en service → nom de l'emplacement", () => {
  assert.deepEqual(spoolPlace({ status: "entamee", location: "AMS1-2" }, label), { text: "AMS 1 · 2", out: false });
  assert.deepEqual(spoolPlace({ status: "neuve", location: "STO-1" }, label), { text: "Cave", out: false });
});

test("spoolPlace : date de fin ou de sortie quand elle est connue", () => {
  assert.deepEqual(spoolPlace({ status: "terminee", finished_at: "2026-12-12T10:00:00", location: "STOCK" }, label),
    { text: "Terminée le 12.12.2026", out: true });
  assert.deepEqual(spoolPlace({ status: "sortie", exit_type: "vendue", exit_at: "2026-11-03T12:00:00", location: "STOCK" }, label),
    { text: "Vendue le 03.11.2026", out: true });
});
