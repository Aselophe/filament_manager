import { test } from "node:test";
import assert from "node:assert/strict";
import { lotSummary, splitLot } from "../../filament_manager/app/static/js/lot.js";

test("splitLot : parts égales, centimes restants aux premières", () => {
  assert.deepEqual(splitLot(5000, 3), [1667, 1667, 1666]);
  assert.deepEqual(splitLot(2, 3), [1, 1, 0]);
  assert.deepEqual(splitLot(null, 2), [null, null]);
});

test("lotSummary", () => {
  assert.equal(lotSummary(6000, 4, "unit"), "4 bobines à 60.00 CHF, total 240.00 CHF");
  assert.equal(lotSummary(5000, 3, "lot"), "3 bobines : 16.67 CHF (×2), 16.66 CHF, total 50.00 CHF");
  assert.equal(lotSummary(6000, 4, "lot"), "4 bobines à 15.00 CHF, total 60.00 CHF");
  assert.equal(lotSummary(null, 4, "lot"), "4 bobines sans prix");
  assert.equal(lotSummary(6000, 1, "unit"), "");
});
