// Page « Impressions » : noter une impression, celles à valider, total par mois et historique.
import { api } from "../api.js";
import { chf, dateTimeFr, grams } from "../format.js";
import { clearFilters } from "../facet-menus.js";
import { facetOptions, foldColor, matchesFacets, pruneFacets } from "../facets.js";
import { viewerClosed, viewerOpen } from "../fullscreen.js";
import { filterPills } from "../filter-pills.js";
import { emptyState } from "../icons.js";
import { currentLang } from "../i18n.js";
import { figureList, livePart } from "../print-live.js";
import { printName, printsCard } from "../print-card.js";
import { fixButtons, undoButton } from "../print-fix.js";
import { printNotes } from "../print-notes.js";
import { kLink } from "../print-k.js";
import { endPhoto, openPicture, picture } from "../print-picture.js";
import { openNoteDialog } from "../print-note.js";
import { reuseButton } from "../print-reuse.js";
import { notedText, usedItems } from "../print-trace.js";
import { allPrints, costText, failedCount, printCount, RESULT_ROWS, resultLabel, resultRows, resultSelect, totalText, UNANSWERED, weight } from "../print-results.js";
import { attempt, h, setText, swatch } from "../ui.js";

const MONTHS_SHOWN = 3;

// Filtres de l'historique, conservés le temps de la session (retour depuis une fiche).
const filters = { material_id: "", color: "", filament_id: "", result: "", period: "" };
const PERIODS = [["jour", "Aujourd'hui"], ["semaine", "Cette semaine"], ["mois", "Ce mois"], ["annee", "Cette année"]];
const FACETS = ["material_id", "color", "filament_id"];

/** Filtres de l'historique : chacun ne propose que ce qui existe parmi les références, selon les autres choix. */
function historyFilters(references) {
  const materials = [...new Map(references.map((r) => [r.material_id, { id: r.material_id, name: r.material }])).values()];
  const facet = (key, dot = () => null) => () => facetOptions(references, filters, { brands: [], materials }, FACETS)[key]
    .map(([value, text]) => ({ value, text, dot: dot(value) }));
  const colorDot = (key, match) => (value) => { // la teinte d'une référence qui convient aux autres choix
    const r = references.find((x) => match(x, value) && matchesFacets(x, filters, key));
    return swatch(r.color_hex, "", r.translucent);
  };
  return [
    { key: "period", label: "Période", options: () => PERIODS.map(([value, text]) => ({ value, text })) },
    { key: "material_id", label: "Matière", options: facet("material_id") },
    { key: "color", label: "Couleur", round: true, options: facet("color", colorDot("color", (r, v) => foldColor(r.color_name) === foldColor(v))) },
    { key: "filament_id", label: "Filament", options: facet("filament_id", colorDot("filament_id", (r, v) => String(r.filament_id) === v)) },
    { key: "result", label: "Résultat", options: () => RESULT_ROWS.map(([value, text, kind]) => ({ value, text, dot: h("span", { class: `result-dot ${kind}`, "aria-hidden": "true" }) })) },
  ];
}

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

const printText = (p) => p.name || "Impression sans nom";

/** `marked` : après un changement de résultat ; `open` : dépliée. */
function historyRow(p, several, refresh, marked, open = false) {
  const used = p.lines.filter((l) => l.removed_g);
  const how = p.status === "ignoree" ? "Ignorée" : p.manual ? "Notée à la main" : !p.completed ? "Arrêtée" : p.auto && p.result !== UNANSWERED ? "Retirée toute seule" : "Terminée";
  const own = printNotes(p);
  const row = h("li", { class: "print-history" }, h("details", { open },
    h("summary", {},
      h("span", { class: "print-thumb" }, picture(p.picture || p.photo),
        h("span", { class: "print-dots" }, (used.length ? used : p.lines).slice(0, 4).map((l) => (l.color_hex ? swatch(l.color_hex, "dot", l.translucent) : null)))),
      h("span", { class: "row-main" }, h("span", { class: "row-title" }, printName(p)), own.marks,
        h("span", { class: "row-sub" }, dateTimeFr(p.ended_at), several && p.printer ? [" · ", h("span", { translate: "no" }, p.printer)] : null, " · ", how,
          !["reussie", UNANSWERED].includes(p.result) && p.status === "retiree" ? [" · ", h("span", { class: `print-${p.result}` }, resultLabel(p.result))] : null)),
      p.status === "ignoree" ? null : h("span", { class: "print-figures num" }, h("strong", {}, grams(p.removed_g)),
        h("span", { class: "muted" }, p.cost_cents === null ? "prix inconnu" : chf(p.cost_cents)))),
    own.text,
    openPicture(p.picture, printText(p), true),
    endPhoto(p.photo, printText(p)),
    figureList(usedItems(p.conditions, p.start, p.minutes)),
    h("ul", { class: "list" }, (used.length ? used : p.lines).map((l) => h("li", { class: "row" },
      h("span", { class: "row-main" }, l.spool_id ? h("a", { class: "row-title", href: `#/bobine/${l.spool_id}` }, l.label)
        : h("span", { class: "row-title" }, l.label || "Bobine non notée"), l.place ? h("span", { class: "row-sub" }, l.place) : null,
        notedText(l.settings, p.conditions) ? h("span", { class: "row-sub" }, notedText(l.settings, p.conditions)) : null,
        p.conditions && l.spool_id && !l.settings?.k && !l.settings?.noted?.k_factor
          ? kLink(l.label, `api/prints/${p.id}/lines/${l.id}/k`, {}, refresh) : null),
      l.removed_g || l.grams ? h("span", { class: "num" }, grams(l.removed_g || l.grams)) : null))),
    h("div", { class: "actions wrap" }, p.status === "retiree" ? resultSelect(p, (result) => marked(p, row, result)) : null, own.button,
      p.status === "retiree" ? [reuseButton(p), fixButtons(p, refresh)] : undoButton(p, refresh),
      p.can_undo ? null : h("p", { class: "hint" }, "Ne peut plus être annulée : une bobine n'est plus en stock."))));
  return row;
}

