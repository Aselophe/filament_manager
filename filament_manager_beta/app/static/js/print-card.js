// « Impressions terminées » (accueil et page Impressions) : grammes proposés par bobine d'après l'imprimante suivie, à corriger
// et valider ; et celles retirées toutes seules depuis moins d'un jour, sans réponse (voir print-done).
import { api } from "./api.js";
import { dateTimeFr, grams } from "./format.js";
import { doneBlock } from "./print-done.js";
import { linesEditor, usableSpools } from "./print-lines.js";
import { printNotes } from "./print-notes.js";
import { endPhoto, openPicture } from "./print-picture.js";
import { plainLine } from "./print-plain.js";
import { resultChoice } from "./print-results.js";
import { errorLine, h, toast, whileBusy } from "./ui.js";

const SHOWN = 3; // au-delà, repliées

// ce qui est incertain ; les premières valent aussi quand l'application ne retire jamais toute seule
const REASONS = {
  fin_non_vue: "Sa fin n'a pas été vue, une autre impression a commencé : vérifiez avant de retirer.",
  non_suivie: "Son début n'a pas été vu : vérifiez les bobines avant de retirer.",
  changee: "Une bobine a été changée pendant l'impression : vérifiez laquelle a servi.",
  ecart: "L'imprimante a vu une autre bobine que celle notée, ou une place vide : vérifiez avant de retirer.",
  double: "Pas retiré tout seul : c'est peut-être la suite d'une impression déjà comptée. Ne retirez que ce qui manque.",
  // impressions d'avant la 0.7.32
  arretee: "Pas retiré tout seul : impression arrêtée, le poids est estimé selon l'avancement.",
  poids: "Pas retiré tout seul : le poids de chaque bobine n'est pas connu.",
  bobine: "Pas retiré tout seul : une place n'a pas de bobine notée.",
  place: "Pas retiré tout seul : l'imprimante ne dit pas quelle place a servi.",
  partage: "Pas retiré tout seul : une partie du poids n'a pas de place connue.",
  pesee: "Pas retiré tout seul : un restant a été modifié pendant l'impression.",
  vide: "Pas retiré tout seul : une bobine serait vide.",
};

/** Grammes de l'impression qu'aucune ligne ne compte (place inconnue de l'imprimante) ; 0 pour de simples arrondis. */
export function unassigned(p) {
  if (p.total_g === null || p.lines.every((l) => l.grams === null)) return 0;
  const missing = p.total_g - p.lines.reduce((t, l) => t + (l.grams || 0), 0);
  return missing > p.lines.length ? missing : 0;
}

/** Remarques sous le titre d'une impression à valider. */
export function notes(p) {
  const out = [];
  if (p.reason) out.push(REASONS[p.reason]);
  if (p.total_g === null) out.push("Poids inconnu : tapez les grammes de chaque bobine.");
  else if (p.lines.length > 1 && p.lines.every((l) => l.grams === null)) out.push(`${grams(p.total_g)} à répartir : tapez les grammes de chaque bobine.`);
  else if (!p.completed && !["arretee", "poids"].includes(p.reason)) out.push("Poids estimé selon l'avancement : corrigez-le si besoin.");
  if (unassigned(p)) out.push(`${grams(unassigned(p))} de plus ont été imprimés, sans que la place soit connue.`);
  return out;
}

/** Rien à vérifier : réussie, chaque bobine connue, son poids aussi, et il en restera. */
export function isPlain(p) {
  const used = p.lines.filter((l) => l.grams !== 0);
  const taken = (id) => used.reduce((t, l) => t + (l.spool_id === id ? l.grams : 0), 0); // une bobine peut servir à deux lignes
  return p.completed && p.result === "reussie" && !notes(p).length && used.length > 0
    && used.every((l) => l.spool_id && l.grams && taken(l.spool_id) < l.remaining_g && !l.changed && !l.ran_out);
}

export const printName = (p) => (p.name ? h("span", { translate: "no" }, p.name) : "Impression sans nom");

