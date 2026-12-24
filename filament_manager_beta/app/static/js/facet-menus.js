// Menus déroulants Marque / Matière / Couleur des listes Références et Bobines ; Référence dans l'historique des impressions.
import { facetOptions, FACET_KEYS, foldColor, pruneFacets } from "./facets.js";
import { field, h } from "./ui.js";

/** Menus `keys` qui s'adaptent entre eux (facets.js) ; onChange() après chaque choix. `state` est l'objet des choix, modifié
 *  sur place ; `extra` : autres champs, dans la même grille. */
export function facetMenus(filaments, state, lists, onChange, keys = FACET_KEYS, extra = []) {
  const menus = {};
  const LABELS = { brand_id: "Marque", material_id: "Matière", color: "Couleur", filament_id: "Référence" };
  function fill() {
    const opts = facetOptions(filaments, state, lists, keys);
    for (const k of keys) {
      menus[k].replaceChildren(...[["", "Toutes"], ...opts[k]].map(([v, t]) => h("option", { value: v }, t)));
      // couleur : l'option peut être écrite autrement que le choix (lien d'une alerte, « noir » / « Noir »)
      menus[k].value = k === "color" ? opts[k].find(([v]) => foldColor(v) === foldColor(state[k]))?.[0] ?? "" : state[k];
    }
  }
  for (const k of keys) {
    menus[k] = h("select", { onchange: () => {
      Object.assign(state, pruneFacets(filaments, { ...state, [k]: menus[k].value }, k));
      fill();
      onChange();
    } });
  }
  // des choix gardés de la session qui ne donnent plus rien (référence supprimée) sont oubliés
  Object.assign(state, pruneFacets(filaments, state, null));
  fill();
  const el = h("div", { class: "facet-grid" }, ...keys.map((k) => field(LABELS[k], menus[k])), ...extra);
  el.refill = fill; // après un changement de `state` fait ailleurs
  return el;
}

/** Bouton « Effacer les filtres », caché tant que rien n'est choisi : { el, update(choix) }. `clear` remet tout à vide, puis
 *  `focus` (premier champ de la page) reprend la main, le bouton disparaissant. */
export function clearFilters(clear, focus) {
  const el = h("button", { type: "button", class: "btn small", hidden: true, onclick: () => { clear(); focus()?.focus(); } }, "Effacer les filtres");
  return { el, update(chosen) { el.hidden = !Object.values(chosen).some((v) => String(v ?? "").trim()); } };
}
