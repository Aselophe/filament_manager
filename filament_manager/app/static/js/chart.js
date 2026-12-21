// Graphique de la comptabilité : séries, échelle et étiquettes (calculs purs, testés sans navigateur).

/** Séries dans leur ordre fixe : la couleur suit la série, jamais son rang (classes CSS s1…s4). */
export const SERIES = [
  { key: "buy", label: "Achats", chf: "total_cents", kg: "bought_g" },
  { key: "use", label: "Consommation", chf: "consumed_cost_cents", kg: "consumed_g" },
  { key: "sale", label: "Ventes", chf: "sales_cents", kg: "sold_g" },
  { key: "out", label: "Dons et pertes", chf: "given_lost_cents", kg: "given_lost_g" },
];

/** Valeur d'une série pour une période, en CHF ou en kg. */
export function seriesValue(row, key, unit) {
  const s = SERIES.find((x) => x.key === key);
  return (row[unit === "kg" ? s.kg : s.chf] || 0) / (unit === "kg" ? 1000 : 100);
}

/** Échelle verticale : pas « rond » (1, 2, 2.5, 5 × 10^n), au plus 5 intervalles. */
export function niceScale(maxValue) {
  if (!(maxValue > 0)) return { max: 1, ticks: [0, 1] };
  const base = 10 ** Math.floor(Math.log10(maxValue / 5));
  let step = base;
  for (const m of [1, 2, 2.5, 5, 10, 20, 25, 50]) {
    step = base * m;
    if (Math.ceil(maxValue / step - 1e-9) <= 5) break;
  }
  const n = Math.ceil(maxValue / step - 1e-9);
  const ticks = Array.from({ length: n + 1 }, (_, i) => Number((i * step).toFixed(10)));
  return { max: ticks[n], ticks };
}

/** Graduation sans zéros inutiles : 100, 2.5, 0.25. */
export function tickText(v) {
  return String(Number(v.toFixed(2)));
}

/** Une étiquette de période sur `n` quand la place manque (environ 44 px par étiquette). */
export function labelStep(count, width) {
  return Math.max(1, Math.ceil(44 / (width / count)));
}
