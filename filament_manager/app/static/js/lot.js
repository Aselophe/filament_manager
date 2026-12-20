// Saisie de plusieurs bobines identiques : répartition d'un prix de lot et texte récapitulatif. Pur, sans DOM.
import { chf } from "./format.js";

/** Prix de lot (centimes) réparti sur n bobines : parts égales, centimes restants aux premières (comme le serveur). */
export function splitLot(totalCents, n) {
  if (totalCents === null || totalCents === undefined) return Array(n).fill(null);
  const base = Math.floor(totalCents / n);
  const rest = totalCents - base * n;
  return Array.from({ length: n }, (_, i) => base + (i < rest ? 1 : 0));
}

/** « 4 bobines à 60.00 CHF, total 240.00 CHF » ; vide pour une seule bobine. mode : "unit" | "lot". */
export function lotSummary(priceCents, n, mode) {
  if (n <= 1) return "";
  if (priceCents === null || priceCents === undefined) return `${n} bobines sans prix`;
  const prices = mode === "lot" ? splitLot(priceCents, n) : Array(n).fill(priceCents);
  const total = prices.reduce((a, b) => a + b, 0);
  if (prices.every((p) => p === prices[0])) return `${n} bobines à ${chf(prices[0])}, total ${chf(total)}`;
  // deux montants au plus : la part haute (×k) puis la part basse
  const high = prices[0];
  const k = prices.filter((p) => p === high).length;
  const lows = prices.slice(k);
  const lowText = lows.length > 1 ? `${chf(lows[0])} (×${lows.length})` : chf(lows[0]);
  return `${n} bobines : ${chf(high)}${k > 1 ? ` (×${k})` : ""}, ${lowText}, total ${chf(total)}`;
}
