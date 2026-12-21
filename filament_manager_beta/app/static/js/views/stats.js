// Comptabilité : un seul choix de période en haut, puis résumé (avec comparaison), dépenses et consommation par mois
// (ou par année), prix moyen au kg, répartition par marque / matière / fournisseur, plus consommées, sorties de
// stock ; exports CSV de la période.
import { barPct, currentRange, pctChange, periodLabel, presetRange } from "../accounting.js";
import { api } from "../api.js";
import { chf, dateFr, EXIT_LABELS, grams, kg } from "../format.js";
import { field, h } from "../ui.js";

const PRESETS = [["month", "Ce mois"], ["year", "Cette année"], ["lastyear", "Année dernière"], ["all", "Tout"]];
const BREAKDOWNS = [["brand", "Marque"], ["material", "Matière"], ["supplier", "Fournisseur"]];
const BY_WORDS = { brand: "par marque", material: "par matière", supplier: "par fournisseur" };
const FEES = [["shipping_cents", "Port"], ["customs_cents", "Douane"], ["taxes_cents", "Taxes"], ["other_cents", "Autres"]];
const EXIT_KIND = { vendue: "Vente", donnee: "Don", jetee: "Perte" };
const TOP_SHOWN = 5;

// Choix conservés le temps de la session (retour depuis une fiche).
const state = { preset: "year", ...presetRange("year"), by: "brand", topMore: false };
let dateInputs = null; // champs Du / Au de la page affichée

/** Choix rapide : dates recalculées sur la date du jour (page ouverte au passage d'un mois ou d'une année). */
function refreshRange() {
  Object.assign(state, currentRange(state));
  if (dateInputs) {
    dateInputs.from.value = state.from;
    dateInputs.to.value = state.to;
  }
}

/** « AAAA-MM-JJ » + n jours (calcul en UTC, sans effet de fuseau). */
function addDays(isoDate, n) {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** Paramètres de période pour l'API : `end` exclu, donc le lendemain de la date « Au » saisie. */
function periodQuery() {
  const p = new URLSearchParams();
  if (state.from) p.set("start", state.from);
  if (state.to) p.set("end", addDays(state.to, 1));
  return p;
}

/** Barre horizontale (largeur en %) ; `kind` : spent (dépenses) ou used (consommation). */
function hbar(pct, kind = "spent") {
  return h("span", { class: `hbar ${kind}`, "aria-hidden": "true" },
    h("span", { class: "hbar-fill", style: { width: `${pct}%` } }));
}

// ---------- Période ----------

function periodCard(onChange) {
  const from = h("input", { type: "date", value: state.from });
  const to = h("input", { type: "date", value: state.to });
  dateInputs = { from, to };
  const buttons = PRESETS.map(([key, label]) => h("button", {
    type: "button", class: "btn small", "aria-pressed": String(state.preset === key),
    onclick: () => {
      Object.assign(state, { preset: key, ...presetRange(key) });
      from.value = state.from;
      to.value = state.to;
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(PRESETS[i][0] === key)));
      onChange();
    },
  }, label));
  const typed = () => {
    Object.assign(state, { preset: "custom", from: from.value, to: to.value });
    buttons.forEach((b) => b.setAttribute("aria-pressed", "false"));
    onChange();
  };
  from.addEventListener("change", typed);
  to.addEventListener("change", typed);
  return h("section", { class: "card period" },
    h("div", { class: "actions wrap preset-row", role: "group", "aria-label": "Période" }, buttons),
    h("div", { class: "grid-2 period-dates" }, field("Du", from), field("Au (inclus)", to)),
    h("p", { class: "hint" }, "Toute la page suit cette période. Date vide = sans limite."));
}

// ---------- Résumé ----------

