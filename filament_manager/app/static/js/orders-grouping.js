// Liste des commandes regroupée : Année › Fournisseur › Mois, ou Année › Mois › Fournisseur
// (réglage orders_grouping). Une commande dont toutes les bobines sont terminées ou sorties du stock
// est « consommée » : en gris, masquée ou normale (réglage consumed_orders).
// Peu de commandes : une simple liste, sans niveaux (voir SIMPLE_UP_TO).

const MONTHS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre",
  "Octobre", "Novembre", "Décembre"];
const NO_SUPPLIER = "Sans fournisseur";

/** Jusqu'à ce nombre de commandes (en tout, ou dans une année), pas de niveaux à déplier. */
export const SIMPLE_UP_TO = 10;

/** Toutes les bobines terminées ou sorties ; une commande sans bobine n'est pas consommée. */
export function isConsumed(orderSpools) {
  return orderSpools.length > 0 && orderSpools.every((s) => s.status === "terminee" || s.status === "sortie");
}

const levels = {
  year: { key: (o) => o.order_date.slice(0, 4), title: (k) => k, sort: (a, b) => b.key.localeCompare(a.key) },
  month: { key: (o) => o.order_date.slice(5, 7), title: (k) => MONTHS[Number(k) - 1],
    sort: (a, b) => b.key.localeCompare(a.key) },
  supplier: { key: (o) => o.supplier || NO_SUPPLIER, title: (k) => k,
    sort: (a, b) => (a.key === NO_SUPPLIER) - (b.key === NO_SUPPLIER) || a.key.localeCompare(b.key, "fr") },
};

function group(orders, [level, ...rest], simpleUpTo = 0) {
  const byKey = new Map();
  for (const o of orders) {
    const k = levels[level].key(o);
    if (!byKey.has(k)) byKey.set(k, []);
    byKey.get(k).push(o);
  }
  return [...byKey].map(([key, list]) => {
    const node = { key, title: levels[level].title(key), count: list.length,
      total_cents: list.reduce((sum, o) => sum + o.total_cents, 0) };
    if (rest.length && list.length > simpleUpTo) node.children = group(list, rest);
    else node.orders = list;
    return node;
  }).sort(levels[level].sort);
}

/**
 * Arbre [{ key, title, count, total_cents, children | orders }] ; chaque commande reçoit
 * total_cents (prix des bobines + frais) et consumed (vrai seulement en mode « gris »).
 * `simpleUpTo` : jusqu'à ce nombre de commandes en tout, un seul nœud { flat: true, orders } ; dans une année,
 * ses commandes directement sous l'année.
 * `spools` : toutes les bobines (terminées et sorties comprises).
 */
export function groupOrders(orders, spools, { grouping, consumed, simpleUpTo = 0 }) {
  const byOrder = new Map();
  for (const s of spools) {
    if (s.order_id === null || s.order_id === undefined) continue;
    if (!byOrder.has(s.order_id)) byOrder.set(s.order_id, []);
    byOrder.get(s.order_id).push(s);
  }
  const list = [];
  for (const o of orders) {
    const own = byOrder.get(o.id) || [];
    const done = isConsumed(own);
    if (done && consumed === "masquer") continue;
    list.push({ ...o, consumed: done && consumed === "gris",
      total_cents: own.reduce((sum, s) => sum + (s.price_cents || 0), 0) + o.fees_total_cents });
  }
  list.sort((a, b) => b.order_date.localeCompare(a.order_date) || b.id - a.id);
  if (list.length && list.length <= simpleUpTo) return [{ flat: true, orders: list }];
  const order = grouping === "annee-mois-fournisseur" ? ["year", "month", "supplier"] : ["year", "supplier", "month"];
  return group(list, order, simpleUpTo);
}
