import test from "node:test";
import assert from "node:assert/strict";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";
import { reviewSuffix } from "../../filament_manager_beta/app/static/js/review.js";

test("anglais : le statut d'une référence est traduit avec son symbole", () => {
  const option = (rating, status) => tr(`Polymaker PLA Noir${reviewSuffix(rating, status)}`);
  assert.equal(option(8, "bloquee"), "Polymaker PLA Noir — ⛔ Blocked · ★ 8");
  assert.equal(option(null, "plus_livrable"), "Polymaker PLA Noir — ⊘ Discontinued");
  assert.equal(option(null, "incompatible"), "Polymaker PLA Noir — ⚠ Not compatible");
  assert.equal(tr("⛔ Bloquée"), "⛔ Blocked"); // pastille seule
});