function summaryCard(s) {
  const prev = s.previous;
  const compare = (now, before, fmt) => {
    const pct = pctChange(now, before);
    return pct ? `${fmt(before)} (${pct === "=" ? "identique" : pct})` : fmt(before);
  };
  const stat = (label, value, cls = "") => h("div", { class: "stat" },
    h("dt", {}, label), h("dd", { class: `num ${cls}`.trim() }, value));
  return h("section", { class: "card" },
    h("h2", {}, "Résumé"),
    h("p", { class: "summary-line" }, h("strong", { class: "big num" }, chf(s.spent_cents)), " dépensés"),
    h("p", { class: "summary-line" }, h("strong", { class: "big num" }, chf(s.consumed_cost_cents)), " utilisés",
      h("span", { class: "muted" }, ` (${kg(s.consumed_g)})`)),
    prev ? h("p", { class: "muted compare" }, "Période précédente : ",
      compare(s.spent_cents, prev.spent_cents, chf), " dépensés · ",
      compare(s.consumed_cost_cents, prev.consumed_cost_cents, chf), ` utilisés (${kg(prev.consumed_g)})`) : null,
    h("dl", { class: "stats" },
      stat("Ventes", chf(s.sales_cents)),
      stat("Dons", chf(s.given_cost_cents)),
      stat("Pertes", chf(s.discarded_cost_cents)),
      stat("Valeur du stock aujourd'hui", chf(s.stock_value_cents)),
      stat("En commande", chf(s.ordered_cents))),
    h("p", { class: "hint" }, "Dépensés : prix des bobines achetées et frais des commandes passées dans la période (commandées comprises). "
      + "Utilisés : coût réel du filament consommé pour imprimer ; les bobines vendues, données ou jetées "
      + "n'y sont pas (voir Sorties de stock)."));
}

// ---------- Par mois / par année ----------

function periodsCard(d) {
  const title = d.unit === "year" ? "Par année" : "Par mois";
  const maxSpent = Math.max(0, ...d.rows.map((r) => r.total_cents));
  const maxUsed = Math.max(0, ...d.rows.map((r) => r.consumed_cost_cents));
  const row = (r) => {
    const head = [
      h("span", { class: "period-name" }, periodLabel(r.key, d.unit)),
      h("span", { class: "period-bars" },
        h("span", { class: "bar-line spent" }, hbar(barPct(r.total_cents, maxSpent), "spent"),
          h("span", { class: "num" }, `${chf(r.total_cents)} dépensé`)),
        h("span", { class: "bar-line used" }, hbar(barPct(r.consumed_cost_cents, maxUsed), "used"),
          h("span", { class: "num muted" }, `${chf(r.consumed_cost_cents)} utilisé · ${kg(r.consumed_g)}`))),
    ];
    if (!r.total_cents) return h("div", { class: "period-row empty" }, ...head);
    return h("details", { class: "period-row" }, h("summary", {}, ...head),
      h("dl", { class: "period-detail" },
        [["spools_cents", "Bobines"], ...FEES].filter(([k]) => r[k]).map(([k, label]) =>
          h("div", {}, h("dt", {}, label), h("dd", { class: "num" }, chf(r[k]))))));
  };
  return h("section", { class: "card" },
    h("h2", {}, title),
    d.rows.length
      ? [h("p", { class: "legend muted" }, hbar(100, "spent"), " dépensé ", hbar(100, "used"), " utilisé"),
        ...d.rows.map(row),
        h("p", { class: "total-line" }, `Total : ${chf(d.totals.total_cents)} dépensés · ${chf(d.totals.consumed_cost_cents)} utilisés (${kg(d.totals.consumed_g)})`)]
      : h("p", { class: "muted" }, "Aucune donnée dans la période."),
    h("p", { class: "hint" }, "Touchez une ligne pour le détail : bobines, port, douane, taxes, autres."));
}

// ---------- Prix au kg et répartition ----------

/** Choix unique pour « Prix moyen au kg » et « Répartition » (boutons à bascule). */
function byChoice(onBy) {
  return h("div", { class: "tabs", role: "group", "aria-label": "Regrouper par" }, BREAKDOWNS.map(([key, label]) =>
    h("button", { type: "button", class: "tab", "aria-pressed": String(key === state.by),
      onclick: () => { if (key !== state.by) { state.by = key; onBy(); } } }, label)));
}

/** Lien vers les bobines d'une marque ou d'une matière (pas de filtre par fournisseur dans la liste). */
function rowName(r) {
  if (r.id === null || r.id === undefined || state.by === "supplier") return h("span", {}, r.key);
  const q = state.by === "brand" ? `brand_id=${r.id}` : `material_id=${r.id}`;
  return h("a", { href: `#/bobines?${q}&status=@all` }, r.key);
}

