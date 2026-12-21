// État d'une bobine en un coup d'œil : étiquette (Neuve, Entamée · 45 %, Terminée, Vendue, Donnée, Jetée)
// et résumé d'une liste (« 2 neuves · 1 entamée · 1 vendue »).
import { EXIT_LABELS, STATUS_LABELS } from "./format.js";

/** { text, cls } ; cls : commandee | neuve | entamee | terminee | sortie (couleur de l'étiquette). */
export function stateLabel(s) {
  if (s.status === "sortie") return { text: EXIT_LABELS[s.exit_type] || STATUS_LABELS.sortie, cls: "sortie" };
  if (s.status === "entamee") return { text: `${STATUS_LABELS.entamee} · ${s.percent} %`, cls: "entamee" };
  return { text: STATUS_LABELS[s.status] || s.status, cls: s.status };
}

/** États dans l'ordre de vie d'une bobine : [clé, singulier, pluriel] ; seule liste de ces mots côté interface. */
export const STATE_WORDS = [
  ["commandee", "commandée", "commandées"], ["neuve", "neuve", "neuves"], ["entamee", "entamée", "entamées"],
  ["terminee", "terminée", "terminées"], ["vendue", "vendue", "vendues"], ["donnee", "donnée", "données"],
  ["jetee", "jetée", "jetées"],
];

/** « 2 neuves · 1 entamée » à partir de { clé: nombre } ; zéros omis ; "" si tout est à zéro. */
export function countsText(counts) {
  return STATE_WORDS.filter(([k]) => counts?.[k])
    .map(([k, one, many]) => `${counts[k]} ${counts[k] === 1 ? one : many}`).join(" · ");
}

export function stateSummary(spools) {
  const counts = {};
  for (const s of spools) {
    const key = s.status === "sortie" ? s.exit_type : s.status;
    counts[key] = (counts[key] || 0) + 1;
  }
  return countsText(counts);
}
