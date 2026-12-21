import { test } from "node:test";
import assert from "node:assert/strict";
import { cumulText, groupSpools, refCostText } from "../../filament_manager/app/static/js/grouping.js";

const spool = (id, filament_id, brand, material, color_name, color_hex, translucent, model,
  price_cents = null, real_cost_cents = 0) =>
  ({ id, filament_id, brand, material, color_name, color_hex, translucent, model, price_cents, real_cost_cents });
const zero = { commandee: 0, neuve: 0, entamee: 0, terminee: 0, vendue: 0, donnee: 0, jetee: 0 };
const summary = (filament_id, model, counts, remaining_g) =>
  ({ filament_id, model, label: `ref ${filament_id}`, counts: { ...zero, ...counts }, remaining_g });

const spools = [
  spool(1, 10, "Polymaker", "PETG", "Noir", "#000000", false, "PolyLite"),
  spool(2, 11, "Bambu Lab", "PLA", "Rouge", "#D32F2F", false, "PLA Basic"),
  spool(3, 12, "Bambu Lab", "PLA", "rouge ", "#C62828", false, "PLA Matte"),
  spool(4, 13, "Bambu Lab", "PLA", "Rouge", "#E53935", true, "PLA Translucent"),
];
const summaries = [
  summary(10, "PolyLite", { neuve: 1 }, 1000),
  summary(11, "PLA Basic", { neuve: 1, terminee: 3 }, 1000),
  summary(12, "PLA Matte", { entamee: 1, vendue: 1 }, 400),
  summary(13, "PLA Translucent", { neuve: 1 }, 1000),
];

test("groupe marque > matière > couleur, trié par nom", () => {
  const g = groupSpools(spools, summaries);
  assert.deepEqual(g.map((b) => b.brand), ["Bambu Lab", "Polymaker"]);
  assert.equal(g[0].count, 3);
  assert.equal(g[0].materials.length, 1);
  const pla = g[0].materials[0];
  assert.equal(pla.material, "PLA");
  assert.equal(pla.count, 3);
  assert.equal(pla.colors.length, 2);
  const [opaque, transl] = pla.colors;
  assert.equal(opaque.name.trim().toLowerCase(), "rouge");
  assert.equal(opaque.translucent, false);
  assert.equal(opaque.count, 2);
  assert.equal(opaque.references.length, 2);
  assert.equal(transl.translucent, true);
  assert.equal(transl.count, 1);
});

test("cumul et restant repris des résumés, bobines rattachées à leur référence", () => {
  const g = groupSpools(spools, summaries);
  const refs = g[0].materials[0].colors[0].references;
  const matte = refs.find((r) => r.filament_id === 12);
  assert.deepEqual(matte.counts, { ...zero, entamee: 1, vendue: 1 });
  assert.equal(matte.remaining_g, 400);
  assert.equal(matte.model, "PLA Matte");
  assert.deepEqual(matte.spools.map((s) => s.id), [3]);
});

test("référence absente des résumés : cumul à zéro sans erreur", () => {
  const g = groupSpools([spool(9, 99, "X", "PLA", "", "#888888", false, "M")], []);
  const ref = g[0].materials[0].colors[0].references[0];
  assert.deepEqual(ref.counts, zero);
  assert.equal(ref.remaining_g, 0);
});

test("texte du cumul : zéros omis, accords", () => {
  assert.equal(cumulText({ neuve: 2, entamee: 1, terminee: 3, vendue: 1, donnee: 1, jetee: 1 }),
    "2 neuves · 1 entamée · 3 terminées · 1 vendue · 1 donnée · 1 jetée");
  assert.equal(cumulText({ ...zero, neuve: 1, donnee: 2 }), "1 neuve · 2 données");
  assert.equal(cumulText(zero), "Aucune bobine");
});

test("coût réel total des bobines affichées par référence, bobines sans prix comptées", () => {
  const rows = [
    spool(1, 20, "Bambu Lab", "PLA", "Noir", "#000000", false, "PLA Basic", 864, 900),
    spool(2, 20, "Bambu Lab", "PLA", "Noir", "#000000", false, "PLA Basic", 862, 898),
    spool(3, 20, "Bambu Lab", "PLA", "Noir", "#000000", false, "PLA Basic", null, 36),
  ];
  const ref = groupSpools(rows, []).at(0).materials[0].colors[0].references[0];
  assert.equal(ref.cost_cents, 900 + 898 + 36);
  assert.equal(ref.unpriced, 1);
});

test("texte du total de la référence", () => {
  assert.equal(refCostText({ spools: [{}, {}], cost_cents: 1798, unpriced: 0 }), "2 bobines · 17.98 CHF");
  assert.equal(refCostText({ spools: [{}], cost_cents: 864, unpriced: 0 }), "1 bobine · 8.64 CHF");
  assert.equal(refCostText({ spools: [{}, {}, {}], cost_cents: 1834, unpriced: 1 }),
    "3 bobines · 18.34 CHF, dont 1 sans prix");
});

test("cumulText : bobines commandées en premier", () => {
  assert.equal(cumulText({ commandee: 2, neuve: 1 }), "2 commandées · 1 neuve");
});
