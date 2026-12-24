import { test } from "node:test";
import assert from "node:assert/strict";
import { facetOptions, matchesFacets, pruneFacets } from "../../filament_manager_beta/app/static/js/facets.js";

const brands = [{ id: 1, name: "Bambu Lab" }, { id: 2, name: "Elegoo" }, { id: 3, name: "Sans bobine" }];
const materials = [{ id: 10, name: "PLA" }, { id: 11, name: "PETG" }];
const refs = [
  { id: 100, brand_id: 1, material_id: 10, color_name: "Noir" },
  { id: 101, brand_id: 1, material_id: 11, color_name: "Blanc" },
  { id: 102, brand_id: 2, material_id: 10, color_name: "Rouge" },
];
const none = { brand_id: "", material_id: "", color: "" };

test("facetOptions : seulement ce qui existe, trié par nom", () => {
  const o = facetOptions(refs, none, { brands, materials });
  assert.deepEqual(o.brand_id, [["1", "Bambu Lab"], ["2", "Elegoo"]]);
  assert.deepEqual(o.material_id, [["11", "PETG"], ["10", "PLA"]]);
  assert.deepEqual(o.color, [["Blanc", "Blanc"], ["Noir", "Noir"], ["Rouge", "Rouge"]]);
});

test("facetOptions : chaque menu suit les choix des deux autres", () => {
  const o = facetOptions(refs, { ...none, brand_id: "1" }, { brands, materials });
  assert.deepEqual(o.brand_id, [["1", "Bambu Lab"], ["2", "Elegoo"]]); // son propre choix ne le restreint pas
  assert.deepEqual(o.material_id, [["11", "PETG"], ["10", "PLA"]]);
  assert.deepEqual(o.color, [["Blanc", "Blanc"], ["Noir", "Noir"]]);
  const p = facetOptions(refs, { ...none, material_id: "10" }, { brands, materials });
  assert.deepEqual(p.brand_id, [["1", "Bambu Lab"], ["2", "Elegoo"]]);
  assert.deepEqual(p.color, [["Noir", "Noir"], ["Rouge", "Rouge"]]);
});

test("matchesFacets : combine les trois choix", () => {
  assert.deepEqual(refs.filter((f) => matchesFacets(f, { brand_id: "1", material_id: "10", color: "" })).map((f) => f.id), [100]);
  assert.equal(refs.filter((f) => matchesFacets(f, none)).length, 3);
});

test("pruneFacets : un choix devenu impossible est remis à « Toutes »", () => {
  // PETG choisi, puis marque Elegoo (pas de PETG chez Elegoo) : la matière est effacée
  assert.deepEqual(pruneFacets(refs, { brand_id: "2", material_id: "11", color: "" }, "brand_id"),
    { brand_id: "2", material_id: "", color: "" });
  // choix compatible : rien ne change
  assert.deepEqual(pruneFacets(refs, { brand_id: "1", material_id: "11", color: "Blanc" }, "color"),
    { brand_id: "1", material_id: "11", color: "Blanc" });
});

test("couleur : majuscules et espaces de bord ne font pas deux couleurs", () => {
  const mixed = [...refs, { id: 103, brand_id: 2, material_id: 11, color_name: "noir " }];
  assert.deepEqual(facetOptions(mixed, none, { brands, materials }).color,
    [["Blanc", "Blanc"], ["Noir", "Noir"], ["Rouge", "Rouge"]]);
  assert.deepEqual(mixed.filter((f) => matchesFacets(f, { ...none, color: "Noir" })).map((f) => f.id), [100, 103]);
  // lien d'une alerte « NOIR » : la couleur est gardée
  assert.equal(pruneFacets(mixed, { ...none, color: "NOIR" }, null).color, "NOIR");
});

test("référence : un menu de plus, qui suit la matière et la couleur", () => {
  const used = refs.map((r) => ({ ...r, filament_id: r.id, label: `Réf ${r.id}` }));
  const keys = ["material_id", "color", "filament_id"];
  const lists = { brands: [], materials };
  const o = facetOptions(used, { material_id: "10", color: "", filament_id: "" }, lists, keys);
  assert.deepEqual(Object.keys(o), keys);
  assert.deepEqual(o.filament_id, [["100", "Réf 100"], ["102", "Réf 102"]]);
  // la référence choisie n'est plus possible avec cette matière : oubliée
  assert.equal(pruneFacets(used, { material_id: "11", color: "", filament_id: "100" }, "material_id").filament_id, "");
});
