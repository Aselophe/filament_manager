// Menus déroulants Marque / Matière / Couleur des listes Références et Bobines.
import { facetOptions, FACET_KEYS, foldColor, pruneFacets } from "./facets.js";
import { field, h } from "./ui.js";

/** Menus Marque / Matière / Couleur qui s'adaptent entre eux (facets.js) ; onChange() après chaque choix.
 *  `state` est l'objet des choix, modifié sur place. */
export function facetMenus(filaments, state, lists, onChange) {
  const menus = {};
  const LABELS = { brand_id: "Marque", material_id: "Matière", color: "Couleur" };
  function fill() {
    const opts = facetOptions(filaments, state, lists);
    for (const k of FACET_KEYS) {
      menus[k].replaceChildren(...[["", "Toutes"], ...opts[k]].map(([v, t]) => h("option", { value: v }, t)));
      // couleur : l'option peut être écrite autrement que le choix (lien d'une alerte, « noir » / « Noir »)
      menus[k].value = k === "color" ? opts[k].find(([v]) => foldColor(v) === foldColor(state[k]))?.[0] ?? "" : state[k];
    }
  }
  for (const k of FACET_KEYS) {
    menus[k] = h("select", { onchange: () => {
      Object.assign(state, pruneFacets(filaments, { ...state, [k]: menus[k].value }, k));
      fill();
      onChange();
    } });
  }
  // des choix gardés de la session qui ne donnent plus rien (référence supprimée) sont oubliés
  Object.assign(state, pruneFacets(filaments, state, null));
  fill();
  return h("div", { class: "facet-grid" }, ...FACET_KEYS.map((k) => field(LABELS[k], menus[k])));
}
