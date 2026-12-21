// Commandes pas encore livrées (toutes les bobines « Commandé ») ou livrées en partie.

/** État de réception d'une commande ; null si tout est arrivé (ou commande sans bobine). */
export function receiptState(orderId, spools) {
  const mine = spools.filter((s) => s.order_id === orderId);
  const waiting = mine.filter((s) => s.status === "commandee").length;
  if (!waiting) return null;
  const received = mine.length - waiting;
  return received
    ? { kind: "partial", waiting, received, total: mine.length, text: `Partielle ${received}/${mine.length}` }
    : { kind: "none", waiting, received, total: mine.length, text: "Pas livrée" };
}

/** Commandes à recevoir avec leur état, les plus récentes d'abord. */
export function toReceive(orders, spools) {
  return orders.map((order) => ({ order, state: receiptState(order.id, spools) }))
    .filter((x) => x.state)
    .sort((a, b) => b.order.order_date.localeCompare(a.order.order_date) || b.order.id - a.order.id);
}
