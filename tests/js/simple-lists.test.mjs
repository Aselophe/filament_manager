// Bêta : commandes en simple liste, « Mes bobines » sans zéros, ventes par mois.
import { test } from "node:test";
import assert from "node:assert/strict";
import { groupOrders } from "../../filament_manager_beta/app/static/js/orders-grouping.js";
import { cumulRows } from "../../filament_manager_beta/app/static/js/grouping.js";
import { salesByMonth } from "../../filament_manager_beta/app/static/js/accounting.js";

const order = (id, order_date, supplier = "A") => ({ id, order_date, supplier, fees_total_cents: 100 });
const mode = { grouping: "annee-fournisseur-mois", consumed: "gris", simpleUpTo: 10 };
const many = (n, year, from = 1) => Array.from({ length: n }, (_, i) => order(from + i, `${year}-01-${String(i + 1).padStart(2, "0")}`));

test("dix commandes en tout : une seule liste, la plus récente d'abord", () => {
  const tree = groupOrders([...many(4, 2025), ...many(6, 2026, 20)], [], mode);
  assert.equal(tree.length, 1);
  assert.equal(tree[0].flat, true);
  assert.deepEqual(tree[0].orders.map((o) => o.id), [25, 24, 23, 22, 21, 20, 4, 3, 2, 1]);
});

test("plus de dix en tout : par année ; une année de dix reste une simple liste, au-delà les niveaux reviennent", () => {
  const tree = groupOrders([...many(10, 2025), ...many(11, 2026, 20)], [], mode);
  assert.deepEqual(tree.map((n) => n.title), ["2026", "2025"]);
  assert.equal(tree[1].children, undefined);
  assert.equal(tree[1].orders.length, 10);
  assert.equal(tree[1].total_cents, 1000);
  assert.equal(tree[0].children[0].title, "A");
  assert.equal(tree[0].children[0].children[0].title, "Janvier");
});

test("les commandes masquées ne comptent pas ; aucune commande : liste vide", () => {
  const done = many(11, 2026);
  const spools = [{ order_id: 1, price_cents: 0, status: "terminee" }];
  assert.equal(groupOrders(done, spools, { ...mode, consumed: "masquer" })[0].flat, true);
  assert.deepEqual(groupOrders([], [], mode), []);
});

test("« Mes bobines » : seulement les états présents, dans l'ordre", () => {
  assert.deepEqual(cumulRows({ commandee: 0, neuve: 2, entamee: 0, terminee: 1, jetee: 1 }),
    [["Neuves", 2], ["Terminées", 1], ["Jetées", 1]]);
  assert.deepEqual(cumulRows({}), []);
});

test("ventes par mois : dons et pertes écartés, mois récent d'abord, vente sans prix d'achat signalée", () => {
  const rows = salesByMonth([
    { type: "vendue", at: "2026-11-02T10:00:00", sale_price_cents: 1500, result_cents: 300 },
    { type: "jetee", at: "2026-12-02", sale_price_cents: null, result_cents: null },
    { type: "vendue", at: "2026-12-03", sale_price_cents: 1000, result_cents: -200 },
    { type: "vendue", at: "2026-12-05", sale_price_cents: 900, result_cents: null },
    { type: "vendue", at: "2025-12-05", sale_price_cents: null, result_cents: null },
  ]);
  assert.deepEqual(rows, [
    { key: "2026-12", count: 2, sales_cents: 1900, result_cents: -200, unknown: 1 },
    { key: "2026-11", count: 1, sales_cents: 1500, result_cents: 300, unknown: 0 },
    { key: "2025-12", count: 1, sales_cents: 0, result_cents: null, unknown: 1 },
  ]);
});
