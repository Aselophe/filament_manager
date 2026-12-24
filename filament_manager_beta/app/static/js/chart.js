// Graphique de la comptabilité : séries, échelle et étiquettes (calculs purs, testés sans navigateur).

/** Séries dans leur ordre fixe ; `slot` : leur couleur (classes CSS s1…s4, sgood, sfail), qui suit la série, jamais son rang. */
export const SERIES = [
  { key: "buy", slot: 1, label: "Achats", chf: "total_cents", kg: "bought_g" },
  { key: "use", slot: 2, label: "Consommation", chf: "consumed_cost_cents", kg: "consumed_g" },
  { key: "good", slot: "good", label: "Réussies", chf: "success_cost_cents", kg: "success_g" },
  { key: "fail", slot: "fail", label: "Ratées", chf: "failed_cost_cents", kg: "failed_g" },
  { key: "sale", slot: 3, label: "Ventes", chf: "sales_cents", kg: "sold_g" },
  { key: "out", slot: 4, label: "Dons et pertes", chf: "given_lost_cents", kg: "given_lost_g" },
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

const PIE_MAX = 7; // au-delà : « Autres » (8 couleurs au plus, jamais générées)

/** Parts du fromage : les références les plus consommées, le reste regroupé dans « Autres ». */
export function pieSlices(items, max = PIE_MAX) {
  const kept = items.filter((x) => x.consumed_g > 0).sort((a, b) => b.consumed_g - a.consumed_g);
  const total = kept.reduce((n, x) => n + x.consumed_g, 0);
  if (!total) return [];
  const head = kept.length <= max + 1 ? kept : kept.slice(0, max);
  const rest = kept.slice(head.length);
  const slices = head.map((x, i) => ({ id: x.filament_id, label: x.label, grams: x.consumed_g, slot: i + 1 }));
  if (rest.length) {
    slices.push({ id: null, label: `Autres (${rest.length} références)`, count: rest.length,
      grams: rest.reduce((n, x) => n + x.consumed_g, 0), slot: slices.length + 1 });
  }
  return slices.map((x) => ({ ...x, pct: (x.grams / total) * 100 }));
}

/** Part en pourcentage : « 18 % », « < 1 % ». */
export function pctText(pct) {
  return pct < 1 ? "< 1 %" : `${Math.round(pct)} %`;
}
