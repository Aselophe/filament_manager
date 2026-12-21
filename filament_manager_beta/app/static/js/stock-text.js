// Textes de la valeur du stock (accueil) : nombre de bobines et poids restant. Pur, sans DOM.
import { kg } from "./format.js";

const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;

/** « 2 bobines · 2.00 kg » ; « aucune bobine » sans bobine. */
export function countKgText(count, grams) {
  return count ? `${plural(count, "bobine", "bobines")} · ${kg(grams)}` : "aucune bobine";
}

/** « 2 neuves · 1 entamée · 2.40 kg » (zéros omis) pour une ligne par marque, matière ou couleur. */
export function splitCountText(r) {
  const parts = [];
  if (r.new_count) parts.push(plural(r.new_count, "neuve", "neuves"));
  if (r.started_count) parts.push(plural(r.started_count, "entamée", "entamées"));
  return [...parts, kg(r.grams)].join(" · ");
}
