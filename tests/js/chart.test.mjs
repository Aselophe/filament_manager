import { test } from "node:test";
import assert from "node:assert/strict";
import { labelStep, pctText, pieSlices, niceScale, SERIES, seriesValue, tickText } from "../../filament_manager/app/static/js/chart.js";

test("niceScale : maximum arrondi et graduations régulières", () => {
  assert.deepEqual(niceScale(90), { max: 100, ticks: [0, 20, 40, 60, 80, 100] });
  assert.deepEqual(niceScale(7.3), { max: 8, ticks: [0, 2, 4, 6, 8] });
  assert.deepEqual(niceScale(0.4), { max: 0.4, ticks: [0, 0.1, 0.2, 0.3, 0.4] });
  assert.deepEqual(niceScale(0), { max: 1, ticks: [0, 1] });
  assert.deepEqual(niceScale(1200), { max: 1250, ticks: [0, 250, 500, 750, 1000, 1250] });
});

test("seriesValue : CHF ou kg selon la série", () => {
  const row = { total_cents: 9000, bought_g: 2500, consumed_cost_cents: 1230, consumed_g: 1950,
    sales_cents: 1500, sold_g: 500, given_lost_cents: 200, given_lost_g: 100 };
  assert.deepEqual(SERIES.map((s) => s.key), ["buy", "use", "good", "fail", "sale", "out"]);
  assert.equal(seriesValue(row, "buy", "chf"), 90);
  assert.equal(seriesValue(row, "buy", "kg"), 2.5);
  assert.equal(seriesValue(row, "use", "kg"), 1.95);
  assert.equal(seriesValue(row, "sale", "chf"), 15);
  assert.equal(seriesValue(row, "out", "kg"), 0.1);
});

test("tickText : sans zéros inutiles", () => {
  assert.equal(tickText(100), "100");
  assert.equal(tickText(0.25), "0.25");
  assert.equal(tickText(2.5), "2.5");
});

test("labelStep : une étiquette sur n quand la place manque", () => {
  assert.equal(labelStep(12, 600), 1);
  assert.equal(labelStep(12, 300), 2);
  assert.equal(labelStep(24, 300), 4);
});

test("pieSlices : 7 références au plus, le reste dans « Autres »", () => {
  const items = Array.from({ length: 10 }, (_, i) => ({ filament_id: i + 1, label: `R${i + 1}`, consumed_g: 1000 - i * 100 }));
  const s = pieSlices(items);
  assert.equal(s.length, 8);
  assert.deepEqual(s.slice(0, 2).map((x) => [x.id, x.label, x.grams, x.slot]), [[1, "R1", 1000, 1], [2, "R2", 900, 2]]);
  assert.deepEqual([s[7].id, s[7].grams, s[7].slot, s[7].count], [null, 600, 8, 3]);
  assert.match(s[7].label, /^Autres \(3 (références|filaments)\)$/); // le module normal garde l'ancien mot jusqu'à la version officielle
  assert.equal(s[0].pct, 1000 / 5500 * 100);
});

test("pieSlices : 8 références tiennent sans « Autres » ; rien de consommé = rien", () => {
  const items = Array.from({ length: 8 }, (_, i) => ({ filament_id: i + 1, label: `R${i + 1}`, consumed_g: 100 }));
  assert.equal(pieSlices(items).filter((x) => x.id === null).length, 0);
  assert.deepEqual(pieSlices([{ filament_id: 1, label: "A", consumed_g: 0 }]), []);
});

test("pctText : pourcentage arrondi, « < 1 % » pour les petites parts", () => {
  assert.equal(pctText(18.18), "18 %");
  assert.equal(pctText(0.4), "< 1 %");
});