function priceCard(rows, onBy) {
  const bought = rows.filter((r) => r.price_per_kg_cents !== null)
    .sort((a, b) => a.price_per_kg_cents - b.price_per_kg_cents);
  const max = Math.max(0, ...bought.map((r) => r.price_per_kg_cents));
  return h("section", { class: "card" },
    h("h2", {}, "Prix moyen au kg"),
    byChoice(onBy),
    bought.length
      ? h("ul", { class: "list bar-list" }, bought.map((r) => h("li", {},
        h("div", { class: "bar-row" },
          h("span", { class: "bar-name" }, rowName(r),
            h("span", { class: "row-sub" }, `${r.spool_count} bobine${r.spool_count > 1 ? "s" : ""} · ${kg(r.bought_g)}`)),
          hbar(barPct(r.price_per_kg_cents, max), "spent"),
          h("span", { class: "num strong" }, `${chf(r.price_per_kg_cents)}/kg`)))))
      : h("p", { class: "muted" }, "Aucun achat dans la période."),
    h("p", { class: "hint" }, "Bobines achetées dans la période : coût réel (prix et frais) divisé par leur poids. "
      + "Du moins cher au plus cher."));
}

function breakdownCard(rows) {
  const shown = rows.filter((r) => r.spent_cents || r.consumed_g).sort((a, b) => b.spent_cents - a.spent_cents);
  const max = Math.max(0, ...shown.map((r) => r.spent_cents));
  return h("section", { class: "card" },
    h("h2", {}, `Répartition ${BY_WORDS[state.by]}`),
    shown.length
      ? h("ul", { class: "list bar-list" }, shown.map((r) => h("li", {},
        h("div", { class: "bar-row" },
          h("span", { class: "bar-name" }, rowName(r),
            h("span", { class: "row-sub" }, `${chf(r.consumed_cost_cents)} utilisés · ${kg(r.consumed_g)}`)),
          hbar(barPct(r.spent_cents, max), "spent"),
          h("span", { class: "num strong" }, chf(r.spent_cents))))))
      : h("p", { class: "muted" }, "Aucun achat ni consommation dans la période."),
    h("p", { class: "hint" }, "Montant : dépensé dans la période. Touchez une marque ou une matière pour ses bobines."));
}

// ---------- Plus consommées ----------

function topCard(top, redraw) {
  const ranking = (title, items, href) => {
    const list = state.topMore ? items : items.slice(0, TOP_SHOWN);
    return h("div", {},
      h("h3", {}, title),
      items.length
        ? h("ol", { class: "ranking" }, list.map((x) => h("li", {},
          h("a", { href: href(x) }, x.label), " ", h("span", { class: "num strong" }, grams(x.consumed_g)))))
        : h("p", { class: "muted" }, "Aucune consommation dans la période."));
  };
  const more = top.filaments.length > TOP_SHOWN || top.spools.length > TOP_SHOWN;
  return h("section", { class: "card" },
    h("h2", {}, "Les plus consommées"),
    h("div", { class: "grid-2" },
      ranking("Références", top.filaments, (x) => `#/reference/${x.filament_id}`),
      ranking("Bobines", top.spools.map((x) => ({ ...x, label: `${x.label} (n° ${x.spool_id})` })),
        (x) => `#/bobine/${x.spool_id}`)),
    more ? h("button", { type: "button", class: "btn small",
      onclick: () => { state.topMore = !state.topMore; redraw(); } }, state.topMore ? "Voir moins" : "Voir plus") : null);
}

// ---------- Sorties de stock ----------