export async function render(root, _params, query = {}) {
  const refresh = async () => {
    let page;
    do { // la caméra ouverte en plein écran pendant ce temps garderait la page d'avant
      await viewerClosed();
      page = h("div", {});
      await fill(page);
    } while (viewerOpen());
    if (!root.isConnected) return; // page quittée
    const y = window.scrollY;
    root.replaceChildren(...page.childNodes);
    delete root.dataset.touched; // plus rien de tapé dans une impression à valider
    window.scrollTo(0, y);
  };
  const noteOne = () => attempt(async () => { if (await openNoteDialog()) await refresh(); });

  const historyUrl = (more = {}) => {
    const p = new URLSearchParams(Object.entries({ ...filters, ...more }).filter(([, v]) => v));
    return `api/prints/history?${p}`;
  };

  async function fill(target) {
    const chosen = historyUrl(); // un choix fait pendant le chargement est repris à la fin
    const [prints, history, live] = await Promise.all([api.get("api/prints"), api.get(historyUrl()), api.get("api/prints/live")]);
    const card = await printsCard({ ...prints, recent: [] }, refresh, false);
    const list = h("ul", { class: "list" });
    let months = monthsCard(history.months);
    // seuls la ligne et les chiffres changent : la page garde sa longueur, et ce qui est tapé dans une impression à valider
    const marked = async (p, row, result) => {
      p.result = result;
      const next = historyRow(p, history.several, refresh, marked, true);
      row.replaceWith(next);
      next.querySelector(".result-select").focus();
      const mine = asked, change = ++marks;
      // déjà enregistré : des chiffres en retard ne sont pas une erreur
      const fresh = await api.get(historyUrl({ limit: 1 })).catch(() => null);
      if (!fresh || change !== marks) return;
      if (mine === asked) count(fresh);
      if (JSON.stringify(fresh.months) === JSON.stringify(history.months)) return;
      history.months = fresh.months;
      const card = monthsCard(fresh.months), fold = card.querySelector("details");
      if (fold) fold.open = months.querySelector("details")?.open ?? false;
      months.replaceWith(card);
      months = card;
    };
    const append = (h_) => list.append(...h_.prints.map((p) => historyRow(p, h_.several, refresh, marked)));
    let last = history;
    const found = h("p", { class: "count", role: "status" }), figures = h("div", { class: "print-results" });
    const totals = h("div", { class: "print-totals" }, found, figures), title = h("h3", { class: "print-list-title" }, "Impressions faites");
    const count = (now) => {
      const counted = filters.result ? now.figures[filters.result].count : allPrints(now.figures).count;
      setText(found, now.found ? totalText(now.figures, filters.result, now.found - counted) : "Aucune impression ne correspond.");
      figures.replaceChildren(...(counted ? [resultRows(now.figures, filters.result)] : []));
      totals.classList.toggle("boxed", Boolean(counted));
    };
    const show = (first) => {
      last = first;
      list.replaceChildren();
      append(first);
      count(first);
      title.hidden = !first.prints.length;
      more.hidden = !first.more;
    };
    let marks = 0;
    let asked = 0; // seule la réponse au dernier choix compte
    const refilter = () => attempt(async () => {
      const mine = ++asked;
      more.hidden = true; // la suite de l'ancienne liste
      clear.update(filters);
      try {
        const first = await api.get(historyUrl());
        if (mine === asked) show(first);
      } catch (e) { // les chiffres d'avant sembleraient être ceux de ce choix
        if (mine === asked) { found.replaceChildren(); figures.replaceChildren(); list.replaceChildren(); totals.classList.remove("boxed"); title.hidden = true; }
        throw e;
      }
    });
    const more = h("button", { type: "button", class: "btn", onclick: () => attempt(async () => {
      const mine = asked, next = await api.get(historyUrl({ before: last.prints.at(-1).id }));
      if (mine !== asked) return;
      last = next;
      append(last);
      more.hidden = !last.more;
    }) }, "Voir plus");
    show(history);
    // des choix gardés de la session qui ne donnent plus rien (référence supprimée) sont oubliés
    Object.assign(filters, pruneFacets(history.references, filters, null));
    const pills = filterPills(historyFilters(history.references), filters, (key) => {
      Object.assign(filters, pruneFacets(history.references, filters, key));
      refilter();
    });
    const clear = clearFilters(() => {
      for (const k of Object.keys(filters)) filters[k] = "";
      pills.update();
      refilter();
    }, () => pills.first());
    clear.el.classList.add("ghost");
    pills.bar.append(clear.el);
    clear.update(filters);
    if (historyUrl() !== chosen) refilter(); // choix qui a changé, ou qui ne donne plus rien : oublié
    target.append(
      h("div", { class: "page-head" }, h("h1", {}, "Impressions"),
        h("button", { type: "button", class: "btn primary", onclick: noteOne }, "Noter une impression")),
      livePart(root, live, prints, refresh, { withCamera: true,
        hint: "Rien à noter : cette impression s'ajoutera ici toute seule quand elle sera finie." }).el,
      ...(card ? [card] : []),
      ...(months ? [months] : []),
      h("section", { class: "card" }, h("h2", {}, "Historique"), history.prints.length || history.references.length || Object.values(filters).some(Boolean)
        ? [pills.el, totals, title, list]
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
