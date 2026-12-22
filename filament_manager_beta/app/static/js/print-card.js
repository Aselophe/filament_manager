// « Impressions terminées » (accueil) : grammes proposés par bobine d'après l'imprimante suivie (Paramètres > Fin
// d'impression). Chaque poids se corrige ; rien n'est retiré avant « Retirer ».
import { api } from "./api.js";
import { dateTimeFr, grams } from "./format.js";
import { parseGrams } from "./parse.js";
import { errorLine, h, numberInput, readNumber, select, setText, swatch, toast, whileBusy } from "./ui.js";

const SHOWN = 3; // au-delà, repliées

/** Lignes à envoyer ; `rows` : [{ place, spool_id, grams }]. Erreur si un poids n'a pas de bobine, ou si tout est à 0. */
export function linesToApply(rows) {
  if (rows.some((r) => r.grams < 0)) throw new Error("Grammes : nombre invalide");
  const used = rows.filter((r) => r.grams > 0);
  const orphan = used.find((r) => !r.spool_id);
  if (orphan) throw new Error(`Choisissez la bobine de ${orphan.place}, ou mettez 0 g`);
  if (!used.length) throw new Error("Indiquez au moins un poids à retirer");
  return used.map((r) => ({ spool_id: r.spool_id, grams: r.grams }));
}

/** Grammes de l'impression qu'aucune ligne ne compte (place inconnue de Home Assistant) ; 0 pour de simples arrondis. */
export function unassigned(p) {
  if (p.total_g === null || p.lines.every((l) => l.grams === null)) return 0;
  const missing = p.total_g - p.lines.reduce((t, l) => t + (l.grams || 0), 0);
  return missing > p.lines.length ? missing : 0;
}

function printBlock(p, spools, refresh) {
  const err = errorLine();
  const remove = h("button", { type: "submit", class: "btn primary" });
  const rows = p.lines.map((l) => {
    const input = numberInput(l.grams ?? "", "0");
    input.setAttribute("aria-label", `Grammes, ${l.place}`);
    const choice = l.spool_id ? null : select([["", "Choisir la bobine…"], ...spools.map((s) => [s.id, `${s.label} · n° ${s.id}`])], "",
      { "aria-label": `Bobine de ${l.place}` });
    const warning = h("span", { class: "print-warning", hidden: true });
    const spool = () => (choice ? spools.find((s) => String(s.id) === choice.value) : { ...l, id: l.spool_id });
    choice?.addEventListener("change", () => draw());
    input.addEventListener("input", () => draw());
    return { l, input, warning, spool,
      el: h("li", { class: "print-line" },
        l.spool_id ? swatch(l.color_hex, "dot", l.translucent) : null,
        h("span", { class: "row-main" },
          choice || h("a", { class: "row-title", href: `#/bobine/${l.spool_id}` }, l.label),
          h("span", { class: "row-sub" }, l.spool_id ? `${l.place} · n° ${l.spool_id}` : l.place),
          l.changed ? h("span", { class: "print-warning" }, "Restant déjà modifié depuis cette impression : vérifiez avant de retirer.") : null, warning),
        h("span", { class: "print-grams" }, input, h("span", { class: "hint" }, "g"))) };
  });

  function draw() {
    let total = 0;
    for (const r of rows) {
      const g = parseGrams(r.input.value) || 0;
      total += g;
      const left = r.spool()?.remaining_g;
      r.warning.hidden = !(g > 0 && left !== undefined && g >= left);
      if (!r.warning.hidden) setText(r.warning, `Il n'en reste que ${grams(left)} selon l'appli : elle passera à « Terminée ».`);
    }
    remove.textContent = `Retirer ${total} g`;
  }
  draw();

  const ignore = h("button", { type: "button", class: "btn", onclick: () => whileBusy([remove, ignore], async () => {
    await api.del(`api/prints/${p.id}`);
    toast("Impression ignorée : rien n'est retiré", "ok");
    await refresh();
  }) }, "Ignorer");

  const toSplit = p.lines.length > 1 && p.lines.every((l) => l.grams === null);
  const note = !p.lines.length ? "Aucune bobine n'était notée sur l'imprimante."
    : p.total_g === null ? "Poids inconnu : tapez les grammes de chaque bobine."
      : toSplit ? `${grams(p.total_g)} à répartir : tapez les grammes de chaque bobine.`
        : p.completed ? null : "Poids estimé selon l'avancement : corrigez-le si besoin.";
  return h("form", { class: "print-block", novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    if (remove.disabled) return; // déjà en route
    err.show("");
    let lines;
    try {
      lines = linesToApply(rows.map((r) => ({ place: r.l.place, spool_id: r.spool()?.id,
        grams: readNumber(r.input, parseGrams, "Grammes") })));
    } catch (ex) { err.show(ex.message); return; }
    await whileBusy([remove, ignore], async () => {
      await api.post(`api/prints/${p.id}/apply`, { lines });
      toast(`−${lines.reduce((t, l) => t + l.grams, 0)} g`, "ok");
      await refresh();
    });
  } },
  h("h3", { class: "print-name" }, p.name ? h("span", { translate: "no" }, p.name) : "Impression sans nom"),
  h("p", { class: "muted print-when" }, p.completed ? "Impression terminée" : "Impression arrêtée", " · ", dateTimeFr(p.ended_at),
    p.completed || p.total_g === null ? null : [" · ", h("strong", {}, "estimé")]),
  note ? h("p", { class: "hint" }, note) : null,
  unassigned(p) ? h("p", { class: "hint" }, `${grams(unassigned(p))} de plus ont été imprimés, sans que la place soit connue.`) : null,
  h("ul", { class: "list" }, rows.map((r) => r.el)),
  err,
  h("div", { class: "actions" }, ignore, rows.length ? remove : null));
}

/** Carte de l'accueil, ou null s'il n'y a rien à valider ; `refresh` redessine l'accueil. */
export async function printsCard(prints, refresh) {
  if (!prints.length) return null;
  // bobines à proposer : seulement si une ligne n'a pas la sienne
  const spools = prints.some((p) => p.lines.some((l) => !l.spool_id))
    ? (await api.get("api/spools")).filter((s) => s.status === "neuve" || s.status === "entamee")
      .sort((a, b) => a.label.localeCompare(b.label, "fr") || a.id - b.id)
    : [];
  const blocks = prints.map((p) => printBlock(p, spools, refresh));
  const more = blocks.slice(SHOWN);
  return h("section", { class: "card prints" },
    h("h2", {}, "Impressions terminées"),
    blocks.slice(0, SHOWN),
    more.length ? h("details", { class: "fold" }, h("summary", {}, `Plus anciennes (${more.length})`), more) : null);
}
