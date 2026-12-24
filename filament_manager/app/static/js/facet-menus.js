// Filtres Marque / Matière / Couleur des pages Bobines et Filaments, en petits boutons, et « Effacer les filtres ».
import { facetOptions, foldColor, matchesFacets, pruneFacets } from "./facets.js";
import { filterPills } from "./filter-pills.js";
import { h, swatch } from "./ui.js";

/** Filtres qui s'adaptent entre eux (facets.js), suivis de ceux de `more` ; onChange() après chaque choix. `state` est l'objet
 *  des choix, modifié sur place. */
export function facetPills(filaments, state, lists, onChange, more = []) {
  // des choix gardés de la session qui ne donnent plus rien (filament supprimé) sont oubliés
  Object.assign(state, pruneFacets(filaments, state, null));
  const options = (key, dot = () => null) => () => facetOptions(filaments, state, lists)[key]
    .map(([value, text]) => ({ value, text, dot: dot(value) }));
  const colorDot = (value) => { // la teinte d'un filament qui convient aux autres choix
    const f = filaments.find((x) => foldColor(x.color_name) === foldColor(value) && matchesFacets(x, state, "color"));
    return swatch(f.color_hex, "", f.translucent);
  };
  return filterPills([
    { key: "brand_id", label: "Marque", options: options("brand_id") },
    { key: "material_id", label: "Matière", options: options("material_id") },
    { key: "color", label: "Couleur", round: true, options: options("color", colorDot) }, ...more], state, (key) => {
    Object.assign(state, pruneFacets(filaments, state, key));
    onChange();
  });
}

/** Bouton « Effacer les filtres », caché tant que rien n'est choisi : { el, update(choix) }. `clear` remet tout à vide, puis
 *  `focus` (premier champ de la page) reprend la main, le bouton disparaissant. */
export function clearFilters(clear, focus) {
  const el = h("button", { type: "button", class: "btn small", hidden: true, onclick: () => { clear(); focus()?.focus(); } }, "Effacer les filtres");
  return { el, update(chosen) { el.hidden = !Object.values(chosen).some((v) => String(v ?? "").trim()); } };
}
