// Page « Impressions » : noter une impression, celles à valider, total par mois et historique.
import { api } from "../api.js";
import { chf, dateTimeFr, grams } from "../format.js";
import { emptyState } from "../icons.js";
import { currentLang } from "../i18n.js";
import { livePart } from "../print-live.js";
import { printName, printsCard, undoButton } from "../print-card.js";
import { picture } from "../print-picture.js";
import { openNoteDialog } from "../print-note.js";
import { costText, failedCount, printCount, resultLabel, resultSelect, weight } from "../print-results.js";
import { attempt, h, swatch } from "../ui.js";

const MONTHS_SHOWN = 3;

const monthName = (m) => {
  const t = new Date(`${m}-15T12:00:00`).toLocaleDateString(currentLang() === "en" ? "en" : "fr", { month: "long", year: "numeric" });
  return t[0].toUpperCase() + t.slice(1);
};

function monthRow(m) {
  return h("li", { class: "row" },
    h("span", { class: "row-main" }, h("span", { class: "row-title" }, monthName(m.month)), h("span", { class: "row-sub" },
      printCount(m.count) + (m.failed ? ` · ${failedCount(m.failed)}` : ""))),
    h("span", { class: "print-figures num" }, h("strong", {}, weight(m.grams)), h("span", { class: "muted" }, costText(m))));
}

function monthsCard(months) {
  if (!months.length) return null;
  const rows = months.map(monthRow), older = rows.slice(MONTHS_SHOWN);
  return h("section", { class: "card" }, h("h2", {}, "Filament utilisé"),
    h("ul", { class: "list" }, rows.slice(0, MONTHS_SHOWN)),
    older.length ? h("details", { class: "fold" }, h("summary", {}, `Mois précédents (${older.length})`), h("ul", { class: "list" }, older)) : null);
}

/** `marked` : après un changement de résultat ; `open` : dépliée. */
function historyRow(p, several, refresh, marked, open = false) {
  const used = p.lines.filter((l) => l.removed_g);
  const how = p.status === "ignoree" ? "Ignorée" : p.manual ? "Notée à la main" : p.auto ? "Retirée toute seule" : p.completed ? "Terminée" : "Arrêtée";
  const row = h("li", { class: "print-history" }, h("details", { open },
    h("summary", {},
      h("span", { class: "print-thumb" }, picture(p.picture),
        h("span", { class: "print-dots" }, (used.length ? used : p.lines).slice(0, 4).map((l) => (l.color_hex ? swatch(l.color_hex, "dot", l.translucent) : null)))),
      h("span", { class: "row-main" }, h("span", { class: "row-title" }, printName(p)),
        h("span", { class: "row-sub" }, dateTimeFr(p.ended_at), several && p.printer ? [" · ", h("span", { translate: "no" }, p.printer)] : null, " · ", how,
          p.result !== "reussie" && p.status === "retiree" ? [" · ", h("span", { class: `print-${p.result}` }, resultLabel(p.result))] : null)),
      p.status === "ignoree" ? null : h("span", { class: "print-figures num" }, h("strong", {}, grams(p.removed_g)),
        h("span", { class: "muted" }, p.cost_cents === null ? "prix inconnu" : chf(p.cost_cents)))),
    h("ul", { class: "list" }, (used.length ? used : p.lines).map((l) => h("li", { class: "row" },
      h("span", { class: "row-main" }, l.spool_id ? h("a", { class: "row-title", href: `#/bobine/${l.spool_id}` }, l.label)
        : h("span", { class: "row-title" }, l.label || "Bobine non notée"), l.place ? h("span", { class: "row-sub" }, l.place) : null),
      l.removed_g || l.grams ? h("span", { class: "num" }, grams(l.removed_g || l.grams)) : null))),
    h("div", { class: "actions wrap" }, p.status === "retiree" ? resultSelect(p, (result) => marked(p, row, result)) : null, p.can_undo ? undoButton(p, refresh)
      : p.status === "retiree" ? h("p", { class: "hint" }, "Ne peut plus être annulée : une bobine a changé depuis.") : null)));
  return row;
}

export async function render(root, _params, query = {}) {
  const refresh = async () => {
    const y = window.scrollY, page = h("div", {});
    await fill(page);
    root.replaceChildren(...page.childNodes);
    delete root.dataset.touched; // plus rien de tapé dans une impression à valider
    window.scrollTo(0, y);
  };
  const noteOne = () => attempt(async () => { if (await openNoteDialog()) await refresh(); });

  async function fill(target) {
    const [prints, history, live] = await Promise.all([api.get("api/prints"), api.get("api/prints/history"), api.get("api/prints/live")]);
    const card = await printsCard({ ...prints, recent: [] }, refresh, false);
    const list = h("ul", { class: "list" });
    let months = monthsCard(history.months);
    // seuls la ligne et son mois changent : la page garde sa longueur, et ce qui est tapé dans une impression à valider
    const marked = (p, row, result) => {
      const change = (result === "ratee") - (p.result === "ratee");
      p.result = result;
      const next = historyRow(p, history.several, refresh, marked, true);
      row.replaceWith(next);
      next.querySelector(".result-select").focus();
      const month = history.months.find((m) => p.ended_at.startsWith(m.month));
      if (!month || !change) return;
      month.failed += change;
      const card = monthsCard(history.months);
      months.replaceWith(card);
      months = card;
    };
    const append = (h_) => list.append(...h_.prints.map((p) => historyRow(p, h_.several, refresh, marked)));
    append(history);
    let last = history;
    const more = h("button", { type: "button", class: "btn", hidden: !history.more, onclick: () => attempt(async () => {
      last = await api.get(`api/prints/history?before=${last.prints.at(-1).id}`);
      append(last);
      more.hidden = !last.more;
    }) }, "Voir plus");
    target.append(
      h("div", { class: "page-head" }, h("h1", {}, "Impressions"),
        h("button", { type: "button", class: "btn primary", onclick: noteOne }, "Noter une impression")),
      livePart(root, live, prints, refresh, { withCamera: true,
        hint: "Déjà suivie : elle apparaîtra ici à la fin, pas besoin de la noter." }).el,
      ...(card ? [card] : []),
      ...(months ? [months] : []),
      h("section", { class: "card" }, h("h2", {}, "Historique"), history.prints.length ? list
        : emptyState("impressions", "Aucune impression pour l'instant. Notez-en une, ou laissez Home Assistant les suivre."),
      h("div", { class: "actions" }, more)),
      ...(prints.watching ? [] : [h("p", { class: "hint" }, "Votre imprimante est dans Home Assistant ? ",
        h("a", { href: "#/parametres?ouvrir=suivi-des-impressions" }, "Suivre les impressions automatiquement"))]));
  }
  await fill(root);
  if (query.noter) {
    history.replaceState(null, "", "#/impressions"); // un rechargement ne rouvre pas la fenêtre
    setTimeout(noteOne);
  }
}
