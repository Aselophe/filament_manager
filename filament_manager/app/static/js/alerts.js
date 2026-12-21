// Alertes de stock (« À racheter ») : phrases affichées et aperçu en direct dans la fenêtre d'alerte.
// Même calcul que le serveur (routers/alerts.py), à partir de api/filaments/summary.
import { grams } from "./format.js";

const neuves = (n) => (n === 1 ? "1 bobine neuve" : `${n} bobines neuves`);

/** « moins de 2 bobines neuves », « moins de 2 000 g ». */
export function alertRule(a) {
  return `moins de ${a.unit === "g" ? grams(a.threshold) : neuves(a.threshold)}`;
}

/** Valeur actuelle : « 3 bobines neuves », « aucune bobine neuve », « 1 400 g ». */
export function currentText(unit, value) {
  if (unit === "g") return grams(value);
  return value === 0 ? "aucune bobine neuve" : neuves(value);
}

/** { target_label, current, triggered } ; null tant que la cible ou le seuil manquent. */
export function previewAlert({ material_id, filament_id, unit, threshold }, summaries, materials) {
  if ((!material_id && !filament_id) || !threshold) return null;
  let mine;
  let label;
  if (material_id) {
    mine = summaries.filter((s) => s.material_id === Number(material_id));
    const m = materials.find((x) => x.id === Number(material_id));
    label = `${m ? m.name : "?"} (toutes marques)`;
  } else {
    mine = summaries.filter((s) => s.filament_id === Number(filament_id));
    label = mine[0] ? mine[0].label : "?";
  }
  const current = unit === "g" ? Math.round(mine.reduce((sum, s) => sum + s.remaining_g, 0))
    : mine.reduce((sum, s) => sum + (s.counts.neuve || 0), 0);
  return { target_label: label, current, triggered: current < threshold };
}