function printBlock(p, spools, several, refresh) {
  const err = errorLine();
  const remove = h("button", { type: "submit", class: "btn primary" });
  const editor = linesEditor(spools, (total) => { remove.textContent = `Retirer ${total} g`; });
  for (const l of p.lines) editor.add(l);
  const result = p.completed ? resultChoice(p.result) : null; // arrêtée : toujours ratée
  const ignore = h("button", { type: "button", class: "btn", onclick: () => whileBusy([remove, ignore], async () => {
    await api.post(`api/prints/${p.id}/ignore`);
    toast("Impression ignorée : rien n'est retiré", "ok");
    await refresh();
  }) }, "Ne rien retirer");
  const more = h("button", { type: "button", class: "btn small", onclick: () => editor.add({ place: null, grams: null }) }, "Ajouter une bobine");
  const send = async () => {
    if (remove.disabled) return; // déjà en route
    err.show("");
    let lines;
    try { lines = editor.read(); } catch (ex) { err.show(ex.message); return; }
    await whileBusy([remove, ignore], async () => {
      await api.post(`api/prints/${p.id}/apply`, { lines, result: result ? result.result() : null });
      toast(`−${lines.reduce((t, l) => t + l.grams, 0)} g`, "ok");
      await refresh();
    });
  };
  const own = printNotes(p);
  const form = h("form", { class: "print-block", novalidate: true, oninput: () => { form.dataset.edited = ""; },
    onsubmit: (e) => { e.preventDefault(); send(); } },
  h("div", { class: "print-top" }, openPicture(p.picture, p.name || "Impression sans nom"), h("div", { class: "print-top-text" }, h("h3", { class: "print-name" }, printName(p)), own.marks,
  h("p", { class: "muted print-when" }, p.completed ? "Impression terminée" : "Impression arrêtée : ratée",
    several && p.printer ? [" · ", h("span", { translate: "no" }, p.printer)] : null, " · ", dateTimeFr(p.ended_at),
    p.completed || p.total_g === null ? null : [" · ", h("strong", {}, "estimé")]))),
  notes(p).map((n) => h("p", { class: "hint" }, n)),
  endPhoto(p.photo, p.name || "Impression sans nom"),
  editor.el, more, result?.el ?? null, own.text, h("div", { class: "print-more" }, own.button), err,
  h("div", { class: "actions" }, ignore, remove));
  return { form, send };
}

/** Carte des impressions, ou null s'il n'y a rien à montrer ; `refresh` redessine la page ; `link` : vers l'historique. */
export async function printsCard({ pending, recent, several }, refresh, link = true) {
  if (!pending.length && !recent.length) return null;
  const spools = pending.length ? await usableSpools() : [];
  const title = h("h2"), waiting = h("p", { class: "hint" }, "Rien n'est encore retiré du stock.");
  const showTitle = (n) => {
    waiting.hidden = !n;
    if (!n) title.textContent = link && recent.length === 1 ? "Impression terminée" : "Impressions terminées";
    else title.textContent = n === 1 ? "1 impression à valider" : `${n} impressions à valider`;
  };
  showTitle(pending.length);
  let left = pending.length;
  const forms = [];
  // accueil : une autre impression est en train d'être corrigée, redessiner effacerait ce qui est tapé
  const typing = (own) => link && forms.some((f) => f !== own && f.isConnected && "edited" in f.dataset);
  const blocks = pending.map((p) => {
    const done = () => {
      if (!typing(form)) return refresh();
      (form.closest(".print-plain") || form).remove();
      showTitle(--left);
      return null;
    };
    const { form, send } = printBlock(p, spools, several, done);
    forms.push(form);
    return link && isPlain(p) ? plainLine(p, form, send, printName(p), printNotes(p).marks) : form;
  });
  // les dernières, déjà retirées ou non ; plus anciennes et pas encore retirées : repliées sous une ligne
  const open = link ? Math.max(1, SHOWN - recent.length) : SHOWN;
  const more = blocks.slice(open);
  const ended = recent.map((p) => {
    const block = doneBlock(p, printName(p), several, () => (typing() ? block.remove() : refresh()));
    return block;
  });
  return h("section", { class: "card prints" },
    title, waiting,
    blocks.slice(0, open),
    more.length ? h("details", { class: "fold" }, h("summary", {}, `Plus anciennes (${more.length})`), more) : null,
    ended.length ? h("div", { class: pending.length ? "print-recent" : null },
      pending.length ? h("h3", { class: "print-name" }, "Déjà retirées du stock") : null, ended) : null,
    link ? h("a", { class: "text-link", href: "#/impressions" }, "Toutes les impressions") : null);
}
