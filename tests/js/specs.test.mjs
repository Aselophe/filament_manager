import { test } from "node:test";
import assert from "node:assert/strict";
import { settingsParts, specItems } from "../../filament_manager/app/static/js/specs.js";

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
