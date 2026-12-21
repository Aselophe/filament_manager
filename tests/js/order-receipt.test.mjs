import { test } from "node:test";
import assert from "node:assert/strict";
import { receiptState, toReceive } from "../../filament_manager/app/static/js/order-receipt.js";

const spools = [
  { order_id: 1, status: "commandee" }, { order_id: 1, status: "commandee" },
  { order_id: 2, status: "commandee" }, { order_id: 2, status: "neuve" }, { order_id: 2, status: "terminee" },
  { order_id: 3, status: "neuve" }, { order_id: null, status: "commandee" },
];

test("receiptState : pas livrée, partielle, ou rien à signaler", () => {
  assert.deepEqual(receiptState(1, spools), { kind: "none", waiting: 2, received: 0, total: 2, text: "Pas livrée" });
  assert.deepEqual(receiptState(2, spools), { kind: "partial", waiting: 1, received: 2, total: 3, text: "Partielle 2/3" });
  assert.equal(receiptState(3, spools), null);
  assert.equal(receiptState(4, spools), null); // commande sans bobine
});

test("toReceive : commandes à recevoir, les plus récentes d'abord", () => {
  const orders = [{ id: 1, order_date: "2026-11-02" }, { id: 2, order_date: "2026-12-12" }, { id: 3, order_date: "2026-12-20" }];
  assert.deepEqual(toReceive(orders, spools).map((x) => [x.order.id, x.state.kind]), [[2, "partial"], [1, "none"]]);
});
