// Menus Marque / Matière / Couleur des listes Références et Bobines, et Matière / Couleur / Référence de l'historique : chaque menu ne propose que
// les valeurs présentes parmi les références qui correspondent aux autres choix.
// Les choix sont des chaînes ("" = Toutes) : identifiants de marque et de matière, nom de couleur.

export const FACET_KEYS = ["brand_id", "material_id", "color"];

/** Même couleur malgré les majuscules et les espaces de bord, comme sur le serveur (alertes, regroupement). */
export const foldColor = (name) => String(name ?? "").trim().toLowerCase();

const valueOf = {
  brand_id: (f) => String(f.brand_id),
  material_id: (f) => String(f.material_id),
  color: (f) => foldColor(f.color_name),
  filament_id: (f) => String(f.filament_id),
};
const ALL_KEYS = Object.keys(valueOf);

/** La référence correspond aux choix (sauf la clé `skip`, ignorée). */
export function matchesFacets(f, sel, skip = null) {
  return ALL_KEYS.every((k) => k === skip || !sel[k] || valueOf[k](f) === (k === "color" ? foldColor(sel[k]) : String(sel[k])));
}

/** Options [valeur, nom] de chaque menu de `keys`, triées par nom. */
export function facetOptions(filaments, sel, { brands, materials }, keys = FACET_KEYS) {
  const names = {
    brand_id: new Map(brands.map((b) => [String(b.id), b.name])),
    material_id: new Map(materials.map((m) => [String(m.id), m.name])),
    filament_id: new Map(filaments.map((f) => [String(f.filament_id), f.label])),
    color: null, // le nom affiché sert de valeur : celui de la première référence
  };
  const out = {};
  for (const k of keys) {
    const values = new Map();
    for (const f of filaments) {
      if (!matchesFacets(f, sel, k)) continue;
      const v = valueOf[k](f);
      if (!values.has(v)) values.set(v, names[k] ? [v, names[k].get(v) ?? v] : [f.color_name.trim(), f.color_name.trim()]);
    }
    out[k] = [...values.values()]
      .sort((a, b) => a[1].localeCompare(b[1], "fr"));
  }
  return out;
}

/** Après un changement de `changed`, remet à "" les autres choix qui ne donnent plus rien. */
export function pruneFacets(filaments, sel, changed) {
  const out = { ...sel };
  for (const k of ALL_KEYS) {
    if (k === changed || !out[k]) continue;
    if (!filaments.some((f) => matchesFacets(f, out))) out[k] = "";
  }
  return out;
}
