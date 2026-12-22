import test from "node:test";
import assert from "node:assert/strict";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";
import { reviewSuffix } from "../../filament_manager_beta/app/static/js/review.js";

test("anglais : le statut d'une référence est traduit avec son symbole", () => {
  assert.equal(tr(reviewSuffix(8, "bloquee")), " — ⛔ Blocked · ★ 8");
  assert.equal(tr(reviewSuffix(null, "plus_livrable")), " — ⊘ Discontinued");
  assert.equal(tr(reviewSuffix(null, "incompatible")), " — ⚠ Not compatible");
});