function exitsCard(exits, s) {
  const td = (label, value, cls = "") => h("td", { class: cls, "data-label": label }, value);
  const moneyTd = (label, cents) => td(label, cents === null ? "" : chf(cents), "num right");
  return h("section", { class: "card" },
    h("h2", {}, "Sorties de stock"),
    h("dl", { class: "stats" },
      h("div", { class: "stat" }, h("dt", {}, "Ventes"), h("dd", { class: "num" }, chf(s.sales_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Coût des ventes"), h("dd", { class: "num" }, chf(s.sold_cost_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Résultat des ventes"),
        h("dd", { class: `num${s.sales_result_cents < 0 ? " low-text" : ""}` }, chf(s.sales_result_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Dons"), h("dd", { class: "num" }, chf(s.given_cost_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Pertes"), h("dd", { class: "num" }, chf(s.discarded_cost_cents)))),
    exits.length
      ? h("details", { class: "fold" },
        h("summary", {}, `Voir le détail (${exits.length} bobine${exits.length > 1 ? "s" : ""})`),
        h("table", { class: "table stack-table" },
          h("thead", {}, h("tr", {}, h("th", {}, "Bobine"), h("th", {}, "Date"), h("th", {}, "Sortie"),
            h("th", { class: "right" }, "Poids"), h("th", { class: "right" }, "Coût de sortie"),
            h("th", { class: "right" }, "Prix de vente"), h("th", { class: "right" }, "Résultat"))),
          h("tbody", {}, exits.map((x) => h("tr", {},
            td("Bobine", h("a", { href: `#/bobine/${x.spool_id}` }, `${x.label} (n° ${x.spool_id})`)),
            td("Date", dateFr(x.at)),
            td("Sortie", EXIT_KIND[x.type] || EXIT_LABELS[x.type] || x.type),
            td("Poids", grams(x.grams), "num right"),
            moneyTd("Coût de sortie", x.exit_cost_cents),
            moneyTd("Prix de vente", x.sale_price_cents),
            moneyTd("Résultat", x.result_cents))))))
      : h("p", { class: "muted" }, "Aucune sortie de stock dans la période."),
    h("p", { class: "hint" }, "Coût de sortie : restant de la bobine, au coût réel de chaque bobine. "
      + "Dons et pertes sont comptés à ce coût."));
}

// ---------- Exports ----------

function exportsCard() {
  const q = periodQuery().toString();
  const link = (href, label) => h("a", { class: "btn", href, download: "" }, label);
  return h("section", { class: "card" },
    h("h2", {}, "Exports"),
    h("div", { class: "actions wrap" },
      link("api/export/spools.csv", "Bobines"),
      link("api/export/orders.csv", "Commandes"),
      link(`api/export/exits.csv?${q}`, "Sorties de la période"),
      link(`api/export/periods.csv?${q}`, "Dépenses de la période")),
    h("p", { class: "hint" }, "Fichiers CSV (séparateur point-virgule) pour un tableur. "
      + "Bobines et commandes : tout l'historique."));
}

// ---------- Page ----------

export async function render(root) {
  const body = h("div", {});
  let token = 0;
  let byToken = 0;
  async function load() {
    const t = ++token;
    refreshRange();
    const q = periodQuery();
    let data;
    try {
      data = await Promise.all([
        api.get(`api/stats/summary?${q}`),
        api.get(`api/stats/periods?${q}`),
        api.get(`api/stats/breakdown?by=${state.by}&${q}`),
        api.get(`api/stats/top?${q}&limit=10`),
        api.get(`api/stats/exits?${q}`),
      ]);
    } catch (e) {
      if (t === token) body.replaceChildren(h("p", { class: "error-box" }, e.message));
      return;
    }
    if (t !== token) return;
    const [summary, periods, breakdown, top, exits] = data;
    let price = priceCard(breakdown, loadBreakdown);
    let split = breakdownCard(breakdown);
    let topEl = null;
    const drawTop = () => {  // « Voir plus / moins » : sans rien recharger
      const el = topCard(top, drawTop);
      if (topEl) topEl.replaceWith(el);
      topEl = el;
    };
    drawTop();
    // autre regroupement : seule la répartition est redemandée
    async function loadBreakdown() {
      const bt = ++byToken;
      let rows;
      try {
        rows = await api.get(`api/stats/breakdown?by=${state.by}&${periodQuery()}`);
      } catch (e) {
        if (bt === byToken && t === token) split.replaceWith(split = h("p", { class: "error-box" }, e.message));
        return;
      }
      if (bt !== byToken || t !== token) return;
      const p = priceCard(rows, loadBreakdown);
      const b = breakdownCard(rows);
      price.replaceWith(p);
      split.replaceWith(b);
      price = p;
      split = b;
    }
    body.replaceChildren(
      summaryCard(summary),
      periodsCard(periods),
      price,
      split,
      topEl,
      exitsCard(exits, summary),
      exportsCard());
  }
  refreshRange();
  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Comptabilité")),
    periodCard(load),
    body);
  await load();
}
