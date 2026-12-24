// Nouvelle bobine d'un « nouveau filament » : la référence qui existe déjà est reprise, pas créée une seconde fois.
import { fold } from "./text-search.js";

const same = (a, b) => fold(a).trim() === fold(b).trim();

/** Référence de `filaments` identique aux valeurs saisies `v` (corps de POST api/filaments), ou null. */
export function knownFilament(filaments, v) {
  return filaments.find((f) => f.brand_id === v.brand_id && f.material_id === v.material_id && f.diameter_mm === v.diameter_mm
    && Boolean(f.translucent) === Boolean(v.translucent) && same(f.model, v.model) && same(f.color_name, v.color_name)) ?? null;
}
