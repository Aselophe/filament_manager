// Avertissements (« Appliquer de la colle », « Se coince dans l'AMS »…) : liste gérée dans Paramètres, cochés
// pour une gamme ou une référence, rappelés quand une de ses bobines est mise sur l'imprimante.
import { api } from "./api.js";
import { attempt, h, modal, toast } from "./ui.js";

/** Cases à cocher ; `locked` : cochées par la gamme (grisées, la référence les reprend d'office). */
function checklist(all, checked, locked = new Set()) {
  const boxes = new Map();
  const list = h("ul", { class: "warning-checks" }, all.map((w) => {
    const box = h("input", { type: "checkbox", checked: checked.has(w.id) || locked.has(w.id), disabled: locked.has(w.id) });
    boxes.set(w.id, box);
    return h("li", {}, h("label", { class: `check${locked.has(w.id) ? " locked" : ""}` }, box,
      h("span", {}, w.name), locked.has(w.id) ? h("span", { class: "source gamme" }, "gamme") : null));
  }));
  const ids = () => [...boxes].filter(([id, b]) => b.checked && !locked.has(id)).map(([id]) => id);
  return { list, ids };
}

const noneYet = () => h("p", { class: "muted" }, "Aucun avertissement pour l'instant : créez-les dans ",
  h("a", { href: "#/parametres?ouvrir=avertissements" }, "Paramètres > Avertissements"), " (par exemple « Appliquer de la colle »).");

/** Carte d'une référence : ses avertissements, plus ceux de sa gamme (grisés, avec un lien vers la gamme). */
export async function filamentWarningsCard(f, lineHref, reload) {
  const [all, mine] = await Promise.all([api.get("api/warnings"), api.get(`api/filaments/${f.id}/warnings`)]);
  const title = h("h2", {}, "Avertissements");
  if (!all.length) return h("section", { class: "card" }, title, noneYet());
  const { list, ids } = checklist(all, new Set(mine.own), new Set(mine.line));
  return h("section", { class: "card" }, title,
    h("p", { class: "hint" }, "Rappelés chaque fois qu'une bobine de cette référence est mise sur l'imprimante. ",
      mine.line.length ? ["Ceux marqués « gamme » se changent sur ", h("a", { href: lineHref }, "la page de la gamme"), "."] : null),
    list,
    h("div", { class: "actions" }, h("button", { type: "button", class: "btn primary", onclick: () => attempt(async () => {
      await api.put(`api/filaments/${f.id}/warnings`, { ids: ids() });
      toast("Avertissements enregistrés", "ok");
      await reload();
    }) }, "Enregistrer")));
}

/** Carte d'une gamme : avertissements repris par toutes ses couleurs. */
export async function lineWarningsCard(key, reload) {
  const qs = new URLSearchParams(key);
  const [all, checked] = await Promise.all([api.get("api/warnings"), api.get(`api/lines/warnings?${qs}`)]);
  const title = h("h2", {}, "Avertissements de la gamme");
  if (!all.length) return h("section", { class: "card" }, title, noneYet());
  const { list, ids } = checklist(all, new Set(checked));
  return h("section", { class: "card" }, title,
    h("p", { class: "hint" }, "Repris par chaque couleur de la gamme ; rappelés quand une de ses bobines est mise sur l'imprimante."),
    list,
    h("div", { class: "actions" }, h("button", { type: "button", class: "btn primary", onclick: () => attempt(async () => {
      await api.put("api/lines/warnings", { ...key, ids: ids() });
      toast("Avertissements enregistrés", "ok");
      await reload();
    }) }, "Enregistrer")));
}

/** Rappel après la mise d'une bobine sur l'imprimante ; rien s'il n'y a pas d'avertissement. */
export async function remindWarnings(spool, placeLabel) {
  if (!spool?.warnings?.length) return;
  await modal("⚠ À savoir avant d'imprimer", (close) => h("div", { class: "sheet-body" },
    h("p", { class: "muted" }, `${spool.label} · ${placeLabel}`),
    h("ul", { class: "warning-list" }, spool.warnings.map((w) => h("li", {}, w))),
    h("div", { class: "actions" }, h("button", { type: "button", class: "btn primary", onclick: () => close(true) }, "Compris"))));
}

/** Triangle ⚠ à toucher pour revoir les avertissements de `label` ; null s'il n'y en a aucun. */
export function warnButton(label, warnings, cls = "") {
  if (!warnings?.length) return null;
  return h("button", { type: "button", class: `warn-btn ${cls}`, title: warnings.join("\n"),
    "aria-label": `Avertissements : ${label}`, onclick: (e) => {
      e.preventDefault();
      e.stopPropagation();
      modal("⚠ Avertissements", (close) => h("div", { class: "sheet-body" },
        h("p", { class: "muted" }, label),
        h("ul", { class: "warning-list" }, warnings.map((w) => h("li", {}, w))),
        h("div", { class: "actions" }, h("button", { type: "button", class: "btn primary", onclick: () => close(true) }, "Compris"))));
    } }, h("span", { "aria-hidden": "true" }, "⚠"));
}
