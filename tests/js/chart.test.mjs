import { test } from "node:test";
import assert from "node:assert/strict";
import { labelStep, niceScale, SERIES, seriesValue, tickText } from "../../filament_manager/app/static/js/chart.js";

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
  assert.deepEqual(SERIES.map((s) => s.key), ["buy", "use", "sale", "out"]);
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
