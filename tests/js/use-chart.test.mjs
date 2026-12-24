import { test } from "node:test";
import assert from "node:assert/strict";
import { labelled, nearest, usePoints, useScale, useXs } from "../../filament_manager_beta/app/static/js/use-chart.js";

const ev = (at, remaining_g) => ({ at, remaining_g });

test("usePoints : un point par relevé, rien d'autre", () => {
  assert.deepEqual(usePoints([], 1000), []);
  assert.deepEqual(usePoints([ev("2026-12-01T10:00:00", 1000), ev("2026-12-02T11:30:00", 675)], 1000), [
    { at: "2026-12-01T10:00:00", grams: 0, pct: 0 }, { at: "2026-12-02T11:30:00", grams: 325, pct: 32.5 }]);
});

test("usePoints : un restant corrigé à la hausse fait redescendre le consommé", () => {
  assert.deepEqual(usePoints([ev("2026-12-01T10:00:00", 500), ev("2026-12-02T10:00:00", 600)], 1000).map((p) => p.grams), [500, 400]);
});

test("useScale : % ronds, jamais plus de 100 %, et leurs grammes", () => {
  const full = useScale([{ grams: 750, pct: 100 }], 750);
  assert.equal(full.max, 100);
  assert.deepEqual(full.ticks[1], { pct: 20, grams: 150 });
  assert.equal(useScale([{ grams: 0, pct: 0 }], 1000).max, 5); // rien de consommé : une échelle quand même
});

test("useXs : distances selon l'heure, un relevé seul au milieu", () => {
  const at = (d) => ({ at: `2026-12-${d}` });
  assert.deepEqual(useXs([at("01T00:00:00"), at("01T12:00:00"), at("03T00:00:00")], 0, 200), [0, 50, 200]);
  assert.deepEqual(useXs([at("01T00:00:00")], 0, 200), [100]);
  assert.deepEqual(useXs([at("01T00:00:00"), at("01T00:00:00")], 0, 200), [100, 100]);
});

test("labelled : le dernier et le premier d'abord, puis ceux qui tiennent", () => {
  assert.deepEqual(labelled([0, 50, 200], 60), [0, 2]);
  assert.deepEqual(labelled([0, 100, 110, 200], 60), [0, 1, 3]);
  assert.deepEqual(labelled([0, 30], 60), [1]);
  assert.deepEqual(labelled([100], 60), [0]);
});

test("nearest : le point le plus proche du doigt", () => {
  const spots = [{ x: 10, y: 100 }, { x: 12, y: 20 }, { x: 90, y: 10 }];
  assert.equal(nearest(spots, 11, 25), 1);
  assert.equal(nearest(spots, 80, 100), 2);
});
