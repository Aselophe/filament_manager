// Accueil : message de fin d'une impression déjà retirée du stock. Il ne reste qu'à dire comment est la pièce ; répondre ne
// retire rien de plus.
import { api } from "./api.js";
import { dateTimeFr, grams } from "./format.js";
import { countedLines, fixButtons } from "./print-fix.js";
import { printNotes } from "./print-notes.js";
import { endPhoto, openPicture } from "./print-picture.js";
import { RESULTS, resultLabel } from "./print-results.js";
import { h, toast, whileBusy } from "./ui.js";

/** Arrêtée : poids estimé, tant que la personne ne l'a pas corrigé. */
const isGuess = (p) => !p.completed && p.lines.every((l) => l.removed_g === null || l.removed_g === l.grams || l.remaining_g === 0);

/** « 45 g déjà retirés de Geeetech PLA Noir » */
export function takenText(p) {
  const used = p.lines.filter((l) => l.removed_g);
  if (!used.length) return "Rien à retirer : déjà à 0 g selon l'appli";
  const text = `${isGuess(p) ? "Environ " : ""}${grams(p.removed_g)} déjà retirés`;
  return used.length === 1 ? `${text} de ${used[0].label}` : text;
}

/** Bobines à 0 g selon l'appli, sans que l'AMS les ait vues se vider : le vrai restant est à noter. */
export const toCheck = (p) => countedLines(p).filter((l, i, all) => l.spool_id && l.remaining_g === 0 && !l.ran_out
  && all.findIndex((x) => x.spool_id === l.spool_id) === i);

/** `title` : nom de l'impression ; `refresh` : une fois répondu ou corrigé. */
export function doneBlock(p, title, several, refresh) {
  const name = `finie-${p.id}`; // dit de quelle impression est chaque bouton (lecteurs d'écran)
  const answer = (path, body, text) => whileBusy(buttons, async () => {
    await api.post(`api/prints/${p.id}/${path}`, body);
    if (text) toast(text, "ok");
    await refresh();
  });
  const buttons = p.completed
    ? RESULTS.map(([value, label]) => h("button", { type: "button", class: "btn",
      onclick: () => answer("result", { result: value }, `Résultat noté : ${resultLabel(value)}`) }, label))
    : [h("button", { type: "button", class: "btn", onclick: () => answer("seen", {}) }, "OK")];
  const used = p.lines.filter((l) => l.removed_g), fixes = fixButtons(p, refresh), own = printNotes(p);
  return h("div", { class: "print-done", role: "group", "aria-labelledby": name },
    h("div", { class: "print-top" }, openPicture(p.picture, p.name || "Impression sans nom"), h("div", { class: "print-top-text" },
      h("h3", { class: "print-name", id: name }, title), own.marks,
      h("p", { class: "print-taken" }, takenText(p)),
      used.length > 1 ? h("p", { class: "muted" }, used.map((l) => `${l.label} : ${grams(l.removed_g)}`).join(" · ")) : null,
      h("p", { class: "muted" }, several && p.printer ? [h("span", { translate: "no" }, p.printer), " · "] : null, dateTimeFr(p.ended_at)))),
    endPhoto(p.photo, p.name || "Impression sans nom"),
    toCheck(p).map((l) => h("p", { class: "print-warning" }, "Il ne reste rien selon l'appli : ",
      h("a", { href: `#/bobine/${l.spool_id}` }, "vérifier la bobine"))),
    h("p", { class: "strong" }, p.completed ? "Comment est la pièce ?" : "Impression arrêtée : comptée comme ratée."),
    h("div", { class: "print-answers" }, buttons),
    own.text,
    h("div", { class: "print-more" }, own.button, // à part : écrire une note n'est pas répondre
      fixes.length ? h("details", { class: "fold" }, h("summary", {}, "Corriger"), h("div", { class: "actions wrap" }, fixes)) : null));
}
