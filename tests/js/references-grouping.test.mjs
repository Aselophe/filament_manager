import { test } from "node:test";
import assert from "node:assert/strict";
import { groupReferences } from "../../filament_manager_beta/app/static/js/grouping.js";

const brands = [{ id: 1, name: "Bambu Lab" }, { id: 2, name: "PolyLite" }];
const materials = [{ id: 1, name: "PLA" }, { id: 2, name: "ASA" }, { id: 3, name: "PC" }];
const f = (id, brand_id, material_id, model, color_name) => ({ id, brand_id, material_id, model, color_name });

test("marque > matière > modèle > couleur, triés par nom", () => {
  const g = groupReferences([f(1, 2, 3, "", "Transparent"), f(2, 1, 1, "PLA Matte", "Rouge"),
    f(3, 1, 1, "PLA Basic", "Vert"), f(4, 1, 1, "pla basic ", "Bleu"), f(5, 1, 2, "ASA Aero", "Blanc")], { brands, materials });
  assert.deepEqual(g.map((b) => [b.brand, b.count]), [["Bambu Lab", 4], ["PolyLite", 1]]);
  assert.deepEqual(g[0].materials.map((m) => [m.material, m.count]), [["ASA", 1], ["PLA", 3]]);
  const pla = g[0].materials[1];
  assert.deepEqual(pla.models.map((m) => m.model), ["PLA Basic", "PLA Matte"]);
  assert.deepEqual(pla.models[0].references.map((r) => r.id), [4, 3]); // Bleu, Vert
});

test("sans modèle : couleurs directement sous la matière, à part des modèles", () => {
  const g = groupReferences([f(1, 1, 2, "ASA Aero", "Blanc"), f(2, 1, 2, "", "Noir"), f(3, 1, 2, " ", "Bleu")],
    { brands, materials });
  const [asa] = g[0].materials;
  assert.deepEqual(asa.references.map((r) => r.id), [3, 2]);
  assert.deepEqual(asa.models.map((m) => m.model), ["ASA Aero"]);
  assert.equal(asa.count, 3);
});
