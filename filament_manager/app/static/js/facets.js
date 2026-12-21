// Menus Marque / Matière / Couleur des listes Références et Bobines : chaque menu ne propose que
// les valeurs présentes parmi les références qui correspondent aux deux autres choix.
// Les choix sont des chaînes ("" = Toutes) : identifiants de marque et de matière, nom de couleur.

export const FACET_KEYS = ["brand_id", "material_id", "color"];

const valueOf = {
  brand_id: (f) => String(f.brand_id),
  material_id: (f) => String(f.material_id),
  color: (f) => f.color_name,
};

/** La référence correspond aux choix (sauf la clé `skip`, ignorée). */
export function matchesFacets(f, sel, skip = null) {
  return FACET_KEYS.every((k) => k === skip || !sel[k] || valueOf[k](f) === String(sel[k]));
}

/** Options [valeur, nom] de chaque menu, triées par nom. */
export function facetOptions(filaments, sel, { brands, materials }) {
  const names = {
    brand_id: new Map(brands.map((b) => [String(b.id), b.name])),
    material_id: new Map(materials.map((m) => [String(m.id), m.name])),
    color: null,
  };
  const out = {};
  for (const k of FACET_KEYS) {
    const values = new Set(filaments.filter((f) => matchesFacets(f, sel, k)).map(valueOf[k]));
    out[k] = [...values].map((v) => [v, names[k] ? names[k].get(v) ?? v : v])
      .sort((a, b) => a[1].localeCompare(b[1], "fr"));
  }
  return out;
}

/** Après un changement de `changed`, remet à "" les autres choix qui ne donnent plus rien. */
export function pruneFacets(filaments, sel, changed) {
  const out = { ...sel };
  for (const k of FACET_KEYS) {
    if (k === changed || !out[k]) continue;
    if (!filaments.some((f) => matchesFacets(f, out))) out[k] = "";
  }
  return out;
}
