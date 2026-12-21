import { test } from "node:test";
import assert from "node:assert/strict";
import { barPct, currentRange, pctChange, periodLabel, presetRange } from "../../filament_manager/app/static/js/accounting.js";

test("pctChange : évolution arrondie, signe, rien si la période d'avant est à zéro", () => {
  assert.equal(pctChange(112, 100), "+12 %");
  assert.equal(pctChange(95, 100), "−5 %");
  assert.equal(pctChange(100, 100), "=");
  assert.equal(pctChange(50, 0), null);
});

test("periodLabel : mois ou année", () => {
  assert.equal(periodLabel("2026-01", "month"), "Janv. 2026");
  assert.equal(periodLabel("2026-08", "month"), "Août 2026");
  assert.equal(periodLabel("2025", "year"), "2025");
});

test("barPct : proportion du plus grand, au moins un trait visible si non nul", () => {
  assert.equal(barPct(50, 200), 25);
  assert.equal(barPct(0, 200), 0);
  assert.equal(barPct(1, 100000), 2);
  assert.equal(barPct(5, 0), 0);
});

test("presetRange : ce mois, cette année, année dernière, tout", () => {
  const today = new Date(2026, 11, 21);
  assert.deepEqual(presetRange("month", today), { from: "2026-12-01", to: "2026-12-31" });
  assert.deepEqual(presetRange("year", today), { from: "2026-01-01", to: "2026-12-31" });
  assert.deepEqual(presetRange("lastyear", today), { from: "2025-01-01", to: "2025-12-31" });
  assert.deepEqual(presetRange("all", today), { from: "", to: "" });
  assert.deepEqual(presetRange("month", new Date(2026, 1, 10)), { from: "2026-02-01", to: "2026-02-28" });
});

test("currentRange : les choix prédéfinis suivent la date du jour, la période libre reste", () => {
  const ny = new Date(2027, 0, 1);
  assert.deepEqual(currentRange({ preset: "year", from: "2026-01-01", to: "2026-12-31" }, ny),
    { from: "2027-01-01", to: "2027-12-31" });
  assert.deepEqual(currentRange({ preset: "month", from: "2026-12-01", to: "2026-12-31" }, ny),
    { from: "2027-01-01", to: "2027-01-31" });
  assert.deepEqual(currentRange({ preset: "custom", from: "2026-03-01", to: "" }, ny),
    { from: "2026-03-01", to: "" });
});
