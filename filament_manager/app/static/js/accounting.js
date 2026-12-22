// Comptabilité : petites aides de calcul et de texte (périodes, évolution, barres). Pur, sans DOM.

const MONTHS_SHORT = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."];
const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** « +12 % », « −5 % », « = » ; null si la période d'avant vaut 0 (pas de comparaison possible). */
export function pctChange(now, before) {
  if (!before) return null;
  const p = Math.round(((now - before) / before) * 100);
  if (p === 0) return "=";
  return p > 0 ? `+${p} %` : `−${-p} %`;
}

/** « Janv. 2026 » pour un mois « 2026-01 », l'année telle quelle sinon. */
export function periodLabel(key, unit) {
  if (unit !== "month") return key;
  return `${MONTHS_SHORT[Number(key.slice(5, 7)) - 1]} ${key.slice(0, 4)}`;
}

/** Largeur d'une barre en % du plus grand ; 2 % au moins pour une valeur non nulle. */
export function barPct(value, max) {
  if (!value || !max) return 0;
  return Math.max(2, Math.round((value / max) * 100));
}

/** Dates « Du / Au » (incluses) d'un choix rapide : month, year, lastyear, all. */
export function presetRange(preset, today = new Date()) {
  const y = today.getFullYear();
  if (preset === "month") {
    const first = new Date(y, today.getMonth(), 1);
    const last = new Date(y, today.getMonth() + 1, 0);
    return { from: iso(first), to: iso(last) };
  }
  if (preset === "year") return { from: `${y}-01-01`, to: `${y}-12-31` };
  if (preset === "lastyear") return { from: `${y - 1}-01-01`, to: `${y - 1}-12-31` };
  return { from: "", to: "" };
}

/** Dates à afficher : un choix rapide suit la date du jour (page restée ouverte au Nouvel An) ;
 * une période saisie (« custom ») reste telle quelle. */
export function currentRange(state, today = new Date()) {
  if (state.preset === "custom") return { from: state.from, to: state.to };
  return presetRange(state.preset, today);
}

/** Ventes par mois, le plus récent d'abord, à partir des sorties de stock (api/stats/exits). `result_cents` : bénéfice
 *  des ventes au prix d'achat connu (null si aucune ne l'est) ; `unknown` : nombre de ventes non comptées dedans. */
export function salesByMonth(exits) {
  const months = new Map();
  for (const x of exits) {
    if (x.type !== "vendue") continue;
    const key = x.at.slice(0, 7);
    const m = months.get(key) ?? { key, count: 0, sales_cents: 0, result_cents: null, unknown: 0 };
    months.set(key, m);
    m.count += 1;
    m.sales_cents += x.sale_price_cents || 0;
    if (x.result_cents === null) m.unknown += 1;
    else m.result_cents = (m.result_cents || 0) + x.result_cents;
  }
  return [...months.values()].sort((a, b) => b.key.localeCompare(a.key));
}
