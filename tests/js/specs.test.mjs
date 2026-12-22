import { test } from "node:test";
import assert from "node:assert/strict";
import { settingItems } from "../../filament_manager_beta/app/static/js/specs.js";
import { reserveText, settingsParts, slotLines, specItems } from "../../filament_manager/app/static/js/specs.js";

test("specItems : plages, unités et source (couleur si une des deux valeurs l'est)", () => {
  const eff = { nozzle_min_c: 230, nozzle_max_c: 260, bed_min_c: 70, bed_max_c: null, chamber_min_c: null,
    chamber_max_c: 40, dry_temp_c: 65, dry_hours: 8, density_g_cm3: 1.27, plate: "PEI texturé",
    datasheet_url: "https://x.ch/f.pdf" };
  const src = { nozzle_min_c: "gamme", nozzle_max_c: "couleur", bed_min_c: "gamme", chamber_max_c: "gamme",
    dry_temp_c: "gamme", dry_hours: "gamme", density_g_cm3: "gamme", plate: "couleur", datasheet_url: "gamme" };
  const items = specItems(eff, src);
  const by = Object.fromEntries(items.map((x) => [x.label, x]));
  assert.deepEqual([by["Buse"].text, by["Buse"].source], ["230–260 °C", "couleur"]);
  assert.equal(by["Plateau"].text, "70 °C min");
  assert.equal(by["Caisson"].text, "40 °C max");
  assert.equal(by["Séchage"].text, "65 °C · 8 h");
  assert.equal(by["Densité"].text, "1.27 g/cm³");
  assert.equal(by["Plateau conseillé"].text, "PEI texturé");
  assert.equal(by["Fiche technique"].url, "https://x.ch/f.pdf");
  assert.equal(by["Ventilateur"], undefined); // rien de renseigné : pas de ligne
});

test("settingsParts : chaque valeur avec sa source", () => {
  const s = { nozzle_temp_c: 255, bed_temp_c: null, chamber_temp_c: 35, speed_mm_s: null, k_factor: 0.024,
    flow_ratio: 0.98, max_volumetric_mm3_s: 18,
    sources: { nozzle_temp_c: "couleur", chamber_temp_c: "gamme", k_factor: "gamme", flow_ratio: "gamme", max_volumetric_mm3_s: "gamme" } };
  assert.deepEqual(settingsParts(s), [
    { text: "Buse 255 °C", source: "couleur" }, { text: "Caisson 35 °C", source: "gamme" },
    { text: "K 0.024", source: "gamme" }, { text: "Débit 0.98", source: "gamme" },
    { text: "Max 18 mm³/s", source: "gamme" }]);
});

test("slotLines : températures du réglage, sinon plage de la fiche ; puis K, débit, vitesse", () => {
  const settings = { nozzle_temp_c: 250, bed_temp_c: null, chamber_temp_c: null, speed_mm_s: 200, k_factor: 0.024,
    flow_ratio: null, max_volumetric_mm3_s: 18 };
  const spec = { nozzle_min_c: 230, nozzle_max_c: 260, bed_min_c: 70, bed_max_c: 80, chamber_min_c: null, chamber_max_c: 40 };
  assert.deepEqual(slotLines(settings, spec), {
    temps: ["Buse 250 °C", "Plateau 70–80 °C", "Caisson 40 °C max"],
    tuning: ["K 0.024", "Max 18 mm³/s", "200 mm/s"],
  });
  assert.deepEqual(slotLines(null, { bed_min_c: 60, bed_max_c: 60 }), { temps: ["Plateau 60 °C"], tuning: [] });
  assert.deepEqual(slotLines(null, null), { temps: [], tuning: [] });
});

test("reserveText : neuves en réserve et en commande", () => {
  assert.equal(reserveText({ new: 2, ordered: 1 }), "Réserve : 2 neuves · 1 en commande");
  assert.equal(reserveText({ new: 1, ordered: 0 }), "Réserve : 1 neuve");
  assert.equal(reserveText({ new: 0, ordered: 2 }), "Pas de neuve en réserve · 2 en commande");
  assert.equal(reserveText({ new: 0, ordered: 0 }), "Pas de neuve en réserve");
});

test("settingItems : une ligne par valeur renseignée, zéro compris, avec son unité", () => {
  assert.deepEqual(settingItems({ nozzle_temp_c: 245, bed_temp_c: null, chamber_temp_c: 0, k_factor: 0.021, note: "" }), [
    { label: "Température buse", text: "245 °C" }, { label: "Température caisson", text: "0 °C" },
    { label: "Facteur K", text: "0.021" }]);
  assert.deepEqual(settingItems(null), []); // aucun réglage pour la buse montée
});
