import { test } from "node:test";
import assert from "node:assert/strict";
import { countKgText, splitCountText } from "../../filament_manager/app/static/js/stock-text.js";

test("countKgText : nombre de bobines et poids", () => {
  assert.equal(countKgText(2, 2000), "2 bobines · 2.00 kg");
  assert.equal(countKgText(1, 250), "1 bobine · 0.25 kg");
  assert.equal(countKgText(0, 0), "aucune bobine");
});

test("splitCountText : neuves, entamées (zéros omis) et poids", () => {
  assert.equal(splitCountText({ new_count: 2, started_count: 1, grams: 2400 }), "2 neuves · 1 entamée · 2.40 kg");
  assert.equal(splitCountText({ new_count: 0, started_count: 3, grams: 650 }), "3 entamées · 0.65 kg");
  assert.equal(splitCountText({ new_count: 1, started_count: 0, grams: 1000 }), "1 neuve · 1.00 kg");
});
