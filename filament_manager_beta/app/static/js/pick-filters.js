// Filtres de « Mettre une bobine » : état, marque, modèle, matière, couleur. Chaque rangée ne propose que ce qui existe parmi les
// bobines qui vont avec les choix des autres rangées. Plusieurs choix par rangée, sauf l'état ; aucun choix = toutes.
import { foldColor } from "./facets.js";

export const pickValue = {
  status: (s) => s.status,
  brand: (s) => s.brand,
  model: (s) => foldColor(s.model), // « Basic » et « basic » : le même modèle
  material: (s) => s.material,
  color: (s) => foldColor(s.color_name),
};
const KEYS = Object.keys(pickValue);

export const emptyPicks = () => Object.fromEntries(KEYS.map((k) => [k, new Set()]));

/** La bobine va avec les choix (sauf la rangée `skip`, ignorée). */
export function matchesPicks(s, sel, skip = null) {
  return KEYS.every((k) => k === skip || !sel[k].size || sel[k].has(pickValue[k](s)));
}

const found = (spools, sel) => spools.some((s) => matchesPicks(s, sel));

/** Le modèle dépend de la marque : proposé une fois la marque choisie, ou s'il n'y en a qu'une. */
const brandKnown = (spools, sel) => sel.brand.size > 0 || new Set(spools.map(pickValue.brand)).size === 1;

/** Valeurs à proposer dans la rangée `key`, choix en cours compris : on doit toujours pouvoir l'enlever. */
export function pickOptions(spools, sel, key) {
  if (key === "model" && !brandKnown(spools, sel)) return new Set();
  return new Set([...spools.filter((s) => matchesPicks(s, sel, key)).map(pickValue[key]), ...sel[key]]);
}

/** Choix après un toucher sur `value` (état : remplace l'ancien, "" = toutes) ; `sel` n'est pas modifié. Un modèle s'en va avec sa
 *  marque, et si plus aucune bobine ne convient, les autres choix qui bloquent sont enlevés. */
export function togglePick(spools, sel, key, value) {
  const out = { ...sel };
  if (key === "status") out.status = new Set(value ? [value] : []);
  else {
    out[key] = new Set(sel[key]);
    if (!out[key].delete(value)) out[key].add(value);
  }
  if (key === "brand") {
    const models = new Set(brandKnown(spools, out) ? spools.filter((s) => !out.brand.size || out.brand.has(s.brand)).map(pickValue.model) : []);
    out.model = new Set([...out.model].filter((m) => models.has(m)));
  }
  for (const k of KEYS) {
    if (k === key || found(spools, out)) continue;
    const left = new Set(spools.filter((s) => matchesPicks(s, out, k)).map(pickValue[k]));
    out[k] = new Set([...out[k]].filter((v) => left.has(v)));
  }
  return out;
}
