import { test } from "node:test";
import assert from "node:assert/strict";
import { groupOrders, isConsumed } from "../../filament_manager/app/static/js/orders-grouping.js";

const order = (id, order_date, supplier, fees = 0) => ({ id, order_date, supplier, fees_total_cents: fees });
const orders = [
  order(1, "2026-12-21", "Bambu Lab", 500),
  order(2, "2026-10-03", "Bambu Lab"),
  order(3, "2026-12-02", "Amazon"),
  order(4, "2025-05-10", null),
  order(5, "2026-12-15", "Bambu Lab"),
];
const spool = (order_id, price_cents, status) => ({ order_id, price_cents, status });
const spools = [
  spool(1, 2000, "neuve"), spool(1, 2000, "terminee"),
  spool(2, 1500, "terminee"), spool(2, 1500, "sortie"),
  spool(3, 1000, "entamee"),
  spool(4, null, "sortie"),
];
const titles = (nodes) => nodes.map((n) => n.title);

test("isConsumed : toutes les bobines terminées ou sorties ; sans bobine : non", () => {
  assert.equal(isConsumed(spools.filter((s) => s.order_id === 2)), true);
  assert.equal(isConsumed(spools.filter((s) => s.order_id === 1)), false);
  assert.equal(isConsumed([]), false);
});

test("Année › Fournisseur › Mois : récent d'abord, fournisseurs par nom, « Sans fournisseur » à la fin", () => {
  const tree = groupOrders(orders, spools, { grouping: "annee-fournisseur-mois", consumed: "gris" });
  assert.deepEqual(titles(tree), ["2026", "2025"]);
  assert.deepEqual(titles(tree[0].children), ["Amazon", "Bambu Lab"]);
  assert.deepEqual(titles(tree[0].children[1].children), ["Décembre", "Octobre"]);
  assert.deepEqual(tree[0].children[1].children[0].orders.map((o) => o.id), [1, 5]);
  assert.deepEqual(titles(tree[1].children), ["Sans fournisseur"]);
  // totaux : prix des bobines + frais
  assert.equal(tree[0].children[1].children[0].orders[0].total_cents, 4500);
  assert.equal(tree[0].count, 4);
  assert.equal(tree[0].total_cents, 4500 + 3000 + 1000);
  assert.equal(tree[0].children[1].count, 3);
});

test("Année › Mois › Fournisseur", () => {
  const tree = groupOrders(orders, spools, { grouping: "annee-mois-fournisseur", consumed: "gris" });
  assert.deepEqual(titles(tree[0].children), ["Décembre", "Octobre"]);
  assert.deepEqual(titles(tree[0].children[0].children), ["Amazon", "Bambu Lab"]);
  assert.deepEqual(tree[0].children[0].children[1].orders.map((o) => o.id), [1, 5]);
});

test("commandes consommées : en gris, masquées ou normales", () => {
  const gris = groupOrders(orders, spools, { grouping: "annee-fournisseur-mois", consumed: "gris" });
  const octobre = gris[0].children[1].children[1].orders[0];
  assert.equal(octobre.id, 2);
  assert.equal(octobre.consumed, true);
  const normal = groupOrders(orders, spools, { grouping: "annee-fournisseur-mois", consumed: "normal" });
  assert.equal(normal[0].children[1].children[1].orders[0].consumed, false);
  const masquer = groupOrders(orders, spools, { grouping: "annee-fournisseur-mois", consumed: "masquer" });
  assert.deepEqual(titles(masquer[0].children[1].children), ["Décembre"]); // octobre n'a plus rien
  assert.deepEqual(titles(masquer), ["2026"]); // 2025 : seule commande consommée
  assert.equal(masquer[0].count, 3);
});
