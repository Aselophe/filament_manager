import { test } from "node:test";
import assert from "node:assert/strict";
import { colorText } from "../../filament_manager_beta/app/static/js/format.js";

test("« translucide » ajouté au nom de la couleur, sauf s'il y est déjà", () => {
  assert.equal(colorText("Bleu", true), "Bleu translucide");
  assert.equal(colorText("Bleu", false), "Bleu");
  assert.equal(colorText("Translucide", true), "Translucide");
  assert.equal(colorText("Translucent Red", true), "Translucent Red");
  assert.equal(colorText("Transparent", true), "Transparent");
  assert.equal(colorText("", true), "Sans nom translucide");
});
