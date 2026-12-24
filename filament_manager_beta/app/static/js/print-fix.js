// Corriger une impression déjà retirée du stock : une autre bobine, d'autres grammes, ou tout remettre.
import { api } from "./api.js";
import { grams } from "./format.js";
import { parseGrams } from "./parse.js";
import { openSpoolChange } from "./print-spool.js";
import { attempt, errorLine, field, formModal, h, numberInput, readNumber, toast, whileBusy } from "./ui.js";

/** Lignes qui ont compté, aussi celles d'une bobine déjà à 0 g selon l'appli. */
export const countedLines = (p) => p.lines.filter((l) => l.removed_g || (l.removed_g === 0 && l.grams));

const lineGrams = (l) => l.removed_g || l.grams;

/** Une fois corrigé : `kept`, bobines dont le restant, noté depuis, n'a pas bougé. */
const doneText = (text, kept) => (kept.length ? `${text}. Restant noté depuis, gardé : ${kept.join(", ")}` : text);

/** Lignes dont les grammes ont changé : [{ id, grams }] ; `values` : ce qui est tapé, dans l'ordre des lignes. */
export function changedGrams(lines, values) {
  if (values.some((g) => g === null || g < 0)) throw new Error("Grammes : nombre invalide");
  const changed = lines.map((l, i) => ({ id: l.id, grams: values[i] })).filter((x, i) => x.grams !== lineGrams(lines[i]));
  if (!changed.length) throw new Error("Changez au moins un poids");
  return changed;
}

async function openGrams(p, lines) {
  const inputs = lines.map((l) => numberInput(lineGrams(l), "0"));
  const err = errorLine();
  const done = await formModal("Corriger les grammes", [
    h("p", { class: "hint" }, "Les grammes vraiment utilisés par cette impression : le stock suit."),
    lines.map((l, i) => field([l.label, l.place].filter(Boolean).join(" · "), inputs[i])), err,
  ], () => api.post(`api/prints/${p.id}/grams`, { lines: changedGrams(lines, inputs.map((x) => readNumber(x, parseGrams, "Grammes"))) }));
  if (done) toast(doneText("Grammes corrigés", done.kept), "ok");
  return Boolean(done);
}

/** « Annuler le retrait » d'une impression retirée, ou « Remettre à valider » d'une impression ignorée. */
export function undoButton(p, refresh) {
  const b = h("button", { type: "button", class: "btn small", onclick: () => whileBusy([b], async () => {
    const { kept } = await api.post(`api/prints/${p.id}/undo`);
    toast(p.status === "ignoree" ? "Impression de nouveau à valider" : doneText("Grammes remis : l'impression est de nouveau à valider", kept), "ok");
    await refresh();
  }) }, p.status === "ignoree" ? "Remettre à valider" : "Annuler le retrait");
  return b;
}

/** Boutons d'une impression retirée. Une bobine sortie du stock : ses grammes ne changent plus. */
export function fixButtons(p, refresh) {
  const lines = countedLines(p), removed = p.lines.filter((l) => l.removed_g !== null); // corrigée à 0 g : peut revenir
  const open = (dialog, text, lines) => h("button", { type: "button", class: "btn small", onclick: () => attempt(async () => {
    if (await dialog(p, lines)) await refresh();
  }) }, text);
  return [lines.length ? open(openSpoolChange, "Changer la bobine", lines) : null,
    removed.length && p.can_undo ? open(openGrams, "Corriger les grammes", removed) : null,
    p.can_undo ? undoButton(p, refresh) : null].filter(Boolean);
}
